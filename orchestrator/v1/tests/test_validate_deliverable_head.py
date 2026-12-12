from pathlib import Path

# PYTHONPATH 由 cobble/runner 指向沙箱 orchestrator/v1（本文件同目录）
import orchestrator  # noqa: E402


def _w(tmp_path: Path, name: str, first: str) -> Path:
    p = tmp_path / name
    p.write_text(first + "\n正文\n", encoding="utf-8")
    return p


def test_accepts_matching_delivery(tmp_path: Path):
    p = _w(tmp_path, "交付-DS-DEV-299-test.md", "# 交付：DS-DEV-299 · close 闸门交付件内容校验")
    assert orchestrator.validate_deliverable_head(p, "DS-DEV-299") is True


def test_rejects_dispatch_copy_first_line(tmp_path: Path):
    p = _w(tmp_path, "交付-DS-DEV-299-test.md", "# 派单：DS-DEV-299 · close 闸门交付件内容校验")
    assert orchestrator.validate_deliverable_head(p, "DS-DEV-299") is False


def test_rejects_other_tid_first_line(tmp_path: Path):
    p = _w(tmp_path, "交付-DS-DEV-299-test.md", "# 交付：DS-DEV-296 · 别的单")
    assert orchestrator.validate_deliverable_head(p, "DS-DEV-299") is False


def test_ascii_colon_variant_blocks_with_reason(tmp_path: Path):
    # 派单名义判据是全角「# 交付：」；ASCII 冒号(#交付:)不算合规 → 走打回，不静默放行
    p = _w(tmp_path, "交付-DS-DEV-299-test.md", "#交付:DS-DEV-299 无空格版")
    assert orchestrator.validate_deliverable_head(p, "DS-DEV-299") is False


def test_tid_prefix_does_not_match_longer_tid(tmp_path: Path):
    p = _w(tmp_path, "交付-DS-DEV-299-test.md", "# 交付：DS-DEV-2991 · 错单")
    assert orchestrator.validate_deliverable_head(p, "DS-DEV-299") is False


def test_architecture_ruling_first_line_is_exempt(tmp_path: Path):
    p = _w(tmp_path, "裁定-DS-AR-071-test.md", "# 裁定：交付件内容校验")
    assert orchestrator.validate_deliverable_head(p, "DS-AR-071") is True


def test_architecture_judgment_first_line_is_exempt(tmp_path: Path):
    p = _w(tmp_path, "架构判定-DS-AR-071-test.md", "# 架构判定：交付件内容校验")
    assert orchestrator.validate_deliverable_head(p, "DS-AR-071") is True


def test_ruling_file_with_dispatch_first_line_rejected(tmp_path: Path):
    p = _w(tmp_path, "裁定-DS-AR-071-test.md", "# 派单：DS-AR-071")
    assert orchestrator.validate_deliverable_head(p, "DS-AR-071") is False


def test_find_deliverable_return_shape_unchanged():
    # 检查 R1 未改 find_deliverable 的返回语义（仍返回 Path|None，不返回校验结果）
    task = {"flow_override": str(Path(__file__).resolve().parent / "_no_such_flow_dir")}
    assert orchestrator.find_deliverable(task, "DS-DEV-299", None) is None
