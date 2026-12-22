#!/usr/bin/env python3
"""orchestrator/v1 · tests/test_ds_dev_354_stage.py —— DS-DEV-354 D-4 单测

锁定 `v1bridge.validate` 新增的 front-matter stage 一致性判据（派单 §三-A A2 T1–T4）：
  T1  fm.stage 与期望阶段不同 → 拒收，reason 含 `stage_mismatch:`，且不进 warnings 通道；
  T2  fm 缺 stage → 不拒收（沿用 DS-DEV-352 A3 legacy 三态），meta.warnings 含 `stage_missing:`；
  T3  fm.stage 与期望一致 → 不新增 reason / warning，行为与修复前一致；
  T4  比较基准是 validate 形参 `stage`（= board 当前阶段），不从文件名/路径推断（infer_stage 未改动）：
      同一 DONE（路径段 dev、fm.stage=dev）分别以 stage='dev' 与 stage='check' 调用 → 前者收、后者 stage_mismatch。

不写真实仓库状态、不碰任何纲领/索引/台账；全部 tempfile 夹具。
运行：PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests/test_ds_dev_354_stage.py -q
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
import v1bridge  # noqa: E402

TID = "DS-DEV-354"
TASK = {"task_id": TID, "role": "DEV"}  # expected_role(task,'dev') == 'dev'


def _done(tmp_path: Path, stage_line: str) -> Path:
    """在 sessions/dev/ 下造一张 DONE：path 段=dev，front-matter 由 stage_line 控制。"""
    d = tmp_path / "dev"
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"DONE_{TID}.md"
    p.write_text(
        "---\n"
        f"task_id: {TID}\n"
        "role: dev\n"
        f"{stage_line}"
        "---\n\n# DONE\n",
        encoding="utf-8",
    )
    return p


def _v(tmp_path, stage_line, stage):
    done = _done(tmp_path, stage_line)
    # pending_epoch=0 → 非「无登记」、mtime>0 → 不触发倒挂，隔离出 stage 判据
    return v1bridge.validate(TASK, done, stage, 0)


def test_t1_stage_mismatch_rejects(tmp_path):
    ok, reasons, meta = _v(tmp_path, "stage: check\n", "dev")
    assert ok is False
    assert any(r.startswith("stage_mismatch:") for r in reasons), reasons
    # stage_mismatch 不进 warnings 通道（阻断而非告警）
    assert not any("stage_mismatch:" in w for w in meta["warnings"]), meta["warnings"]


def test_t2_stage_missing_is_warning_not_reject(tmp_path):
    ok, reasons, meta = _v(tmp_path, "", "dev")  # 无 stage 行
    assert ok is True, reasons
    assert any(w.startswith("stage_missing:") for w in meta["warnings"]), meta["warnings"]
    assert not any(r.startswith("stage_mismatch:") for r in reasons), reasons


def test_t3_stage_match_unchanged(tmp_path):
    ok, reasons, meta = _v(tmp_path, "stage: dev\n", "dev")
    assert ok is True, reasons
    assert not any(r.startswith("stage_mismatch:") for r in reasons), reasons
    assert not any("stage_missing:" in w for w in meta["warnings"]), meta["warnings"]


def test_t4_basis_is_stage_arg_not_filename(tmp_path):
    # 同一 DONE：path 段 dev、fm.stage=dev。stage 形参换成 check（expected_role 仍 dev）→ 应 stage_mismatch
    done = _done(tmp_path, "stage: dev\n")
    ok_dev, r_dev, _ = v1bridge.validate(TASK, done, "dev", 0)
    assert ok_dev is True, r_dev
    ok_chk, r_chk, _ = v1bridge.validate(TASK, done, "check", 0)
    assert ok_chk is False
    assert any(r.startswith("stage_mismatch:") for r in r_chk), r_chk


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
