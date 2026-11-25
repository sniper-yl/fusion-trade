"""显式降级状态管理（DS-AR-005 §2.2 / N-5 绝不静默失效）。

三级降级：
  L0: realtime（正常秒级推送）
  L1: realtime_degraded（分钟级轮询，显式告知）
  L2: post_close（盘后补算，显式告知）

每级降级/恢复都产生显式事件（agent 侧日志，不上页面）。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional, List


class DegradationState(str, Enum):
    L0_REALTIME = "realtime"
    L1_DEGRADED = "realtime_degraded"
    L2_POST_CLOSE = "post_close"


@dataclass
class DegradationEvent:
    """降级/恢复事件（agent 侧记录，不上页面）。"""
    timestamp: datetime
    from_state: DegradationState
    to_state: DegradationState
    reason: str
    details: dict = field(default_factory=dict)


class DegradationManager:
    """降级状态机（DS-AR-005 §2.2 / N-5）。

    铁律：
    1. 绝不静默失效：每一级降级必须显式告知用户（状态栏/界面提示）
    2. 降级数据防混填：L1 标 realtime_degraded，L2 标 post_close，三值不得混填
    3. 降级可恢复：限频解除/接口恢复后自动升回 L0，升回同样显式告知
    """

    def __init__(
        self,
        initial_state: DegradationState = DegradationState.L0_REALTIME,
        on_state_change: Optional[callable] = None,
    ) -> None:
        self._state = initial_state
        self._events: List[DegradationEvent] = []
        self._on_state_change = on_state_change  # 回调：用于推送用户告知

    @property
    def state(self) -> DegradationState:
        return self._state

    @property
    def is_degraded(self) -> bool:
        return self._state != DegradationState.L0_REALTIME

    @property
    def source_label(self) -> str:
        """返回当前应打的 source 标记。"""
        return self._state.value

    def degrade_to_l1(self, reason: str, details: Optional[dict] = None) -> DegradationEvent:
        """降级到 L1（分钟级轮询）。"""
        if self._state == DegradationState.L0_REALTIME:
            event = self._transition(DegradationState.L1_DEGRADED, reason, details)
            return event
        return DegradationEvent(
            timestamp=datetime.now(),
            from_state=self._state,
            to_state=self._state,
            reason=f"已处于 {self._state.value}，忽略降级",
        )

    def degrade_to_l2(self, reason: str, details: Optional[dict] = None) -> DegradationEvent:
        """降级到 L2（盘后补算）。"""
        if self._state != DegradationState.L2_POST_CLOSE:
            event = self._transition(DegradationState.L2_POST_CLOSE, reason, details)
            return event
        return DegradationEvent(
            timestamp=datetime.now(),
            from_state=self._state,
            to_state=self._state,
            reason=f"已处于 {self._state.value}，忽略降级",
        )

    def restore_to_l0(self, reason: str = "接口恢复", details: Optional[dict] = None) -> DegradationEvent:
        """恢复到 L0（正常实时）。"""
        if self._state != DegradationState.L0_REALTIME:
            event = self._transition(DegradationState.L0_REALTIME, reason, details)
            return event
        return DegradationEvent(
            timestamp=datetime.now(),
            from_state=self._state,
            to_state=self._state,
            reason=f"已处于 {self._state.value}，忽略恢复",
        )

    def _transition(
        self,
        to_state: DegradationState,
        reason: str,
        details: Optional[dict] = None,
    ) -> DegradationEvent:
        event = DegradationEvent(
            timestamp=datetime.now(),
            from_state=self._state,
            to_state=to_state,
            reason=reason,
            details=details or {},
        )
        self._state = to_state
        self._events.append(event)
        if self._on_state_change:
            self._on_state_change(event)
        return event

    def get_events(self) -> List[DegradationEvent]:
        return list(self._events)

    def get_recent_events(self, limit: int = 10) -> List[DegradationEvent]:
        return self._events[-limit:]


def make_degradation_manager(
    initial_state: DegradationState = DegradationState.L0_REALTIME,
    notify_callback: Optional[callable] = None,
) -> DegradationManager:
    """工厂函数：创建降级管理器（可注入告知回调）。"""
    return DegradationManager(initial_state, notify_callback)