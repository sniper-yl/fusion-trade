"""DS-DEV-353 · 因子准入账务口径根治（O-1 is_latest 取数确定化 + O-2 admitted 判据改 registry）单测。

覆盖派单 §三-A（A1–A7）与 §三-B（R1–R6）全部判据：
  A1 新建空库 schema 与实库列对齐（factor_validation_results 30 列 / custom_factor_registry 4 列）
  A2 幂等迁移：缺列老库走 migrate_schema 不报错、不重复加列、不改既有数据，连跑两次一致
  A3 单一取数入口 select_latest_factor_validation（AR-068 §二 Q2 优先级 + as_of 前视 + hp 互斥）
  A4 写侧归档口径：archive_all_latest 只归档静态 gate1 行，不连带归档滚动行（共存前提）
  A5 admitted 判据改读 custom_factor_registry（空 registry → pending；registry 有行 → admitted；
     passed=1 的 040/144 不计入；caveat not calibrated 前置 → pending；返回词表仍二值）
  A6 factor_pool_scale.custom_count = COUNT(*) FROM custom_factor_registry（临时库可复跑）
  A7 不新增表内每因子唯一约束（源码反查 + 新建空库索引检查）
  R1–R6 反例（见各用例 docstring）

单测隔离：全部用 tmp_path 临时库（不写 data/ 生产库、不复制生产库到 data/）。
"""
from __future__ import annotations

import inspect
import os
import re
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.data import storage
from src.factors import admission, pipeline, validation_reader
from src.selection import engine

# 实库列集合（只读 PRAGMA 取证，2026-12-22；用于验收 A1/R5 的「列名集合逐一相等」）
_PROD_FV_COLS = [
    "id", "ts", "code", "factor", "ic", "rankic", "icir", "t_value", "ic_win_rate",
    "monotonicity", "ic_decay", "corr_ok", "passed", "gates", "source", "is_latest",
    "evaluation_method", "turnover_value", "net", "ic_recent", "ic_6m", "decay_note",
    "n_samples", "cross_section_periods", "min_period_n", "level_tag", "holding_period",
    "window_end", "decision_date",
]
_PROD_REG_COLS = ["name", "expr", "ts", "holding_period"]


def _new_db(tmp_path, name="new.db"):
    db = str(tmp_path / name)
    storage.init_schema(db)
    return db


def _cols(db, table):
    conn = sqlite3.connect(db)
    try:
        return [r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]
    finally:
        conn.close()


def _insert_fv(db, **kw):
    """按列名显式插入一行 factor_validation_results（默认值可被覆盖）。"""
    base = dict(ts="2026-11-24T11:49:28", code="CROSS_SECTION", factor="F", icir=0.5,
                source="post_close", is_latest=1, holding_period="h20",
                window_end="2026-11-04", decision_date=None, level_tag="advice")
    base.update(kw)
    cols = [c for c in base if c in set(_cols(db, "factor_validation_results"))]
    conn = sqlite3.connect(db)
    try:
        conn.execute(
            f"INSERT INTO factor_validation_results ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)})",
            [base[c] for c in cols])
        conn.commit()
    finally:
        conn.close()


def _set_pool_caveat(db, caveat, ts="2026-12-01T00:00:00"):
    conn = sqlite3.connect(db)
    conn.execute("INSERT INTO factor_pool_scale (ts,builtin_count,custom_count,total_count,caveat) VALUES (?,?,?,?,?)",
                 (ts, 23, 0, 23, caveat))
    conn.commit(); conn.close()


def _add_registry(db, name="gtja191_171", hp="h5"):
    conn = sqlite3.connect(db)
    conn.execute("INSERT INTO custom_factor_registry (name, expr, ts, holding_period) VALUES (?,?,?,?)",
                 (name, "close", "2026-12-19T02:35:36", hp))
    conn.commit(); conn.close()


