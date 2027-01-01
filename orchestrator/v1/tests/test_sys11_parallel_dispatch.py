#!/usr/bin/env python3
"""test_sys11_parallel_dispatch.py —— SYS-11 自动多会话并行投递单测（DS-DEV-741）。

覆盖派单 §四 判据 C2–C8 与反例 R1–R5（全沙箱，真实代码路径）：
  C2  上限配置化：de 2 / dev 2 / qa 2 / ar 1；pm/guardian/supervisor 上限=0
  C3  冲突判定接 SYS-10 pair_conflict：表/外部源/工作区/parallel_ok/缺块 fail-closed
  C4  熔断联动：open → 0 条；half_open → 只 1 条探活；解除后恢复
  C5  灰度默认关：enabled=false 零行为变化（R1）
  C6  冷却粒度：按「角色+票」防同一票重复投
  C7  poll_parallel 日志：角色/在手数/上限/本轮新开数/跳过原因
  C8  claimant 唯一：并发认领同一票仅一个成功（R5）
  R1–R5 反例逐条
"""
from __future__ import annotations

import sys
import threading
from pathlib import Path
from types import SimpleNamespace

_V1 = Path(__file__).resolve().parents[1]
_REPO = _V1.parent.parent
sys.path.insert(0, str(_REPO / "scripts"))

import queue_monitor as qm  # noqa: E402
import queue_ticket as qt  # noqa: E402


# --------------------------------------------------------------------------- #
# 沙箱 helpers
# --------------------------------------------------------------------------- #
def _mk_queue(tmp_path: Path) -> qt.Queue:
    qroot = tmp_path / "queue"
    for sub in ("inbox", "claimed/dev", "claimed/qa", "claimed/de", "claimed/ar",
                "outbox", "bad", "pm_inbox", "_log", "_state"):
        (qroot / sub).mkdir(parents=True, exist_ok=True)
    return qt.Queue(qroot)


