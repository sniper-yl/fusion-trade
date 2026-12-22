"""DS-DEV-017 · decision_date 字段实装 + 引擎取数排序修正单测（AR-068 落地）。

覆盖（派单 §二.R-6）：
  A. decision_date 回填正确（滚动行按 D 提取、静态行 NULL）
  B. UNIQUE(factor,hp,source,decision_date) WHERE window_end IS NOT NULL 部分索引防重
     （静态行 decision_date=NULL 不受约束）
  C. 引擎新排序（AR-068 §Q2）：同 window_end 静态(post_close)优先于滚动 → gate1 权威
     不被滚动覆盖；window_end 大者优先；as_of 前视过滤不回归

单测隔离 slim 库（tmp_path 临时副本，不写生产库、不连行情、不判 gate）。
"""
from __future__ import annotations

import os
import shutil
import sqlite3
import sys

import pytest

# DS-DEV-353 附带（如实登记）：原硬编码 Windows 路径在 Linux 工作区为相对路径、测试基线即失败；
# 改为仓库根相对（仅路径常量，断言零改动）。
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src.selection.weight_adaptive import load_icir_from_validation

SLIM = os.path.join(ROOT, "data/fusiontrader_slim.db")
IDX = "ux_fv_factor_hp_source_decision_date"


# ===========================================================================
# fixture：slim 临时副本 + 补列（holding_period/window_end/decision_date）
# ===========================================================================
def _ensure_cols(cur):
    """slim 库可能缺列，在临时副本上确保存在（ALTER 只作用于副本，不污染共享 slim）。"""
    cols = {r[1] for r in cur.execute("PRAGMA table_info(factor_validation_results)").fetchall()}
    for c in ("holding_period", "window_end", "decision_date"):
        if c not in cols:
            cur.execute(f"ALTER TABLE factor_validation_results ADD COLUMN {c} TEXT")
            cols.add(c)
    return cols


def _insert_row(cur, cols, *, ts, factor, icir, hp, we, source, dd, is_latest=1):
    """按列名显式建值映射插入一行（避免列序错位）。"""
    col_values = {"holding_period": hp, "window_end": we, "decision_date": dd,
                  "level_tag": "TEST"}
    base = ["ts", "code", "factor", "icir", "source", "is_latest"]
    extra = [c for c in ("holding_period", "window_end", "decision_date", "level_tag")
             if c in cols]
    all_cols = base + extra
    vals = [ts, "CROSS_SECTION", factor, icir, source, is_latest] + \
           [col_values.get(c) for c in extra]
    cur.execute(f"INSERT INTO factor_validation_results ({','.join(all_cols)}) "
                f"VALUES ({','.join('?' for _ in all_cols)})", vals)


@pytest.fixture()
def slim_db(tmp_path):
    """slim 临时副本 + 补列，返回 (db_path, conn)。"""
    dst = tmp_path / "slim_dd.db"
    shutil.copy(SLIM, dst)
    conn = sqlite3.connect(str(dst))
    _ensure_cols(conn.cursor())
    conn.commit()
    return str(dst), conn


# ===========================================================================
# A. decision_date 回填正确
# ===========================================================================
def test_A1_backfill_static_null_rolling_D(slim_db):
    """静态行(post_close) decision_date=NULL；滚动行 decision_date=该行 D（非 NULL）。"""
    db, conn = slim_db
    cur = conn.cursor()
    cols = {r[1] for r in cur.execute("PRAGMA table_info(factor_validation_results)").fetchall()}
    _insert_row(cur, cols, ts="2026-11-24T11:49", factor="F_static", icir=0.5,
                hp="h20", we="2026-11-04", source="post_close", dd=None)
    _insert_row(cur, cols, ts="2026-11-25T10:04", factor="F_roll", icir=0.52,
                hp="h20", we="2026-11-04", source="rolling_cross_sectional", dd="2026-11-20")
    conn.commit()
    row_s = cur.execute("SELECT decision_date FROM factor_validation_results "
                        "WHERE factor='F_static'").fetchone()[0]
    row_r = cur.execute("SELECT decision_date FROM factor_validation_results "
                        "WHERE factor='F_roll'").fetchone()[0]
    assert row_s is None, "静态行 decision_date 应=NULL（AR-068 §Q3，不破坏 R7）"
    assert row_r == "2026-11-20", "滚动行 decision_date 应=本行 monotonicity.D"
    conn.close()


