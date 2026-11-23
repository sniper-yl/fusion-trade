"""流量调度器（DS-AR-033 §三 / §五.5.2）。

职责：按优先级分流（实时 P0 > 补数 P1 > 探测 P2）、单代理并发上限闸、
熔断回退（不可用 host 剔除 → 回退下一可用 / 兜底源）、域白名单闸（C-1）。
本骨架只「构造 Session + 选 host + 出调度决策」，**不发起网络请求**——
实际请求由 S9 实施单的 src/data/realtime/transport.py 统一执行（DS-AR-006 §1.3 统一 transport）。
规格来源：虚拟团队/流转/交付-DS-AR-033-生产代理策略设计-架构.md §三 / §五.5.2。
"""
from __future__ import annotations

from typing import List, Optional

import requests

from .config_loader import PoolConfig
from .health import HealthMonitor


class ProxyPool:
    """代理池 + 调度器（域白清单封闭集合，非白名单 host 拒发 → C-1）。"""

    def __init__(self, pool: PoolConfig, health: Optional[HealthMonitor] = None) -> None:
        self._pool = pool
        self._health = health or HealthMonitor(pool.health)
        self._inflight = {}   # host -> 当前并发占用数（并发上限闸）

    # ---- §五.5.2 build_session：按域 trust_env / headers 构造（不是 requests.get(...) 的 kwarg）----
    def build_session(self, host: str) -> requests.Session:
        """按域配置构造 requests.Session；域白名单闸 + trust_env 写法铁律。

        DS-AR-006 §1.3：绕代理是 sess = requests.Session(); sess.trust_env = False，
        不是 requests.get(..., trust_env=False)（requests.get 不接受该 kwarg）。
        """
        d = self._pool.domain_by_host(host)
        if d is None:
            raise ValueError(f"非白名单域 {host}（C-1：仅访问 proxy_pool.yaml 白清单）")
        sess = requests.Session()
        sess.trust_env = bool(d.trust_env)
        if d.headers:
            sess.headers.update(d.headers)
        return sess

    # ---- §三.1 优先级分流：realtime(P0) > backfill(P1) > probe(P2) ----
    @staticmethod
    def _rank(host: str, pool: PoolConfig) -> int:
        return pool.priority_rank(host)

    def dispatch(self, req_type: str = "realtime") -> Optional[str]:
        """按请求类型选一个「健康 + 有并发余量」的 host；同优先级 FIFO。

        req_type ∈ {realtime, backfill, probe}；只在该优先级域内选（实时不排队于补数/探测之后）。
        不可用（不健康或满并发）的 host 自动跳过 → 实现「熔断回退到下一可用代理」。
        全部不可用 → 返回 None（调用方按 N-5 降级到兜底源 / 盘后并显式告知，不静默）。
        """
        if req_type not in {"realtime", "backfill", "probe"}:
            raise ValueError(f"req_type 非法：{req_type}（须 realtime/backfill/probe）")
        target_rank = {"realtime": 0, "backfill": 1, "probe": 2}[req_type]
        # 同优先级内按 (rank, host) 稳定排序 → FIFO
        candidates = sorted(
            [d.host for d in self._pool.domains if self._rank(d.host, self._pool) == target_rank],
            key=lambda h: (h,),
        )
        for host in candidates:
            if not self._health.is_healthy(host):
                continue
            d = self._pool.domain_by_host(host)
            if self._inflight.get(host, 0) >= d.max_concurrency:
                continue   # 并发上限闸（§三.2）→ 跳过，回退到下一可用
            self._inflight[host] = self._inflight.get(host, 0) + 1
            return host
        return None

    def release(self, host: str) -> None:
        """请求结束后释放一个并发额度（与 dispatch 配对；并发闸靠 release 复位）。"""
        if host in self._inflight:
            self._inflight[host] = max(0, self._inflight[host] - 1)

    # ---- §三.3 熔断回退 / 半开探测（委托 HealthMonitor 事件）----
    def fuse(self, host: str, reason: str) -> str:
        return self._health.reap(host, reason)

    def half_open_probe(self, host: str) -> str:
        return self._health.restore(host, "半开探测成功")

    def healthy_hosts(self, req_type: str = "realtime") -> List[str]:
        """某优先级下当前健康 + 有并发余量的 host 列表（供监控/自检）。"""
        target_rank = {"realtime": 0, "backfill": 1, "probe": 2}.get(req_type, 0)
        out = []
        for d in self._pool.domains:
            if self._rank(d.host, self._pool) != target_rank:
                continue
            if self._health.is_healthy(d.host) and self._inflight.get(d.host, 0) < d.max_concurrency:
                out.append(d.host)
        return out

    def health(self) -> HealthMonitor:
        return self._health
