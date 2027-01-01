#!/usr/bin/env python3
"""scripts/live_status.py —— 执行过程可见性：实时状态板生成器（只读聚合）。

回答用户一个问题：每个角色现在正在干什么、做到哪了、还剩多少。
数据源（全部只读，绝不写流转状态、不碰在飞单）：
  · 常驻会话 orchestrator/v1/state/resident/<role>.json（sid/pid/唤醒次数/模型）
    + 心跳 orchestrator/v1/state/codebuddy_oneshot/<sid>.heartbeat
  · 在手票 _queue/claimed/<role>/*.md（单号/阶段/租约）+ 对应 outbox 产出活动
    （文件数/最新产出/段封章回执/DONE）→ 阶段推断（标注为推断）
  · 角色自报 _queue/_log/progress-*.jsonl（progress.py 写入，标注为自报）
  · 待办：_queue/inbox、pm_inbox 顶层、tasks/pm-review|test-review、role_inbox/*
  · 最近事件 _queue/_log/<今天>.jsonl 尾部
输出（原子写，cron 每分钟刷新）：
  虚拟团队/流转/_queue/LIVE.md   —— WorkBuddy 里直接打开看
  虚拟团队/流转/_queue/LIVE.json —— 工作台 /api/live
  虚拟团队/流转/_queue/LIVE.html —— 工作台 /live（30 秒自动刷新）
用法：.venv/bin/python scripts/live_status.py [--print] [--json]
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import roles_registry as rr  # noqa: E402

REPO = rr.REPO
Q = REPO / "虚拟团队" / "流转" / "_queue"
TZ = ZoneInfo("Asia/Shanghai")


def now() -> datetime:
    return datetime.now(TZ)


def parse_iso(s):
    try:
        return datetime.fromisoformat(str(s))
    except Exception:
        return None


def ago(dt: datetime | None, ref: datetime) -> str:
    if dt is None:
        return "—"
    sec = int((ref - dt).total_seconds())
    if sec < 0:
        return f"还有{-sec // 60}分钟" if -sec >= 60 else f"还有{-sec}秒"
    if sec < 90:
        return f"{sec}秒前"
    if sec < 5400:
        return f"{sec // 60}分钟前"
    return f"{sec / 3600:.1f}小时前"


def pid_alive(pid) -> bool:
    try:
        os.kill(int(pid), 0)
        return True
    except Exception:
        return False


def frontmatter(path: Path) -> dict:
    out = {}
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return out
    m = re.match(r"^---\n(.*?)\n---", text, re.S)
    if m:
        for ln in m.group(1).splitlines():
            if ":" in ln:
                k, v = ln.split(":", 1)
                out[k.strip()] = v.strip()
    return out


def tail_jsonl(path: Path, n: int, max_bytes: int = 262144) -> list[dict]:
    if not path.exists():
        return []
    try:
        with path.open("rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - max_bytes))
            raw = f.read().decode("utf-8", errors="replace")
    except Exception:
        return []
    recs = []
    for ln in raw.splitlines()[-n * 2:]:
        ln = ln.strip()
        if not ln.startswith("{"):
            continue
        try:
            recs.append(json.loads(ln))
        except Exception:
            pass
    return recs[-n:]


def progress_latest(ref: datetime) -> tuple[dict, dict, list]:
    """返回 (按role最新, 按tid最新, 最近10条)。读今天+昨天，防跨零点断档。"""
    recs = []
    for d in (ref - timedelta(days=1), ref):
        recs += tail_jsonl(Q / "_log" / f"progress-{d:%Y-%m-%d}.jsonl", 200)
    recs.sort(key=lambda r: r.get("ts", ""))
    by_role, by_tid = {}, {}
    for r in recs:
        if r.get("role"):
            by_role[r["role"]] = r
        if r.get("tid"):
            by_tid[r["tid"]] = r
    return by_role, by_tid, recs[-10:]


def outbox_activity(tid: str, attempt: str, ref: datetime) -> dict:
    d = Q / "outbox" / f"{tid}.{attempt}"
    info = {"dir": str(d.relative_to(REPO)), "exists": d.is_dir(), "files": 0,
            "latest": [], "done": False, "segments": []}
    if not d.is_dir():
        return info
    files = []
    for p in d.rglob("*"):
        if p.is_file():
            files.append(p)
            if p.name == "DONE" or p.name.startswith("DONE"):
                info["done"] = True
            if "segment" in p.name.lower() or "段回执" in p.name:
                info["segments"].append(p.name)
    files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    info["files"] = len(files)
    for p in files[:5]:
        mt = datetime.fromtimestamp(p.stat().st_mtime, TZ)
        info["latest"].append({"name": str(p.relative_to(d)),
                                "mtime": mt.isoformat(timespec="seconds"),
                                "ago": ago(mt, ref)})
    return info


def collect(ref: datetime | None = None) -> dict:
    ref = ref or now()
    reg = rr.load_registry()
    prog_role, prog_tid, prog_recent = progress_latest(ref)

    # 在手票
    claimed = []
    for role_dir in sorted((Q / "claimed").glob("*")) if (Q / "claimed").is_dir() else []:
        if not role_dir.is_dir():
            continue
        for ticket in sorted(role_dir.glob("*.md")):
            fm = frontmatter(ticket)
            tid, attempt = fm.get("tid", ticket.stem), fm.get("attempt", "1")
            act = outbox_activity(tid, attempt, ref)
            claimed_at, lease = parse_iso(fm.get("claimed_at")), parse_iso(fm.get("lease_until"))
            latest_mt = parse_iso(act["latest"][0]["mtime"]) if act["latest"] else None
            if act["done"]:
                phase = "已交付（DONE 落盘，待受理/粗评）"
            elif latest_mt and (ref - latest_mt).total_seconds() < 600:
                phase = f"执行中（{ago(latest_mt, ref)}有新产出）"
            elif latest_mt:
                phase = f"执行中（已 {ago(latest_mt, ref).replace('前', '')}无新产出，留意卡住）"
            else:
                phase = "已领票，尚无产出落盘"
            claimed.append({
                "tid": tid, "role": fm.get("role", role_dir.name),
                "stage": fm.get("stage", ""), "attempt": attempt,
                "pointer": fm.get("pointer", ""), "claimant": fm.get("claimant", ""),
                "claimed_at": fm.get("claimed_at"), "elapsed": ago(claimed_at, ref).replace("前", ""),
                "lease_until": fm.get("lease_until"), "lease_left": ago(lease, ref),
                "phase_inferred": phase, "outbox": act,
                "self_report": prog_tid.get(tid)})

    # 角色面板
    roles = []
    for r in reg["roles"]:
        code = r["code"]
        state = {}
        sp = REPO / "orchestrator" / "v1" / "state" / "resident" / f"{code}.json"
        if sp.exists():
            try:
                state = json.loads(sp.read_text(encoding="utf-8"))
            except Exception:
                state = {}
        sid = state.get("session_id", "")
        hb_age = None
        hb = REPO / "orchestrator" / "v1" / "state" / "codebuddy_oneshot" / f"{sid}.heartbeat"
        if sid and hb.exists():
            try:
                hb_dt = datetime.fromtimestamp(float(hb.read_text().strip()), TZ)
                hb_age = ago(hb_dt, ref)
            except Exception:
                pass
        my_tickets = [c for c in claimed if c["role"] == code]
        inbox_dir = REPO / "orchestrator" / "v1" / "state" / "role_inbox" / code
        pending = sorted(p.name for p in inbox_dir.glob("*") if p.is_file()) if inbox_dir.is_dir() else []
        if my_tickets:
            doing = "、".join(f"{c['tid']}（{c['phase_inferred']}）" for c in my_tickets)
        elif pending:
            doing = f"待处理指针 {len(pending)} 件：{'、'.join(pending[:3])}"
        elif state and pid_alive(state.get("pid")):
            doing = "执行中（进程在跑，无在手单记录）"
        elif state:
            doing = "待命（会话常驻、进程不在跑，有待办自动唤醒）"
        else:
            doing = "无常驻状态记录"
        roles.append({
            "code": code, "name_cn": r["name_cn"], "kind": r["kind"],
            "session_id": sid or None, "pid": state.get("pid"),
            "pid_alive": pid_alive(state.get("pid")) if state.get("pid") else False,
            "wake_count": state.get("wake_count"), "last_wake_at": state.get("last_wake_at"),
            "last_wake_ago": ago(parse_iso(state.get("last_wake_at")), ref),
            "model": state.get("model"), "heartbeat_ago": hb_age,
            "doing": doing, "pending_pointers": pending,
            "self_report": prog_role.get(code)})

    def names(d: Path, pattern="*"):
        return sorted(p.name for p in d.glob(pattern) if p.is_file()) if d.is_dir() else []

    waiting = {
        "inbox_tickets": names(Q / "inbox", "*.md"),
        "pm_inbox_top": names(Q / "pm_inbox"),
        "pm_review_cards": names(REPO / "orchestrator" / "v1" / "tasks" / "pm-review", "*.json"),
        "test_review_cards": names(REPO / "orchestrator" / "v1" / "tasks" / "test-review", "*.json"),
    }
    events = tail_jsonl(Q / "_log" / f"{ref:%Y-%m-%d}.jsonl", 15)
    status_md = Q / "STATUS.md"
    return {"generated_at": ref.isoformat(timespec="seconds"),
            "roles": roles, "claimed": claimed, "waiting": waiting,
            "progress_recent": prog_recent, "events_recent": events,
            "status_md_mtime": (datetime.fromtimestamp(status_md.stat().st_mtime, TZ)
                                .isoformat(timespec="seconds") if status_md.exists() else None)}


def render_md(s: dict) -> str:
    L = [f"# 实时状态板 · 谁正在干什么（{s['generated_at'][:19].replace('T', ' ')}）",
         "",
         "> 每分钟自动刷新（`scripts/live_status.py` 只读聚合，勿手改）。"
         "「自报」=角色用 progress.py 主动报的阶段；「推断」=按 outbox 产出文件活动推的，"
         "两者对不上时以自报+最新产出为准。待办盘细节看同目录 `STATUS.md`。",
         "", "## 角色面板（7 角色）", "",
         "| 角色 | 常驻会话 | 最近唤醒 | 心跳 | 正在干什么 | 自报阶段 |",
         "|---|---|---|---|---|---|"]
    for r in s["roles"]:
        sess = ("🟢 执行中" if r["pid_alive"] else "⚪ 待命") + \
               (f"（唤醒{r['wake_count']}次）" if r["wake_count"] is not None else "")
        sr = r["self_report"]
        sr_txt = f"{sr['ts'][11:16]} {sr.get('tid') or ''} {sr['phase']}" + \
                 (f" {sr['pct']:g}%" if sr.get("pct") is not None else "") if sr else "—（未自报）"
        L.append(f"| {r['name_cn']}({r['code']}) | {sess} | {r['last_wake_ago']} | "
                 f"{r['heartbeat_ago'] or '—'} | {r['doing']} | {sr_txt} |")
    L += ["", f"## 在飞单（{len(s['claimed'])} 张）", ""]
    if not s["claimed"]:
        L.append("无在手单。")
    for c in s["claimed"]:
        L.append(f"### {c['tid']} · {c['role']} · 第{c['attempt']}次 · 已耗时 {c['elapsed']} · 租约{c['lease_left']}")
        L.append(f"- 阶段（推断）：{c['phase_inferred']}")
        sr = c["self_report"]
        L.append(f"- 阶段（自报）：{sr['ts'][11:19] + ' ' + sr['phase'] if sr else '—（角色未自报）'}")
        L.append(f"- 派单指针：`{c['pointer']}`")
        ob = c["outbox"]
        L.append(f"- 产出目录 `{ob['dir']}`：{ob['files']} 个文件"
                 + (f"，段封章回执 {len(ob['segments'])} 份" if ob["segments"] else "")
                 + ("，DONE 已落盘" if ob["done"] else "，DONE 未落盘"))
        for f in ob["latest"]:
            L.append(f"  - {f['ago']} `{f['name']}`")
        L.append("")
    w = s["waiting"]
    L += ["## 待处理（还没被领/没被受理）", "",
          f"- inbox 待领票 {len(w['inbox_tickets'])} 张：{'、'.join(w['inbox_tickets']) or '无'}",
          f"- pm_inbox 待受理 {len(w['pm_inbox_top'])} 件：{'、'.join(w['pm_inbox_top'][:8]) or '无'}",
          f"- PM 粗评卡 {len(w['pm_review_cards'])} 张：{'、'.join(w['pm_review_cards']) or '无'}",
          f"- 结案评审卡 {len(w['test_review_cards'])} 张：{'、'.join(w['test_review_cards']) or '无'}",
          "", "## 最近自报", ""]
    L += [f"- `{r['ts'][11:19]}` {r.get('name_cn', r['role'])} {r.get('tid') or ''}：{r['phase']}"
          for r in reversed(s["progress_recent"])] or ["- 暂无（角色跑 progress.py 后出现在这里）"]
    L += ["", "## 最近流转事件", ""]
    for e in reversed(s["events_recent"]):
        bits = " ".join(f"{k}={e[k]}" for k in ("tid", "role", "stage", "reason")
                        if e.get(k) not in (None, ""))
        L.append(f"- `{str(e.get('ts', ''))[11:19]}` **{e.get('kind', '?')}** {bits}")
    L.append("")
    return "\n".join(L)


def render_html(s: dict) -> str:
    rows = ""
    for r in s["roles"]:
        sr = r["self_report"]
        sr_txt = html.escape(f"{sr['ts'][11:16]} {sr.get('tid') or ''} {sr['phase']}") if sr else "—"
        dot = "🟢执行中" if r["pid_alive"] else "⚪待命"
        rows += (f"<tr><td>{html.escape(r['name_cn'])}({r['code']})</td><td>{dot}</td>"
                 f"<td>{html.escape(r['last_wake_ago'])}</td><td>{html.escape(r['heartbeat_ago'] or '—')}</td>"
                 f"<td>{html.escape(r['doing'])}</td><td>{sr_txt}</td></tr>")
    cards = ""
    for c in s["claimed"]:
        latest = "".join(f"<li>{html.escape(f['ago'])} <code>{html.escape(f['name'])}</code></li>"
                         for f in c["outbox"]["latest"])
        sr = c["self_report"]
        cards += (f"<div class=card><h3>{html.escape(c['tid'])} · {html.escape(c['role'])} · "
                  f"已耗时 {html.escape(c['elapsed'])} · 租约{html.escape(c['lease_left'])}</h3>"
                  f"<p>阶段（推断）：{html.escape(c['phase_inferred'])}<br>"
                  f"阶段（自报）：{html.escape(sr['phase']) if sr else '—（未自报）'}<br>"
                  f"产出 {c['outbox']['files']} 个文件，{'DONE 已落盘' if c['outbox']['done'] else 'DONE 未落盘'}</p>"
                  f"<ul>{latest}</ul></div>")
    return f"""<!DOCTYPE html><html lang=zh><head><meta charset=utf-8>
