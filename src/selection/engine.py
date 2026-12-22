"""S3 选股引擎：基于 S2 因子库的截面评分 + 排序。

R1: 输入来自 S1 真实落库数据 + S2 因子计算 (无填充/插值)。
R4: 前复权经 adjust.py (经 S2 pipeline.load_hfq), 本层不私藏复权。
R2/R6: 权重调整计入选股逻辑试验次数 (由上层 D-1 登记); 本层不针对时段/标的挑参数。
"""
import os, sys, json, datetime, sqlite3
import pandas as pd
try:
    from src.factors.pipeline import load_hfq, compute_factors
    from src.data.storage import get_conn, init_schema
except ImportError:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from src.factors.pipeline import load_hfq, compute_factors
    from src.data.storage import get_conn, init_schema

# 降级标注 (D-9): 因子库无 formally admitted 因子
PENDING_LABEL = "factor library pending admission (all factors uncalibrated)"


def _load_latest_factor_values(codes, db_path):
    """对每个 code 取最新交易日的因子值 (截面面板)。输入为 S2 因子计算输出。"""
    panel, dates = {}, {}
    for code in codes:
        df = load_hfq(code, db_path)
        factors, _ = compute_factors(df)
        last_date = df.iloc[-1]["trade_date"]
        dates[code] = last_date
        row = {}
        for name, series in factors.items():
            s = series.dropna()
            if len(s):
                row[name] = float(s.iloc[-1])
        panel[code] = row
    return panel, dates


def _factor_weights(factor_names):
    """因子权重: 全因子等权 (1/N)。

    P1-0 caveat A 修复: 原实现取全样本 IC 统计量作权重, 该统计量由未来收益算出,
    权重掺入未来信息 (权重层前视)。现改为恒等等权, 完全不读校验表的收益统计列,
    无前视、无新增时序依赖。

    参数:
      factor_names: 参与评分的因子名序列 (即截面面板中实际有值的因子列)
    返回:
      {factor: 1/N} (N = len(factor_names)); 空序列返回 {}
    """
    n = len(list(factor_names))
    if n <= 0:
        return {}
    w = 1.0 / n
    return {f: w for f in factor_names}


def _factor_library_status(db_path):
    """factor_library_status: 有 admitted 因子 -> 'admitted'; 否则 'pending' (D-9).

    DS-DEV-353 (O-2 / A5) · admitted 判据改按 `custom_factor_registry` 登记：
      - 准入白名单 = `custom_factor_registry`（登记一行 = 该因子已按转正流程准入，
        如 gtja191_171@h5）；**不再**用 `factor_validation_results.passed=1` 作准入代理
        （`passed` 保留原值、仅不再被消费为 admitted；040/144 各有一行初筛 passed=1，
        但从未登记 registry，不得计入 admitted——交付-SL-AR-034 §5.1）。
      - caveat 前置保持：`factor_pool_scale` 最新行 caveat 含 `not calibrated` → `pending`
        （现状保持；未校准的 IC 方法不能宣称 admitted）。
      - 空 registry → `pending`（空集合 ≠ 有准入）。
      - 返回词表不变：只有 `admitted` / `pending` 两值（不改下游
        `selection_results.factor_library_status` 取值）。
    """
    conn = get_conn(db_path)
    row = conn.execute(
        "SELECT caveat FROM factor_pool_scale ORDER BY id DESC LIMIT 1"
    ).fetchone()
    conn.close()
    caveat = row["caveat"] if row and row["caveat"] else ""
    if "not calibrated" in caveat:
        return "pending"
    # 无 caveat 或已校准 -> 看 registry 是否有登记行（白名单表为准）
    conn = get_conn(db_path)
    n = conn.execute("SELECT COUNT(*) FROM custom_factor_registry").fetchone()[0]
    conn.close()
    return "admitted" if n > 0 else "pending"


