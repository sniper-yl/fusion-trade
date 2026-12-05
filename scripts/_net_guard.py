#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""定时任务运行时三层防护 · 网络层公共模块（派单-定时任务运行时三层防护 · DE-275）。

提供：
  1. 统一超时常量：连接 10s / 读取 30s（REQUEST_TIMEOUT 元组，requests 系直接可用；
     urllib/akshare 场景用 set_default_socket_timeout() 兜底）。
  2. 失败退避重试：5s→15s→45s（3 次），仍败切备源（fallback 回调）。
  3. 端点级熔断：同端点 1h 内失败 ≥5 次 → 熔断 30min，期间直接走备源/跳过并告警。
     状态持久化 data/_net_guard_state.json（跨进程共享，flock 保护）。
  4. 告警出口 alert()：沿用 monitor_tasks NOTIFY_CMD 环境变量惯例；无论配置与否
     均恒写 data/guard_alerts.log 落痕。

数据口径声明：超时/熔断/重试耗尽只产生失败标记（异常或 skip/failed 返回），
**不造数、不填 0、不静默吞错**。
"""
from __future__ import annotations

import datetime
import fcntl
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# —— 超时（派单 §P0-1：连接 10s / 读取 30s）——
CONNECT_TIMEOUT = 10
READ_TIMEOUT = 30
REQUEST_TIMEOUT = (CONNECT_TIMEOUT, READ_TIMEOUT)  # requests timeout 元组形态

# —— 退避重试序列（失败后重试 3 次）——
BACKOFF_S = (5, 15, 45)

# —— 熔断参数（可用环境变量覆盖，仅供测试反例注入）——
FAIL_THRESHOLD = int(os.environ.get("NET_GUARD_FAIL_N", "5"))       # 1h 内失败次数阈值
WINDOW_S = int(os.environ.get("NET_GUARD_WINDOW_S", "3600"))        # 统计窗口 1h
COOLDOWN_S = int(os.environ.get("NET_GUARD_COOLDOWN_S", "1800"))    # 熔断时长 30min

STATE_FILE = Path(os.environ.get("NET_GUARD_STATE",
                                 str(ROOT / "data" / "_net_guard_state.json")))
ALERT_LOG = Path(os.environ.get("GUARD_ALERT_LOG",
                                str(ROOT / "data" / "guard_alerts.log")))


class NetBlocked(Exception):
    """端点处于熔断期且无备源。调用方按 skip/failed 登记，不得重试穿透。"""


class NetFailed(Exception):
    """主源重试耗尽且无备源。调用方按 failed 登记并告警。"""


def _now_s() -> float:
    return time.time()


def _iso(ts: float) -> str:
    return datetime.datetime.fromtimestamp(ts).isoformat(timespec="seconds")


# ---------------------------------------------------------------- 告警出口
def alert(severity: str, text: str) -> None:
    """告警：恒写 data/guard_alerts.log；配置 NOTIFY_CMD 时追加推送（10s 超时防挂死）。"""
    line = "[%s] [%s] [net_guard] %s" % (_iso(_now_s()), severity.upper(), text)
    try:
        ALERT_LOG.parent.mkdir(parents=True, exist_ok=True)
        with open(ALERT_LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
            f.flush()
            os.fsync(f.fileno())
    except OSError:
        pass  # 落痕失败不再级联（告警路径本身不得把主流程拖崩）
    notify_cmd = os.environ.get("NOTIFY_CMD", "")
    if notify_cmd:
        try:
            subprocess.run(
                notify_cmd, shell=True, timeout=10,
                env={**os.environ, "GUARD_SEVERITY": severity, "GUARD_TEXT": text},
                capture_output=True, check=False)
        except Exception:  # noqa: BLE001 —— 推送失败仅留 stdout
            print("[net_guard] NOTIFY_CMD 执行失败", file=sys.stderr, flush=True)


# ---------------------------------------------------------------- 状态持久化
def _with_state_lock(fn):
    """状态文件读改写由旁路 .lock 文件 flock 互斥，避免并发脚本互相覆盖计数。"""
    lock_path = STATE_FILE.with_suffix(STATE_FILE.suffix + ".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with open(lock_path, "a+", encoding="utf-8") as lf:
        fcntl.flock(lf.fileno(), fcntl.LOCK_EX)
        try:
            return fn()
        finally:
            fcntl.flock(lf.fileno(), fcntl.LOCK_UN)


def _load_state() -> dict:
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save_state(state: dict) -> None:
    tmp = STATE_FILE.with_name(STATE_FILE.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, STATE_FILE)


def record_fail(endpoint: str, n: int = 1) -> None:
    """记一次（或 n 次）端点失败；窗口内累计达阈值 → 开启熔断并告警。"""
    def _do():
        state = _load_state()
        rec = state.setdefault(endpoint, {"fails": [], "open_until": 0})
        now = _now_s()
        rec["fails"] = [t for t in rec["fails"] if now - t < WINDOW_S]
        rec["fails"].extend([now] * n)
        if len(rec["fails"]) >= FAIL_THRESHOLD and now >= rec.get("open_until", 0):
            rec["open_until"] = now + COOLDOWN_S
            rec["fails"] = []
            state["_last_trip"] = {"endpoint": endpoint, "at": _iso(now),
                                   "until": _iso(now + COOLDOWN_S)}
        _save_state(state)
        return state.get(endpoint, {}).get("open_until", 0)
    open_until = _with_state_lock(_do)
    if open_until and _now_s() < open_until:
        alert("critical", "端点 %s 熔断开启 %.0f 分钟（1h 内失败≥%d 次）"
              % (endpoint, COOLDOWN_S / 60, FAIL_THRESHOLD))


def record_ok(endpoint: str) -> None:
    """端点成功 → 清零失败窗口（不解除进行中的熔断，防抖动反复开合）。"""
    def _do():
        state = _load_state()
        if endpoint in state:
            state[endpoint]["fails"] = []
            _save_state(state)
    _with_state_lock(_do)


def breaker_open(endpoint: str) -> bool:
    """查询端点是否处于熔断期。"""
    def _do():
        rec = _load_state().get(endpoint)
        return bool(rec and _now_s() < rec.get("open_until", 0))
    return _with_state_lock(_do)


def remaining_silence_s(endpoint: str) -> float:
    """熔断剩余秒数（未熔断为 0），供日志说明。"""
    def _do():
        rec = _load_state().get(endpoint)
        if not rec:
            return 0.0
        return max(0.0, rec.get("open_until", 0) - _now_s())
    return _with_state_lock(_do)


# ---------------------------------------------------------------- 核心封装
def guarded_call(endpoint: str, fn, *args, fallback=None,
                 backoff=BACKOFF_S, **kwargs):
    """带退避重试 + 熔断检查 + 备源切换的统一网络调用。

    fn(*args, **kwargs)：主源调用，须自带超时（用 REQUEST_TIMEOUT / timeout= 参数），
    失败必须抛异常（requests 侧配合 r.raise_for_status()）。
    fallback：备源回调 callable()，无备源传 None。

    返回主源/备源结果；全败抛 NetFailed；熔断期无备源抛 NetBlocked。
    """
    if breaker_open(endpoint):
        sil = remaining_silence_s(endpoint)
        if fallback is not None:
            alert("warn", "端点 %s 熔断中(剩 %.0fs) → 切备源" % (endpoint, sil))
            return fallback()
        raise NetBlocked("端点 %s 熔断中(剩 %.0fs)，无备源" % (endpoint, sil))

    attempts = 1 + len(backoff)
    last_err = None
    for i in range(attempts):
        try:
            out = fn(*args, **kwargs)
            record_ok(endpoint)
            return out
        except Exception as e:  # noqa: BLE001 —— 网络层统一收口，异常原文入错误链
            last_err = e
            record_fail(endpoint)
            if breaker_open(endpoint) and fallback is not None:
                alert("warn", "端点 %s 第 %d 次失败后触发熔断 → 切备源" % (endpoint, i + 1))
                return fallback()
            if i < attempts - 1:
                time.sleep(backoff[i])
    # 主源全部失败
    if fallback is not None:
        alert("warn", "端点 %s 重试耗尽(%d 次) → 切备源: %s" % (endpoint, attempts, last_err))
        return fallback()
    alert("critical", "端点 %s 重试耗尽(%d 次)且无备源 → failed: %s"
          % (endpoint, attempts, last_err))
    raise NetFailed("%s: %s" % (endpoint, last_err)) from last_err


def set_default_socket_timeout(seconds: int = READ_TIMEOUT) -> None:
    """urllib/akshare 等非 requests 通道的兜底：socket 全局默认超时。
    注意：这是「不挂死」的兜底，requests 直调处仍应显式传 REQUEST_TIMEOUT。"""
    import socket
    socket.setdefaulttimeout(seconds)
