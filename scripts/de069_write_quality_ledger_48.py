#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DS-DE-069 · 48 只 NO_GBBQ_RECORD 补登 quality_ledger（DS-DE-008 六步写库）

授权：虚拟团队/流转/架构授权-48只NO_GBBQ_RECORD补登quality_ledger-架构.md §四（2026-11-17 11:4x）
派单：虚拟团队/流转/派单-DS-DE-069-48只NO_GBBQ_RECORD补登quality_ledger-数据工程.md

字段口径（架构裁定锁定，本脚本不得自改）：
  code       = 逐票取自 data/adjfactor_48norecord_verify.csv
  trade_date = NULL
  issue_type = 'NO_GBBQ_RECORD'   （新设枚举，不复用 adjfactor_backfill*）
  detail     = 'COMPUTABILITY:NO_GBBQ_RECORD@gbbq_full_history_zero'
  resolved   = 0
  level_tag  = 'advice'

幂等实现说明（实测事实，见交付文档瑕疵 F-2）：
  quality_ledger 无任何二级索引（PRAGMA index_list 为空），code 非主键（主键为 id），
  故 INSERT OR REPLACE 不会触发替换、等效纯追加 → 重复执行会重复插入 48 行。
  因此本脚本幂等实现 = 同一事务内先 DELETE 掉「issue_type='NO_GBBQ_RECORD' 且 code ∈ 48清单」
  的行（初次为 0 行，绝不触既有 581 行——既有行 issue_type 为 adjfactor_backfill*），再 INSERT 48 行。

用法：
  # ① 逐表指纹（只读）
  python scripts/de069_write_quality_ledger_48.py fingerprint --db data/fusiontrader.db --out data/de069/fingerprint_before_de069.json
  # ② 写入 48 行（可选 --dry-run 只看 SQL 不执行）
  python scripts/de069_write_quality_ledger_48.py insert --db <库路径> [--dry-run]
  # ③ 验收自检
  python scripts/de069_write_quality_ledger_48.py verify --db <库路径>
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import pickle
import sqlite3
import sys
from datetime import datetime, timedelta, timezone

CST = timezone(timedelta(hours=8))
ROOT = r"D:\文档\WorkBuddy\FusionTrader"
CSV_PATH = os.path.join(ROOT, "data", "adjfactor_48norecord_verify.csv")

ISSUE_TYPE = "NO_GBBQ_RECORD"
DETAIL = "COMPUTABILITY:NO_GBBQ_RECORD@gbbq_full_history_zero"
LEVEL_TAG = "advice"
RESOLVED = 0

BASE_COUNT_EXPECT = 581
AFTER_COUNT_EXPECT = 629


def now_ts() -> str:
    return datetime.now(CST).isoformat(timespec="seconds")


def load_codes() -> list[str]:
    with open(CSV_PATH, encoding="utf-8-sig") as f:
        codes = [r["code"].strip() for r in csv.DictReader(f) if r.get("code", "").strip()]
    assert len(codes) == 48, f"清单行数异常：{len(codes)}"
    assert len(set(codes)) == 48, "清单存在重复 code"
    assert "sh.600006" not in codes, "清单误含 sh.600006（属 DS-DE-047 可计算类，不得混同）"
    return codes


def connect_ro(path: str) -> sqlite3.Connection:
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=60)
    con.execute("PRAGMA query_only=1")
    return con


def connect_rw(path: str) -> sqlite3.Connection:
    con = sqlite3.connect(path, timeout=120)
    con.execute("PRAGMA journal_mode=DELETE")
    con.execute("PRAGMA synchronous=FULL")
    return con


def user_tables(con: sqlite3.Connection) -> list[str]:
    return [r[0] for r in con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]


def table_fingerprint(con: sqlite3.Connection, table: str, chunk: int = 200_000) -> dict:
    """行数 + 全行内容 md5（按 rowid 顺序，pickle 分块哈希，类型稳定）。"""
    n = con.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
    h = hashlib.md5()
    cur = con.execute(f'SELECT * FROM "{table}" ORDER BY rowid')
    while True:
        rows = cur.fetchmany(chunk)
        if not rows:
            break
        h.update(pickle.dumps(rows, protocol=4))
    return {"rows": n, "md5": h.hexdigest()}


def fingerprint_db(path: str, note: str = "") -> dict:
    con = connect_ro(path)
    try:
        out = {
            "as_of": now_ts(),
            "db": path,
            "note": note,
            "tables": {},
        }
        for t in user_tables(con):
            out["tables"][t] = table_fingerprint(con, t)
        return out
    finally:
        con.close()


def cmd_fingerprint(args) -> int:
    fp = fingerprint_db(args.db, args.note or "")
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(fp, f, ensure_ascii=False, indent=2)
    print(f"[fingerprint] {args.db} -> {args.out}")
    print(f"  tables={len(fp['tables'])} quality_ledger.rows="
          f"{fp['tables'].get('quality_ledger', {}).get('rows')}")
    return 0


def build_sql() -> tuple[str, str, list[tuple]]:
    codes = load_codes()
    ph = ",".join("?" * len(codes))
    del_sql = f"DELETE FROM quality_ledger WHERE issue_type='{ISSUE_TYPE}' AND code IN ({ph})"
    ins_sql = ("INSERT INTO quality_ledger (ts, code, trade_date, issue_type, detail, resolved, level_tag) "
               "VALUES (?, ?, NULL, ?, ?, ?, ?)")
    return del_sql, ins_sql, [(c,) for c in codes]