# ===========================================================================
# A1 / R5：新建空库 schema 与实库列集合逐一相等
# ===========================================================================
def test_A1_new_db_schema_matches_prod_columns(tmp_path):
    db = _new_db(tmp_path)
    assert _cols(db, "factor_validation_results") == _PROD_FV_COLS
    assert _cols(db, "custom_factor_registry") == _PROD_REG_COLS
    # 4 列在且类型/默认值正确（level_tag NOT NULL DEFAULT 'advice'）
    conn = sqlite3.connect(db)
    info = {r[1]: r for r in conn.execute("PRAGMA table_info(factor_validation_results)").fetchall()}
    conn.close()
    assert info["level_tag"][3] == 1 and info["level_tag"][4] == "'advice'"
    assert info["holding_period"][2] == "TEXT"
    assert info["window_end"][2] == "TEXT"
    assert info["decision_date"][2] == "TEXT"


def test_R5_new_db_has_new_columns_and_registry_hp(tmp_path):
    db = _new_db(tmp_path, "r5.db")
    fv = _cols(db, "factor_validation_results")
    reg = _cols(db, "custom_factor_registry")
    for c in ("decision_date", "holding_period", "window_end", "level_tag"):
        assert c in fv, f"新建库 factor_validation_results 缺列 {c}"
    assert "holding_period" in reg


# ===========================================================================
# A2：幂等迁移（缺列老库 → 升级不报错、不重复加列、不改既有数据、连跑两次一致）
# ===========================================================================
def test_A2_idempotent_migration_old_db(tmp_path):
    db = str(tmp_path / "old.db")
    c = sqlite3.connect(db)
    c.executescript("""
    CREATE TABLE factor_validation_results (
        id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, code TEXT NOT NULL, factor TEXT NOT NULL,
        ic REAL, rankic REAL, icir REAL, t_value REAL, ic_win_rate REAL, monotonicity TEXT,
        ic_decay REAL, corr_ok INTEGER, passed INTEGER NOT NULL, gates TEXT,
        source TEXT NOT NULL DEFAULT 'post_close', is_latest INTEGER NOT NULL DEFAULT 1,
        evaluation_method TEXT, turnover_value REAL, net REAL, ic_recent REAL, ic_6m REAL,
        decay_note TEXT, n_samples INTEGER, cross_section_periods INTEGER, min_period_n INTEGER);
    INSERT INTO factor_validation_results (ts,code,factor,icir,passed,source)
        VALUES ('2026-01-01T00:00:00','X','f1',0.5,1,'post_close');
    CREATE TABLE custom_factor_registry (name TEXT PRIMARY KEY, expr TEXT NOT NULL, ts TEXT NOT NULL);
    INSERT INTO custom_factor_registry (name,expr,ts) VALUES ('f1','close','2026-01-01');
    """)
    c.commit(); c.close()

    storage.init_schema(db)          # 第一次升级（走 ALTER + passed NOT NULL 重建路径）
    cols1 = _cols(db, "factor_validation_results")
    rcols1 = _cols(db, "custom_factor_registry")
    c = sqlite3.connect(db); rows1 = c.execute("SELECT * FROM factor_validation_results").fetchall(); c.close()
    storage.init_schema(db)          # 第二次：幂等
    cols2 = _cols(db, "factor_validation_results")
    rcols2 = _cols(db, "custom_factor_registry")
    c = sqlite3.connect(db); rows2 = c.execute("SELECT * FROM factor_validation_results").fetchall(); c.close()

    assert cols1 == cols2 and rcols1 == rcols2
    assert cols2[-4:] == ["level_tag", "holding_period", "window_end", "decision_date"]
    assert "holding_period" in rcols2
    assert rows1 == rows2 and len(rows2) == 1, "迁移不得改既有数据"
    assert rows2[0][3] == "f1" and rows2[0][6] == 0.5 and rows2[0][12] == 1


