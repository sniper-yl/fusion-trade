#!/usr/bin/env python3
"""scripts/queue_ticket.py —— 自流转 · 目录待办盘「票」的生命周期（DS-DEV-358 / T1）

上位协议（唯一判据源）：`虚拟团队/流转/协议-自流转目录待办盘-v1-PM.md`
旁路 sidecar，**不推翻现有 orchestrator**。本文件只负责“票”本身：
  init    建 _queue 六区目录（沙箱/彩排由 PM 建真目录，脚本不硬编码真路径）
  issue   PM 发票：写 inbox/<tid>.<attempt>.md（票只做索引，不复制规则）
  claim   角色领活：同盘 os.replace 天然只成功一次 + claimant + lease_until=now+2h
  seal    盖章 fail-closed：机械检查通过才写 DONE（stage=票上 stage 实值，禁 done）
  return  退回：attempt+1，票回 inbox
  expire  过期回盘：租约过期移回 inbox（attempt 不变），连续 3 次 → bad/
  status  看票（只读）

设计要点（派单 §三）：
  1. 领活是一次移动：os.replace(inbox/x → claimed/<role>/x)；抢不到打印“无任务，待命”退 0。
  2. 租约 lease_until = 领取时刻 + 2h；过期由监控移回 inbox，连续 3 次 → bad/ 并报 PM。
  3. 盖章 fail-closed：检查项 = 协议 §五 表按角色；任一不过 → 退出码非 0、不写 DONE、不删产物。
  4. DONE 的 stage = 票上 stage 实值（禁 `done`），status: done。
  6. 票字段：tid/role/stage/priority/attempt/pointer/created_at/created_by。

共享层：本文件的路径/票读写/机械体检函数被 `scripts/queue_monitor.py` 复用
（`from queue_ticket import ...`），避免两套口径。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
# 真目录：虚拟团队/流转/_queue（运行态，.gitignore 忽略）。沙箱可用 --queue-root 覆盖。
DEFAULT_QUEUE_ROOT = REPO_ROOT / "虚拟团队" / "流转" / "_queue"

ROLES = ("dev", "qa", "de", "ar")
# 并发上限（派单 §二 T2：dev1/qa2/de1/ar1）
ROLE_LIMITS = {"dev": 1, "qa": 2, "de": 1, "ar": 1}
# 角色中文名（启动词/摘要用）
ROLE_CN = {"dev": "开发", "qa": "测试质量", "de": "数据工程", "ar": "架构"}

PRIORITY_RANK = {"P0": 0, "P1": 1, "P2": 2}
PRIORITIES = ("P0", "P1", "P2")
DEFAULT_PRIORITY = "P1"

# 单号第二段 → 角色（role 由单号自动校验）
SEG_ROLE = {"DEV": "dev", "QA": "qa", "DE": "de", "AR": "ar"}

# 连续过期上限
EXPIRE_LIMIT = 3
# 默认租约 2h
LEASE_HOURS = 2.0

TZ = timezone(timedelta(hours=8))


# --------------------------------------------------------------------------- #
# 时间 / 单号 / 角色
# --------------------------------------------------------------------------- #
def now_iso() -> str:
    return datetime.now(TZ).isoformat(timespec="seconds")


def parse_iso(s: str | None) -> datetime | None:
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=TZ)
    return dt


def role_from_tid(tid: str) -> str:
    """由单号第二段推导角色：DS-DEV-*→dev / DS-QA-*→qa / SL-DE-*→de …"""
    parts = str(tid).split("-")
    if len(parts) < 3:
        raise ValueError(f"单号格式非法（需 <线>-<角色>-<号>）：{tid!r}")
    seg = parts[1].upper()
    if seg not in SEG_ROLE:
        raise ValueError(f"单号第二段无法映射角色：{tid!r}（段={seg}）")
    return SEG_ROLE[seg]


# --------------------------------------------------------------------------- #
# frontmatter（极简 YAML 子集：仅 key: value 标量，保序）
# --------------------------------------------------------------------------- #
def split_frontmatter(text: str):
    """返回 (fm: dict[str,str], body: str)。无 frontmatter → ({}, text)。"""
    if not text.startswith("---"):
        return {}, text
    lines = text.split("\n")
    if lines[0].strip() != "---":
        return {}, text
    end = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end = i
            break
    if end is None:
        return {}, text
    fm: dict[str, str] = {}
    for raw in lines[1:end]:
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        if ":" not in raw:
            continue
        k, v = raw.split(":", 1)
        fm[k.strip()] = v.strip()
    body = "\n".join(lines[end + 1:])
    return fm, body


def render_frontmatter(fm: dict[str, str], body: str) -> str:
    out = ["---"]
    for k, v in fm.items():
        out.append(f"{k}: {v}")
    out.append("---")
    return "\n".join(out) + "\n" + body


# --------------------------------------------------------------------------- #
# 路径
# --------------------------------------------------------------------------- #
class Queue:
    def __init__(self, root: Path):
        self.root = Path(root)

    @property
    def inbox(self) -> Path:
        return self.root / "inbox"

    @property
    def claimed(self) -> Path:
        return self.root / "claimed"

    @property
    def outbox(self) -> Path:
        return self.root / "outbox"

    @property
    def bad(self) -> Path:
        return self.root / "bad"

    @property
    def pm_inbox(self) -> Path:
        return self.root / "pm_inbox"

    @property
    def log(self) -> Path:
        return self.root / "_log"

    @property
    def state(self) -> Path:
        return self.root / "_state"

    def claimed_role(self, role: str) -> Path:
        return self.claimed / role

    def dirs(self) -> list[Path]:
        ds = [self.inbox, self.outbox, self.bad, self.pm_inbox, self.log, self.state]
        ds += [self.claimed_role(r) for r in ROLES]
        return ds


def ticket_basename(tid: str, attempt: int) -> str:
    return f"{tid}.{attempt}.md"


def read_ticket(path: Path) -> dict:
    text = Path(path).read_text(encoding="utf-8")
    fm, body = split_frontmatter(text)
    t = dict(fm)
    t["_body"] = body
    t["_path"] = str(path)
    return t


def write_ticket(path: Path, fm: dict[str, str], body: str) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(render_frontmatter(fm, body), encoding="utf-8")


# --------------------------------------------------------------------------- #
# 票格式与原子写（DS-DEV-362 T2：issue 与骨架桥 ticket_bridge 共用一套口径）
# --------------------------------------------------------------------------- #
def make_ticket_fm(tid: str, role: str, stage: str, priority: str, attempt: int,
                   pointer: str, by: str, *, starved: str = "0") -> dict[str, str]:
    """票 front-matter 唯一构造口径（字段顺序固定：tid/role/stage/priority/attempt/
    pointer/created_at/created_by/starved）。issue 与骨架自动出票都走这里，避免两套格式。"""
    return {
        "tid": tid,
        "role": role,
        "stage": stage,
        "priority": priority,
        "attempt": str(attempt),
        "pointer": pointer,
        "created_at": now_iso(),
        "created_by": by,
        "starved": starved,
    }


def make_ticket_body(tid: str, role: str, attempt: int, pointer: str,
                     one_line: str | None = None) -> str:
    """票正文唯一构造口径（票只做索引，不复制规则）。"""
    one_line = one_line or f"见 {pointer}"
    return (
        f"# 待办：{tid}（{role}，第 {attempt} 次）\n\n"
        f"> 一句话：{one_line}\n"
        f"> 判据与交付契约：见 `{pointer}`（票只做索引，不复制规则）\n"
    )


def atomic_create_ticket(path: Path, fm: dict[str, str], body: str) -> bool:
    """原子创建票文件（`O_CREAT|O_EXCL`）：成功 True；已存在 False（不覆盖、不抛）。

    并发/中途退出重入时，同 (tid, attempt) 只会有一次创建成功——这是骨架自动出票
    的去重底座（不用 exists()+write 的竞态写法）。
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = render_frontmatter(fm, body)
    try:
        fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
    except FileExistsError:
        return False
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    return True


def ticket_zone_state(queue_root: Path, tid: str, attempt: int) -> dict[str, str]:
    """扫同一 (tid, attempt) 在各区的落点，返回 {zone: path}。

    只读、不改。zone ∈ inbox/claimed/outbox/bad/pm_inbox/void。用于幂等判定：
    同轮次已发/已领/交货中/已完成/死信/撤票各落一区，骨架据此决定 no-op 还是新轮次。
    """
    q = Queue(Path(queue_root))
    want = ticket_basename(tid, attempt)
    hit: dict[str, str] = {}
    if (q.inbox / want).is_file():
        hit["inbox"] = str(q.inbox / want)
    for role in ROLES:
        p = q.claimed_role(role) / want
        if p.is_file():
            hit["claimed"] = str(p)
            break
    if (q.outbox / f"{tid}.{attempt}").is_dir():
        hit["outbox"] = str(q.outbox / f"{tid}.{attempt}")
    if (q.bad / want).is_file():
        hit["bad"] = str(q.bad / want)
    if (q.pm_inbox / want).is_file():
        hit["pm_inbox"] = str(q.pm_inbox / want)
    void = q.state / "void" / want
    if void.is_file():
        hit["void"] = str(void)
    return hit


def iter_tickets(dirpath: Path) -> list[dict]:
    out = []
    if not Path(dirpath).is_dir():
        return out
    for p in sorted(Path(dirpath).glob("*.md")):
        t = read_ticket(p)
        t["_path"] = str(p)
        out.append(t)
    return out


def _check_lease(lease_raw: str | None) -> tuple[str, int]:
    """M5/K-2 租约状态判定。返回 (state, 剩余秒数)。

    state ∈ {"active"（未到期）, "expired"（已到期）, "unknown"（缺失/坏值）}。
    缺失/坏值一律归入 unknown → 调用方按原行为回盘并留痕，不静默。
    """
    if not lease_raw:
        return "unknown", 0
    try:
        deadline = datetime.fromisoformat(str(lease_raw).strip())
    except (ValueError, TypeError):
        return "unknown", 0
    if deadline.tzinfo is None:                      # 裸时间按本地时区处理
        deadline = deadline.replace(tzinfo=TZ)
    remain = int((deadline - datetime.now(TZ)).total_seconds())
    return ("active" if remain > 0 else "expired"), remain


def find_claimed(queue: Queue, tid: str) -> list[dict]:
    hits = []
    for role in ROLES:
        d = queue.claimed_role(role)
        if d.is_dir():
            for p in sorted(d.glob(f"{tid}.*.md")):
                t = read_ticket(p)
                t["_path"] = str(p)
                hits.append(t)
    return hits


def log_line(queue: Queue, kind: str, **fields) -> None:
    """值班员/工具流水：_log/<date>.jsonl，append 一行 JSON。"""
    queue.log.mkdir(parents=True, exist_ok=True)
    rec = {"ts": now_iso(), "kind": kind}
    rec.update(fields)
    path = queue.log / (datetime.now(TZ).strftime("%Y-%m-%d") + ".jsonl")
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


# --------------------------------------------------------------------------- #
# 排序（priority 插队 + created_at FIFO + 防饿死 3 次）
# --------------------------------------------------------------------------- #
def effective_rank(ticket: dict) -> int:
    """P0 插队；被饿死 starved>=3 的票按 P0 处理（防饿死）。"""
    starved = int(ticket.get("starved", "0") or 0)
    base = PRIORITY_RANK.get(ticket.get("priority", DEFAULT_PRIORITY), 1)
    if starved >= 3:
        return 0
    return base


