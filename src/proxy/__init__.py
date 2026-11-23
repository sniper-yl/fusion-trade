"""src/proxy —— 生产代理层基础设施（S9 硬前置 ③，DS-AR-033 交付骨架）。

公开 API 单一出口（规格：虚拟团队/流转/交付-DS-AR-033-生产代理策略设计-架构.md §五.5.2）：
  - load_pool(path) -> PoolConfig   加载/校验 proxy_pool.yaml
  - HealthMonitor                    健康度状态机（心跳/延迟分位/成功率/自动剔除·降级·恢复）
  - ProxyPool                        流量调度（优先级分流/并发上限/熔断回退/域白名单闸）

边界（DS-AR-033 §六）：本模块只做「代理层基础设施」——构造 Session、选 host、出调度决策、
健康度状态；**不发起网络请求**（实际请求由 S9 实施单 src/data/realtime/transport.py 统一执行，
DS-AR-006 §1.3 统一 transport 单一出口）、不读写生产库、不实现实时行情核心逻辑。
任一变更须升 PROXY_VERSION、双管线同步、禁止单边更新（同 src/indicators/ 版本规则）。
"""
from .config_loader import PoolConfig, DomainCfg, HealthCfg, SchedulingCfg, ConfigError, load_pool
from .health import HealthMonitor
from .router import ProxyPool

PROXY_VERSION = "1.0.0"

__all__ = [
    "load_pool", "PoolConfig", "DomainCfg", "HealthCfg", "SchedulingCfg", "ConfigError",
    "HealthMonitor", "ProxyPool", "PROXY_VERSION",
]