# ===========================================================================
# A3 / R4 / R6：单一取数入口（唯一一行 + AR-068 优先级 + hp 互斥）
# ===========================================================================
def test_A3_single_latest_reader_picks_by_ar068_priority(tmp_path):
    db = _new_db(tmp_path, "a3.db")
    # 同 window_end 静态优先于滚动（ts 更新的滚动也不得覆盖静态）
    _insert_fv(db, factor="F1", ts="2026-11-24T11:49:28", icir=0.5281, source="post_close",
               window_end="2026-11-04", holding_period="h20")
    _insert_fv(db, factor="F1", ts="2026-11-25T10:04:16", icir=0.5222, source="rolling_cross_sectional",
               window_end="2026-11-04", holding_period="h20", decision_date="2026-11-20")
    row = validation_reader.select_latest_factor_validation(db, "F1", holding_period="h20", as_of="2026-12-01")
    assert row is not None and row["source"] == "post_close" and row["icir"] == 0.5281
    # window_end 大者优先（即便滚动 ts 更新）
    _insert_fv(db, factor="F2", ts="2026-11-24T11:49:28", icir=0.60, source="post_close",
               window_end="2026-11-04", holding_period="h20")
    _insert_fv(db, factor="F2", ts="2026-11-25T10:04:16", icir=0.99, source="rolling_icir",
               window_end="2026-09-29", holding_period="h20", decision_date="2026-10-30")
    row2 = validation_reader.select_latest_factor_validation(db, "F2", holding_period="h20", as_of="2026-12-01")
    assert row2["window_end"] == "2026-11-04" and row2["icir"] == 0.60
    # as_of 前视过滤：window_end > as_of 不取
    assert validation_reader.select_latest_factor_validation(db, "F2", holding_period="h20", as_of="2026-10-30")["window_end"] == "2026-09-29"
    assert validation_reader.select_latest_factor_validation(db, "F2", holding_period="h20", as_of="2000-01-01") is None
    # 无候选 → None
    assert validation_reader.select_latest_factor_validation(db, "NO_SUCH", holding_period="h20") is None


def test_R4_multi_is_latest_rows_return_exactly_one_row(tmp_path):
    db = _new_db(tmp_path, "r4.db")
    # 同因子多行 is_latest=1：静态 + 2 条滚动（不同 window_end）
    _insert_fv(db, factor="FM", ts="2026-11-24T11:00:00", icir=0.50, source="post_close",
               window_end="2026-11-04", holding_period="h20")
    _insert_fv(db, factor="FM", ts="2026-11-25T11:00:00", icir=0.52, source="rolling_cross_sectional",
               window_end="2026-11-04", holding_period="h20", decision_date="2026-11-20")
    _insert_fv(db, factor="FM", ts="2026-11-25T10:00:00", icir=0.55, source="rolling_icir",
               window_end="2026-09-29", holding_period="h20", decision_date="2026-09-30")
    conn = sqlite3.connect(db)
    n = conn.execute("SELECT COUNT(*) FROM factor_validation_results WHERE factor='FM' AND is_latest=1").fetchone()[0]
    conn.close()
    assert n == 3, "前置：应有三行 is_latest=1 共存（AR-068 合法）"
    r1 = validation_reader.select_latest_factor_validation(db, "FM", holding_period="h20", as_of="2026-12-01")
    r2 = validation_reader.select_latest_factor_validation(db, "FM", holding_period="h20", as_of="2026-12-01")
    assert isinstance(r1, dict) and r1 == r2, "不得返回多行、不得随机（两次调用一致）"
    assert r1["source"] == "post_close" and r1["window_end"] == "2026-11-04" and r1["icir"] == 0.50
    # 批量入口每个 factor 也只一行
    allrows = validation_reader.select_latest_factor_validations(db, holding_period="h20", as_of="2026-12-01")
    assert list(allrows) == ["FM"] and allrows["FM"]["source"] == "post_close"


def test_R6_holding_period_no_mix(tmp_path):
    db = _new_db(tmp_path, "r6.db")
    _insert_fv(db, factor="FH", ts="2026-11-24T11:00:00", icir=0.6, source="post_close",
               window_end="2026-10-14", holding_period="h5")
    _insert_fv(db, factor="FH", ts="2026-11-24T11:00:00", icir=0.5, source="post_close",
               window_end="2026-11-04", holding_period="h20")
    h5 = validation_reader.select_latest_factor_validation(db, "FH", holding_period="h5", as_of="2026-12-01")
    h20 = validation_reader.select_latest_factor_validation(db, "FH", holding_period="h20", as_of="2026-12-01")
    assert h5["holding_period"] == "h5" and h5["icir"] == 0.6 and h5["window_end"] == "2026-10-14"
    assert h20["holding_period"] == "h20" and h20["icir"] == 0.5 and h20["window_end"] == "2026-11-04"
    m5 = validation_reader.select_latest_factor_validations(db, holding_period="h5", as_of="2026-12-01")
    m20 = validation_reader.select_latest_factor_validations(db, holding_period="h20", as_of="2026-12-01")
    assert set(m5) == {"FH"} and set(m20) == {"FH"}
    assert m5["FH"]["icir"] != m20["FH"]["icir"]


