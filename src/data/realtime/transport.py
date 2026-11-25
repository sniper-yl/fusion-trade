"""实时行情传输层（DS-AR-005 / DS-AR-033 / DS-AR-006）。

职责：按优先级分流（实时 P0 > 补数 P1 > 探测 P2）、单代理并发上限闸、
熔断回退（不可用 host 剔除 → 回退下一可用 / 兜底源）、域白名单闸（C-1）。
DS-AR-006 §1.3：build_session 写法铁律（sess.trust_env = False，不是 requests.get(..., trust_env=False)）。
本模块只「构造 Session + 选 host + 出调度决策」，**不发起网络请求**——
实际请求由上层 Service 执行。
"""
from __future__ import annotations

from typing import Optional, List
import requests

from src.proxy.router import ProxyPool
from src.proxy.config_loader import PoolConfig
from src.proxy.health import HealthMonitor


class RealtimeTransport:
    """实时行情传输层（只负责选 host + 构造 Session，不发请求）。

    使用场景：S9 TR-001 首批（L1 + L3 + 时间戳）；
    L2/L4 留接口位但不实装（增强档）。
    """

    def __init__(
        self,
        pool: PoolConfig,
        health: Optional[HealthMonitor] = None,
    ) -> None:
        self._proxy_pool = ProxyPool(pool, health)

    # ---- DS-AR-006 §1.3 build_session 写法铁律 ----
    def build_session(self, host: str) -> requests.Session:
        """按域配置构造 requests.Session；域白名单闸 + trust_env 写法铁律。

        DS-AR-006 §1.3：绕代理是 sess = requests.Session(); sess.trust_env = False，
        不是 requests.get(..., trust_env=False)（requests.get 不接受该 kwarg）。
        """
        return self._proxy_pool.build_session(host)

    # ---- 调度：选 host（按 req_type 优先级分流）----
    def dispatch(self, req_type: str = "realtime") -> Optional[str]:
        """按请求类型选一个「健康 + 有并发余量」的 host。

        req_type ∈ {realtime, backfill, probe}；
        不可用（不健康或满并发）的 host 自动跳过 → 实现「熔断回退到下一可用代理」。
        全部不可用 → 返回 None（上层按 N-5 降级到兜底源 / 盘后并显式告知，不静默）。
        """
        return self._proxy_pool.dispatch(req_type)

    def release(self, host: str) -> None:
        """请求结束后释放一个并发额度（与 dispatch 配对）。"""
        self._proxy_pool.release(host)

    # ---- 熔断/恢复（委托 HealthMonitor）----
    def fuse(self, host: str, reason: str) -> str:
        return self._proxy_pool.fuse(host, reason)

    def half_open_probe(self, host: str) -> str:
        return self._proxy_pool.half_open_probe(host)

    def healthy_hosts(self, req_type: str = "realtime") -> List[str]:
        """某优先级下当前健康 + 有并发余量的 host 列表（供监控/自检）。"""
        return self._proxy_pool.healthy_hosts(req_type)

    @property
    def proxy_pool(self) -> ProxyPool:
        return self._proxy_pool

    @property
    def health(self) -> HealthMonitor:
        return self._proxy_pool.health