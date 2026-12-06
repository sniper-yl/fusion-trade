#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-282 · sh.92xxxx → bj.92xxxx 北交所码前缀修正 — 数据工程

用户 2026-12-06 裁定「扩围修 4 表」（优先级 #1 高于派单 §七 字面）：
  误标实际在 4 表（PM §零 只查 3 表遗漏）：stock_industry(356) / concept_membership(2535) /
  stock_yjyg_report(991) / stock_pead_factor(991)。全库扫描确认无第 5 表。
  只修 stock_industry 会 CREATE 356 孤儿（违反 §一.4/§三-A④），故一并修 4 表。

守卫（对照 DS-DE-280 + DS-DE-199 教训）：
  - 写库前快照：db_snapshot.snapshot()（唯一合法路径，AGENTS 硬规矩 3）
  - SQL 白名单（ast 提取 UPDATE 字面量）：仅 4 条 UPDATE code 前缀；无 DELETE/DROP/REPLACE/ALTER
  - journal_mode ∈ {wal, delete}（只读 immutable 连接误报 delete，可写连接权威=wal）
  - 写前写后 checkpoint TRUNCATE（md5 对照前提：WAL fold 进主文件）
  - 仅 code 列变化证明：非 code 列「排序后签名」前后一致（与 code/行序无关，防改码假差异）
  - 申万列死线（280 延续）：stock_industry sw_* 列「排序后签名」前后一致
  - 禁增删行：每表行数前后不变
  - 无新孤儿：92 段孤儿改后 = 0（改前 335 全为 bj.92 未对齐 → 改后对齐清零）；总孤儿不增加
  - md5：写前（快照）/写后（现库）对照
用法：
  python -I scripts/dsde282_fix_92code_prefix.py --write       # 首次写库
  python -I scripts/dsde282_fix_92code_prefix.py --verify-only # 用已有快照补验证/evidence
