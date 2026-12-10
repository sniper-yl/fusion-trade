#!/usr/bin/env python3
"""DS-DE-288 conservative scheduled refresh for known `position_snapshot` holdings.

This does NOT invent holdings. It only advances a non-empty latest snapshot to the
latest real `stock_daily.trade_date` when:

* an authoritative caller has verified current holdings and passes
  `external_changes_verified=True`;
* there are no `trade_log` entry/exit events after the previous snapshot;
* no snapshot already exists for the target date; and
* every preserved code has a real close for target date.

Quantity/cost_price are preserved from the previous snapshot; close_price and
unrealized_pnl are recomputed from real `stock_daily.close`. If holdings may have
changed outside `trade_log`/`position_snapshot`, this task cannot verify them and
must not claim it can. Fail closed on unverified external changes, recorded newer
events or missing prices. Scheduled DS-DE-288 invocation has no authoritative
current-holdings source and therefore does not insert a snapshot.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROD_DB = ROOT / "data" / "fusiontrader.db"
SIM_DB = ROOT / "data" / "fusiontrader_sim.db"


def refresh(prod_db: Path, sim_db: Path, target_date: str = "", dry_run: bool = False,
            external_changes_verified: bool = False, target_db: str = "sim") -> dict:
    # target_db selects which library's position_snapshot/trade_log to advance.
    # "sim" (default) keeps the historical DS-DE-288 behavior; "prod" advances
    # PROD position_snapshot (authorized run only).
    if target_db == "prod":
        snap = sqlite3.connect(str(prod_db), timeout=30)
        price = snap
    else:
        snap = sqlite3.connect(str(sim_db), timeout=30)
        price = sqlite3.connect(f"file:{prod_db}?mode=ro", uri=True, timeout=30)
    snap.row_factory = sqlite3.Row
    price.row_factory = sqlite3.Row
    try:
        target = target_date.strip()
        if not target:
            row = price.execute("SELECT MAX(trade_date) FROM stock_daily").fetchone()
            target = (row[0] if row else None) or ""
        if not target:
            return {"ok": True, "written": 0, "reason": "no target trade_date; no invention", "target_date": target}

        latest = snap.execute("SELECT MAX(snapshot_date) FROM position_snapshot").fetchone()[0]
        if latest == target:
            return {"ok": True, "written": 0, "reason": "already current", "target_date": target, "latest_snapshot_date": latest}
        if not latest:
            return {"ok": True, "written": 0, "reason": "no known positions; refusing to invent", "target_date": target}
        if latest > target:
            return {"ok": True, "written": 0, "reason": "latest snapshot is newer than target", "target_date": target, "latest_snapshot_date": latest}

        already_target = snap.execute(
            "SELECT COUNT(*) FROM position_snapshot WHERE snapshot_date=?", (target,)
        ).fetchone()[0]
        if already_target:
            return {"ok": True, "written": 0, "reason": "target snapshot exists but is not max", "target_date": target, "latest_snapshot_date": latest}

        newer_events = snap.execute(
            """SELECT COUNT(*) FROM trade_log
               WHERE (entry_date IS NOT NULL AND entry_date > ?)
                  OR (exit_date IS NOT NULL AND exit_date > ?)""", (latest, latest)
        ).fetchone()[0]
        if newer_events:
            return {
                "ok": False, "written": 0,
                "reason": "recorded trade events after previous snapshot; cannot carry forward; rebuild from authoritative holdings",
                "target_date": target, "latest_snapshot_date": latest, "newer_events": newer_events,
            }
        if not external_changes_verified:
            return {
                "ok": False, "written": 0,
                "reason": "external holding changes cannot be verified; no authoritative current holdings source; refusing to insert snapshot",
                "target_date": target, "latest_snapshot_date": latest,
                "n_recorded_events_after_previous_snapshot": newer_events,
                "n_candidate_positions_from_previous_snapshot": snap.execute(
                    "SELECT COUNT(DISTINCT code) FROM position_snapshot WHERE snapshot_date=?", (latest,)
                ).fetchone()[0],
                "fail_closed": True,
            }

        positions = snap.execute(
            """SELECT p.code, p.quantity, p.cost_price, p.close_price, p.source
               FROM position_snapshot p
               JOIN (SELECT code, MAX(id) AS mid FROM position_snapshot
                     WHERE snapshot_date=? GROUP BY code) x ON p.id=x.mid
               ORDER BY p.code""", (latest,)
        ).fetchall()
        if not positions:
            return {"ok": True, "written": 0, "reason": "no known positions; refusing to invent", "target_date": target, "latest_snapshot_date": latest}

        refreshed = []
        missing_price = []
        for p in positions:
            price_row = price.execute(
                "SELECT close FROM stock_daily WHERE code=? AND trade_date=? AND close IS NOT NULL AND close > 0",
                (p["code"], target),
            ).fetchone()
            if price_row is None:
                missing_price.append(p["code"])
                continue
            quantity = float(p["quantity"] or 0)
            cost_price = float(p["cost_price"] or 0)
            close_price = float(price_row[0])
            refreshed.append({
                "code": p["code"], "quantity": quantity, "cost_price": cost_price,
                "close_price": close_price, "unrealized_pnl": (close_price - cost_price) * quantity,
                "snapshot_date": target, "source": p["source"] or "simulated",
            })
        if missing_price:
            return {
                "ok": False, "written": 0, "reason": "missing real close for target; no partial/fabricated snapshot",
                "target_date": target, "latest_snapshot_date": latest, "missing_price_codes": missing_price,
            }

        run_id = f"DS-DE-288-carry-forward-{target}"
        if not dry_run:
            for p in refreshed:
                exists = snap.execute(
                    "SELECT 1 FROM position_snapshot WHERE snapshot_date=? AND code=? LIMIT 1",
                    (target, p["code"]),
                ).fetchone()
                if exists:
                    continue
                snap.execute(
                    """INSERT INTO position_snapshot
                       (run_id, code, quantity, cost_price, close_price, unrealized_pnl, snapshot_date, source)
                       VALUES (?,?,?,?,?,?,?,?)""",
                    (None, p["code"], p["quantity"], p["cost_price"], p["close_price"],
                     p["unrealized_pnl"], target, p["source"]),
                )
            snap.commit()
        return {
            "ok": True, "written": 0 if dry_run else len(refreshed), "dry_run": dry_run,
            "target_date": target, "latest_snapshot_date": latest, "n_positions": len(refreshed),
            "run_id": run_id, "carry_forward": True,
            "condition": ("no recorded trade events after previous snapshot; external holding changes declared "
                          "verified by authorized caller" if external_changes_verified
                          else "no recorded trade events after previous snapshot; external holding changes cannot be verified"),
        }
    finally:
        price.close(); snap.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default="")
    ap.add_argument("--prod-db", default=str(PROD_DB))
    ap.add_argument("--sim-db", default=str(SIM_DB))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--external-changes-verified", action="store_true",
                    help="Only for an authoritative caller that has verified current holdings")
    ap.add_argument("--target-db", choices=["sim", "prod"], default="sim",
                    help="Which library's position_snapshot to advance (sim=default historical behavior; prod=authorized PROD advance)")
    args = ap.parse_args()
    out = refresh(Path(args.prod_db), Path(args.sim_db), args.date, args.dry_run,
                   args.external_changes_verified, target_db=args.target_db)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
