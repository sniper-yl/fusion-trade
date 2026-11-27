#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-211 · sample_ts 必须是「本地接收时刻」的离线断言（mock，不联网、不写库）

依据：派单-DS-DE-211-续令sample_ts接收时刻修正与旧oneshot心跳R7留痕-数据工程.md §一
      —— 验收：mock 请求耗时 ≥0.2s 时，sample_ts - request_ts ≥ 0.2s；且不得等于请求开始时刻。

可独立运行：python scripts/dsde211/test_sample_ts_receive_time.py
也可 pytest：pytest scripts/dsde211/test_sample_ts_receive_time.py
"""
import importlib.util
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

SPEC = importlib.util.spec_from_file_location(
    "live_sampler_sina", ROOT / "scripts" / "live_sampler_sina.py")
sampler = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(sampler)

_TS_FMT = "%Y-%m-%d %H:%M:%S.%f"


def _fake_fetch_slow(codes):
    """模拟一次耗时 0.3s 的请求，返回 3 只票的合法解析结果。"""
    time.sleep(0.3)
    today = datetime.now().strftime("%Y-%m-%d")
    parsed = {
        code: {"code": code, "name": "MOCK", "open": 10.0, "prev_close": 9.9,
               "price": 10.1, "high": 10.2, "low": 9.8, "volume": 1000,
               "amount": 10000.0, "quote_date": today, "quote_time": "10:00:00"}
        for code, _ in sampler.SYMBOLS
    }
    return parsed, {"host": "hq.sinajs.cn", "rtt_ms": 300.0,
                    "attempts": [{"mode": "pool", "trust_env": False,
                                  "rtt_ms": 300.0, "ok": True, "error": None}]}


def test_sample_ts_is_receive_time_not_request_time():
    samples = sampler.sample_once(counted=False, fetch_fn=_fake_fetch_slow)
    assert len(samples) == 3, samples

    for s in samples:
        req = datetime.strptime(s["request_ts"], _TS_FMT)
        smp = datetime.strptime(s["sample_ts"], _TS_FMT)
        delta = (smp - req).total_seconds()
        # ① sample_ts 必须晚于请求开始，且覆盖 mock 请求耗时（≥0.2s）
        assert delta >= 0.2, f"{s['code']} sample_ts-request_ts={delta:.3f}s < 0.2s（疑似用了请求开始时刻）"
        # ② sample_ts 不得与 request_ts 相同（防退化回旧口径）
        assert s["sample_ts"] != s["request_ts"], f"{s['code']} sample_ts 与 request_ts 相同"
        # ③ 也不得晚于「测试结束时点 + 容差」，即确实是本轮接收时刻而非未来时间
        assert (datetime.now() - smp).total_seconds() < 5.0, f"{s['code']} sample_ts 超出本轮时点"


def test_field_hygiene():
    samples = sampler.sample_once(counted=False, fetch_fn=_fake_fetch_slow)
    for s in samples:
        for f in sampler.REQUIRED_FIELDS:
            assert f in s, f"{s['code']} 缺字段 {f}"
        assert s["source_tag"] == "sina_hq"
        assert s["caliber"] == "sina_local_rtt"
        assert s["query_time"] is None, "query_time 必须为 null（新浪无平台打点字段）"
        assert s["counted"] is False, "selftest/离线样本须 counted=false"
        assert s["trade_date"] == s["sample_ts"][:10], "trade_date 须取接收日"


def test_failover_attempts_are_traced():
    calls = []

    def _fake_fetch_failover(codes):
        calls.append(1)
        return None, {"host": "hq.sinajs.cn", "rtt_ms": None,
                      "attempts": [{"mode": "pool", "ok": False, "error": "timeout"},
                                   {"mode": "direct", "ok": False, "error": "timeout"}]}

    samples = sampler.sample_once(counted=False, fetch_fn=_fake_fetch_failover)
    assert calls, "未调用注入的 fetch"
    assert len(samples) == 3
    for s in samples:
        assert s["ok"] is False
        assert len(s["attempts"]) == 2, "host 回退尝试须逐条留痕"


def test_append_contract_naming_in_tmpdir():
    """落盘契约：samples_<YYYY-MM-DD>_<6位code>.jsonl，每样本 1 行；只写临时目录（不污染 data/dsde116）。"""
    import json
    import tempfile

    samples = sampler.sample_once(counted=False, fetch_fn=_fake_fetch_slow)
    orig = sampler.SAMPLES_DIR
    with tempfile.TemporaryDirectory() as td:
        sampler.SAMPLES_DIR = Path(td)
        try:
            written = sampler.append_samples(samples)
        finally:
            sampler.SAMPLES_DIR = orig
        names = sorted(Path(p).name for p in written)
        assert names == sorted(f"samples_{samples[0]['trade_date']}_{c}.jsonl"
                               for c, _ in sampler.SYMBOLS), names
        for p in written:
            lines = [json.loads(x) for x in Path(td, Path(p).name).read_text(
                encoding="utf-8").splitlines()]
            assert len(lines) == 1
            for f in sampler.REQUIRED_FIELDS:
                assert f in lines[0]


def test_market_status_no_guess():
    # 行情日期非今天 → closed；价格 0 → unknown；AM 行情+AM 本地 → trading
    assert sampler.derive_market_status("2026-01-01", "10:00:00", "2026-11-27", "10:00", 10.1) == "closed"
    assert sampler.derive_market_status("2026-11-27", "10:00:00", "2026-11-27", "10:00", 0.0) == "unknown"
    assert sampler.derive_market_status("2026-11-27", "10:00:00", "2026-11-27", "10:00", 10.1) == "trading"
    assert sampler.derive_market_status("2026-11-27", "15:00:03", "2026-11-27", "20:52", 10.1) == "closed"
    assert sampler.derive_market_status("2026-11-27", "12:00:00", "2026-11-27", "12:00", 10.1) == "unknown"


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
