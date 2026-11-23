#!/usr/bin/env python
"""阶段1 · 复权因子补数交付验收（只读，不写库）。

覆盖派单 v2 验收 3/4/5/6：
  3. universe 成分股 adj_factor 非空覆盖率 + 失败票清单
  4. 逐票逐日非空核验（两个 NULL 洞是否已补）
  5. 15 个除权日前后复权价连续性抽样
  6. 22 表指纹 diff + **列级零污染**（把 adj_factor 还原后重算整表 md5，
     与回填前基线比对，证明除该列外任何列、任何行都未变化）

用法:
  python scripts/verify_adjfactor_backfill.py \
      --before data/adjfactor_fingerprint_before.json \
      --after  data/adjfactor_fingerprint_after.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# 回填前仅有这 2 只测试票带 adj_factor（966 行），其值由 baostock 同源写入，
# 本轮回填对其写入相同数值，故还原时保持现值即可。
BASELINE_CODES_WITH_FACTOR = {"sh.600000", "sz.000001"}


def table_md5(conn, table, revert_adj=False):
    """复刻 scripts/db_fingerprint.py 的算法；revert_adj 时把非基线票的 adj_factor 还原为 NULL。"""
    cols = [r[1] for r in conn.execute('PRAGMA table_info("%s")' % table)]
    ci = cols.index("code")
    ai = cols.index("adj_factor") if "adj_factor" in cols else None
    h = hashlib.md5()
    n = 0
    for row in conn.execute('SELECT * FROM "%s"' % table):
        n += 1
        if revert_adj and ai is not None and row[ci] not in BASELINE_CODES_WITH_FACTOR:
            row = tuple(None if i == ai else v for i, v in enumerate(row))
        h.update(repr(row).encode("utf-8", errors="replace"))
        h.update(b"\n")
    return n, h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="data/fusiontrader.db")
    ap.add_argument("--before", default="data/adjfactor_fingerprint_before.json")
    ap.add_argument("--after", default="data/adjfactor_fingerprint_after.json")
    ap.add_argument("--result", default="data/adjfactor_backfill_result.json")
    args = ap.parse_args()

    conn = sqlite3.connect(args.db, timeout=30)
    result_path = ROOT / args.result
    result = json.loads(result_path.read_text(encoding="utf-8")) if result_path.exists() else {}
    failed = {c for c, _ in result.get("failed_codes", [])}

    print("=" * 78)
    print("验收 3 · 覆盖率")
    print("=" * 78)
    inc = [
        r[0]
        for r in conn.execute(
            "SELECT DISTINCT code FROM universe_snapshot WHERE included=1 ORDER BY code"
        )
    ]
    ph = ",".join("?" * len(inc))
    total_rows = conn.execute(
        "SELECT COUNT(*) FROM stock_daily WHERE code IN (%s)" % ph, inc
    ).fetchone()[0]
    notnull_rows = conn.execute(
        "SELECT COUNT(*) FROM stock_daily WHERE adj_factor IS NOT NULL AND code IN (%s)" % ph,
        inc,
    ).fetchone()[0]
    covered_codes = conn.execute(
        "SELECT COUNT(DISTINCT code) FROM stock_daily "
        "WHERE adj_factor IS NOT NULL AND code IN (%s)" % ph,
        inc,
    ).fetchone()[0]
    print("  universe 成分股 distinct code      : %d" % len(inc))
    print("  成分股 stock_daily 总行数          : %d" % total_rows)
    print("  成分股 adj_factor 非 NULL 行数     : %d" % notnull_rows)
    print("  逐行覆盖率                        : %.4f%%" % (100 * notnull_rows / total_rows))
    print("  有因子的 distinct code            : %d / %d = %.4f%%" % (
        covered_codes, len(inc), 100 * covered_codes / len(inc)))
    print("  失败票（查失败，留 NULL）          : %d" % len(failed))
    if failed:
        print("  失败票样例                        : %s" % sorted(failed)[:10])
    print("  全库 adj_factor 非 NULL 行数       : %d" % conn.execute(
        "SELECT COUNT(*) FROM stock_daily WHERE adj_factor IS NOT NULL").fetchone()[0])
    print("  回填结果 JSON                     : updated=%s zero=%s final_failed=%s" % (
        result.get("updated_codes"), len(result.get("zero_event_codes", [])),
        result.get("final_failed_count")))

    print()
    print("=" * 78)
    print("验收 4 · 逐票逐日非空（两个 NULL 洞）")
    print("=" * 78)
    if failed:
        fp = ",".join("?" * len(failed))
        null_on_success = conn.execute(
            "SELECT COUNT(*) FROM stock_daily WHERE adj_factor IS NULL "
            "AND code NOT IN (%s)" % fp, tuple(failed)).fetchone()[0]
    else:
        null_on_success = conn.execute(
            "SELECT COUNT(*) FROM stock_daily WHERE adj_factor IS NULL").fetchone()[0]
    print("  查成功票中仍为 NULL 的行数         : %d  (期望 0)" % null_on_success)
    zero_codes = result.get("zero_event_codes", [])
    if zero_codes:
        zp = ",".join("?" * len(zero_codes))
        zn = conn.execute(
            "SELECT COUNT(*) FROM stock_daily WHERE code IN (%s) AND adj_factor IS NULL" % zp,
            zero_codes).fetchone()[0]
        print("  洞① 零事件票 %d 只，NULL 行数      : %d  (期望 0)" % (len(zero_codes), zn))
    else:
        print("  洞① 零事件票                      : 0 只（全历史查询下首条恒为上市首日 1.0）")
    one_cnt = conn.execute(
        "SELECT COUNT(*) FROM stock_daily WHERE adj_factor = 1.0").fetchone()[0]
    print("  洞② 首事件前段 / 基准段 1.0 行数   : %d" % one_cnt)
    print("  逐票逐日非空结论                   : %s" % (
        "PASS" if null_on_success == 0 else "FAIL"))

    print()
    print("=" * 78)
    print("验收 5 · 15 个除权日前后复权价连续性")
    print("=" * 78)
    # 从库内因子跳变日反推除权日（对回填结果本身做验证，不重新联网）
    jumps = {}
    prev_code = prev_f = prev_close = prev_td = None
    for code, td, close, f in conn.execute(
        "SELECT code,trade_date,close,adj_factor FROM stock_daily "
        "WHERE adj_factor IS NOT NULL AND trade_date >= '2026-01-01' "
        "ORDER BY code,trade_date"
    ):
        if code == prev_code and prev_f is not None and abs(f - prev_f) > 1e-6:
            jumps.setdefault(code, []).append((td, prev_td, prev_close, prev_f, close, f))
        prev_code, prev_td, prev_close, prev_f = code, td, close, f
    picked = [(c, v[0]) for c, v in sorted(jumps.items())][:15]
    print("  库内 2026 年因子跳变票            : %d 只；抽样 %d 只" % (len(jumps), len(picked)))
    print("  %-12s %-11s %-11s %9s %9s %8s" % (
        "代码", "除权日", "前一日", "未复权涨跌", "复权后涨跌", "判定"))
    ok = 0
    for code, (td, ptd, pclose, pf, close, f) in picked:
        if not pclose or not close or not pf or not f:
            continue
        raw_ret = close / pclose - 1.0
        hfq_ret = (close * f) / (pclose * pf) - 1.0
        # 判据（派单原文「复权价无跳变」）：复权后日涨跌须落在 A 股最大涨跌停
        # 幅度内（20% + 2% 缓冲）。不要求「复权涨跌小于未复权涨跌」——现金分红
        # 除权日未复权价小幅下跌，复权后还原为当日真实涨幅，反而可能变大。
        good = abs(hfq_ret) <= 0.22
        ok += 1 if good else 0
        print("  %-12s %-11s %-11s %+8.2f%% %+8.2f%% %8s" % (
            code, td, ptd, 100 * raw_ret, 100 * hfq_ret, "PASS" if good else "CHECK"))
    print("  连续性判定                        : %d/%d PASS" % (ok, len(picked)))
    print("  判据：|复权后日涨跌| ≤ 22%（覆盖 20% 涨跌停 + 2% 缓冲）即视为无跳变")

    print()
    print("=" * 78)
    print("验收 6 · 22 表指纹 + 列级零污染")
    print("=" * 78)
    before = json.loads((ROOT / args.before).read_text(encoding="utf-8"))
    after = json.loads((ROOT / args.after).read_text(encoding="utf-8"))
    changed = []
    for t in sorted(set(before) | set(after)):
        b, a = before.get(t), after.get(t)
        if b != a:
            changed.append(t)
    print("  指纹发生变化的表                  : %s" % (changed or "无"))
    print("  预期：stock_daily（本单）+ etl_state（派单要求的进度写入）")
    b_rows, b_md5 = before["stock_daily"]["rows"], before["stock_daily"]["md5"]
    a_rows, a_md5 = after["stock_daily"]["rows"], after["stock_daily"]["md5"]
    r_rows, r_md5 = table_md5(conn, "stock_daily", revert_adj=True)
    print("  stock_daily 行数 基线/现在/还原   : %d / %d / %d" % (b_rows, a_rows, r_rows))
    print("  stock_daily md5 基线              : %s" % b_md5)
    print("  stock_daily md5 现在              : %s" % a_md5)
    print("  stock_daily md5 还原 adj_factor 后: %s" % r_md5)
    print("  列级零污染（还原后 == 基线）       : %s" % (
        "PASS" if (r_md5 == b_md5 and r_rows == b_rows) else "FAIL"))
    print("  说明：证明除 adj_factor 外，任何列、任何行、行序都未变化")

    conn.close()
    print()
    print("=" * 78)
    print("只读验收结束；未写库、未跑 gate1、未碰 factor_validation_results")
    print("=" * 78)


if __name__ == "__main__":
    main()