def _dispatch(path: Path, ann: dict | None) -> Path:
    """写一张带 conflict 机读块的派单件（ann=None → 无冲突块）。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    if ann is None:
        path.write_text("# 派单：X\n\n## §一 背景\n无冲突块\n", encoding="utf-8")
        return path
    lines = ["# 派单：X · 测试", "", "```yaml", "conflict:"]
    for k, v in ann.items():
        if isinstance(v, list):
            lines.append(f"  {k}: [{', '.join(repr(x) for x in v)}]")
        elif isinstance(v, bool):
            lines.append(f"  {k}: {'true' if v else 'false'}")
        else:
            lines.append(f'  {k}: "{v}"')
    lines.append("```")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _ann(writes=(), reads=(), ext="", paths=(), ok=True) -> dict:
    return {"writes_tables": list(writes), "reads_tables": list(reads),
            "external_source": ext, "workspace_paths": list(paths),
            "parallel_ok": ok}


def _inbox_ticket(q: qt.Queue, tid: str, role: str, pointer: str | Path,
                  attempt: int = 1) -> Path:
    p = q.inbox / f"{tid}.{attempt}.md"
    fm = qt.make_ticket_fm(tid, role, "dev", "P1", attempt,
                           pointer=str(pointer), by="PM")
    qt.write_ticket(p, fm, f"# 待办：{tid}\n")
    return p


def _claimed_ticket(q: qt.Queue, tid: str, role: str, pointer: str | Path,
                    attempt: int = 1) -> Path:
    p = q.claimed_role(role) / f"{tid}.{attempt}.md"
    fm = qt.make_ticket_fm(tid, role, "dev", "P1", attempt,
                           pointer=str(pointer), by="PM")
    fm["claimant"] = "pid-live"
    fm["claimed_at"] = qt.now_iso()
    fm["lease_until"] = (qt.parse_iso(qt.now_iso()).replace(year=2099)).isoformat()
    qt.write_ticket(p, fm, f"# 待办：{tid}\n")
    return p


def _cfg(enabled=True, gray=("qa",), limits=None, threshold=2) -> dict:
    base = {"de": 2, "dev": 2, "qa": 2, "ar": 1,
            "pm": 0, "guardian": 0, "supervisor": 0}
    if limits:
        base.update(limits)
    return {"enabled": enabled, "gray_roles": list(gray), "limits": base,
            "inbox_multi_threshold": threshold}


def _events(q: qt.Queue, kind: str | None = None) -> list[dict]:
    out: list[dict] = []
    for f in sorted(q.log.glob("*.jsonl")):
        for line in f.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            import json
            rec = json.loads(line)
            if kind is None or rec.get("kind") == kind:
                out.append(rec)
    return out


def _plan(q: qt.Queue, cfg: dict, *, cooldown_s: int = 1800) -> list[dict]:
    now = qt.parse_iso(qt.now_iso())
    cands, _ = qm.plan_round(q, {}, cooldown_s, now, no_spawn=False, parallel_cfg=cfg)
    return cands


def _tids(cands: list[dict]) -> list[str]:
    return [c["ticket"].get("tid") for c in cands]


# --------------------------------------------------------------------------- #
# C2 配置化
# --------------------------------------------------------------------------- #
def test_config_defaults_from_repo_yaml():
    cfg = qm.load_parallel_config()
    # 2026-12-31 用户指令开灰度 dev+qa（PM-1799），阈值临时 1
    assert cfg["enabled"] is True
    assert cfg["gray_roles"] == ["dev", "qa"]
    assert cfg["limits"]["de"] == 2 and cfg["limits"]["dev"] == 2
    assert cfg["limits"]["qa"] == 2 and cfg["limits"]["ar"] == 1
    assert cfg["limits"]["pm"] == 0
    assert cfg["limits"]["guardian"] == 0
    assert cfg["limits"]["supervisor"] == 0
    assert cfg["inbox_multi_threshold"] == 1


def test_config_missing_or_bad_yaml_fails_safe(tmp_path):
    assert qm.load_parallel_config(tmp_path / "nope.yaml")["enabled"] is False
    bad = tmp_path / "bad.yaml"
    bad.write_text("enabled: [unclosed\n", encoding="utf-8")
    assert qm.load_parallel_config(bad)["enabled"] is False
    good = tmp_path / "p.yaml"
    good.write_text("enabled: true\ngray_roles: [qa]\nlimits: {qa: 3}\n"
                    "inbox_multi_threshold: 4\n", encoding="utf-8")
    c = qm.load_parallel_config(good)
    assert c["enabled"] is True and c["gray_roles"] == ["qa"]
    assert c["limits"]["qa"] == 3 and c["inbox_multi_threshold"] == 4


def test_pm_guardian_supervisor_forced_zero():
    cfg = _cfg(limits={"pm": 5, "guardian": 5, "supervisor": 5})
    for role in ("pm", "guardian", "supervisor"):
        assert qm._role_parallel_limit(cfg, role) == 0
        assert qm._parallel_active(cfg, role) is False


def test_ar_limit_1_single_slot(tmp_path):
    q = _mk_queue(tmp_path)
    cfg = _cfg(gray=("ar",))
    for i in (1, 2, 3):
        d = _dispatch(tmp_path / f"d{i}.md", _ann(paths=[f"ws/a{i}/"]))
        _inbox_ticket(q, f"SL-AR-90{i}", "ar", d)
    assert len(_plan(q, cfg)) == 1


# --------------------------------------------------------------------------- #
# C5 / R1 灰度默认关
# --------------------------------------------------------------------------- #
def test_r1_disabled_zero_behavior_single(tmp_path):
    q = _mk_queue(tmp_path)
    cfg = _cfg(enabled=False)
    for i in (1, 2, 3):
        d = _dispatch(tmp_path / f"d{i}.md", _ann(paths=[f"ws/a{i}/"]))
        _inbox_ticket(q, f"DS-QA-90{i}", "qa", d)
    cands = _plan(q, cfg)
    assert len(cands) == 1  # 与基线一致：单飞串行
    ev = _events(q, "poll_parallel")
    assert ev and ev[-1]["skipped"].get("gray_off")


def test_non_gray_role_unaffected(tmp_path):
    q = _mk_queue(tmp_path)
    cfg = _cfg(gray=("qa",))
    for i in (1, 2, 3):
        d = _dispatch(tmp_path / f"d{i}.md", _ann(paths=[f"ws/d{i}/"]))
        _inbox_ticket(q, f"DS-DEV-90{i}", "dev", d)
    assert len(_plan(q, cfg)) == 1  # dev 不在灰度白名单 → 串行


def test_threshold_below_single(tmp_path):
    q = _mk_queue(tmp_path)
    cfg = _cfg(threshold=2)
    d = _dispatch(tmp_path / "d1.md", _ann(paths=["ws/a/"]))
    _inbox_ticket(q, "DS-QA-901", "qa", d)
    cands = _plan(q, cfg)
    assert len(cands) == 1
    ev = _events(q, "poll_parallel")
    assert ev and "threshold" in ev[-1]["skipped"]


# --------------------------------------------------------------------------- #
# C3 / R3 冲突判定
# --------------------------------------------------------------------------- #
def test_parallel_two_nonconflicting(tmp_path):
    q = _mk_queue(tmp_path)
    cfg = _cfg()
    d1 = _dispatch(tmp_path / "d1.md", _ann(paths=["ws/a/"]))
    d2 = _dispatch(tmp_path / "d2.md", _ann(paths=["ws/b/"]))
    _inbox_ticket(q, "DS-QA-901", "qa", d1)
    _inbox_ticket(q, "DS-QA-902", "qa", d2)
    cands = _plan(q, cfg)
    assert sorted(_tids(cands)) == ["DS-QA-901", "DS-QA-902"]
    ev = _events(q, "poll_parallel")
    assert ev and ev[-1]["new_opened"] == 2 and ev[-1]["limit"] == 2
    assert all(c.get("parallel") for c in cands)
    # 每票独立 key（角色+票）
    assert len({c["key"] for c in cands}) == 2


def test_r3_write_write_conflict_serialized(tmp_path):
    q = _mk_queue(tmp_path)
    cfg = _cfg()
    d1 = _dispatch(tmp_path / "d1.md", _ann(writes=["trades"]))
    d2 = _dispatch(tmp_path / "d2.md", _ann(writes=["trades"]))
    _inbox_ticket(q, "DS-QA-901", "qa", d1)
    _inbox_ticket(q, "DS-QA-902", "qa", d2)
    cands = _plan(q, cfg)
    assert len(cands) == 1
    ev = _events(q, "poll_parallel")
    assert ev[-1]["skipped"].get("conflict")
    assert _events(q, "poll_parallel_conflict")


def test_conflict_write_read_symmetric(tmp_path):
    q = _mk_queue(tmp_path)
    cfg = _cfg()
    d1 = _dispatch(tmp_path / "d1.md", _ann(writes=["trades"]))
    d2 = _dispatch(tmp_path / "d2.md", _ann(reads=["trades"]))
    _inbox_ticket(q, "DS-QA-901", "qa", d1)
    _inbox_ticket(q, "DS-QA-902", "qa", d2)
    assert len(_plan(q, cfg)) == 1


def test_read_read_no_conflict(tmp_path):
    q = _mk_queue(tmp_path)
    cfg = _cfg()
    d1 = _dispatch(tmp_path / "d1.md", _ann(reads=["trades"]))
    d2 = _dispatch(tmp_path / "d2.md", _ann(reads=["trades"]))
    _inbox_ticket(q, "DS-QA-901", "qa", d1)
    _inbox_ticket(q, "DS-QA-902", "qa", d2)
    assert len(_plan(q, cfg)) == 2


def test_conflict_external_source(tmp_path):
    q = _mk_queue(tmp_path)
    cfg = _cfg()
    d1 = _dispatch(tmp_path / "d1.md", _ann(ext="tdx"))
    d2 = _dispatch(tmp_path / "d2.md", _ann(ext="tdx"))
    _inbox_ticket(q, "DS-QA-901", "qa", d1)
    _inbox_ticket(q, "DS-QA-902", "qa", d2)
    assert len(_plan(q, cfg)) == 1


def test_conflict_workspace_overlap(tmp_path):
    q = _mk_queue(tmp_path)
    cfg = _cfg()
    d1 = _dispatch(tmp_path / "d1.md", _ann(paths=["scripts/"]))
    d2 = _dispatch(tmp_path / "d2.md", _ann(paths=["scripts/queue_monitor.py"]))
    _inbox_ticket(q, "DS-QA-901", "qa", d1)
    _inbox_ticket(q, "DS-QA-902", "qa", d2)
    assert len(_plan(q, cfg)) == 1


def test_conflict_parallel_ok_false(tmp_path):
    q = _mk_queue(tmp_path)
    cfg = _cfg()
    d1 = _dispatch(tmp_path / "d1.md", _ann(ok=False, paths=["ws/a/"]))
    d2 = _dispatch(tmp_path / "d2.md", _ann(paths=["ws/b/"]))
    _inbox_ticket(q, "DS-QA-901", "qa", d1)
    _inbox_ticket(q, "DS-QA-902", "qa", d2)
    assert len(_plan(q, cfg)) == 1


def test_missing_conflict_block_fail_closed(tmp_path):
    q = _mk_queue(tmp_path)
    cfg = _cfg()
    d1 = _dispatch(tmp_path / "d1.md", None)  # 无机读块 → fail-closed
    d2 = _dispatch(tmp_path / "d2.md", _ann(paths=["ws/b/"]))
    _inbox_ticket(q, "DS-QA-901", "qa", d1)
    _inbox_ticket(q, "DS-QA-902", "qa", d2)
    assert len(_plan(q, cfg)) == 1


# --------------------------------------------------------------------------- #
# C2 / R2 上限
# --------------------------------------------------------------------------- #
def test_r2_limit_2_third_not_dispatched(tmp_path):
    q = _mk_queue(tmp_path)
    cfg = _cfg()
    for i in (1, 2, 3):
        d = _dispatch(tmp_path / f"d{i}.md", _ann(paths=[f"ws/a{i}/"]))
        _inbox_ticket(q, f"DS-QA-90{i}", "qa", d)
    cands = _plan(q, cfg)
    assert len(cands) == 2
    ev = _events(q, "poll_parallel")
    assert ev[-1]["limit"] == 2 and ev[-1]["new_opened"] == 2
    assert ev[-1]["skipped"].get("limit")


def test_live_claimed_reduces_cap(tmp_path):
    q = _mk_queue(tmp_path)
    cfg = _cfg()
    dl = _dispatch(tmp_path / "dl.md", _ann(paths=["ws/live/"]))
    _claimed_ticket(q, "DS-QA-900", "qa", dl)
    d1 = _dispatch(tmp_path / "d1.md", _ann(paths=["ws/a1/"]))
    d2 = _dispatch(tmp_path / "d2.md", _ann(paths=["ws/a2/"]))
    _inbox_ticket(q, "DS-QA-901", "qa", d1)
    _inbox_ticket(q, "DS-QA-902", "qa", d2)
    cands = _plan(q, cfg)
    assert len(cands) == 1  # 上限 2 − 在手 1 = 1
    ev = _events(q, "poll_parallel")
    assert ev[-1]["claimed_live"] == 1 and ev[-1]["new_opened"] == 1


def test_live_claimed_conflict_blocks_all(tmp_path):
    q = _mk_queue(tmp_path)
    cfg = _cfg()
    dl = _dispatch(tmp_path / "dl.md", _ann(writes=["trades"]))
    _claimed_ticket(q, "DS-QA-900", "qa", dl)
    d1 = _dispatch(tmp_path / "d1.md", _ann(writes=["trades"]))
    d2 = _dispatch(tmp_path / "d2.md", _ann(reads=["trades"]))
    _inbox_ticket(q, "DS-QA-901", "qa", d1)
    _inbox_ticket(q, "DS-QA-902", "qa", d2)
    cands = _plan(q, cfg)
    assert cands == []
    assert _events(q, "poll_claimed_busy")  # 713/361 合同事件仍在
    ev = _events(q, "poll_parallel")
    assert set(ev[-1]["skipped"].get("conflict", [])) == {"DS-QA-901", "DS-QA-902"}


# --------------------------------------------------------------------------- #
# C6 冷却粒度
# --------------------------------------------------------------------------- #
def test_cooldown_per_ticket(tmp_path):
    q = _mk_queue(tmp_path)
    cfg = _cfg()
    d1 = _dispatch(tmp_path / "d1.md", _ann(paths=["ws/a1/"]))
    d2 = _dispatch(tmp_path / "d2.md", _ann(paths=["ws/a2/"]))
    _inbox_ticket(q, "DS-QA-901", "qa", d1)
    _inbox_ticket(q, "DS-QA-902", "qa", d2)
    # 项 8（2027-01-01 用户批准）：冷却只防空转，可行动票绕同票冷却立即投；
    # T1 冷却内仍可投，与 T2 并行（重复投由 claimed/单飞/冲突判定防）
    ledger = {"poll|qa|DS-QA-901|1": qt.now_iso()}
    now = qt.parse_iso(qt.now_iso())
    cands, _ = qm.plan_round(q, ledger, 1800, now, no_spawn=False, parallel_cfg=cfg)
    assert sorted(_tids(cands)) == ["DS-QA-901", "DS-QA-902"]
    assert _events(q, "poll_cooldown_bypass")


# --------------------------------------------------------------------------- #
# C4 / R4 熔断联动
# --------------------------------------------------------------------------- #
def _fake_mh(tmp_path, monkeypatch, enabled=True):
    mh = qm._import_model_health()
    monkeypatch.setattr(mh, "ALARM_PATH", tmp_path / "alarm.jsonl")
    real_load = mh.load_config

    def _load(*a, **k):
        c = dict(real_load(*a, **k))
        c["enabled"] = enabled
        return c
    monkeypatch.setattr(mh, "load_config", _load)
    monkeypatch.setattr(qm, "_import_model_health", lambda: mh)
    return mh


def _two_parallel_candidates(tmp_path):
    q = _mk_queue(tmp_path)
    cfg = _cfg()
    d1 = _dispatch(tmp_path / "d1.md", _ann(paths=["ws/a1/"]))
    d2 = _dispatch(tmp_path / "d2.md", _ann(paths=["ws/a2/"]))
    _inbox_ticket(q, "DS-QA-901", "qa", d1)
    _inbox_ticket(q, "DS-QA-902", "qa", d2)
    return q, _plan(q, cfg)


def test_r4_circuit_open_zero_dispatch(tmp_path, monkeypatch):
    q, cands = _two_parallel_candidates(tmp_path)
    mh = _fake_mh(tmp_path, monkeypatch)
    cfg = mh.load_config()
    now = qt.parse_iso(qt.now_iso())
    mh.record_death(q.root, "qa", "sig", cfg, now)
    mh.record_death(q.root, "qa", "sig", cfg, now)
    kept, skipped = qm.apply_circuit(mh, q.root, cfg, cands, now)
    assert kept == []
    assert all(s["state"] == "open" for s in skipped)
    # 集成：run_round 投递数 = 0 且留 poll_parallel circuit 痕
    polled_calls: list = []
    monkeypatch.setattr(qm, "poll_role",
                        lambda *a, **k: (polled_calls.append(a), {"ok": True})[1])
    qm.run_round(q.root, spawn=True, dry_run=False)
    assert polled_calls == []
    ev = _events(q, "poll_parallel")
    assert any("circuit" in (e.get("skipped") or {}) for e in ev)


def test_circuit_half_open_one_probe(tmp_path, monkeypatch):
    q, cands = _two_parallel_candidates(tmp_path)
    mh = _fake_mh(tmp_path, monkeypatch)
    cfg = mh.load_config()
    now = qt.parse_iso(qt.now_iso())
    mh.record_death(q.root, "qa", "sig", cfg, now)
    mh.record_death(q.root, "qa", "sig", cfg, now)
    later = now + __import__("datetime").timedelta(seconds=cfg["half_open_s"] + 1)
    kept, skipped = qm.apply_circuit(mh, q.root, cfg, cands, later)
    assert len(kept) == 1  # half_open 只放行 1 条探活
    assert any(s["state"] == "half_open" for s in skipped)


# --------------------------------------------------------------------------- #
# C8 / R5 claimant 唯一
# --------------------------------------------------------------------------- #
def test_r5_concurrent_claim_single_winner(tmp_path):
    q = _mk_queue(tmp_path)
    d1 = _dispatch(tmp_path / "d1.md", _ann(paths=["ws/a1/"]))
    _inbox_ticket(q, "DS-QA-901", "qa", d1)
    results: list[int] = []
    lock = threading.Lock()

    def _do(claimant: str) -> None:
        rc = qt.cmd_claim(SimpleNamespace(queue_root=str(q.root), role="qa",
                                          claimant=claimant, json=False,
                                          lease_hours=2))
        with lock:
            results.append(rc)

    threads = [threading.Thread(target=_do, args=(f"pid-{i}",)) for i in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    claimed = qt.iter_tickets(q.claimed_role("qa"))
    assert len(claimed) == 1
    assert len(qt.iter_tickets(q.inbox)) == 0
    assert sum(1 for c in claimed if c.get("claimant")) == 1


# --------------------------------------------------------------------------- #
# 集成：run_round 并行投递两条 + 日志
# --------------------------------------------------------------------------- #
def test_run_round_parallel_two_spawned(tmp_path, monkeypatch):
    q, _ = _two_parallel_candidates(tmp_path)
    monkeypatch.setattr(qm, "load_parallel_config", lambda *a, **k: _cfg())
    calls: list[tuple] = []
    monkeypatch.setattr(qm, "poll_role",
                        lambda role, *a, **k: (calls.append((role, k.get("tid"))),
                                               {"ok": True, "channel": "fake"})[1])
    summary = qm.run_round(q.root, spawn=True, dry_run=False)
    assert len(calls) == 2
    assert {c[1] for c in calls} == {"DS-QA-901", "DS-QA-902"}
    assert {p["tid"] for p in summary["polled"]} == {"DS-QA-901", "DS-QA-902"}
    sent = _events(q, "poll_sent")
    assert {e["tid"] for e in sent} == {"DS-QA-901", "DS-QA-902"}


def test_run_round_disabled_single(tmp_path, monkeypatch):
    q = _mk_queue(tmp_path)
    for i in (1, 2):
        d = _dispatch(tmp_path / f"d{i}.md", _ann(paths=[f"ws/a{i}/"]))
        _inbox_ticket(q, f"DS-QA-90{i}", "qa", d)
    monkeypatch.setattr(qm, "load_parallel_config", lambda *a, **k: _cfg(enabled=False))
    calls: list[tuple] = []
    monkeypatch.setattr(qm, "poll_role",
                        lambda role, *a, **k: (calls.append((role, k.get("tid"))),
                                               {"ok": True, "channel": "fake"})[1])
    qm.run_round(q.root, spawn=True, dry_run=False)
    assert len(calls) == 1  # 灰度关 = 与基线一致
    ev = _events(q, "poll_parallel")
    assert ev and ev[-1]["skipped"].get("gray_off")


def test_parallel_does_not_starve_sibling(tmp_path, monkeypatch):
    """并行同轮投出的两张票，互不记 starved。"""
    q, _ = _two_parallel_candidates(tmp_path)
    monkeypatch.setattr(qm, "load_parallel_config", lambda *a, **k: _cfg())
    monkeypatch.setattr(qm, "poll_role",
                        lambda role, *a, **k: {"ok": True, "channel": "fake"})
    qm.run_round(q.root, spawn=True, dry_run=False)
    for t in qt.iter_tickets(q.inbox):
        assert int(t.get("starved", 0) or 0) == 0