def order_key(ticket: dict):
    created = ticket.get("created_at", "")
    return (effective_rank(ticket), created, ticket.get("tid", ""), int(ticket.get("attempt", "1") or 1))


def ordered(tickets: list[dict]) -> list[dict]:
    return sorted(tickets, key=order_key)


# --------------------------------------------------------------------------- #
# 机械体检（协议 §五 表按角色；seal 与 monitor 复用同一实现）
# --------------------------------------------------------------------------- #
# 主交付件文件名前缀（按角色）
DOC_GLOB = {
    "dev": "交付-{tid}-*.md",
    "qa": "复核报告-{tid}-*.md",
    "ar": "裁定-{tid}-*.md",
    "de": "交付-{tid}-*.md",
}
DOC_PREFIX = {
    "dev": "# 交付：",
    "qa": "# 复核报告：",
    "ar": "# 裁定：",
    "de": "# 交付：",
}
PATCH_ROLES = ("dev", "de")
THREE_ANSWERS = ("数据口径声明", "指标来源声明", "未成交·未执行记录声明")
MATRIX_HEADER = ("E 项", "命令", "输出摘要", "产物路径", "mtime", "size", "MD5")


def _find_main_doc(outbox_dir: Path, role: str, tid: str) -> Path | None:
    pat = DOC_GLOB.get(role, "交付-{tid}-*.md").format(tid=tid)
    cands = sorted(outbox_dir.glob(pat))
    # 排除 patch / 回执
    cands = [p for p in cands if not p.name.startswith("patch-") and not p.name.startswith("DONE_")]
    return cands[0] if cands else None


def _first_nonempty_line(text: str) -> str:
    for ln in text.split("\n"):
        if ln.strip():
            return ln.rstrip("\r")
    return ""


def _count_patch_lines(patch: Path) -> tuple[int, int]:
    """计算 patch 该行数（+ / - 行数）"""
    add = rem = 0
    for ln in patch.read_text(encoding="utf-8", errors="replace").split("\n"):
        if ln.startswith("+++") or ln.startswith("---"):
            continue
        if ln.startswith("+"):
            add += 1
        elif ln.startswith("-"):
            rem += 1
    return add, rem


def meta_path_mtime(p: Path) -> int:
    """返回路径的修改时间戳（Unix timestamp）"""
    return int(p.stat().st_mtime)


def _meta_for_file(f: Path) -> dict:
    """返回单文件的 size/MD5/mtime（读失败时 size=-1、MD5 空串，不抛异常）。"""
    try:
        b = f.read_bytes()
        total_size = len(b)
        md5 = hashlib.md5(b, usedforsecurity=False).hexdigest()
    except Exception:
        total_size = -1
        md5 = ""
    try:
        mtime = meta_path_mtime(f)
    except Exception:
        mtime = -1
    return {
        "name": f.name,
        "size": total_size,
        "MD5": md5,
        "mtime": mtime,
    }


def _artifact_manifest(outbox_dir: Path, tid: str, role: str) -> list[dict]:
    """收集受理冻结清单条目：主交付件（按角色 DOC_GLOB）+ patch（仅 dev/de）。

    DS-DEV-718（接缝 A 收口）：主交付件不再写死 `交付-` 前缀，改为与
    `_find_main_doc` 同一份 `DOC_GLOB` —— qa 收 `复核报告-`、ar 收 `裁定-`、
    dev/de 收 `交付-`，并按 `PATCH_ROLES` 追加 patch。未知角色返回空清单
    （fail-safe，不回落到 `交付-`）。按文件名去重，同模式拼接语义保持不变。
    """
    doc_pat = DOC_GLOB.get(role)
    if not doc_pat:
        return []
    files: list[Path] = list(sorted(outbox_dir.glob(doc_pat.format(tid=tid))))
    if role in PATCH_ROLES:
        files.extend(sorted(outbox_dir.glob(f"patch-{tid}-*.patch")))
    seen: set[str] = set()
    unique: list[Path] = []
    for f in files:
        if f.name not in seen:
            seen.add(f.name)
            unique.append(f)
    return [_meta_for_file(f) for f in unique]


def _check_matrix(text: str) -> tuple[bool, str]:
    """Evidence Matrix 七列表头在位 + E1..E5 行在位 + E1–E5 列值机检：
           - mtime：>= 0 的整数时间戳
           - size：非负整数
           - MD5：32 位全小写 hex；
        三列均拒绝括号占位 / 见下 / 见log / tbd / xx:xx 等占位值。

    PM-1644 加固：正文/三必答里出现「Evidence Matrix」字样不应误判 ——
    逐个出现位置探测，取其后 8 行内出现合规七列表头者；全无才判失败。
    DS-DEV-716 C 加固：表体按「表头之后的连续表格行」界定，不再用
    `| ` 子串过滤（该过滤会排除所有数据行，导致值校验空转）。"""
    lines = text.split("\n")
    header_idx = None
    for i, ln in enumerate(lines):
        if "Evidence Matrix" in ln:
            for j in range(i, min(i + 8, len(lines))):
                if lines[j].strip().startswith("|"):
                    cols = [c.strip() for c in lines[j].strip().strip("|").split("|")]
                    if len(cols) == 7 and all(h in cols for h in MATRIX_HEADER):
                        header_idx = j
                        break
            if header_idx is not None:
                break
    if header_idx is None:
        if not any("Evidence Matrix" in ln for ln in lines):
            return False, "无 '## Evidence Matrix' 段"
        return False, "Evidence Matrix 后无合规七列表头"

    # 表体 = 表头行之后、直到下一个 Markdown 标题；其间只取表格行（跳过空行/说明文字），
    # 这样同段内后续表格的 E 行也会被校验，但不会把正文里的 E1 字样误当表格行。
    body_lines: list[str] = []
    for ln in lines[header_idx + 1:]:
        s = ln.strip()
        if s.startswith("#"):
            break
        if s.startswith("|"):
            body_lines.append(ln)
    body = "\n".join(body_lines)

    # 行存在检查
    miss_rows = [f"E{k}" for k in range(1, 6)
                 if not re.search(rf"^\|\s*E{k}\s*\|", body, re.M)]
    if miss_rows:
        return False, f"矩阵缺行：{miss_rows}"

    # T16-C：逐行 E1–E5 列值机检（占位符 / size / MD5 / mtime）
    # PM-1691 加固（用户「723 证据全 TBD 退回补实算指纹，不许 R11 无证据取件」）：
    # 前 3 列同样禁 TBD/待填/占位骨架值；size/mtime 须 > 0，MD5 不得全零。
    placeholder_re = re.compile(r"[（(]|见下|见\s*log|tbd|xx:xx", re.I)
    prose_placeholder_re = re.compile(r"\bTBD\b|待填|占位|见下|见\s*log|xx:xx|^[-—]+$", re.I)
    for ln in body_lines:
        cols = [c.strip() for c in ln.strip().strip("|").split("|")]
        if len(cols) != 7:
            continue
        tag = cols[0]
        m = re.fullmatch(r"E([1-5])", tag)
        if not m:
            continue  # 表头 / 分隔行
        idx = int(m.group(1))
        cmd_str, summary_str, path_str, mtime_str, size_str, md5_str = cols[1:]

        for name, val in (("命令", cmd_str), ("输出摘要", summary_str), ("产物路径", path_str)):
            if prose_placeholder_re.search(val):
                return False, f"E{idx} {name} 骨架占位：{val!r}（须实算指纹，禁无证据取件）"
        for name, val in (("mtime", mtime_str), ("size", size_str), ("MD5", md5_str)):
            if placeholder_re.search(val):
                return False, f"E{idx} {name} 占位符：{val!r}"
        if not re.fullmatch(r"\d+", size_str):
            return False, f"E{idx} size 非整数：{size_str!r}"
        if int(size_str) <= 0:
            return False, f"E{idx} size 为 0：{size_str!r}（须实算值）"
        if not re.fullmatch(r"[0-9a-f]{32}", md5_str):
            return False, f"E{idx} MD5 非 32 位 hex：{md5_str!r}"
        if md5_str == "0" * 32:
            return False, f"E{idx} MD5 全零：{md5_str!r}（须实算指纹）"
        if not re.fullmatch(r"\d+", mtime_str):
            return False, f"E{idx} mtime 非 timestamp：{mtime_str!r}"
        if int(mtime_str) <= 0:
            return False, f"E{idx} mtime 为 0：{mtime_str!r}（须实算值）"

    return True, "七列 + E1–E5 在位 + 值校验通过"


def _check_patch(outbox_dir: Path, tid: str, role: str,
                 repo_root: Path | None, baseline: str | None) -> tuple[bool, str]:
    if role not in PATCH_ROLES:
        return True, f"N/A（{role} 无 patch 要求）"
    patches = sorted(outbox_dir.glob(f"patch-{tid}-*.patch"))
    if not patches:
        return False, "缺 patch-<单号>-*.patch"
    patch = patches[0].resolve()
    if repo_root is None:
        return False, "未给 --repo-root，无法校验 patch"
    repo = Path(repo_root)
    if not (repo / ".git").exists():
        return False, f"repo-root 非 git 仓库：{repo}"
    # 基线校验：HEAD 前缀匹配（提醒口径漂移，不阻断 --check 本身）
    head_note = ""
    try:
        head = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"],
                              capture_output=True, text=True, timeout=30).stdout.strip()
        if baseline and not head.startswith(baseline):
            head_note = f"（警告：HEAD={head[:12]} ≠ 基线 {baseline[:12]}）"
    except Exception as e:  # noqa: BLE001
        head_note = f"（警告：rev-parse 失败 {e}）"
    # C-2（PM-1620 粗评）：在 clean HEAD 归档上校验，避免工作区已含同批改动时假阴性
    #   （seal 曾因 PM 热修复落在脏工作区，对有效 patch 误判 apply --check rc=1 并移入 bad/）
    try:
        with tempfile.TemporaryDirectory(prefix="qt_patch_") as tmp:
            arch = subprocess.run(["git", "-C", str(repo), "archive", "HEAD"],
                                  capture_output=True, timeout=120)
            if arch.returncode != 0:
                return False, f"git archive HEAD rc={arch.returncode}：{arch.stderr.decode('utf-8', 'replace')[:200]}"
            tar = subprocess.run(["tar", "-x", "-C", tmp], input=arch.stdout,
                                 capture_output=True, timeout=120)
            if tar.returncode != 0:
                return False, f"tar -x rc={tar.returncode}：{tar.stderr.decode('utf-8', 'replace')[:200]}"
            proc = subprocess.run(["git", "apply", "--check", "--whitespace=nowarn", str(patch)],
                                  cwd=tmp, capture_output=True, text=True, timeout=60)
            applied = proc.returncode == 0
            already_applied = False
            if not applied:
                # DS-DEV-732：正向不可应用时补跑 --reverse —— rc=0 说明 patch 内容已
                # 完整存在于 HEAD（形式补正票的合法已应用形态），判 PASS 不再死锁空转；
                # rc≠0（坏 patch / 部分应用 / 内容与 HEAD 无关）维持 fail-closed。
                rev = subprocess.run(
                    ["git", "apply", "--check", "--reverse", "--whitespace=nowarn", str(patch)],
                    cwd=tmp, capture_output=True, text=True, timeout=60)
                applied = rev.returncode == 0
                already_applied = applied
                if not applied:
                    return False, (
                        f"git apply --check（clean HEAD 归档）rc={proc.returncode}："
                        f"{proc.stderr.strip()[:200]}（--reverse 亦不可应用，内容未完整落 HEAD）"
                    )
    except Exception as e:  # noqa: BLE001
        return False, f"clean HEAD 归档校验异常：{e}"
    if already_applied:
        return True, f"git apply --check（clean HEAD 归档）rc=0（patch 内容已在 HEAD 中·已应用）{head_note}（{patch.name}）"
    return True, f"git apply --check（clean HEAD 归档）rc=0{head_note}（{patch.name}）"


