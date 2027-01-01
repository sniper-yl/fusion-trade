#!/usr/bin/env python3
"""scripts/task_singleton.py —— 长任务单例锁 + checkpoint 续跑提示（2027-01-01 治本补强）。

背景（双跑漏洞）：queue_monitor 的单飞锁粒度是「角色」（同角色 claimed 未 seal
不重投），738 段回执给了 resume 指针；但**同一 tid 的长进程本身**（screen/回测/
入库脚本）没有任何登记——会话死亡/租约过期重投后，旧 screen 进程可能还活着，
新会话再起一份即双跑、进度互相覆盖、反复重启归零。本模块补这一层：

  1. 进程登记：tid -> {pid, marker, started_at, heartbeat_at} 落
     <queue>/state/task_singleton/<tid>.json（原子写）。
  2. 新认领/新启动前查旧进程存活：活着且 pid 不同 → 默认**拒绝**重复启动
     （exit 3）；显式 --kill-old 才杀旧，且只杀「已登记 + 命令行含该 tid 或
     登记 marker」的进程，命令行对不上/读不到一律不杀、拒绝启动（防误杀
     pid 复用后的无关进程）。
  3. checkpoint 续跑：resume-hint 复用 queue_ticket.segment_resume 生成显式
     续跑提示（resume/next_segment/已封章段/缺段不跳段）；claim 输出与
     queue_monitor 唤醒消息已注入同一提示（见 queue_ticket.cmd_claim /
     queue_monitor.MSG_POLL）。

用法（长任务二选一，优先 run 包装，登记/心跳/释放全自动）：
  .venv/bin/python scripts/task_singleton.py run --tid <单号> \
      --marker <脚本名> -- .venv/bin/python scripts/<长脚本>.py ...
  .venv/bin/python scripts/task_singleton.py acquire --tid <单号> --marker <脚本名>
  .venv/bin/python scripts/task_singleton.py check   --tid <单号> [--json]
  .venv/bin/python scripts/task_singleton.py heartbeat --tid <单号>
  .venv/bin/python scripts/task_singleton.py release --tid <单号>
  .venv/bin/python scripts/task_singleton.py resume-hint --tid <单号> --role dev

退出码：0 成功；3 重复启动被单例锁拒绝（含 kill-old 不安全）；2 参数错误。
登记目录：--registry-dir > 环境变量 FT_TASK_SINGLETON_DIR >
--queue-root/state/task_singleton > 默认队列 state/task_singleton。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

_HERE = Path(__file__).resolve().parent
REPO_ROOT = _HERE.parent
DEFAULT_QUEUE_ROOT = REPO_ROOT / "虚拟团队" / "流转" / "_queue"
TZ = timezone(timedelta(hours=8))
_TID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
EXIT_DUPLICATE = 3


def _now_iso() -> str:
    return datetime.now(TZ).isoformat(timespec="seconds")


def default_registry_dir(queue_root: Path | None = None) -> Path:
    env = (os.environ.get("FT_TASK_SINGLETON_DIR") or "").strip()
    if env:
        return Path(env)
    root = Path(queue_root) if queue_root else DEFAULT_QUEUE_ROOT
    return root / "state" / "task_singleton"


def _record_path(registry_dir: Path, tid: str) -> Path:
    if not _TID_RE.match(tid or ""):
        raise ValueError(f"tid 非法（只允许字母/数字/._-）：{tid!r}")
    return Path(registry_dir) / f"{tid}.json"


def read_record(registry_dir: Path, tid: str) -> dict | None:
    p = _record_path(registry_dir, tid)
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _write_record(registry_dir: Path, record: dict) -> Path:
    registry_dir = Path(registry_dir)
    registry_dir.mkdir(parents=True, exist_ok=True)
    p = _record_path(registry_dir, record["tid"])
    tmp = p.with_suffix(f".json.tmp{os.getpid()}")
    tmp.write_text(json.dumps(record, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    os.replace(tmp, p)
    return p


class _FileLock:
    """acquire 临界区互斥（O_EXCL 锁文件，30s 陈旧自愈；拿不到也不死等）。"""

    def __init__(self, registry_dir: Path, tid: str):
        self.path = Path(registry_dir) / f".{tid}.lock"
        self.acquired = False

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        for _ in range(100):
            try:
                fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, str(os.getpid()).encode())
                os.close(fd)
                self.acquired = True
                return self
            except FileExistsError:
                try:
                    if time.time() - self.path.stat().st_mtime > 30:
                        self.path.unlink(missing_ok=True)
                        continue
                except OSError:
                    pass
                time.sleep(0.05)
        return self  # 拿不到锁仍继续：登记内容检查本身仍能拒绝绝大多数双跑

    def __exit__(self, *exc):
        if self.acquired:
            self.path.unlink(missing_ok=True)
        return False


def pid_alive(pid: object, proc_root: str | Path = "/proc") -> bool:
    try:
        pid_i = int(pid)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return False
    if pid_i <= 0:
        return False
    proc = Path(proc_root) / str(pid_i)
    if str(proc_root) != "/proc":
        return proc.is_dir()  # 单测假 /proc：目录存在即活
    if not proc.is_dir():
        return False
    try:  # 僵尸进程不算活（父进程未回收时 /proc 仍在）
        state = (proc / "stat").read_bytes().rsplit(b")", 1)[-1].split()[0]
        if state == b"Z":
            return False
    except (OSError, IndexError):
        pass
    return True


def read_cmdline(pid: object, proc_root: str | Path = "/proc") -> str:
    try:
        raw = (Path(proc_root) / str(int(pid)) / "cmdline").read_bytes()  # type: ignore[arg-type]
    except (OSError, TypeError, ValueError):
        return ""
    return raw.replace(b"\x00", b" ").decode("utf-8", "replace").strip()


def cmdline_matches(record: dict, proc_root: str | Path = "/proc") -> bool:
    """旧进程命令行是否含该 tid 或登记 marker（杀旧的安全前提）。

    marker 至少 4 字符才认（防空/过短 marker 误匹配）；只含泛词 screen
    不算匹配——必须能定位到这一单/这个脚本。
    """
    cmdline = read_cmdline(record.get("pid"), proc_root)
    if not cmdline:
        return False
    tid = str(record.get("tid") or "")
    if tid and tid in cmdline:
        return True
    marker = str(record.get("marker") or "").strip()
    return len(marker) >= 4 and marker in cmdline


def status(registry_dir: Path, tid: str,
           proc_root: str | Path = "/proc") -> dict:
    rec = read_record(registry_dir, tid)
    if not rec:
        return {"tid": tid, "registered": False, "alive": False}
    alive = pid_alive(rec.get("pid"), proc_root)
    return {"tid": tid, "registered": True, "alive": alive,
            "pid": rec.get("pid"), "marker": rec.get("marker"),
            "started_at": rec.get("started_at"),
            "heartbeat_at": rec.get("heartbeat_at"),
            "cmdline_match": cmdline_matches(rec, proc_root) if alive else False,
            "record": rec}


def acquire(registry_dir: Path, tid: str, pid: int | None = None,
            marker: str = "", mode: str = "reject",
            proc_root: str | Path = "/proc", kill_fn=None,
            kill_wait_s: float = 5.0) -> dict:
    """登记单例。已有活进程（pid 不同）→ reject 拒绝 / kill_old 安全杀旧。

    返回 {ok, tid, pid, duplicate?, killed?, reason?, existing?}。
    """
    registry_dir = Path(registry_dir)
    pid = int(pid) if pid is not None else os.getpid()
    with _FileLock(registry_dir, tid):
        existing = read_record(registry_dir, tid)
        killed = None
        if existing and int(existing.get("pid") or 0) != pid \
                and pid_alive(existing.get("pid"), proc_root):
            if mode != "kill_old":
                return {"ok": False, "tid": tid, "pid": pid,
                        "duplicate": True, "existing": existing,
                        "reason": (f"同单长进程已在跑 pid={existing.get('pid')} "
                                   f"marker={existing.get('marker')!r} "
                                   f"heartbeat={existing.get('heartbeat_at')}，"
                                   "拒绝重复启动（防双跑）；确认旧进程应停用 "
                                   "--kill-old")}
            if not cmdline_matches(existing, proc_root):
                return {"ok": False, "tid": tid, "pid": pid,
                        "duplicate": True, "existing": existing,
                        "reason": (f"旧登记 pid={existing.get('pid')} 命令行不含 "
                                   f"tid/marker，疑似 pid 复用，拒绝杀旧与启动；"
                                   "请人工核后 release")}
            old_pid = int(existing["pid"])
            send = kill_fn or os.kill
            send(old_pid, signal.SIGTERM)
            deadline = time.time() + max(kill_wait_s, 0.0)
            while pid_alive(old_pid, proc_root) and time.time() < deadline:
                time.sleep(0.05)
            if pid_alive(old_pid, proc_root):
                if not cmdline_matches(existing, proc_root):
                    return {"ok": False, "tid": tid, "pid": pid,
                            "duplicate": True, "existing": existing,
                            "reason": "SIGTERM 后命令行已变化，拒绝 SIGKILL"}
                send(old_pid, signal.SIGKILL)
                deadline = time.time() + max(kill_wait_s, 0.0)
                while pid_alive(old_pid, proc_root) and time.time() < deadline:
                    time.sleep(0.05)
            if pid_alive(old_pid, proc_root):
                return {"ok": False, "tid": tid, "pid": pid,
                        "duplicate": True, "existing": existing,
                        "reason": f"旧进程 pid={old_pid} 杀不掉，拒绝重复启动"}
            killed = old_pid
        record = {"tid": tid, "pid": pid, "marker": marker,
                  "started_at": _now_iso(), "heartbeat_at": _now_iso(),
                  "host": os.uname().nodename if hasattr(os, "uname") else ""}
        _write_record(registry_dir, record)
        return {"ok": True, "tid": tid, "pid": pid, "killed": killed,
                "record": record}


def heartbeat(registry_dir: Path, tid: str, pid: int | None = None) -> dict:
    rec = read_record(registry_dir, tid)
    if not rec:
        return {"ok": False, "tid": tid, "reason": "无登记"}
    pid = int(pid) if pid is not None else os.getpid()
    if int(rec.get("pid") or 0) != pid:
        return {"ok": False, "tid": tid,
                "reason": f"登记 pid={rec.get('pid')} 与本进程 {pid} 不符，不刷心跳"}
    rec["heartbeat_at"] = _now_iso()
    _write_record(registry_dir, rec)
    return {"ok": True, "tid": tid, "pid": pid,
            "heartbeat_at": rec["heartbeat_at"]}


def release(registry_dir: Path, tid: str, pid: int | None = None,
            force: bool = False) -> dict:
    rec = read_record(registry_dir, tid)
    if not rec:
        return {"ok": True, "tid": tid, "reason": "无登记（幂等）"}
    pid = int(pid) if pid is not None else os.getpid()
    if not force and int(rec.get("pid") or 0) != pid:
        return {"ok": False, "tid": tid,
                "reason": f"登记 pid={rec.get('pid')} 与本进程 {pid} 不符，"
                          "不释放他人登记（确需清理加 --force 并人工核）"}
    _record_path(registry_dir, tid).unlink(missing_ok=True)
    return {"ok": True, "tid": tid, "released_pid": rec.get("pid")}


def format_resume_hint(seg: dict, tid: str) -> str:
    """由 segment_resume 结果生成显式续跑提示（claim/唤醒消息共用一句）。"""
    resume = int(seg.get("resume") or 0)
    nxt = int(seg.get("next_segment") or resume + 1)
    total = seg.get("total")
    segments = seg.get("segments") or []
    total_s = f"/{total}" if total else ""
    if segments:
        return (f"【checkpoint续跑】{tid} resume={resume}（已封章段 {segments}），"
                f"从第 {nxt}{total_s} 段继续，已封章段不重做、缺段不跳段；"
                "长任务启动前先 task_singleton run/acquire 登记单例，"
                "被拒说明同单旧进程还活着，不得另起第二份。")
    return (f"【checkpoint】{tid} 无段回执 resume=0，从第 1{total_s} 段开始；"
            "长任务每段完成跑 seal --segment k/total 封章，启动前先 "
            "task_singleton run/acquire 登记单例防双跑。")


def resume_hint(queue_root: Path, tid: str, attempt: int | None = None,
                role: str | None = None,
                repo_root: Path | None = None) -> dict:
    """复用 738 segment_resume 生成续跑指针 + 提示（懒导入防循环）。"""
    sys.path.insert(0, str(_HERE))
    import queue_ticket as qt  # noqa: E402
    q = qt.Queue(Path(queue_root))
    seg = qt.segment_resume(q, tid, attempt=attempt, role=role,
                            repo_root=repo_root)
    return {**seg, "tid": tid, "hint": format_resume_hint(seg, tid)}


def run_wrapped(registry_dir: Path, tid: str, marker: str,
                command: list[str], mode: str = "reject",
                heartbeat_s: float = 30.0) -> int:
    """单例包装长命令：先登记（包装进程 pid）→ 起子进程 → 心跳 → 释放。

    登记 pid 是包装进程（其命令行含 --tid/--marker，kill-old 可安全定位）；
    收到 SIGTERM/SIGINT 时转发给子进程，避免杀包装留孤儿继续双跑。
    重复启动在子进程启动**之前**被拒（exit 3），不会先起一份再发现。
    """
    if not command:
        print("[task_singleton] run 缺少命令（-- 之后）", file=sys.stderr)
        return 2
    marker = marker or Path(command[0]).name
    got = acquire(registry_dir, tid, marker=marker, mode=mode)
    if not got["ok"]:
        print(f"[task_singleton] 拒绝启动 {tid}：{got['reason']}",
              file=sys.stderr)
        return EXIT_DUPLICATE
    if got.get("killed"):
        print(f"[task_singleton] 已杀旧进程 pid={got['killed']}，接管 {tid}")
    child = subprocess.Popen(command)
    rec = read_record(registry_dir, tid) or {}
    rec["child_pid"] = child.pid
    rec["command"] = command
    _write_record(registry_dir, rec)
    stop = threading.Event()

    def _beat():
        while not stop.wait(max(heartbeat_s, 0.05)):
            heartbeat(registry_dir, tid)

    beater = threading.Thread(target=_beat, daemon=True)
    beater.start()

    def _forward(signum, _frame):
        if child.poll() is None:
            child.send_signal(signum)

    old_handlers = {}
    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            old_handlers[sig] = signal.signal(sig, _forward)
        except (ValueError, OSError):
            pass
    try:
        rc = child.wait()
    finally:
        stop.set()
        for sig, handler in old_handlers.items():
            try:
                signal.signal(sig, handler)
            except (ValueError, OSError):
                pass
        release(registry_dir, tid)
    return rc if rc >= 0 else 128 - rc


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="长任务单例锁 + checkpoint 续跑提示")
    ap.add_argument("--queue-root", default=str(DEFAULT_QUEUE_ROOT))
    ap.add_argument("--registry-dir", default=None)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("acquire", "check", "heartbeat", "release", "resume-hint"):
        sp = sub.add_parser(name)
        sp.add_argument("--tid", required=True)
        sp.add_argument("--json", action="store_true")
        if name == "acquire":
            sp.add_argument("--marker", default="")
            sp.add_argument("--pid", type=int, default=None)
            sp.add_argument("--kill-old", action="store_true")
        if name == "release":
            sp.add_argument("--force", action="store_true")
        if name == "resume-hint":
            sp.add_argument("--attempt", type=int, default=None)
            sp.add_argument("--role", default=None)
            sp.add_argument("--repo-root", default=None)
    sp = sub.add_parser("run")
    sp.add_argument("--tid", required=True)
    sp.add_argument("--marker", default="")
    sp.add_argument("--kill-old", action="store_true")
    sp.add_argument("command", nargs=argparse.REMAINDER)
    args = ap.parse_args(argv)
    registry = Path(args.registry_dir) if args.registry_dir \
        else default_registry_dir(Path(args.queue_root))
    try:
        if args.cmd == "run":
            command = list(args.command)
            if command and command[0] == "--":
                command = command[1:]
            return run_wrapped(registry, args.tid, args.marker, command,
                               mode="kill_old" if args.kill_old else "reject")
        if args.cmd == "acquire":
            out = acquire(registry, args.tid, pid=args.pid, marker=args.marker,
                          mode="kill_old" if args.kill_old else "reject")
        elif args.cmd == "check":
            out = status(registry, args.tid)
            out.pop("record", None)
        elif args.cmd == "heartbeat":
            out = heartbeat(registry, args.tid)
        elif args.cmd == "release":
            out = release(registry, args.tid, force=args.force)
        else:  # resume-hint
            out = resume_hint(Path(args.queue_root), args.tid,
                              attempt=args.attempt, role=args.role,
                              repo_root=Path(args.repo_root)
                              if args.repo_root else None)
    except ValueError as exc:
        print(f"[task_singleton] {exc}", file=sys.stderr)
        return 2
    if getattr(args, "json", False):
        print(json.dumps(out, ensure_ascii=False))
    elif args.cmd == "resume-hint":
        print(out["hint"])
    else:
        print(f"[task_singleton] {args.cmd} {args.tid}: "
              f"{json.dumps(out, ensure_ascii=False)}")
    if args.cmd == "acquire" and not out.get("ok"):
        return EXIT_DUPLICATE
    if args.cmd in ("heartbeat", "release") and not out.get("ok"):
        return EXIT_DUPLICATE
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
