#!/usr/bin/env python3
"""scripts/rework_stats.py —— 返工统计（三层口径）+ 遗留单超期扫描（只读）。

口径（2027-01-01 域C实施，05 §十五配套）：
  层1 seal 一次通过率：队列日志 _queue/_log/*.jsonl 中 kind=seal/seal_fail。
       以 (单号, attempt) 为一次交付尝试；该 attempt 在 seal 前无 seal_fail
       = 一次通过。seal_fail 按 failed 项拆形式/实质（新日志若带
       form_failed/substance_failed 字段优先用字段）。
  层2 粗评/R11 打回率：流水 01-任务变更流水.md 状态变化行。
       粗评判定 ≈ 进入「待复核」(粗评PASS) + 粗评/PM打回行；
       R11 判定 ≈ 进入「复核通过」 + R11 FAIL/打回行。流水备注不规范，
       本层为近似口径，输出中标注。
  层3 整单一次通过率（以结案周计）：窗口内结案的执行单（QA 单单独组），
       一次通过 = 最大 attempt<=1 且流水无打回记录。attempt 取 seal 日志
       与 outbox 目录名 <单号>.<次数> 的最大值；无 attempt 数据的单列
       「未知」不进分母。
  附带：遗留单超期扫描（05 §十五.8）——只读扫索引/流水/台账中含
       「遗留单/遗留项」且带期限日期、未标关闭的行，超期（期限<窗口末日）
       列出报警；无遗留标记时如实报 0。

基线对照：一周执行单返工率 62.7%、一次通过率 37.3%（51 张，2027-01-01 前探查）。

用法：
  .venv/bin/python scripts/rework_stats.py [--days 7] [--since 2026-12-25]
      [--until 2027-01-01] [--root <仓库根>] [--baseline 37.3]
  .venv/bin/python scripts/rework_stats.py --selftest   # 合成样本自检
只读：不写任何文件、不连库。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TID_RE = re.compile(r"\b(?:DS|SL)-(?:DE|DEV|QA|AR)-\d+\b")
DATE_RE = re.compile(r"(20\d{2})-(\d{2})-(\d{2})")
FORM_KEYS = ("Evidence Matrix", "三必答", "首行", "回执 stage", "解释器", "标题级别", "front-matter")
BASELINE_NOTE = "基线（2027-01-01 前探查）：一周执行单一次通过率 37.3%、返工率 62.7%（51 张）"


def classify_failed(failed: list) -> tuple[int, int]:
    """返回 (形式项数, 实质项数)。形式=描述/格式类；其余（patch/禁改/证据机检/文件不存在）=实质。"""
    form = sum(1 for f in failed if any(k in str(f) for k in FORM_KEYS))
    return form, len(failed) - form


def load_queue_events(root: Path) -> list[dict]:
    events = []
    log_dir = root / "虚拟团队" / "流转" / "_queue" / "_log"
    for f in sorted(log_dir.glob("*.jsonl")) if log_dir.is_dir() else []:
        for line in f.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            if d.get("kind") in ("seal", "seal_fail") and d.get("tid"):
                events.append(d)
    events.sort(key=lambda d: str(d.get("ts", "")))
    return events


def event_date(d: dict) -> date | None:
    m = DATE_RE.search(str(d.get("ts", "")))
    return date(int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None


def seal_stats(events: list[dict], since: date, until: date) -> dict:
    """层1：窗口内发生 seal 的 attempt 为分母；seal 前同 attempt 有 seal_fail = 非一次通过。"""
    failed_before: dict[tuple, list[dict]] = defaultdict(list)
    attempts: dict[tuple, dict] = {}
    for d in events:  # 全量时序，先记 fail 再判 seal（窗口外 fail 也算污染）
        key = (d["tid"], int(d.get("attempt") or 1))
        if d["kind"] == "seal_fail":
            failed_before[key].append(d)
        elif d["kind"] == "seal":
            dt = event_date(d)
            if dt and since <= dt <= until and key not in attempts:
                attempts[key] = d
    total = len(attempts)
    first_pass = sum(1 for k in attempts if not failed_before.get(k))
    form_events = substance_events = mixed_events = 0
    form_items = substance_items = 0
    fail_events_window = 0
    for d in events:
        if d["kind"] != "seal_fail":
            continue
        dt = event_date(d)
        if not (dt and since <= dt <= until):
            continue
        fail_events_window += 1
        if "form_failed" in d or "substance_failed" in d:
            fi = len(d.get("form_failed") or [])
            si = len(d.get("substance_failed") or [])
        else:
            fi, si = classify_failed(d.get("failed") or [])
        form_items += fi
        substance_items += si
        if fi and si:
            mixed_events += 1
        elif fi:
            form_events += 1
        elif si:
            substance_events += 1
    qa = [k for k in attempts if "-QA-" in k[0]]
    qa_first = sum(1 for k in qa if not failed_before.get(k))
    return dict(total=total, first_pass=first_pass,
                rate=(first_pass / total * 100 if total else None),
                fail_events=fail_events_window, form_events=form_events,
                substance_events=substance_events, mixed_events=mixed_events,
                form_items=form_items, substance_items=substance_items,
                qa_total=len(qa), qa_first=qa_first,
                exec_total=total - len(qa), exec_first=first_pass - qa_first)


def parse_flow(root: Path) -> list[dict]:
    """流水行：| 日期 | 单号 | 状态变化 | 依据 | 备注 |"""
    p = root / "虚拟团队" / "流转" / "01-任务变更流水.md"
    rows = []
    if not p.is_file():
        return rows
    for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
        if not line.startswith("| 20"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 3:
            continue
        m = DATE_RE.search(cells[0])
        if not m:
            continue
        tids = TID_RE.findall(cells[1]) or TID_RE.findall(line)
        rows.append(dict(date=date(int(m.group(1)), int(m.group(2)), int(m.group(3))),
                         tid=tids[0] if tids else cells[1],
                         change=cells[2], note=cells[4] if len(cells) > 4 else ""))
    return rows


def review_stats(rows: list[dict], since: date, until: date) -> dict:
    """层2：粗评/R11 打回率（流水近似口径）。"""
    win = [r for r in rows if since <= r["date"] <= until]
    coarse_pass = sum(1 for r in win if "→ 待复核" in r["change"] or "→待复核" in r["change"])
    coarse_reject = sum(1 for r in win
                        if ("打回" in r["change"] or "打回" in r["note"])
                        and "R11" not in r["change"] and "R11" not in r["note"])
    r11_pass = sum(1 for r in win if "复核通过" in r["change"] and "打回" not in r["change"])
    r11_reject = sum(1 for r in win
                     if ("R11" in r["change"] or "R11" in r["note"])
                     and ("FAIL" in r["change"] or "FAIL" in r["note"] or "打回" in r["change"]))
    return dict(coarse_pass=coarse_pass, coarse_reject=coarse_reject,
                r11_pass=r11_pass, r11_reject=r11_reject)


def max_attempts(root: Path, events: list[dict]) -> dict[str, int]:
    out: dict[str, int] = {}
    for d in events:
        tid, att = d["tid"], int(d.get("attempt") or 1)
        out[tid] = max(out.get(tid, 0), att)
    outbox = root / "虚拟团队" / "流转" / "_queue" / "outbox"
    if outbox.is_dir():
        for child in outbox.iterdir():
            m = re.match(r"^((?:DS|SL)-(?:DE|DEV|QA|AR)-\d+)\.(\d+)$", child.name)
            if m:
                out[m.group(1)] = max(out.get(m.group(1), 0), int(m.group(2)))
    return out


def whole_order_stats(rows, attempts, since, until, fail_tids=()) -> dict:
    """层3：窗口内结案单一次通过率，执行单与 QA 单分开。
    一次通过 = max attempt<=1 且流水无打回且从未 seal_fail（同 attempt 内
    seal 失败重封也算返工）。"""
    rejected_tids = {r["tid"] for r in rows
                     if "打回" in r["change"] or "R11 FAIL" in r["note"] or "FAIL 打回" in r["note"]}
    rejected_tids |= set(fail_tids)
    closed: dict[str, date] = {}
    for r in rows:
        if since <= r["date"] <= until and ("→ 结案" in r["change"] or "→结案" in r["change"]
                                            or r["change"].endswith("结案")):
            if TID_RE.fullmatch(r["tid"]):
                closed[r["tid"]] = r["date"]
    groups = {}
    for name, pred in (("执行单", lambda t: "-QA-" not in t), ("QA单", lambda t: "-QA-" in t)):
        tids = [t for t in closed if pred(t)]
        known = [t for t in tids if t in attempts]
        first = [t for t in known if attempts[t] <= 1 and t not in rejected_tids]
        groups[name] = dict(closed=len(tids), known=len(known),
                            unknown=len(tids) - len(known), first=len(first),
                            rate=(len(first) / len(known) * 100 if known else None),
                            rework_tids=sorted(set(known) - set(first)),
                            attempt_first=sum(1 for t in known if attempts[t] <= 1))
    return groups


def legacy_overdue(root: Path, until: date) -> list[dict]:
    """遗留单超期只读扫描：索引/流水/台账含遗留标记+期限日期、未关闭。"""
    files = [root / "虚拟团队" / "流转" / "00-任务闭环索引.md",
             root / "虚拟团队" / "流转" / "01-任务变更流水.md",
             root / "虚拟团队" / "05-台账.md"]
    found = []
    for f in files:
        if not f.is_file():
            continue
        for i, line in enumerate(f.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            if "遗留" not in line or any(k in line for k in ("已关闭", "已关", "遗留单机制", "遗留项生成", "遗留单登记格式")):
                continue
            dates = [date(int(a), int(b), int(c)) for a, b, c in DATE_RE.findall(line)]
            # 期限 = 行内最晚日期且语境含期限/到期；无期限词则不判超期（防误报）
            if not dates or not any(k in line for k in ("期限", "到期", "截止")):
                continue
            deadline = max(dates)
            if deadline < until:
                tids = TID_RE.findall(line)
                found.append(dict(file=f.name, line=i, tid=tids[0] if tids else "-",
                                  deadline=deadline.isoformat(),
                                  overdue_days=(until - deadline).days,
                                  text=line.strip()[:160]))
    return found


def pct(v) -> str:
    return f"{v:.1f}%" if v is not None else "无样本"


def render(root: Path, since: date, until: date, baseline: float) -> str:
    events = load_queue_events(root)
    rows = parse_flow(root)
    s1 = seal_stats(events, since, until)
    s2 = review_stats(rows, since, until)
    s3 = whole_order_stats(rows, max_attempts(root, events), since, until,
                           {d["tid"] for d in events if d["kind"] == "seal_fail"})
    legacy = legacy_overdue(root, until)
    exec_rate = (s1["exec_first"] / s1["exec_total"] * 100) if s1["exec_total"] else None
    lines = [
        f"# 返工统计 {since.isoformat()} ~ {until.isoformat()}（只读）",
        "",
        f"> {BASELINE_NOTE}；对照基线一次通过率 {baseline:.1f}%。",
        "",
        "## 层1 seal 一次通过率（队列日志）",
        "",
        "| 口径 | 分子/分母 | 一次通过率 |",
        "|---|---|---|",
        f"| 全部 attempt | {s1['first_pass']}/{s1['total']} | {pct(s1['rate'])} |",
        f"| 执行单 attempt | {s1['exec_first']}/{s1['exec_total']} | {pct(exec_rate)} |",
        f"| QA单 attempt | {s1['qa_first']}/{s1['qa_total']} | "
        f"{pct(s1['qa_first']/s1['qa_total']*100 if s1['qa_total'] else None)} |",
        "",
        f"窗口内 seal_fail 事件 {s1['fail_events']} 次：纯形式 {s1['form_events']}、"
        f"纯实质 {s1['substance_events']}、混合 {s1['mixed_events']}；"
        f"失败项形式 {s1['form_items']} 项 / 实质 {s1['substance_items']} 项。",
        "",
        "## 层2 粗评/R11 打回率（流水近似口径）",
        "",
        "| 环节 | 通过（进下一态） | 打回 | 打回率 |",
        "|---|---|---|---|",
    ]
    for label, p, r in (("粗评", s2["coarse_pass"], s2["coarse_reject"]),
                        ("R11复核", s2["r11_pass"], s2["r11_reject"])):
        lines.append(f"| {label} | {p} | {r} | {pct(r/(p+r)*100 if p+r else None)} |")
    lines += ["", "## 层3 整单一次通过率（以结案日计）", "",
              "| 组 | 结案 | 有attempt数据 | 一次通过 | 一次通过率 | 返工单 |",
              "|---|---|---|---|---|---|"]
    for name, g in s3.items():
        lines.append(f"| {name} | {g['closed']} | {g['known']}（未知{g['unknown']}） | "
                     f"{g['first']} | {pct(g['rate'])} | {', '.join(g['rework_tids']) or '-'} |")
    g = s3["执行单"]
    lines.append(f"\n对照基线口径（仅 max attempt>1 算返工）：执行单一次通过 "
                 f"{g['attempt_first']}/{g['known']} = "
                 f"{pct(g['attempt_first']/g['known']*100 if g['known'] else None)}"
                 f"（基线 37.3%，51 张；本表层3 为更严口径，另计打回/seal_fail）。")
    lines += ["", "## 遗留单超期清单（05 §十五.8，只读扫描）", ""]
    if legacy:
        lines += ["| 单号 | 期限 | 超期天数 | 出处 |", "|---|---|---|---|"]
        lines += [f"| {x['tid']} | {x['deadline']} | {x['overdue_days']} | {x['file']}:{x['line']} |"
                  for x in legacy]
    else:
        lines.append("无超期遗留单（索引/流水/台账未扫到带期限且已超期的遗留标记）。")
    lines += ["", "> 口径说明：层1 以 attempt 计；层2 流水备注不规范为近似；"
              "层3 一次通过=max attempt≤1 且流水无打回且无seal_fail，未知 attempt 不进分母。"]
    return "\n".join(lines)


def selftest() -> int:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        log = root / "虚拟团队" / "流转" / "_queue" / "_log"
        log.mkdir(parents=True)
        (root / "虚拟团队" / "流转" / "_queue" / "outbox" / "DS-DEV-002.2").mkdir(parents=True)
        ev = [
            {"ts": "2027-01-01T01:00:00+08:00", "kind": "seal", "tid": "DS-DEV-001", "attempt": 1},
            {"ts": "2027-01-01T02:00:00+08:00", "kind": "seal_fail", "tid": "DS-DEV-002", "attempt": 1,
             "failed": ["Evidence Matrix 七列(E1–E5)"]},
            {"ts": "2027-01-01T03:00:00+08:00", "kind": "seal", "tid": "DS-DEV-002", "attempt": 1},
            {"ts": "2027-01-01T04:00:00+08:00", "kind": "seal_fail", "tid": "DS-QA-001", "attempt": 1,
             "form_failed": ["三必答声明三字段"], "substance_failed": ["patch 可应用（基线 --check）"]},
            {"ts": "2027-01-01T05:00:00+08:00", "kind": "seal", "tid": "DS-QA-001", "attempt": 1},
        ]
        (log / "2027-01-01.jsonl").write_text(
            "\n".join(json.dumps(e, ensure_ascii=False) for e in ev), encoding="utf-8")
        flow = root / "虚拟团队" / "流转" / "01-任务变更流水.md"
        flow.write_text("\n".join([
            "| 日期 | 单号 | 状态变化 | 依据回合 | 备注 |",
            "| 2027-01-01 | DS-DEV-001 | 复核通过 → 结案 | PM-1 | ok |",
            "| 2027-01-01 | DS-DEV-002 | 执行中 → 待复核 | PM-1 | 粗评PASS |",
            "| 2027-01-01 | DS-DEV-002 | 待复核 → 执行中 | PM-2 | R11 FAIL 打回 |",
            "| 2027-01-01 | DS-DEV-002 | 复核通过 → 结案 | PM-3 | ok |",
            "| 2027-01-01 | DS-QA-001 | 复核通过 → 结案 | PM-3 | ok |",
            "| 2026-12-20 | DS-DEV-009 | 执行中 → 结案 | PM-0 | 遗留单 DS-DEV-010 期限 2026-12-25 未关 |",
        ]), encoding="utf-8")
        out = render(root, date(2026, 12, 26), date(2027, 1, 1), 37.3)
        print(out)
        s1 = seal_stats(load_queue_events(root), date(2026, 12, 26), date(2027, 1, 1))
        assert (s1["total"], s1["first_pass"]) == (3, 1), s1
        assert (s1["form_events"], s1["mixed_events"]) == (1, 1), s1
        evs = load_queue_events(root)
        s3 = whole_order_stats(parse_flow(root), max_attempts(root, evs),
                               date(2026, 12, 26), date(2027, 1, 1),
                               {d["tid"] for d in evs if d["kind"] == "seal_fail"})
        assert s3["执行单"]["first"] == 1 and s3["执行单"]["known"] == 2, s3
        assert s3["QA单"]["closed"] == 1 and s3["QA单"]["first"] == 0, s3  # seal_fail算返工
        legacy = legacy_overdue(root, date(2027, 1, 1))
        assert len(legacy) == 1 and legacy[0]["overdue_days"] == 7, legacy
    print("SELFTEST PASS")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="返工统计三层口径 + 遗留单超期扫描（只读）")
    ap.add_argument("--days", type=int, default=7, help="窗口天数（默认7，含until当日）")
    ap.add_argument("--since", help="起始日期 YYYY-MM-DD（优先于--days）")
    ap.add_argument("--until", help="结束日期 YYYY-MM-DD（默认今天）")
    ap.add_argument("--root", default=str(REPO_ROOT))
    ap.add_argument("--baseline", type=float, default=37.3)
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    until = date.fromisoformat(args.until) if args.until else date.today()
    since = date.fromisoformat(args.since) if args.since else until - timedelta(days=args.days - 1)
    print(render(Path(args.root), since, until, args.baseline))
    return 0


if __name__ == "__main__":
    sys.exit(main())