def _check_receipt(outbox_dir: Path, tid: str, stage: str, require: bool,
                   attempt: int | None = None) -> tuple[bool, str, dict]:
    """> 回执 stage == 票上阶段、status: done。返回 (ok, detail, receipt_fm)。

    DS-DEV-736 D2：回执若自带 tid/task_id/attempt，必须与当前票一致——
    跨轮旧回执（attempt 不符）不得冒充本轮交付。attempt 字段缺失不在此
    硬拦（旧手写回执兼容），由 monitor 路由前的归属判定 fail-closed 处置。
    """
    done = outbox_dir / f"DONE_{tid}.md"
    if not done.exists():
        if require:
            return False, "缺 DONE_<单号>.md", {}
        return True, "回执由 seal 本步生成（现无既有回执）", {}
    fm, _ = split_frontmatter(done.read_text(encoding="utf-8"))
    if fm.get("status") == "partial":
        return False, "既有回执 status=partial（段回执不得冒充整单 DONE）", fm
    for key in ("tid", "task_id"):
        if fm.get(key) and fm.get(key) != tid:
            return False, f"既有回执 {key}={fm.get(key)!r} ≠ {tid!r}（跨单旧回执）", fm
    if attempt is not None and fm.get("attempt"):
        try:
            if int(fm["attempt"]) != int(attempt):
                return False, (f"既有回执 attempt={fm.get('attempt')!r} ≠ 当前第 {attempt} 次"
                               "（跨轮旧回执，不得误收）"), fm
        except (TypeError, ValueError):
            return False, f"既有回执 attempt={fm.get('attempt')!r} 非整数（归属不可证）", fm
    if fm.get("stage") == "done":
        return False, "既有回执 stage 写成 done（禁）", fm
    if fm.get("stage") != stage:
        return False, f"既有回执 stage={fm.get('stage')!r} ≠ 票上 {stage!r}", fm
    if fm.get("status") != "done":
        return False, f"既有回执 status={fm.get('status')!r}（需 done）", fm
    return True, f"stage={stage} / status=done", fm


# --------------------------------------------------------------------------- #
# DS-DEV-736/738 + 状态单一来源：纯形式分类 / 归档 / 权威轮次 / 段回执 / 租约续期
# --------------------------------------------------------------------------- #
HEARTBEAT_TTL_S = 3600  # 与 queue_monitor.HEARTBEAT_TTL_S 同口径（心跳新鲜=在飞）


def classify_check_result(result: dict) -> str:
    """机械体检失败项分类：``form``（纯形式，受理人补齐不入 bad）/ ``substance``。

    纯形式（05 §十二 / DS-DEV-736 C1）：首行前缀、三必答字段名缺、解释器行、
    Evidence Matrix 段/七列表头命名缺。实质/证据红线（仍硬拦）：交付件缺失、
    E 行缺失、mtime/size/MD5 占位或实算不符、patch 不可应用、K-1、回执归属。
    未知项一律 substance（fail-closed，不因分类放宽）。
    """
    item = str(result.get("item") or "")
    detail = str(result.get("detail") or "")
    if item.startswith(("首行前缀", "三必答", "解释器")):
        return "form"
    if item.startswith("Evidence Matrix") and (
            "无 '## Evidence Matrix' 段" in detail or "无合规七列表头" in detail):
        return "form"
    return "substance"


def split_form_substance(results: list[dict]) -> tuple[list[dict], list[dict]]:
    """失败项拆 (纯形式, 实质)；全过返回 ([], [])。"""
    failed = [r for r in results if not r.get("ok")]
    form = [r for r in failed if classify_check_result(r) == "form"]
    substance = [r for r in failed if classify_check_result(r) != "form"]
    return form, substance


def archive_activity_file(q: "Queue", src: Path, tid: str, attempt: int,
                          reason: str) -> Path | None:
    """把失效退件/旧回执移出活动盘到 ``_state/archive/<tid>.<attempt>/``（保留审计，不删）。

    同名已归档时加时间戳后缀，绝不覆盖历史证据。源不存在返回 None。
    """
    src = Path(src)
    if not src.is_file():
        return None
    dst_dir = q.state / "archive" / f"{tid}.{attempt}"
    dst_dir.mkdir(parents=True, exist_ok=True)
    dst = dst_dir / src.name
    if dst.exists():
        stamp = datetime.now(TZ).strftime("%Y%m%d%H%M%S")
        dst = dst_dir / f"{src.stem}.{stamp}{src.suffix}"
        n = 1
        while dst.exists():
            dst = dst_dir / f"{src.stem}.{stamp}-{n}{src.suffix}"
            n += 1
    os.replace(src, dst)
    log_line(q, "receipt_archived", tid=tid, attempt=attempt, reason=reason,
             src=str(src), dst=str(dst))
    return dst


def _ticket_attempt_of_name(name: str, tid: str) -> int | None:
    prefix, suffix = f"{tid}.", ".md"
    if name.startswith(prefix) and name.endswith(suffix):
        mid = name[len(prefix):-len(suffix)]
        if mid.isdigit():
            return int(mid)
    return None


def active_ticket_attempt(q: "Queue", tid: str, stage: str | None = None) -> int | None:
    """当前轮次权威来源：inbox/claimed 活动票的最大 attempt（状态单一来源）。

    outbox/bad/pm_inbox 是已交付/已退件的历史落点，**不**决定当前轮次——
    返工票 .4 已在 claimed 时，outbox 里的 .3 旧回执不得把轮次拉回 .3。
    stage 给定时只认同阶段活动票。
    """
    best: int | None = None
    dirs = [q.inbox] + [q.claimed_role(r) for r in ROLES]
    for d in dirs:
        if not d.is_dir():
            continue
        for p in sorted(d.glob(f"{tid}.*.md")):
            a = _ticket_attempt_of_name(p.name, tid)
            if a is None:
                continue
            if stage is not None:
                try:
                    if read_ticket(p).get("stage") != stage:
                        continue
                except OSError:
                    continue
            best = a if best is None else max(best, a)
    return best


def seen_max_attempt(q: "Queue", tid: str) -> int:
    """各区已见最大 attempt（仅用于新轮次编号防撞号，不决定当前轮次）。"""
    best = 0
    for d in (q.inbox, q.bad, q.pm_inbox, q.state / "void",
              *[q.claimed_role(r) for r in ROLES]):
        if d.is_dir():
            for p in d.glob(f"{tid}.*.md"):
                a = _ticket_attempt_of_name(p.name, tid)
                if a:
                    best = max(best, a)
    if q.outbox.is_dir():
        for dd in q.outbox.glob(f"{tid}.*"):
            if dd.is_dir():
                a = _ticket_attempt_of_name(dd.name + ".md", tid)
                if a:
                    best = max(best, a)
    # pm_inbox 摘要名无 attempt，读正文 attempt=<n>
    for p in (q.pm_inbox / f"{tid}.md", q.pm_inbox / "_accepted" / f"{tid}.md"):
        if p.is_file():
            m = re.search(r"attempt\s*=\s*(\d+)",
                          p.read_text(encoding="utf-8", errors="replace"))
            if m:
                best = max(best, int(m.group(1)))
    return best


def receipt_identity(fm: dict, tid: str, attempt: int,
                     stage: str | None = None) -> tuple[bool, str]:
    """回执归属严格判定（monitor 路由前）：tid/attempt/status/stage 须可证属本轮。

    attempt 缺失 = 无法证明归属 → False（fail-closed 转待人工核，不推进、
    不入 bad 销票）。段回执 status=partial 永不作整单回执。
    """
    if fm.get("status") == "partial":
        return False, "status=partial 段回执不得作整单交付"
    if fm.get("status") != "done":
        return False, f"status={fm.get('status')!r}（需 done）"
    for key in ("tid", "task_id"):
        if fm.get(key) and fm.get(key) != tid:
            return False, f"{key}={fm.get(key)!r} ≠ {tid!r}"
    if not fm.get("attempt"):
        return False, "attempt 缺失，无法证明回执归属本轮"
    try:
        if int(fm["attempt"]) != int(attempt):
            return False, f"attempt={fm.get('attempt')!r} ≠ 当前第 {attempt} 次（跨轮旧回执）"
    except (TypeError, ValueError):
        return False, f"attempt={fm.get('attempt')!r} 非整数"
    if stage is not None and fm.get("stage") != stage:
        return False, f"stage={fm.get('stage')!r} ≠ {stage!r}"
    return True, "归属可证"


# --- DS-DEV-738 长单段回执 ------------------------------------------------- #
_SEGMENT_RE = re.compile(r"^DONE_(.+)\.p(\d+)\.md$")


def parse_segment_receipt(path: Path, tid: str) -> dict | None:
    """解析段回执 DONE_<tid>.p<k>.md；非段回执/不合规返回 None。

    合规：文件名段号 == front-matter segment 的 k、status=partial、tid 一致。
    """
    m = _SEGMENT_RE.match(Path(path).name)
    if not m or m.group(1) != tid:
        return None
    k = int(m.group(2))
    try:
        fm, _ = split_frontmatter(Path(path).read_text(encoding="utf-8"))
    except OSError:
        return None
    if fm.get("status") != "partial":
        return None
    if fm.get("tid") and fm.get("tid") != tid:
        return None
    if fm.get("task_id") and fm.get("task_id") != tid:
        return None
    total = None
    seg = str(fm.get("segment") or "")
    sm = re.fullmatch(r"(\d+)\s*/\s*(\d+)", seg)
    if sm:
        if int(sm.group(1)) != k:
            return None
        total = int(sm.group(2))
    elif seg:
        return None
    att = None
    if fm.get("attempt"):
        try:
            att = int(fm["attempt"])
        except (TypeError, ValueError):
            return None
    return {"segment": k, "total": total, "attempt": att,
            "stage": fm.get("stage"), "path": str(path)}


def segment_resume(q: "Queue", tid: str, attempt: int | None = None,
                   role: str | None = None,
                   repo_root: Path | None = None) -> dict:
    """续跑指针：已封章段的连续最大段号 resume（无段回执 resume=0）。

    扫描 outbox/<tid>.<attempt>/ 与 sessions/<role>/ 两处段回执（§十五落点
    sessions，outbox 为同票副本）；attempt 已知时只认该轮段回执（fm attempt
    缺失的 sessions 段回执按当前轮认账——段回执只作指针、不推进整单）。
    resume 取 1..k 连续齐全的最大 k，缺段不跳段（防丢未完成段）。
    """
    if attempt is None:
        attempt = active_ticket_attempt(q, tid)
    found: dict[int, dict] = {}
    dirs: list[Path] = []
    if attempt is not None:
        dirs.append(q.outbox / f"{tid}.{attempt}")
    elif q.outbox.is_dir():
        dirs += [d for d in sorted(q.outbox.glob(f"{tid}.*")) if d.is_dir()]
    base = Path(repo_root) if repo_root else REPO_ROOT
    sess = base / "orchestrator" / "v1" / "sessions"
    if role:
        dirs.append(sess / role)
    elif sess.is_dir():
        dirs += [d for d in sorted(sess.iterdir()) if d.is_dir()]
    for d in dirs:
        if not d.is_dir():
            continue
        for p in sorted(d.glob(f"DONE_{tid}.p*.md")):
            info = parse_segment_receipt(p, tid)
            if info is None:
                continue
            if attempt is not None and info["attempt"] is not None \
                    and info["attempt"] != attempt:
                continue
            found.setdefault(info["segment"], info)
    resume = 0
    while resume + 1 in found:
        resume += 1
    total = next((i["total"] for i in found.values() if i.get("total")), None)
    return {"resume": resume, "next_segment": resume + 1, "total": total,
            "segments": sorted(found), "attempt": attempt}