def cmd_insert(args) -> int:
    codes = load_codes()
    ts = datetime.now(CST).replace(tzinfo=None).isoformat(timespec="microseconds")
    con = connect_ro(args.db) if args.dry_run else connect_rw(args.db)
    try:
        cur = con.cursor()
        before = cur.execute("SELECT COUNT(*) FROM quality_ledger").fetchone()[0]
        existing_newenum = cur.execute(
            f"SELECT COUNT(*) FROM quality_ledger WHERE issue_type='{ISSUE_TYPE}'").fetchone()[0]
        print(f"[insert] db={args.db}  quality_ledger before={before}  "
              f"existing NO_GBBQ_RECORD rows={existing_newenum}")
        if before != BASE_COUNT_EXPECT and existing_newenum == 0:
            print(f"  ⚠️ 基线非 {BASE_COUNT_EXPECT}（实测 {before}），请人工确认后再写", flush=True)

        del_sql, ins_sql, params = build_sql()
        print(f"[insert] SQL1: {del_sql}")
        print(f"[insert] SQL2: {ins_sql}")
        print(f"[insert] rows to insert: {len(codes)}, batch ts={ts}")
        if args.dry_run:
            print("[insert] --dry-run：不执行、不提交")
            return 0

        cur.execute("BEGIN IMMEDIATE")
        removed = cur.execute(del_sql, [p[0] for p in params]).rowcount
        for (code,) in params:
            cur.execute(ins_sql, (ts, code, ISSUE_TYPE, DETAIL, RESOLVED, LEVEL_TAG))
        con.commit()

        after = cur.execute("SELECT COUNT(*) FROM quality_ledger").fetchone()[0]
        new_cnt = cur.execute(
            f"SELECT COUNT(*) FROM quality_ledger WHERE issue_type='{ISSUE_TYPE}'").fetchone()[0]
        print(f"[insert] done. deleted(idempotent guard)={removed} "
              f"quality_ledger {before} -> {after}  NO_GBBQ_RECORD rows={new_cnt}")
        if after != AFTER_COUNT_EXPECT:
            print(f"  ❌ 目标行数 {AFTER_COUNT_EXPECT} 未达成（实测 {after}）", flush=True)
            return 2
        return 0
    finally:
        con.close()


def cmd_verify(args) -> int:
    """验收自检：五项（六项中④⑤由留痕/回写文档判定）。"""
    codes = load_codes()
    con = connect_ro(args.db)
    ok = True
    try:
        cur = con.cursor()
        total = cur.execute("SELECT COUNT(*) FROM quality_ledger").fetchone()[0]
        print(f"[1] quality_ledger 总行数 = {total} (期望 {AFTER_COUNT_EXPECT})",
              "PASS" if total == AFTER_COUNT_EXPECT else "FAIL")
        ok &= total == AFTER_COUNT_EXPECT

        rows = cur.execute(
            "SELECT code, trade_date, issue_type, detail, resolved, level_tag FROM quality_ledger "
            f"WHERE issue_type='{ISSUE_TYPE}' ORDER BY code").fetchall()
        got = [r[0] for r in rows]
        same = sorted(got) == sorted(codes)
        print(f"[2] NO_GBBQ_RECORD 行数 = {len(rows)} / code 与清单一致 = {same}")
        ok &= (len(rows) == 48 and same)

        bad = [r for r in rows if not (
            r[1] is None and r[2] == ISSUE_TYPE and r[3] == DETAIL
            and r[4] == RESOLVED and r[5] == LEVEL_TAG)]
        print(f"[3] 字段逐值符合裁定 = {'PASS' if not bad else 'FAIL'} (异常 {len(bad)} 行)")
        for b in bad[:5]:
            print("     ", b)
        ok &= not bad

        legacy = cur.execute(
            "SELECT COUNT(*) FROM quality_ledger WHERE issue_type!='NO_GBBQ_RECORD'").fetchone()[0]
        print(f"[4] 既有非本单行数 = {legacy} (期望 581)", "PASS" if legacy == 581 else "FAIL")
        ok &= legacy == 581

        adj_null = cur.execute(
            f"SELECT COUNT(*) FROM stock_daily WHERE code IN ({','.join('?'*48)}) AND adj_factor IS NOT NULL",
            codes).fetchone()[0]
        print(f"[5] 48 只 adj_factor IS NOT NULL 行数 = {adj_null} (期望 0，仍 NULL)", 
              "PASS" if adj_null == 0 else "FAIL")
        ok &= adj_null == 0

        print("\n整体自检：", "PASS" if ok else "FAIL")
        return 0 if ok else 3
    finally:
        con.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("fingerprint")
    p1.add_argument("--db", required=True)
    p1.add_argument("--out", required=True)
    p1.add_argument("--note", default="")
    p1.set_defaults(func=cmd_fingerprint)

    p2 = sub.add_parser("insert")
    p2.add_argument("--db", required=True)
    p2.add_argument("--dry-run", action="store_true")
    p2.set_defaults(func=cmd_insert)

    p3 = sub.add_parser("verify")
    p3.add_argument("--db", required=True)
    p3.set_defaults(func=cmd_verify)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
