#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SL-DE-147 · 每周概念/行业 PIT 快照 · 隔离夹具测试（F1 交付件）

真实 sqlite 夹具 + 合成 parquet，端到端跑 ``scripts/slde147_weekly_snapshot.py``。
全部数据落 ``tmp_path``，不碰生产库、不写 data/、0 网络请求。

覆盖 27 例：跨周追加 / 同周幂等 / 半成功恢复 / 历史行不变 / 拒绝路径 / 白名单 / dry-run / repair。

source_tag 锚点规范（与脚本「写库口径」一致，自洽说明）：
  - ``concept_membership`` 主键 = (code, block_code, source_tag)，**不含 snapshot_date**；
    故 source_tag 必须随锚点唯一：``tdx_local_PIT1_c{源件数据日}_a{锚点日}``。
    同一源件数据日、连续两周锚点不同 → tag 不同 → 同 PK 不冲突，两行共存。
  - ``stock_industry`` 主键 = (code, snapshot_date)；source_tag 仅作版本标记，
    写入用 ``INSERT OR IGNORE``：同周重跑 / 半成功恢复只补缺失行，不因 PK 冲突整体失败。
  - 历史 snapshot_date 行只读不改；``--repair-anchor`` 只 UPDATE 本锚点内行业三列全空的孤儿行。

跑法：``.venv/bin/python -m pytest scripts/tests/test_slde147_weekly_snapshot.py -v``
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "slde147_weekly_snapshot.py"

# 合成源件固定 mtime = 2026-12-06（脚本 src_date 取 mtime，锚点须 >= 它）
SRC_MTIME = datetime(2026, 12, 6, 16, 0).timestamp()
LEGACY = "2026-12-01"   # 预置历史快照日
W1 = "2026-12-28"       # 第一周锚点
W2 = "2026-12-31"       # 第二周锚点（同源同数据日）
FUTURE = "2027-01-05"   # 用于 PIT 倒挂夹具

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


# --------------------------------------------------------------------------- 夹具
def _write_parquets(d: Path, concept=None, s2h=None) -> tuple[Path, Path]:
    concept = CONCEPT if concept is None else concept
    s2h = S2H if s2h is None else s2h
    cp = d / "concept.parquet"
    sp = d / "s2h.parquet"
    pd.DataFrame(
        [{"block": b, "code": {"block_code": bc, "stocks": list(s)}} for b, bc, s in concept]
    ).to_parquet(cp)
    pd.DataFrame([{"block": c, "code": t} for c, t in s2h]).to_parquet(sp)
    for p in (cp, sp):
        os.utime(p, (SRC_MTIME, SRC_MTIME))
    return cp, sp


def _build_db(d: Path, legacy: bool = True, future: bool = False) -> Path:
    db = d / "fixture.db"
    con = sqlite3.connect(db)
    con.executescript(
        """
        CREATE TABLE concept_membership (
            code TEXT NOT NULL, block_code TEXT NOT NULL, vendor TEXT, source_tag TEXT,
            snapshot_date TEXT, PRIMARY KEY (code, block_code, source_tag));
        CREATE TABLE stock_industry (
            code TEXT NOT NULL, tdx_industry_code TEXT, sw_industry_code TEXT,
            tdx_l1 TEXT, tdx_l2 TEXT, tdx_l3 TEXT, sw_l1 TEXT, sw_l2 TEXT, sw_l3 TEXT,
            source_tag TEXT, snapshot_date TEXT, PRIMARY KEY (code, snapshot_date));
        CREATE TABLE industry_tree (taxonomy TEXT, level INTEGER, code TEXT, name TEXT);
        """
    )
    con.executemany("INSERT INTO industry_tree VALUES ('TDXNHY',?,?,?)", TREE)
    if legacy:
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
            "VALUES (?,?,NULL,'行业A','行业A1','行业A1',?,?,?,'legacy',?)",
            [(c, t, a, b, dd, LEGACY) for c, t, a, b, dd in rows_i])
    if future:
        con.execute(
            "INSERT INTO concept_membership VALUES ('sz.999999','880999',NULL,'future',?)",
            (FUTURE,))
    con.commit()
    con.close()
    return db