# --- 租约心跳续期 ---------------------------------------------------------- #
def _heartbeat_state_dir() -> Path:
    env = (os.environ.get("FT_CODEBUDDY_STATE_DIR") or "").strip()
    if env:
        return Path(env)
    return REPO_ROOT / "orchestrator" / "v1" / "state" / "codebuddy_oneshot"


def heartbeat_fresh(claimant: str | None,
                    now_epoch: float | None = None) -> bool | None:
    """claimant 会话心跳是否新鲜：True 新鲜 / False 缺失或过期 / None 不可判。

    sid-*/codebuddy-* 按会话心跳文件判；hand@*/pid-* 不可判（不续期、不误杀）。
    """
    s = (claimant or "").strip()
    if not s or s.startswith("hand@") or s.lower().startswith("pid-"):
        return None
    sid = s
    for prefix in ("sid-", "codebuddy-"):
        if s.startswith(prefix):
            sid = s[len(prefix):]
            break
    p = _heartbeat_state_dir() / f"{sid}.heartbeat"
    if not p.is_file():
        # 非 sid 形态且无同名心跳文件 → 不可判；sid 形态缺心跳 → 已死口径
        return False if s != sid else None
    try:
        ts = float(p.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return False
    now = time.time() if now_epoch is None else now_epoch
    return (now - ts) <= HEARTBEAT_TTL_S


def renew_lease_if_heartbeat_fresh(q: "Queue", ticket_path: Path,
                                   now: datetime | None = None,
                                   lease_hours: float = LEASE_HOURS) -> dict | None:
    """心跳新鲜且租约已过期/剩余不足半程 → lease_until 延长 lease_hours。

    返回续期记录；不续期返回 None。只改 claimed 票面 lease 字段与续期计数，
    不改 attempt/claimant 语义。心跳文件只在投递时写、会话内由外部刷新——
    心跳一旦过期即不再续期，租约到期后照常回收（不无限续命）。
    """
    ticket_path = Path(ticket_path)
    if not ticket_path.is_file():
        return None
    try:
        fm, body = split_frontmatter(ticket_path.read_text(encoding="utf-8"))
    except OSError:
        return None
    if not fm or heartbeat_fresh(fm.get("claimant")) is not True:
        return None
    now = now or datetime.now(TZ)
    lease = parse_iso(fm.get("lease_until"))
    if lease is not None and (lease - now).total_seconds() > lease_hours * 1800:
        return None  # 剩余 > 半程，无需续
    new_lease = (now + timedelta(hours=lease_hours)).isoformat(timespec="seconds")
    try:
        cnt = int(fm.get("lease_renew_count", "0") or 0) + 1
    except ValueError:
        cnt = 1
    fm["lease_until"] = new_lease
    fm["lease_renew_count"] = str(cnt)
    fm["lease_renewed_at"] = now.isoformat(timespec="seconds")
    write_ticket(ticket_path, fm, body)
    rec = {"tid": fm.get("tid"), "attempt": fm.get("attempt"),
           "claimant": fm.get("claimant"), "lease_until": new_lease,
           "lease_renew_count": cnt}
    log_line(q, "lease_renewed", **rec)
    return rec


# --------------------------------------------------------------------------- #
# K-1 禁改路径判域（DS-DEV-359 M4 起；DS-DEV-722 T22-1..T22-3 改为「只判 patch 目标路径」）
# --------------------------------------------------------------------------- #
# 线别常量：与 orchestrator/v1/state_map.py `line_section` 同口径。本脚本是独立
# sidecar（sys.path 只有 scripts/），不 import orchestrator 包；改线别口径时两处须同步。
TICKET_LINE_PREFIX = {"DS": "DS", "SL": "SL"}

# 红线域（所有线）：data/** 与 config/*_connector.json
RED_LINE_DOMAINS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"^data(?:/|$)"), "data/ 数据域"),
    (re.compile(r"^config/[^/]*_connector\.json$"), "config/*_connector.json"),
)

# 跨线域：本线代码域（SL 不得改 DS 代码域；DS 不得改策略线因子代码域）
CROSS_LINE_DOMAINS: dict[str, tuple[str, ...]] = {
    "SL": ("scripts/", "orchestrator/"),
    "DS": ("src/factors/",),
}

# 正文文字提及（仅告警，不判失败；DS-DEV-722 T22-2）
TEXT_DOMAIN_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"data/[\w.*-]+"), "data/ 路径引用"),
    (re.compile(r"\bSL-[A-Z]{1,4}-\d+\b"), "SL-* 策略线单号"),
    (re.compile(r"虚拟团队/纲领/[\w.\-]+\.md"), "纲领正文路径"),
)


def ticket_line(tid: str) -> str:
    """线别常量判定：DS-*→DS（系统线），SL-*→SL（策略线）；其余 UNKNOWN。"""
    m = re.match(r"^(DS|SL)-", str(tid).strip().upper())
    return TICKET_LINE_PREFIX.get(m.group(1), "UNKNOWN") if m else "UNKNOWN"


def _split_git_diff_paths(rest: str) -> list[str]:
    """拆 `diff --git a/<p> b/<p>` 的两个路径 token（允许 C 引号包裹）。"""
    try:
        return shlex.split(rest)
    except ValueError:
        return rest.split()


def _unquote_git_path(tok: str) -> str:
    """反转义 git C 引号路径（八进制字节不还原；域判据只看 ASCII 前缀）。"""
    if len(tok) >= 2 and tok.startswith('"') and tok.endswith('"'):
        tok = tok[1:-1]
        tok = re.sub(r'\\([\\"tn])', lambda m: {"\\": "\\", '"': '"', "t": "\t", "n": "\n"}[m.group(1)], tok)
    return tok


def _patch_target_paths(text: str) -> list[str]:
    """解析 patch 文本，返回全部被改动的目标路径（去 a/ b/ 前缀，去重排序）。

    覆盖 `diff --git` 头、`---`/`+++` 行、rename/copy 行；`/dev/null` 跳过。
    """
    paths: set[str] = set()

    def add(raw: str) -> None:
        tok = _unquote_git_path(raw.strip().split("\t", 1)[0].strip())
        if not tok or tok == "/dev/null":
            return
        if tok.startswith(("a/", "b/")):
            tok = tok[2:]
        if tok:
            paths.add(tok)

    for ln in text.splitlines():
        if ln.startswith("diff --git "):
            for tok in _split_git_diff_paths(ln[len("diff --git "):]):
                add(tok)
        elif ln.startswith(("+++ ", "--- ")):
            add(ln[4:])
        elif ln.startswith(("rename from ", "rename to ", "copy from ", "copy to ")):
            add(ln.split(" ", 2)[2])
    return sorted(paths)


def _patch_target_paths_via_git(patch_file: Path, repo: Path | None = None) -> list[str]:
    """用 `git apply --numstat -z` 取 patch 实际目标路径（Git 2.43，DS-DEV-722 R7 适配）。

    R7 要求以 git 解析出的实际目标路径为准，不能按正文或 hunk 内容猜路径。
    numstat 对 rename/copy 只输出新路径（git 语义）；路径字段为 NUL 分隔。
    解析失败（rc≠0）抛 RuntimeError，由 K-1 判失败（fail-closed）。
    """
    cmd = ["git"]
    if repo is not None:
        cmd += ["-C", str(repo)]
    # --allow-empty：空/仅头部桩补丁（dev716 等既有测试）由 git 解析为空路径集，
    # K-1 不据此判失败；格式闸门仍由 K-2 `git apply --check` 负责（不放松）。
    cmd += ["apply", "--numstat", "-z", "--allow-empty", "--", str(patch_file)]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(
            f"git apply --numstat rc={proc.returncode}: {proc.stderr.strip()[:200]}"
        )
    paths: list[str] = []
    for rec in proc.stdout.split("\0"):
        if not rec:
            continue
        parts = rec.split("\t", 2)
        if len(parts) == 3 and parts[2] and parts[2] != "/dev/null":
            paths.append(parts[2])
    return sorted(set(paths))


# ⑥-A 规则 6：`scripts/slde*.py`、`scripts/sld*.py` 是策略线数据工程脚本，
# 按脚本名定线、不限层级（用户 2026-12-28 裁定 (a)，PM-1691 更正）。
# SL 票的 scripts/ 跨线域豁免覆盖直属文件与本线命名子目录 `scripts/slde*/`、
# `scripts/sld*/` 下的 .py 脚本（任意层级）；不放开任意子目录（如 scripts/sub/）、
# 不放开非 .py 文件，不按单号整票豁免、不把未定路径类推为本线；
# K-1 过不等于授权改文件。
SL_OWN_SCRIPT_RE = re.compile(r"^scripts/(?:slde|sld)[^/]*(?:/[^/]+)*\.py$")


def _is_sl_own_script(path: str) -> bool:
    return bool(SL_OWN_SCRIPT_RE.match(path))


def _forbidden_path_hits(tid: str, patch_files: list[Path],
                         repo: Path | None = None) -> list[tuple[str, str]]:
    """K-1 路径判域：patch 实际目标路径命中红线域/本线跨线域即列命中。

    返回 [(目标路径, 命中原因)]；空列表 = 通过。目标路径取自
    `_patch_target_paths_via_git`（git apply --numstat -z），不判正文文字
    （正文提及走 `_text_domain_refs` → warning，T22-2）。
    """
    line = ticket_line(tid)
    cross = CROSS_LINE_DOMAINS.get(line, ())
    hits: list[tuple[str, str]] = []
    seen: set[str] = set()
    for patch_file in patch_files:
        for path in _patch_target_paths_via_git(patch_file, repo):
            if path in seen:
                continue
            seen.add(path)
            reason = next((why for rx, why in RED_LINE_DOMAINS if rx.match(path)), "")
            if not reason and cross:
                for d in cross:
                    if path == d.rstrip("/") or path.startswith(d):
                        if line == "SL" and d == "scripts/" and _is_sl_own_script(path):
                            continue  # 本线数据工程脚本豁免（⑥-A 规则 6）
                        reason = f"{d} 跨线代码域"
                        break
            if reason:
                hits.append((path, f"[{line}] {reason}"))
    return hits


def _text_domain_refs(paths: list[Path]) -> list[tuple[str, str, str]]:
    """正文文字提及禁改域（逐文件每模式首个命中）：[(文件名, token, 原因)]。

    仅用于 K-1 warning（T22-2），不参与失败判定。
    """
    refs: list[tuple[str, str, str]] = []
    for p in paths:
        try:
            text = p.read_text(encoding="utf-8")
        except Exception:
            continue
        for pat, reason in TEXT_DOMAIN_PATTERNS:
            m = pat.search(text)
            if m:
                refs.append((p.name, m.group(0), reason))
    return refs


def _forbidden_domain_refs(paths: list[Path]) -> list[str]:
    """K-1 历史接口（DS-DEV-359 M4）：正文禁改域 grep，返回 `文件: 原因 @ token`。

    保留原签名/返回风格供既有调用方（test_dev360_fixes M4）读取；自 DS-DEV-722
    起 seal 不再用其判失败，只由 `_text_domain_refs` 转 warning。
    """
    return [f"{fname}: {reason} @ {tok!r}" for fname, tok, reason in _text_domain_refs(paths)]


