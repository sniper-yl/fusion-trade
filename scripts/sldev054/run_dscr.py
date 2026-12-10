#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SL-DEV-054 · 逐因子 Deflated Sharpe Ratio 取证脚本（E-4 · 只读 · 落 data/sldev054/）。

职责（只读 I/O；算子本体在 `src/factors/deflated_sharpe.py`，本脚本不重复实现公式）：
  1. 经 `resolve_n_trials` 从试验次数台账取 N（R6 死线）；**缺 N → 退出码 3，不落盘**。
  2. 只读 URI 打开 `data/fusiontrader.db`，取因子验证结果（截面 ICIR）或策略回测夏普。
  3. 逐条算 DSCR，产出「校正前夏普 vs 校正后 DSCR/PSR/显著判定」对照。
  4. 落 `data/sldev054/per_factor_dscr.json` + `per_factor_dscr.csv`（不入 git）。

**边界**：只读、不写库、不判 gate/admission（显著判定仅诊断，admission 归守门人）、
不触 OOS、不改 `src/factors/` 既有因子逻辑、不自造 N。

用法：
    .venv/bin/python3 scripts/sldev054/run_dscr.py \
        --db data/fusiontrader.db --ledger <台账.json> \
        --output data/sldev054/per_factor_dscr.json [--sr-std 1.0] [--sharpe-source icir|sharpe]
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sqlite3
import sys
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from src.factors import deflated_sharpe as dscr  # noqa: E402


def _read_factor_rows(db_path: str, sharpe_source: str, dedup: bool = True) -> list[dict]:
    """只读 URI 取因子行。icir=截面 ICIR 作夏普代理；sharpe=策略级回测夏普。

    dedup=True（逐因子取证默认）：同一 factor 有多份 window_end 快照时，仅取最新一份，
    保证「逐因子」每因子一行；不去重则逐快照全量列出。
    """
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        if sharpe_source == "sharpe":
            rows = [dict(r) for r in conn.execute(
                """SELECT strategy AS factor, sharpe, n_trades, source, ts
                   FROM backtest_results ORDER BY ts DESC""").fetchall()]
            return rows
        cols = ("factor, ic, rankic, icir, t_value, n_samples, passed, "
                "cross_section_periods, evaluation_method, window_end, holding_period")
        rows = [dict(r) for r in conn.execute(
            f"""SELECT {cols}
                FROM factor_validation_results
                WHERE is_latest=1 AND evaluation_method='CALIBRATED_CROSS_SECTIONAL'
                ORDER BY factor, window_end DESC""").fetchall()]
    finally:
        conn.close()
    if not dedup:
        return rows
    # 逐因子去重：每 factor 取 window_end 最新的一份快照
    best: dict[str, dict] = {}
    for r in rows:
        f = r["factor"]
        if f not in best:  # 已按 window_end DESC 排序，首见即最新
            best[f] = r
    return [best[f] for f in sorted(best)]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="逐因子 DSCR 取证（只读，SL-DEV-054 E-4）")
    ap.add_argument("--db", default="data/fusiontrader.db", help="只读库路径")
    ap.add_argument("--ledger", default=None, help="试验次数台账路径（缺 N 时报错退出，码 3）")
    ap.add_argument("--output", default="data/sldev054/per_factor_dscr.json",
                    help="输出 JSON 路径（不入 git）")
    ap.add_argument("--sr-std", type=float, default=None,
                    help="试验夏普标准差 σ（缺省用锁定缺省 1.0，仅诊断）")
    ap.add_argument("--n-periods", type=int, default=None,
                    help="样本期数 T（缺省从 cross_section_periods / n_samples 读）")
    ap.add_argument("--sharpe-source", choices=["icir", "sharpe"], default="icir",
                    help="逐因子夏普代理：icir=截面 ICIR（默认）；sharpe=策略回测夏普")
    args = ap.parse_args(argv)

    db_path = os.path.abspath(args.db)
    if not os.path.exists(db_path):
        print(f"⛔ 库不存在：{db_path}", file=sys.stderr)
        return 2

    # E-3 / R6：N 只从台账；缺 N → 退出码 3，绝不落盘伪造结果
    try:
        n_trials = dscr.resolve_n_trials(args.ledger)
    except dscr.TrialCountNotRegistered as e:
        print(f"⛔ {e}", file=sys.stderr)
        return 3

    sr_std = args.sr_std if args.sr_std is not None else dscr.LOCKED_DSCR_CONFIG["default_sr_std_fallback"]

    rows = _read_factor_rows(db_path, args.sharpe_source)

    results, skipped = [], []
    for r in rows:
        if args.sharpe_source == "sharpe":
            sr, n_periods, factor = r["sharpe"], args.n_periods or r["n_trades"], r["factor"]
        else:
            sr = r["icir"]
            n_periods = args.n_periods or r["cross_section_periods"] or r["n_samples"]
            factor = r["factor"]
        if sr is None:
            skipped.append({"factor": factor, "reason": "sharpe/icir 为 None，缺输入不冒充判定"})
            continue
        out = dscr.deflated_sharpe_ratio(
            sr=float(sr), n_trials=n_trials, sr_std=sr_std,
            n_periods=int(n_periods) if n_periods is not None else None)
        out["factor"] = factor
        if args.sharpe_source == "icir":
            out.update({"ic": r["ic"], "icir": r["icir"], "n_samples": r["n_samples"],
                        "holding_period": r.get("holding_period"),
                        "window_end": r.get("window_end")})
        else:
            out.update({"n_trades": r["n_trades"], "backtest_source": r["source"]})
        results.append(out)

    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    payload = {
        "generated_at": datetime.now().isoformat(),
        "task_id": "SL-DEV-054",
        "db": db_path,
        "n_trials_from_ledger": n_trials,
        "ledger_path": args.ledger or "(default data/trials_ledger.json)",
        "sr_std": sr_std,
        "sharpe_source": args.sharpe_source,
        "config_fingerprint": dscr.LOCKED_DSCR_FINGERPRINT,
        "config": dscr.locked_config_snapshot(),
        "n_factors": len(results),
        "results": results,
        "skipped": skipped,
        "note": ("DSCR 仅多试验过拟合校正诊断；不构成 gate/admission 放行（admission 归守门人）。"
                 "icir 源=截面 ICIR 作夏普代理；sharpe 源=策略级回测夏普。"),
    }
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    # 对照 CSV：校正前夏普 vs 校正后 DSCR/PSR/显著判定
    csv_path = os.path.splitext(args.output)[0] + ".csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["factor", "sharpe_before", "n_trials", "e_max_sharpe",
                    "dscr_after", "psr", "significant", "is_admission_basis"])
        for r in results:
            w.writerow([r["factor"], f"{r['sr']:.6f}", r["n_trials"],
                        f"{r['e_max_sharpe']:.6f}", f"{r['dscr']:.6f}",
                        f"{r['psr']:.6f}", r["significant"], r["is_admission_basis"]])

    print(f"✅ 逐因子 DSCR 落盘：{args.output} + {csv_path}"
          f"（{len(results)} 因子，N={n_trials}，σ={sr_std}，源={args.sharpe_source}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())