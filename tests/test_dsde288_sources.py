import json
import sqlite3

import pytest

from src.backtest.engine import run_backtest
from web.server import _reconstruct_realized_equity, attr_piebox, backtest_parameter_grid, sector_quad


def _memory_db():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    return conn


def test_reconstruct_realized_equity_from_real_closed_trades():
    conn = _memory_db()
    conn.execute("CREATE TABLE backtest_results (id INTEGER PRIMARY KEY, strategy TEXT, initial_capital REAL, start_date TEXT)")
    conn.execute(
        """CREATE TABLE backtest_trades (
           id INTEGER PRIMARY KEY, run_id INTEGER, entry_date TEXT, exit_date TEXT, pnl REAL)"""
    )
    conn.execute("INSERT INTO backtest_results VALUES (1, 's3_threshold', 1000.0, '2024-01-01')")
    conn.execute("INSERT INTO backtest_trades VALUES (1, 1, '2024-01-02', '2024-01-03', 50.0)")
    conn.execute("INSERT INTO backtest_trades VALUES (2, 1, '2024-01-04', '2024-01-05', -10.0)")

    out = _reconstruct_realized_equity(conn, "s3_threshold")
    assert out["partial"] is True
    assert out["original_backtest_equity"] is False
    assert out["matching_backtest_results_id"] == 1
    assert out["equity_curve"] == [
        {"d": "2024-01-01", "equity": 1000.0},
        {"d": "2024-01-03", "equity": 1050.0},
        {"d": "2024-01-05", "equity": 1040.0},
    ]


def test_stop_loss_rejects_non_negative_and_non_fraction_values():
    for bad in (0, 0.1, -1.1, 1):
        with pytest.raises(ValueError, match="stop_loss"):
            run_backtest(["sh.600000"], slippage=0.0002, stop_loss=bad, persist=False, db_path=":memory:")


def test_attr_piebox_industry_structure_from_position_snapshot(tmp_path, monkeypatch):
    import web.server as server

    sim_db = tmp_path / "sim.db"
    prod_db = tmp_path / "prod.db"
    monkeypatch.setattr(server, "SIM_DB", str(sim_db))
    monkeypatch.setattr(server, "PROD_DB", str(prod_db))

    sim = sqlite3.connect(sim_db)
    sim.execute(
        """CREATE TABLE position_snapshot (
           id INTEGER PRIMARY KEY, run_id INTEGER, code TEXT NOT NULL, quantity INTEGER,
           cost_price REAL, close_price REAL, unrealized_pnl REAL, snapshot_date TEXT, source TEXT)"""
    )
    sim.execute("INSERT INTO position_snapshot VALUES (1, 1, 'sh.600000', 100, 10, 11, 100, '2026-12-08', 'simulated')")
    sim.commit(); sim.close()

    prod = sqlite3.connect(prod_db)
    prod.execute("CREATE TABLE stock_industry (code TEXT PRIMARY KEY, sw_l1 TEXT)")
    prod.execute("CREATE TABLE stock_meta (code TEXT PRIMARY KEY, name TEXT)")
    prod.execute("INSERT INTO stock_industry VALUES ('sh.600000', '银行')")
    prod.execute("INSERT INTO stock_meta VALUES ('sh.600000', '浦发银行')")
    prod.commit(); prod.close()

    out = attr_piebox()
    assert out["asof"] == "2026-12-08"
    assert out["count"] == 1
    assert out["items"][0]["industry"] == "银行"
    assert out["items"][0]["value"] == 1100
    assert out["positions"][0]["name"] == "浦发银行"


