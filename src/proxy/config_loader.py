"""proxy_pool.yaml 加载与校验（DS-AR-033 §五.5.2）。

职责：读取 config/proxy_pool.yaml → 解析为 PoolConfig → 域白名单 / 阈值 / 优先级合法性校验。
纯配置层：不读库、不写库、不发起网络请求、不写全局可变状态（fail-fast 设计）。
规格来源：虚拟团队/流转/交付-DS-AR-033-生产代理策略设计-架构.md §五.5.2。
"""
from __future__ import annotations

import yaml
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


class ConfigError(ValueError):
    """proxy_pool.yaml 配置非法（fail-fast，不静默）。"""


# 调度优先级枚举（P0>P1>P2）：realtime(实时行情) > backfill(补数) > probe(探测)
_PRIORITY_ENUM = {"realtime", "backfill", "probe"}
_PRIORITY_RANK = {"realtime": 0, "backfill": 1, "probe": 2}


@dataclass
class DomainCfg:
    """单个代理/域的策略配置。"""
    host: str
    role: str                      # realtime / backfill / probe（语义角色，区别于调度 priority）
    trust_env: bool = False        # 绕系统代理（DS-DE-006 实证）；True=走系统代理
    headers: dict = field(default_factory=dict)
    min_interval_ms: int = 1000    # 轮询/请求间隔下限（频控铁律）
    new_connection_per_request: bool = True   # 东财铁律：每请求新连接
    max_concurrency: int = 1       # 单代理并发上限
    priority: str = "realtime"     # 调度优先级（P0>P1>P2）


@dataclass
class HealthCfg:
    """健康度阈值（DS-AR-033 §二.2.1，S9 实施单可校准）。"""
    heartbeat_fail_max: int = 3      # 连续 N 次心跳失败 → 不健康
    latency_p90_ms: int = 3000       # P90 超阈 → 降级
    success_rate_min: float = 0.80   # 成功率 < 阈值 → 降级
    window_size: int = 20            # 滑动窗口 N
    probe_interval_s: int = 60       # 半开探测周期


@dataclass
class SchedulingCfg:
    """调度参数（熔断退避）。"""
    backoff_base_ms: int = 2000
    max_backoff_ms: int = 30000


@dataclass
class PoolConfig:
    """整池配置（域白清单 + 健康度 + 调度）。"""
    version: str
    domains: list
    health: HealthCfg
    scheduling: SchedulingCfg
    raw: dict = field(default_factory=dict, repr=False)

    def domain_by_host(self, host: str) -> Optional[DomainCfg]:
        for d in self.domains:
            if d.host == host:
                return d
        return None

    def priority_rank(self, host: str) -> int:
        d = self.domain_by_host(host)
        return _PRIORITY_RANK.get(d.priority if d else "probe", 2)


def _validate_domain(host: str, raw: dict) -> DomainCfg:
    """单域校验：必填字段 + 枚举 + 数值合法，非法即 ConfigError。"""
    if not host:
        raise ConfigError("域 host 为空")
    d = DomainCfg(
        host=host,
        role=raw.get("role", "realtime"),
        trust_env=bool(raw.get("trust_env", False)),
        headers=dict(raw.get("headers", {}) or {}),
        min_interval_ms=int(raw.get("min_interval_ms", 1000)),
        new_connection_per_request=bool(raw.get("new_connection_per_request", True)),
        max_concurrency=int(raw.get("max_concurrency", 1)),
        priority=raw.get("priority", "realtime"),
    )
    if d.priority not in _PRIORITY_ENUM:
        raise ConfigError(f"域 {host} priority 非法：{d.priority}（须 realtime/backfill/probe）")
    if d.max_concurrency < 1:
        raise ConfigError(f"域 {host} max_concurrency 须 >=1")
    if d.min_interval_ms < 0:
        raise ConfigError(f"域 {host} min_interval_ms 须 >=0")
    return d


def load_pool(path) -> PoolConfig:
    """加载 proxy_pool.yaml → PoolConfig；校验域白清单非空、阈值数值合法。"""
    p = Path(path)
    if not p.exists():
        raise ConfigError(f"配置文件不存在：{p}")
    with open(p, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    if not isinstance(data, dict):
        raise ConfigError("proxy_pool.yaml 顶层须为 mapping")

    doms_raw = data.get("domains") or []
    if not doms_raw:
        raise ConfigError("domains 白清单为空（域白名单非空为合规红线 C-1）")
    domains = [_validate_domain(d.get("host"), d) for d in doms_raw]
    hosts = [d.host for d in domains]
    if len(hosts) != len(set(hosts)):
        raise ConfigError(f"domains 白清单有重复 host：{hosts}")

    hraw = data.get("health", {}) or {}
    health = HealthCfg(
        heartbeat_fail_max=int(hraw.get("heartbeat_fail_max", 3)),
        latency_p90_ms=int(hraw.get("latency_p90_ms", 3000)),
        success_rate_min=float(hraw.get("success_rate_min", 0.80)),
        window_size=int(hraw.get("window_size", 20)),
        probe_interval_s=int(hraw.get("probe_interval_s", 60)),
    )
    if not (0.0 <= health.success_rate_min <= 1.0):
        raise ConfigError("success_rate_min 须落在 [0,1]")
    if health.heartbeat_fail_max < 1 or health.window_size < 1:
        raise ConfigError("heartbeat_fail_max / window_size 须 >=1")

    sraw = data.get("scheduling", {}) or {}
    scheduling = SchedulingCfg(
        backoff_base_ms=int(sraw.get("backoff_base_ms", 2000)),
        max_backoff_ms=int(sraw.get("max_backoff_ms", 30000)),
    )
    if scheduling.max_backoff_ms < scheduling.backoff_base_ms:
        raise ConfigError("max_backoff_ms 须 >= backoff_base_ms")

    return PoolConfig(
        version=str(data.get("version", "1.0.0")),
        domains=domains,
        health=health,
        scheduling=scheduling,
        raw=data,
    )
