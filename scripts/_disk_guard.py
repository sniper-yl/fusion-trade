#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""定时任务运行时三层防护 · 磁盘层公共模块（派单-定时任务运行时三层防护 · DE-275）。

提供：
  1. 写库/落盘前空间门槛：剩余 <500MB（GUARD_MIN_FREE_MB 可覆盖，供反例模拟）
     → 告警 + 由调用方 abort，**不写残数**。
  2. 大文件原子写：临时文件写完整 → fsync → os.replace 覆盖。
  3. WAL 治理：wal_checkpoint(TRUNCATE) 工具；启动时 WAL 超限先 checkpoint。

告警复用 _net_guard.alert（同一 NOTIFY_CMD + data/guard_alerts.log 出口）。
"""
from __future__ import annotations

import os
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _net_guard  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"

DEFAULT_MIN_FREE_MB = 500
WAL_SOFT_LIMIT_BYTES = 1024 * 1024 * 1024  # 1GB（派单 §P1-3）


def min_free_mb() -> int:
    """生效阈值：环境变量 GUARD_MIN_FREE_MB 优先（测试反例注入），否则 500MB。"""
    return int(os.environ.get("GUARD_MIN_FREE_MB", str(DEFAULT_MIN_FREE_MB)))


def free_mb(path: Path | str | None = None) -> float:
    import shutil
    p = Path(path) if path else DATA_DIR
    if not p.exists():  # 目标目录尚未创建时按其所在挂载点检查
        p = p.parent if p.parent.exists() else DATA_DIR
    return shutil.disk_usage(str(p)).free / (1024 * 1024)


def ensure_disk_space(context: str, path: Path | str | None = None,
                      threshold_mb: int | None = None) -> bool:
    """剩余空间门槛检查。不足 → critical 告警 + False；调用方须据此 abort。"""
    th = threshold_mb if threshold_mb is not None else min_free_mb()
    free = free_mb(path)
    if free < th:
        _net_guard.alert(
            "critical",
            "磁盘不足：剩余 %.0fMB < 门槛 %dMB（场景：%s）→ 中止写入，不写残数"
            % (free, th, context))
        print("[disk_guard] ABORT: free=%.0fMB < %dMB (%s)" % (free, th, context),
              file=sys.stderr, flush=True)
        return False
    return True


def abort_if_low_space(context: str, path: Path | str | None = None,
                       threshold_mb: int | None = None, exit_code: int = 2) -> None:
    """各 ingest/写库入口的守卫：不足即 exit(exit_code)（区别于网络失败的 exit 语义）。"""
    if not ensure_disk_space(context, path, threshold_mb):
        sys.exit(exit_code)


# ---------------------------------------------------------------- 原子写
def atomic_write_bytes(target: Path | str, data: bytes) -> Path:
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(target.name + ".tmp.%d" % os.getpid())
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, target)
    return target


def atomic_write_text(target: Path | str, text: str) -> Path:
    return atomic_write_bytes(target, text.encode("utf-8"))


def atomic_write_json(target: Path | str, obj, indent: int | None = None) -> Path:
    import json
    return atomic_write_text(target, json.dumps(obj, ensure_ascii=False, indent=indent))


# ---------------------------------------------------------------- WAL 治理
def wal_size_bytes(db_path: Path | str) -> int:
    wal = Path(str(db_path) + "-wal")
    try:
        return wal.stat().st_size
    except OSError:
        return 0


def wal_checkpoint(db_path: Path | str, mode: str = "TRUNCATE",
                   timeout_s: int = 30) -> bool:
    """对目标库执行 PRAGMA wal_checkpoint(<mode>)。只碰 WAL 文件，不动业务数据。"""
    try:
        con = sqlite3.connect(str(db_path), timeout=timeout_s)
        try:
            con.execute("PRAGMA busy_timeout=%d" % (timeout_s * 1000))
            con.execute("PRAGMA wal_checkpoint(%s)" % mode)
        finally:
            con.close()
        return True
    except sqlite3.Error as e:
        _net_guard.alert("warn", "WAL checkpoint 失败 %s: %s" % (Path(db_path).name, e))
        return False


def checkpoint_if_wal_over(db_path: Path | str, limit_bytes: int = WAL_SOFT_LIMIT_BYTES,
                           context: str = "startup") -> bool:
    """启动/巡检守卫：WAL 超过 limit_bytes → 先 TRUNCATE checkpoint 再继续。返回是否执行。"""
    sz = wal_size_bytes(db_path)
    if sz > limit_bytes:
        print("[disk_guard] %s: WAL %.1fMB > %.1fMB → checkpoint(TRUNCATE)"
              % (context, sz / 1e6, limit_bytes / 1e6), flush=True)
        return wal_checkpoint(db_path, "TRUNCATE")
    return False
