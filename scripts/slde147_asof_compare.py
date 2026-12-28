#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SL-DE-147 · 首期快照 as-of 对拍（F3 交付件）

独立只读对拍脚本：对 ``concept_membership`` / ``stock_industry`` 的指定锚点日做键集合、
JOIN 行数、差集、sw 丢失、新增行业码、vendor 冲突核对，输出 JSON。
**只读 URI、0 网络、不写任何库**。

口径（与脚本「写库口径」及粗评 §二 判据 4 一致）：
  - 去重：``concept_membership`` 主键含 source_tag，同一锚点日可能多标签；
    成员数按 ``COUNT(DISTINCT code||'|'||block_code)`` 去重，JOIN 用去重后成员。
  - vendor 冲突：同一 (code, block_code) 存在 >1 个非空 vendor 时显式计数留档（不静默丢弃）。
  - 无快照：指定日无行时返回 ``available=false``，不抛异常、不臆造数字。

用法：
  .venv/bin/python scripts/slde147_asof_compare.py --json-out /tmp/slde147_asof.json
  .venv/bin/python scripts/slde147_asof_compare.py --target 2020-01-01   # 无快照→available=false
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "data" / "fusiontrader.db"
DEFAULT_TARGET = "2026-12-28"
DEFAULT_BASE_CONCEPT = "2026-12-02"
DEFAULT_BASE_INDUSTRY = "2026-12-06"
EXPECT_MEMBERS = 46631
EXPECT_INDUSTRY = 5588


def _one(con: sqlite3.Connection, sql: str, args: tuple = ()) -> int:
    row = con.execute(sql, args).fetchone()
    return int(row[0] or 0) if row else 0


def concept_block(con: sqlite3.Connection, snap: str) -> dict:
    total = _one(con, "SELECT COUNT(*) FROM concept_membership WHERE snapshot_date=?", (snap,))
    if total == 0:
        return {"available": False, "reason": f"no rows for snapshot_date={snap}", "total_rows": 0}
    members = _one(con, "SELECT COUNT(DISTINCT code||'|'||block_code) FROM concept_membership "
                        "WHERE snapshot_date=?", (snap,))
    tags = [r[0] for r in con.execute(
        "SELECT DISTINCT source_tag FROM concept_membership WHERE snapshot_date=? ORDER BY 1", (snap,))]
    multi = _one(con, "SELECT COUNT(*) FROM (SELECT code, block_code FROM concept_membership "
                      "WHERE snapshot_date=? GROUP BY 1,2 HAVING COUNT(DISTINCT source_tag)>1)", (snap,))
    vendor_dist = {str(r[0]): int(r[1]) for r in con.execute(
        "SELECT vendor, COUNT(*) FROM concept_membership WHERE snapshot_date=? GROUP BY 1 ORDER BY 1", (snap,))}
    vendor_conflicts = _one(con, "SELECT COUNT(*) FROM (SELECT code, block_code FROM concept_membership "
                                 "WHERE snapshot_date=? AND vendor IS NOT NULL "
                                 "GROUP BY 1,2 HAVING COUNT(DISTINCT vendor)>1)", (snap,))
    return {
        "available": True,
        "total_rows": total,
        "distinct_members": members,
        "tags": tags,
        "multi_tag_members": multi,
        "vendor_distribution": vendor_dist,
        "vendor_conflicts": vendor_conflicts,
    }