# ===========================================================================
# A4：写侧归档口径（archive_all_latest 只归档静态 gate1 行，不连带归档滚动行）
# ===========================================================================
def test_A4_archive_all_latest_keeps_rolling_rows(tmp_path):
    db = _new_db(tmp_path, "a4.db")
    _insert_fv(db, factor="FA", ts="2026-11-24T11:00:00", icir=0.50, source="post_close",
               window_end="2026-11-04", holding_period="h20", decision_date=None)
    _insert_fv(db, factor="FA", ts="2026-11-25T11:00:00", icir=0.52, source="rolling_cross_sectional",
               window_end="2026-11-04", holding_period="h20", decision_date="2026-11-20")
    _insert_fv(db, factor="FA", ts="2026-11-25T10:00:00", icir=0.55, source="rolling_icir",
               window_end="2026-09-29", holding_period="h20", decision_date="2026-09-30")
    admission.archive_all_latest(db)
    conn = sqlite3.connect(db)
    rows = conn.execute("SELECT source, is_latest FROM factor_validation_results ORDER BY id").fetchall()
    conn.close()
    by = dict(rows)
    assert by["post_close"] == 0, "静态 gate1 行应被归档"
    assert by["rolling_cross_sectional"] == 1 and by["rolling_icir"] == 1, \
        "滚动行不得被全局归档连带下线（AR-068 共存前提）"


# ===========================================================================
# A5 / R1 / R2 / R3：admitted 判据改读 custom_factor_registry
# ===========================================================================
def test_A5_admitted_by_registry_not_passed(tmp_path):
    db = _new_db(tmp_path, "a5.db")
    _set_pool_caveat(db, "IC method calibrated; no caveat.")   # 无 not calibrated → 看 registry
    # 实库现状复刻：040/144/171 passed=1，但 registry 只有 171@h5
    for f in ("alpha101_040", "gtja191_144", "gtja191_171"):
        _insert_fv(db, factor=f, icir=0.5, source="post_close", window_end="2026-11-04",
                   holding_period="h20" if f != "gtja191_171" else "h5", passed=1)
    _add_registry(db, "gtja191_171", "h5")
    assert engine._factor_library_status(db) == "admitted"
    # 返回词表仍二值
    assert engine._factor_library_status(db) in ("admitted", "pending")


def test_R1_empty_registry_is_pending(tmp_path):
    db = _new_db(tmp_path, "r1.db")
    _set_pool_caveat(db, "IC method calibrated; no caveat.")
    _insert_fv(db, factor="gtja191_171", passed=1)   # 即使 validation 有 passed=1，registry 空 → pending
    assert engine._factor_library_status(db) == "pending"


def test_R2_caveat_not_calibrated_preempts_registry(tmp_path):
    db = _new_db(tmp_path, "r2.db")
    _add_registry(db, "gtja191_171", "h5")
    _set_pool_caveat(db, "IC method not calibrated: ... not a valid admission basis (D-9).")
    assert engine._factor_library_status(db) == "pending"


def test_R3_passed_040_144_not_counted_as_admitted(tmp_path):
    db = _new_db(tmp_path, "r3.db")
    _set_pool_caveat(db, "IC method calibrated; no caveat.")
    for f in ("alpha101_040", "gtja191_144"):
        _insert_fv(db, factor=f, icir=0.52, source="post_close", window_end="2026-11-04",
                   holding_period="h20", passed=1)
    # registry 空：仅有 040/144 passed=1 → 必须 pending（旧判据会误判 admitted）
    assert engine._factor_library_status(db) == "pending"
    # 登记 171 后 → admitted，且 171 仍在 passed=0（registry 才是判据）
    _insert_fv(db, factor="gtja191_171", icir=0.64, source="post_close", window_end="2026-10-14",
               holding_period="h5", passed=0)
    _add_registry(db, "gtja191_171", "h5")
    assert engine._factor_library_status(db) == "admitted"
    conn = sqlite3.connect(db)
    admitted_names = [r[0] for r in conn.execute("SELECT name FROM custom_factor_registry")]
    conn.close()
    assert admitted_names == ["gtja191_171"]
    assert "alpha101_040" not in admitted_names and "gtja191_144" not in admitted_names


