"""DS-DEV-747 · 常驻投递可行动性（§十三 判据 + busy 不记同票 ledger）单测。

固定函数名按派单 §十一（9 名）+ §十三追加 `test_t_a7_hold_scope`（合计 10）。
全部走真实 sandbox 目录与 `scripts/queue_monitor.py` 内部函数，A3/A4 仅替换
外部投递通道 `poll_role`。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

_V1 = Path(__file__).resolve().parents[1]
_REPO = _V1.parent.parent
sys.path.insert(0, str(_REPO / "scripts"))

import queue_monitor as qm  # noqa: E402
import queue_ticket as qt  # noqa: E402


def _mk_queue(root: Path) -> qt.Queue:
    q = qt.Queue(root)
    for d in q.dirs():
        d.mkdir(parents=True, exist_ok=True)
    return q


def _mk_ticket(q: qt.Queue, tid: str, role: str = "dev") -> Path:
    p = q.inbox / f"{tid}.1.md"
    p.write_text(
        "---\n"
        f"tid: {tid}\nrole: {role}\nstage: check\npriority: P1\nattempt: 1\n"
        "---\n# 待办\n",
        encoding="utf-8")
    return p


def _mk_card(repo: Path, tid: str, stage: str = "test-review",
             fname: str | None = None, pm_step: str | None = None,
             history: list[dict] | None = None) -> Path:
    d = repo / "orchestrator/v1/tasks" / stage
    d.mkdir(parents=True, exist_ok=True)
    p = d / (fname or f"{tid}.json")
    rec = {"task_id": tid, "state": stage}
    if pm_step:
        rec["pm_step"] = pm_step
    if history is not None:
        rec["history"] = history
    p.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
    return p


def _close_history(tid: str | None = None) -> list[dict]:
    return [{"event": "pm_r11_qa_card_wait", "to": "test"},
            {"event": "pm_close_gate_manual", "to": "test-review"}]


def _mk_hold(repo: Path, tid: str, kind: str = "await_sign") -> Path:
    d = repo / "orchestrator/v1/state/hold"
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{tid}.md"
    p.write_text(f"# HOLD：{tid}\n\n- 类型：{kind}\n", encoding="utf-8")
    return p


def _log_text(q: qt.Queue) -> str:
    out = []
    for p in q.log.glob("*.jsonl"):
        out.append(p.read_text(encoding="utf-8"))
    return "\n".join(out)


def _mk_resident_repo(repo: Path, role: str = "pm") -> None:
    (repo / "config").mkdir(parents=True, exist_ok=True)
    (repo / "config/resident_dispatch.yaml").write_text(
        f"enabled: true\ngray_roles: [{role}]\ncooldown_s: 1800\n"
        "max_wakes_per_fingerprint: 3\n", encoding="utf-8")
    cfg = repo / "orchestrator/v1/config"
    cfg.mkdir(parents=True, exist_ok=True)
    (cfg / "agents.yaml").write_text(
        f"roles:\n  {role}:\n    adapters:\n      - type: codebuddy_resident\n",
        encoding="utf-8")


def test_t_a1_hold_cards_excluded(tmp_path):
    """A1（05 §十五.10）：test-review 结案评审卡是 PM 可行动待办，计入。"""
    repo = tmp_path / "repo"
    q = _mk_queue(tmp_path / "qroot")
    (q.pm_inbox / "DS-DEV-700.md").write_text("# 摘要\n", encoding="utf-8")
    # test-review 结案评审：hold await_sign + history 末 pm_close_gate_manual
    _mk_card(repo, "DS-DEV-701", "test-review", history=_close_history())
    _mk_hold(repo, "DS-DEV-701", "await_sign")
    # pm-review 无 hold 卡 → 计入
    _mk_card(repo, "DS-DEV-702", "pm-review", pm_step="review")
    # test-review 非结案评审（无排除依据）→ 计入
    _mk_card(repo, "DS-DEV-703", "test-review")

    items = qm._resident_todo_items("pm", q, repo)
    names = sorted(p.name for p in items)
    assert names == ["DS-DEV-700.md", "DS-DEV-701.json", "DS-DEV-702.json", "DS-DEV-703.json"]


def test_t_a2_mixed_scan_only_actionable(tmp_path):
    """A2：2 个结案评审卡 + 1 条 pm_inbox 摘要 → 全部计入唤醒 PM 签字。"""
    repo = tmp_path / "repo"
    q = _mk_queue(tmp_path / "qroot")
    (q.pm_inbox / "DS-DEV-710.md").write_text("# 未受理摘要\n", encoding="utf-8")
    _mk_card(repo, "DS-DEV-711", "test-review", history=_close_history())
    _mk_card(repo, "DS-DEV-712", "test-review", history=_close_history())
    _mk_hold(repo, "DS-DEV-711", "await_sign")
    _mk_hold(repo, "DS-DEV-712", "await_sign")

    items = qm._resident_todo_items("pm", q, repo)
    assert sorted(p.name for p in items) == ["DS-DEV-710.md", "DS-DEV-711.json", "DS-DEV-712.json"]
    assert "resident_wake_sent" not in _log_text(q)


def test_t_a2_empty_scan_no_wake(tmp_path):
    """A2：纯结案评审样本 → 计入待办唤醒 PM sign close（不等用户）。"""
    repo = tmp_path / "repo"
    q = _mk_queue(tmp_path / "qroot")
    _mk_card(repo, "DS-DEV-721", "test-review", history=_close_history())
    _mk_card(repo, "DS-DEV-722", "test-review", history=_close_history())
    _mk_hold(repo, "DS-DEV-721", "await_sign")
    _mk_hold(repo, "DS-DEV-722", "await_sign")

    items = qm._resident_todo_items("pm", q, repo)
    assert sorted(p.name for p in items) == ["DS-DEV-721.json", "DS-DEV-722.json"]
    # 策略线结案卡只唤醒守门人，不进 PM 待办
    _mk_card(repo, "SL-DEV-723", "test-review", history=_close_history())
    assert "SL-DEV-723.json" not in [p.name for p in qm._resident_todo_items("pm", q, repo)]
    assert [p.name for p in qm._resident_todo_items("guardian", q, repo)] == ["SL-DEV-723.json"]


def test_t_a3_busy_no_ledger(tmp_path, monkeypatch):
    """A3：busy 不记同票 ledger，下一轮同票仍可投递。"""
    root = tmp_path / "qroot"
    q = _mk_queue(root)
    _mk_ticket(q, "DS-DEV-800")
    monkeypatch.setattr(qm, "poll_role", lambda *a, **k: {
        "role": "dev", "ok": True, "channel": "codebuddy_resident",
        "detail": "already_running", "skipped_duplicate": True, "attempts": []})

    qm.run_round(root, spawn=True, dry_run=False, repo_root=tmp_path / "repo")
    ledger = json.loads(qm._ledger_path(q).read_text(encoding="utf-8"))
    assert not any(k.startswith("poll|") for k in ledger)

    # 下一轮（无在飞）同票仍可投递
    monkeypatch.setattr(qm, "poll_role", lambda *a, **k: {
        "role": "dev", "ok": True, "channel": "codebuddy_resident",
        "detail": "delivered", "skipped_duplicate": False, "attempts": []})
    qm.run_round(root, spawn=True, dry_run=False, repo_root=tmp_path / "repo")
    ledger = json.loads(qm._ledger_path(q).read_text(encoding="utf-8"))
    assert any(k.startswith("poll|") for k in ledger)


def test_t_a4_busy_events(tmp_path, monkeypatch):
    """A4：busy 仍写事件留痕，且不 record_wake_gate（不消耗 max_wakes）。"""
    root = tmp_path / "qroot"
    q = _mk_queue(root)
    _mk_ticket(q, "DS-DEV-810")
    monkeypatch.setattr(qm, "load_parallel_config", lambda *a, **k: {
        "enabled": False, "gray_roles": [], "limits": {},
        "conflict_required_for_parallel": True})
    monkeypatch.setattr(qm, "poll_role", lambda *a, **k: {
        "role": "dev", "ok": True, "channel": "codebuddy_resident",
        "detail": "already_running", "skipped_duplicate": True, "attempts": []})

    qm.run_round(root, spawn=True, dry_run=False, repo_root=tmp_path / "repo")

    logs = _log_text(q)
    assert "poll_claimed_busy" in logs or "resident_wake_busy" in logs
    gate = qm._load_wake_gate(q)
    assert not any("dev" in k for k in gate), gate
    ledger = json.loads(qm._ledger_path(q).read_text(encoding="utf-8"))
    assert not any(k.startswith("poll|") for k in ledger)


def test_t_a5_regression_all_green():
    # 元断言：被测入口在位（其余回归由 §三-A A5 全量 pytest 命令覆盖）
    for name in ("_resident_todo_items", "_resident_todo_content",
                 "resident_trigger_round", "run_round", "_card_exclusion"):
        assert hasattr(qm, name)


def test_t_a7_hold_scope(tmp_path):
    """A7（§十三）：pm-review accept/review/r11 + await_sign hold 必须计入；
    test-review close（pm_step=close）计入（PM sign close）；
    user_pause 任何卡排除。"""
    repo = tmp_path / "repo"
    q = _mk_queue(tmp_path / "qroot")
    # pm-review accept + await_sign hold → 必须保留
    _mk_card(repo, "DS-DEV-730", "pm-review", pm_step="accept")
    _mk_hold(repo, "DS-DEV-730", "await_sign")
    # pm-review r11 + await_sign hold → 必须保留
    _mk_card(repo, "DS-DEV-731", "pm-review", pm_step="r11")
    _mk_hold(repo, "DS-DEV-731", "await_sign")
    # test-review close（pm_step=close）→ 计入
    _mk_card(repo, "DS-DEV-732", "test-review", pm_step="close")
    _mk_hold(repo, "DS-DEV-732", "await_sign")
    # test-review 非 close → 保留
    _mk_card(repo, "DS-DEV-733", "test-review")
    # user_pause 在 pm-review 上也排除
    _mk_card(repo, "DS-DEV-734", "pm-review", pm_step="review")
    _mk_hold(repo, "DS-DEV-734", "user_pause")

    items = qm._resident_todo_items("pm", q, repo)
    names = sorted(p.name for p in items)
    assert names == ["DS-DEV-730.json", "DS-DEV-731.json", "DS-DEV-732.json", "DS-DEV-733.json"]


@pytest.mark.parametrize("kind", ["await_done", "drift"])
def test_r1_user_pause_excluded(tmp_path, kind):
    """R1（§十三 改写）：user_pause 任何卡排除；await_done/drift 不单独排除。"""
    repo = tmp_path / "repo"
    q = _mk_queue(tmp_path / "qroot")
    # 正例：user_pause 任何阶段都排除
    _mk_card(repo, "DS-DEV-820", "pm-review", pm_step="review")
    _mk_hold(repo, "DS-DEV-820", "user_pause")
    # 反例：await_done/drift hold 在 pm-review 可行动卡上仍计入
    _mk_card(repo, "DS-DEV-821", "pm-review", pm_step="accept")
    _mk_hold(repo, "DS-DEV-821", kind)

    items = qm._resident_todo_items("pm", q, repo)
    assert sorted(p.name for p in items) == ["DS-DEV-821.json"]


def test_r2_tid_exact_match(tmp_path):
    """R2：hold 以卡内 task_id 精确匹配，不做前缀/子串匹配。"""
    repo = tmp_path / "repo"
    q = _mk_queue(tmp_path / "qroot")
    # 卡文件名与 tid 不同；hold 以 task_id 命中
    _mk_card(repo, "DS-DEV-831", "pm-review", fname="card-x.json",
             pm_step="accept")
    _mk_card(repo, "DS-DEV-8310", "pm-review", pm_step="accept")
    _mk_hold(repo, "DS-DEV-831", "user_pause")

    items = qm._resident_todo_items("pm", q, repo)
    assert sorted(p.name for p in items) == ["DS-DEV-8310.json"]


def test_r3_no_hold_dir_ok(tmp_path):
    """R3：无 state/hold 目录时扫描正常，卡不误排除。"""
    repo = tmp_path / "repo"
    q = _mk_queue(tmp_path / "qroot")
    _mk_card(repo, "DS-DEV-840", "test-review")
    _mk_card(repo, "DS-DEV-841", "pm-review")
    assert not (repo / "orchestrator/v1/state/hold").exists()

    items = qm._resident_todo_items("pm", q, repo)
    assert sorted(p.name for p in items) == ["DS-DEV-840.json", "DS-DEV-841.json"]