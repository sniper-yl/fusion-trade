"""S3 选股引擎：基于 S2 因子库的截面评分 + 排序。

R1: 输入来自 S1 真实落库数据 + S2 因子计算 (无填充/插值)。
R4: 前复权经 adjust.py (经 S2 pipeline.load_hfq), 本层不私藏复权。
R2/R6: 权重调整计入选股逻辑试验次数 (由上层 D-1 登记); 本层不针对时段/标的挑参数。

SL-DEV-066（SL-AR-043 口径契约）：七项 SQL 硬过滤 + G1 双门 + 方向同号 +
as_of fail-closed + caveat 允许清单 + factor_status 三态枚举 + 写库门禁。
"""
import os, sys, json, datetime, sqlite3
import pandas as pd
try:
    from src.factors.pipeline import load_hfq, compute_factors
    from src.data.storage import get_conn, init_schema
    from src.selection import scoring_policy
except ImportError:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from src.factors.pipeline import load_hfq, compute_factors
    from src.data.storage import get_conn, init_schema
    from src.selection import scoring_policy

# 降级标注 (D-9): 因子库无 formally admitted 因子
PENDING_LABEL = "factor library pending admission (all factors uncalibrated)"

# caveat 允许清单精确放行令牌（SL-AR-043 §2.4）：仅此精确值放行，其余一律阻断
CAVEAT_UNLOCK_TOKEN = "calibrated_ok"

# 未校准明示文案（SL-AR-043 §3.4 / C4）
UNVERIFIED_TEXT = "未校准，仅供研究"

# G1 双门（SL-AR-042 §〇 第 2 条 / SL-AR-043 §2.2）：双门、不取绝对值、不翻转
G1_IC_FLOOR = 0.03
G1_RANKIC_FLOOR = 0.03

# 五重过滤（SL-AR-043 §2.1）：除 factor=:name 外的 5 项固定条件（不含 window_end）
_FIVE_FILTER_SQL = """
    is_latest = 1
    AND code = 'CROSS_SECTION'
    AND evaluation_method = 'CALIBRATED_CROSS_SECTIONAL'
    AND holding_period = 'h5'
    AND level_tag = 'advice'
"""
# 七项 SQL 硬过滤（§2.1 第 1 项 factor=:name 由绑定参数给出；第 2~7 项固定写进 SQL）
_VALIDATION_FILTER_SQL = _FIVE_FILTER_SQL + (
    " AND window_end IS NOT NULL AND trim(window_end) <> ''"
)


