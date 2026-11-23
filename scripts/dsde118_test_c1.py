#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-118 · C-1 单测：CNINFO 一手优先覆盖 + conflicts 留痕

场景（派单 §3.2 C-1 / 裁定 §四条款6）：同一主键 (code,report_period) 下
主表已有 actual=2026-10-31（东财转引），新管道记录 actual=2026-08-15（CNINFO 一手）。
断言：
1. UPDATE 后 actual_disclosure_date = CNINFO 值（2026-08-15）
2. conflicts 含该记录（date_mismatch）
3. 仅目标表变化，无其他表写入
4. source_tag 更新为 cninfo
对副本库操作，不触主库。
"""
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, r"D:\文档\WorkBuddy\FusionTrader\scripts")
import dsde118_disclosure_scheduler as S

TMP = Path(r"D:\文档\WorkBuddy\FusionTrader\data\dsde118\test_c1_tmp.db")


def main():
    if TMP.exists():
        TMP.unlink()
    con = sqlite3.connect(str(TMP))
    con.execute(f"""CREATE TABLE {S.TARGET_TABLE} (
        code TEXT, name TEXT, report_period TEXT, first_scheduled_date TEXT,
        actual_disclosure_date TEXT, source TEXT, source_tag TEXT, as_of TEXT,
        change_count INTEGER DEFAULT 0)""")
    # 主表已有：东财转引 actual=10-31
    con.execute(f"INSERT INTO {S.TARGET_TABLE} VALUES "
                "('sz.000001','平安银行','20260930','2026-10-28','2026-10-31',"
                "'eastmoney','eastmoney','2026-11-20 10:00:00',1)")
    con.commit()

    # 新管道记录：CNINFO 一手 actual=08-15，同主键
    records = [{"code": "sz.000001", "name": "平安银行", "report_period": "20260930",
                "first": "2026-10-28", "actual": "2026-08-15", "source_tag": "cninfo"}]
    existing = S.load_existing(con)
    as_of = S.now_as_of()
    ins, upd, skip, conflicts = S.do_upsert(con, records, existing, as_of)
    con.commit()

    row = con.execute(f"SELECT actual_disclosure_date, source_tag, change_count "
                      f"FROM {S.TARGET_TABLE} WHERE code='sz.000001' AND report_period='20260930'").fetchone()

    checks = {
        "updated==1": upd == 1,
        "actual_is_cninfo(2026-08-15)": row[0] == "2026-08-15",
        "source_tag_updated_to_cninfo": row[1] == "cninfo",
        "change_count_incremented": row[2] == 2,
        "conflicts_has_record": any(
            c["code"] == "sz.000001" and c["report_period"] == "20260930"
            and c["old_actual"] == "2026-10-31" and c["new_actual"] == "2026-08-15"
            and c["source"] == "cninfo" and c["reason"] == "date_mismatch"
            for c in conflicts),
    }
    # 仅目标表：本测试库只有目标表，验证无额外表被建/写
    tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
    checks["only_target_table"] = tables == [S.TARGET_TABLE]
    con.close()
    TMP.unlink()

    all_pass = all(checks.values())
    print("=== C-1 覆盖+conflicts 单测 ===")
    for k, v in checks.items():
        print(f"  [{'PASS' if v else 'FAIL'}] {k}")
    print(f"\n结论: {'✅ C-1 真覆盖+留痕 达标' if all_pass else '❌ 存在 FAIL'}")
    out = Path(r"D:\文档\WorkBuddy\FusionTrader\data\dsde118\test_c1_result.json")
    out.write_text(json.dumps({"checks": checks, "all_pass": all_pass,
                               "conflicts_sample": conflicts, "updated_row": row},
                              ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"留证: {out}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
