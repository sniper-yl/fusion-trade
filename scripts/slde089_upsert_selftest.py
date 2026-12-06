#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SL-DE-090 · UPSERT 逻辑受控验证（副本库，不碰生产库）

用合成数据在三类场景验证 UPSERT 规则：
A) 主表无该行 → 应新增
B) 主表有行但 actual 为 NULL → 应覆盖并 change_count+1
C) 主表有 actual 但日期不一致 → 应覆盖 + change_count+1 + 落冲突
D) 主表有 actual 且日期一致 → 应跳过（不覆盖）
"""
import json
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

import pandas as pd

DB = r"D:\文档\WorkBuddy\FusionTrader\data\fusiontrader.db"
WORK = Path(r"D:\文档\WorkBuddy\FusionTrader\data\slde089")
WORK.mkdir(parents=True, exist_ok=True)

# 复用主脚本的 UPSERT 实现，确保测的就是生产用的同一段逻辑
import sys
sys.path.insert(0, r"D:\文档\WorkBuddy\FusionTrader\scripts")
from slde089_fetch_incremental import do_upsert, ensure_columns, load_existing
import db_snapshot  # DS-DE-277：写库前快照统一助手


def main():
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    test_db = WORK / f"upsert_test_{ts}.db"
    print(f"=== UPSERT 受控验证（合成数据，副本 {test_db.name}）===")

    # 用备份库做底，避免复制 3.7GB 生产库耗时——这里直接用备份
    backups = sorted(WORK.glob("backup_slde089_*.db"))
    if not backups:
        print("无备份库可用，退出")
        return
    src = backups[-1]
    print(f"  底库: {src.name}")
    db_snapshot.replica(src, test_db)

    conn = sqlite3.connect(str(test_db), timeout=60)
    conn.execute("PRAGMA busy_timeout=60000")
    try:
        conn.execute("begin immediate")
        ensure_columns(conn)
        existing = load_existing(conn)
        as_of = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # 构造四类合成场景
        cases = pd.DataFrame([
            # A: 主表无 → 新增（用不存在的票+期）
            {"code": "sh.999999", "name": "测试新增", "report_period": "20991231",
             "first_scheduled_date": "2099-10-01", "actual_disclosure_date": "2099-12-31"},
            # D: 主表有且日期一致 → 跳过（取真实存在的一行）
            {"code": "sh.601975", "name": "测试一致", "report_period": "20180331",
             "first_scheduled_date": "2018-04-28", "actual_disclosure_date": None},
        ])
        # B: 主表 actual 为 NULL → 填充（sh.688613/20260930 主表 actual 为 NULL）
        cases = pd.concat([cases, pd.DataFrame([{
            "code": "sh.688613", "name": "测试填充", "report_period": "20260930",
            "first_scheduled_date": "2026-10-31", "actual_disclosure_date": "2026-10-31"}])], ignore_index=True)
        # C: 主表有 actual 但日期不一致 → 覆盖 + 冲突（取真实有 actual 的一行）
        sample = conn.execute(
            "SELECT code, report_period, actual_disclosure_date FROM stock_disclosure_schedule "
            "WHERE actual_disclosure_date IS NOT NULL AND report_period='20241231' LIMIT 1").fetchone()
        if sample:
            cases = pd.concat([cases, pd.DataFrame([{
                "code": sample[0], "name": "测试冲突", "report_period": sample[1],
                "first_scheduled_date": "2024-04-01",
                "actual_disclosure_date": "2099-01-01"}])], ignore_index=True)

        print(f"  合成用例 {len(cases)} 条")
        ins, upd, skip, conf = do_upsert(conn, cases, existing, as_of)
        conn.commit()
        print(f"\n  结果: 新增={ins} 更新={upd} 跳过={skip} 冲突={len(conf)}")

        # 断言
        checks = []
        # A 新增
        a = conn.execute("SELECT change_count FROM stock_disclosure_schedule WHERE code='sh.999999' AND report_period='20991231'").fetchone()
        checks.append(("A 新增成功", a is not None and a[0] == 0))
        # B 填充
        b = conn.execute("SELECT actual_disclosure_date, change_count FROM stock_disclosure_schedule WHERE code='sh.688613' AND report_period='20260930'").fetchone()
        checks.append(("B NULL→填充 + change_count=1", b is not None and b[0] == "2026-10-31" and b[1] == 1))
        # C 冲突
        if sample:
            c = conn.execute("SELECT actual_disclosure_date, change_count FROM stock_disclosure_schedule WHERE code=? AND report_period=?", (sample[0], sample[1])).fetchone()
            checks.append(("C 日期不一致→覆盖 + change_count+1", c is not None and c[0] == "2099-01-01" and c[1] >= 1))
            checks.append(("C 冲突已记录", any(x["code"] == sample[0] for x in conf)))
        # D 一致跳过（sh.601975 主表 actual 为 NULL，实际会被填充 → 改用真实的"一致"行验证）
        same = conn.execute(
            "SELECT code, report_period, actual_disclosure_date FROM stock_disclosure_schedule "
            "WHERE actual_disclosure_date IS NOT NULL AND report_period='20241231' LIMIT 1 OFFSET 1").fetchone()
        if same:
            same_case = pd.DataFrame([{"code": same[0], "name": "测试跳过", "report_period": same[1],
                                       "first_scheduled_date": None, "actual_disclosure_date": same[2]}])
            ex2 = load_existing(conn)
            ins2, upd2, skip2, conf2 = do_upsert(conn, same_case, ex2, as_of)
            conn.commit()
            checks.append(("D 日期一致→跳过(不更新)", upd2 == 0 and skip2 == 1))

        print("\n  断言结果:")
        all_ok = True
        for name, ok in checks:
            print(f"    {'✅' if ok else '❌'} {name}")
            all_ok = all_ok and ok

        result = {
            "test_time": datetime.now().isoformat(timespec="seconds"),
            "test_db": str(test_db),
            "cases": len(cases),
            "inserted": ins, "updated": upd, "skipped": skip, "conflicts": len(conf),
            "checks": [{"name": n, "pass": bool(o)} for n, o in checks],
            "all_pass": all_ok,
            "conflict_samples": conf[:3],
        }
        out = WORK / f"upsert_test_result_{ts}.json"
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\n  结果落盘: {out}")
        print(f"  {'✅ 全部通过' if all_ok else '❌ 存在失败项'}")

    finally:
        conn.close()


if __name__ == "__main__":
    main()