def check_delivery(queue_root: Path, tid: str, role: str, attempt: int, stage: str,
                   repo_root: Path | None = None, baseline: str | None = None,
                   require_receipt: bool = True) -> list[dict]:
    """跑协议 §五 机械体检，返回逐项结果 [{item, ok, detail}]。

    seal:     require_receipt=False（本条回执由本步生成，但既有回执若有须合法）
    monitor:  require_receipt=True （只处理已盖章的 outbox）
    """
    q = Queue(queue_root)
    outbox_dir = q.outbox / f"{tid}.{attempt}"
    results: list[dict] = []

    def add(item, ok, detail):
        rec = {"item": item, "ok": bool(ok), "detail": detail}
        # DS-DEV-736 C1：失败项带 form/substance 分类，受理前机械门据此
        # 决定纯形式转补齐还是实质入 bad（分类口径唯一源 classify_check_result）。
        rec["kind"] = classify_check_result(rec)
        results.append(rec)

    if not outbox_dir.is_dir():
        add("交付目录存在", False, f"缺 {outbox_dir}")
        return results
    add("交付目录存在", True, str(outbox_dir))

    # 1 交付文件存在 & >200B
    doc = _find_main_doc(outbox_dir, role, tid)
    if doc is None:
        add("交付文件存在>200B", False, "缺交付主文件")
        add("首行前缀", False, "无交付文件")
        text = ""
    else:
        size = doc.stat().st_size
        add("交付文件存在>200B", size > 200, f"{doc.name} {size}B")
        text = doc.read_text(encoding="utf-8", errors="replace")
        # 2 首行前缀
        first = _first_nonempty_line(text)
        pref = DOC_PREFIX.get(role, "# 交付：")
        add("首行前缀", first.startswith(pref), f"首行={first[:40]!r}（需 {pref!r}）")

    # 3 Evidence Matrix 七列 + E1–E5
    ok_m, det_m = _check_matrix(text)
    add("Evidence Matrix 七列(E1–E5)", ok_m, det_m)

    # 4 三必答声明三字段
    miss = [x for x in THREE_ANSWERS if x not in text]
    add("三必答声明三字段", not miss, "齐" if not miss else f"缺：{miss}")

    # 5 patch 可应用（dev/de）
    ok_p, det_p = _check_patch(outbox_dir, tid, role, repo_root, baseline)
    add("patch 可应用（基线 --check）", ok_p, det_p)

    # 6 回执 stage/status
    ok_r, det_r, _ = _check_receipt(outbox_dir, tid, stage, require_receipt,
                                    attempt=attempt)
    add("回执 stage/status", ok_r, det_r)

    # 7 K-1 禁改路径判域（DS-DEV-359 M4；DS-DEV-722 T22-1..T22-4 改为只判 patch 目标路径）
    #    失败判据：patch 目标路径命中红线域（data/**、config/*_connector.json）
    #              或本线跨线域（SL→scripts/ orchestrator/；DS→src/factors/）。
    #    正文文字提及 → warning（T22-2）；无 patch → N/A 判过（T22-3）。
    #    只对**本次 outbox 交付件目录**内 patch 判域（outbox_dir 全量），不做 diff 归属裁决。
    outbox_files = list(outbox_dir.iterdir()) if outbox_dir.is_dir() else []
    patch_files = sorted(outbox_dir.glob("patch-*.patch")) if outbox_dir.is_dir() else []
    if role not in PATCH_ROLES:
        path_hits: list[tuple[str, str]] = []
        k1_detail = f"N/A（{role} 无 patch 要求，纯文档单按 T22-3 判过）"
    elif not patch_files:
        path_hits = []
        k1_detail = "无 patch 可判（缺 patch 由 K-2 判）"
    else:
        try:
            path_hits = _forbidden_path_hits(tid, patch_files, repo_root)
            k1_detail = ("；".join(f"{p} → {reason}" for p, reason in path_hits)
                         if path_hits else f"patch 目标路径未命中禁改域（已判 {len(patch_files)} 个补丁）")
        except Exception as e:  # noqa: BLE001
            path_hits = [("<patch>", f"目标路径解析失败：{e}")]
            k1_detail = f"目标路径解析失败（fail-closed）：{e}"
    fail_paths = {p for p, _ in path_hits}
    warn_msgs: list[str] = []
    seen_warn: set[tuple[str, str]] = set()
    for fname, tok, reason in _text_domain_refs(outbox_files):
        if tok in fail_paths or (fname, tok) in seen_warn:
            continue
        seen_warn.add((fname, tok))
        warn_msgs.append(f"{fname}: 正文提及 {tok!r}（{reason}）→ 仅告警，不计失败")
    add("禁改路径判域（K-1）", not path_hits, k1_detail)
    if warn_msgs:
        results[-1]["warnings"] = warn_msgs

    # A：check_delivery 全部通过时，原子写 outbox/.accepted_manifest.json。
    # 收录范围严格限定为「交付件 + patch」，不含清单自身、回执与无关文件；
    # 每件记录 size/MD5/mtime，供 PM 受理时核对冻结（幂等：重跑只覆盖同内容清单）。
    # T18-2（DS-DEV-718）：清单为空 = 受理空转（如 qa/ar 交付件不匹配 glob），
    #   须 fail-closed 拒绝冻结 `[]`，不得静默通过。
    all_ok = all(item["ok"] for item in results)
    if all_ok:
        meta_list = _artifact_manifest(outbox_dir, tid, role)
        if not meta_list:
            results.append({
                "item": "accepted_manifest",
                "ok": False,
                "detail": f"受理清单为空（role={role!r} 无匹配主交付件），拒绝冻结 []",
            })
            return results

        manifest_path = outbox_dir / ".accepted_manifest.json"
        tmp_name: str | None = None
        try:
            with tempfile.NamedTemporaryFile(
                    "w", encoding="utf-8", dir=outbox_dir,
                    prefix=".accepted_manifest.", suffix=".tmp",
                    delete=False) as tmp:
                tmp_name = tmp.name
                json.dump(meta_list, tmp, indent=2, ensure_ascii=False)
                tmp.flush()
                os.fsync(tmp.fileno())
            os.replace(tmp_name, manifest_path)
        except Exception as e:
            if tmp_name:
                try:
                    Path(tmp_name).unlink(missing_ok=True)
                except Exception:
                    pass
            results.append({
                "item": "accepted_manifest",
                "ok": False,
                "detail": f"写冻结清单失败：{e}",
            })
        else:
            results.append({
                "item": "accepted_manifest",
                "ok": True,
                "detail": f"冻结清单：{len(meta_list)} 件（交付+patch）",
            })

    return results


# --------------------------------------------------------------------------- #
# 命令实现
# --------------------------------------------------------------------------- #
def cmd_init(args) -> int:
    q = Queue(Path(args.queue_root))
    created = []
    for d in q.dirs():
        if not d.exists():
            d.mkdir(parents=True, exist_ok=True)
            created.append(str(d))
    print(f"[init] queue_root={q.root}")
    print(f"[init] 新建 {len(created)} 个目录（已存在则跳过）")
    for d in q.dirs():
        print(f"  - {d}")
    return 0


def _fingerprint_gate(q: "Queue", tid: str) -> tuple[bool, str]:
    """G-4 接线：发票前机核派单「取件指纹」表行（路径/size/MD5）。

    - 派单文件不存在（新单未定稿/沙箱）→ 放行（SKIP），不造单不阻断；
    - 存在且表行不一致 → 拒绝发票（fail-closed），提示以 dump 输出重写；
    - 校验器缺失 → 放行但记 WARN（不因工具缺位卡死流转）。
    """
    flow = q.root.parent
    script = Path(__file__).resolve().parent / "fingerprint_check.py"
    if not script.is_file():
        return True, "校验器缺失（scripts/fingerprint_check.py），跳过 G-4 机核"
    proc = subprocess.run(
        [sys.executable, str(script), "verify-dispatch",
         "--tid", tid, "--flow", str(flow)],
        capture_output=True, text=True,
    )
    detail = (proc.stdout or "").strip().splitlines()
    tail = detail[-1] if detail else (proc.stderr or "").strip()[:200]
    return proc.returncode == 0, tail


def cmd_issue(args) -> int:
    q = Queue(Path(args.queue_root))
    try:
        role = role_from_tid(args.tid)
    except ValueError as e:
        print(f"[issue] 失败：{e}", file=sys.stderr)
        return 2
    if args.role and args.role != role:
        print(f"[issue] 失败：--role={args.role} 与单号推导 {role} 不一致", file=sys.stderr)
        return 2
    stage = args.stage
    if stage == "done":
        print("[issue] 失败：stage 禁写 done", file=sys.stderr)
        return 2
    priority = args.priority
    if priority not in PRIORITIES:
        print(f"[issue] 失败：priority={priority} 不在 {PRIORITIES}", file=sys.stderr)
        return 2
    attempt = int(args.attempt)
    dst = q.inbox / ticket_basename(args.tid, attempt)
    if dst.exists():
        print(f"[issue] 失败：票已存在 {dst}（不覆盖）", file=sys.stderr)
        return 2
    fp_ok, fp_detail = (True, "SKIP：--skip-fingerprint 豁免") if args.skip_fingerprint \
        else _fingerprint_gate(q, args.tid)
    if not fp_ok:
        print(f"[issue] 失败：G-4 取件指纹机核不通过 —— {fp_detail}", file=sys.stderr)
        print("[issue] 处置：python3 scripts/fingerprint_check.py dump --tid "
              f"{args.tid} 重出指纹后重试；确属刻意豁免用 --skip-fingerprint 并写理由",
              file=sys.stderr)
        return 2
    q.inbox.mkdir(parents=True, exist_ok=True)
    fm = make_ticket_fm(args.tid, role, stage, priority, attempt, args.pointer, args.by)
    body = make_ticket_body(args.tid, role, attempt, args.pointer, args.title)
    if not atomic_create_ticket(dst, fm, body):
        print(f"[issue] 失败：票已存在 {dst}（不覆盖）", file=sys.stderr)
        return 2
    log_line(q, "issue", tid=args.tid, role=role, attempt=attempt, priority=priority,
             path=str(dst), fingerprint=fp_detail[:120])
    print(f"[issue] 发票 {dst}")
    print(f"[issue] role={role} stage={stage} priority={priority} attempt={attempt}")
    print(f"[issue] G-4 取件指纹：{fp_detail}")
    return 0


def _session_claimant(*, proc_root: str | None = None,
                      start_pid: int | None = None) -> str:
    """D-4（DS-DEV-713）：默认 claimant 必须指向**会话进程**，不能是 claim 进程自身。

    `queue_ticket.py claim` 是会话里一次性跑完即退出的子进程；若把 `pid-<自身>` 写进
    claimant，D-4 下一轮就会判「claimant 已死」把票退回 inbox，配合 D-1 冷却穿透
    形成「每分钟退回 + 重新唤醒」风暴（2026-12-26 真跑实测）。
    沿父链向上找**最外层** cmdline 含 `zcode` 的进程（通常是 `zcode --prompt ...`
    会话宿主），它随会话存活；找不到才退回 claim 进程 pid（旧行为）。
    `proc_root` / `start_pid` 仅供单测注入假 `/proc` 链。
    """
    root = Path(proc_root or os.environ.get("FT_QUEUE_PROC_ROOT", "/proc"))
    me = os.getpid() if start_pid is None else start_pid
    pid = me
    top = None
    for _ in range(16):
        try:
            st = (root / str(pid) / "stat").read_bytes().split()
            ppid = int(st[3])
            cl = (root / str(pid) / "cmdline").read_bytes().lower()
        except (OSError, ValueError, IndexError):
            break
        if pid != me and b"zcode" in cl:
            top = pid
        if ppid <= 1:
            break
        pid = ppid
    return f"pid-{top if top is not None else me}"


