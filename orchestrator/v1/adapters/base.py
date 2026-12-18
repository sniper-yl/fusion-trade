#!/usr/bin/env python3
"""orchestrator/v1 · adapters/base.py —— 推送面适配器契约（设计 §4.3，DS-DEV-316）

语义约定（设计 §4.3）：
- `deliver` 成功 = 消息已被通道受理，不等于执行角色已开始执行；执行确认以回执落盘/卡片状态为准；
- `retryable=False`（目标不存在、权限拒绝、永久不可用）→ 链式降级到下一个适配器，不再重试本通道；
- **适配器内一切异常必须捕获并转成结果对象，不得抛给调用方**——推送面故障绝不影响数据面推进（不变量 4）。

本模块与全部适配器实现保持平台无关（纲领 03 §八 约束 1）：不出现任何具体上层平台专名与绝对路径。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable

# ProbeResult.status 仅允许的取值（设计 §4.3）
PROBE_STATUSES: tuple[str, ...] = ("alive", "needs_attention", "dead", "unknown")


@dataclass
class DeliveryResult:
    ok: bool
    channel: str            # 实际使用的通道名
    detail: str = ""        # 失败原因 / 通道回执
    retryable: bool = True  # False → 立即换下一个适配器，不重试本通道
    # DS-DEV-337 T4：投递后回合三态。空串=旧通道未上报回合态，调用方仍按 ok 计 delivered。
    #   accepted  = 已受理、回合仍在途（不得因窗口到点而 terminate）
    #   completed = 观察到回合终态 / DONE 已落盘
    #   killed    = 回合被打断或异常退出且无产出（wakeup 记 turn_killed，**不计 delivered**）
    #   pending   = 短观察后仍无终态（inline 下随投递进程收尾）
    turn_state: str = ""
    output_sha: str = ""    # 可选：短观察采到的回合文本/产出指纹
    # DS-DEV-342 缺陷②：发送端幂等命中（窗口内同 role+task_id+内容指纹已成功投递过）
    #   → True，且**未再发 session/send**；ok 仍为 True（去重不是失败）。
    skipped_duplicate: bool = False


@dataclass
class ProbeResult:
    status: str             # 仅 PROBE_STATUSES 之一
    detail: str = ""


@runtime_checkable
class SessionAdapter(Protocol):
    name: str

    def deliver(self, role: str, task_id: str,
                pointer_path: str, stage: str) -> DeliveryResult: ...

    def probe(self, role: str) -> ProbeResult: ...


class ExceptionSafeAdapter:
    """异常兜底基类：子类实现 `_deliver` / `_probe`，公开入口把一切异常转成结果对象。

    投递侧异常默认 retryable=True（瞬态故障可重试）；子类认为失败是永久性的
    （路径守卫、越权目标等）应在 `_deliver` 内直接返回 ok=False, retryable=False。
    探测侧异常 → status="unknown"（探测不是推进条件，绝不上抛）。
    """

    name: str = ""

    def deliver(self, role: str, task_id: str,
                pointer_path: str, stage: str) -> DeliveryResult:
        try:
            result = self._deliver(role, task_id, pointer_path, stage)
        except Exception as exc:  # 兜底：异常一律转结果，不得抛给调用方
            return DeliveryResult(ok=False, channel=self.name,
                                  detail=f"{type(exc).__name__}: {exc}",
                                  retryable=True)
        if not isinstance(result, DeliveryResult):
            return DeliveryResult(ok=False, channel=self.name,
                                  detail=f"_deliver 返回类型非 DeliveryResult：{type(result).__name__}",
                                  retryable=False)
        if result.channel != self.name:
            result = DeliveryResult(ok=result.ok, channel=self.name,
                                    detail=result.detail, retryable=result.retryable,
                                    skipped_duplicate=result.skipped_duplicate)
        return result

    def probe(self, role: str) -> ProbeResult:
        try:
            result = self._probe(role)
        except Exception as exc:  # 兜底：探测异常 → unknown
            return ProbeResult(status="unknown", detail=f"{type(exc).__name__}: {exc}")
        if not isinstance(result, ProbeResult) or result.status not in PROBE_STATUSES:
            return ProbeResult(status="unknown",
                               detail=f"_probe 返回非法状态：{getattr(result, 'status', result)!r}")
        return result

    def _deliver(self, role: str, task_id: str,
                 pointer_path: str, stage: str) -> DeliveryResult:
        raise NotImplementedError

    def _probe(self, role: str) -> ProbeResult:
        raise NotImplementedError


class UnimplementedAdapter(ExceptionSafeAdapter):
    """配置里声明了类型、但本单未提供实现的通道占位（真实实现归后续单）。

    行为：deliver 恒失败且可重试（ok=False, retryable=True）→ 链式降级继续；
    probe 恒 unknown。占位不抛异常、不阻塞任何流程。
    """

    def __init__(self, adapter_type: str) -> None:
        self.adapter_type = adapter_type
        self.name = f"unimplemented:{adapter_type}"

    def _deliver(self, role: str, task_id: str,
                 pointer_path: str, stage: str) -> DeliveryResult:
        return DeliveryResult(ok=False, channel=self.name,
                              detail="adapter not implemented (DS-DEV-318)",
                              retryable=True)

    def _probe(self, role: str) -> ProbeResult:
        return ProbeResult(status="unknown", detail="adapter not implemented (DS-DEV-318)")
