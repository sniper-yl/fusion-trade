#!/usr/bin/env python3
"""scripts/subagent_dispatch.py —— dev 主进程的子代理并行执行器（开发环境项 4）。

用户定义（2027-01-01 澄清）：dev 执行任务时自动启动子代理并行执行；
子代理只执行，状态/骨架（claim/seal/台账/提交）仍由 dev 主进程负责。

本模块是「同等效果」实现：dev 主进程（常驻会话）调用本脚本，把并行票
拆给至多 N 个 CodeBuddy oneshot 子进程（各自独立 session-id）并行执行，
主进程阻塞回收结果（退出码 + 结果文件），再统一 seal/提交。
CodeBuddy 原生子代理已实测可用（2027-01-01：会话内 Agent 工具并行起
2 个子代理、结果正确回收，见 /tmp/cb_subagent_probe/probe.jsonl）；
主进程优先原生子代理，本脚本是确定性兜底通道，两者契约一致：

  · 子代理只执行：提示词明令禁止 claim/seal/改队列状态/改台账/git commit；
    本脚本自身也不写任何队列/任务状态，只写子代理日志与结果文件。
  · 结果回收：每子代理一个结果文件 state/subagent_results/<tid>-<stamp>.md
    （子代理按提示词写结论），stdout/stderr 落同目录 .log；
    主进程读 summary JSON 后逐票核验、统一 seal。
  · 并行上限：默认 2（SYS-11 dev 上限），--limit 可调但硬顶 4 防额度风暴；
    超限票排队分批，不丢弃。
  · 超时：每子代理独立 timeout（默认 7200s 与 dev 租约对齐），超时杀进程
    并在 summary 标 timeout，主进程据此打回/重派，绝不假报成功。
  · 模型：默认 custom-local:trusted-exec（与 dev 常驻同源，cost 0 通道）。

用法（dev 主进程内）：
  python3 scripts/subagent_dispatch.py --ticket DS-DEV-xxx --ticket DS-DEV-yyy
  python3 scripts/subagent_dispatch.py --task-file /path/task.md --label probe
  # 单测/演练注入 fake 命令：
  python3 scripts/subagent_dispatch.py --ticket T1 --command "python3 fake.py"

退出码：全部子代理 rc=0 且结果文件存在 → 0；任一失败/超时/缺结果 → 1。
summary JSON 打到 stdout（最后一行），人类可读进度打到 stderr。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Shanghai")
REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LIMIT = 2
HARD_LIMIT = 4
DEFAULT_TIMEOUT_S = 7200
DEFAULT_MODEL = "custom-local:trusted-exec"
_KNOWN_BIN = "/home/super/.nvm/versions/node/v22.23.5/bin/codebuddy"
_TID_RE = re.compile(r"\A[A-Za-z0-9][A-Za-z0-9_.-]*\Z")


def resolve_binary() -> str:
    cand = (os.environ.get("CODEBUDDY_BIN") or "").strip()
    if cand and Path(cand).is_file() and os.access(cand, os.X_OK):
        return cand
    if Path(_KNOWN_BIN).is_file() and os.access(_KNOWN_BIN, os.X_OK):
        return _KNOWN_BIN
    import shutil
    return shutil.which("codebuddy") or ""


def results_dir(repo_root: Path) -> Path:
    env = (os.environ.get("FT_SUBAGENT_RESULTS_DIR") or "").strip()
    if env:
        return Path(env)
    return Path(repo_root) / "orchestrator/v1/state/subagent_results"


def subagent_prompt(tid: str, result_path: Path, *, task_file: str | None = None,
                    extra: str = "") -> str:
    """子代理提示词：只执行、不碰骨架状态。"""
    target = f"任务文件：{task_file}" if task_file else f"任务单号：{tid}（在队列/流转目录中定位其派单件）"
    return (
        f"你是 fusion-trade dev 主进程派出的子代理，只负责执行这一件：{target}。\n"
        "硬边界（违反即失败）：\n"
        "1. 只执行任务本身（读派单件、改代码/写交付件、跑测试）；\n"
        "2. 禁止 claim/seal/改队列与任务状态、禁止改台账/索引、禁止 git commit/push——"
        "状态与骨架由 dev 主进程统一负责，你的结果由主进程回收后统一 seal；\n"
        "3. 禁止再派子代理、禁止处理其他单号；\n"
        f"4. 完成后把结论写入结果文件 {result_path}：做了什么、改了哪些文件、"
        "测试命令与结果、未决问题；失败也写明失败原因。\n"
        + (f"补充指令：{extra}\n" if extra else "")
    )


def _run_one(job: dict, *, repo_root: Path, command: list[str] | None,
             model: str, timeout_s: int) -> dict:
    tid = job["tid"]
    stamp = datetime.now(TZ).strftime("%Y%m%dT%H%M%S")
    rdir = results_dir(repo_root)
    rdir.mkdir(parents=True, exist_ok=True)
    result_path = rdir / f"{tid}-{stamp}.md"
    log_path = rdir / f"{tid}-{stamp}.log"
    sid = f"ft-dev-sub-{tid}-{stamp}"
    prompt = subagent_prompt(tid, result_path,
                             task_file=job.get("task_file"),
                             extra=job.get("extra", ""))
    if command:
        argv = list(command) + ["-p", prompt, "-y", "--model", model,
                                "--resume", sid, "--resume-create-missing"]
        env = dict(os.environ)
    else:
        cbin = resolve_binary()
        if not cbin:
            return {"tid": tid, "ok": False, "rc": None, "session_id": sid,
                    "result": str(result_path), "log": str(log_path),
                    "detail": "no_codebuddy_bin"}
        argv = [cbin, "-p", prompt, "-y", "--model", model,
                "--resume", sid, "--resume-create-missing"]
        env = dict(os.environ)
        env["PATH"] = os.pathsep.join(
            [str(Path(cbin).parent), str(Path(repo_root) / ".venv/bin"),
             env.get("PATH", "")])
    env["FT_SESSION_ID"] = f"sid-{sid}"
    env["FT_SUBAGENT_TID"] = tid
    env["FT_SUBAGENT_RESULT"] = str(result_path)
    started = time.time()
    rc: int | None = None
    detail = ""
    try:
        with log_path.open("wb") as fo:
            proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=fo,
                                    stderr=subprocess.STDOUT,
                                    cwd=str(repo_root), env=env,
                                    start_new_session=True, close_fds=True)
            try:
                rc = proc.wait(timeout=timeout_s)
            except subprocess.TimeoutExpired:
                detail = f"timeout {timeout_s}s"
                try:
                    os.killpg(proc.pid, 9)
                except OSError:
                    proc.kill()
                rc = proc.wait(timeout=30)
    except OSError as exc:
        return {"tid": tid, "ok": False, "rc": None, "session_id": sid,
                "result": str(result_path), "log": str(log_path),
                "detail": f"spawn_failed: {exc!r}",
                "elapsed_s": round(time.time() - started, 1)}
    has_result = result_path.is_file() and result_path.stat().st_size > 0
    ok = (rc == 0 and has_result and not detail)
    if rc == 0 and not has_result and not detail:
        detail = "missing_result_file"
    return {"tid": tid, "ok": ok, "rc": rc, "session_id": sid,
            "result": str(result_path), "log": str(log_path),
            "detail": detail, "elapsed_s": round(time.time() - started, 1)}


def dispatch(jobs: list[dict], *, repo_root: Path = REPO_ROOT,
             limit: int = DEFAULT_LIMIT, command: list[str] | None = None,
             model: str = DEFAULT_MODEL,
             timeout_s: int = DEFAULT_TIMEOUT_S) -> dict:
    """并行派子代理执行 jobs，回收全部结果。jobs=[{tid, task_file?, extra?}]。"""
    limit = max(1, min(int(limit), HARD_LIMIT))
    for job in jobs:
        if not _TID_RE.match(str(job.get("tid") or "")):
            raise ValueError(f"非法 tid: {job.get('tid')!r}")
    results: list[dict] = []
    if jobs:
        with ThreadPoolExecutor(max_workers=limit) as pool:
            futs = {pool.submit(_run_one, job, repo_root=Path(repo_root),
                                command=command, model=model,
                                timeout_s=timeout_s): job["tid"]
                    for job in jobs}
            for fut in as_completed(futs):
                rec = fut.result()
                results.append(rec)
                print(f"[subagent] {rec['tid']} ok={rec['ok']} rc={rec['rc']} "
                      f"{rec.get('detail', '')} result={rec['result']}",
                      file=sys.stderr)
    results.sort(key=lambda r: r["tid"])
    return {"ok": all(r["ok"] for r in results) and bool(results),
            "limit": limit, "count": len(results), "results": results}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="dev 子代理并行执行器（只执行，主进程统一 seal）")
    p.add_argument("--ticket", action="append", default=[], help="任务单号（可重复）")
    p.add_argument("--task-file", action="append", default=[],
                   help="任务文件路径（可重复，与 --label 配对或自动编号）")
    p.add_argument("--label", action="append", default=[], help="task-file 的标签（可重复）")
    p.add_argument("--extra", default="", help="补充指令（附加到每个子代理提示词）")
    p.add_argument("--limit", type=int, default=DEFAULT_LIMIT,
                   help=f"并行上限（默认 {DEFAULT_LIMIT}，硬顶 {HARD_LIMIT}）")
    p.add_argument("--timeout-s", type=int, default=DEFAULT_TIMEOUT_S)
    p.add_argument("--model", default=DEFAULT_MODEL)
    p.add_argument("--command", default="",
                   help="注入命令前缀（单测/演练用 fake；缺省真 codebuddy）")
    p.add_argument("--repo-root", default=str(REPO_ROOT))
    args = p.parse_args(argv)
    jobs = [{"tid": t, "extra": args.extra} for t in args.ticket]
    for i, tf in enumerate(args.task_file):
        label = args.label[i] if i < len(args.label) else f"task{i + 1}"
        jobs.append({"tid": label, "task_file": tf, "extra": args.extra})
    if not jobs:
        p.error("至少给一个 --ticket 或 --task-file")
    command = shlex.split(args.command) if args.command else None
    summary = dispatch(jobs, repo_root=Path(args.repo_root), limit=args.limit,
                       command=command, model=args.model,
                       timeout_s=args.timeout_s)
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