<meta http-equiv=refresh content=30><title>实时状态板 · 谁正在干什么</title>
<style>body{{font-family:system-ui,sans-serif;margin:24px;line-height:1.5}}
table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #ccc;padding:6px 8px;text-align:left}}
.card{{border:1px solid #ccc;border-radius:8px;padding:12px;margin:12px 0}}</style></head>
<body><h1>实时状态板 · 谁正在干什么</h1>
<p>生成于 {html.escape(s['generated_at'][:19].replace('T', ' '))}，每分钟刷新、本页 30 秒自动重载。
自报=角色主动报的阶段；推断=按产出文件活动推的。</p>
<table><tr><th>角色</th><th>常驻</th><th>最近唤醒</th><th>心跳</th><th>正在干什么</th><th>自报阶段</th></tr>{rows}</table>
<h2>在飞单（{len(s['claimed'])} 张）</h2>{cards or '<p>无在手单。</p>'}
<p><a href=/mirror>只读镜像/对账</a> · <a href=/>工作台看板</a></p></body></html>"""


def atomic_write(path: Path, text: str) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="实时状态板生成（只读聚合 → LIVE.md/json/html）")
    p.add_argument("--print", action="store_true", dest="print_md")
    p.add_argument("--json", action="store_true")
    p.add_argument("--no-write", action="store_true")
    args = p.parse_args(argv)
    s = collect()
    if not args.no_write:
        Q.mkdir(parents=True, exist_ok=True)
        atomic_write(Q / "LIVE.md", render_md(s))
        atomic_write(Q / "LIVE.json", json.dumps(s, ensure_ascii=False, indent=1))
        atomic_write(Q / "LIVE.html", render_html(s))
    if args.json:
        print(json.dumps(s, ensure_ascii=False))
    elif args.print_md:
        print(render_md(s))
    else:
        print(f"[live] {s['generated_at']} 角色{len(s['roles'])} 在飞{len(s['claimed'])} "
              f"→ 虚拟团队/流转/_queue/LIVE.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