def _norm_as_of(as_of):
    """归一 as_of 为 ISO 日期 YYYY-MM-DD；None / 空 / 不可解析 → None（fail-closed）。"""
    if as_of is None:
        return None
    s = str(as_of).strip()
    if not s:
        return None
    for fmt in ("%Y-%m-%d", "%Y%m%d"):
        try:
            return datetime.datetime.strptime(s, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


def _caveat_allows(db_path):
    """caveat 允许清单精确放行（SL-AR-043 §2.4）：默认拒绝。

    取 factor_pool_scale 最新行（ORDER BY id DESC LIMIT 1）：无行 / caveat 为
    NULL / 空串 → 阻断（全因子 pending）；仅当 caveat.strip() == CAVEAT_UNLOCK_TOKEN
    时放行；任何其他文本（含 not calibrated / 任意文案微调）一律阻断。
    """
    conn = get_conn(db_path)
    try:
        try:
            row = conn.execute(
                "SELECT caveat FROM factor_pool_scale ORDER BY id DESC LIMIT 1"
            ).fetchone()
        except sqlite3.OperationalError:
            return False
    finally:
        conn.close()
    if row is None:
        return False
    caveat = row["caveat"]
    if caveat is None:
        return False
    return str(caveat).strip() == CAVEAT_UNLOCK_TOKEN


def _registry_names(db_path):
    """custom_factor_registry 登记名列表（准入白名单，SL-AR-043 §2.1 第 1 项）。"""
    conn = get_conn(db_path)
    try:
        try:
            return [r[0] for r in conn.execute("SELECT name FROM custom_factor_registry")]
        except sqlite3.OperationalError:
            return []
    finally:
        conn.close()


def _admitted_factor_set(db_path, as_of=None):
    """逐因子准入集合（SL-AR-043 §2.1 / §2.2 / §2.4 / §2.5）。

    逐因子（custom_factor_registry 登记名）查 factor_validation_results，全部
    准入条件走 SQL WHERE 硬过滤（不在 Python 层后过滤）：
      1 factor = :name；2 is_latest = 1；3 code = 'CROSS_SECTION'；
      4 evaluation_method = 'CALIBRATED_CROSS_SECTIONAL'；5 holding_period = 'h5'；
      6 level_tag = 'advice'；7 window_end 非空且 window_end <= :as_of；
    另加 G1 双门 ic >= 0.03 且 rankic >= 0.03（同为正值 → 与方向 +1 同号；
    不取绝对值、不翻转；负向 / 异号一律不准入）。

    as_of=None（或空 / 不可解析）→ 返回空集（fail-closed，绝不按 registry
    名称直通）；caveat 未精确放行 → 返回空集（全因子 pending）。
    """
    as_of_norm = _norm_as_of(as_of)
    if as_of_norm is None:
        return set()
    if not _caveat_allows(db_path):
        return set()
    names = _registry_names(db_path)
    if not names:
        return set()
    admitted = set()
    conn = get_conn(db_path)
    try:
        for name in names:
            try:
                row = conn.execute(
                    "SELECT ic, rankic FROM factor_validation_results WHERE "
                    "factor = ? AND "
                    + _VALIDATION_FILTER_SQL
                    + " AND window_end <= ?"
                    " AND ic IS NOT NULL AND rankic IS NOT NULL"
                    " AND ic >= ? AND rankic >= ?"
                    " ORDER BY window_end DESC LIMIT 1",
                    (name, as_of_norm, G1_IC_FLOOR, G1_RANKIC_FLOOR),
                ).fetchone()
            except sqlite3.OperationalError:
                return set()
            if row is not None:
                admitted.add(name)
    finally:
        conn.close()
    return admitted


def _factor_status_map(db_path, as_of=None, names=None):
    """逐因子状态（SL-AR-043 §2.6）：admitted / pending / no_valid_data。

    全局阻断（as_of 缺失 / 不可解析，或最新 caveat 未精确放行）→ 全因子 pending。
    逐因子（仅全局放行且 as_of 显式时）：
      - 五重过滤 + is_latest=1 行不存在，或存在但全部 window_end 为 NULL / 空
        → no_valid_data（不准入、不补零）；
      - 存在 window_end <= as_of 且 ic >= 0.03 且 rankic >= 0.03 的行 → admitted；
      - 其余 → pending。
    """
    if names is None:
        names = _registry_names(db_path)
    as_of_norm = _norm_as_of(as_of)
    if as_of_norm is None or not _caveat_allows(db_path):
        return {n: "pending" for n in names}
    status = {}
    conn = get_conn(db_path)
    try:
        for name in names:
            try:
                rows = conn.execute(
                    "SELECT window_end, ic, rankic FROM factor_validation_results "
                    "WHERE factor = ? AND " + _FIVE_FILTER_SQL + " ORDER BY window_end DESC",
                    (name,),
                ).fetchall()
            except sqlite3.OperationalError:
                rows = []
            if not rows:
                status[name] = "no_valid_data"
                continue
            non_null = [
                r for r in rows
                if r["window_end"] is not None and str(r["window_end"]).strip() != ""
            ]
            if not non_null:
                status[name] = "no_valid_data"
                continue
            ok = any(
                str(r["window_end"]).strip() <= as_of_norm
                and r["ic"] is not None and r["rankic"] is not None
                and r["ic"] >= G1_IC_FLOOR and r["rankic"] >= G1_RANKIC_FLOOR
                for r in non_null
            )
            status[name] = "admitted" if ok else "pending"
    finally:
        conn.close()
    return status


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
      - caveat 前置保持：`factor_pool_scale` 最新行 caveat 含 `not calibrated`
        视为未校准 → `pending`；无 caveat / 已校准且 registry 空 → `pending`
        （空集合 ≠ 有准入）。
      - 返回词表不变：只有 `admitted` / `pending` 两值（不改下游
        `selection_results.factor_library_status` 取值）。

    SL-DEV-066 注记：本函数为遗留展示辅助，**不再用于评分/准入判定**；
    准入路径的 caveat 判定以 :func:`_caveat_allows`（允许清单精确放行）为准
    （SL-AR-043 §2.4）。保留原行为仅为兼容既有单测（test_ds_dev_353_*）。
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


def compute_scores(panel, db_path, top_n=10, as_of=None):
    """截面综合评分。返回 (df, status_label, weights)。

    SL-AR-043 §2/§3 契约：
      * as_of=None（或空 / 不可解析）→ (空 DataFrame, PENDING_LABEL, {})（fail-closed）；
      * 全局阻断（最新 caveat 未精确放行）→ 全因子 pending → (空, PENDING_LABEL, {})；
      * 有效评分集合 = scoring_policy 剔除水平量与重复被剔项（零叠权）；
      * 逐因子准入集合 = 七项 SQL 硬过滤 + G1 双门 + 方向同号；
      * 行级 factor_status：admitted 因子中无任何非 NaN 值 → no_valid_data
        （score 置 NaN，不补零，不进 selected）；否则 admitted；
      * label：存在 ≥1 个 admitted 因子且 as_of 显式且 caveat 放行 → "admitted"，
        否则 PENDING_LABEL。
    """
    df = pd.DataFrame(panel).T  # index=code, columns=factor
    as_of_norm = _norm_as_of(as_of)
    if as_of_norm is None:
        # 无可信基准日：fail-closed，返回空 + pending，绝不评分/写库
        return df.iloc[0:0].copy(), PENDING_LABEL, {}
    if df.empty:
        return df, PENDING_LABEL, {}
    if not _caveat_allows(db_path):
        # 全局阻断：全因子 pending（§2.6.1）
        return df.iloc[0:0].copy(), PENDING_LABEL, {}

    # 标准化 (z-score) 截面
    z = df.apply(lambda col: (col - col.mean()) / col.std() if col.std() > 0 else col * 0)
    # 有效评分集合（SL-AR-043 §4.2 保留项 4/5）：水平量退出评分、重复组不叠权
    avail = [c for c in z.columns if z[c].notna().sum() > 0]
    scoring_factors = scoring_policy.select_scoring_factors(avail)
    # 逐因子准入集合（七项 SQL 硬过滤 + G1 双门 + 方向同号）
    admitted = _admitted_factor_set(db_path, as_of=as_of_norm)
    admitted_scoring = [f for f in scoring_factors if f in admitted]
    if not admitted_scoring:
        # 无有效已准入因子：不得用零分 / 原全列 / 默认方向补齐（B 类负向）
        return df.iloc[0:0].copy(), PENDING_LABEL, {}

    # 权重：原权重算法（weight_adaptive）只对有效集合运行（§五 禁改权重体系）
    from src.selection import weight_adaptive
    _wcfg = weight_adaptive._read_config()
    _icir = None
    if _wcfg.get("enabled"):
        _icir = weight_adaptive.load_icir_from_validation(db_path, as_of=as_of_norm)
    weights = weight_adaptive.compute_adaptive_weights(
        admitted_scoring, icir_map=_icir,
        algorithm=_wcfg.get("algorithm"), config=_wcfg)
    score = pd.Series(0.0, index=z.index)
    for f, w in weights.items():
        if f in z.columns:
            score += z[f].fillna(0.0) * w
    # C3: 整行无有效值不得补零发信号。对每行统计 admitted_scoring 中有值因子数；
    # 全为 NaN 的行 score 置 NaN 并标 no_valid_data（不进 selected、不产信号）。
    valid_count = z[admitted_scoring].notna().sum(axis=1)
    empty_mask = valid_count == 0
    score = score.mask(empty_mask)
    status = pd.Series("admitted", index=z.index, dtype=object)
    status[empty_mask] = "no_valid_data"

    out = pd.DataFrame({"score": score})
    out["rank"] = out["score"].rank(ascending=False).fillna(0).astype(int)
    out["code"] = out.index
    out["factor_status"] = status.values
    out = out.sort_values("score", ascending=False, na_position="last")
    if top_n:
        out = out.head(top_n)
    return out, "admitted", weights


def run(codes, db_path="data/fusiontrader.db", top_n=10, as_of=None):
    """选股入口：只读评分 + 仅 admitted 写 selection_results（研究展示表）。

    SL-AR-043 §3.2/§3.3 写库门禁：label != "admitted" 或 selected 为空 → 0 行写
    selection_results；绝不写 signals；仅 admitted 才 INSERT 新 batch（不
    UPDATE/DELETE 旧行）；返回键 "label"。
    """
    init_schema(db_path)
    db_path = os.path.abspath(db_path)
    panel, dates = _load_latest_factor_values(codes, db_path)
    sel, label, weights = compute_scores(panel, db_path, top_n=top_n, as_of=as_of)
    # 门禁（§3.2）：非 admitted 或空选中 → 0 行写入 selection_results，绝不写 signals
    if label != "admitted" or sel is None or len(sel) == 0:
        return {"batch": None, "label": label, "selected": [], "weights": {},
                "admitted": False, "rows_written": 0,
                "verification_status": UNVERIFIED_TEXT}
    # 仅行级 factor_status=="admitted" 入选（no_valid_data 行不进 selected）
    sel = sel[sel["factor_status"] == "admitted"]
    if len(sel) == 0:
        return {"batch": None, "label": label, "selected": [], "weights": {},
                "admitted": False, "rows_written": 0,
                "verification_status": UNVERIFIED_TEXT}
    # 落库：只 INSERT 新 batch（不 UPDATE/DELETE 旧行）
    conn = get_conn(db_path)
    ts = datetime.datetime.now().isoformat()
    batch = "S3-" + datetime.datetime.now().strftime("%Y%m%d%H%M%S%f")
    for _, row in sel.iterrows():
        # 因子贡献拆解
        contrib = {}
        code = row["code"]
        for f, w in weights.items():
            if f in panel.get(code, {}):
                contrib[f] = round(panel[code][f] * w, 6)
        conn.execute(
            """INSERT INTO selection_results
               (ts,batch,code,rank,score,factor_contributions,factor_library_status,source)
               VALUES (?,?,?,?,?,?,?,?)""",
            (ts, batch, code, int(row["rank"]),
             float(row["score"]),
             json.dumps(contrib, ensure_ascii=False), label, "post_close"),
        )
    conn.commit()
    conn.close()
    return {"batch": batch, "label": label,
            "selected": sel.reset_index().to_dict("records"),
            "weights": {k: round(v, 4) for k, v in weights.items()},
            "admitted": True, "rows_written": len(sel),
            "verification_status": UNVERIFIED_TEXT}


if __name__ == "__main__":
    import argparse
    from src.data import universe_store

    ap = argparse.ArgumentParser()
    ap.add_argument("--codes", nargs="*", default=None)
    ap.add_argument("--top-n", type=int, default=10)
    ap.add_argument("--db", default="data/fusiontrader.db")
    ap.add_argument("--as-of", default=None, help="选股基准日（YYYYMMDD）；缺省 fail-closed")
    args = ap.parse_args()

    codes = args.codes
    if not codes:
        try:
            rds = universe_store.get_rebalance_dates()
            codes = universe_store.load_universe(rds[-1]) if rds else ["sh.600000", "sz.000001"]
        except Exception:
            codes = ["sh.600000", "sz.000001"]

    res = run(codes, db_path=args.db, top_n=args.top_n, as_of=args.as_of)
    # C4 / §3.4：stdout 必须含精确文本「未校准，仅供研究」（F4 不得复现）
    print("verification_status:", UNVERIFIED_TEXT)
    print("batch:", res["batch"])
    print("label:", res["label"])
    print("weights:", res["weights"])
    for r in res["selected"]:
        print(f"  rank={r['rank']} code={r['code']} score={r['score']:.4f} "
              f"factor_status={r.get('factor_status')}")