# ===========================================================================
# A6：factor_pool_scale.custom_count = COUNT(*) FROM custom_factor_registry（临时库可复跑）
# ===========================================================================
def test_A6_pool_scale_custom_count_from_registry(tmp_path, monkeypatch):
    db = _new_db(tmp_path, "a6.db")
    _add_registry(db, "gtja191_171", "h5")
    # 源码反查：custom_count 取自 custom_factor_registry，不再用 process 内 custom.list_custom()
    src = inspect.getsource(pipeline.run)
    assert "SELECT COUNT(*) FROM custom_factor_registry" in src, \
        "pipeline.run 的 custom_count 必须取自 custom_factor_registry"
    # 临时库真实跑 pipeline.run（monkeypatch 掉外部行情输入，只验写池路径；不写生产库、不写 data/）
    monkeypatch.setattr(pipeline, "load_hfq", lambda code, db_path: None)
    monkeypatch.setattr(pipeline, "compute_factors", lambda hfq: ({"f1": None}, "ok"))
    monkeypatch.setattr(pipeline.validation, "validate_factor",
                        lambda *a, **k: {"factor": "f1", "ic": 0.1, "rankic": 0.1, "icir": 0.5,
                                         "t_value": 1.0, "ic_win_rate": 0.5, "monotonicity": {},
                                         "ic_decay": 0.0, "corr_ok": True, "gates": {},
                                         "evaluation_method": "X", "turnover_value": None,
                                         "net": None, "ic_recent": None, "ic_6m": None})
    pipeline.run("X", db_path=db)
    conn = sqlite3.connect(db)
    row = conn.execute("SELECT builtin_count, custom_count, total_count FROM factor_pool_scale "
                       "ORDER BY id DESC LIMIT 1").fetchone()
    conn.close()
    # registry 1 行（gtja191_171@h5）→ custom_count=1；builtin 数由 compute_factors 桩决定
    assert row[1] == 1, f"下次写入新行 custom_count 应=1（registry 行数），得 {row}"
    assert row[2] == row[0] + row[1], "total_count 应=builtin+custom"
    # 清空 registry 再跑 → custom_count 回到 0（口径随 registry 走，不随进程内存 dict）
    conn = sqlite3.connect(db)
    conn.execute("DELETE FROM custom_factor_registry")
    conn.commit(); conn.close()
    pipeline.run("X", db_path=db)
    conn = sqlite3.connect(db)
    row2 = conn.execute("SELECT custom_count FROM factor_pool_scale ORDER BY id DESC LIMIT 1").fetchone()
    conn.close()
    assert row2[0] == 0, f"空 registry 时 custom_count 应=0，得 {row2}"


# ===========================================================================
# A7：不新增表内每因子唯一约束
# ===========================================================================
def test_A7_no_new_per_factor_unique_constraint(tmp_path):
    db = _new_db(tmp_path, "a7.db")
    conn = sqlite3.connect(db)
    sqls = [r[0] for r in conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='index' AND tbl_name='factor_validation_results'").fetchall()]
    conn.close()
    for s in sqls:
        assert s and "UNIQUE" not in s.upper() or "decision_date" in s, \
            f"不得新增 UNIQUE(factor) / UNIQUE(factor, holding_period) 约束：{s}"
    # 源码反查：storage.py 建表段不得出现 UNIQUE(factor) / UNIQUE(factor, holding_period)
    src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "src/data/storage.py"), encoding="utf-8").read()
    assert not re.search(r"UNIQUE\s*\(\s*factor\s*(,\s*holding_period\s*)?\)", src, re.I)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