@pytest.fixture
def env(tmp_path):
    cp, sp = _write_parquets(tmp_path)
    db = _build_db(tmp_path)
    return {"tmp": tmp_path, "cp": cp, "sp": sp, "db": db, "log": tmp_path / "logs"}


def run(env, snap, dry=False, extra=(), db=None):
    db = db or env["db"]
    cmd = [sys.executable, str(SCRIPT), "--db", str(db),
           "--concept-parquet", str(env["cp"]), "--s2h-parquet", str(env["sp"]),
           "--snapshot-date", snap, "--log-dir", str(env["log"]),
           "--snapshot-db", str(db)]
    cmd += ["--dry-run"] if dry else ["--write"]
    cmd += list(extra)
    return subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)


def q(db, sql, args=()):
    con = sqlite3.connect(db)
    try:
        return con.execute(sql, args).fetchall()
    finally:
        con.close()


def md5_rows(db, table, snap):
    con = sqlite3.connect(db)
    rows = con.execute(
        f"SELECT * FROM {table} WHERE snapshot_date=? ORDER BY 1,2,3", (snap,)).fetchall()
    con.close()
    h = hashlib.md5()
    for r in rows:
        h.update(repr(r).encode())
    return h.hexdigest(), len(rows)


def write_json(env, snap, extra=(), db=None):
    """跑一次 --write 并返回 (proc, report)。"""
    db = db or env["db"]
    out = env["tmp"] / f"report_{snap}.json"
    proc = run(env, snap, extra=tuple(extra) + ("--json-out", str(out)), db=db)
    report = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    return proc, report


# ------------------------------------------------------------------ A. 首周写入
def test_w1_write_exit0(env):
    proc = run(env, W1)
    assert proc.returncode == 0, proc.stderr


def test_w1_concept_rows(env):
    run(env, W1)
    assert q(env["db"], "SELECT COUNT(*) FROM concept_membership WHERE snapshot_date=?", (W1,))[0][0] == 5


def test_w1_industry_rows(env):
    run(env, W1)
    assert q(env["db"], "SELECT COUNT(*) FROM stock_industry WHERE snapshot_date=?", (W1,))[0][0] == 5


def test_w1_concept_tag(env):
    run(env, W1)
    tags = [r[0] for r in q(env["db"],
                            "SELECT DISTINCT source_tag FROM concept_membership WHERE snapshot_date=?", (W1,))]
    assert tags == ["tdx_local_PIT1_c20261206_a20261228"]


def test_w1_industry_tag_prefix(env):
    run(env, W1)
    tags = [r[0] for r in q(env["db"],
                            "SELECT DISTINCT source_tag FROM stock_industry WHERE snapshot_date=?", (W1,))]
    assert tags, "industry 应有行"
    assert all(t.startswith("tdx_local_PIT1_i20261206_a20261228") for t in tags), tags


def test_w1_history_unchanged(env):
    before = md5_rows(env["db"], "concept_membership", LEGACY)
    run(env, W1)
    assert md5_rows(env["db"], "concept_membership", LEGACY) == before


# ------------------------------------------------------------------ B. 跨周共存
def test_w2_cross_week_exit0(env):
    run(env, W1)
    proc = run(env, W2)
    assert proc.returncode == 0, proc.stderr


def test_w2_two_tags(env):
    run(env, W1)
    run(env, W2)
    tags = [r[0] for r in q(env["db"],
                            "SELECT DISTINCT source_tag FROM concept_membership WHERE snapshot_date=?", (W2,))]
    assert tags == ["tdx_local_PIT1_c20261206_a20261231"]


def test_w2_concept_rows_doubled(env):
    run(env, W1)
    run(env, W2)
    total = q(env["db"], "SELECT COUNT(*) FROM concept_membership")[0][0]
    assert total == 5 + 5 + 5, "legacy 5 + 两锚点各 5 行"


def test_w2_no_pk_conflict(env):
    """同一源件数据日、连续两周：concept 主键含 tag → 不冲突，两锚点各 5 行。"""
    run(env, W1)
    proc = run(env, W2)
    assert proc.returncode == 0, proc.stderr
    for snap in (W1, W2):
        assert q(env["db"], "SELECT COUNT(*) FROM concept_membership WHERE snapshot_date=?",
                 (snap,))[0][0] == 5