def cmd_claim(args) -> int:
    q = Queue(Path(args.queue_root))
    role = args.role
    if role not in ROLES:
        print(f"[claim] 失败：role={role} 不在 {ROLES}", file=sys.stderr)
        return 2
    tickets = [t for t in iter_tickets(q.inbox) if t.get("role") == role]
    ordered_t = ordered(tickets)
    claimant = args.claimant or os.environ.get("FT_SESSION_ID") or _session_claimant()
    for t in ordered_t:
        # 长任务单例预检（纲领/05 §十六）：同 tid 已登记长进程还活着时不领票
        # （票留 inbox），防会话死亡重投后旧 screen 未死、新会话再起一份双跑。
        # 登记表为空/损坏时 fail-open，不阻断正常 claim。
        try:
            import task_singleton as _ts
            _st = _ts.status(q.state / "task_singleton", str(t.get("tid") or ""))
            if _st.get("alive"):
                log_line(q, "claim_singleton_blocked", tid=t.get("tid"),
                         role=role, attempt=t.get("attempt"),
                         singleton_pid=_st.get("pid"),
                         marker=_st.get("marker"))
                print(f"[claim] 跳过 {t.get('tid')}：同单长进程 pid="
                      f"{_st.get('pid')} 仍存活（单例锁），票留 inbox 不双跑")
                continue
        except Exception:
            pass
        src = Path(t["_path"])
        dst = q.claimed_role(role) / src.name
        dst.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.replace(src, dst)  # 同盘移动：抢到的那个进程成功，其余抛 FileNotFoundError
        except (FileNotFoundError, OSError):
            continue  # 被别的会话抢走，看下一张
        # 抢到后写入 claimant / lease_until
        fm, body = split_frontmatter(dst.read_text(encoding="utf-8"))
        lease_until = (datetime.now(TZ) + timedelta(hours=args.lease_hours)).isoformat(timespec="seconds")
        fm["claimant"] = claimant
        fm["claimed_at"] = now_iso()
        fm["lease_until"] = lease_until
        write_ticket(dst, fm, body)
        log_line(q, "claim", tid=t.get("tid"), role=role, attempt=t.get("attempt"),
                 claimant=claimant, lease_until=lease_until, path=str(dst))
        # DS-DEV-738 C2：续跑指针——已封章段连续最大号，从 resume+1 继续不重做。
        seg = segment_resume(q, t.get("tid"),
                             attempt=int(t.get("attempt", "1") or 1), role=role,
                             repo_root=getattr(args, "repo_root", None))
        # checkpoint 续跑提示显式注入 claim 输出（纲领/05 §十六）：新会话
        # 不必自己猜从哪段续、长任务如何防双跑。
        try:
            import task_singleton as _ts
            resume_hint = _ts.format_resume_hint(seg, str(t.get("tid") or ""))
        except Exception:
            resume_hint = (f"【checkpoint续跑】resume={seg['resume']}，"
                           f"从第 {seg['next_segment']} 段继续，"
                           "已封章段不重做、缺段不跳段。")
        if args.json:
            print(json.dumps({"status": "claimed", "tid": t.get("tid"), "role": role,
                              "attempt": int(t.get("attempt", "1") or 1),
                              "path": str(dst), "lease_until": lease_until,
                              "stage": fm.get("stage"), "pointer": fm.get("pointer"),
                              "resume": seg["resume"],
                              "next_segment": seg["next_segment"],
                              "segment_total": seg["total"],
                              "segments": seg["segments"],
                              "resume_hint": resume_hint},
                             ensure_ascii=False))
        else:
            print(f"[claim] 领到 {t.get('tid')}（{role}，第 {t.get('attempt')} 次）")
            print(f"[claim] 已移到 {dst}")
            print(f"[claim] claimant={claimant} lease_until={lease_until}")
            print(f"[claim] resume: {seg['resume']}（下一段 {seg['next_segment']}"
                  f"{'/' + str(seg['total']) if seg['total'] else ''}，已封章段 {seg['segments']}）")
            print(f"[claim] {resume_hint}")
            print("-" * 60)
            print(body.rstrip())
            print("-" * 60)
        return 0
    # 无票
    if args.json:
        print(json.dumps({"status": "idle", "role": role, "msg": "无任务，待命"}, ensure_ascii=False))
    else:
        print("无任务，待命")
    return 0


SEAL_FAIL_NOTE_MAX = 200
SEAL_FAIL_MAX_COUNT = 3  # C2：seal_fail 达上限 → 由 queue_monitor 隔离到 bad/
SEAL_FAIL_BASE_S = 60  # C2：指数退避底时长（秒）1m / 2m / 4m


def _seal_fail_backoff_s(count: int) -> int:
    """C2（DS-DEV-733）：第 n 次 seal 失败的退避时长 = base * 2^(n-1)。

    1 → 60s、2 → 120s、3 → 240s；n<=0 按 1 次算（不产生 0 退避）。
    """
    n = max(int(count or 0), 1)
    return SEAL_FAIL_BASE_S * (2 ** (n - 1))


def _seal_fail_at_epoch(fm: dict | None) -> float | None:
    """读票面 `seal_fail_at`（epoch 秒，C2 退避起点）；缺失/坏值 → None。"""
    if not fm:
        return None
    try:
        return float(fm.get("seal_fail_at") or "")
    except (TypeError, ValueError):
        return None


def seal_fail_backoff_remaining(fm: dict | None, now_epoch: float | None = None) -> float:
    """C2：票面当前处于退避期的剩余秒数；不在退避期 → 0.0。"""
    at = _seal_fail_at_epoch(fm)
    if at is None:
        return 0.0
    try:
        count = int(fm.get("seal_fail_count", "0") or 0)
    except (TypeError, ValueError):
        count = 0
    if count <= 0:
        return 0.0
    now = time.time() if now_epoch is None else now_epoch
    return max(0.0, at + _seal_fail_backoff_s(count) - now)


def _note_seal_fail_on_ticket(ticket_path: Path, failed: list[str] | None,
                              count_failure: bool = True) -> bool:
    """T21-1/T21-2/T21-3 + C2：best-effort 把 seal 失败项回传 claimed 票 front-matter。

    failed 非空 → seal_fail_count 累加、last_seal_fail 写 `; ` 连接的失败项（≤200 字符）、
                  seal_fail_at 写当前 epoch（C2 退避起点）；
    failed=None → 归零（seal_fail_count=0、last_seal_fail 清空、seal_fail_at 移除），
                  无历史痕则免写。
    隔离（达 SEAL_FAIL_MAX_COUNT → `_queue/bad/`）由
    `queue_monitor._seal_fail_isolate_round()` 执行，本函数只做「记账」——
    保持 DS-DEV-721 单测口径不变（seal 本身不因隔离而失败）。
    票不存在/不可写/格式异常一律返回 False，不抛异常、不阻断 seal。
    """
    try:
        if not ticket_path.is_file():
            return False
        fm, body = split_frontmatter(ticket_path.read_text(encoding="utf-8"))
        if not fm:
            return False
        if failed is None:
            if not any(k in fm for k in ("seal_fail_count", "last_seal_fail", "seal_fail_at")):
                return True
            fm["seal_fail_count"] = "0"
            fm["last_seal_fail"] = ""
            fm.pop("seal_fail_at", None)
        else:
            try:
                prev = int(fm.get("seal_fail_count", "0") or 0)
            except ValueError:
                prev = 0
            # DS-DEV-736 C5：纯形式失败不计补交/seal 失败次数（count_failure=False），
            # 只留痕待受理补齐，不触发 3 次隔离入 bad。
            fm["seal_fail_count"] = str(prev + 1 if count_failure else prev)
            fm["last_seal_fail"] = "; ".join(failed)[:SEAL_FAIL_NOTE_MAX]
            if count_failure:
                fm["seal_fail_at"] = f"{time.time():.6f}"
        write_ticket(ticket_path, fm, body)
        return True
    except Exception:
        return False


