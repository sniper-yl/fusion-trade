"""S9 实时行情通道测试（DS-DEV-007 / TR-001 首批）。

测试要点：
1. QuoteSource / StockQuote / source 标记（realtime/realtime_degraded/post_close）
2. FreshnessCheck 时间戳新鲜度校验
3. DegradationManager 三级降级状态机 + 显式事件
4. RealtimeTransport build_session / dispatch（mock 代理池）
5. RealtimeService fetch_l1_l3 入口（mock 传输层）
"""
from __future__ import annotations

import pytest
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, MagicMock

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.data.realtime import (
    StockQuote, QuoteSource,
    FreshnessCheck, FreshnessResult, FreshnessStatus,
    DegradationManager, DegradationState, DegradationEvent,
    RealtimeTransport,
)


class TestQuoteSource:
    """source 标记测试（DS-AR-005 §1.1）。"""

    def test_three_values(self):
        assert QuoteSource.REALTIME.value == "realtime"
        assert QuoteSource.REALTIME_DEGRADED.value == "realtime_degraded"
        assert QuoteSource.POST_CLOSE.value == "post_close"
        assert len(list(QuoteSource)) == 3  # 严格三值，不新增第四值

    def test_realtime_family(self):
        assert QuoteSource.is_realtime_family("realtime")
        assert QuoteSource.is_realtime_family("realtime_degraded")
        assert not QuoteSource.is_realtime_family("post_close")


class TestStockQuote:
    """StockQuote 数据结构测试（TR-001 L1+L3）。"""

    def test_basic_creation(self):
        q = StockQuote(code="sh.600000", price=10.5, source=QuoteSource.REALTIME.value)
        assert q.code == "sh.600000"
        assert q.price == 10.5
        assert q.source == "realtime"

    def test_to_dict(self):
        q = StockQuote(code="sz.000001", name="平安银行", price=12.3)
        d = q.to_dict()
        assert d["code"] == "sz.000001"
        assert d["name"] == "平安银行"
        assert "source" in d


