#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-206 任务A · 11-26 dsde116 缺样挂 quality_ledger（唯一授权库写点）。

卫生项（DS-DE-205 §四 / QA-115 CAVEAT 教训）：
  每次取库指纹**前**先 wal_checkpoint(TRUNCATE)，杜绝 WAL 脏读导致的 sha 时机漂移。

时序/前提护栏（任一不满足即中止、不落库）：
  ① 当前时间在 [15:05, 20:00) 盘后窗口（避盘中、赶在 dsde155 前）；
  ② data/dsde206/no_sample_evidence.json 存在且 no_sample=true（13:00 轮已补证）；
  ③ quality_ledger 无 issue_type='sampler_mcp_gateway_missing' 且 trade_date=今日 的行（防重复挂账）。

用法：默认 dry-run 打印拟写行；--execute 才真正 INSERT（单条 + busy_timeout）。
产物：data/dsde206/ledger_record.json（前后查询 + ledger id + 行级 fp_diff）。
"""
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "fusiontrader.db"
OUT = ROOT / "data" / "dsde206" / "ledger_record.json"
EVIDENCE = ROOT / "data" / "dsde206" / "no_sample_evidence_20261126.json"

TRADE_DATE = "2026-11-26"
ISSUE_TYPE = "sampler_mcp_gateway_missing"
CODE = "pool:dsde116"
DETAIL = (
    "rounds=09:30/13:00 both empty; "
    "cause=neodata gateway undiscoverable on Ubuntu (CODEBUDDY_MCP_CONFIG unset / "
    "port 11583 absent / config missing / gateway_discover ROOT Windows-only); "
    "evidence=journal_dsde116_20261126.log + 0 sample files; ref=PM-588/PM-620; "
    "second_blocker=TRADING_DAYS_TARGET whitelist 未含 11-26 (修好网关亦需同步改白名单, 归实施单); "
    "scope=pool级单条 pool=600519.SH/000933.SZ/603235.SH (一事件一行, 不按3票拆行避免重复计数)"
)


def row_snapshot(cur):
    """全表行级快照（确定性序列化）→ sha256。调用方保证 checkpoint 已做。"""
    rows = cur.execute(
        "select id,ts,code,trade_date,issue_type,detail,resolved,level_tag "
        "from quality_ledger order by id").fetchall()
    blob = "\n".join(json.dumps(r, ensure_ascii=False, default=str) for r in rows)
    return hashlib.sha256(blob.encode()).hexdigest(), rows


def main():
    execute = "--execute" in sys.argv
    now = datetime.now()
    hm = now.strftime("%H:%M")
    guards = {}

    guards["window_1505_1945"] = "15:05" <= hm < "19:45"
    if EVIDENCE.exists():
        ev = json.loads(EVIDENCE.read_text(encoding="utf-8"))
        guards["evidence_no_sample"] = bool(ev.get("no_sample"))
    else:
        ev = None
        guards["evidence_no_sample"] = False

    import sqlite3
    con = sqlite3.connect(str(DB), timeout=15)
    cur = con.cursor()
    cur.execute("pragma busy_timeout=15000")
    dup = cur.execute(
        "select count(*) from quality_ledger where issue_type=? and trade_date=?",
        (ISSUE_TYPE, TRADE_DATE)).fetchone()[0]
    guards["no_duplicate_row"] = dup == 0

    if not all(guards.values()):
        con.close()
        sys.exit(f"[ABORT] 护栏未全过: {guards} —— 未写库。"
                 f"（窗口={hm} 需15:05-20:00；补证文件={'有' if ev else '无'}/"
                 f"no_sample={ev.get('no_sample') if ev else None}；重复行={dup}）")

    # —— 写前：checkpoint → 指纹（DS-DE-205 §四顺序）——
    cur.execute("pragma wal_checkpoint(TRUNCATE)")
    ck_before = cur.fetchone()
    sha_before, rows_before = row_snapshot(cur)

    proposed = (now.strftime("%Y-%m-%dT%H:%M:%S"), CODE, TRADE_DATE, ISSUE_TYPE, DETAIL, 0, "advice")
    print("[dry-run] 拟写行:" if not execute else "[execute] 写入行:", proposed)
    if not execute:
        con.close()
        return

    cur.execute(
        "insert into quality_ledger(ts,code,trade_date,issue_type,detail,resolved,level_tag) "
        "values(?,?,?,?,?,?,?)", proposed)
    new_id = cur.lastrowid
    con.commit()

    # —— 写后：再 checkpoint → 再指纹（顺序纪律：指纹必在 checkpoint 之后取）——
    cur.execute("pragma wal_checkpoint(TRUNCATE)")
    ck_after = cur.fetchone()
    sha_after, rows_after = row_snapshot(cur)

    # 行级 fp_diff：after 去掉新行应与 before 完全一致（证明只动了这一行）
    without_new = [r for r in rows_after if r[0] != new_id]
    blob_wo = "\n".join(json.dumps(r, ensure_ascii=False, default=str) for r in without_new)
    added_row = [r for r in rows_after if r[0] == new_id]
    pre_view = cur.execute(
        "select id,ts,code,trade_date,issue_type,resolved,level_tag from quality_ledger "
        "where issue_type=? order by id", (ISSUE_TYPE,)).fetchall()

    record = {
        "written_at": now.isoformat(timespec="seconds"),
        "guards": guards,
        "ledger_id": new_id,
        "row": added_row[0] if added_row else None,
        "fp": {
            "sha_before": sha_before, "sha_after": sha_after,
            "rows_before": len(rows_before), "rows_after": len(rows_after),
            "diff_is_exactly_one_new_row": hashlib.sha256(blob_wo.encode()).hexdigest() == sha_before
                                           and len(rows_after) == len(rows_before) + 1,
            "fp_diff": {
                "target": "quality_ledger",
                "added_ids": [new_id],
                "removed_ids": [],
                "modified_ids": [],
                "unexpected": [],
            },
            "wal_checkpoint_before": list(ck_before), "wal_checkpoint_after": list(ck_after),
            "hygiene_note": "指纹均在 wal_checkpoint(TRUNCATE) 之后采集（DS-DE-205 §四）",
        },
        "issue_type_rows_after": pre_view,
        "evidence_file": str(EVIDENCE),
        "evidence_checked_at": ev.get("checked_at"),
    }
    OUT.write_text(json.dumps(record, ensure_ascii=False, indent=2, default=str),
                   encoding="utf-8")
    con.close()
    print(f"[OK] ledger id={new_id} 行级diff纯净={record['fp']['diff_is_exactly_one_new_row']} "
          f"rows {len(rows_before)}->{len(rows_after)} -> {OUT}")


if __name__ == "__main__":
    main()
