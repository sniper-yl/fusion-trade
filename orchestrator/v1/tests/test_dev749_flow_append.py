"""DS-DEV-749 · flow_append 快照脏值 fail-soft 沙箱测试（tempfile + 环境变量注入）。"""
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SCRIPT = os.path.join(ROOT, "scripts", "flow_append.py")
ROUND = "PM-TEST"
DATE = "2027-01-02"

FLOW_HEADER = "| 日期 | 任务号 | 状态变化 | 回合 | 备注 |\n|---|---|---|---|---|\n"


def _write(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def _run(tmp_path, index_text, snapshot=None, flow=FLOW_HEADER, extra=(), reset_flow=True):
    index = os.path.join(tmp_path, "index.md")
    flow_path = os.path.join(tmp_path, "flow.md")
    snap = os.path.join(tmp_path, "snapshot.json")
    _write(index, index_text)
    if flow is not None and reset_flow:
        _write(flow_path, flow)
    if snapshot is not None:
        with open(snap, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(snapshot, fh, ensure_ascii=False, indent=1)
    env = os.environ.copy()
    env["FT_FLOW_INDEX"] = index
    env["FT_FLOW_FLOW"] = flow_path
    env["FT_FLOW_SNAP"] = snap
    proc = subprocess.run(
        [sys.executable, SCRIPT, "--回合", ROUND, "--日期", DATE, *extra],
        cwd=ROOT, env=env, text=True, capture_output=True, timeout=60,
    )
    return proc, index, flow_path, snap


def _index(*rows):
    lines = [
        "# 索引",
        "",
        "## 系统线任务表（1–4999，PM 维护）",
        "",
        "| 编号 | 任务 | 状态 |",
        "|---|---|---|",
    ]
    for seq, name, status in rows:
        lines.append(f"| {seq} | {name} | {status} |")
    lines += ["", "## 策略线任务表（5001–9999，策略守门人维护）", "",
              "| 编号 | 任务 | 状态 |", "|---|---|---|"]
    return "\n".join(lines) + "\n"


def _flow_rows(text):
    return [l for l in text.splitlines() if l.startswith("|") and "|---" not in l][1:]


def test_dirty_dict_snapshot_normalizes_and_diffs(tmp_path):
    snap = {"744": {"status": "执行中", "updated": "2026-12-29T07:40:00Z"}}
    proc, _, flow_path, snap_path = _run(
        tmp_path, _index(("744", "x", "待复核")), snapshot=snap)
    assert proc.returncode == 0, proc.stderr
    assert "WARN 快照条目归一" in proc.stdout
    rows = _flow_rows(open(flow_path, encoding="utf-8").read())
    assert rows == [f"| {DATE} | 744 | 执行中→待复核 | {ROUND} | |"]
    saved = json.load(open(snap_path, encoding="utf-8"))
    assert saved["744"] == "待复核"
    assert all(isinstance(v, str) for v in saved.values())


def test_dirty_dict_invalid_entries_dropped_with_warn(tmp_path):
    snap = {
        "744": {"updated": "no-status"},
        "745": {"status": "不存在的状态"},
        "746": [1, 2],
        "747": 7,
        "748": "已派发",
    }
    proc, _, flow_path, snap_path = _run(
        tmp_path,
        _index(("744", "a", "待复核"), ("745", "b", "执行中"),
               ("746", "c", "结案"), ("747", "d", "暂缓"), ("748", "e", "执行中")),
        snapshot=snap,
    )
    assert proc.returncode == 0, proc.stderr
    out = proc.stdout
    assert "WARN 快照条目归一" in out
    assert "已丢弃" in out
    rows = _flow_rows(open(flow_path, encoding="utf-8").read())
    assert any(r.startswith(f"| {DATE} | 748 | 已派发→执行中 |") for r in rows)
    assert not any("| 744 |" in r or "| 745 |" in r or "| 746 |" in r or "| 747 |" in r for r in rows)
    saved = json.load(open(snap_path, encoding="utf-8"))
    assert saved == {"744": "待复核", "745": "执行中", "746": "结案",
                     "747": "暂缓", "748": "执行中"}
    assert all(isinstance(v, str) for v in saved.values())


def test_append_and_second_run_is_idempotent(tmp_path):
    snap = {"744": "已派发"}
    proc1, _, flow_path, _ = _run(
        tmp_path, _index(("744", "x", "待复核")), snapshot=snap)
    assert proc1.returncode == 0, proc1.stderr
    assert "已追加 1 行流水" in proc1.stdout
    assert "| 744 | 已派发→待复核 |" in open(flow_path, encoding="utf-8").read()
    before = open(flow_path, "rb").read()
    proc2, _, _, _ = _run(
        tmp_path, _index(("744", "x", "待复核")),
        snapshot=json.load(open(_snap_path(tmp_path), encoding="utf-8")), reset_flow=False)
    assert proc2.returncode == 0, proc2.stderr
    assert "无状态变化，流水未追加。" in proc2.stdout
    assert open(flow_path, "rb").read() == before


def _snap_path(tmp_path):
    return os.path.join(tmp_path, "snapshot.json")


def test_diff_duplicate_suffixed_ids_append_individually(tmp_path):
    snap = {"788": "执行中", "788-1": "已派发"}
    proc, _, flow_path, _ = _run(
        tmp_path,
        _index(("788", "a", "待复核"), ("788-1", "a续", "结案")),
        snapshot=snap,
    )
    assert proc.returncode == 0, proc.stderr
    rows = _flow_rows(open(flow_path, encoding="utf-8").read())
    assert len(rows) == 2
    assert any(r.startswith(f"| {DATE} | 788 | 执行中→待复核 |") for r in rows)
    assert any(r.startswith(f"| {DATE} | 788-1 | 已派发→结案 |") for r in rows)
    assert not any("788, 788-1" in r for r in rows)


def test_baseline_snapshot_mode_writes_only_snapshot(tmp_path):
    proc, _, flow_path, snap_path = _run(
        tmp_path, _index(("744", "x", "已派发")), snapshot=None, extra=("--snapshot",))
    assert proc.returncode == 0, proc.stderr
    assert "未追加流水" in proc.stdout
    assert os.path.exists(snap_path)
    saved = json.load(open(snap_path, encoding="utf-8"))
    assert saved == {"744": "已派发"}
    assert all(isinstance(v, str) for v in saved.values())
    assert open(flow_path, encoding="utf-8").read() == FLOW_HEADER


def test_snapshot_after_dirty_run_contains_only_strings(tmp_path):
    snap = {"744": {"status": "执行中", "updated": "x"}}
    proc, _, _, snap_path = _run(tmp_path, _index(("744", "x", "待复核")), snapshot=snap)
    assert proc.returncode == 0, proc.stderr
    saved = json.load(open(snap_path, encoding="utf-8"))
    assert saved
    assert all(isinstance(k, str) and isinstance(v, str) for k, v in saved.items())


def test_invalid_dirty_values_dropped_and_valid_diff_kept(tmp_path):
    snap = {
        "744": {"status": "非法状态"},
        "745": "已派发",
        "746": 42,
    }
    proc, _, flow_path, _ = _run(
        tmp_path,
        _index(("744", "a", "待复核"), ("745", "b", "执行中"), ("746", "c", "结案")),
        snapshot=snap,
    )
    assert proc.returncode == 0, proc.stderr
    assert "WARN 快照条目归一" in proc.stdout
    rows = _flow_rows(open(flow_path, encoding="utf-8").read())
    assert len(rows) == 1
    assert rows[0].startswith(f"| {DATE} | 745 | 已派发→执行中 |")