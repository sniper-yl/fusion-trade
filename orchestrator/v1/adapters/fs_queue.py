#!/usr/bin/env python3
"""orchestrator/v1 · adapters/fs_queue.py —— 文件队列兜底通道（设计 §4.5，DS-DEV-316）

最低公共分母通道：把「有单，去读」写成指针文件，对方轮询目录即可接上——
任何环境（含纯人工）可用，永远可作为链尾兜底。

指针文件：`state/dispatch/<role>/<task_id>.md`
- front-matter 五字段：task_id / role / stage / pointer_path / created_at（UTC ISO8601）
- 正文只允许一行指针说明，不含提示词、范围、判据正文（不变量 2：推送面只投递指针）
- 原子写：同目录临时文件 + `os.replace`（不留半截文件）
- 幂等：同 task_id+stage+pointer_path 且内容一致 → 不重写；stage 变化 → 更新同一文件（不产生第二份）
- 一切写入走 `safeio.guard_write` 统一守卫（越界/权威文件/回执代写一律拒绝并留痕）
- 路径守卫：role 与 task_id 仅允许 `[A-Za-z0-9_-]`；解析后目标必须位于 dispatch 目录内
"""
from __future__ import annotations

import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import safeio
from safeio import SafeWriteError, guard_write

from .base import DeliveryResult, ExceptionSafeAdapter, ProbeResult

# 仅允许安全字符（挡掉分隔符、相对上跳、绝对路径；点号也被排除，无隐藏逃逸面）
_TOKEN_RE = re.compile(r"[A-Za-z0-9_-]+\Z")

_BODY_LINE = "请阅读任务单后执行；本文件由骨架投递，勿手改。"


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_front(text: str) -> dict[str, str]:
    """极简 front-matter 读取（与 v1bridge.parse_front 同构，不跨包引依赖）。"""
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    out: dict[str, str] = {}
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, _, v = line.partition(":")
                out[k.strip()] = v.strip().strip("'\"")
    return out


class FsQueueAdapter(ExceptionSafeAdapter):
    """文件队列通道。v1_root=None 时运行时读 `safeio.V1_ROOT`（测试可打补丁隔离）。"""

    name = "fs_queue"

    def __init__(self, session: str | None = None, v1_root=None) -> None:
        # 统一构造签名；fs_queue 不区分会话，落盘根目录可注入便于夹具隔离
        self._root = Path(v1_root) if v1_root is not None else None

    @property
    def root(self) -> Path:
        return self._root if self._root is not None else safeio.V1_ROOT

    @property
    def dispatch_dir(self) -> Path:
        return self.root / "state" / "dispatch"

    # ---- 路径守卫 ----------------------------------------------------------

    def _guard_target(self, role: str, task_id: str) -> tuple[Path | None, str]:
        """返回 (目标路径, 拒绝原因)。守卫不过 → (None, 原因)。"""
        for label, val in (("role", role), ("task_id", task_id)):
            if not isinstance(val, str) or not _TOKEN_RE.match(val):
                return None, f"路径守卫：{label} 含非法字符（仅允许字母数字/下划线/连字符）：{val!r}"
        base = self.dispatch_dir
        target = base / role / f"{task_id}.md"
        rp = target.resolve()
        try:
            rp.relative_to(base.resolve())
        except ValueError:
            return None, f"路径守卫：解析后目标越出 dispatch 目录：{rp}"
        return rp, ""

    # ---- 读写 --------------------------------------------------------------

    def _render(self, task_id: str, role: str, stage: str,
                pointer_path: str, created_at: str) -> str:
        return ("---\n"
                f"task_id: {task_id}\n"
                f"role: {role}\n"
                f"stage: {stage}\n"
                f"pointer_path: {pointer_path}\n"
                f"created_at: {created_at}\n"
                "---\n\n"
                f"{_BODY_LINE}\n")

    @staticmethod
    def _same_payload(fm: dict[str, str], role: str, task_id: str,
                      stage: str, pointer_path: str) -> bool:
        return (fm.get("task_id") == task_id and fm.get("role") == role
                and fm.get("stage") == stage and fm.get("pointer_path") == pointer_path)

    def _deliver(self, role: str, task_id: str,
                 pointer_path: str, stage: str) -> DeliveryResult:
        target, why = self._guard_target(role, task_id)
        if target is None:
            # 永久性失败：同样的输入重试也不会成 → 不重试本通道
            return DeliveryResult(ok=False, channel=self.name, detail=why, retryable=False)
        existing_fm: dict[str, str] | None = None
        if target.exists():
            existing_fm = _parse_front(target.read_text(encoding="utf-8"))
            if existing_fm and self._same_payload(existing_fm, role, task_id, stage,
                                                  str(pointer_path)):
                return DeliveryResult(ok=True, channel=self.name,
                                      detail=f"unchanged: {target.name}")
        created_at = (existing_fm or {}).get("created_at") or _now_iso()
        text = self._render(task_id, role, stage, str(pointer_path), created_at)
        # 统一写守卫：回执文件代写、越出 v1、权威文件一律拒并留痕（§三-B R1）
        try:
            guarded = guard_write(target, op="dispatch_pointer")
        except SafeWriteError as exc:
            return DeliveryResult(ok=False, channel=self.name,
                                  detail=f"写守卫拒绝：{exc}", retryable=False)
        try:
            guarded.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(prefix=f".{task_id}.", suffix=".tmp",
                                       dir=guarded.parent)
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as fh:
                    fh.write(text)
                    fh.flush()
                    os.fsync(fh.fileno())
                os.replace(tmp, guarded)  # 原子替换
            except BaseException:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
                raise
        except OSError as exc:
            return DeliveryResult(ok=False, channel=self.name,
                                  detail=f"落盘失败：{exc}", retryable=True)
        try:
            shown = guarded.relative_to(Path(self.root).resolve())
        except ValueError:
            shown = guarded
        return DeliveryResult(ok=True, channel=self.name,
                              detail=f"pointer: {shown}")

    def _probe(self, role: str) -> ProbeResult:
        d = self.dispatch_dir
        n = len([p for p in d.glob("**/*.md") if p.is_file()]) if d.is_dir() else 0
        return ProbeResult(status="alive", detail=str(n))
