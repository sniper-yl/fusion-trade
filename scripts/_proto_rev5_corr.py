"""阶段2 · A 步：rev5 与现有 23 因子截面相关性验证（守门人研究脚本，只读，不写库）。

背景（#114）：维度1/2 原型 0/8 入围，最朴素 `rev5`（= -近5日涨幅）留作观察。
本步回答：`rev5` 是"现有反转信号的镜像"（|r|>=0.7，无新信息，扩维必要性下降），
还是"独立的新维度"（低相关，扩维优先补 5 日尺度）。

同时验证一个方向口径问题：
- rev5 = -ret5，其 IC>0 意为「ret5 低（跌得多）→ 未来收益高」= 反转；
- rsi_14 的 IC<0 意为「RSI 高（近14日强势）→ 未来收益低」= 反转；
- 两者经济含义同向。故额外计算 ret5 与 rsi_14 的相关（预期为正），
  用以核对 #114 报告 §三.4 「方向冲突」的判断（该判断疑为符号误读）。

相关性口径：
- 主口径 = 逐期截面内 Pearson（同一期、同一批票按 code 对齐），跨期取均值/中位数。
  避免展平后因各因子 NaN 票不同导致的错位。
- 对照口径 = 展平拼接后 Pearson（与 G5 / validation.py L304-315 一致）。
- 稳健性 = 逐期 Spearman（对绝对价格尺度与异常值不敏感）。

只读：不写生产库、不改 src、不动阈值、不窥探样本外（只用样本内末几期）。
"""
import sys, os, json
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src.data import universe_store
from src.data.storage import get_conn
from src.factors import pipeline

DB = os.path.join(ROOT, "data", "fusiontrader.db")
SAMPLE_PERIODS = 4       # 末 4 期（与 #106 去冗余诊断同款采样口径，便于对照）
MAX_CODES = 500          # 每期前 500 票
THR = 0.7                # G5 冗余阈值


def build_one_period(reb, cache):
    """单期：返回 DataFrame(index=code, columns=23因子 + rev5 + ret5)。"""
    codes = universe_store.load_universe(reb, db_path=DB)
    conn = get_conn(DB)
    available = {row[0] for row in conn.execute("SELECT DISTINCT code FROM stock_daily")}
    conn.close()
    codes = [c for c in codes if c in available][:MAX_CODES]

    rows = {}
    for code in codes:
        if code not in cache:
            try:
                cache[code] = pipeline.load_hfq(code, DB)
            except Exception:
                cache[code] = None
        hfq = cache[code]
        if hfq is None or len(hfq) == 0:
            continue
        hfq = hfq.sort_values("trade_date").reset_index(drop=True)
        sub = hfq[hfq["trade_date"] <= reb]
        if sub.empty:
            continue
        base = sub.iloc[-1]
        # 与 gate1 同款：基准日必须恰为 reb 且有成交量
        if str(base["trade_date"]) != str(reb) or not (float(base.get("volume") or 0) > 0):
            continue
        # 保证 60 日窗口类因子有值
        if len(sub) < 61:
            continue
        try:
            factors, _ = pipeline.compute_factors(sub)
        except Exception:
            continue
        rec = {}
        for name, series in factors.items():
            try:
                v = float(pd.Series(series).iloc[-1])
                if np.isfinite(v):
                    rec[name] = v
            except (ValueError, TypeError, IndexError):
                continue
        c = sub["close"].astype(float)
        try:
            r5 = float(c.iloc[-1] / c.iloc[-6] - 1.0)
        except (IndexError, ZeroDivisionError, ValueError):
            continue
        if not np.isfinite(r5):
            continue
        rec["ret5"] = r5
        rec["rev5"] = -r5
        rows[code] = rec
    return pd.DataFrame.from_dict(rows, orient="index").sort_index()


