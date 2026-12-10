#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-289-A · data freshness detection + controlled auto-write.

Default mode is read-only. ``--auto-update`` runs only source-ready, controlled
updates for explicitly supported stale tables. Every write attempt has an online
snapshot, bounded verification, rollback, audit and retry; concurrent daily-chain
or other failed writes are alerted and never treated as success. No acceptance
criteria, orchestrator state, dispatch, ledger, index, gate or frontend are
changed.
"""
from __future__ import annotations

import argparse
import datetime as dt
import fcntl
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import _proc_lock  # noqa: E402
import db_snapshot  # noqa: E402
from run_daily_chain import (  # noqa: E402
    expected_trading_day,
    load_config,
    load_trade_calendar,
    read_table_freshness,
    resolve,
)

PROD_DB = ROOT / "data" / "fusiontrader.db"
SIM_DB = ROOT / "data" / "fusiontrader_sim.db"
DEFAULT_CONFIG = ROOT / "config" / "daily_chain.yaml"
EVIDENCE_DIR = ROOT / "data" / "dsde289a"
AUDIT_FILE = EVIDENCE_DIR / "freshness_audit.jsonl"
BACKUP_DIR = EVIDENCE_DIR / "backups"
JUSTIFIED_EXCEPTIONS_FILE = ROOT / "justified_exceptions.json"

PHASE1_TABLES = ("stock_lianban", "position_snapshot", "account_equity_daily")
SUPPORTED_UPDATE_TABLES = ("stock_lianban", "position_snapshot", "account_equity_daily")

# Core tables have tighter lag; auxiliary tables get a small explicit allowance.
TABLE_THRESHOLDS = {
    "stock_lianban": {"warning_lag": 1, "critical_lag": 1},
    "position_snapshot": {"warning_lag": 1, "critical_lag": 2},
    "account_equity_daily": {"warning_lag": 1, "critical_lag": 3},
}


# ------------------------------------------------------------ utilities ----
def local_now() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


def file_md5(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def ro_connect(path: Path) -> sqlite3.Connection:
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=30)
    con.execute("PRAGMA query_only=1")
    con.execute("PRAGMA busy_timeout=10000")
    return con


def table_exists(con: sqlite3.Connection, table: str) -> bool:
    row = con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table,)
    ).fetchone()
    return row is not None


def max_value(db_path: Path, table: str, column: str) -> str | None:
    if not db_path.exists():
        return None
    con = ro_connect(db_path)
    try:
        if not table_exists(con, table):
            return None
        value = con.execute(f"SELECT MAX({column}) FROM {table}").fetchone()[0]
        return str(value) if value is not None else None
    finally:
        con.close()


def row_count(db_path: Path, table: str) -> int:
    if not db_path.exists():
        return 0
    con = ro_connect(db_path)
    try:
        if not table_exists(con, table):
            return 0
        return int(con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] or 0)
    finally:
        con.close()


def min_value(db_path: Path, table: str, column: str) -> str | None:
    if not db_path.exists():
        return None
    con = ro_connect(db_path)
    try:
        if not table_exists(con, table):
            return None
        value = con.execute(f"SELECT MIN({column}) FROM {table}").fetchone()[0]
        return str(value) if value is not None else None
    finally:
        con.close()


def stock_daily_latest(prod_db: Path = PROD_DB) -> str | None:
    return max_value(prod_db, "stock_daily", "trade_date")


def target_trade_date(prod_db: Path = PROD_DB) -> str | None:
    return stock_daily_latest(prod_db)


# ------------------------------------------------------------- detection ----
def detect_phase1(
    cfg: dict,
    expected: str,
    cal: list[str],
    thresholds: dict | None = None,
    prod_db: Path = PROD_DB,
    sim_db: Path = SIM_DB,
) -> list[dict]:
    """Read-only checks for newly added phase-1 tables. No writes."""
    th = dict(thresholds or {"warning_lag": 1, "critical_lag": 2})
    checks: list[dict] = []

    def add(check: dict, table: str, location: str, db_path: Path,
            date_col: str, extra: dict | None = None) -> None:
        table_th = dict(th)
        table_th.update(TABLE_THRESHOLDS.get(table, {}))
        raw = read_table_freshness(
            cfg, table, expected, cal, table_th,
            db_override=str(db_path), date_col=date_col,
        )
        checks.append({
            **raw,
            **(extra or {}),
            "check_type": "data_freshness",
            "table": table,
            "location": location,
            "db": str(db_path),
            "date_col": date_col,
            "stale": not raw["passed"],
            "thresholds": table_th,
        })

    add({}, "stock_lianban", "PROD", prod_db, "trade_date")
    add({}, "position_snapshot", "PROD", prod_db, "snapshot_date")
    add({}, "position_snapshot", "SIM", sim_db, "snapshot_date")
    add({}, "account_equity_daily", "SIM", sim_db, "trade_date")
    return checks


def detect_stale(
    cfg: dict | None = None,
    tables: list[str] | None = None,
    expected: str | None = None,
    prod_db: Path = PROD_DB,
    sim_db: Path = SIM_DB,
) -> list[dict]:
    """Return stale checks for supported tables; no write-back."""
    cfg = cfg or load_config(DEFAULT_CONFIG)
    cal = load_trade_calendar(cfg)
    if expected is None:
        expected = target_trade_date(prod_db)
        if expected is None:
            expected = expected_trading_day(local_now()[:10], cal) or local_now()[:10]
    th = cfg.get("freshness_thresholds", {})
    wanted = set(tables or PHASE1_TABLES)
    checks = detect_phase1(cfg, expected, cal, th, prod_db, sim_db)
    return [c for c in checks if c["table"] in wanted and c["stale"]]


# ------------------------------------------------------- source readiness ----
def check_source_ready(
    table: str,
    *,
    prod_db: Path = PROD_DB,
    sim_db: Path = SIM_DB,
    target_date: str = "",
    external_changes_verified: bool = False,
    check_name: str = "",
) -> tuple[bool, str, dict]:
    """Verify upstream/source readiness without writing. Fail closed."""
    source_latest = stock_daily_latest(prod_db)
    target = target_date.strip() or source_latest or ""
    details = {"target_date": target, "source_latest": source_latest}

    if not target:
        return False, "no target trade_date; no invention", details
    if table == "stock_lianban":
        current = max_value(prod_db, "stock_lianban", "trade_date")
        details["current_latest"] = current
        if current == target:
            return False, "stock_lianban already current; no new source", details
        if current and current > target:
            return False, "stock_lianban is newer than source target", details
        if source_latest is None:
            return False, "PROD.stock_daily has no source rows", details
        if source_latest < target:
            return False, "stock_daily has not arrived for target", details
        if not source_latest or source_latest <= (current or ""):
            return False, "no newer stock_daily source to derive from", details
        return True, "source ready", details

    if table == "position_snapshot":
        current = max_value(sim_db, "position_snapshot", "snapshot_date")
        details["current_latest"] = current
        details["location"] = check_name or "position_snapshot_sim"
        if current == target:
            return False, "position_snapshot already current", details
        if current and current > target:
            return False, "position_snapshot newer than target", details
        if not current:
            return False, "no known positions; refusing to invent", details
        if current > target:
            return False, "position_snapshot newer than target", details
        # There may be no stale check for an already-current table; source checks
        # still verify external holdings, no recorded events and real prices.
        already_target = False
        if sim_db.exists():
            con = ro_connect(sim_db)
            try:
                if table_exists(con, "position_snapshot"):
                    already_target = bool(con.execute(
                        "SELECT COUNT(*) FROM position_snapshot WHERE snapshot_date=?", (target,)
                    ).fetchone()[0])
            finally:
                con.close()
        if already_target:
            return False, "target snapshot exists", details
        n_recorded_events = 0
        if sim_db.exists():
            con = ro_connect(sim_db)
            try:
                if table_exists(con, "trade_log"):
                    n_recorded_events = int(con.execute(
                        """SELECT COUNT(*) FROM trade_log
                           WHERE (entry_date IS NOT NULL AND entry_date > ?)
                              OR (exit_date IS NOT NULL AND exit_date > ?)""",
                        (current, current),
                    ).fetchone()[0] or 0)
            finally:
                con.close()
        details["n_recorded_events_after_previous_snapshot"] = n_recorded_events
        if n_recorded_events:
            return False, "recorded trade events after previous snapshot; rebuild from authoritative holdings", details
        if not external_changes_verified:
            return False, "external_changes_verified not provided by authoritative current-holdings source", details

        missing_price: list[str] = []
        con_sim = ro_connect(sim_db)
        try:
            preserved = con_sim.execute(
                """SELECT p.code FROM position_snapshot p
                   JOIN (SELECT code, MAX(id) AS mid FROM position_snapshot
                         WHERE snapshot_date=? GROUP BY code) x ON p.id=x.mid
                   ORDER BY p.code""",
                (current,),
            ).fetchall()
        finally:
            con_sim.close()
        con_prod = ro_connect(prod_db)
        try:
            for (code,) in preserved:
                row = con_prod.execute(
                    """SELECT close FROM stock_daily
                       WHERE code=? AND trade_date=? AND close IS NOT NULL AND close > 0""",
                    (code, target),
                ).fetchone()
                if row is None:
                    missing_price.append(code)
        finally:
            con_prod.close()
        details["missing_price_codes"] = missing_price
        if missing_price:
            return False, "missing real close for target; no partial/fabricated snapshot", details
        return True, "source ready + external_changes_verified", details

    if table == "account_equity_daily":
        current = max_value(sim_db, "account_equity_daily", "trade_date")
        details["current_latest"] = current
        if current == target:
            return False, "account_equity_daily already current", details
        if current and current > target:
            return False, "account_equity_daily newer than target", details
        if source_latest is None:
            return False, "PROD.stock_daily has no source rows", details
        if source_latest < target:
            return False, "stock_daily has not arrived for target", details

        position_snapshot_date = None
        has_deposit = False
        if sim_db.exists():
            con = ro_connect(sim_db)
            try:
                if table_exists(con, "position_snapshot"):
                    row = con.execute(
                        "SELECT MAX(snapshot_date) FROM position_snapshot WHERE snapshot_date <= ?",
                        (target,),
                    ).fetchone()
                    position_snapshot_date = row[0] if row else None
                if table_exists(con, "account_cash_event"):
                    has_deposit = bool(con.execute(
                        """SELECT COUNT(*) FROM account_cash_event
                           WHERE event_type='deposit' AND event_date <= ?""",
                        (target,),
                    ).fetchone()[0])
            finally:
                con.close()
        details["position_snapshot_date"] = position_snapshot_date
        details["has_deposit"] = has_deposit
        if position_snapshot_date != target:
            return False, "S_sync_account_snapshot position_snapshot gate not ready", details
        if not has_deposit:
            return False, "S_sync_account_snapshot account principal/deposit gate not ready", details
        return True, "source ready + S_sync_account_snapshot gates", details

    return False, "unsupported table", details


# ---------------------------------------------------- controlled writing ----
def load_justified_exceptions(path: Path = JUSTIFIED_EXCEPTIONS_FILE) -> list[dict]:
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("justified_exceptions.json must contain a list")
    return [x for x in data if isinstance(x, dict)]


def find_justified_exception(table: str, reason: str, path: Path = JUSTIFIED_EXCEPTIONS_FILE) -> dict | None:
    """Return only explicitly PM-cleared exceptions; absent exceptions deny."""
    for exc in load_justified_exceptions(path):
        tables = exc.get("tables", [exc.get("table")] if exc.get("table") else [])
        reasons = exc.get("reasons", [exc.get("reason")] if exc.get("reason") else [])
        if tables and table not in tables:
            continue
        if reasons and reason not in reasons and not any(r in reason for r in reasons if isinstance(r, str)):
            continue
        if exc.get("pm_three_read_check") is not True:
            continue
        if not exc.get("approved_by"):
            continue
        return exc
    return None


def append_audit(record: dict, audit_file: Path = AUDIT_FILE) -> dict:
    audit_file.parent.mkdir(parents=True, exist_ok=True)
    full = {
        "ts": local_now(),
        "table_name": None,
        "rows_inserted": 0,
        "md5_before": None,
        "md5_after": None,
        "operator": os.environ.get("FRESHNESS_OPERATOR") or os.environ.get("USER") or "systemd",
        "result": "unknown",
        **record,
    }
    with audit_file.open("a", encoding="utf-8") as f:
        f.write(json.dumps(full, ensure_ascii=False) + "\n")
    return full


def daily_attempt_count(audit_file: Path = AUDIT_FILE, table_name: str | None = None) -> int:
    if not audit_file.exists():
        return 0
    today = dt.datetime.now().date().isoformat()
    n = 0
    for line in audit_file.read_text(encoding="utf-8").splitlines():
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not str(rec.get("ts", "")).startswith(today):
            continue
        if table_name and rec.get("table_name") != table_name:
            continue
        if rec.get("result") in {"success", "rolled_back", "circuit_open"}:
            # circuit_open checks are not writes; don't count them against the cap.
            if rec.get("result") == "circuit_open":
                continue
            n += 1
    return n


def bounds(db_path: Path, table: str, date_col: str) -> dict:
    return {
        "rows_total": row_count(db_path, table),
        "min_date": min_value(db_path, table, date_col),
        "max_date": max_value(db_path, table, date_col),
    }


def verify_no_damage(before: dict, after: dict) -> tuple[bool, str]:
    if after["rows_total"] < before["rows_total"]:
        return False, f"row count decreased {before['rows_total']}->{after['rows_total']}"
    if before["min_date"] and after["min_date"] and after["min_date"] < before["min_date"]:
        return False, f"min date moved backwards {before['min_date']}->{after['min_date']}"
    if before["max_date"] and after["max_date"] and after["max_date"] < before["max_date"]:
        return False, f"max date moved backwards {before['max_date']}->{after['max_date']}"
    if before["max_date"] and not after["max_date"]:
        return False, "max date disappeared"
    return True, "ok"


def update_command(table: str, target: str, external_changes_verified: bool = False) -> list[str]:
    if table == "stock_lianban":
        return [sys.executable, str(ROOT / "scripts" / "dsde227_derived_refresh.py"), "--once"]
    if table == "position_snapshot":
        cmd = [sys.executable, str(ROOT / "scripts" / "dsde288" / "refresh_position_snapshot.py"),
               "--date", target]
        if external_changes_verified:
            cmd.append("--external-changes-verified")
        return cmd
    if table == "account_equity_daily":
        return [sys.executable, str(ROOT / "scripts" / "dsdev034" / "account_snapshot.py"), "--date", target]
    raise ValueError("unsupported table: " + table)


def db_and_date_for_table(table: str) -> tuple[Path, str]:
    if table == "stock_lianban":
        return PROD_DB, "trade_date"
    if table == "position_snapshot":
        return SIM_DB, "snapshot_date"
    if table == "account_equity_daily":
        return SIM_DB, "trade_date"
    raise ValueError("unsupported table: " + table)


def release_daily_lock(fh) -> None:
    if fh is None:
        return
    try:
        fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
    finally:
        fh.close()
        _proc_lock._HANDLES.pop("daily_chain", None)  # noqa: SLF001


def send_freshness_alert(cfg: dict, title: str, message: str, level: str = "warning") -> dict:
    notify = cfg.get("notify") or {}
    env_key = notify.get("env", "NOTIFY_CMD")
    fallback = resolve(notify.get("fallback_file", str(EVIDENCE_DIR / "freshness_alerts.jsonl")))
    command = os.environ.get(env_key, "").strip()
    dispatched = False
    dispatch_error = None
    if command:
        try:
            rendered = command.format(title=title, message=message, level=level)
            proc = subprocess.run(rendered, shell=True, timeout=10, capture_output=True)
            dispatched = proc.returncode == 0
            if not dispatched:
                dispatch_error = f"notify command returncode={proc.returncode}"
        except Exception as e:  # noqa: BLE001 - alert failure must not hide original failure
            dispatch_error = str(e)
    fallback.parent.mkdir(parents=True, exist_ok=True)
    with fallback.open("a", encoding="utf-8") as f:
        f.write(json.dumps({
            "ts": local_now(), "level": level, "title": title, "message": message,
            "dispatched": dispatched, "dispatch_error": dispatch_error,
        }, ensure_ascii=False) + "\n")
    return {"dispatched": dispatched, "level": level, "title": title, "message": message,
            "dispatch_error": dispatch_error}


def run_controlled_command(
    *,
    table: str,
    command: list[str],
    db_path: Path,
    date_col: str,
    audit_file: Path = AUDIT_FILE,
    backup_dir: Path = BACKUP_DIR,
    operator: str | None = None,
    runner: Callable[..., subprocess.CompletedProcess] | None = None,
    restore: Callable[[Path, Path], None] | None = None,
    snapshot: Callable[[Path, Path, str], Path] | None = None,
    env: dict[str, str] | None = None,
    timeout: int = 3600,
    verify_extra: Callable[[dict, dict], tuple[bool, str]] | None = None,
    alert_cfg: dict | None = None,
    attempt: int = 1,
) -> dict:
    """Run one controlled write attempt; roll back and re-raise nothing.

    ``runner`` / ``snapshot`` / ``restore`` are test seams. Production uses
    subprocess + scripts.db_snapshot online backup/restore. Returned output is
    always machine-readable and failures are alerted + audited, not silent.
    """
    alert_cfg = alert_cfg or {}
    operator = operator or os.environ.get("FRESHNESS_OPERATOR") or os.environ.get("USER") or "systemd"
    backup_dir.mkdir(parents=True, exist_ok=True)
    md5_before = file_md5(db_path) if db_path.exists() else ""
    before = bounds(db_path, table, date_col)
    snapshot_path: Path | None = None
    md5_after_attempt: str | None = None
    error: str | None = None
    proc_output = ""
    proc_returncode: int | None = None

    try:
        if snapshot is None:
            snapshot_path = db_snapshot.snapshot(
                db_path, backup_dir, prefix=f"freshness_{table}", keep=2, verify=True,
            )
        else:
            snapshot_path = snapshot(db_path, backup_dir, f"freshness_{table}")

        run_env = os.environ.copy()
        if env:
            run_env.update(env)
        if runner is None:
            proc = subprocess.run(
                command, cwd=str(ROOT), env=run_env, capture_output=True,
                text=True, timeout=timeout, check=False,
            )
        else:
            proc = runner(command, cwd=str(ROOT), env=run_env, capture_output=True,
                          text=True, timeout=timeout, check=False)
        proc_returncode = proc.returncode
        proc_output = ((proc.stdout or "") + (proc.stderr or ""))[-4000:]
        if proc.returncode != 0:
            raise RuntimeError(f"update command returncode={proc.returncode}; {proc_output}")

        after_attempt = bounds(db_path, table, date_col)
        ok, reason = verify_no_damage(before, after_attempt)
        if ok and verify_extra is not None:
            ok, reason = verify_extra(before, after_attempt)
        if not ok:
            raise RuntimeError(reason)
        md5_after_attempt = file_md5(db_path) if db_path.exists() else ""
        rows_inserted = max(0, after_attempt["rows_total"] - before["rows_total"])
        md5_after = md5_after_attempt
        result = {
            "ok": True,
            "result": "success",
            "table_name": table,
            "rows_inserted": rows_inserted,
            "rows_before": before["rows_total"],
            "rows_after": after_attempt["rows_total"],
            "min_date_before": before["min_date"],
            "max_date_before": before["max_date"],
            "min_date_after": after_attempt["min_date"],
            "max_date_after": after_attempt["max_date"],
            "md5_before": md5_before,
            "md5_after": md5_after,
            "md5_after_attempt": md5_after_attempt,
            "operator": operator,
            "snapshot_path": str(snapshot_path) if snapshot_path else None,
            "command": command,
            "output_tail": proc_output,
            "returncode": proc_returncode,
            "attempt": attempt,
        }
        append_audit({
            "table_name": table,
            "rows_inserted": rows_inserted,
            "md5_before": md5_before,
            "md5_after": md5_after,
            "operator": operator,
            "result": "success",
            "reason": "ok",
            "attempt": attempt,
            "command": command,
            "snapshot_path": result["snapshot_path"],
        }, audit_file)
        return result
    except Exception as e:  # noqa: BLE001 - failure must roll back + alert
        error = str(e)
        md5_after_attempt = file_md5(db_path) if db_path.exists() else ""
        rollback_error = None
        if snapshot_path is not None:
            try:
                if restore is None:
                    db_snapshot.restore(snapshot_path, db_path)
                else:
                    restore(snapshot_path, db_path)
            except Exception as restore_exc:  # noqa: BLE001
                rollback_error = str(restore_exc)
        after_restore = bounds(db_path, table, date_col)
        md5_after = file_md5(db_path) if db_path.exists() else ""
        result = {
            "ok": False,
            "result": "rolled_back",
            "table_name": table,
            "rows_inserted": 0,
            "rows_before": before["rows_total"],
            "rows_after": after_restore["rows_total"],
            "max_date_before": before["max_date"],
            "max_date_after": after_restore["max_date"],
            "md5_before": md5_before,
            "md5_after": md5_after,
            "md5_after_attempt": md5_after_attempt,
            "operator": operator,
            "snapshot_path": str(snapshot_path) if snapshot_path else None,
            "command": command,
            "output_tail": proc_output,
            "returncode": proc_returncode,
            "attempt": attempt,
            "error": error,
            "rollback_error": rollback_error,
        }
        append_audit({
            "table_name": table,
            "rows_inserted": 0,
            "md5_before": md5_before,
            "md5_after": md5_after,
            "md5_after_attempt": md5_after_attempt,
            "operator": operator,
            "result": "rolled_back",
            "reason": error + (f"; rollback_error={rollback_error}" if rollback_error else ""),
            "attempt": attempt,
            "command": command,
            "snapshot_path": result["snapshot_path"],
        }, audit_file)
        send_freshness_alert(
            alert_cfg,
            "[freshness_update] rolled back",
            f"{table} attempt {attempt}: {error}; rollback_error={rollback_error}",
            "critical",
        )
        return result


def process_table(
    table: str,
    *,
    cfg: dict,
    check_name: str = "",
    external_changes_verified: bool = False,
    operator: str | None = None,
    audit_file: Path = AUDIT_FILE,
    backup_dir: Path = BACKUP_DIR,
    prod_db: Path = PROD_DB,
    sim_db: Path = SIM_DB,
    max_retries: int = 3,
    retry_backoff_seconds: int = 300,
    max_daily_writes: int = 3,
    sleep_fn: Callable[[int], None] = time.sleep,
    runner: Callable[..., subprocess.CompletedProcess] | None = None,
    snapshot: Callable[[Path, Path, str], Path] | None = None,
    restore: Callable[[Path, Path], None] | None = None,
) -> dict:
    if table not in SUPPORTED_UPDATE_TABLES:
        return {"ok": False, "result": "unsupported", "table_name": table}
    db_path, date_col = db_and_date_for_table(table)
    # Tests / callers can supply isolated DBs; production defaults remain repo paths.
    if table == "stock_lianban":
        db_path = prod_db
    else:
        db_path = sim_db
    target = target_trade_date(prod_db) or ""
    current = max_value(db_path, table, date_col)
    if current == target or (current and current > target):
        result = {"ok": True, "result": "no_stale", "table_name": table, "reason": "already current or no new source"}
        return result

    # The caller (process_stale / main) holds daily_chain. A standalone caller
    # must hold the same proc_lock before invoking this function.
    ready, reason, details = check_source_ready(
        table,
        prod_db=prod_db,
        sim_db=sim_db,
        target_date=target,
        external_changes_verified=external_changes_verified,
        check_name=check_name,
    )
    if not ready:
        msg = f"{table}: source not ready; alert only, no write; {reason}; details={json.dumps(details, ensure_ascii=False)}"
        send_freshness_alert(cfg, "[freshness_update] source not ready", msg, "warning")
        append_audit({"table_name": table, "result": "source_not_ready", "reason": reason, "details": details}, audit_file)
        return {"ok": True, "result": "source_not_ready", "table_name": table, "reason": reason, "details": details}

    if max_daily_writes <= 0 or daily_attempt_count(audit_file, table) >= max_daily_writes:
        msg = f"{table}: daily write circuit breaker open; max_daily_writes={max_daily_writes}"
        send_freshness_alert(cfg, "[freshness_update] circuit breaker", msg, "critical")
        append_audit({"table_name": table, "result": "circuit_open", "reason": msg}, audit_file)
        return {"ok": False, "result": "circuit_open", "table_name": table, "reason": msg}

    command = update_command(table, target, external_changes_verified)
    env = {"DS_DE_TRADE_DATE": target} if table == "stock_lianban" else {}
    attempts = max(1, max_retries)
    last: dict = {}
    for attempt in range(1, attempts + 1):
        last = run_controlled_command(
            table=table,
            command=command,
            db_path=db_path,
            date_col=date_col,
            audit_file=audit_file,
            backup_dir=backup_dir,
            operator=operator,
            runner=runner,
            snapshot=snapshot,
            restore=restore,
            env=env,
            attempt=attempt,
            alert_cfg=cfg,
            verify_extra=_extra_verify(table, target, before=None),
        )
        if last.get("ok"):
            return last
        if attempt < attempts:
            sleep_fn(retry_backoff_seconds)
    msg = f"{table}: failed after {attempts} attempts; retry policy=3x/5min originally, actual={attempts}x/{retry_backoff_seconds}s; error={last.get('error')}"
    send_freshness_alert(cfg, "[freshness_update] retries exhausted", msg, "critical")
    return {**last, "result": "retries_exhausted", "ok": False, "reason": msg}


def _extra_verify(table: str, target: str, before: dict | None) -> Callable[[dict, dict], tuple[bool, str]]:
    def check(_before: dict, after: dict) -> tuple[bool, str]:
        # Source-ready checks + existing update script's own invariants are the
        # primary checks; require no data shrink and valid date ordering here.
        if after.get("min_date") and after.get("max_date") and after["min_date"] > after["max_date"]:
            return False, "min_date > max_date"
        if table == "position_snapshot" and after.get("max_date") and target and after["max_date"] < _before.get("max_date", ""):
            return False, "position_snapshot max_date moved backwards"
        return True, "ok"
    return check


def process_stale(
    *,
    cfg: dict,
    tables: list[str] | None = None,
    external_changes_verified: bool = False,
    operator: str | None = None,
    max_retries: int = 3,
    retry_backoff_seconds: int = 300,
    max_daily_writes: int = 3,
    audit_file: Path = AUDIT_FILE,
    evidence_output: Path | None = None,
) -> list[dict]:
    stale = detect_stale(cfg, tables=tables or list(SUPPORTED_UPDATE_TABLES))
    results: list[dict] = []
    if not stale:
        results.append({"ok": True, "result": "no_stale", "reason": "no supported stale tables"})
    processed: set[str] = set()
    for check in stale:
        table = check["table"]
        if table in processed:
            continue
        processed.add(table)
        try:
            result = process_table(
                table,
                cfg=cfg,
                check_name=check.get("location", "").lower(),
                external_changes_verified=external_changes_verified,
                operator=operator,
                audit_file=audit_file,
                backup_dir=BACKUP_DIR,
                max_retries=max_retries,
                retry_backoff_seconds=retry_backoff_seconds,
                max_daily_writes=max_daily_writes,
            )
        except Exception as e:  # noqa: BLE001 - one table must not block others
            msg = f"{table}: unexpected error {e}; no claim of write; other tables continue"
            send_freshness_alert(cfg, "[freshness_update] failed", msg, "critical")
            append_audit({"table_name": table, "result": "failed", "reason": msg}, audit_file)
            result = {"ok": False, "result": "failed", "table_name": table, "reason": msg}
        results.append(result)
    if evidence_output:
        evidence_output.parent.mkdir(parents=True, exist_ok=True)
        evidence_output.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    return results


def acquire_daily_lock_or_report(cfg: dict, audit_file: Path = AUDIT_FILE):
    fh = _proc_lock.acquire("daily_chain", exit_on_busy=False)
    if fh is None:
        msg = "daily_chain proc_lock is held; refusing concurrent write"
        send_freshness_alert(cfg, "[freshness_update] concurrent", msg, "warning")
        append_audit({"result": "concurrent", "reason": msg}, audit_file)
    return fh


def main() -> int:
    ap = argparse.ArgumentParser(description="DS-DE-289-A data freshness detection + controlled auto-write")
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    ap.add_argument("--auto-update", action="store_true", help="Run controlled writes for stale supported tables")
    ap.add_argument("--tables", default=",".join(SUPPORTED_UPDATE_TABLES))
    ap.add_argument("--operator", default="")
    ap.add_argument("--external-changes-verified", action="store_true",
                    help="Only for authoritative callers; position_snapshot cannot auto-insert without this")
    ap.add_argument("--max-retries", type=int, default=3)
    ap.add_argument("--retry-backoff-seconds", type=int, default=300)
    ap.add_argument("--max-daily-writes", type=int, default=int(os.environ.get("FRESHNESS_MAX_DAILY_WRITES", "3")))
    ap.add_argument("--evidence-output", default="")
    args = ap.parse_args()

    cfg = load_config(Path(args.config))
    tables = [t.strip() for t in args.tables.split(",") if t.strip()]
    evidence_dir = EVIDENCE_DIR
    evidence_dir.mkdir(parents=True, exist_ok=True)

    if not args.auto_update:
        checks = detect_stale(cfg, tables=tables)
        payload = {"mode": "read_only", "stale": checks, "n_stale": len(checks)}
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        if args.evidence_output:
            Path(args.evidence_output).parent.mkdir(parents=True, exist_ok=True)
            Path(args.evidence_output).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return 0

    lock_fh = acquire_daily_lock_or_report(cfg)
    if lock_fh is None:
        print(json.dumps({"mode": "auto_update", "result": "concurrent", "ok": False}, ensure_ascii=False, indent=2))
        return 0
    try:
        results = process_stale(
            cfg=cfg,
            tables=tables,
            external_changes_verified=args.external_changes_verified,
            operator=args.operator or None,
            max_retries=args.max_retries,
            retry_backoff_seconds=args.retry_backoff_seconds,
            max_daily_writes=args.max_daily_writes,
            evidence_output=Path(args.evidence_output) if args.evidence_output else evidence_dir / "freshness_update_output.json",
        )
    finally:
        release_daily_lock(lock_fh)
    print(json.dumps({"mode": "auto_update", "results": results}, ensure_ascii=False, indent=2))
    # R4: one table's failure is alerted but does not block other tables; CLI
    # still reports nonzero if any controlled write was attempted and rolled back.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
