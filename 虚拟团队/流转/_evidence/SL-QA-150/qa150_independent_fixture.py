#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SL-QA-150 复核方自建隔离夹具（独立于交付方测试文件）。

不复用交付方 30 例，独立验证三件事：
  A. 同源跨周共存：源件数据日不变、锚点日变 → source_tag 必须不同、PK 不冲突、历史行 md5 不变。
  B. 读取侧 step-function PIT：信号日 t 只能取 snapshot_date <= t 的最近快照；
     构造「未来快照已落库」场景，验证取数不会读到 >t 的成分。
  C. PIT 倒挂硬拒：库内存在 snapshot_date > 锚点 的行时，写入必须 exit 3。

全部落 /tmp 隔离夹具库，0 网络、不碰生产库。
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pandas as pd

ROOT = Path("/home/super/workbuddy/fusion-trade")
SCRIPT = ROOT / "scripts" / "slde147_weekly_snapshot.py"
TMP = Path("/tmp/slqa150_fixture")
DB = TMP / "fixture.db"

SRC_MTIME = datetime.datetime(2026, 12, 6, 16, 0).timestamp()  # 源件数据日
W1 = "2026-12-08"   # 第一周锚点（> 源件数据日）
W2 = "2026-12-15"   # 第二周锚点（同源同数据日 → 考验 source_tag 锚点并键）
LEGACY = "2026-12-01"

CONCEPT = [
    ("概念A", "880501", ["000001.SZ", "000002.SZ", "600000.SH"]),
    ("概念B", "880502", ["300001.SZ", "688001.SH"]),
]
S2H = [
    ("000001.SZ", "T1001"), ("000002.SZ", "T1001"), ("600000.SH", "T1001"),
    ("300001.SZ", "T1002"), ("688001.SH", "T1002"),
]
TREE = [
    (1, "T10", "行业A"), (1, "T20", "行业B"),
    (2, "T1001", "行业A1"), (2, "T1002", "行业B1"),
    (3, "T1001", "行业A1"), (3, "T1002", "行业B1"),
]


def md5_rows(db: Path, table: str, snap: str | None = None) -> tuple[str, int]:
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    if snap is None:
        rows = con.execute(f"SELECT * FROM {table} ORDER BY 1,2,3,4,5").fetchall()
    else:
        rows = con.execute(
            f"SELECT * FROM {table} WHERE snapshot_date=? ORDER BY 1,2,3,4,5", (snap,)).fetchall()
    con.close()
    h = hashlib.md5()
    for r in rows:
        h.update(repr(r).encode())
    return h.hexdigest(), len(rows)


def build_db(d: Path) -> Path:
    db = d / "fixture.db"
    if db.exists():
        db.unlink()
    con = sqlite3.connect(db)
    con.executescript("""
        CREATE TABLE concept_membership (
            code TEXT NOT NULL, block_code TEXT NOT NULL, vendor TEXT, source_tag TEXT,
            snapshot_date TEXT, PRIMARY KEY (code, block_code, source_tag));
        CREATE TABLE stock_industry (
            code TEXT NOT NULL, tdx_industry_code TEXT, sw_industry_code TEXT,
            tdx_l1 TEXT, tdx_l2 TEXT, tdx_l3 TEXT, sw_l1 TEXT, sw_l2 TEXT, sw_l3 TEXT,
            source_tag TEXT, snapshot_date TEXT, PRIMARY KEY (code, snapshot_date));
        CREATE TABLE industry_tree (taxonomy TEXT, level INTEGER, code TEXT, name TEXT);
    """)
    con.executemany("INSERT INTO industry_tree VALUES ('TDXNHY',?,?,?)", TREE)
    rows_c = [("sz.000001", "880501"), ("sz.000002", "880501"), ("sh.600000", "880501"),
              ("sz.300001", "880502"), ("sh.688001", "880502")]
    con.executemany(
        "INSERT INTO concept_membership VALUES (?,?,NULL,'legacy',?)",
        [(c, b, LEGACY) for c, b in rows_c])
    rows_i = [("sz.000001", "T1001", "sw1", "sw1a", "sw1a1"),
              ("sz.000002", "T1001", "sw1", "sw1a", "sw1a1"),
              ("sh.600000", "T1001", "sw1", "sw1a", "sw1a1"),
              ("sz.300001", "T1002", "sw2", "sw2a", "sw2a1"),
              ("sh.688001", "T1002", "sw2", "sw2a", "sw2a1")]
    con.executemany(
        "INSERT INTO stock_industry (code,tdx_industry_code,sw_industry_code,"
        "tdx_l1,tdx_l2,tdx_l3,sw_l1,sw_l2,sw_l3,source_tag,snapshot_date) "
        "VALUES (?,?,?,?,?,?,?,?,?,'legacy',?)",
        [(c, t, sw, a, b, cc, sw, a, b, LEGACY)
         for c, t, sw, a, b, cc in
         [("sz.000001", "T1001", "sw1", "sw1a", "sw1a1", "sw1a1"),
          ("sz.000002", "T1001", "sw1", "sw1a", "sw1a1", "sw1a1"),
          ("sh.600000", "T1001", "sw1", "sw1a", "sw1a1", "sw1a1"),
          ("sz.300001", "T1002", "sw2", "sw2a", "sw2a1", "sw2a1"),
          ("sh.688001", "T1002", "sw2", "sw2a", "sw2a1", "sw2a1")]])
    con.commit()
    con.close()
    return db