def test_w2_w1_tag_unchanged(env):
    run(env, W1)
    before = md5_rows(env["db"], "concept_membership", W1)
    run(env, W2)
    assert md5_rows(env["db"], "concept_membership", W1) == before


# ------------------------------------------------------------------ C. 同周幂等
def test_w3_rerun_exit0(env):
    run(env, W1)
    proc = run(env, W1)
    assert proc.returncode == 0, proc.stderr


def test_w3_rows_unchanged(env):
    run(env, W1)
    n1 = (q(env["db"], "SELECT COUNT(*) FROM concept_membership")[0][0],
          q(env["db"], "SELECT COUNT(*) FROM stock_industry")[0][0])
    run(env, W1)
    n2 = (q(env["db"], "SELECT COUNT(*) FROM concept_membership")[0][0],
          q(env["db"], "SELECT COUNT(*) FROM stock_industry")[0][0])
    assert n1 == n2 == (10, 10)  # legacy 5 + 本锚点 5，重跑不增行


def test_w3_history_md5_unchanged(env):
    run(env, W1)
    before = md5_rows(env["db"], "stock_industry", W1)
    run(env, W1)
    assert md5_rows(env["db"], "stock_industry", W1) == before


def test_w3_idempotent_flag(env):
    run(env, W1)
    _, rep = write_json(env, W1)
    assert rep["idempotent_skip"] == {"concept_membership": True, "stock_industry": True}


# ------------------------------------------------------------------ D. 半成功恢复
def test_half_success_partial_delete(env):
    """模拟半成功：写入后删掉本锚点部分行，重跑应只补缺失行。"""
    run(env, W1)
    con = sqlite3.connect(env["db"])
    con.execute("DELETE FROM concept_membership WHERE snapshot_date=? AND code='sz.000001'", (W1,))
    con.execute("DELETE FROM stock_industry WHERE snapshot_date=? AND code IN ('sz.000001','sh.600000')", (W1,))
    con.commit()
    con.close()
    assert q(env["db"], "SELECT COUNT(*) FROM concept_membership WHERE snapshot_date=?", (W1,))[0][0] == 4


def test_half_success_repair(env):
    test_half_success_partial_delete(env)
    proc = run(env, W1)
    assert proc.returncode == 0, proc.stderr
    assert q(env["db"], "SELECT COUNT(*) FROM concept_membership WHERE snapshot_date=?", (W1,))[0][0] == 5
    assert q(env["db"], "SELECT COUNT(*) FROM stock_industry WHERE snapshot_date=?", (W1,))[0][0] == 5


def test_half_success_no_dup(env):
    test_half_success_partial_delete(env)
    run(env, W1)
    dup = q(env["db"], "SELECT code, block_code, source_tag, COUNT(*) c FROM concept_membership "
                       "GROUP BY 1,2,3 HAVING c>1")
    assert dup == [], dup


def test_half_success_history_unchanged(env):
    test_half_success_partial_delete(env)
    before = md5_rows(env["db"], "stock_industry", LEGACY)
    run(env, W1)
    assert md5_rows(env["db"], "stock_industry", LEGACY) == before


# ------------------------------------------------------------------ E. 历史行不变
def test_history_md5_across_weeks(env):
    run(env, W1)
    before = md5_rows(env["db"], "concept_membership", LEGACY)
    run(env, W2)
    assert md5_rows(env["db"], "concept_membership", LEGACY) == before


def test_history_rows_count(env):
    run(env, W1)
    run(env, W2)
    assert q(env["db"], "SELECT COUNT(*) FROM concept_membership WHERE snapshot_date=?", (LEGACY,))[0][0] == 5
    assert q(env["db"], "SELECT COUNT(*) FROM stock_industry WHERE snapshot_date=?", (LEGACY,))[0][0] == 5


def test_history_tag_unchanged(env):
    run(env, W1)
    tags = [r[0] for r in q(env["db"],
                            "SELECT DISTINCT source_tag FROM stock_industry WHERE snapshot_date=?", (LEGACY,))]
    assert tags == ["legacy"]


