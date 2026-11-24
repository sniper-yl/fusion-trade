#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-149 · DSDE116 采样器探测重试策略·三退出语义单元测试。

针对 PM-502 §五 / PM-503 坐实的「开盘打点滞后→单次探测即退→当日 PM 场零样本」根治，
验证 scripts/dsde116_live_sampler.py::probe_trading_session 的三退出语义（R-2）：
  ① 开盘滞后：前 N 次≠交易中、随后=交易中 → 返回 "trading"（放行采集，根治零样本）
  ② 重试后仍非交易中 → 返回 "confirmed_non_trading"（exit 0，含平台口径 caveat）
  ③ 重试耗尽全异常   → 返回 "exhausted_error"（exit 3 非零码）
并锁定重试参数（PROBE_RETRIES 3~5、PROBE_INTERVAL_S 20~30、总窗口 ≤120s）。

零写库（生产库 md5 4c316448… 不变）；mock 注入使测试瞬时完成（不改真实探测参数）。
依据：派单-DS-DE-149 R-1/R-2、PM-502/PM-503。
"""
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import scripts.dsde116_live_sampler as S  # noqa: E402


class _FakeLog:
    """monkeypatch 到 S.log_line，捕获日志输出供断言（R-1 逐次留痕）。"""
    def __init__(self):
        self.lines = []

    def __call__(self, logp, msg):
        self.lines.append(msg)


_DUMMY_LOGP = Path("dummy.log")   # log_line 已被 monkeypatch，logp 不会被真正打开


def _install_fake_log(monkeypatch):
    log = _FakeLog()
    monkeypatch.setattr(S, "log_line", log)
    return log


# ---------------------------------------------------------------------------
# 重试参数锁定（R-1：参数写进脚本常量、3~5 次 × 20~30s、总窗口 ≤2 分钟）
# ---------------------------------------------------------------------------
class TestProbeParams:
    def test_retries_in_range(self):
        assert 3 <= S.PROBE_RETRIES <= 5, S.PROBE_RETRIES

    def test_interval_in_range(self):
        assert 20 <= S.PROBE_INTERVAL_S <= 30, S.PROBE_INTERVAL_S

    def test_total_window_le_2min(self):
        assert S.PROBE_RETRIES * S.PROBE_INTERVAL_S <= 120

    def test_trading_status_literal(self):
        assert S.TRADING_STATUS == "交易中"


# ---------------------------------------------------------------------------
# ① 开盘滞后 → 重试后=交易中 → trading（根治零样本的核心场景）
# ---------------------------------------------------------------------------
class TestLagThenTrading:
    def test_lag_recovers_to_trading(self, monkeypatch):
        """13:00 打点滞后场景：前 2 次午间休市、第 3 次交易中 → 放行采集。"""
        seq = ["午间休市", "午间休市", "交易中"]
        calls = {"n": 0}

        def fake_probe(url, hdr, counted=True):
            ms = seq[min(calls["n"], len(seq) - 1)]
            calls["n"] += 1
            return [{"market_status": ms}]

        sleeps = []
        monkeypatch.setattr(S, "sample_once", fake_probe)
        monkeypatch.setattr(S.time, "sleep", lambda s: sleeps.append(s))
        log = _install_fake_log(monkeypatch)

        st = S.probe_trading_session("u", "h", _DUMMY_LOGP)
        assert st == "trading", st
        assert calls["n"] == 3           # 第 3 次才确认
        assert len(sleeps) == 2          # 前两次各退避一次
        assert any("PROBE_RETRY" in m for m in log.lines)   # 逐次留痕
        assert any("交易日确认" in m for m in log.lines)

    def test_first_probe_trading_no_retry(self, monkeypatch):
        """首次即交易中 → 不重试、不退避。"""
        calls = {"n": 0}

        def fake_probe(url, hdr, counted=True):
            calls["n"] += 1
            return [{"market_status": "交易中"}]

        sleeps = []
        monkeypatch.setattr(S, "sample_once", fake_probe)
        monkeypatch.setattr(S.time, "sleep", lambda s: sleeps.append(s))
        _install_fake_log(monkeypatch)

        st = S.probe_trading_session("u", "h", _DUMMY_LOGP)
        assert st == "trading"
        assert calls["n"] == 1
        assert sleeps == []


# ---------------------------------------------------------------------------
# ② 重试后仍非交易中 → confirmed_non_trading（exit 0 语义）
# ---------------------------------------------------------------------------
class TestConfirmedNonTrading:
    def test_persistent_non_trading(self, monkeypatch):
        """全部重试都≠交易中（拿到读数）→ confirmed_non_trading（含平台口径 caveat）。"""
        calls = {"n": 0}

        def fake_probe(url, hdr, counted=True):
            calls["n"] += 1
            return [{"market_status": "已收盘"}]

        monkeypatch.setattr(S, "sample_once", fake_probe)
        monkeypatch.setattr(S.time, "sleep", lambda s: None)
        log = _install_fake_log(monkeypatch)

        st = S.probe_trading_session("u", "h", _DUMMY_LOGP)
        assert st == "confirmed_non_trading", st
        assert calls["n"] == S.PROBE_RETRIES     # 重试耗尽
        # 日志含确认字样 + 平台口径 caveat
        assert any("NOT_TRADING_DAY_CONFIRMED" in m for m in log.lines)
        assert any("口径 caveat" in m for m in log.lines)

    def test_lag_never_recovers_reports_caveat(self, monkeypatch):
        """13:00 滞后未刷新场景：全程午间休市 → confirmed_non_trading 且日志点明打点滞后。"""
        monkeypatch.setattr(S, "sample_once",
                            lambda url, hdr, counted=True: [{"market_status": "午间休市"}])
        monkeypatch.setattr(S.time, "sleep", lambda s: None)
        log = _install_fake_log(monkeypatch)

        st = S.probe_trading_session("u", "h", _DUMMY_LOGP)
        assert st == "confirmed_non_trading"
        assert any("打点≠交易所" in m for m in log.lines)   # 不自行改判、提请裁定


# ---------------------------------------------------------------------------
# ③ 重试耗尽全异常 → exhausted_error（exit 3 非零码语义）
# ---------------------------------------------------------------------------
class TestExhaustedError:
    def test_all_probe_fail(self, monkeypatch):
        """09:30 连接拒绝场景：全部重试均抛异常 → exhausted_error。"""
        calls = {"n": 0}

        def fake_probe(url, hdr, counted=True):
            calls["n"] += 1
            raise ConnectionError("WinError 10061 连接拒绝")

        monkeypatch.setattr(S, "sample_once", fake_probe)
        monkeypatch.setattr(S.time, "sleep", lambda s: None)
        log = _install_fake_log(monkeypatch)

        st = S.probe_trading_session("u", "h", _DUMMY_LOGP)
        assert st == "exhausted_error", st
        assert calls["n"] == S.PROBE_RETRIES
        assert any("PROBE_FAIL_EXHAUSTED" in m for m in log.lines)

    def test_mixed_error_then_non_trading_is_confirmed(self, monkeypatch):
        """先异常后拿到非交易读数 → 走 confirmed（拿到读数优先于异常路径）。"""
        seq = [ConnectionError("x"), "已收盘", "已收盘", "已收盘"]
        calls = {"n": 0}

        def fake_probe(url, hdr, counted=True):
            i = calls["n"]
            calls["n"] += 1
            v = seq[min(i, len(seq) - 1)]
            if isinstance(v, Exception):
                raise v
            return [{"market_status": v}]

        monkeypatch.setattr(S, "sample_once", fake_probe)
        monkeypatch.setattr(S.time, "sleep", lambda s: None)
        _install_fake_log(monkeypatch)

        st = S.probe_trading_session("u", "h", _DUMMY_LOGP)
        assert st == "confirmed_non_trading"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