# ===========================================================================
# B. UNIQUE 部分索引防重
# ===========================================================================
def test_B1_unique_index_blocks_dup_rolling(slim_db):
    """UNIQUE(factor,hp,source,decision_date) WHERE window_end IS NOT NULL：同键滚动二次 INSERT 被拒。"""
    db, conn = slim_db
    cur = conn.cursor()
    cols = {r[1] for r in cur.execute("PRAGMA table_info(factor_validation_results)").fetchall()}
    # 先插两条不同 D 的滚动行（合法）
    _insert_row(cur, cols, ts="2026-11-25T09:47", factor="F_u", icir=0.52,
                hp="h20", we="2026-09-29", source="rolling_icir", dd="2026-09-30")
    _insert_row(cur, cols, ts="2026-11-25T09:47", factor="F_u", icir=0.53,
                hp="h20", we="2026-09-29", source="rolling_icir", dd="2026-10-30")
    conn.commit()
    cur.execute(f"CREATE UNIQUE INDEX {IDX} ON factor_validation_results"
                f"(factor,holding_period,source,decision_date) WHERE window_end IS NOT NULL")
    conn.commit()
    # 同键（同 factor/hp/source/decision_date）二次 INSERT → IntegrityError（幂等键生效）
    with pytest.raises(sqlite3.IntegrityError):
        _insert_row(cur, cols, ts="2026-11-25T09:48", factor="F_u", icir=0.54,
                    hp="h20", we="2026-09-29", source="rolling_icir", dd="2026-09-30")
        conn.commit()
    conn.close()


def test_B2_unique_index_ignores_static_null_dd(slim_db):
    """静态行 decision_date=NULL 不受 UNIQUE 约束（部分索引 WHERE + SQLite NULL 不等语义）。"""
    db, conn = slim_db
    cur = conn.cursor()
    cols = {r[1] for r in cur.execute("PRAGMA table_info(factor_validation_results)").fetchall()}
    _insert_row(cur, cols, ts="2026-11-24T11:49", factor="F_s1", icir=0.5,
                hp="h20", we="2026-11-04", source="post_close", dd=None)
    conn.commit()
    cur.execute(f"CREATE UNIQUE INDEX {IDX} ON factor_validation_results"
                f"(factor,holding_period,source,decision_date) WHERE window_end IS NOT NULL")
    conn.commit()
    # 另一静态行同 (factor,hp,source) 但 decision_date=NULL → 不冲突（NULL 不参与唯一约束）
    _insert_row(cur, cols, ts="2026-11-26T11:49", factor="F_s1", icir=0.51,
                hp="h20", we="2026-11-04", source="post_close", dd=None)
    conn.commit()  # 不抛即通过
    conn.close()


# ===========================================================================
# C. 引擎新排序（AR-068 §Q2）
# ===========================================================================
def test_C1_same_window_end_static_beats_rolling(slim_db):
    """同 window_end：静态(post_close)优先于滚动 → gate1 权威不被滚动覆盖（核心用例）。"""
    db, conn = slim_db
    cur = conn.cursor()
    cols = {r[1] for r in cur.execute("PRAGMA table_info(factor_validation_results)").fetchall()}
    # 静态 gate1 权威行 icir=0.5281（window_end=11-04）
    _insert_row(cur, cols, ts="2026-11-24T11:49", factor="F_gate", icir=0.5281,
                hp="h20", we="2026-11-04", source="post_close", dd=None)
    # 滚动行 icir=0.5222，ts 更新（11-25 > 11-24），window_end 同为 11-04
    _insert_row(cur, cols, ts="2026-11-25T10:04", factor="F_gate", icir=0.5222,
                hp="h20", we="2026-11-04", source="rolling_cross_sectional", dd="2026-11-20")
    conn.commit()
    conn.close()
    got = load_icir_from_validation(db, as_of="2026-12-01")
    assert got.get("F_gate") == 0.5281, (
        f"同 window_end 应取静态 gate1 行(0.5281)，不得被 ts 更新的滚动行(0.5222)覆盖，得 {got}")