def cmd_seal(args) -> int:
    q = Queue(Path(args.queue_root))
    hits = find_claimed(q, args.tid)
    if not hits:
        # 也可能是 seal 前已被 monitor 处理/票不在 claimed：报错
        print(f"[seal] 失败：claimed/ 下找不到 {args.tid}", file=sys.stderr)
        return 2
    if len(hits) > 1:
        print(f"[seal] 失败：claimed/ 下 {args.tid} 有多张（{len(hits)}）", file=sys.stderr)
        return 2
    t = hits[0]
    role = t.get("role")
    stage = t.get("stage")
    attempt = int(t.get("attempt", "1") or 1)
    if getattr(args, "role", None) and args.role != role:
        print(f"[seal] 失败：--role={args.role} 与票上 {role} 不一致", file=sys.stderr)
        return 2
    if stage == "done" or (getattr(args, "stage", None) and args.stage == "done"):
        print("[seal] 失败：stage 禁写 done（fail-closed）", file=sys.stderr)
        return 1
    if getattr(args, "stage", None) and args.stage != stage:
        print(f"[seal] 失败：--stage={args.stage} ≠ 票上 stage={stage}", file=sys.stderr)
        return 1

    repo_root = Path(args.repo_root) if getattr(args, "repo_root", None) else None

    # DS-DEV-738：段封章 seal --segment k/total —— 只认账该段，不进整单：
    # 不写 DONE_<tid>.md、不写 sessions 整单 DONE、不释放 claimed、不清未完成段。
    segment = getattr(args, "segment", None)
    if segment:
        sm = re.fullmatch(r"(\d+)\s*/\s*(\d+)", str(segment).strip())
        if not sm or int(sm.group(1)) < 1 or int(sm.group(2)) < int(sm.group(1)):
            print(f"[seal] 失败：--segment={segment!r} 须为 k/total（1<=k<=total）",
                  file=sys.stderr)
            return 2
        k, total = int(sm.group(1)), int(sm.group(2))
        seg_fm = {"task_id": args.tid, "tid": args.tid, "role": role,
                  "stage": stage, "attempt": str(attempt),
                  "segment": f"{k}/{total}", "status": "partial",
                  "created_at": now_iso(), "done_at": now_iso()}
        seg_body = (f"# DONE · {args.tid} · 第 {attempt} 次 · 段 {k}/{total}\n\n"
                    f"> 段回执（checkpoint）：status=partial segment={k}/{total}，"
                    "不作整单交付；续跑从 resume+1 继续。\n")
        outbox_dir = q.outbox / f"{args.tid}.{attempt}"
        outbox_dir.mkdir(parents=True, exist_ok=True)
        targets = [outbox_dir / f"DONE_{args.tid}.p{k}.md",
                   _session_done_path(role, args.tid, repo_root).parent
                   / f"DONE_{args.tid}.p{k}.md"]
        for dst in targets:
            if dst.is_file():  # 重封同段幂等：旧段回执移归档保留审计，不重复计
                archive_activity_file(q, dst, args.tid, attempt,
                                      reason="segment_reseal_superseded")
            write_ticket(dst, seg_fm, seg_body)
        seg = segment_resume(q, args.tid, attempt=attempt, role=role,
                             repo_root=repo_root)
        log_line(q, "segment_seal", tid=args.tid, role=role, attempt=attempt,
                 segment=k, total=total, resume=seg["resume"])
        print(f"[seal] 段封章通过 → DONE_{args.tid}.p{k}.md（status=partial，"
              f"resume: {seg['resume']}，整单未推进、claimed 保留）")
        return 0

    # DS-DEV-736 D1/D2：本轮 seal 前，outbox 里归属不可证/跨轮的旧 DONE
    # 移归档退出活动盘（保留审计），不得让它冒充本轮或卡死本轮 seal。
    stale_done = q.outbox / f"{args.tid}.{attempt}" / f"DONE_{args.tid}.md"
    if stale_done.is_file():
        sfm, _ = split_frontmatter(stale_done.read_text(encoding="utf-8"))
        ok_id, why_id = receipt_identity(sfm, args.tid, attempt, stage)
        # attempt 缺失的旧手写 DONE：seal 本步将生成合法回执取代它，同样归档
        if not ok_id:
            archive_activity_file(q, stale_done, args.tid, attempt,
                                  reason=f"stale_receipt_before_seal:{why_id}")
    # 证据机检前置（治本第 2 件）：整单 seal 前先验 Evidence Matrix 逐项产物/size/MD5/rc，
    # 硬拦当场退回不进粗评；纯形式缺项只提示（05 §十二）。逻辑在 evidence_precheck.py。
    # 段封章（--segment，738）不走此处：段回执按 dispatch_template §十六 段验收核。
    _doc = _find_main_doc(q.outbox / f"{args.tid}.{attempt}", role, args.tid)
    if _doc is not None:
        import importlib.util as _ilu
        _spec = _ilu.spec_from_file_location(
            "evidence_precheck", Path(__file__).resolve().parent / "evidence_precheck.py")
        _ep = _ilu.module_from_spec(_spec)
        _spec.loader.exec_module(_ep)
        _hard, _hints = _ep.check_evidence(
            _doc, repo_root or REPO_ROOT, q.outbox / f"{args.tid}.{attempt}",
            citation_mode=getattr(args, "citation_mode", "block") or "block")
        for _h in _hints:
            print(f"[seal] 证据机检提示：{_h}")
        if _hard:
            print(f"[seal] 证据机检硬拦 {len(_hard)} 项 → 不写 DONE、不进粗评（fail-closed）",
                  file=sys.stderr)
            for _i, _item in enumerate(_hard, 1):
                print(f"  {_i}. {_item}", file=sys.stderr)
            log_line(q, "seal_fail", tid=args.tid, role=role, attempt=attempt,
                     failed=[f"证据机检:{_x}" for _x in _hard])
            if _note_seal_fail_on_ticket(Path(t["_path"]), [f"证据机检:{_x}" for _x in _hard]):
                print(f"[seal] 已回传票面：{Path(t['_path']).name}（seal_fail_count / last_seal_fail）",
                      file=sys.stderr)
            return 1
    results = check_delivery(q.root, args.tid, role, attempt, stage,
                             repo_root=repo_root,
                             baseline=getattr(args, "baseline", None),
                             require_receipt=False)
    print(f"[seal] 机械体检（{role} / {args.tid} / 第 {attempt} 次 / stage={stage}）")
    all_ok = True
    for r in results:
        mark = "✅" if r["ok"] else "❌"
        print(f"  {mark} {r['item']}：{r['detail']}")
        for warn in r.get("warnings", []):
            print(f"  ⚠️  [warn] {warn}")
        if not r["ok"]:
            all_ok = False
    if not all_ok:
        form_failed, substance_failed = split_form_substance(results)
        print("[seal] 失败：检查未过 → 不写 DONE、不删产物（fail-closed）", file=sys.stderr)
        if form_failed and not substance_failed:
            print("[seal] 纯形式项未过：不计补交次数、不入 bad，受理人补齐后重 seal"
                  f"（{[r['item'] for r in form_failed]}）", file=sys.stderr)
        log_line(q, "seal_fail", tid=args.tid, role=role, attempt=attempt,
                 failed=[r["item"] for r in results if not r["ok"]],
                 form_failed=[r["item"] for r in form_failed],
                 substance_failed=[r["item"] for r in substance_failed])
        ticket_path = Path(t["_path"])
        if _note_seal_fail_on_ticket(
                ticket_path, [r["item"] for r in results if not r["ok"]],
                count_failure=bool(substance_failed)):
            print(f"[seal] 已回传票面：{ticket_path.name}（seal_fail_count / last_seal_fail）",
                  file=sys.stderr)
        else:
            log_line(q, "seal_fail_note_skip", tid=args.tid, role=role,
                     attempt=attempt, ticket=str(ticket_path))
        return 1

    # 通过 → 写 DONE（stage=票上实值，status: done）
    outbox_dir = q.outbox / f"{args.tid}.{attempt}"
    done = outbox_dir / f"DONE_{args.tid}.md"
    fm = {
        "task_id": args.tid,
        "tid": args.tid,
        "role": role,
        "stage": stage,
        "attempt": str(attempt),
        "status": "done",
        "created_at": now_iso(),
        "done_at": now_iso(),
    }
    body = f"# DONE · {args.tid} · 第 {attempt} 次\n\n> 机械体检通过，盖章。stage={stage} status=done\n"
    # DS-DEV-736 D1：seal 成功清同 attempt 失效退件/旧回执（移归档保留审计，
    # 不删）——否则 bad/<tid>.<attempt>.md 会让 monitor 永久跳过本轮路由（死信），
    # 旧 DONE/旧摘要会与本轮有效回执并存造成重复消费。只清同单同 attempt，
    # 他单/他轮次/封章后新退件不在此列。
    archived = []
    for stale, reason in (
            (q.bad / f"{args.tid}.{attempt}.md", "seal_success_supersedes_rejection"),
            (done, "seal_success_supersedes_old_receipt")):
        dst = archive_activity_file(q, stale, args.tid, attempt, reason=reason)
        if dst is not None:
            archived.append(str(dst))
    summary = q.pm_inbox / f"{args.tid}.md"
    if summary.is_file():
        m = re.search(r"attempt\s*=\s*(\d+)",
                      summary.read_text(encoding="utf-8", errors="replace"))
        if not m or int(m.group(1)) <= attempt:  # 更新轮次摘要不得误清
            dst = archive_activity_file(
                q, summary, args.tid, attempt,
                reason="seal_success_supersedes_old_summary")
            if dst is not None:
                archived.append(str(dst))
    write_ticket(done, fm, body)
    # DS-DEV-361 T2：seal → advance 接缝。同步写 sessions/<role>/DONE_<tid>.md，
    # 让现有 advance 直接收货推卡（不改 advance 本身）。stage 取卡片当前阶段；
    # 读不到卡（沙箱/脱库）用票上 stage，不因缺卡阻断盖章。
    s_stage = _card_stage(args.tid) or stage
    # T17-2：--repo-root 透传；缺省 None 时 _session_done_path 回落 REPO_ROOT（与现状一致）
    # T21-2：seal 通过时把历史失败痕归零（无痕则免写），DONE 照常写
    ticket_path = Path(t["_path"])
    if not _note_seal_fail_on_ticket(ticket_path, None):
        log_line(q, "seal_fail_note_skip", tid=args.tid, role=role,
                 attempt=attempt, stage="clear", ticket=str(ticket_path))
    _write_session_done(role, args.tid, s_stage, repo_root, attempt=attempt, q=q)
    log_line(q, "seal", tid=args.tid, role=role, attempt=attempt, stage=stage,
             done=str(done), archived=archived)
    print(f"[seal] 通过 → 写 {done}（stage={stage} / status=done）")
    return 0


def _write_void(q: "Queue", fm: dict[str, str], body: str, state: str) -> Path:
    """D-3（DS-DEV-713 T6/T7）：把票写进 `_state/void/<原票名>`（保留原 front-matter
    全部字段 + status: void + void_reason=off_state:<state> + voided_at），返回落点。
    审计口径同 `void_stale`（ticket_bridge）：保留原票全部字段，不删历史。"""
    d = q.state / "void"
    d.mkdir(parents=True, exist_ok=True)
    dst = d / f"{fm.get('tid', 'unknown')}.{fm.get('attempt', '0')}.md"
    nfm = dict(fm)
    nfm["status"] = "void"
    nfm["void_reason"] = f"off_state:{state}"
    nfm["voided_at"] = now_iso()
    nfm.pop("claimant", None)
    nfm.pop("lease_until", None)
    nfm.pop("claimed_at", None)
    write_ticket(dst, nfm, body)
    return dst


def _card_stage(tid: str) -> str | None:
    """读 advance 卡片当前阶段（orchestrator/v1/tasks/<state>/<tid>.json）；无则 None。"""
    tdir = REPO_ROOT / "orchestrator" / "v1" / "tasks"
    if not tdir.is_dir():
        return None
    for sub in ("inbox", "dev", "check", "test", "test-review", "pm-review",
                "done", "in-progress", "rejected"):
        p = tdir / sub / f"{tid}.json"
        if p.is_file():
            try:
                return json.loads(p.read_text(encoding="utf-8")).get("state") or sub
            except (OSError, ValueError):
                return sub
    return None


# D-3（DS-DEV-713 T6/T7）：离态集合——卡片 done 或索引已结案。
# 卡态 done 即结案（STATE 链 done 是终态；索引侧「结案」由 advance 归一到 done，
# 不新造第三套判据）；test/dev/check/pm-review 均非离态 → 原语义重投 inbox。
_OFF_STATES = frozenset({"done"})


def _session_done_path(role: str, tid: str, root: Path | None = None) -> Path:
    """sessions/<role>/DONE_<tid>.md 的规范路径（root 便于沙箱测试）。"""
    base = root or REPO_ROOT
    return base / "orchestrator" / "v1" / "sessions" / role / f"DONE_{tid}.md"


def _write_session_done(role: str, tid: str, stage: str,
                        root: Path | None = None, attempt: int | None = None,
                        q: "Queue | None" = None) -> Path | None:
    """写 orchestrator/v1/sessions/<role>/DONE_<tid>.md（front-matter stage/status=done）。

    DS-DEV-736/状态收口：fm 带 attempt 供 advance 判回执归属本轮（旧回执
    无 attempt/attempt 不符不得冒充当前轮）；q 给定时旧 sessions 回执先
    移归档保留审计再写新回执，不静默覆盖历史。
    """
    if not role:
        return None
    p = _session_done_path(role, tid, root)
    d = p.parent
    try:
        d.mkdir(parents=True, exist_ok=True)
        if q is not None and p.is_file():
            archive_activity_file(q, p, tid, int(attempt or 0),
                                  reason="seal_success_supersedes_session_receipt")
        fm = {"task_id": tid, "tid": tid, "role": role, "stage": stage,
              "status": "done", "created_at": now_iso(), "done_at": now_iso()}
        if attempt is not None:
            fm["attempt"] = str(attempt)
        write_ticket(p,
                     fm,
                     f"# DONE · {tid} · 盖章接缝（DS-DEV-361 T2）\n\n> stage={stage} status=done\n")
        return p
    except OSError:
        return None


