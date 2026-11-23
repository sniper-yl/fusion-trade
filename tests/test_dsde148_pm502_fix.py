#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DE-148 · PM-502 实时轮询五层修复专项单测固化。

此前 L4 并发额度泄漏与 L1 代码双向映射**无专项单测覆盖**（PM-502 的 74 passed 系存量回归），
本文件针对 PM-502 现场止血的五层修复补齐针对性用例：
  - L1 代码格式双向映射（请求侧归一化 / 返回侧还原带点 / 类型归一 realtime.quote.StockQuote）
  - L4 并发额度泄漏（fetch_l1_l3 成功后 inflight 归零；单 host 连续多批不泄漏）
  - L5 半开不可逆（全 host 熔断 dispatch=None → 一次性 half_open_probe 新浪兜底域重试）

边界：本文件只读、零写库（生产库 md5 4c316448… 不变）；不判 gate/admission；单源标注。
依据：派单-DS-DE-148 R-2、PM-502 台账、src/data/realtime/service.py 现状态。
"""
import pytest

from src.data.realtime.service import RealtimeService
from src.data.realtime.transport import RealtimeTransport
from src.data.realtime.quote import StockQuote as RtStockQuote, QuoteSource
from src.parsers.ws_parsers import StockQuote as WsStockQuote
from src.proxy.config_loader import (
    PoolConfig, DomainCfg, HealthCfg, SchedulingCfg,
)


# ---------------------------------------------------------------------------
# 工具：构造真实 ProxyPool transport（真实 inflight 计数，非 mock）
# ---------------------------------------------------------------------------
def _make_transport(hosts, max_concurrency=1):
    """构造真实 RealtimeTransport（内含 ProxyPool._inflight 真实并发计数）。"""
    doms = [DomainCfg(host=h, role="realtime", trust_env=False,
                      max_concurrency=max_concurrency) for h in hosts]
    pool = PoolConfig(version="t", domains=doms,
                      health=HealthCfg(), scheduling=SchedulingCfg())
    return RealtimeTransport(pool)


def _inject_ok_sina(svc, dotted_to_price):
    """注入 _fetch_sina + _sina_parser：parser 返回「无点 code」的 realtime.quote.StockQuote。

    模拟新浪解析出无点 code（sh600519），用于验证 service 返回侧还原为带点原始代码。
    """
    def fake_fetch(session, codes):
        # 记录 service 实际下发的请求代码（应已被 normalize_code 归一为无点）
        fake_fetch.req_codes = list(codes)
        return "rawtext"

    class _Parser:
        def parse(self, raw):
            out = []
            for c in getattr(fake_fetch, "req_codes", []):
                out.append(RtStockQuote(code=c, price=1.0, timestamp="t"))
            return out

    svc._fetch_sina = fake_fetch
    svc._sina_parser = _Parser()
    return svc


# ===========================================================================
# L4 并发额度泄漏（最底层致命）：fetch_l1_l3 成功后 inflight 必须归零
# ===========================================================================
class TestL4InflightRelease:
    def test_inflight_zero_after_success(self):
        """L4-1：单 host 成功取数后，该 host 的 inflight 必须归零（dispatch+1 需配对 release-1）。"""
        t = _make_transport(["h1"], max_concurrency=1)
        svc = RealtimeService(t)
        _inject_ok_sina(svc, {"sh.600000": 1.0})

        res = svc.fetch_l1_l3(["sh.600000"])
        assert len(res.quotes) == 1
        # 真实 ProxyPool._inflight：成功路径也必须 release 归零
        assert t.proxy_pool._inflight.get("h1", 0) == 0, (
            "成功路径 inflight 未归零 → 并发额度泄漏（PM-502 L4）")

    def test_no_leak_over_many_batches_single_host(self):
        """L4-2：单 host（max_concurrency=1）连续 5 批取数不泄漏。

        修复前缺陷：fetch_l1_l3 每次 dispatch 占额度从不 release，借满即 dispatch 恒 None
        → 第 4 批起全量空转、重启只撑 3 轮。此用例以 5 批 > 3 复现并锁定修复。
        """
        t = _make_transport(["h1"], max_concurrency=1)
        svc = RealtimeService(t)
        _inject_ok_sina(svc, {"sh.600000": 1.0})

        ok_batches = 0
        for _ in range(5):
            res = svc.fetch_l1_l3(["sh.600000"])
            if res.quotes:
                ok_batches += 1
        # 修复前：仅前 1 批成功（额度借满后 dispatch 恒 None）；修复后：5 批全成功
        assert ok_batches == 5, f"连续批次成功数={ok_batches}（应为 5，<5 即并发额度泄漏）"
        assert t.proxy_pool._inflight.get("h1", 0) == 0

    def test_no_leak_over_many_batches_multi_host(self):
        """L4-3：3 host（各 max_concurrency=1）连续 12 批取数，复现 PM-502「连续 12 批全 realtime」。

        修复前：3 host 各借 1 次即满并发 → 第 4 批起 dispatch 恒 None；修复后：12 批全成功且 inflight 全 0。
        """
        hosts = ["h1", "h2", "h3"]
        t = _make_transport(hosts, max_concurrency=1)
        svc = RealtimeService(t)
        _inject_ok_sina(svc, {"sh.600000": 1.0})

        ok_batches = 0
        for _ in range(12):
            res = svc.fetch_l1_l3(["sh.600000"])
            if res.quotes and res.source == "realtime":
                ok_batches += 1
        assert ok_batches == 12, f"连续批次成功数={ok_batches}（应为 12）"
        for h in hosts:
            assert t.proxy_pool._inflight.get(h, 0) == 0, f"{h} inflight 未归零"


# ===========================================================================
# L1 代码格式双向映射：请求侧归一化 / 返回侧还原带点 / 类型归一
# ===========================================================================
class TestL1CodeBidirectional:
    def test_request_side_normalizes_dotted_code(self):
        """L1-1：传入带点代码 sh.600519，下发 _fetch_sina 的请求代码须已归一为无点 sh600519。"""
        t = _make_transport(["h1"], max_concurrency=1)
        svc = RealtimeService(t)
        _inject_ok_sina(svc, {"sh.600519": 1.0})

        svc.fetch_l1_l3(["sh.600519"])
        req = getattr(svc._fetch_sina, "req_codes", [])
        assert req == ["sh600519"], (
            f"请求侧未归一化：_fetch_sina 收到 {req}（应 ['sh600519']，PM-502 L1 带点直拼新浪返空串）")

    def test_response_side_restores_dotted_code(self):
        """L1-2：新浪解析出无点 code（sh600519）→ 返回结果须还原为原始带点（sh.600519），供写库匹配。"""
        t = _make_transport(["h1"], max_concurrency=1)
        svc = RealtimeService(t)
        _inject_ok_sina(svc, {"sh.600519": 1.0})

        res = svc.fetch_l1_l3(["sh.600519"])
        assert len(res.quotes) == 1
        assert res.quotes[0].code == "sh.600519", (
            f"返回侧未还原带点原始代码：得到 {res.quotes[0].code}（应 sh.600519）")

    def test_response_type_is_realtime_quote_with_source(self):
        """L1-3：返回 quote 须为 realtime.quote.StockQuote 且 source=realtime（非 ws_parsers.StockQuote）。

        PM-502 L2：ws_parsers.StockQuote（无 source/五档字段）塞进 FetchResult → bridge 访问
        q.source 报 AttributeError。本用例锁定类型归一 + source 标记。
        """
        t = _make_transport(["h1"], max_concurrency=1)
        svc = RealtimeService(t)
        _inject_ok_sina(svc, {"sh.600519": 1.0})

        res = svc.fetch_l1_l3(["sh.600519"])
        q = res.quotes[0]
        assert isinstance(q, RtStockQuote), f"类型未归一：{type(q).__name__}"
        assert not isinstance(q, WsStockQuote), "仍为 ws_parsers.StockQuote（L2 类型不匹配未修）"
        assert q.source == QuoteSource.REALTIME.value, f"source={q.source}（应 realtime）"


# ===========================================================================
# L5 半开不可逆：全 host 熔断 dispatch=None → 一次性半开重试新浪兜底域
# ===========================================================================
class TestL5HalfOpenRetry:
    def test_half_open_probe_on_all_fused(self):
        """L5-1：全部 host 熔断（dispatch=None）后，须一次性 half_open_probe('hq.sinajs.cn') 重试，
        且不得无限重试（half_open_done 防死锁）。"""
        calls = {"probe": [], "dispatch": 0}

        class FakeTransport(RealtimeTransport):
            def __init__(self):
                # 池内 host 含新浪兜底域 hq.sinajs.cn（真实场景：新浪是 realtime 池成员）
                self._hosts = ["82.push2.eastmoney.com", "hq.sinajs.cn"]
                self.fused = []

            def dispatch(self, req_type="realtime"):
                # 依次返回池内 host（随后在 service 内被 fuse），之后恒 None 模拟全熔断
                calls["dispatch"] += 1
                if calls["dispatch"] <= len(self._hosts):
                    return self._hosts[calls["dispatch"] - 1]
                return None

            def build_session(self, host):
                return object()

            def fuse(self, host, reason):
                self.fused.append(host)
                return ""

            def half_open_probe(self, host):
                calls["probe"].append(host)
                return ""

        class FailParser:
            def parse(self, raw):
                raise RuntimeError("解析失败")

        svc = RealtimeService(FakeTransport())
        svc._sina_parser = FailParser()
        svc._fetch_sina = lambda sess, codes: "rawtext"

        res = svc.fetch_l1_l3(["sh.600519"])
        # 全 host 失败 → 应触发一次新浪兜底域半开探测
        assert "hq.sinajs.cn" in calls["probe"], (
            f"未触发半开探测：{calls['probe']}（PM-502 L5 半开不可逆）")
        # 半开只放行一次（防无限重试）：hq.sinajs.cn 至多被 probe 一次
        assert calls["probe"].count("hq.sinajs.cn") <= 1
        assert res.quotes == []  # 全失败最终降级，但半开路径已覆盖


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