def compute_scores(panel, db_path, top_n=10):
    """截面综合评分。返回 (df, status_label, weights)。

    降级: 无 admitted 因子时按全部已计算因子 |IC| 排序取 top-N, 标注 pending。
    """
    df = pd.DataFrame(panel).T  # index=code, columns=factor
    if df.empty:
        return df, PENDING_LABEL, {}
    # 标准化 (z-score) 截面
    z = df.apply(lambda col: (col - col.mean()) / col.std() if col.std() > 0 else col * 0)
    # P1-0 caveat A 修复: 全因子等权 (1/N), 不读校验表的收益统计列。
    # 仅对截面内实际有值的因子列等权, 避免 NaN 列稀释权重。
    avail = [c for c in z.columns if z[c].notna().sum() > 0]
    # DS-DEV-013: 权重来源改为"优先走自适应引擎、未启用时回落原等权函数"（R7 只增不改）。
    # 默认不配（config 缺失或 enabled=false）→ compute_adaptive_weights 强制等权 1/N，
    # 与 _factor_weights(avail) 字节级一致（选股结果不变）；配置启用时才按所选算法调权。
    # 前视偏差死线：引擎的 ICIR 只取 as-of 时点已可得的历史验证值，且由调用方按 as-of 取数；
    # 等权路径（默认不配）绝不读任何收益统计列。
    # DS-DEV-014 返工：as_of 传参落地（R-1）——选股基准日作为 as_of，确保 ICIR 只取验证完成≤基准日的历史值。
    from src.selection import weight_adaptive
    _wcfg = weight_adaptive._read_config()
    # as_of = 选股基准日。本函数只读库取「最新调仓日 rebalance_date」作基准日
    # （选股按调仓截面打分，调仓日即基准日；与 server.py 展示接口口径一致）。
    # 该取值只读、不判合规（ICIR 取数合规最终归架构/守门人裁定）。
    _as_of = None
    if _wcfg.get("enabled"):
        try:
            _conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
            _conn.execute("PRAGMA query_only=ON")
            _as_of = _conn.execute(
                "SELECT MAX(rebalance_date) FROM universe_snapshot WHERE included=1"
            ).fetchone()[0]
            _conn.close()
        except Exception:
            _as_of = None                      # 取不到基准日 → as_of=None（不造数）
        _icir = weight_adaptive.load_icir_from_validation(db_path, as_of=_as_of)  # as-of 历史验证值，只读
    else:
        _icir = None
    weights = weight_adaptive.compute_adaptive_weights(
        avail, icir_map=_icir, algorithm=_wcfg.get("algorithm"), config=_wcfg)
    score = pd.Series(0.0, index=z.index)
    for f, w in weights.items():
        if f in z.columns:
            score += z[f].fillna(0) * w
    # 降级: 无 formally admitted -> 按 |IC| 排序取 top-N
    status = _factor_library_status(db_path)
    label = PENDING_LABEL if status == "pending" else "admitted"
    out = pd.DataFrame({"score": score})
    out["rank"] = out["score"].rank(ascending=False).astype(int)
    out["code"] = out.index
    out = out.sort_values("score", ascending=False)
    if top_n:
        out = out.head(top_n)
    return out, label, weights


def run(codes, db_path="data/fusiontrader.db", top_n=10):
    init_schema(db_path)
    db_path = os.path.abspath(db_path)
    panel, dates = _load_latest_factor_values(codes, db_path)
    sel, label, weights = compute_scores(panel, db_path, top_n=top_n)
    # 落库
    conn = get_conn(db_path)
    ts = datetime.datetime.now().isoformat()
    batch = "S3-" + datetime.datetime.now().strftime("%Y%m%d%H%M%S")
    for _, row in sel.iterrows():
        # 因子贡献拆解
        contrib = {}
        code = row["code"]
        for f, w in weights.items():
            if f in panel.get(code, {}):
                contrib[f] = {"weight": round(w, 4), "value": round(panel[code][f], 6)}
        conn.execute(
            """INSERT INTO selection_results
               (ts,batch,code,rank,score,factor_contributions,factor_library_status,source)
               VALUES (?,?,?,?,?,?,?,?)""",
            (ts, batch, code, int(row["rank"]), float(row["score"]),
             json.dumps(contrib, ensure_ascii=False), label, "post_close"),
        )
    conn.commit()
    conn.close()
    return {"batch": batch, "label": label, "selected": sel.reset_index().to_dict("records"),
            "weights": {k: round(v, 4) for k, v in weights.items()}}


if __name__ == "__main__":
    if sys.argv[1:]:
        codes = sys.argv[1:]
    else:
        try:
            from src.data import universe_store
            rds = universe_store.get_rebalance_dates()
            codes = universe_store.load_universe(rds[-1]) if rds else ["sh.600000", "sz.000001"]
        except Exception:
            codes = ["sh.600000", "sz.000001"]
    res = run(codes)
    print("batch:", res["batch"])
    print("label:", res["label"])
    print("weights:", res["weights"])
    for r in res["selected"]:
        print(f"  rank={r['rank']} code={r['code']} score={r['score']:.4f}")
