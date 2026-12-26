#!/usr/bin/env python3
"""scripts/task_progress.py —— 自流转「过程可见」只读聚合视图（DS-DEV-363）

只读工具：不写任何状态文件、不改票盘、不触发唤醒、不写库、不联网。
  T1 单号视图：卡片 / 索引行 / hold / 票盘 / 回执
  T2 执行活跃度：隔离工作区 diff 与最近改动 + worker 日志 + 该单最近相关文件
  T3 停滞与风险提示：只提示，不阻断
  T4 CLI：<单号> | --all | --json | --repo-root | --stale-min N
退出码：0 正常（含「未找到」与有警告）；2 参数/环境错误。
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_REPO = Path(__file__).resolve().parent.parent
DEFAULT_STALE_MIN = 10
EXCLUDED_DIRS = {".git", "__pycache__", ".pytest_cache", ".pytest_tmp"}
STATUSES = {"已派发", "执行中", "待复核", "复核通过", "结案", "暂缓"}
INFLIGHT_STATUSES = {"已派发", "执行中", "待复核", "复核通过"}
LOCAL_ROLE_TIMEOUT = {"dev": 3600, "qa": 3600, "de": 3600, "ar": 1800}
TID_RE = re.compile(r"\b(?:DS|SL)-(?:DEV|QA|DE|AR|SYS)-\d+\b")


# ---------------------------------------------------------------- 基础工具

def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def parse_iso(s: str | None) -> datetime | None:
    if not s:
        return None
    s = str(s).strip()
    for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S"):
        try:
            dt = datetime.strptime(s, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        except ValueError:
            continue
    try:
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


def fmt_ts(ts: float | None) -> str:
    if ts is None:
        return "-"
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")


def _git(wt: Path, *args: str, timeout: int = 30) -> str:
    try:
        p = subprocess.run(["git", "-C", str(wt), *args], capture_output=True,
                           text=True, timeout=timeout)
        return p.stdout
    except Exception:
        return ""


def load_timeouts() -> tuple[dict[str, int], str]:
    """ROLE_TIMEOUT 优先取自 queue_monitor，导入失败用本地常量并标明来源。"""
    try:
        here = str(Path(__file__).resolve().parent)
        if here not in sys.path:
            sys.path.insert(0, here)
        import queue_monitor  # noqa: E402
        return dict(queue_monitor.ROLE_TIMEOUT), "queue_monitor.ROLE_TIMEOUT"
    except Exception:
        return dict(LOCAL_ROLE_TIMEOUT), "local-fallback"


def parse_frontmatter(text: str) -> dict[str, str]:
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end < 0:
        return {}
    fm: dict[str, str] = {}
    for ln in text[3:end].splitlines():
        if ":" in ln:
            k, v = ln.split(":", 1)
            fm[k.strip()] = v.strip()
    return fm


# ---------------------------------------------------------------- T1 单号视图

def find_cards(repo: Path, tid: str) -> list[dict]:
    res = []
    base = repo / "orchestrator/v1/tasks"
    if not base.is_dir():
        return res
    for sub in sorted(base.iterdir()):
        if not sub.is_dir():
            continue
        p = sub / f"{tid}.json"
        if not p.is_file():
            continue
        card = None
        try:
            card = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            card = None
        res.append({"dir": sub.name, "path": str(p), "mtime": p.stat().st_mtime,
                    "card": card})
    return res


def index_row(repo: Path, tid: str) -> dict | None:
    path = repo / "虚拟团队/流转/00-任务闭环索引.md"
    if not path.is_file():
        return None
    pat = re.compile(re.escape(tid) + r"(?!\d)")
    for ln in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not ln.startswith("|") or not pat.search(ln):
            continue
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        status = None
        for c in cells:
            s = c.strip("*").strip()
            if s in STATUSES:
                status = s
                break
        note = cells[-1] if cells else ""
        return {"status": status, "note_tail": note[-120:], "raw": ln}
    return None


def find_hold(repo: Path, tid: str) -> dict | None:
    p = repo / "orchestrator/v1/state/hold" / f"{tid}.md"
    if not p.is_file():
        return None
    lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    typ = None
    for ln in lines:
        m = re.search(r"类型[:：]\s*([A-Za-z_]+)", ln)
        if m:
            typ = m.group(1)
            break
    reason = ""
    in_reason = False
    for ln in lines:
        if ln.strip().startswith("## 原因"):
            in_reason = True
            continue
        if in_reason:
            s = ln.strip().lstrip("-").strip()
            if s:
                reason = s
                break
    if not reason:
        for ln in lines:
            s = ln.strip()
            if s and not s.startswith("#") and not s.startswith("- 时间") and not s.startswith("- 处置"):
                reason = s
                break
    return {"path": str(p), "type": typ, "reason_first_line": reason,
            "mtime": p.stat().st_mtime}


def scan_tickets(repo: Path, tid: str) -> list[dict]:
    q = repo / "虚拟团队/流转/_queue"
    res: list[dict] = []

    def add_ticket(area: str, p: Path) -> None:
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except Exception:
            text = ""
        fm = parse_frontmatter(text)
        lease = fm.get("lease_until") or ""
        lu = parse_iso(lease)
        rem = None
        st = "no_lease"
        if lu is not None:
            rem = int((lu - now_utc()).total_seconds())
            st = "EXPIRED" if rem < 0 else "active"
        res.append({
            "area": area, "path": str(p), "attempt": fm.get("attempt", "?"),
            "stage": fm.get("stage", "?"), "claimant": fm.get("claimant", ""),
            "claimed_at": fm.get("claimed_at", ""), "lease_until": lease,
            "lease_status": st, "lease_remaining_s": rem,
            "mtime": p.stat().st_mtime,
        })

    if (q / "inbox").is_dir():
        for p in sorted((q / "inbox").glob(f"{tid}.*")):
            add_ticket("inbox", p)
    if (q / "claimed").is_dir():
        for r in sorted((q / "claimed").iterdir()):
            if r.is_dir():
                for p in sorted(r.glob(f"{tid}.*")):
                    add_ticket(f"claimed/{r.name}", p)
    if (q / "bad").is_dir():
        for p in sorted((q / "bad").glob(f"{tid}.*")):
            add_ticket("bad", p)
    if (q / "pm_inbox").is_dir():
        for p in sorted((q / "pm_inbox").glob(f"{tid}.*")):
            add_ticket("pm_inbox", p)
    if (q / "outbox").is_dir():
        for d in sorted((q / "outbox").glob(f"{tid}.*")):
            if d.is_dir():
                res.append({
                    "area": "outbox", "path": str(d),
                    "files": sorted(x.name for x in d.iterdir()),
                    "mtime": d.stat().st_mtime,
                })
    return res


def log_records(repo: Path, tid: str, limit: int = 5) -> list[dict]:
    d = repo / "虚拟团队/流转/_queue/_log"
    out: list[dict] = []
    if not d.is_dir():
        return out
    for p in sorted(d.glob("*.jsonl")):
        try:
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        except Exception:
            continue
        for ln in lines:
            try:
                rec = json.loads(ln)
            except Exception:
                continue
            if rec.get("tid") == tid:
                out.append({"file": p.name, **rec})
    return out[-limit:]


def receipts_info(repo: Path, tid: str) -> dict:
    info = {"sessions": [], "receipts": [], "outbox": []}
    sd = repo / "orchestrator/v1/sessions"
    if sd.is_dir():
        for r in sorted(sd.iterdir()):
            if not r.is_dir():
                continue
            for name in (f"PENDING_{tid}.md", f"DONE_{tid}.md"):
                p = r / name
                if p.is_file():
                    info["sessions"].append({"role": r.name, "path": str(p),
                                             "mtime": p.stat().st_mtime})
    rd = repo / "orchestrator/v1/state/receipts"
    if rd.is_dir():
        for p in sorted(rd.glob(f"DONE_{tid}*")):
            if p.is_file():
                info["receipts"].append({"path": str(p), "mtime": p.stat().st_mtime})
    od = repo / "虚拟团队/流转/_queue/outbox"
    if od.is_dir():
        for d in sorted(od.glob(f"{tid}.*")):
            if d.is_dir():
                info["outbox"].append({"path": str(d),
                                       "files": sorted(x.name for x in d.iterdir())})
    return info


# ---------------------------------------------------------------- T2 执行活跃度

def list_worktrees(repo: Path) -> list[Path]:
    paths: list[Path] = []
    for ln in _git(repo, "worktree", "list", "--porcelain").splitlines():
        if ln.startswith("worktree "):
            p = Path(ln[len("worktree "):].strip())
            if p not in paths:
                paths.append(p)
    droot = repo / "data"
    if droot.is_dir():
        try:
            for d in sorted(droot.glob("*-wt")):
                if d.is_dir() and d not in paths:
                    paths.append(d)
        except Exception:
            pass
    return paths


def worktree_activity(wt: Path, limit: int = 5) -> dict:
    diff = _git(wt, "diff", "--stat").strip().splitlines()
    diff_summary = diff[-1] if diff else "(无未提交差异)"
    rels: list[str] = []
    for ln in _git(wt, "status", "--porcelain").splitlines():
        if not ln.strip():
            continue
        rel = ln[3:].strip()
        if " -> " in rel:
            rel = rel.split(" -> ", 1)[1]
        rels.append(rel.strip('"'))
    entries = []
    for rel in rels[:300]:
        parts = Path(rel).parts
        if any(x in EXCLUDED_DIRS for x in parts):
            continue
        try:
            p = wt / rel
            if p.is_file():
                entries.append({"path": rel, "mtime": p.stat().st_mtime})
        except Exception:
            continue
    entries.sort(key=lambda e: e["mtime"], reverse=True)
    head = _git(wt, "rev-parse", "--short", "HEAD").strip()
    last = entries[0]["mtime"] if entries else None
    if last is None:
        ts = _git(wt, "log", "-1", "--format=%ct").strip()
        last = float(ts) if ts.isdigit() else None
    return {"diff_stat": diff_summary, "changed": len(rels),
            "recent_files": entries[:limit], "last_activity": last, "head": head}


def is_related(wt: Path, tid: str, act: dict) -> bool:
    if any(tid in f["path"] for f in act.get("recent_files", [])):
        return True
    flow = wt / "虚拟团队/流转"
    outdir = flow / "_queue/outbox"
    if outdir.is_dir():
        try:
            if any(p.name.startswith(tid + ".") for p in outdir.iterdir()):
                return True
        except Exception:
            pass
    if flow.is_dir():
        try:
            if any(flow.glob(f"派单-{tid}*")):
                return True
        except Exception:
            pass
    return False


def worker_logs(repo: Path) -> list[dict]:
    d = repo / "虚拟团队/流转/_queue/_log"
    res: dict[str, dict] = {}
    if not d.is_dir():
        return []
    for p in sorted(d.glob("poll-*.log")):
        m = re.match(r"poll-([a-z]+)-", p.name)
        role = m.group(1) if m else "?"
        try:
            st = p.stat()
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        except Exception:
            continue
        readable = [ln for ln in lines if ln.strip()
                    and not ln.startswith("(node:")
                    and not ln.startswith("(Use `node")]
        prev = res.get(role)
        if prev is None or st.st_mtime > prev["mtime"]:
            res[role] = {"role": role, "path": str(p), "size": st.st_size,
                         "mtime": st.st_mtime, "last_lines": readable[-3:]}
    return [res[k] for k in sorted(res)]


def related_recent_files(repo: Path, tid: str, minutes: int = 60, limit: int = 3) -> list[dict]:
    cut = now_utc().timestamp() - minutes * 60
    cands: list[Path] = []
    flow = repo / "虚拟团队/流转"
    if flow.is_dir():
        cands += sorted(flow.glob(f"派单-{tid}*"))
    od = flow / "_queue/outbox"
    if od.is_dir():
        for d in sorted(od.glob(f"{tid}.*")):
            if d.is_dir():
                cands += sorted(d.iterdir())
    base = repo / "orchestrator/v1/tasks"
    if base.is_dir():
        for sub in sorted(base.iterdir()):
            if sub.is_dir():
                cands.append(sub / f"{tid}.json")
    sd = repo / "orchestrator/v1/sessions"
    if sd.is_dir():
        for r in sorted(sd.iterdir()):
            if r.is_dir():
                cands += [r / f"PENDING_{tid}.md", r / f"DONE_{tid}.md"]
    rd = repo / "orchestrator/v1/state/receipts"
    if rd.is_dir():
        cands += sorted(rd.glob(f"DONE_{tid}*"))
    cands.append(repo / "虚拟团队/05-台账.md")
    cands.append(repo / "orchestrator/v1/state/hold" / f"{tid}.md")
    out = []
    seen = set()
    for p in cands:
        try:
            if not p.is_file():
                continue
            rp = str(p.resolve())
            if rp in seen:
                continue
            seen.add(rp)
            st = p.stat()
            if st.st_mtime >= cut:
                out.append({"path": str(p), "mtime": st.st_mtime})
        except Exception:
            continue
    out.sort(key=lambda e: e["mtime"], reverse=True)
    return out[:limit]


# ---------------------------------------------------------------- T3 停滞/风险

def t3_warnings(repo: Path, tid: str, t1: dict, t2: dict, stale_min: int,
                timeouts: dict[str, int]) -> list[dict]:
    warns: list[dict] = []
    now = now_utc()
    tickets = t1.get("tickets", [])
    cards = t1.get("cards", [])
    if not cards and not tickets and not t1.get("hold") and not t1.get("index"):
        warns.append({"kind": "not_found", "level": "info",
                      "detail": f"未找到 {tid}：无卡片、无票、无 hold、无索引行"})
    for t in tickets:
        if t.get("area") == "inbox":
            if now.timestamp() - t["mtime"] > stale_min * 60:
                warns.append({"kind": "inbox_stale", "level": "warn",
                              "detail": f"{Path(t['path']).name} 在 inbox 超过 {stale_min} 分钟未领"})
    claimed = [t for t in tickets if t.get("area", "").startswith("claimed/")]
    for t in claimed:
        role = t["area"].split("/", 1)[1]
        if t.get("lease_status") == "EXPIRED":
            warns.append({"kind": "lease_expired", "level": "warn",
                          "detail": f"租约已过期（lease_until={t.get('lease_until')}，attempt={t.get('attempt')}）"})
        ca = parse_iso(t.get("claimed_at"))
        to = timeouts.get(role, 3600)
        if ca is not None and (now - ca).total_seconds() > to:
            warns.append({"kind": "claim_timeout", "level": "warn",
                          "detail": f"claim 起 {(now - ca).total_seconds() / 60:.0f} 分钟 > ROLE_TIMEOUT {to}s（role={role}）"})
        related = [w for w in t2.get("worktrees", []) if w.get("related")]
        others = [w for w in related if Path(w["path"]) != repo]
        pool = others or related
        acts = [w["last_activity"] for w in pool if w.get("last_activity")]
        if acts:
            la = max(acts)
            if now.timestamp() - la > stale_min * 60:
                warns.append({"kind": "workspace_idle", "level": "warn",
                              "detail": f"已领但相关工作区最近无文件改动超过 {stale_min} 分钟（last={fmt_ts(la)}）"})
        wl = t2.get("worker_logs", [])
        if wl:
            la2 = max(x["mtime"] for x in wl)
            if now.timestamp() - la2 > stale_min * 60:
                warns.append({"kind": "worker_log_stale", "level": "warn",
                              "detail": f"worker 日志最新 mtime={fmt_ts(la2)}，超 {stale_min} 分钟未更新"})
    hold = t1.get("hold")
    if hold:
        typ = (hold.get("type") or "").lower()
        if typ == "await_done":
            warns.append({"kind": "hold_await_done", "level": "info",
                          "detail": "hold=await_done：正常等待执行方 DONE，不算停滞"})
        elif typ in ("drift", "await_sign"):
            warns.append({"kind": f"hold_{typ}", "level": "warn",
                          "detail": f"hold={typ}：{hold.get('reason_first_line', '')}"})
        else:
            warns.append({"kind": f"hold_{typ or 'unknown'}", "level": "warn",
                          "detail": f"hold={typ or '未知'}：{hold.get('reason_first_line', '')}"})
    return warns


# ---------------------------------------------------------------- 视图组装

def build_view(repo: Path, tid: str, stale_min: int, timeouts: dict[str, int],
               timeout_source: str, cache: dict | None = None) -> dict:
    cards = find_cards(repo, tid)
    t1 = {
        "tid": tid,
        "cards": cards,
        "index": index_row(repo, tid),
        "hold": find_hold(repo, tid),
        "tickets": scan_tickets(repo, tid),
        "log_records": log_records(repo, tid),
        "receipts": receipts_info(repo, tid),
    }
    if cache is not None and "t2_base" in cache:
        t2 = cache["t2_base"]
    else:
        wts = []
        for p in list_worktrees(repo):
            act = worktree_activity(p)
            wts.append({"path": str(p), "head": act["head"],
                        "diff_stat": act["diff_stat"], "changed": act["changed"],
                        "recent_files": act["recent_files"],
                        "last_activity": act["last_activity"],
                        "related": is_related(p, tid, act)})
        t2 = {"worktrees": wts, "worker_logs": worker_logs(repo)}
        if cache is not None:
            cache["t2_base"] = t2
    t2 = {**t2, "related_recent": related_recent_files(repo, tid)}
    warns = t3_warnings(repo, tid, t1, t2, stale_min, timeouts)
    return {"tid": tid, "repo_root": str(repo), "timeout_source": timeout_source,
            "stale_min": stale_min, "T1": t1, "T2": t2,
            "T3": {"warnings": warns}}


def all_inflight(repo: Path) -> list[str]:
    tids: set[str] = set()
    base = repo / "orchestrator/v1/tasks"
    if base.is_dir():
        for sub in sorted(base.iterdir()):
            if not sub.is_dir() or sub.name == "archive":
                continue
            for p in sorted(sub.glob("*.json")):
                try:
                    card = json.loads(p.read_text(encoding="utf-8"))
                except Exception:
                    continue
                st = card.get("state")
                if st and st != "done":
                    tids.add(card.get("task_id") or p.stem)
    idx = repo / "虚拟团队/流转/00-任务闭环索引.md"
    if idx.is_file():
        for ln in idx.read_text(encoding="utf-8", errors="replace").splitlines():
            if not ln.startswith("|"):
                continue
            cells = [c.strip() for c in ln.strip().strip("|").split("|")]
            status = None
            for c in cells:
                s = c.strip("*").strip()
                if s in STATUSES:
                    status = s
                    break
            if status in INFLIGHT_STATUSES:
                m = TID_RE.search(ln)
                if m:
                    tids.add(m.group(0))
    return sorted(tids)


# ---------------------------------------------------------------- 人类可读渲染

def render_human(view: dict) -> str:
    tid = view["tid"]
    t1, t2, t3 = view["T1"], view["T2"], view["T3"]
    out = [f"# 单号视图 {tid}（只读）", ""]
    out.append("## T1 卡片")
    if not t1["cards"]:
        out.append("无卡片")
    for c in t1["cards"]:
        card = c["card"] or {}
        out.append(f"dir={c['dir']} path={c['path']}")
        out.append(f"state={card.get('state')} pm_step={card.get('pm_step')}")
        lc = card.get("last_check") or {}
        out.append(f"last_check.ok={lc.get('ok')} last_check.index_word={lc.get('index_word')}")
        out.append(f"pending_at_keys={sorted((card.get('pending_at') or {}).keys())}")
        hist = card.get("history") or []
        for ev in hist[-3:]:
            out.append(f"history={json.dumps(ev, ensure_ascii=False)}")
    out.append("## T1 索引")
    idx = t1["index"]
    if idx is None:
        out.append("未找到索引行")
    else:
        out.append(f"status={idx.get('status')}")
        out.append(f"note_tail={idx.get('note_tail')}")
    out.append("## T1 hold")
    hold = t1["hold"]
    if hold is None:
        out.append("无 hold")
    else:
        out.append(f"path={hold['path']} type={hold.get('type')}")
        out.append(f"reason_first_line={hold.get('reason_first_line')}")
    out.append("## T1 票盘")
    if not t1["tickets"]:
        out.append("无票")
    for t in t1["tickets"]:
        if t["area"] == "outbox":
            out.append(f"area=outbox path={t['path']} files={t.get('files')}")
        else:
            out.append(f"area={t['area']} path={t['path']} attempt={t.get('attempt')} "
                       f"stage={t.get('stage')} claimant={t.get('claimant')} "
                       f"claimed_at={t.get('claimed_at')} lease_until={t.get('lease_until')} "
                       f"lease={t.get('lease_status')} remaining_s={t.get('lease_remaining_s')}")
    out.append("## T1 日志记录")
    for r in t1["log_records"]:
        out.append(json.dumps(r, ensure_ascii=False))
    out.append("## T1 回执")
    out.append(f"sessions={json.dumps(t1['receipts']['sessions'], ensure_ascii=False)}")
    out.append(f"receipts={json.dumps(t1['receipts']['receipts'], ensure_ascii=False)}")
    out.append(f"outbox={json.dumps(t1['receipts']['outbox'], ensure_ascii=False)}")
    out.append("## T2 执行活跃度")
    for w in t2["worktrees"]:
        out.append(f"worktree={w['path']} head={w['head']} related={w['related']}")
        out.append(f"  diff_stat={w['diff_stat']}")
        out.append(f"  last_activity={fmt_ts(w['last_activity'])}")
        for f in w["recent_files"]:
            out.append(f"  recent_file={f['path']} mtime={fmt_ts(f['mtime'])}")
    for wl in t2["worker_logs"]:
        out.append(f"worker_log role={wl['role']} path={wl['path']} size={wl['size']} "
                   f"mtime={fmt_ts(wl['mtime'])}")
        for ln in wl["last_lines"]:
            out.append(f"  log_line={ln}")
    out.append(f"timeout_source={view['timeout_source']}")
    for f in t2["related_recent"]:
        out.append(f"related_recent={f['path']} mtime={fmt_ts(f['mtime'])}")
    out.append("## T3 停滞/风险")
    for w in t3["warnings"]:
        out.append(f"[{w['level']}] {w['kind']}: {w['detail']}")
    return "\n".join(out) + "\n"


def render_all(repo: Path, tids: list[str], stale_min: int, timeouts: dict[str, int],
               timeout_source: str) -> dict:
    cache: dict = {}
    rows = []
    for tid in tids:
        v = build_view(repo, tid, stale_min, timeouts, timeout_source, cache=cache)
        rows.append({
            "tid": tid,
            "card_state": (v["T1"]["cards"][0]["card"] or {}).get("state") if v["T1"]["cards"] else None,
            "index_status": (v["T1"]["index"] or {}).get("status"),
            "hold_type": (v["T1"]["hold"] or {}).get("type"),
            "tickets": [{"area": t.get("area"), "attempt": t.get("attempt"),
                         "stage": t.get("stage"), "lease_status": t.get("lease_status")}
                        for t in v["T1"]["tickets"] if t.get("area") != "outbox"],
            "warnings": [w["kind"] for w in v["T3"]["warnings"]],
        })
    return {"repo_root": str(repo), "timeout_source": timeout_source,
            "stale_min": stale_min, "inflight": rows}


def render_all_human(data: dict) -> str:
    out = [f"# 在办单列表（{len(data['inflight'])}）"]
    for r in data["inflight"]:
        tk = ",".join(f"{t['area']}#{t['attempt']}/{t['stage']}/{t['lease_status']}"
                      for t in r["tickets"]) or "-"
        out.append(f"{r['tid']} card={r['card_state']} index={r['index_status']} "
                   f"hold={r['hold_type']} tickets={tk} warnings={r['warnings']}")
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- CLI

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="task_progress.py",
        description="自流转过程可见：只读聚合视图（T1 状态 / T2 活跃度 / T3 停滞提示）")
    ap.add_argument("tid", nargs="?", help="单号（如 DS-DEV-363）")
    ap.add_argument("--all", action="store_true", help="列在办单")
    ap.add_argument("--json", action="store_true", help="输出机器可读 JSON")
    ap.add_argument("--repo-root", default=str(DEFAULT_REPO), help="仓库根（默认脚本上两级）")
    ap.add_argument("--stale-min", type=int, default=DEFAULT_STALE_MIN,
                    help=f"停滞判定阈值（分钟，默认 {DEFAULT_STALE_MIN}）")
    args = ap.parse_args(argv)
    if not args.all and not args.tid:
        print("需要 <单号> 或 --all", file=sys.stderr)
        return 2
    if args.stale_min <= 0:
        print("--stale-min 必须为正整数", file=sys.stderr)
        return 2
    repo = Path(args.repo_root).expanduser().resolve()
    if not repo.is_dir():
        print(f"仓库根不存在：{repo}", file=sys.stderr)
        return 2
    timeouts, timeout_source = load_timeouts()
    if args.all:
        data = render_all(repo, all_inflight(repo), args.stale_min, timeouts, timeout_source)
        print(json.dumps(data, ensure_ascii=False, indent=2) if args.json else render_all_human(data), end="")
        return 0
    view = build_view(repo, args.tid, args.stale_min, timeouts, timeout_source)
    print(json.dumps(view, ensure_ascii=False, indent=2) if args.json else render_human(view), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
