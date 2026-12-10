from __future__ import annotations

import json
import sqlite3
import subprocess
from pathlib import Path

import db_snapshot
import freshness_update as fu


def connect(path: Path) -> sqlite3.Connection:
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    return con


def snap(db: Path, out_dir: Path, prefix: str) -> Path:
    return db_snapshot.snapshot(db, out_dir, prefix=prefix, keep=1, verify=True)


def make_stock_daily(db: Path, target: str = "2026-12-08") -> None:
    con = connect(db)
    con.execute("CREATE TABLE stock_daily(code TEXT, trade_date TEXT, close REAL)")
    con.execute("INSERT INTO stock_daily VALUES ('sh.600000','2026-12-04',9.9)")
    con.execute("INSERT INTO stock_daily VALUES ('sh.600000',?,10.0)", (target,))
    con.commit(); con.close()


def test_phase1_checks_add_three_tables_without_overwriting_existing(tmp_path: Path):
    prod = tmp_path / "prod.db"; sim = tmp_path / "sim.db"
    make_stock_daily(prod)
    con = connect(prod); con.execute("CREATE TABLE stock_lianban(code TEXT,trade_date TEXT,board TEXT,lianban INTEGER)"); con.commit(); con.close()
    con = connect(sim); con.execute("CREATE TABLE position_snapshot(id INTEGER PRIMARY KEY,snapshot_date TEXT,code TEXT,close_price REAL)"); con.commit(); con.close()
    con = connect(sim); con.execute("CREATE TABLE account_equity_daily(trade_date TEXT PRIMARY KEY,total_asset REAL,cash REAL,market_value REAL,source TEXT,created_at TEXT)"); con.commit(); con.close()

    checks = fu.detect_phase1({}, "2026-12-08", ["2026-12-04", "2026-12-08"], prod_db=prod, sim_db=sim)
    assert checks
    # Existing run_daily_chain checks are untouched; these are additive helpers.
    assert {"stock_lianban", "position_snapshot", "account_equity_daily"} <= {c["table"] for c in checks}


def test_source_ready_stock_lianban_requires_newer_stock_daily(tmp_path: Path):
    prod = tmp_path / "prod.db"; make_stock_daily(prod)
    con = connect(prod); con.execute("CREATE TABLE stock_lianban(code TEXT,trade_date TEXT,board TEXT,lianban INTEGER)"); con.commit(); con.close()
    con = connect(prod); con.execute("INSERT INTO stock_lianban VALUES ('sh.600000','2026-12-04','main',1)"); con.commit(); con.close()
    ready, reason, details = fu.check_source_ready("stock_lianban", prod_db=prod, sim_db=tmp_path / "sim.db", target_date="2026-12-08")
    assert ready, reason
    assert details["source_latest"] == "2026-12-08"

    con = connect(prod); con.execute("DELETE FROM stock_lianban"); con.execute("INSERT INTO stock_lianban VALUES ('sh.600000','2026-12-08','main',1)"); con.commit(); con.close()
    ready, reason, _ = fu.check_source_ready("stock_lianban", prod_db=prod, sim_db=tmp_path / "sim.db", target_date="2026-12-08")
    assert not ready
    assert "already current" in reason or "no newer" in reason


def test_source_ready_position_snapshot_fail_closed_until_external_verified(tmp_path: Path):
    prod = tmp_path / "prod.db"; sim = tmp_path / "sim.db"
    make_stock_daily(prod)
    con = connect(sim)
    con.executescript("""
        CREATE TABLE position_snapshot(
            id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT, code TEXT,
            quantity REAL, cost_price REAL, close_price REAL, unrealized_pnl REAL,
            snapshot_date TEXT, source TEXT);
        CREATE TABLE trade_log(id INTEGER PRIMARY KEY AUTOINCREMENT, entry_date TEXT, exit_date TEXT);
        INSERT INTO position_snapshot(code,quantity,cost_price,close_price,snapshot_date,source)
            VALUES ('sh.600000',100,8.0,9.0,'2026-10-30','simulated');
    """)
    con.commit(); con.close()

    ready, reason, _ = fu.check_source_ready("position_snapshot", prod_db=prod, sim_db=sim, target_date="2026-12-08")
    assert not ready
    assert "external_changes_verified" in reason

    ready, reason, details = fu.check_source_ready(
        "position_snapshot", prod_db=prod, sim_db=sim, target_date="2026-12-08", external_changes_verified=True,
    )
    assert ready, reason + json.dumps(details, ensure_ascii=False)


def test_source_ready_account_equity_requires_position_and_deposit_gates(tmp_path: Path):
    prod = tmp_path / "prod.db"; sim = tmp_path / "sim.db"
    make_stock_daily(prod)
    con = connect(sim)
    con.executescript("""
        CREATE TABLE position_snapshot(id INTEGER PRIMARY KEY,snapshot_date TEXT,code TEXT,close_price REAL);
        CREATE TABLE account_equity_daily(trade_date TEXT PRIMARY KEY,total_asset REAL,cash REAL,market_value REAL,source TEXT,created_at TEXT);
        CREATE TABLE account_cash_event(id INTEGER PRIMARY KEY AUTOINCREMENT,event_date TEXT,event_type TEXT,amount REAL);
    """)
    con.commit(); con.close()
    ready, reason, _ = fu.check_source_ready("account_equity_daily", prod_db=prod, sim_db=sim, target_date="2026-12-08")
    assert not ready
    assert "position_snapshot gate" in reason or "deposit gate" in reason

    con = connect(sim)
    con.execute("INSERT INTO position_snapshot VALUES (1,'2026-12-08','sh.600000',10.0)")
    con.commit(); con.close()
    ready, reason, _ = fu.check_source_ready("account_equity_daily", prod_db=prod, sim_db=sim, target_date="2026-12-08")
    assert not ready
    assert "deposit gate" in reason

    con = connect(sim); con.execute("INSERT INTO account_cash_event(event_date,event_type,amount) VALUES ('2026-12-01','deposit',1000)"); con.commit(); con.close()
    ready, reason, _ = fu.check_source_ready("account_equity_daily", prod_db=prod, sim_db=sim, target_date="2026-12-08")
    assert ready, reason