def test_sector_quad_real_two_dimensional_source(tmp_path, monkeypatch):
    import web.server as server

    db = tmp_path / "prod.db"
    monkeypatch.setattr(server, "PROD_DB", str(db))
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE stock_daily (code TEXT, trade_date TEXT, close REAL)")
    conn.execute("CREATE TABLE stock_industry (code TEXT PRIMARY KEY, sw_l1 TEXT)")
    conn.execute("CREATE TABLE stock_l4_fund_flow_eastmoney (code TEXT, trade_date TEXT, main_net_inflow REAL)")
    conn.execute("CREATE TABLE trade_calendar (trade_date TEXT, is_open INTEGER)")
    conn.execute("INSERT INTO stock_industry VALUES ('sh.600000', '银行')")
    conn.execute("INSERT INTO stock_l4_fund_flow_eastmoney VALUES ('sh.600000', '2024-01-08', 123.0)")
    for i, d in enumerate(
        ["2024-01-01", "2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05", "2024-01-08"], start=1
    ):
        conn.execute("INSERT INTO trade_calendar VALUES (?, 1)", (d,))
    conn.execute("INSERT INTO stock_daily VALUES ('sh.600000', '2024-01-01', 10.0)")
    conn.execute("INSERT INTO stock_daily VALUES ('sh.600000', '2024-01-08', 11.0)")
    conn.commit(); conn.close()

    out = sector_quad()
    assert out["asof"] == "2024-01-08"
    assert out["base_date"] == "2024-01-01"
    assert out["fund_flow_asof"] == "2024-01-08"
    assert len(out["items"]) == 1
    item = out["items"][0]
    assert item["industry"] == "银行"
    assert item["ret_5d"] == pytest.approx(0.1)
    assert item["x"] == pytest.approx(10.0)
    assert item["x_pct"] == pytest.approx(10.0)
    assert item["fund_flow"] == 123.0
    # Prototype `quad` uses `[xPercent, yFundFlowYi, name, size]`, value percent + yi CNY.
    assert item["y"] == pytest.approx(123.0 / 100000000.0)


def test_refresh_position_snapshot_carry_forward_requires_real_close_and_no_new_events(tmp_path):
    from scripts.dsde288.refresh_position_snapshot import refresh

    sim_db = tmp_path / "sim.db"
    prod_db = tmp_path / "prod.db"
    sim = sqlite3.connect(sim_db)
    sim.execute(
        """CREATE TABLE position_snapshot (
           id INTEGER PRIMARY KEY AUTOINCREMENT, run_id INTEGER, code TEXT NOT NULL, quantity REAL,
           cost_price REAL, close_price REAL, unrealized_pnl REAL, snapshot_date TEXT, source TEXT)"""
    )
    sim.execute("CREATE TABLE trade_log (id INTEGER PRIMARY KEY, entry_date TEXT, exit_date TEXT)")
    sim.execute("INSERT INTO position_snapshot VALUES (1, 1, 'sh.600000', 100, 10, 10, 0, '2024-01-01', 'simulated')")
    sim.commit(); sim.close()
    prod = sqlite3.connect(prod_db)
    prod.execute("CREATE TABLE stock_daily (code TEXT, trade_date TEXT, close REAL)")
    prod.execute("INSERT INTO stock_daily VALUES ('sh.600000', '2024-01-02', 11)")
    prod.commit(); prod.close()

    out = refresh(prod_db, sim_db, target_date="2024-01-02", external_changes_verified=True)
    assert out["ok"] is True
    assert out["written"] == 1
    assert "declared verified by authorized caller" in out["condition"]
    check = sqlite3.connect(sim_db)
    row = check.execute(
        "SELECT quantity,cost_price,close_price,unrealized_pnl,snapshot_date FROM position_snapshot WHERE id>1"
    ).fetchone()
    check.close()
    assert row == (100, 10, 11, 100, "2024-01-02")
    assert refresh(prod_db, sim_db, target_date="2024-01-02")["reason"] == "already current"


def test_refresh_position_snapshot_fails_closed_when_external_changes_unverified(tmp_path):
    from scripts.dsde288.refresh_position_snapshot import refresh

    sim_db = tmp_path / "sim.db"
    prod_db = tmp_path / "prod.db"
    sim = sqlite3.connect(sim_db)
    sim.execute(
        """CREATE TABLE position_snapshot (
           id INTEGER PRIMARY KEY, run_id INTEGER, code TEXT, quantity REAL, cost_price REAL,
           close_price REAL, unrealized_pnl REAL, snapshot_date TEXT, source TEXT)"""
    )
    sim.execute("CREATE TABLE trade_log (id INTEGER PRIMARY KEY, entry_date TEXT, exit_date TEXT)")
    sim.execute("INSERT INTO position_snapshot VALUES (1,1,'sh.600000',100,10,10,0,'2024-01-01','simulated')")
    sim.commit(); sim.close()
    prod = sqlite3.connect(prod_db); prod.execute("CREATE TABLE stock_daily (code TEXT,trade_date TEXT,close REAL)"); prod.commit(); prod.close()

    blocked = refresh(prod_db, sim_db, target_date="2024-01-02")
    assert blocked["ok"] is False
    assert blocked["written"] == 0
    assert blocked["fail_closed"] is True
    assert "external holding changes cannot be verified" in blocked["reason"]
    check = sqlite3.connect(sim_db); assert check.execute("SELECT COUNT(*) FROM position_snapshot").fetchone()[0] == 1; check.close()


