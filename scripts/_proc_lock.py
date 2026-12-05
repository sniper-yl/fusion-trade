#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""定时任务运行时三层防护 · 锁层公共模块（派单-定时任务运行时三层防护 · DE-275）。

提供：
  1. acquire(name)：fcntl.flock 非阻塞进程锁（data/_locks/<name>.lock）。
     同脚本已在跑 → 打印「已在跑，跳过」并以 exit 0 退出（跳过≠失败，
     systemd 不记 failed；数据状态＝未写入，无残数）。
  2. startup_guard(name, dbs)：入口复合守卫——拿锁 + 各库 WAL>1GB 先 checkpoint。

fd 由模块级 _HANDLES 持有防止 GC 释放锁；进程退出自动解锁（无残留锁文件问题）。
"""
from __future__ import annotations

import fcntl
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _disk_guard  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LOCK_DIR = Path(os.environ.get("GUARD_LOCK_DIR", str(ROOT / "data" / "_locks")))

_HANDLES: dict[str, object] = {}  # name -> lock file object（保引用，进程生命周期持锁）


def acquire(name: str, exit_on_busy: bool = True):
    """获取进程锁。已被占用：exit_on_busy=True 时打印并 exit(0)（跳过语义）。"""
    LOCK_DIR.mkdir(parents=True, exist_ok=True)
    path = LOCK_DIR / ("%s.lock" % name)
    fh = open(path, "a+", encoding="utf-8")
    try:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        fh.close()
        if exit_on_busy:
            print("[proc_lock] %s 已在跑，跳过（不并发撞锁，本轮无数据写入）" % name,
                  flush=True)
            sys.exit(0)
        return None
    fh.seek(0)
    fh.truncate()
    fh.write("%d %s\n" % (os.getpid(), Path(sys.argv[0]).name))
    fh.flush()
    _HANDLES[name] = fh
    return fh


def is_locked(name: str) -> bool:
    fh = acquire(name, exit_on_busy=False)
    if fh is None:
        return True
    fh.seek(0)
    fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
    fh.close()
    _HANDLES.pop(name, None)
    return False


def startup_guard(name: str, dbs: list | None = None,
                  wal_limit_bytes: int | None = None) -> None:
    """脚本入口一行式守卫：进程锁 + 关联库 WAL 超限预 checkpoint。"""
    acquire(name)
    for db in dbs or []:
        if Path(db).exists():
            _disk_guard.checkpoint_if_wal_over(
                db, wal_limit_bytes or _disk_guard.WAL_SOFT_LIMIT_BYTES,
                context="%s/%s" % (name, Path(db).name))
