"""健康度监控状态机（DS-AR-033 §二 / §五.5.2）。

职责：对每个代理/域维护「延迟分位 + 成功率」滑动窗口，判定健康/不健康，
支持自动剔除（reap）与恢复（restore）。
纯内存状态：不读库、不写库、不发起网络请求；降级/剔除/恢复只写 agent 日志事件
（JSONL，由调用方落盘），不上用户页面（DS-AR-006 §1.5 / C 合规）。
规格来源：虚拟团队/流转/交付-DS-AR-033-生产代理策略设计-架构.md §二 / §五.5.2。
"""
from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field
from typing import Deque, List, Tuple


@dataclass
class _Win:
    """单域滑动窗口（最近 N 次请求的延迟与成败）。"""
    latencies: Deque = field(default_factory=deque)
    successes: Deque = field(default_factory=deque)
    consecutive_failures: int = 0   # 心跳连败计数（C-4 探测限频 / §二.2.1）
    events: List[str] = field(default_factory=list)   # 降级/剔除/恢复事件（agent 侧，不上页面）

    def add(self, latency_ms: float, success: bool) -> None:
        self.latencies.append(latency_ms)
        self.successes.append(success)
        if success:
            self.consecutive_failures = 0
        else:
            self.consecutive_failures += 1
        # 由调用方按 window_size 截断（deque maxlen 在构造时设）


class HealthMonitor:
    """健康度状态机（§二.2.1 三指标 + §二.2.2 状态机）。

    指标（对最近 window_size 次请求）：
      - 心跳连败：consecutive_failures >= heartbeat_fail_max → 不健康
      - 延迟分位：P90 > latency_p90_ms → 不健康
      - 成功率：success_rate < success_rate_min（且样本足够）→ 不健康
    任一越线即不健康；降级/剔除/恢复均 append 一条事件（agent 日志，不上页面）。
    """

    def __init__(self, health_cfg) -> None:
        self._cfg = health_cfg
        self._wins = {}
        self._healthy_override = {}   # host -> True/False（reap/restore 的显式态）

    def _win(self, host: str) -> _Win:
        w = self._wins.get(host)
        if w is None:
            w = _Win(latencies=deque(maxlen=self._cfg.window_size),
                     successes=deque(maxlen=self._cfg.window_size))
            self._wins[host] = w
        return w

    def record(self, host: str, latency_ms: float, success: bool) -> None:
        """记录一次请求（成功/失败 + 延迟），更新窗口与连败计数。"""
        self._win(host).add(latency_ms, success)

    def _p90(self, host: str) -> float:
        lat = list(self._wins[host].latencies)
        if not lat:
            return 0.0
        lat.sort()
        k = max(0, math.ceil(0.90 * len(lat)) - 1)
        return lat[k]

    def _success_rate(self, host: str) -> float:
        s = list(self._wins[host].successes)
        if not s:
            return 1.0   # 无样本时按健康处理（首次探测未计入成功率降级的门槛，由心跳先判）
        return sum(1 for x in s if x) / len(s)

    def is_healthy(self, host: str) -> bool:
        """三指标任一越线即 False；reap 过的 host 保持不健康直到 restore。"""
        if self._healthy_override.get(host) is False:
            return False
        w = self._wins.get(host)
        if w is None:
            return True   # 未观测过 → 默认健康（首次探测）
        if w.consecutive_failures >= self._cfg.heartbeat_fail_max:
            return False
        if self._p90(host) > self._cfg.latency_p90_ms:
            return False
        # 成功率：样本足够（>= window_size/2）且低于阈值才降级，避免小样本误判
        s = list(w.successes)
        if len(s) >= max(1, self._cfg.window_size // 2) and self._success_rate(host) < self._cfg.success_rate_min:
            return False
        return True

    def reap(self, host: str, reason: str) -> str:
        """自动剔除出池（降级）。返回事件（agent 侧登记，不上页面）。"""
        self._healthy_override[host] = False
        ev = f"[降级/剔除] {host}: {reason}"
        self._win(host).events.append(ev)
        return ev

    def restore(self, host: str, reason: str = "心跳复检恢复") -> str:
        """升回可用池。返回事件（agent 侧登记）。"""
        self._healthy_override[host] = True
        ev = f"[恢复] {host}: {reason}"
        self._win(host).events.append(ev)
        return ev

    def events(self, host: str = None) -> List[str]:
        if host is not None:
            return list(self._wins.get(host, _Win()).events)
        out = []
        for h, w in self._wins.items():
            out.extend(w.events)
        return out