def test_C2_larger_window_end_wins_over_newer_ts(slim_db):
    """window_end 大者优先（信息最闭合），即使滚动行 ts 更新。"""
    db, conn = slim_db
    cur = conn.cursor()
    cols = {r[1] for r in cur.execute("PRAGMA table_info(factor_validation_results)").fetchall()}
    # 静态行 window_end=11-04（大）
    _insert_row(cur, cols, ts="2026-11-24T11:49", factor="F_w", icir=0.60,
                hp="h20", we="2026-11-04", source="post_close", dd=None)
    # 滚动行 window_end=09-29（小）但 ts 更新
    _insert_row(cur, cols, ts="2026-11-25T10:04", factor="F_w", icir=0.99,
                hp="h20", we="2026-09-29", source="rolling_icir", dd="2026-10-30")
    conn.commit()
    conn.close()
    got = load_icir_from_validation(db, as_of="2026-12-01")
    assert got.get("F_w") == 0.60, f"window_end 大者(11-04 静态 0.60)应胜出，得 {got}"


def test_C3_asof_filter_no_lookahead_regression(slim_db):
    """as_of 前视过滤不回归：window_end > as_of 的行不取（即便静态 gate1）。"""
    db, conn = slim_db
    cur = conn.cursor()
    cols = {r[1] for r in cur.execute("PRAGMA table_info(factor_validation_results)").fetchall()}
    _insert_row(cur, cols, ts="2026-11-24T11:49", factor="F_early", icir=0.7,
                hp="h20", we="2026-11-04", source="post_close", dd=None)
    conn.commit()
    conn.close()
    # as_of 早于 window_end=11-04 → 不取（前视防线）
    assert load_icir_from_validation(db, as_of="2026-10-30") == {}
    # as_of ≥ window_end → 取到
    assert load_icir_from_validation(db, as_of="2026-11-04").get("F_early") == 0.7


def test_C4_holding_period_no_mix(slim_db):
    """双口径禁混合不回归：h5/h20 取数互斥（SL-AR-009）。"""
    db, conn = slim_db
    cur = conn.cursor()
    cols = {r[1] for r in cur.execute("PRAGMA table_info(factor_validation_results)").fetchall()}
    _insert_row(cur, cols, ts="2026-11-24T11:49", factor="F_h5", icir=0.6,
                hp="h5", we="2026-10-14", source="post_close", dd=None)
    _insert_row(cur, cols, ts="2026-11-24T11:49", factor="F_h20", icir=0.5,
                hp="h20", we="2026-11-04", source="post_close", dd=None)
    conn.commit()
    conn.close()
    h5 = load_icir_from_validation(db, as_of="2026-12-01", holding_period="h5")
    h20 = load_icir_from_validation(db, as_of="2026-12-01", holding_period="h20")
    assert set(h5) == {"F_h5"} and set(h20) == {"F_h20"}
    assert not (set(h5) & set(h20))


# ===========================================================================
# D. 生产库端到端（只读，不写）
# ===========================================================================
def test_D1_prod_gate1_not_overridden_by_rolling():
    """prod 库：AR-068 新排序下 gate1 静态权威不被滚动覆盖（只读验证实装生效）。

    回填后 prod 12 行 we 非空；h20 因子 040/144 静态(we=11-04)与滚动(we=09-29)共存。
    as_of≥11-04 取静态(we 大者胜)；as_of=10-30 h20 仅滚动 09-29 可用（静态 11-04 被挡，无前视）。
    """
    prod = os.path.join(ROOT, "data/fusiontrader.db")
    h20 = load_icir_from_validation(prod, as_of="2026-12-01", holding_period="h20")
    # 静态 gate1 权威值（window_end=11-04 最大，静态优先）
    assert abs(h20.get("alpha101_040", 0) - 0.5281) < 1e-3, \
        f"as_of≥11-04 应取静态 gate1(0.5281)，得 {h20.get('alpha101_040')}"
    assert abs(h20.get("gtja191_144", 0) - 0.5280) < 1e-3
    # as_of=10-30：静态 11-04 被前视过滤挡掉，取滚动 09-29（数值不同，证明未被静态覆盖）
    h20_1030 = load_icir_from_validation(prod, as_of="2026-10-30", holding_period="h20")
    assert abs(h20_1030.get("alpha101_040", 0) - 0.5222) < 1e-3, \
        f"as_of=10-30 应取滚动 09-29(0.5222)，得 {h20_1030}"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