def main():
    rds = universe_store.get_rebalance_dates(db_path=DB)
    rebs = rds[-(SAMPLE_PERIODS + 1):-1]   # 排除末期（前瞻越界），取此前 4 期
    print(f"[A步] 采样期 = {[str(x) for x in rebs]}, 每期前 {MAX_CODES} 票", flush=True)

    cache = {}
    frames = {}
    for reb in rebs:
        df = build_one_period(reb, cache)
        frames[str(reb)] = df
        print(f"  期 {reb}: 有效票 = {len(df)}, 因子列 = {len(df.columns)}", flush=True)

    # 现有 23 因子名（从库中 is_latest 截面结果取，避免把 rev5/ret5 混入）
    conn = sqlite3_connect()
    names = [r[0] for r in conn.execute(
        """SELECT factor FROM factor_validation_results
           WHERE evaluation_method='CALIBRATED_CROSS_SECTIONAL' AND is_latest=1 ORDER BY factor"""
    ).fetchall()]
    conn.close()
    names = [n for n in names if n in frames[list(frames)[0]].columns]
    print(f"[A步] 参与比较的现有因子数 = {len(names)}", flush=True)

    # ---------- 主口径：逐期截面 Pearson / Spearman，跨期聚合 ----------
    per_period_pearson = {}
    per_period_spearman = {}
    for d, df in frames.items():
        cols = names + ["rev5"]
        sub = df[cols].dropna(how="all")
        pc = sub.corr(method="pearson").loc["rev5", names]
        sc = sub.corr(method="spearman").loc["rev5", names]
        per_period_pearson[d] = pc
        per_period_spearman[d] = sc
    pm = pd.DataFrame(per_period_pearson)   # index=因子, columns=期
    sm = pd.DataFrame(per_period_spearman)

    # ---------- 对照口径：展平拼接（G5 / validation.py L304-315） ----------
    flat_parts = []
    for d, df in frames.items():
        flat_parts.append(df[names + ["rev5"]].reset_index(drop=True))
    flat = pd.concat(flat_parts, ignore_index=True)
    flat_corr = flat.corr(method="pearson").loc["rev5", names]

    # ---------- 方向核对：ret5 与 rsi_14 / boll_pctb ----------
    direction = {}
    for d, df in frames.items():
        sub = df[["ret5", "rsi_14", "boll_pctb", "rev5"]].dropna()
        if len(sub) < 30:
            continue
        direction[d] = {
            "ret5~rsi_14": float(sub["ret5"].corr(sub["rsi_14"])),
            "rev5~rsi_14": float(sub["rev5"].corr(sub["rsi_14"])),
            "ret5~boll_pctb": float(sub["ret5"].corr(sub["boll_pctb"])),
            "rev5~boll_pctb": float(sub["rev5"].corr(sub["boll_pctb"])),
        }
    dirdf = pd.DataFrame(direction)

    # ---------- 汇总 ----------
    summary = {}
    for n in names:
        p = pm.loc[n].astype(float)
        s = sm.loc[n].astype(float)
        summary[n] = {
            "pearson_mean": round(float(p.mean()), 4),
            "pearman_mean": round(float(s.mean()), 4),
            "pearson_median": round(float(p.median()), 4),
            "pearson_per_period": [round(float(x), 4) for x in p.values],
            "flat_pearson_g5": round(float(flat_corr[n]), 4) if pd.notna(flat_corr[n]) else None,
            "high_corr": bool(abs(p.mean()) >= THR),
        }

    order = sorted(summary, key=lambda n: -abs(summary[n]["pearson_mean"]))
    print("\n=== rev5 与现有 23 因子的截面相关（主口径：逐期 Pearson 均值） ===", flush=True)
    print(f"{'因子':22s} {'Pearson':>9s} {'Spearman':>9s} {'展平(G5)':>9s} {'>=0.7':>6s}")
    for n in order:
        s = summary[n]
        fp = f"{s['flat_pearson_g5']:+.4f}" if s["flat_pearson_g5"] is not None else "  n/a "
        print(f"{n:22s} {s['pearson_mean']:+9.4f} {s['pearman_mean']:+9.4f} {fp:>9s} "
              f"{'★' if s['high_corr'] else '':>6s}", flush=True)

    n_high = sum(1 for s in summary.values() if s["high_corr"])
    print(f"\n|r|>={THR} 的因子数 = {n_high} / {len(names)}", flush=True)

    print("\n=== 方向核对（逐期） ===", flush=True)
    print(dirdf.round(4).to_string(), flush=True)
    print("\n方向核对均值:", flush=True)
    print(dirdf.mean(axis=1).round(4).to_string(), flush=True)

    out = {
        "sample": {"periods": [str(x) for x in rebs], "max_codes": MAX_CODES,
                   "note": "只读采样；主口径逐期截面对齐，对照口径展平(G5)；样本内，不窥探样本外"},
        "threshold": THR,
        "n_high_corr": n_high,
        "main_metric": "逐期截面 Pearson 均值（按 code 对齐，跨期平均）",
        "summary": summary,
        "per_period_pearson": {d: {k: round(float(v), 4) for k, v in s.items()}
                               for d, s in per_period_pearson.items()},
        "direction_check": {d: {k: round(float(v), 4) for k, v in s.items()}
                            for d, s in direction.items()},
        "direction_mean": {k: round(float(v), 4) for k, v in dirdf.mean(axis=1).items()},
        "discipline": "只读/不写库/不改src/不动阈值/不窥探样本外(R3)；采样估计非全量",
    }
    with open(os.path.join(ROOT, "data", "proto_rev5_corr.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=2, default=str)
    print("\n证据已存 data/proto_rev5_corr.json", flush=True)


def sqlite3_connect():
    import sqlite3
    return sqlite3.connect(f"file:{DB}?mode=ro", uri=True)


if __name__ == "__main__":
    main()