# ------------------------------------------------------------------ F. 拒绝路径
def test_reject_source_after_anchor(env):
    """源件 mtime(2026-12-06) 晚于锚点(2026-12-01) → 拒绝。"""
    proc = run(env, LEGACY)
    assert proc.returncode == 3, proc.stderr
    assert q(env["db"], "SELECT COUNT(*) FROM concept_membership")[0][0] == 5


def test_reject_pit_inversion(env):
    fdir = env["tmp"] / "future"
    fdir.mkdir()
    db = _build_db(fdir, future=True)
    proc = run(env, W1, db=db)
    assert proc.returncode == 3, proc.stderr
    assert q(db, "SELECT COUNT(*) FROM concept_membership WHERE snapshot_date=?", (W1,))[0][0] == 0


def test_reject_industry_degradation(env):
    """基线 5 行全覆盖，新源只 1 行 → 覆盖 <98% → 拒绝（脚本 exit 4）。"""
    cp, sp = _write_parquets(env["tmp"], s2h=[("000001.SZ", "T1001")])
    env2 = dict(env, cp=cp, sp=sp)
    proc = run(env2, W1)
    assert proc.returncode == 4, proc.stderr
    assert q(env["db"], "SELECT COUNT(*) FROM stock_industry WHERE snapshot_date=?", (W1,))[0][0] == 0


def test_reject_concept_degradation(env):
    cp, sp = _write_parquets(env["tmp"], concept=[("概念A", "880501", ["000001.SZ"])])
    env2 = dict(env, cp=cp, sp=sp)
    proc = run(env2, W1)
    assert proc.returncode == 4, proc.stderr
    assert q(env["db"], "SELECT COUNT(*) FROM concept_membership WHERE snapshot_date=?", (W1,))[0][0] == 0


# ------------------------------------------------------------------ G. 白名单 / dry-run
def test_whitelist_scan(env):
    proc = run(env, W1)
    assert proc.returncode == 0
    _, rep = write_json(env, W1)
    assert rep["writes_sql"], rep
    for w in rep["writes_sql"]:
        assert any(t in w for t in ("concept_membership", "stock_industry")), w


def test_dry_run_no_write(env):
    proc = run(env, W1, dry=True)
    assert proc.returncode == 0, proc.stderr
    assert q(env["db"], "SELECT COUNT(*) FROM concept_membership")[0][0] == 5  # 只有 legacy


def test_dry_run_json_fields(env):
    out = env["tmp"] / "dry.json"
    proc = run(env, W1, dry=True, extra=("--json-out", str(out)))
    assert proc.returncode == 0
    rep = json.loads(out.read_text(encoding="utf-8"))
    assert rep["src_dates"] == {"concept": "2026-12-06", "stock_to_hy": "2026-12-06"}
    assert rep["concept_rows"] == 5 and rep["industry_rows"] == 5
    assert rep["requests"] == 0


# ------------------------------------------------------------------ H. repair
def test_repair_anchor_orphan(env):
    """预置本锚点行业三列全空的孤儿行，--repair-anchor 应原地补全（不新增行）。"""
    con = sqlite3.connect(env["db"])
    con.execute(
        "INSERT INTO stock_industry (code,tdx_industry_code,sw_industry_code,tdx_l1,tdx_l2,tdx_l3,"
        "sw_l1,sw_l2,sw_l3,source_tag,snapshot_date) "
        "VALUES ('sz.000001','T1001',NULL,NULL,NULL,NULL,NULL,NULL,NULL,'attempt1_placeholder',?)", (W1,))
    con.commit()
    con.close()
    proc, rep = write_json(env, W1, extra=("--repair-anchor",))
    assert proc.returncode == 0, proc.stderr
    assert rep["repair"] is True
    assert rep["orphan_rows_at_anchor"] == 1
    rows = q(env["db"], "SELECT source_tag, tdx_l1 FROM stock_industry WHERE snapshot_date=? AND code='sz.000001'",
             (W1,))
    assert rows and rows[0][1] == "行业A"
    assert rows[0][0].startswith("tdx_local_PIT1_i")