def test_run_controlled_command_success_idempotent_and_rollback(tmp_path: Path):
    db = tmp_path / "prod.db"; make_stock_daily(db)
    con = connect(db); con.execute("CREATE TABLE stock_lianban(code TEXT,trade_date TEXT,board TEXT,lianban INTEGER,PRIMARY KEY(code,trade_date,board))"); con.commit(); con.close()
    audit = tmp_path / "audit.jsonl"; backups = tmp_path / "backups"

    def runner_upsert(command, **_kwargs):
        con = connect(db)
        con.execute("INSERT OR REPLACE INTO stock_lianban VALUES ('sh.600000','2026-12-08','main',1)")
        con.commit(); con.close()
        return subprocess.CompletedProcess(command, 0, stdout="ok", stderr="")

    kwargs = dict(table="stock_lianban", command=["fake"], db_path=db, date_col="trade_date",
                  audit_file=audit, backup_dir=backups, snapshot=snap, restore=db_snapshot.restore)
    first = fu.run_controlled_command(runner=runner_upsert, **kwargs)
    assert first["ok"], first
    assert first["rows_inserted"] == 1
    assert first["md5_before"] and first["md5_after"]
    assert first["snapshot_path"]
    second = fu.run_controlled_command(runner=runner_upsert, **kwargs)
    assert second["ok"], second
    assert second["rows_inserted"] == 0
    assert fu.row_count(db, "stock_lianban") == 1

    def runner_drop(command, **_kwargs):
        con = connect(db); con.execute("DROP TABLE stock_lianban"); con.commit(); con.close()
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")

    rolled_back = fu.run_controlled_command(runner=runner_drop, **kwargs)
    assert not rolled_back["ok"]
    assert rolled_back["result"] == "rolled_back"
    assert rolled_back["md5_after_attempt"]
    restored = connect(db); restored_rows = restored.execute("SELECT * FROM stock_lianban").fetchall(); restored.close()
    assert len(restored_rows) == 1
    records = [json.loads(line) for line in audit.read_text(encoding="utf-8").splitlines()]
    assert [r["result"] for r in records] == ["success", "success", "rolled_back"]
    assert records[-1]["md5_before"] and records[-1]["md5_after"]


def test_run_controlled_command_failed_update_restores(tmp_path: Path):
    db = tmp_path / "sim.db"; con = connect(db); con.execute("CREATE TABLE account_equity_daily(trade_date TEXT PRIMARY KEY)"); con.execute("INSERT INTO account_equity_daily VALUES ('2026-12-04')"); con.commit(); con.close()
    audit = tmp_path / "audit.jsonl"

    def runner_fail_after_write(command, **_kwargs):
        con = connect(db); con.execute("INSERT INTO account_equity_daily VALUES ('2026-12-08')"); con.commit(); con.close()
        return subprocess.CompletedProcess(command, 1, stdout="", stderr="injected failure")

    result = fu.run_controlled_command(
        table="account_equity_daily", command=["fake"], db_path=db, date_col="trade_date",
        audit_file=audit, backup_dir=tmp_path / "backups", snapshot=snap, restore=db_snapshot.restore,
        runner=runner_fail_after_write,
    )
    assert not result["ok"]
    con = connect(db); rows = [r[0] for r in con.execute("SELECT trade_date FROM account_equity_daily").fetchall()]; con.close()
    assert rows == ["2026-12-04"]


def test_circuit_breaker_and_justified_exceptions(tmp_path: Path):
    audit = tmp_path / "audit.jsonl"
    fu.append_audit({"table_name": "stock_lianban", "result": "success", "ts": fu.local_now()}, audit)
    assert fu.daily_attempt_count(audit, "stock_lianban") == 1
    assert fu.daily_attempt_count(audit, "position_snapshot") == 0

    exceptions = tmp_path / "justified_exceptions.json"; exceptions.write_text("[]", encoding="utf-8")
    assert fu.load_justified_exceptions(exceptions) == []
    assert fu.find_justified_exception("stock_lianban", "source_not_ready", exceptions) is None
    exceptions.write_text(json.dumps([{
        "tables": ["stock_lianban"], "reasons": ["source_not_ready"], "approved_by": "PM",
        "pm_three_read_check": True, "reason_note": "documented",
    }]), encoding="utf-8")
    found = fu.find_justified_exception("stock_lianban", "source_not_ready", exceptions)
    assert found and found["approved_by"] == "PM"


def test_concurrent_daily_lock_refuses_second(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(_proc_lock := __import__("_proc_lock"), "LOCK_DIR", tmp_path)
    first = _proc_lock.acquire("daily_chain", exit_on_busy=False)
    assert first is not None
    second = _proc_lock.acquire("daily_chain", exit_on_busy=False)
    assert second is None
    fu.release_daily_lock(first)


def test_alert_fallback_file_is_written(tmp_path: Path):
    cfg = {"notify": {"env": "FRESHNESS_TEST_NOTIFY_CMD", "fallback_file": str(tmp_path / "alerts.jsonl")}}
    result = fu.send_freshness_alert(cfg, "title", "message", "warning")
    assert not result["dispatched"]
    lines = (tmp_path / "alerts.jsonl").read_text(encoding="utf-8").splitlines()
    assert json.loads(lines[-1])["title"] == "title"