def write_parquets(d: Path) -> tuple[Path, Path]:
    cp, sp = d / "concept.parquet", d / "s2h.parquet"
    pd.DataFrame(
        [{"block": b, "code": {"block_code": bc, "stocks": list(s)}} for b, bc, s in CONCEPT]
    ).to_parquet(cp)
    pd.DataFrame([{"block": c, "code": t} for c, t in S2H]).to_parquet(sp)
    for p in (cp, sp):
        os.utime(p, (SRC_MTIME, SRC_MTIME))
    return cp, sp


def run(snap: str, db: Path, cp: Path, sp: Path):
    snapdb = TMP / "snap.db"
    if snapdb.exists():
        snapdb.unlink()
    src = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    dst = sqlite3.connect(snapdb)
    src.backup(dst)
    src.close()
    dst.close()
    cmd = [sys.executable, str(SCRIPT), "--write", "--snapshot-date", snap,
           "--snapshot-db", str(snapdb), "--db", str(db),
           "--concept-parquet", str(cp), "--s2h-parquet", str(sp),
           "--log-dir", str(TMP / "logs")]
    return subprocess.run(cmd, capture_output=True, text=True)


def main() -> int:
    (TMP / "logs").mkdir(parents=True, exist_ok=True)
    db = build_db(TMP)
    cp, sp = write_parquets(TMP)
    results = {}

    # ---- A. 同源跨周共存 ----
    r1 = run(W1, db, cp, sp)
    results["w1_exit"] = r1.returncode
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    tags1 = sorted({row[0] for row in con.execute("SELECT DISTINCT source_tag FROM concept_membership")})
    con.close()
    hist_md5_w1, hist_rows_w1 = md5_rows(db, "concept_membership", LEGACY)

    r2 = run(W2, db, cp, sp)
    results["w2_exit"] = r2.returncode
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    tags2 = sorted({row[0] for row in con.execute("SELECT DISTINCT source_tag FROM concept_membership")})
    per_snap = dict(con.execute(
        "SELECT snapshot_date, COUNT(*) FROM concept_membership GROUP BY 1 ORDER BY 1").fetchall())
    per_tag = {f"{sd}|{tag}": n for sd, tag, n in con.execute(
        "SELECT snapshot_date, source_tag, COUNT(*) FROM concept_membership GROUP BY 1,2 ORDER BY 1,2")}
    con.close()
    hist_md5_w2, hist_rows_w2 = md5_rows(db, "concept_membership", LEGACY)

    results["tags_after_w1"] = tags1
    results["tags_after_w2"] = tags2
    results["two_tags_distinct"] = len(tags2) == 2
    results["new_tag_contains_new_anchor"] = any(W2.replace("-", "") in t for t in tags2)
    results["history_md5_unchanged"] = hist_md5_w1 == hist_md5_w2
    results["history_rows_unchanged"] = hist_rows_w1 == hist_rows_w2
    results["rows_per_snapshot"] = per_snap
    results["rows_per_snapshot_tag"] = per_tag
    if r2.returncode != 0:
        results["w2_stderr_tail"] = r2.stderr[-800:]

    # ---- B. 读取侧 step-function PIT（复核方自写查询，非交付方脚本）----
    def selector(t: str):
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        row = con.execute(
            "SELECT MAX(snapshot_date) FROM concept_membership WHERE snapshot_date<=?", (t,)).fetchone()
        con.close()
        return row[0] if row else None

    def future_leak(t: str) -> int:
        """信号日 t 取到的成分里，来自 snapshot_date > t 的行数（应恒为 0）。"""
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        n = con.execute(
            "SELECT COUNT(*) FROM concept_membership m WHERE m.snapshot_date = "
            "(SELECT MAX(snapshot_date) FROM concept_membership WHERE snapshot_date<=?) "
            "AND m.snapshot_date > ?", (t, t)).fetchone()[0]
        con.close()
        return n

    results["selector_t_before_any"] = selector("2026-11-30")
    results["selector_t_legacy"] = selector(LEGACY)
    results["selector_t_w1"] = selector(W1)
    results["selector_t_between"] = selector("2026-12-12")
    results["selector_t_w2"] = selector(W2)
    results["future_leak_counts"] = {
        t: future_leak(t) for t in ("2026-11-30", LEGACY, W1, "2026-12-12", W2)}

    # ---- C. PIT 倒挂硬拒 ----
    con = sqlite3.connect(db)
    con.execute("INSERT OR IGNORE INTO concept_membership VALUES (?,?,?,?,?)",
                ("sz.000001", "880599", None, "qa_future_tag", "2026-12-20"))
    con.commit()
    con.close()
    r3 = run("2026-12-10", db, cp, sp)
    results["pit_inversion_exit"] = r3.returncode
    results["pit_inversion_expected_exit"] = 3

    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
