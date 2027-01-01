#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-300 · live_sampler_sina 交易日历四态判定单元测试（离线，只读临时库）。

口径（方案 A）：trade_calendar 只存交易日（日期存在=开市，现行全表 is_open=1）。
  * 表内 is_open=1 → open；is_open=0 行 → closed（兼容旧口径）
  * 表外但在 [min,max] 覆盖区间内 → closed（覆盖内休市日/周末）
  * 日期 > max → beyond；日期 < min / 库缺失 / 库不可读 / 空表 → missing（fail-closed）

可独立运行：.venv/bin/python tests/test_live_sampler_calendar.py
也可 pytest：.venv/bin/python -m pytest tests/test_live_sampler_calendar.py -q
"""
import importlib.util
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "live_sampler_sina", ROOT / "scripts" / "live_sampler_sina.py")
sampler = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(sampler)


def _make_db(path: Path, rows) -> Path:
    """建临时 trade_calendar 小库（仅测试用，禁触生产库）。rows=[(trade_date, is_open)]"""
    con = sqlite3.connect(str(path))
    con.execute("CREATE TABLE trade_calendar (trade_date TEXT PRIMARY KEY, is_open INTEGER)")
    con.executemany("INSERT INTO trade_calendar VALUES (?, ?)", rows)
    con.commit()
    con.close()
    return path


def test_open_in_table(tmp_path):
    db = _make_db(tmp_path / "cal.db", [("2027-01-04", 1), ("2027-01-05", 1)])
    assert sampler.trading_calendar_state("2027-01-04", db_path=db) == "open"


def test_closed_in_coverage_holiday(tmp_path):
    # 2027-01-04..2027-01-08 覆盖区间内，2027-01-06 不在表内 → 覆盖内休市日 → closed
    db = _make_db(tmp_path / "cal.db", [("2027-01-04", 1), ("2027-01-05", 1),
                                        ("2027-01-07", 1), ("2027-01-08", 1)])
    assert sampler.trading_calendar_state("2027-01-06", db_path=db) == "closed"


def test_closed_weekend_in_coverage(tmp_path):
    # 2027-01-02 周六 / 2027-01-03 周日 落在 [min,max] 内且无行 → closed
    db = _make_db(tmp_path / "cal.db", [("2026-12-31", 1), ("2027-01-04", 1),
                                        ("2027-01-05", 1)])
    assert sampler.trading_calendar_state("2027-01-02", db_path=db) == "closed"
    assert sampler.trading_calendar_state("2027-01-03", db_path=db) == "closed"


def test_closed_is_open_zero_row_compat(tmp_path):
    # 旧口径 is_open=0 行若存在仍判 closed
    db = _make_db(tmp_path / "cal.db", [("2027-01-04", 1), ("2027-01-05", 0),
                                        ("2027-01-06", 1)])
    assert sampler.trading_calendar_state("2027-01-05", db_path=db) == "closed"


def test_beyond_after_max(tmp_path):
    db = _make_db(tmp_path / "cal.db", [("2027-01-04", 1), ("2027-01-05", 1)])
    assert sampler.trading_calendar_state("2028-01-01", db_path=db) == "beyond"


def test_missing_before_min(tmp_path):
    db = _make_db(tmp_path / "cal.db", [("2027-01-04", 1), ("2027-01-05", 1)])
    assert sampler.trading_calendar_state("1989-01-01", db_path=db) == "missing"


def test_missing_db_file(tmp_path):
    assert sampler.trading_calendar_state(
        "2027-01-04", db_path=tmp_path / "not_exist.db") == "missing"


def test_unreadable_db(tmp_path):
    bad = tmp_path / "corrupt.db"
    bad.write_bytes(b"not a sqlite database")
    assert sampler.trading_calendar_state("2027-01-04", db_path=bad) == "missing"


def test_empty_table_missing(tmp_path):
    db = _make_db(tmp_path / "cal.db", [])
    assert sampler.trading_calendar_state("2027-01-04", db_path=db) == "missing"


def test_main_date_diagnostic_exit_codes(tmp_path):
    # --date 只读诊断入口：open/closed → 0；beyond/missing → 3；不采样、不落盘
    db = _make_db(tmp_path / "cal.db", [("2026-12-31", 1), ("2027-01-04", 1),
                                        ("2027-01-05", 1), ("2027-01-08", 1)])
    old = sys.argv
    try:
        sys.argv = ["live_sampler_sina.py", "--date", "2027-01-04", "--db", str(db)]
        assert sampler.main() == 0
        sys.argv = ["live_sampler_sina.py", "--date", "2027-01-06", "--db", str(db)]
        assert sampler.main() == 0
        sys.argv = ["live_sampler_sina.py", "--date", "2028-01-01", "--db", str(db)]
        assert sampler.main() == 3
        sys.argv = ["live_sampler_sina.py", "--date", "2027-01-04",
                    "--db", str(tmp_path / "not_exist.db")]
        assert sampler.main() == 3
    finally:
        sys.argv = old


if __name__ == "__main__":
    import tempfile
    tests = [test_open_in_table, test_closed_in_coverage_holiday,
             test_closed_weekend_in_coverage, test_closed_is_open_zero_row_compat,
             test_beyond_after_max, test_missing_before_min, test_missing_db_file,
             test_unreadable_db, test_empty_table_missing,
             test_main_date_diagnostic_exit_codes]
    with tempfile.TemporaryDirectory() as td:
        for fn in tests:
            d = Path(td) / fn.__name__
            d.mkdir()
            fn(d)
    print("ALL OK")