def test_refresh_position_snapshot_condition_text_reports_authorization_not_stale_warning(tmp_path):
    from scripts.dsde288.refresh_position_snapshot import refresh

    sim_db = tmp_path / "sim.db"
    prod_db = tmp_path / "prod.db"
    sim = sqlite3.connect(sim_db)
    sim.execute(
        """CREATE TABLE position_snapshot (
           id INTEGER PRIMARY KEY, run_id INTEGER, code TEXT, quantity REAL, cost_price REAL,
           close_price REAL, unrealized_pnl REAL, snapshot_date TEXT, source TEXT)"""
    )
    sim.execute("CREATE TABLE trade_log (id INTEGER PRIMARY KEY, entry_date TEXT, exit_date TEXT)")
    sim.execute("INSERT INTO position_snapshot VALUES (1,1,'sh.600000',100,10,10,0,'2024-01-01','simulated')")
    sim.commit(); sim.close()
    prod = sqlite3.connect(prod_db); prod.execute("CREATE TABLE stock_daily (code TEXT,trade_date TEXT,close REAL)")
    prod.execute("INSERT INTO stock_daily VALUES ('sh.600000','2024-01-02',11)"); prod.commit(); prod.close()

    dry = refresh(prod_db, sim_db, target_date="2024-01-02", dry_run=True, external_changes_verified=True)
    assert dry["written"] == 0
    assert "declared verified by authorized caller" in dry["condition"]
    assert "cannot be verified" not in dry["condition"]


def test_refresh_position_snapshot_fails_closed_on_newer_events_and_missing_price(tmp_path):
    from scripts.dsde288.refresh_position_snapshot import refresh

    sim_db = tmp_path / "sim.db"
    prod_db = tmp_path / "prod.db"
    sim = sqlite3.connect(sim_db)
    sim.execute(
        """CREATE TABLE position_snapshot (
           id INTEGER PRIMARY KEY, run_id INTEGER, code TEXT, quantity REAL, cost_price REAL,
           close_price REAL, unrealized_pnl REAL, snapshot_date TEXT, source TEXT)"""
    )
    sim.execute("CREATE TABLE trade_log (id INTEGER PRIMARY KEY, entry_date TEXT, exit_date TEXT)")
    sim.execute("INSERT INTO position_snapshot VALUES (1,1,'sh.600000',100,10,10,0,'2024-01-01','simulated')")
    sim.execute("INSERT INTO trade_log VALUES (1,'2024-01-02',NULL)")
    sim.commit(); sim.close()
    prod = sqlite3.connect(prod_db); prod.execute("CREATE TABLE stock_daily (code TEXT,trade_date TEXT,close REAL)"); prod.commit(); prod.close()

    blocked = refresh(prod_db, sim_db, target_date="2024-01-02")
    assert blocked["ok"] is False
    assert blocked["reason"].startswith("recorded trade events")
    assert blocked["written"] == 0


def test_parameter_grid_api_does_not_invent_items(tmp_path, monkeypatch):
    import web.server as server

    monkeypatch.chdir(tmp_path)
    out = backtest_parameter_grid()
    assert out["available"] is False
    assert out["items"] == []
    assert out["count"] == 0


def test_parameter_grid_api_reads_generated_real_items(tmp_path, monkeypatch):
    import web.server as server

    monkeypatch.chdir(tmp_path)
    evidence = tmp_path / "data" / "dsde288"
    evidence.mkdir(parents=True)
    (evidence / "parameter_grid.json").write_text(
        json.dumps({"items": [{"top_n": 5, "stop_loss": -0.04, "annual_return": 0.01}]}),
        encoding="utf-8",
    )
    out = backtest_parameter_grid()
    assert out["available"] is True
    assert out["count"] == 1
    assert out["items"][0]["top_n"] == 5