"""
from __future__ import annotations

import ast
import hashlib
import json
import sqlite3
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "fusiontrader.db"
EV = ROOT / "data" / "dsde282"
sys.path.insert(0, str(ROOT / "scripts"))
from db_snapshot import snapshot  # noqa: E402

# 4 表（用户裁定扩围）：仅 code 列前缀 sh.92→bj.92。字面量 SQL（ast 白名单可提取，禁 f-string）
UPDATES = {
    "stock_industry": "UPDATE stock_industry SET code = 'bj.' || substr(code, 4) WHERE code LIKE 'sh.92%'",
    "concept_membership": "UPDATE concept_membership SET code = 'bj.' || substr(code, 4) WHERE code LIKE 'sh.92%'",
    "stock_yjyg_report": "UPDATE stock_yjyg_report SET code = 'bj.' || substr(code, 4) WHERE code LIKE 'sh.92%'",
    "stock_pead_factor": "UPDATE stock_pead_factor SET code = 'bj.' || substr(code, 4) WHERE code LIKE 'sh.92%'",
}
TABLES = list(UPDATES)
ALLOWED_SQL = set(UPDATES.values())
SW_COLS = ["sw_industry_code", "sw_l1", "sw_l2", "sw_l3"]  # 280 死线，禁动


def md5_file(p: Path) -> str:
    h = hashlib.md5()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _sig(rows: list) -> str:
    """排序后签名：与行序、排序键（含 code）无关；repr 使 TEXT/REAL 可比较。"""
    h = hashlib.md5()
    for r in sorted(repr(x) for x in rows):
        h.update(r.encode())
    return h.hexdigest()


def noncode_sig(con: sqlite3.Connection, t: str) -> tuple[int, str]:
    cols = [r[1] for r in con.execute(f'PRAGMA table_info("{t}")')]
    noncode = [c for c in cols if c != "code"]
    sel = ", ".join(f'"{c}"' for c in noncode)
    rows = con.execute(f'SELECT {sel} FROM "{t}"').fetchall()
    return len(rows), _sig(rows)


def sw_sig(con: sqlite3.Connection) -> str:
    sel = ", ".join(f'"{c}"' for c in SW_COLS)
    rows = con.execute(f'SELECT {sel} FROM stock_industry').fetchall()
    return _sig(rows)


def sh92_counts(con: sqlite3.Connection) -> dict:
    return {t: {
        "sh92": con.execute(f'SELECT COUNT(*) FROM "{t}" WHERE code LIKE \'sh.92%\'').fetchone()[0],
        "bj92": con.execute(f'SELECT COUNT(*) FROM "{t}" WHERE code LIKE \'bj.92%\'').fetchone()[0],
        "rows": con.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0],
    } for t in TABLES}


def orphan92(con: sqlite3.Connection) -> int:
    """92 段孤儿 = concept_membership 的 bj.92 码 ∉ stock_industry（改后应 =0）。"""
    si = set(r[0] for r in con.execute("SELECT code FROM stock_industry"))
    cm92 = set(r[0] for r in con.execute(
        "SELECT DISTINCT code FROM concept_membership WHERE code LIKE 'bj.92%'"))
    return len(cm92 - si)


def orphan_total(con: sqlite3.Connection) -> int:
    si = set(r[0] for r in con.execute("SELECT code FROM stock_industry"))
    cm = set(r[0] for r in con.execute("SELECT DISTINCT code FROM concept_membership"))
    return len(cm - si)


def sql_whitelist_scan(code_src: str) -> list[str]:
    """收集源码中全部 UPDATE 型字符串常量（UPDATES 字典值为字面量，ast 可提取）。"""
    tree = ast.parse(code_src)
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) \
                and node.value.strip().upper().startswith("UPDATE "):
            out.append(node.value)
    return out


def capture(con: sqlite3.Connection) -> dict:
    st = {"sh92": sh92_counts(con), "noncode": {}, "sw_sig": sw_sig(con),
          "orphan92": orphan92(con), "orphan_total": orphan_total(con)}
    for t in TABLES:
        n, sig = noncode_sig(con, t)
        st["noncode"][t] = {"rows": n, "sig": sig}
    return st


def verify(ev: dict, before: dict, after: dict) -> dict:
    checks = {}
    checks["sh92_zero"] = all(a["sh92"] == 0 for a in after["sh92"].values())
    checks["bj92_match"] = all(
        after["sh92"][t]["bj92"] == before["sh92"][t]["sh92"] + before["sh92"][t]["bj92"]
        for t in TABLES)
    checks["rows_unchanged"] = all(
        after["sh92"][t]["rows"] == before["sh92"][t]["rows"] for t in TABLES)
    checks["noncode_unchanged"] = all(
        after["noncode"][t]["sig"] == before["noncode"][t]["sig"] for t in TABLES)
    checks["sw_deadline"] = after["sw_sig"] == before["sw_sig"]
    checks["no_new_orphan92"] = after["orphan92"] == 0
    checks["orphan_not_increased"] = after["orphan_total"] <= before["orphan_total"]
    checks["md5_changed"] = ev["md5_before"] != ev["md5_after"]
    ev["checks"] = checks
    ev["verify"] = {"pass": all(checks.values()),
                    "fail_detail": [k for k, v in checks.items() if not v]}
    return ev


def main() -> int:
    verify_only = "--verify-only" in sys.argv
    write = "--write" in sys.argv
    EV.mkdir(parents=True, exist_ok=True)
    ev = {"scope": "4 tables (user-裁定扩围)", "mode": "verify_only" if verify_only else "write"}

    src = Path(__file__).read_text(encoding="utf-8")
    upd = sql_whitelist_scan(src)
    assert set(upd) == ALLOWED_SQL, f"SQL 白名单违规: {upd} allowed={sorted(ALLOWED_SQL)}"
    for s in upd:
        su = s.upper()
        for kw in ("DELETE FROM", "DROP TABLE", "REPLACE INTO", "ALTER TABLE",
                   "INSERT OR REPLACE", "INSERT OR IGNORE", "DROP INDEX"):
            assert kw not in su, f"危险子句 @ {s}"
    assert set(UPDATES.values()) <= ALLOWED_SQL
    ev["sql_whitelist"] = sorted(upd)
    ev["sql_whitelist_pass"] = True

    if verify_only:
        snaps = sorted(EV.glob("backup_dsde282_*.db"))
        assert snaps, "无快照可作改前参照"
        snap_path = snaps[-1]
        ev["snapshot"] = str(snap_path)
        ev["md5_before"] = md5_file(snap_path)
        ev["md5_after"] = md5_file(DB)
        con_b = sqlite3.connect(f"file:{snap_path}?mode=ro&immutable=1", uri=True)
        con_a = sqlite3.connect(f"file:{DB}?mode=ro&immutable=1", uri=True)
        before = capture(con_b)
        after = capture(con_a)
        con_b.close()
        con_a.close()
        ev["before"] = before
        ev["after"] = after
        ev = verify(ev, before, after)
    else:
        con = sqlite3.connect(str(DB), timeout=3)
        con.execute("PRAGMA busy_timeout = 45000")
        jm = con.execute("PRAGMA journal_mode").fetchone()[0]
        assert jm in ("wal", "delete"), f"journal_mode={jm}"
        ev["journal_mode"] = jm
        try:
            con.execute("BEGIN EXCLUSIVE")
            con.rollback()
            ev["no_active_writer"] = True
        except Exception as e:
            ev["no_active_writer"] = f"FAIL: {type(e).__name__}: {e}"
            print(json.dumps(ev, ensure_ascii=False, indent=2))
            return 1

        con.execute("PRAGMA wal_checkpoint(TRUNCATE)")  # fold pending WAL → md5_before 真实
        ev["md5_before"] = md5_file(DB)
        snap = snapshot(DB, EV, prefix="backup_dsde282", keep=2, verify=True)
        ev["snapshot"] = str(snap)
        before = capture(con)

        if not write:
            ev["mode"] = "preview"
            print(json.dumps(ev, ensure_ascii=False, indent=2))
            return 0

        n_upd = {}
        try:
            con.execute("BEGIN IMMEDIATE")
            for t, sql in UPDATES.items():
                n_upd[t] = con.execute(sql).rowcount
            con.commit()
            ev["updated"] = n_upd
        except Exception as e:
            con.rollback()
            ev["error"] = f"{type(e).__name__}: {e}"
            print(json.dumps(ev, ensure_ascii=False, indent=2))
            return 1
        ck = None
        for attempt in range(8):
            try:
                ck = con.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
                break
            except Exception as e:
                ev.setdefault("checkpoint_retries", []).append(f"{attempt}: {type(e).__name__}")
                time.sleep(10)
        ev["checkpoint"] = ck
        con.close()

        con_a = sqlite3.connect(f"file:{DB}?mode=ro&immutable=1", uri=True)
        after = capture(con_a)
        con_a.close()
        ev["md5_after"] = md5_file(DB)
        ev["before"] = before
        ev["after"] = after
        ev = verify(ev, before, after)

    (EV / "evidence_result.json").write_text(
        json.dumps(ev, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(ev, ensure_ascii=False, indent=2))
    return 0 if ev["verify"]["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
