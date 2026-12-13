#!/usr/bin/env python3
"""orchestrator/v1 · adapters/null.py —— 空通道适配器（设计 §4.5，DS-DEV-316）

用途：无平台环境 / 回归测试。语义 = 「推送面不存在但流程照常」（不变量 4）：
deliver 恒成功但不落任何盘；probe 恒 alive。链路只有 null 时数据面行为与零平台完全一致。
"""
from __future__ import annotations

from .base import DeliveryResult, ExceptionSafeAdapter, ProbeResult


class NullAdapter(ExceptionSafeAdapter):
    name = "null"

    def __init__(self, session: str | None = None, v1_root=None) -> None:
        # 统一构造签名；null 不使用会话标识与目录
        self._session = session

    def _deliver(self, role: str, task_id: str,
                 pointer_path: str, stage: str) -> DeliveryResult:
        return DeliveryResult(ok=True, channel=self.name, detail="noop")

    def _probe(self, role: str) -> ProbeResult:
        return ProbeResult(status="alive", detail="null")
