#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-211 续令③ · L2 契约隔离 / 节拍 / 耐久 回归断言（离线，不联网、不写生产库）

依据：派单-DS-DE-211-续令3-L2契约失败样本隔离与节拍修正-数据工程.md §二 R-1~R-3
      + 复核报告-DS-QA-122 §六 F-1~F-3、§七返工清单

覆盖：
  T1 两档 host 全失败 → 契约 0 文件；failures_*.jsonl 3 条
  T2 3 只只回 2 只   → 契约 2 文件各 1 行；缺失票无文件且进 failures
  T3 全成功          → 契约 3 文件；不产生 failures
  T4 监控联动         → _dsde116 对「全失败产物」报 critical zero_sample，对「缺票产物」报 coverage warning
  T5 节拍             → 注入时钟下连续 4 tick 间隔恒为 120s（与每轮耗时无关）
  T6 防御             → append_samples 直接收到 ok=false 行必须拒绝
  T7 耐久             → 写入路径确实调用 os.fsync

可独立运行：python scripts/dsde211/test_l2_contract.py
也可 pytest：pytest scripts/dsde211/test_l2_contract.py
"""
import importlib.util
import json
import sys
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sampler = _load("live_sampler_sina", "scripts/live_sampler_sina.py")
monitor = _load("monitor_tasks", "scripts/monitor_tasks.py")

TODAY = datetime.now().strftime("%Y-%m-%d")


def _parsed(codes):
    return {c: {"code": c, "name": "MOCK", "open": 10.0, "prev_close": 9.9, "price": 10.1,
                "high": 10.2, "low": 9.8, "volume": 1000, "amount": 10000.0,
                "quote_date": TODAY, "quote_time": "10:00:00"} for c in codes}


def _meta(ok=True):
    return {"host": "hq.sinajs.cn", "rtt_ms": 300.0,
            "attempts": [{"mode": "pool", "trust_env": False, "rtt_ms": 300.0, "ok": ok,
                          "error": None if ok else "timeout"},
                         {"mode": "direct", "trust_env": False, "rtt_ms": None, "ok": ok,
                          "error": None if ok else "timeout"}]}


def _run_case(parsed_codes=None):
    """在临时目录里跑一轮并落盘，返回 (契约文件 dict, failures 行, 临时目录对象)。"""
    td = tempfile.TemporaryDirectory()
    contract = Path(td.name, "dsde116")
    evid = Path(td.name, "dsde211")
    contract.mkdir()
    evid.mkdir()
    orig_s, orig_e = sampler.SAMPLES_DIR, sampler.EVID_DIR
    sampler.SAMPLES_DIR, sampler.EVID_DIR = contract, evid
    try:
        if parsed_codes is None:
            fetch = lambda codes: (None, _meta(False))            # noqa: E731
        else:
            fetch = lambda codes: (_parsed(parsed_codes), _meta(True))   # noqa: E731
        samples = sampler.sample_once(counted=True, fetch_fn=fetch)
        ok_rows, fail_rows = sampler.split_samples(samples)
        written = sampler.append_samples(ok_rows)
        fail_paths = sampler.append_failures(fail_rows, ts="test_ts")
        fails = []
        for p in fail_paths:
            fails += [json.loads(x) for x in Path(p).read_text(encoding="utf-8").splitlines()]
        files = {p.name: len(p.read_text(encoding="utf-8").splitlines())
                 for p in contract.glob("samples_*.jsonl")}
    finally:
        sampler.SAMPLES_DIR, sampler.EVID_DIR = orig_s, orig_e
    return files, fails, td, written


def test_all_fail_writes_no_contract_file():
    files, fails, td, written = _run_case(None)
    with td:
        assert files == {}, f"全失败仍写了契约文件：{files}"
        assert written == []
        assert len(fails) == 3, f"failures 应有 3 条，实际 {len(fails)}"
        for f in fails:
            for k in ("code", "trade_date", "sample_ts", "reason", "attempts"):
                assert k in f and f[k] not in (None, ""), f"failures 缺 {k}: {f}"
            assert len(f["attempts"]) == 2
            assert f["trade_date"] == f["sample_ts"][:10]


def test_partial_missing_code_not_in_contract():
    files, fails, td, _ = _run_case(["600519", "000933"])      # 缺 603235
    with td:
        assert len(files) == 2, f"应只有 2 个成功票文件，实际 {files}"
        assert all(v == 1 for v in files.values()), f"每文件应 1 行：{files}"
        assert not any("603235" in n for n in files), "缺失票不得有契约文件"
        assert len(fails) == 1 and fails[0]["code"] == "603235"
        assert fails[0]["reason"] == "no_price_in_response"


def test_all_ok_no_failures_file():
    files, fails, td, _ = _run_case(["600519", "000933", "603235"])
    with td:
        assert len(files) == 3 and all(v == 1 for v in files.values()), files
        assert fails == []


def test_monitor_sees_total_failure():
    files, fails, td, _ = _run_case(None)
    with td:
        d = Path(td.name, "dsde116")
        chk = monitor.L2BusinessMetricsChecker(
            "de152_monitor",
            {"params": {"dsde116_dir": str(d), "dsde116_expected_stocks": 3},
             "thresholds": {"coverage_min_ratio": 1.0}}, None)
        res = chk._dsde116()
        assert len(res) == 1, res
        assert res[0].level == "critical" and res[0].details.get("metric") == "l2:dsde116_zero_sample", \
            f"总失败必须报 zero_sample critical，实际 {res[0].level}/{res[0].details}"


def test_monitor_sees_partial_coverage():
    files, fails, td, _ = _run_case(["600519", "000933"])
    with td:
        d = Path(td.name, "dsde116")
        chk = monitor.L2BusinessMetricsChecker(
            "de152_monitor",
            {"params": {"dsde116_dir": str(d), "dsde116_expected_stocks": 3},
             "thresholds": {"coverage_min_ratio": 1.0}}, None)
        res = chk._dsde116()
        metrics = {r.details.get("metric"): r for r in res}
        assert "l2:dsde116_coverage" in metrics and metrics["l2:dsde116_coverage"].level == "warning", \
            f"缺票必须报 coverage warning，实际 {[(r.level, r.details) for r in res]}"


def test_pacing_is_exactly_interval():
    clock = {"t": 1000.0}
    sleeps = []

    def fake_clock():
        return clock["t"]

    def fake_sleep(s):
        sleeps.append(s)
        clock["t"] += s

    due = clock["t"] + sampler.INTERVAL
    marks = [clock["t"]]
    for _ in range(3):
        clock["t"] += 2.3                      # 模拟每轮实际耗时 2.3s
        due = sampler.wait_next_tick(due, sleep_fn=fake_sleep, clock=fake_clock)
        marks.append(clock["t"])
    intervals = [round(b - a, 3) for a, b in zip(marks, marks[1:])]
    assert all(abs(i - sampler.INTERVAL) < 0.01 for i in intervals), f"节拍非 120s：{intervals}"
    assert len(sleeps) == 3


def test_append_rejects_non_ok_rows():
    td = tempfile.TemporaryDirectory()
    orig = sampler.SAMPLES_DIR
    sampler.SAMPLES_DIR = Path(td.name)
    try:
        bad = [{"code": "600519", "trade_date": TODAY, "ok": False}]
        try:
            sampler.append_samples(bad)
        except ValueError:
            pass
        else:
            raise AssertionError("append_samples 未拒绝 ok=false 行")
        assert list(Path(td.name).glob("samples_*.jsonl")) == []
    finally:
        sampler.SAMPLES_DIR = orig
        td.cleanup()


def test_fsync_called_on_write():
    calls = {"n": 0}
    orig_fsync = sampler.os.fsync
    sampler.os.fsync = lambda fd: calls.__setitem__("n", calls["n"] + 1)
    try:
        files, fails, td, _ = _run_case(["600519"])
        with td:
            assert calls["n"] >= 1, "写契约后未调用 os.fsync"
    finally:
        sampler.os.fsync = orig_fsync


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    failed = 0
    for t in tests:
        try:
            t()
            print(f"PASS {t.__name__}")
        except AssertionError as e:
            failed += 1
            print(f"FAIL {t.__name__}: {e}")
    print(f"\n{len(tests) - failed}/{len(tests)} passed")
    sys.exit(1 if failed else 0)