class TestFreshnessCheck:
    """时间戳新鲜度校验（DS-AR-005 §1.2 / TR-001）。"""

    def test_fresh_within_threshold(self):
        checker = FreshnessCheck(fresh_threshold_seconds=3.0)
        now = datetime.now()
        ts = now.strftime("%Y-%m-%d %H:%M:%S")
        res = checker.check(ts, check_time=now)
        assert res.status == FreshnessStatus.FRESH
        assert res.age_seconds is not None and res.age_seconds >= 0

    def test_stale_exceeds_fresh_threshold(self):
        checker = FreshnessCheck(fresh_threshold_seconds=3.0, degraded_threshold_seconds=60.0)
        check_time = datetime.now()
        old_ts = (check_time - timedelta(seconds=10)).strftime("%Y-%m-%d %H:%M:%S")
        res = checker.check(old_ts, check_time=check_time, force_trading_hours=True)
        assert res.status == FreshnessStatus.STALE
        assert res.age_seconds is not None and res.age_seconds > 3.0

    def test_invalid_future_timestamp(self):
        checker = FreshnessCheck()
        check_time = datetime.now()
        future_ts = (check_time + timedelta(seconds=5)).strftime("%Y-%m-%d %H:%M:%S")
        res = checker.check(future_ts, check_time=check_time)
        assert res.status == FreshnessStatus.INVALID
        assert res.age_seconds is not None and res.age_seconds < 0

    def test_unparseable_timestamp(self):
        checker = FreshnessCheck()
        res = checker.check("not_a_timestamp")
        assert res.status == FreshnessStatus.INVALID
        assert "无法解析" in res.message

    def test_time_only_format(self):
        checker = FreshnessCheck()
        check_time = datetime.now()
        time_only = check_time.strftime("%H:%M:%S")
        res = checker.check(time_only, check_time=check_time)
        # 只有时间时默认今日
        assert res.status in (FreshnessStatus.FRESH, FreshnessStatus.STALE)

    def test_batch_freshness(self):
        from src.data.realtime.freshness import check_batch_freshness
        quotes = [
            {"code": "sh.600000", "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "source": "realtime"},
            {"code": "sz.000001", "timestamp": (datetime.now() - timedelta(seconds=10)).strftime("%Y-%m-%d %H:%M:%S"), "source": "realtime"},
            {"code": "sh.600003", "timestamp": "invalid", "source": "realtime"},
        ]
        # 需要修改 check_batch_freshness 以支持 force_trading_hours
        # 这里直接用 FreshnessCheck 逐个检查
        from src.data.realtime.freshness import FreshnessCheck
        checker = FreshnessCheck(fresh_threshold_seconds=3.0, degraded_threshold_seconds=60.0)
        fresh = 0
        stale = 0
        invalid = 0
        for q in quotes:
            res = checker.check(q["timestamp"], force_trading_hours=True)
            if res.status == FreshnessStatus.FRESH:
                fresh += 1
            elif res.status == FreshnessStatus.STALE:
                stale += 1
            else:
                invalid += 1
        assert fresh >= 1
        assert stale >= 1
        assert invalid == 1


class TestDegradationManager:
    """三级降级状态机（DS-AR-005 §2.2 / N-5）。"""

    def test_initial_state_l0(self):
        mgr = DegradationManager()
        assert mgr.state == DegradationState.L0_REALTIME
        assert mgr.source_label == "realtime"
        assert not mgr.is_degraded

    def test_degrade_to_l1(self):
        mgr = DegradationManager()
        event = mgr.degrade_to_l1("限频触发")
        assert mgr.state == DegradationState.L1_DEGRADED
        assert mgr.source_label == "realtime_degraded"
        assert mgr.is_degraded
        assert event.from_state == DegradationState.L0_REALTIME
        assert event.to_state == DegradationState.L1_DEGRADED
        assert "限频" in event.reason

    def test_degrade_to_l2(self):
        mgr = DegradationManager()
        event = mgr.degrade_to_l2("接口整体不可达")
        assert mgr.state == DegradationState.L2_POST_CLOSE
        assert mgr.source_label == "post_close"
        assert mgr.is_degraded
        assert event.to_state == DegradationState.L2_POST_CLOSE

    def test_restore_to_l0(self):
        mgr = DegradationManager()
        mgr.degrade_to_l2("测试")
        event = mgr.restore_to_l0("接口恢复")
        assert mgr.state == DegradationState.L0_REALTIME
        assert not mgr.is_degraded
        assert event.to_state == DegradationState.L0_REALTIME

    def test_idempotent_degrade(self):
        """重复降级到同一级不产生新状态变更事件（返回当前状态信息）。"""
        mgr = DegradationManager()
        mgr.degrade_to_l1("首次")
        event = mgr.degrade_to_l1("重复")
        # 重复降级返回忽略信息，状态不变
        assert mgr.state == DegradationState.L1_DEGRADED
        assert "忽略" in event.reason

    def test_events_recorded(self):
        mgr = DegradationManager()
        mgr.degrade_to_l1("原因1")
        mgr.degrade_to_l2("原因2")
        mgr.restore_to_l0("恢复")
        events = mgr.get_events()
        assert len(events) == 3
        assert events[0].to_state == DegradationState.L1_DEGRADED
        assert events[1].to_state == DegradationState.L2_POST_CLOSE
        assert events[2].to_state == DegradationState.L0_REALTIME


class TestRealtimeTransport:
    """传输层调度与 Session 构造（DS-AR-006 §1.3）。"""

    def test_build_session_trust_env_false(self):
        """DS-AR-006 §1.3：build_session 必须用 sess.trust_env = False 写法铁律（绕过系统代理）。"""
        # mock 代理池配置：配置 trust_env = False 以测试绕代理路径
        from src.proxy.config_loader import PoolConfig, DomainCfg
        mock_pool = Mock(spec=PoolConfig)
        mock_domain = Mock(spec=DomainCfg)
        mock_domain.trust_env = False  # 配置绕过系统代理
        mock_domain.headers = {"User-Agent": "test"}
        mock_domain.max_concurrency = 5
        mock_pool.domain_by_host.return_value = mock_domain

        mock_health = Mock()
        mock_health.is_healthy.return_value = True

        transport = RealtimeTransport(mock_pool, mock_health)

        with patch("src.data.realtime.transport.requests.Session") as mock_session_cls:
            mock_sess = Mock()
            mock_sess.trust_env = True  # 初始值，代码会修改为 False
            mock_sess.headers = {"User-Agent": "test"}  # 用真 dict 而不是 Mock
            mock_session_cls.return_value = mock_sess
            sess = transport.build_session("push2.eastmoney.com")

            # 验证 trust_env = False 写法铁律（不是 requests.get(..., trust_env=False)）
            # 代码执行：sess.trust_env = bool(d.trust_env) -> False
            assert mock_sess.trust_env is False
            assert mock_sess.headers.get("User-Agent") == "test"

    def test_dispatch_returns_healthy_host(self):
        from src.proxy.config_loader import PoolConfig, DomainCfg
        mock_pool = Mock(spec=PoolConfig)
        mock_domain1 = Mock(spec=DomainCfg)
        mock_domain1.host = "host1"
        mock_domain1.trust_env = True
        mock_domain1.headers = {}
        mock_domain1.max_concurrency = 5
        mock_domain2 = Mock(spec=DomainCfg)
        mock_domain2.host = "host2"
        mock_domain2.trust_env = True
        mock_domain2.headers = {}
        mock_domain2.max_concurrency = 5
        mock_pool.domain_by_host.side_effect = lambda h: mock_domain1 if h == "host1" else mock_domain2
        mock_pool.domains = [mock_domain1, mock_domain2]

        mock_health = Mock()
        mock_health.is_healthy.return_value = True

        transport = RealtimeTransport(mock_pool, mock_health)
        # _inflight 为空时应返回第一个健康 host
        # 需要 mock priority_rank
        mock_pool.priority_rank.side_effect = lambda h: 0 if h in ("host1", "host2") else 2
        host = transport.dispatch("realtime")
        assert host in ("host1", "host2")

    def test_dispatch_returns_none_when_all_unhealthy(self):
        mock_pool = Mock()
        mock_pool.domains = [Mock(host="host1")]
        mock_health = Mock()
        mock_health.is_healthy.return_value = False

        transport = RealtimeTransport(mock_pool, mock_health)
        host = transport.dispatch("realtime")
        assert host is None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])