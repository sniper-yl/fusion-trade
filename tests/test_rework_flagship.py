"""域C新脚本单测：rework_stats 三层口径/遗留超期 + flagship_prereview 脱敏/命门拦截。
合成样本，不读生产数据、不发网络请求。"""
import importlib.util
import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_rework_selftest():
    assert load("rework_stats").selftest() == 0


def test_flagship_selftest():
    assert load("flagship_prereview").selftest() == 0


def test_classify_and_mask():
    rs, fp = load("rework_stats"), load("flagship_prereview")
    assert rs.classify_failed(["Evidence Matrix 七列(E1–E5)", "patch 可应用（基线 --check）"]) == (1, 1)
    masked = fp.mask("token=abc /home/super/x a@b.com 172.18.56.210:3425")
    assert "abc" not in masked and "172.18" not in masked
    assert fp.mengmen_hits("m_cum 上限", ()) and not fp.mengmen_hits("pytest rc=0", ())


def test_seal_window(tmp_path):
    rs = load("rework_stats")
    log = tmp_path / "虚拟团队" / "流转" / "_queue" / "_log"
    log.mkdir(parents=True)
    (log / "2026-12-20.jsonl").write_text(json.dumps(
        {"ts": "2026-12-20T01:00:00+08:00", "kind": "seal", "tid": "DS-DEV-001", "attempt": 1}),
        encoding="utf-8")
    s = rs.seal_stats(rs.load_queue_events(tmp_path), date(2026, 12, 25), date(2027, 1, 1))
    assert s["total"] == 0 and s["rate"] is None  # 窗口外不计