def industry_block(con: sqlite3.Connection, snap: str) -> dict:
    rows = _one(con, "SELECT COUNT(*) FROM stock_industry WHERE snapshot_date=?", (snap,))
    if rows == 0:
        return {"available": False, "reason": f"no rows for snapshot_date={snap}", "rows": 0}
    return {
        "available": True,
        "rows": rows,
        "distinct_codes": _one(con, "SELECT COUNT(DISTINCT code) FROM stock_industry WHERE snapshot_date=?",
                               (snap,)),
        "sw_l1_not_null": _one(con, "SELECT COUNT(*) FROM stock_industry "
                                    "WHERE snapshot_date=? AND sw_l1 IS NOT NULL", (snap,)),
        "tdx_industry_codes": _one(con, "SELECT COUNT(DISTINCT tdx_industry_code) FROM stock_industry "
                                        "WHERE snapshot_date=? AND tdx_industry_code IS NOT NULL", (snap,)),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(DEFAULT_DB))
    ap.add_argument("--target", default=DEFAULT_TARGET)
    ap.add_argument("--base-concept", default=DEFAULT_BASE_CONCEPT)
    ap.add_argument("--base-industry", default=DEFAULT_BASE_INDUSTRY)
    ap.add_argument("--expect-members", type=int, default=EXPECT_MEMBERS)
    ap.add_argument("--expect-industry", type=int, default=EXPECT_INDUSTRY)
    ap.add_argument("--json-out", default=None)
    a = ap.parse_args()

    con = sqlite3.connect(f"file:{a.db}?mode=ro", uri=True)
    try:
        c = concept_block(con, a.target)
        i = industry_block(con, a.target)

        # 去重成员 JOIN 行业（按约定去重；raw 保留多标签原样供对照）
        join_dedup = _one(con, """
            SELECT COUNT(*) FROM (
                SELECT DISTINCT c.code FROM concept_membership c
                JOIN stock_industry i ON c.code=i.code AND c.snapshot_date=i.snapshot_date
                WHERE c.snapshot_date=?)""", (a.target,))
        join_raw = _one(con, """
            SELECT COUNT(*) FROM concept_membership c
            JOIN stock_industry i ON c.code=i.code AND c.snapshot_date=i.snapshot_date
            WHERE c.snapshot_date=?""", (a.target,))

        diff = {}
        if c["available"] and _one(con, "SELECT COUNT(*) FROM concept_membership WHERE snapshot_date=?",
                                    (a.base_concept,)):
            diff = {
                "base": a.base_concept,
                "only_in_target": _one(con, """
                    SELECT COUNT(*) FROM (
                        SELECT DISTINCT code, block_code FROM concept_membership WHERE snapshot_date=?
                        EXCEPT
                        SELECT DISTINCT code, block_code FROM concept_membership WHERE snapshot_date=?)""",
                                        (a.target, a.base_concept)),
                "only_in_base": _one(con, """
                    SELECT COUNT(*) FROM (
                        SELECT DISTINCT code, block_code FROM concept_membership WHERE snapshot_date=?
                        EXCEPT
                        SELECT DISTINCT code, block_code FROM concept_membership WHERE snapshot_date=?)""",
                                      (a.base_concept, a.target)),
            }

        sw_lost = None
        new_codes = None
        new_industry_codes = None
        if i["available"] and _one(con, "SELECT COUNT(*) FROM stock_industry WHERE snapshot_date=?",
                                    (a.base_industry,)):
            # sw 丢失：基线有 sw_l1 的股票，目标日是否仍有
            sw_lost = _one(con, """
                SELECT COUNT(*) FROM (
                    SELECT DISTINCT code FROM stock_industry
                    WHERE snapshot_date=? AND sw_l1 IS NOT NULL
                    EXCEPT
                    SELECT DISTINCT code FROM stock_industry
                    WHERE snapshot_date=? AND sw_l1 IS NOT NULL)""", (a.base_industry, a.target))
            # 新增股票代码：目标日有、基线无的股票数（粗评「新增码 358」口径）
            new_codes = _one(con, """
                SELECT COUNT(*) FROM (
                    SELECT DISTINCT code FROM stock_industry WHERE snapshot_date=?
                    EXCEPT
                    SELECT DISTINCT code FROM stock_industry WHERE snapshot_date=?)""",
                              (a.target, a.base_industry))
            # 新增行业码：目标日有、基线无的 tdx_industry_code 数（辅助留档）
            new_industry_codes = _one(con, """
                SELECT COUNT(*) FROM (
                    SELECT DISTINCT tdx_industry_code FROM stock_industry
                    WHERE snapshot_date=? AND tdx_industry_code IS NOT NULL
                    EXCEPT
                    SELECT DISTINCT tdx_industry_code FROM stock_industry
                    WHERE snapshot_date=? AND tdx_industry_code IS NOT NULL)""", (a.target, a.base_industry))

        report = {
            "target": a.target,
            "db": str(a.db),
            "readonly_uri": True,
            "requests": 0,
            "concept": c,
            "industry": i,
            "join": {"rows_dedup": join_dedup, "rows_raw": join_raw},
            "diff_concept_vs_base": diff,
            "industry_sw_lost_vs_base": sw_lost,
            "industry_new_stocks_vs_base": new_codes,
            "industry_new_industry_codes_vs_base": new_industry_codes,
            "expect": {"concept_members": a.expect_members, "industry_rows": a.expect_industry},
            "matches_expect": bool(
                c.get("available") and i.get("available")
                and c["distinct_members"] == a.expect_members
                and i["rows"] == a.expect_industry),
        }
    finally:
        con.close()

    text = json.dumps(report, ensure_ascii=False, indent=2)
    print(text)
    if a.json_out:
        Path(a.json_out).write_text(text, encoding="utf-8")
    return 0 if report["matches_expect"] or not (c["available"] and i["available"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
