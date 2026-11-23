# -*- coding: utf-8 -*-
"""DS-DE-041 统一加载守门：正向 / 负向 / 不吞异常 / 接入前后行为一致。

负向用例覆盖四类缺失：表缺失、列缺失、行数不足、历史起点不足；并验证 registry 覆盖起止为空即拒绝。
所有用例只操作临时库副本，不碰生产库。
"""
import os
import shutil
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.data import load_guard as lg  # noqa: E402
from src.data import universe_store  # noqa: E402

SLIM = ROOT / "data" / "fusiontrader_slim.db"
PROD = ROOT / "data" / "fusiontrader.db"


@pytest.fixture(autouse=True)
def guard_log_tmp(tmp_path, monkeypatch):
    monkeypatch.setenv("FT_GUARD_DIR", str(tmp_path / "guard"))
    yield


@pytest.fixture
def slim_copy(tmp_path):
    dst = tmp_path / "t.db"
    shutil.copy2(SLIM, dst)
    return dst


def _exec(db, sql):
    con = sqlite3.connect(str(db))
    con.execute(sql)
    con.commit()
    con.close()


# ---------------- 正向 ----------------
def test_positive_prod_profile_passes_and_logs():
    res = lg.check_reference_data(str(PROD), profile="prod_all", caller="test")
    assert res["ok"] is True and res["missing"] == []
    assert len(res["checked"]) == 6
    log = Path(os.environ["FT_GUARD_DIR"]) / "guard_log.jsonl"
    assert log.exists() and "prod_all" in log.read_text(encoding="utf-8")


def test_positive_lite_profile_passes_on_test_fixture(slim_copy):
    res = lg.check_reference_data(str(slim_copy), profile="lite_read")
    assert res["ok"] is True


# ---------------- 负向：四类缺失 ----------------
def test_negative_table_missing_rejects(slim_copy):
    _exec(slim_copy, "ALTER TABLE universe_snapshot RENAME TO _gone")
    res = lg.check_reference_data(str(slim_copy), profile="lite_read")
    assert res["ok"] is False
    kinds = {(m["table"], m["kind"]) for m in res["missing"]}
    assert ("universe_snapshot", "table_missing") in kinds
    assert res["impacts"], "缺口必须带受影响产物"
    assert res["checked_at"]


def test_negative_column_missing_rejects(slim_copy):
    _exec(slim_copy, "ALTER TABLE universe_snapshot RENAME COLUMN rule_version TO _rv")
    res = lg.check_reference_data(str(slim_copy), profile="lite_read")
    assert res["ok"] is False
    assert any(m["kind"] == "column_missing" and "rule_version" in m["detail"] for m in res["missing"])


def test_negative_rows_below_min_rejects(slim_copy):
    _exec(slim_copy, "DELETE FROM universe_snapshot")
    res = lg.check_reference_data(str(slim_copy), profile="lite_read")
    assert res["ok"] is False
    assert any(m["kind"] == "rows_below_min" for m in res["missing"])


def test_negative_span_short_rejects(tmp_path):
    """历史起点不足（stock_daily 起点晚于必备 2010-01-04）→ 拒绝。"""
    db = tmp_path / "span.db"
    shutil.copy2(SLIM, db)
    res = lg.check_reference_data(str(db), profile="prod_cross_section")
    assert res["ok"] is False
    assert any(m["kind"] == "span_short" for m in res["missing"])


def test_negative_registry_cover_null_rejects(tmp_path, monkeypatch):
    """registry 覆盖起止为空 → 视为不齐备（本项目特有风险）。"""
    db = tmp_path / "cov.db"
    shutil.copy2(SLIM, db)
    _exec(db, "DELETE FROM data_source_registry")
    _exec(db, "INSERT INTO data_source_registry(name,kind,cover_start,cover_end) "
              "VALUES ('universe_snapshot','derived',NULL,NULL)")
    monkeypatch.setitem(lg.PROFILES, "cov_only",
                        {"tables": ["universe_snapshot"], "require_registry_cover": True, "skip_span": True})
    res = lg.check_reference_data(str(db), profile="cov_only")
    assert res["ok"] is False
    assert any(m["kind"] == "registry_cover_null" for m in res["missing"])


# ---------------- 不降级 / 不吞异常 ----------------
def test_guard_raises_not_returns_false(slim_copy):
    _exec(slim_copy, "DROP TABLE universe_snapshot")
    with pytest.raises(lg.ReferenceDataMissing) as ei:
        lg.require_reference_data(str(slim_copy), profile="lite_read")
    assert ei.value.result["ok"] is False


def test_wired_load_universe_refuses_instead_of_empty_list(slim_copy):
    """接入点行为：缺表必须抛错，不得退化成返回 []（静默降级）。"""
    _exec(slim_copy, "DROP TABLE universe_snapshot")
    with pytest.raises(lg.ReferenceDataMissing):
        universe_store.load_universe("2026-10-30", db_path=str(slim_copy))


def test_missing_db_file_fails_loudly(tmp_path):
    """库文件不存在也必须显式失败，不得当成「没问题」。"""
    with pytest.raises(Exception):
        lg.require_reference_data(str(tmp_path / "nope.db"), profile="lite_read")


# ---------------- 接入前后行为一致 ----------------
def test_behavior_identical_before_after_wiring(slim_copy):
    """同一输入：经守门的 load_universe 结果 == 直查 SQL 结果（接入不改结果）。"""
    con = sqlite3.connect(str(slim_copy))
    expect = [r[0] for r in con.execute(
        "SELECT code FROM universe_snapshot WHERE rebalance_date=? AND included=1 ORDER BY code",
        ("2026-10-30",))]
    con.close()
    got = universe_store.load_universe("2026-10-30", db_path=str(slim_copy))
    assert got == expect and len(got) > 0

    # 关闭守门（模拟接入前）再取一次，结果必须逐项相同
    orig = lg.require_cached
    lg.require_cached = lambda *a, **k: {"ok": True}
    try:
        got_noguard = universe_store.load_universe("2026-10-30", db_path=str(slim_copy))
    finally:
        lg.require_cached = orig
    assert got_noguard == got
