#!/usr/bin/env python3
"""test_sys9_model_health.py —— SYS-9 模型健康熔断单测。

覆盖：
  1. 配置：默认关、YAML 合并、环境变量强制开关、签名词表可配置
  2. 死亡计数：2 次熔断、成功复位、半开探活后重新计时
  3. sweep：窗口内不判死、超时无认领记死、认领后 recover、dry-run 不落盘
  4. 告警：trip 写 alarm.jsonl（JSON 合法、含 role/signature）
  5. 投递过滤：open 停投、half_open 只放一条、closed 原样
  6. 签名扫描：错误签名命中可配置词表
  7. CLI：status / reset / record-death / match
  8. 接线：queue_monitor 能加载 model_health 且默认关不改变行为
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SCRIPTS = REPO / "scripts"


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / filename)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mh = _load("model_health_sys9", "model_health.py")
TZ = mh.TZ


def _now() -> datetime:
    return datetime(2026, 12, 29, 10, 0, 0, tzinfo=TZ)


def _cfg(**kw) -> dict:
    cfg = dict(mh.DEFAULTS)
    cfg.update(kw)
    return cfg


# ------------------------------------------------------------ 1. 配置

def test_default_disabled():
    cfg = mh.load_config()
    assert cfg["enabled"] is False
    assert cfg["death_window_s"] == 180
    assert cfg["max_consecutive_deaths"] == 2
    assert "http 400" in cfg["signatures"]


def test_config_merge(tmp_path):
    p = tmp_path / "mh.yaml"
    p.write_text("enabled: true\ndeath_window_s: 30\nsignatures: [\"boom\"]\n", encoding="utf-8")
    cfg = mh.load_config(p)
    assert cfg["enabled"] is True
    assert cfg["death_window_s"] == 30
    assert cfg["signatures"] == ["boom"]


def test_env_override(tmp_path, monkeypatch):
    p = tmp_path / "mh.yaml"
    p.write_text("enabled: true\n", encoding="utf-8")
    monkeypatch.setenv("FT_MODEL_HEALTH", "off")
    assert mh.load_config(p)["enabled"] is False
    monkeypatch.setenv("FT_MODEL_HEALTH", "on")
    assert mh.load_config(p)["enabled"] is True


# ------------------------------------------------------------ 2. 死亡计数

def test_two_deaths_trip(tmp_path):
    cfg = _cfg()
    r1 = mh.record_death(tmp_path, "de", "http_400", cfg, _now())
    assert r1["tripped"] is False and r1["deaths"] == 1
    r2 = mh.record_death(tmp_path, "de", "http_409", cfg, _now())
    assert r2["tripped"] is True and r2["state"] == "open"
    st = mh.read_state(tmp_path, "de")
    assert st["state"] == "open" and st["deaths"] == 2
    assert st["last_error"] == "http_409"


def test_success_resets(tmp_path):
    cfg = _cfg()
    mh.record_death(tmp_path, "de", "http_400", cfg, _now())
    st = mh.record_success(tmp_path, "de", _now())
    assert st["state"] == "closed" and st["deaths"] == 0
    r = mh.record_death(tmp_path, "de", "http_400", cfg, _now())
    assert r["tripped"] is False and r["deaths"] == 1


def test_half_open_after_interval(tmp_path):
    cfg = _cfg()
    mh.record_death(tmp_path, "de", "s", cfg, _now())
    mh.record_death(tmp_path, "de", "s", cfg, _now())
    st = mh.read_state(tmp_path, "de")
    assert mh.trip_status(st, cfg, _now()) == "open"
    later = _now() + timedelta(seconds=cfg["half_open_s"] + 1)
    assert mh.trip_status(st, cfg, later) == "half_open"


def test_half_open_death_rearm(tmp_path):
    cfg = _cfg()
    mh.record_death(tmp_path, "de", "s", cfg, _now())
    mh.record_death(tmp_path, "de", "s", cfg, _now())
    later = _now() + timedelta(seconds=cfg["half_open_s"] + 1)
    res = mh.record_death(tmp_path, "de", "s", cfg, later)
    assert res["tripped"] is True
    st = mh.read_state(tmp_path, "de")
    assert mh.trip_status(st, cfg, later + timedelta(seconds=1)) == "open"


def test_manual_reset(tmp_path):
    cfg = _cfg()
    mh.record_death(tmp_path, "de", "s", cfg, _now())
    mh.record_death(tmp_path, "de", "s", cfg, _now())
    st = mh.reset(tmp_path, "de", _now())
    assert st["state"] == "closed" and st["deaths"] == 0
    assert mh.trip_status(mh.read_state(tmp_path, "de"), cfg, _now()) == "closed"


# ------------------------------------------------------------ 3. sweep

def test_sweep_within_window_no_death(tmp_path):
    cfg = _cfg()
    mh.write_poll_marker(tmp_path, "de", now=_now())
    ev = mh.sweep_deaths(tmp_path, cfg, _now() + timedelta(seconds=30))
    assert ev == []
    assert mh.read_poll_marker(tmp_path, "de") is not None


def test_sweep_death_then_trip_and_alarm(tmp_path, monkeypatch):
    cfg = _cfg()
    alarm = tmp_path / "alarm.jsonl"
    monkeypatch.setattr(mh, "ALARM_PATH", alarm)
    mh.write_poll_marker(tmp_path, "de", now=_now())
    ev1 = mh.sweep_deaths(tmp_path, cfg, _now() + timedelta(seconds=200))
    assert [e["kind"] for e in ev1] == ["death"]
    mh.write_poll_marker(tmp_path, "de", now=_now() + timedelta(seconds=210))
    ev2 = mh.sweep_deaths(tmp_path, cfg, _now() + timedelta(seconds=400))
    assert [e["kind"] for e in ev2] == ["trip"]
    assert alarm.is_file()
    rec = json.loads(alarm.read_text(encoding="utf-8").strip())
    assert rec["kind"] == "model_circuit_trip"
    assert rec["role"] == "de" and rec["deaths"] == 2
    assert rec["at"] and rec["reasons"]


def test_sweep_claim_recovers(tmp_path):
    cfg = _cfg()
    mh.write_poll_marker(tmp_path, "de", now=_now())
    claimed = _now() + timedelta(seconds=10)
    ev = mh.sweep_deaths(tmp_path, cfg, _now() + timedelta(seconds=200),
                         claim_ts=lambda r: claimed)
    assert [e["kind"] for e in ev] == ["recover"]
    st = mh.read_state(tmp_path, "de")
    assert st["state"] == "closed" and st["deaths"] == 0
    assert mh.read_poll_marker(tmp_path, "de") is None


def test_sweep_dry_run_no_write(tmp_path):
    cfg = _cfg()
    mh.write_poll_marker(tmp_path, "de", now=_now())
    ev = mh.sweep_deaths(tmp_path, cfg, _now() + timedelta(seconds=200), dry_run=True)
    assert ev and ev[0]["dry_run"] is True
    assert mh.read_state(tmp_path, "de")["deaths"] == 0
    assert mh.read_poll_marker(tmp_path, "de") is not None


def test_sweep_signature_from_log(tmp_path, monkeypatch):
    cfg = _cfg()
    log = tmp_path / "poll.log"
    log.write_text("POST /v1/chat -> HTTP 400 Bad Request\n", encoding="utf-8")
    monkeypatch.setattr(mh, "ALARM_PATH", tmp_path / "alarm.jsonl")
    mh.write_poll_marker(tmp_path, "de", log=str(log), now=_now())
    ev = mh.sweep_deaths(tmp_path, cfg, _now() + timedelta(seconds=200),
                         log_path=lambda r: str(log))
    assert ev[0]["signature"] == "http 400"


# ------------------------------------------------------------ 4. 签名

def test_match_signature_configurable():
    assert mh.match_signature("Error: INVALID API KEY", _cfg()) == "invalid api key"
    assert mh.match_signature("everything fine", _cfg()) is None
    assert mh.match_signature("boom happened", _cfg(signatures=["boom"])) == "boom"


def test_match_signature_new_word_no_code_change(tmp_path):
    p = tmp_path / "mh.yaml"
    p.write_text('signatures: ["quota exceeded"]\n', encoding="utf-8")
    cfg = mh.load_config(p)
    assert mh.match_signature("QUOTA EXCEEDED for model", cfg) == "quota exceeded"


# ------------------------------------------------------------ 5. 投递过滤

def test_apply_circuit_open_blocks(tmp_path):
    cfg = _cfg()
    mh.record_death(tmp_path, "de", "s", cfg, _now())
    mh.record_death(tmp_path, "de", "s", cfg, _now())
    cands = [{"role": "de", "inbox_count": 3}]
    kept, skipped = _qm().apply_circuit(mh, tmp_path, cfg, cands, _now())
    assert kept == [] and skipped[0]["state"] == "open"


def test_apply_circuit_half_open_one_probe(tmp_path):
    cfg = _cfg()
    mh.record_death(tmp_path, "de", "s", cfg, _now())
    mh.record_death(tmp_path, "de", "s", cfg, _now())
    cands = [{"role": "de", "inbox_count": 2}, {"role": "de", "inbox_count": 1}]
    later = _now() + timedelta(seconds=cfg["half_open_s"] + 1)
    kept, skipped = _qm().apply_circuit(mh, tmp_path, cfg, cands, later)
    assert len(kept) == 1
    assert [s["reason"] for s in skipped] == ["probe", "half_open_probe_used"]


def test_apply_circuit_closed_keeps_all(tmp_path):
    cfg = _cfg()
    cands = [{"role": "de", "inbox_count": 2}, {"role": "qa", "inbox_count": 1}]
    kept, skipped = _qm().apply_circuit(mh, tmp_path, cfg, cands, _now())
    assert len(kept) == 2 and skipped == []


def _qm():
    return _load("queue_monitor_sys9", "queue_monitor.py")


# ------------------------------------------------------------ 6. CLI

def _run(*args, env=None):
    return subprocess.run([sys.executable, str(SCRIPTS / "model_health.py"), *args],
                          capture_output=True, text=True, env=env)


def test_cli_status_empty(tmp_path):
    r = _run("--queue-root", str(tmp_path), "status")
    assert r.returncode == 0
    assert "enabled=False" in r.stdout


def test_cli_record_death_and_reset(tmp_path):
    q = str(tmp_path)
    assert _run("--queue-root", q, "record-death", "de", "--signature", "http_400").returncode == 0
    assert _run("--queue-root", q, "record-death", "de", "--signature", "http_400").returncode == 0
    r = _run("--queue-root", q, "status", "--role", "de", "--json")
    data = json.loads(r.stdout)
    assert data["roles"][0]["effective"] == "open"
    assert _run("--queue-root", q, "reset", "de").returncode == 0
    r2 = _run("--queue-root", q, "status", "--role", "de", "--json")
    assert json.loads(r2.stdout)["roles"][0]["effective"] == "closed"


def test_cli_match(tmp_path):
    f = tmp_path / "log.txt"
    f.write_text("HTTP 400 Bad Request", encoding="utf-8")
    assert _run("match", "--text-file", str(f)).returncode == 0
    g = tmp_path / "ok.txt"
    g.write_text("all good", encoding="utf-8")
    assert _run("match", "--text-file", str(g)).returncode == 1


# ------------------------------------------------------------ 7. 接线

def test_queue_monitor_loads_model_health():
    qm = _qm()
    mod = qm._import_model_health()
    assert mod is not None
    assert hasattr(mod, "sweep_deaths")
    assert hasattr(mod, "trip_status")