def cmd_return(args) -> int:
    q = Queue(Path(args.queue_root))
    hits = find_claimed(q, args.tid)
    if not hits:
        print(f"[return] 失败：claimed/ 下找不到 {args.tid}", file=sys.stderr)
        return 2
    if len(hits) > 1:
        print(f"[return] 失败：claimed/ 下 {args.tid} 有多张（{len(hits)}）", file=sys.stderr)
        return 2
    t = hits[0]
    src = Path(t["_path"])
    # D-3（DS-DEV-713 T6/T7）：重投前先认卡片态——卡片已 done → 直接落 void，不入 inbox。
    cur_state = _card_stage(t.get("tid"))
    if cur_state in _OFF_STATES:
        fm0, body0 = split_frontmatter(src.read_text(encoding="utf-8"))
        dst = _write_void(q, fm0, body0, cur_state)
        src.unlink()
        log_line(q, "return_off_state", tid=t.get("tid"), state=cur_state,
                 dst=str(dst.relative_to(q.root)), src=str(src.relative_to(q.root)))
        print(f"[return] {t.get('tid')}: 卡片态 {cur_state} → 作废 → {dst.name}"
              f"（void_reason=off_state:{cur_state}），不入 inbox")
        return 0
    role = t.get("role")
    old_attempt = int(t.get("attempt", "1") or 1)
    new_attempt = old_attempt + 1
    fm, body = split_frontmatter(src.read_text(encoding="utf-8"))
    fm["attempt"] = str(new_attempt)
    fm.pop("claimant", None)
    fm.pop("lease_until", None)
    fm.pop("claimed_at", None)
    fm["returned_at"] = now_iso()
    fm["return_reason"] = args.reason or "退回"
    fm["created_at"] = fm.get("created_at", now_iso())  # 保留原排队时间（FIFO 不因退回重置）
    body = (
        f"# 待办：{args.tid}（{role}，第 {new_attempt} 次）\n\n"
        f"> 退回原因：{args.reason or '退回'}\n"
        f"> 判据与交付契约：见 `{fm.get('pointer', '')}`（票只做索引，不复制规则）\n"
    )
    dst = q.inbox / ticket_basename(args.tid, new_attempt)
    write_ticket(dst, fm, body)
    src.unlink()
    log_line(q, "return", tid=args.tid, role=role, old_attempt=old_attempt,
             new_attempt=new_attempt, reason=fm["return_reason"], path=str(dst))
    print(f"[return] {args.tid} 第 {old_attempt} 次退回 → inbox/{dst.name}（attempt={new_attempt}）")
    return 0


def cmd_expire(args) -> int:
    """租约过期回盘：claimed 中 lease_until < now → inbox（attempt 不变）；
    连续 3 次 → bad/ 并报 PM。供监控调用（单票）。

    M5/K-2（DS-DEV-360）：先读票头 `lease_until`——
      - 未到期 → **拒绝**（打印剩余时长，exit≠0，**不动票**）；
      - 到期 / 缺失 / 坏值 → 按原行为回盘（缺失/坏值留痕 `lease_unknown`，不静默）；
      - `--force` → PM 手工强回盘（留痕 `force_expire`）。
    """
    q = Queue(Path(args.queue_root))
    hits = find_claimed(q, args.tid)
    if not hits:
        print(f"[expire] 无在领票 {args.tid}")
        return 0
    t = hits[0]
    src = Path(t["_path"])
    role = t.get("role")
    fm, body = split_frontmatter(src.read_text(encoding="utf-8"))

    # M5/K-2：租约校验（未到期拒绝；坏值留痕；--force 强回盘）
    force = bool(getattr(args, "force", False))
    # 租约心跳续期：会话心跳新鲜 = 还在干活，先延长 lease_until 不回盘
    # （--force 是 PM 手工强回盘，不受续期拦截）。
    if not force:
        renewed = renew_lease_if_heartbeat_fresh(q, src)
        if renewed is not None:
            print(f"[expire] {args.tid} 心跳新鲜 → 租约续期至 {renewed['lease_until']}"
                  f"（第 {renewed['lease_renew_count']} 次续期），不回盘")
            return 0
    lease_raw = fm.get("lease_until")
    lease_state, remain_sec = _check_lease(lease_raw)
    if lease_state == "active" and not force:
        print(f"[expire] 拒绝：{args.tid} 租约未到期（lease_until={lease_raw}，"
              f"剩余 {remain_sec // 60} 分 {remain_sec % 60} 秒）；"
              f"如需强回盘加 --force")
        return 1
    if force and lease_state == "active":
        log_line(q, "force_expire", tid=args.tid, role=role,
                 reason="PM 手工强回盘（lease 未到期）", lease_until=lease_raw)
        print(f"[expire] --force：{args.tid} 租约未到期仍强回盘（留痕 force_expire）")
    elif lease_state == "unknown":
        log_line(q, "lease_unknown", tid=args.tid, role=role,
                 reason=f"lease_until 缺失或坏值({lease_raw!r})，按原行为回盘")
        print(f"[expire] 注意：{args.tid} lease_until 缺失/坏值({lease_raw!r}) → 按原行为回盘（留痕 lease_unknown）")

    cnt = int(fm.get("lease_expired_count", "0") or 0) + 1
    fm["lease_expired_count"] = str(cnt)
    fm.pop("claimant", None)
    fm.pop("lease_until", None)
    fm.pop("claimed_at", None)
    log_line(q, "lease_expired", tid=args.tid, role=role, attempt=t.get("attempt"), count=cnt)
    if cnt >= EXPIRE_LIMIT:
        q.bad.mkdir(parents=True, exist_ok=True)
        dst = q.bad / src.name
        write_ticket(dst, fm, body + f"\n> 连续 {cnt} 次租约过期 → 退 bad，报 PM\n")
        src.unlink()
        log_line(q, "report_pm", tid=args.tid, reason=f"连续 {cnt} 次租约过期")
        print(f"[expire] {args.tid} 连续 {cnt} 次过期 → bad/{dst.name}（报 PM）")
        return 0
    q.inbox.mkdir(parents=True, exist_ok=True)
    # D-3（DS-DEV-713）：过期重投前同样认卡片态——卡片已 done/结案 → 落 void 不入 inbox。
    cur_state = _card_stage(args.tid)
    if cur_state in _OFF_STATES:
        dst = _write_void(q, fm, body, cur_state)
        src.unlink()
        log_line(q, "expire_off_state", tid=args.tid, state=cur_state,
                 dst=str(dst.relative_to(q.root)))
        print(f"[expire] {args.tid}: 卡片态 {cur_state} → 作废 → {dst.name}"
              f"（void_reason=off_state:{cur_state}），不入 inbox")
        return 0
    dst = q.inbox / src.name  # attempt 不变
    write_ticket(dst, fm, body)
    src.unlink()
    print(f"[expire] {args.tid} 第 {cnt} 次过期 → inbox/{dst.name}")
    return 0


def cmd_status(args) -> int:
    q = Queue(Path(args.queue_root))
    repo_root = getattr(args, "repo_root", None)
    if getattr(args, "json", False):
        rows = []
        for label, d in (("inbox", q.inbox), ("bad", q.bad), ("pm_inbox", q.pm_inbox)):
            for t in iter_tickets(d):
                rows.append({"zone": label, "tid": t.get("tid"),
                             "role": t.get("role"), "stage": t.get("stage"),
                             "attempt": t.get("attempt"),
                             "path": t.get("_path")})
        for role in ROLES:
            for t in iter_tickets(q.claimed_role(role)):
                try:
                    att = int(t.get("attempt", "1") or 1)
                except (TypeError, ValueError):
                    att = None
                seg = segment_resume(q, t.get("tid"), attempt=att, role=role,
                                     repo_root=repo_root)
                rows.append({"zone": f"claimed/{role}", "tid": t.get("tid"),
                             "role": role, "stage": t.get("stage"),
                             "attempt": t.get("attempt"),
                             "lease_until": t.get("lease_until"),
                             "resume": seg["resume"],
                             "next_segment": seg["next_segment"],
                             "path": t.get("_path")})
        print(json.dumps({"queue_root": str(q.root), "tickets": rows},
                         ensure_ascii=False))
        return 0
    print(f"[status] queue_root={q.root}  exists={q.root.is_dir()}")
    for label, d in (("inbox", q.inbox), ("outbox", q.outbox), ("bad", q.bad), ("pm_inbox", q.pm_inbox)):
        tl = iter_tickets(d)
        print(f"  {label}: {len(tl)}")
        for t in tl:
            print(f"    - {Path(t['_path']).name}  role={t.get('role')} prio={t.get('priority')} "
                  f"att={t.get('attempt')} stage={t.get('stage')}")
    for role in ROLES:
        tl = iter_tickets(q.claimed_role(role))
        print(f"  claimed/{role}: {len(tl)}")
        for t in tl:
            try:
                att = int(t.get("attempt", "1") or 1)
            except (TypeError, ValueError):
                att = None
            seg = segment_resume(q, t.get("tid"), attempt=att, role=role,
                                 repo_root=repo_root)
            print(f"    - {Path(t['_path']).name} lease_until={t.get('lease_until')} "
                  f"resume: {seg['resume']}")
    return 0


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="自流转 · 目录待办盘「票」生命周期（DS-DEV-358 T1）")
    p.add_argument("--queue-root", default=str(DEFAULT_QUEUE_ROOT),
                   help="联盘根目录（缺省=虚拟团队/流转/_queue；沙箱用 /tmp/...）")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("init", help="建 _queue 六区目录")
    sp.set_defaults(func=cmd_init)

    sp = sub.add_parser("issue", help="PM 发票")
    sp.add_argument("--tid", required=True)
    sp.add_argument("--stage", required=True)
    sp.add_argument("--priority", default=DEFAULT_PRIORITY)
    sp.add_argument("--pointer", required=True)
    sp.add_argument("--role", default=None)
    sp.add_argument("--attempt", default="1")
    sp.add_argument("--by", default="PM")
    sp.add_argument("--title", default=None)
    sp.add_argument("--skip-fingerprint", action="store_true",
                    help="跳过 G-4 取件指纹机核（须在派单文件写明理由，orchestrator 记为豁免）")
    sp.set_defaults(func=cmd_issue)

    sp = sub.add_parser("claim", help="角色领活（移动 + 租约）")
    sp.add_argument("--role", required=True)
    sp.add_argument("--claimant", default=None)
    sp.add_argument("--lease-hours", type=float, default=LEASE_HOURS)
    sp.add_argument("--repo-root", default=None,
                    help="段回执 sessions 落点根（缺省主仓；沙箱传临时根）")
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=cmd_claim)

    sp = sub.add_parser("seal", help="盖章（fail-closed 机械体检）")
    sp.add_argument("--tid", required=True)
    sp.add_argument("--role", default=None)
    sp.add_argument("--stage", default=None)
    sp.add_argument("--repo-root", default=None)
    sp.add_argument("--baseline", default=None)
    sp.add_argument("--segment", default=None,
                    help="段封章 k/total（DS-DEV-738）：只写段回执 status=partial，"
                         "不推进整单")
    sp.add_argument("--citation-mode", choices=("block", "warn"), default="block",
                    help="源码引用内容机检档位：block=硬拦当场退回（默认）；"
                         "warn=只提示（应急，须留痕说明）")
    sp.set_defaults(func=cmd_seal)

    sp = sub.add_parser("return", help="退回（attempt+1）")
    sp.add_argument("--tid", required=True)
    sp.add_argument("--reason", default=None)
    sp.set_defaults(func=cmd_return)

    sp = sub.add_parser("expire", help="租约过期回盘（单票；连续 3 次 → bad）")
    sp.add_argument("--tid", required=True)
    sp.add_argument("--force", action="store_true",
                    help="M5/K-2：PM 手工强回盘（租约未到期也回盘，留痕 force_expire）")
    sp.set_defaults(func=cmd_expire)

    sp = sub.add_parser("status", help="看票（只读）")
    sp.add_argument("--repo-root", default=None)
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=cmd_status)

    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    # 子命令需要 queue_root（顶层参数）
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())