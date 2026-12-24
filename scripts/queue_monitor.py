#!/usr/bin/env python3
"""scripts/queue_monitor.py —— 自流转 · 值班员（DS-DEV-358 / T2）

上位协议（唯一判据源）：`虚拟团队/流转/协议-自流转目录待办盘-v1-PM.md` §五

每轮只做四件事（不做业务判定、不改卡片/索引/台账）：
  1. 看待办：inbox 有票且该角色并发未满 → 起一个角色会话（prompt 用 T3 生成）。
  2. 看超时：claimed/ 里 lease_until 已过 → 移回 inbox（attempt 不变）；连续 3 次 → bad/ 报 PM。
  3. 看结果：outbox/ 出现完整结果（DONE 落盘）→ 机械体检 → 合格写 pm_inbox 摘要、不合格移 bad/。
  4. 提醒：PM 有 N 件待验收（不带单号）、role=xx 有票可领（不带单号）。

关键约定（派单 §三）：
  · 并发上限 dev1/qa2/de1/ar1；
  · 排序 priority 插队 + created_at FIFO + 防饿死（被反复跳过 starved>=3 视为 P0）；
  · 起会话复用 zcode_oneshot 的 spawn 形态：`setsid -f timeout <s> $ZCODE_BIN --prompt … --cwd …`；
    必须从环境读 ZCODE_BIN，缺 env 报错，**不静默降级到 fs_queue**；
  · 幂等：同一票同一 attempt 在冷却窗口内只起一次会话；监控每轮重复跑不改已验证结果。

用法：
  python scripts/queue_monitor.py                     # 真跑一轮（真 _queue）
  python scripts/queue_monitor.py --dry-run --json    # 只算不写（看计划）
  python scripts/queue_monitor.py --no-spawn          # 只做超时/收件/体检，不起会话
  python scripts/queue_monitor.py --queue-root /tmp/queue358/q --repo-root /tmp/queue358/repo
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import queue_ticket as qt  # noqa: E402
from role_prompt import build_prompt  # noqa: E402

# 每角色会话超时（秒）：dev/qa/de 3600，ar 1800（派单 §三.7）
ROLE_TIMEOUT = {"dev": 3600, "qa": 3600, "de": 3600, "ar": 1800}
DEFAULT_COOLDOWN_S = 300  # spawn 冷却窗口（覆盖 spawn→claim 的 1 分钟间隙）


class MonitorError(RuntimeError):
    pass


# --------------------------------------------------------------------------- #
# spawn 台账（幂等）
# --------------------------------------------------------------------------- #
def _ledger_path(q: qt.Queue) -> Path:
    return q.state / "spawned.json"


def load_ledger(q: qt.Queue) -> dict:
    p = _ledger_path(q)
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def save_ledger(q: qt.Queue, ledger: dict, cooldown_s: int) -> None:
    now = datetime.now(qt.TZ)
    cutoff = now - timedelta(seconds=max(cooldown_s * 10, 3600))
    pruned = {}
    for k, ts in ledger.items():
        dt = qt.parse_iso(ts)
        if dt and dt >= cutoff:
            pruned[k] = ts
    q.state.mkdir(parents=True, exist_ok=True)
    _ledger_path(q).write_text(json.dumps(pruned, ensure_ascii=False, indent=2), encoding="utf-8")


def _ledger_key(role: str, tid: str, attempt: int) -> str:
    return f"{role}|{tid}|{attempt}"


# --------------------------------------------------------------------------- #
# 起会话
# --------------------------------------------------------------------------- #
def spawn_role(role: str, q: qt.Queue, repo_root: Path, *, json_out: bool) -> dict:
    zbin = os.environ.get("ZCODE_BIN", "").strip()
    if not zbin:
        raise MonitorError("ZCODE_BIN 未设置：拒绝静默降级到 fs_queue（派单 §三.7）")
    prompt = build_prompt(role)
    mode = os.environ.get("FT_ZCODE_ONESHOT_MODE", "guarded").strip() or "guarded"
    timeout_s = int(os.environ.get("FT_QUEUE_ROLE_TIMEOUT_S", ROLE_TIMEOUT.get(role, 3600)))
    argv = ["setsid", "-f", "timeout", str(timeout_s),
            zbin, "--prompt", prompt, "--cwd", str(repo_root),
            "--mode", mode, "--no-browser", "--json"]
    # 会话输出落 _log 便于取证（不阻塞值班员）
    q.log.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(qt.TZ).strftime("%Y%m%dT%H%M%S")
    outpath = q.log / f"spawn-{role}-{stamp}.log"
    with outpath.open("ab") as fo:
        subprocess.Popen(  # setsid -f 自身 fork 后立即返回；不 wait
            argv, stdin=subprocess.DEVNULL, stdout=fo, stderr=fo,
            cwd=str(repo_root), close_fds=True,
        )
    return {"role": role, "argv": argv, "timeout_s": timeout_s, "log": str(outpath),
            "prompt_has_tid": bool(qt.re.search(r"[A-Z]{2,}-[A-Z]{2,}-\d+", prompt))}


# --------------------------------------------------------------------------- #
# 计划（dry-run 可读）
# --------------------------------------------------------------------------- #
def plan_round(q: qt.Queue, ledger: dict, cooldown_s: int, now: datetime,
               no_spawn: bool) -> tuple[list[dict], dict]:
    """返回 (candidates, inbox_by_role)。candidates 已按 order_key 排序。"""
    inbox_by_role: dict[str, list[dict]] = {r: [] for r in qt.ROLES}
    for t in qt.iter_tickets(q.inbox):
        r = t.get("role")
        if r in inbox_by_role:
            inbox_by_role[r].append(t)
    claimed_counts = {r: len(qt.iter_tickets(q.claimed_role(r))) for r in qt.ROLES}

    candidates: list[dict] = []
    if not no_spawn:
        for role in qt.ROLES:
            tickets = qt.ordered(inbox_by_role[role])
            if not tickets:
                continue
            if claimed_counts.get(role, 0) >= qt.ROLE_LIMITS.get(role, 1):
                continue  # 并发已满 → 不 spawn
            best = tickets[0]
            key = _ledger_key(role, best.get("tid", ""), int(best.get("attempt", "1") or 1))
            last = qt.parse_iso(ledger.get(key))
            if last and (now - last).total_seconds() < cooldown_s:
                continue  # 冷却窗口内 → 幂等跳过
            candidates.append({"role": role, "ticket": best, "key": key,
                               "claimed_count": claimed_counts.get(role, 0),
                               "inbox_count": len(tickets)})
    candidates.sort(key=lambda c: qt.order_key(c["ticket"]))
    return candidates, inbox_by_role


# --------------------------------------------------------------------------- #
# 超时回盘
# --------------------------------------------------------------------------- #
def expire_round(q: qt.Queue, now: datetime, dry_run: bool) -> list[dict]:
    out = []
    for role in qt.ROLES:
        for t in qt.iter_tickets(q.claimed_role(role)):
            lease = qt.parse_iso(t.get("lease_until"))
            # K-2（DS-DEV-359 M5）：lease 缺失/坏值不再默认过期——
            # claimant/lease_until 双缺失 → lease_invalid 跳过（防误杀新 claim 单）；
            # claimant 在场但 lease 缺失 → 同样记 lease_invalid（合法 claim 必带 lease_until）。
            if t.get("claimant") in (None, ""):
                if lease is None:
                    qt.log_line(q, "lease_invalid", tid=t.get("tid"), role=role,
                                reason="claimant_missing_and_lease_missing")
                    continue
            elif lease is None:
                qt.log_line(q, "lease_invalid", tid=t.get("tid"), role=role,
                            reason="claimant_present_but_lease_missing")
            if lease is not None and lease >= now:
                continue
            # K-3（DS-DEV-359 M6）：timed_out 流水行单独落——超时判定即留痕
            # （区别于 lease_expired/expire_move 的"已处置"流水），便于复盘
            # 「哪张单在何时被判定超时」。dry-run 同落（判定事实，与是否移动无关）。
            qt.log_line(q, "timed_out", tid=t.get("tid"), role=role,
                        lease_until=str(t.get("lease_until") or ""),
                        now=now.isoformat())
            src = Path(t["_path"])
            cnt = int(t.get("lease_expired_count", "0") or 0) + 1
            rec = {"tid": t.get("tid"), "role": role, "attempt": t.get("attempt"),
                   "count": cnt, "to_bad": cnt >= qt.EXPIRE_LIMIT}
            if dry_run:
                rec["dry_run"] = True
                out.append(rec)
                continue
            fm, body = qt.split_frontmatter(src.read_text(encoding="utf-8"))
            fm["lease_expired_count"] = str(cnt)
            fm.pop("claimant", None)
            fm.pop("lease_until", None)
            fm.pop("claimed_at", None)
            qt.log_line(q, "lease_expired", tid=t.get("tid"), role=role,
                        attempt=t.get("attempt"), count=cnt)
            if cnt >= qt.EXPIRE_LIMIT:
                q.bad.mkdir(parents=True, exist_ok=True)
                dst = q.bad / src.name
                qt.write_ticket(dst, fm, body + f"\n> 连续 {cnt} 次租约过期 → 退 bad，报 PM\n")
                qt.log_line(q, "report_pm", tid=t.get("tid"), reason=f"连续 {cnt} 次租约过期")
            else:
                q.inbox.mkdir(parents=True, exist_ok=True)
                qt.write_ticket(q.inbox / src.name, fm, body)
            src.unlink()
            log_txt = f"bad/{src.name}" if cnt >= qt.EXPIRE_LIMIT else f"inbox/{src.name}"
            qt.log_line(q, "expire_move", tid=t.get("tid"), to=log_txt)
            rec["to"] = log_txt
            out.append(rec)
    return out


# --------------------------------------------------------------------------- #
# 收件 + 机械体检 → pm_inbox / bad
# --------------------------------------------------------------------------- #
def _outbox_dirs(q: qt.Queue) -> list[tuple[str, int, Path]]:
    if not q.outbox.is_dir():
        return []
    res = []
    for d in sorted(q.outbox.iterdir()):
        if not d.is_dir():
            continue
        name = d.name
        if "." not in name:
            continue
        tid, _, att = name.rpartition(".")
        try:
            attempt = int(att)
        except ValueError:
            continue
        res.append((tid, attempt, d))
    return res


def _summary_fields(outbox_dir: Path, tid: str, role: str, attempt: int) -> dict:
    done = outbox_dir / f"DONE_{tid}.md"
    dfm, dbody = qt.split_frontmatter(done.read_text(encoding="utf-8"))
    # 自称结论：交付件里的“结论/结论声明”行，否则回执正文首行
    doc = qt._find_main_doc(outbox_dir, role, tid)
    conclusion = ""
    risk = "未声明"
    if doc is not None:
        text = doc.read_text(encoding="utf-8", errors="replace")
        lines = text.split("\n")
        for i, ln in enumerate(lines):
            s = ln.strip().lstrip(">").lstrip("#").strip()
            if s.startswith("结论") or s.startswith("**结论"):
                nxt = next((x.strip().lstrip(">").strip() for x in lines[i + 1:] if x.strip()), "")
                conclusion = nxt or s
                break
        if not conclusion:
            conclusion = qt._first_nonempty_line(text)
        for ln in lines:
            s = ln.strip().lstrip(">").lstrip("#").strip()
            if s.startswith("风险") or s.startswith("**风险"):
                risk = s
                break
    if not conclusion:
        conclusion = qt._first_nonempty_line(dbody) or "见回执"
    # 改动行数
    patches = sorted(outbox_dir.glob(f"patch-{tid}-*.patch"))
    if patches:
        add, rem = qt._count_patch_lines(patches[0])
        changes = f"+{add}/-{rem}（{patches[0].name}）"
    else:
        changes = "0（无 patch）"
    return {
        "单号": tid,
        "角色": role,
        "自称结论": conclusion,
        "机械检查": "六项全过",
        "改动行数": changes,
        "风险标记": risk,
        "stage": dfm.get("stage"),
        "attempt": attempt,
    }


def route_round(q: qt.Queue, repo_root: Path | None, baseline: str | None,
                dry_run: bool) -> list[dict]:
    out = []
    # 同一单号多个 attempt：只看最大 attempt 的 outbox（避免把旧 attempt 的封印当最新）
    latest: dict[str, tuple[int, Path]] = {}
    for tid, attempt, d in _outbox_dirs(q):
        cur = latest.get(tid)
        if cur is None or attempt > cur[0]:
            latest[tid] = (attempt, d)
    for tid in sorted(latest):
        attempt, d = latest[tid]
        done = d / f"DONE_{tid}.md"
        if not done.exists():
            continue  # 最新 attempt 尚未盖章 → 角色仍在做，跳过（不回退旧 attempt）
        # 幂等：已验收或已退件 → 跳过
        if (q.pm_inbox / f"{tid}.md").exists():
            continue
        if (q.bad / f"{tid}.{attempt}.md").exists():
            continue
        dfm, _ = qt.split_frontmatter(done.read_text(encoding="utf-8"))
        role = dfm.get("role") or qt.role_from_tid(tid)
        stage = dfm.get("stage")

        # C-15（DS-DEV-360）：route 需要校验 patch 但 `repo_root is None` →
        # **不判 failed**（那会把印章已过的正常票误判死、进 bad/ 并退回角色），
        # 改判 `skipped` 并在摘要标注；monitor 进程 exit≠0 告警（见 main()）。
        if repo_root is None and role in qt.PATCH_ROLES:
            rec = {"tid": tid, "role": role, "attempt": attempt,
                   "ok": None, "skipped": True,
                   "failed": [],
                   "note": "未提供 repo-root，patch 未校验（C-15：不误判死）"}
            if dry_run:
                rec["dry_run"] = True
            out.append(rec)
            qt.log_line(q, "route_skipped", tid=tid, role=role, attempt=attempt,
                        reason="repo-root 缺失，patch 未校验")
            continue

        results = qt.check_delivery(q.root, tid, role, attempt, stage,
                                    repo_root=repo_root, baseline=baseline,
                                    require_receipt=True)
        all_ok = all(r["ok"] for r in results)
        rec = {"tid": tid, "role": role, "attempt": attempt, "ok": all_ok,
               "failed": [r["item"] for r in results if not r["ok"]]}
        if dry_run:
            rec["dry_run"] = True
            out.append(rec)
            continue
        # 释放 claimed 槽位：只释放与本 attempt 对应的票（别误删更新的 attempt）
        claimed = [Path(t["_path"]) for t in qt.find_claimed(q, tid)
                   if int(t.get("attempt", "1") or 1) == attempt]
        if all_ok:
            q.pm_inbox.mkdir(parents=True, exist_ok=True)
            summary = _summary_fields(d, tid, role, attempt)
            lines = ["# 待验收摘要 · " + tid, "",
                     f"- 单号：{summary['单号']}",
                     f"- 角色：{summary['角色']}",
                     f"- 自称结论：{summary['自称结论']}",
                     f"- 机械检查：{summary['机械检查']}",
                     f"- 改动行数：{summary['改动行数']}",
                     f"- 风险标记：{summary['风险标记']}",
                     f"- stage：{summary['stage']}（attempt={attempt}）", ""]
            (q.pm_inbox / f"{tid}.md").write_text("\n".join(lines), encoding="utf-8")
            qt.log_line(q, "accepted", tid=tid, role=role, attempt=attempt)
            rec["summary"] = str(q.pm_inbox / f"{tid}.md")
        else:
            q.bad.mkdir(parents=True, exist_ok=True)
            badlines = [f"# 退件 · {tid}（第 {attempt} 次）", "",
                        "> 值班员机械体检不合格："]
            badlines += [f"- ❌ {r['item']}：{r['detail']}" for r in results if not r["ok"]]
            (q.bad / f"{tid}.{attempt}.md").write_text("\n".join(badlines) + "\n", encoding="utf-8")
            qt.log_line(q, "rejected", tid=tid, role=role, attempt=attempt,
                        failed=rec["failed"])
            qt.log_line(q, "report_pm", tid=tid, reason="这单没交齐：" + "、".join(rec["failed"]))
            rec["bad"] = str(q.bad / f"{tid}.{attempt}.md")
        for c in claimed:
            c.unlink()
        out.append(rec)
    return out


# --------------------------------------------------------------------------- #
# 一轮
# --------------------------------------------------------------------------- #
def run_round(queue_root: Path, *, spawn: bool = True, dry_run: bool = False,
              repo_root: Path | None = None, baseline: str | None = None,
              cooldown_s: int = DEFAULT_COOLDOWN_S) -> dict:
    q = qt.Queue(queue_root)
    now = datetime.now(qt.TZ)
    ledger = load_ledger(q)
    candidates, inbox_by_role = plan_round(q, ledger, cooldown_s, now, no_spawn=not spawn)

    spawned: list[dict] = []
    would_spawn: list[dict] = []
    if spawn:
        for c in candidates:
            if dry_run:
                would_spawn.append({"role": c["role"], "tid": c["ticket"].get("tid"),
                                    "attempt": c["ticket"].get("attempt")})
                continue
            info = spawn_role(c["role"], q, repo_root or qt.REPO_ROOT, json_out=False)
            ledger[c["key"]] = qt.now_iso()
            qt.log_line(q, "spawn", role=c["role"], tid=c["ticket"].get("tid"),
                        attempt=c["ticket"].get("attempt"), timeout_s=info["timeout_s"],
                        argv=info["argv"])
            spawned.append({"role": c["role"], "tid": c["ticket"].get("tid"),
                            "attempt": c["ticket"].get("attempt"), "argv": info["argv"]})
            # 防饿死：本角色本轮被跳过（未选中）的其它票 starved+1
            for t in inbox_by_role[c["role"]]:
                if t.get("tid") == c["ticket"].get("tid") and t.get("_path") == c["ticket"].get("_path"):
                    continue
                fm, body = qt.split_frontmatter(Path(t["_path"]).read_text(encoding="utf-8"))
                fm["starved"] = str(int(fm.get("starved", "0") or 0) + 1)
                qt.write_ticket(Path(t["_path"]), fm, body)

    if not dry_run and spawn:
        save_ledger(q, ledger, cooldown_s)

    expired = expire_round(q, now, dry_run) if q.claimed.is_dir() else []
    routed = route_round(q, repo_root, baseline, dry_run) if q.outbox.is_dir() else []

    pm_pending = len(qt.iter_tickets(q.pm_inbox)) if q.pm_inbox.is_dir() else 0
    role_ready = {r: len(ordered_list) for r, ordered_list in
                  ((r, inbox_by_role[r]) for r in qt.ROLES) if ordered_list}
    reminder_pm = f"PM 有 {pm_pending} 件待验收"
    reminder_roles = [f"role={r} 有 {n} 张票可领" for r, n in role_ready.items()]

    return {
        "dry_run": dry_run,
        "spawn": spawn,
        "queue_root": str(q.root),
        "spawned": spawned,
        "would_spawn": would_spawn,
        "expired": expired,
        "routed": routed,
        "pm_pending": pm_pending,
        "reminders": [reminder_pm] + reminder_roles,
    }


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="自流转 · 值班员（DS-DEV-358 T2）")
    p.add_argument("--queue-root", default=str(qt.DEFAULT_QUEUE_ROOT))
    p.add_argument("--repo-root", default=None)
    p.add_argument("--baseline", default=None)
    p.add_argument("--no-spawn", action="store_true", help="只做超时/收件/体检，不起会话")
    p.add_argument("--dry-run", action="store_true", help="只算不写")
    p.add_argument("--json", action="store_true")
    p.add_argument("--spawn-cooldown-s", type=int, default=DEFAULT_COOLDOWN_S)
    args = p.parse_args(argv)

    repo_root = Path(args.repo_root) if args.repo_root else None
    try:
        summary = run_round(
            Path(args.queue_root), spawn=not args.no_spawn, dry_run=args.dry_run,
            repo_root=repo_root, baseline=args.baseline, cooldown_s=args.spawn_cooldown_s,
        )
    except MonitorError as e:
        print(f"[queue_monitor] 失败：{e}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(summary, ensure_ascii=False))
        return 0
    tag = "DRY-RUN" if summary["dry_run"] else "RUN"
    print(f"[queue_monitor] {tag} queue_root={summary['queue_root']}")
    print(f"  待办起会话(spawn): {len(summary['spawned'])} 起 / 计划 {len(summary['would_spawn'])}")
    for s in summary["spawned"]:
        print(f"    + {s['role']} {s['tid']} argv={' '.join(s['argv'][:4])} …")
    for s in summary["would_spawn"]:
        print(f"    ·(计划) {s['role']} {s['tid']} attempt={s['attempt']}")
    print(f"  超时回盘(expire): {len(summary['expired'])}")
    for e in summary["expired"]:
        print(f"    - {e['tid']} 第 {e['count']} 次 → {e.get('to', 'bad/')}")
    print(f"  收件体检(route): {len(summary['routed'])}")
    skipped_no_repo = []
    for r in summary["routed"]:
        if r.get("skipped"):
            skipped_no_repo.append(r["tid"])
            print(f"    - {r['tid']} ⏭ 跳过（{r.get('note')}）")
        else:
            print(f"    - {r['tid']} {'合格' if r['ok'] else '不合格'} {r.get('failed', [])}")
    for line in summary["reminders"]:
        print(f"  提醒：{line}")
    # C-15：有票因缺 repo-root 被跳过 → 进程 exit≠0 告警（cron 可感知）
    if skipped_no_repo:
        print(f"⛔ 告警：{len(skipped_no_repo)} 张票因未提供 --repo-root 跳过 patch 校验："
              f"{'、'.join(skipped_no_repo)}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())