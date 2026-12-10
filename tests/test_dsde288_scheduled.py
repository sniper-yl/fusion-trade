import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import dsde231_postclose_refresh as postclose  # noqa: E402


def test_adj_ready_polls_without_lowering_threshold(tmp_path, monkeypatch):
    monkeypatch.setattr(postclose, "LOG_DIR", tmp_path)
    monkeypatch.setattr(postclose, "ADJ_READY_WAIT_SECONDS", 60)
    monkeypatch.setattr(postclose, "ADJ_READY_POLL_SECONDS", 30)
    monkeypatch.setattr(postclose, "ADJ_READY_MIN", 5000)
    monkeypatch.setattr(postclose, "is_trading_day", lambda _td: (True, "is_open=1"))
    monkeypatch.setattr(postclose._proc_lock, "startup_guard", lambda *a, **k: None)
    monkeypatch.setattr(postclose._disk_guard, "abort_if_low_space", lambda *a, **k: None)

    states = iter([
        (False, 5219, 0),
        (False, 5219, 4999),
        (True, 5219, 5001),
    ])
    monkeypatch.setattr(postclose, "adj_ready", lambda _td: next(states))
    sleeps = []
    monkeypatch.setattr(postclose.time, "sleep", lambda seconds: sleeps.append(seconds))

    assert postclose.main(check_only=True, trade_date="2026-12-08") == 0
    assert sleeps == [30, 30]
    assert postclose.ADJ_READY_MIN == 5000


def test_cmd_run_returns_failure_for_core_failed_but_not_only_steps(tmp_path, monkeypatch):
    import run_daily_chain as chain

    monkeypatch.setattr(chain, "ROOT", tmp_path)
    monkeypatch.setattr(chain, "load_trade_calendar", lambda _cfg: ["2026-12-09"])
    monkeypatch.setattr(chain, "append_run_manifest", lambda _cfg, _log, only_steps=None: {})
    failed_log = {
        "trade_date": "2026-12-09", "steps": {
            "S0b_postclose_ready": {"status": "failed"},
            "S1_daily_increment": {"status": "skipped"},
            "S2_derived_tables": {"status": "skipped"},
            "S2b_market_snapshot": {"status": "skipped"},
        },
    }
    monkeypatch.setattr(chain, "run_chain", lambda *a, **k: failed_log)

    class Args:
        trade_date = "2026-12-09"
        wait_stamp = False
        wait_timeout_sec = 0
        only_steps = None

    assert chain.cmd_run({}, Args()) == 1
    Args.only_steps = "S0b_postclose_ready"
    monkeypatch.setattr(chain, "run_chain", lambda *a, **k: {**failed_log, "steps": {}})
    assert chain.cmd_run({}, Args()) == 0


def test_run_step_command_propagates_target_trade_date(monkeypatch):
    import run_daily_chain as chain

    captured = {}

    class Result:
        returncode = 0
        stdout = ""
        stderr = ""

    def fake_run(*args, **kwargs):
        captured.update(kwargs)
        return Result()

    monkeypatch.setattr(chain.subprocess, "run", fake_run)
    chain.run_step_command({"id": "S2", "cmd": "python scripts/dsde227_derived_refresh.py"}, "2026-12-08", {})
    assert captured["env"]["DS_DE_TRADE_DATE"] == "2026-12-08"


def test_daily_chain_has_dsde288_position_snapshot_steps():
    import yaml

    cfg = yaml.safe_load((ROOT / "config" / "daily_chain.yaml").read_text(encoding="utf-8"))
    ids = [s["id"] for s in cfg["steps"]]
    assert ids.index("S_refresh_position_snapshot") < ids.index("S_sync_account_snapshot") < ids.index("S4_health_report")
