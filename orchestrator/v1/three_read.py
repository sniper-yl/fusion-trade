#!/usr/bin/env python3
"""orchestrator/v1 · three_read.py —— 三读一核（立项单 §一.3，每轮 advance 前置）

  读① 索引本线任务表状态列（受控六词，按单号线别定位表区；行号锚定 + 行内单号核对）
  读② 台账该单回合（流式解析 4.4MB，不整文件入内存；DS-DEV-077 ②口径=取**最高结论级**：
      「标题/署名行显式含该单号」的可判级回合中 level 最高者，同 level 取最晚一条——
      防后续单顺带提及（如 DS-AR-070 被 DEV-068「交付」覆盖）把结案降级；peak_level 随行登记；
      DS-DEV-078 再叠加**结论主语归属**：只有本单作为结论主语的回合才参与级别比较——
      防他单结论（如 PM-998「DS-DE-267 结案 + DS-DE-270 受理」的 5 级）污染本单证据级）
  读③ 交付件/复核报告 mtime（stat 实测；复核报告↔复核单/派单 QA 号配对查 R11.1 时序；
      DS-DEV-077 ③=交付件三前缀并存读取 交付-/裁定-/架构判定-，命名口径归 DS-AR-071）
  核   三源一致 → 允许推进（对齐索引态）；任一不一致 → 停单 hold，禁自动推进

判级口径（读②，确定性规则、非语义推理）：
  0 暂缓 < 1 已派发 < 2 执行中/已交付 < 3 待复核 < 4 复核通过 < 5 结案
  证据级 = 所有「标题或署名行显式含该单号」的回合行的最高级；
  与索引级**必须相等**——台账超前（索引漏同步）与索引超前（台账无依据，E2 样例）均为漂移 → hold。

R11.1 时序倒挂（复核报告 mtime < 复核单 mtime）处置（DS-DEV-054 E7 + DS-DEV-351）：
  三向（只按确定性证据排序，名单口径不变）：
  0. **元数据污染**（DS-DEV-351）→ 警告不 hold、报 PM 追核。判据全部来自 git 客观事实 +
     数值比较：报告已入库且工作区 sha256 == 首次入库 blob sha256；复核单 mtime **早于其首次
     入库**（即该 mtime 写入时必未跟踪，不可能来自提交）；且该 mtime 落在某次 `git reflog`
     「reset: moving to」时刻的 ≤300s 邻域内（非负差）。三条同时成立才判污染；
     任一证据缺失/命令失败/sha 不匹配/reflog 无 reset 吻合 → 回退下列原两向（从严）。
  1. 倒挂 QA 单号**在名单内** → 警告不 hold（既判豁免：补落/R7 修订既判历史，报 PM 追核）；
  2. **名单外** → hold 停单（从严：未登记的倒挂不得静默放行，报 PM 追核或补登记名单）。
  空起步名单＝所有倒挂一律 hold（QA-186 建议①、任务1 遗留6 落地）。
  A4 确定性：只用 git 本地命令与数值比较；禁语义推理、禁外部网络服务。
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import state_map as sm
from safeio import REPO_ROOT

AUTHORITY = {
    "index": REPO_ROOT / "虚拟团队" / "流转" / "00-任务闭环索引.md",
    "ledger": REPO_ROOT / "虚拟团队" / "05-台账.md",
    "flow": REPO_ROOT / "虚拟团队" / "流转",
    "state_def": REPO_ROOT / "虚拟团队" / "纲领" / "01-状态与流程定义.md",
}

# DS-DEV-054 E7：既判豁免名单（PM 维护，骨架只读；名单内倒挂→警告，名单外→hold）
EXCEPTIONS_PATH = Path(__file__).resolve().parent / "config" / "justified_exceptions.json"

# ---------- DS-DEV-077 ①：05 §四 免复核口径（代码常量 + 单测清单，改口径必改此表） ----------
# 索引行**备注列**命中下列任一关键词 → 该单不派 R11，复核报告要求降为二读（只读台账 + 交付件）。
# 判据一律确定性文本命中，禁语义推理/外部服务（§三-B R2）。
R11_EXEMPT_KEYWORDS: tuple[str, ...] = (
    "不派 R11",       # 05 §四「纯文档/纯口径登记 → 不派」
    "不派R11",        # 全角/无空格写法
    "核对即闭环",     # 05 §四「PM 核对即闭环」
    "核对闭环",       # 同上，简写（「结案·核对闭环」）
    "纯文档",         # 05 §四「纯文档同步 / 纯 R7 加注记」
    "取代",           # 被其他单取代（DS-DE-267 被 DS-DE-270 取代）
    "裁定终止",       # 用户裁定终止（05 §四「用户裁定」类）
    "裁定终结",       # 同上，历史写法
)
# DS-AR（架构裁定线）：05 §四归 PM 核对闭环；单号段即可判，无需索引备注（§一 改法 b）


def load_exceptions() -> set[str]:
    """读既判豁免名单（QA 单号集合）；文件缺失/损坏 → 空集（从严：全部 hold）。"""
    try:
        data = json.loads(EXCEPTIONS_PATH.read_text(encoding="utf-8"))
        return set(str(x) for x in (data.get("exceptions") or []))
    except Exception:
        return set()

# 读② 判级模式（自上而下取最高命中）
# 2026-12-11：显式回退措辞——本单为主语且命中此词时，重置台账证据级棘轮
# （见 read_ledger 末尾）。只认确定性措辞，禁语义推理。
ROLLBACK_RE = re.compile(r"回退|撤回|作废|撤销|退回|打回|驳回")
# DS-DEV-344 A4-b/B6：回退词嵌在中文复合词内（如任务名「三读回退棘轮」）时，
# 它是术语/任务名成分而非独立回退措辞；前后各紧邻一个中文字符即命中。
# A2「DS-DEV-344 回退」/ E1「方向作废」/ B1「越权撤回」回退词前后是空格/标点，不命中。
_RB_COMPOUND_RE = re.compile(r"[\u4e00-\u9fff](回退|撤回|作废|撤销|退回)[\u4e00-\u9fff]")
# DS-DEV-344 A4/B2：引用行——回退词后紧跟「依据/报告/裁定/…」等引用词时，
# 行内他单号是依据来源（如「作废依据：DS-QA-322 复核报告」），不是被回退对象。
_RB_REF_RE = re.compile(r"依据|报告|裁定|原因|说明|见上|见|引用|来源")

LEVEL_PATTERNS: list[tuple[int, re.Pattern]] = [
    (5, re.compile(r"结案")),
    (4, re.compile(r"复核.{0,24}(PASS|通过|放行)|复核通过")),
    (3, re.compile(r"粗评\s*PASS|派\s*R11|已派\s*R11|复核单|待复核|独立复核")),
    (2, re.compile(r"交付|已执行|执行中|重做|补做")),
    (1, re.compile(r"派单|已派发|派发|立项")),
    (0, re.compile(r"暂缓")),
]


def _tid_pat(tid: str) -> re.Pattern:
    return re.compile(re.escape(tid) + r"(?!\d)")


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------- 读① 索引 ----------

# ---------- DS-DEV-754：并发追加截断容错（短间隔有限重试 → 降级读取 + WARN 留痕） ----------
_DECODE_RETRIES = 3
_DECODE_RETRY_DELAY_S = 0.05
_DECODE_FALLBACK = "replace"
_REPLACEMENT_CHAR = "\ufffd"
_SIGN_LINE_RE = re.compile(r"^\*[^*]+·\s*\d{4}-\d{2}-\d{2}\s*·")


def _read_tolerant(src: Path, parse, label: str) -> tuple[object, list[str]]:
    """逐行流式读 src 交给 parse(lines)；UTF-8 解码失败时短间隔有限次重试，
    仍失败则降级 errors='replace' 读取并返回 WARN 列表（不吞错、不炸穿整轮）。
    """
    warnings: list[str] = []
    for attempt in range(_DECODE_RETRIES + 1):
        try:
            with src.open(encoding="utf-8") as fh:
                return parse(fh), warnings
        except UnicodeDecodeError as exc:
            if attempt < _DECODE_RETRIES:
                time.sleep(_DECODE_RETRY_DELAY_S * (attempt + 1))
                continue
            warnings.append(
                f"读② {label} UTF-8 解码失败（{exc.reason}，缓冲 byte {exc.start}-{exc.end}）："
                f"短间隔重试 {_DECODE_RETRIES} 次仍失败 → 降级 errors='replace' 读取，"
                "坏字节以 U+FFFD 留痕（请核查并发追加/文件完整性）")
            with src.open(encoding="utf-8", errors=_DECODE_FALLBACK) as fh:
                return parse(fh), warnings
    return None, warnings  # pragma: no cover


def _is_critical_corruption(line: str) -> bool:
    """坏字节是否落在判据关键区（回合头/签署行）；半截标题、半截署名亦从严判关键。"""
    if line.startswith("##"):
        return True
    if _SIGN_LINE_RE.search(line):
        return True
    if line.startswith("*") and ("·" in line or re.search(r"\d{4}-\d{2}", line)):
        return True
    return False


def read_index(index_row: int, tid: str, override: str | Path | None = None) -> dict:
    path = Path(override) if override else AUTHORITY["index"]
    section = "DS"  # 覆盖样例默认系统线区
    hit_cells: list[str] | None = None
    hit_line = ""
    hit_degraded = False
    hit_section = section

    def parse(lines) -> None:
        nonlocal section, hit_cells, hit_line, hit_degraded, hit_section
        for line in lines:
            s = line.strip()
            if s.startswith("## "):
                if "策略线" in s:
                    section = "SL"
                elif "系统线" in s:
                    section = "DS"
            m = re.match(r"^\|\s*\*{0,2}(\d+)\*{0,2}\s*\|", s)
            if m and int(m.group(1)) == int(index_row):
                hit_line = s
                hit_cells = [c.strip() for c in s.strip("|").split("|")]
                hit_section = section
                hit_degraded = _REPLACEMENT_CHAR in line

    try:
        _, decode_warnings = _read_tolerant(path, parse, "索引")
    except FileNotFoundError:
        return {"found": False, "reason": f"索引文件不存在：{path}"}
    if hit_cells is None:
        return {"found": False, "reason": f"任务表无行号 #{index_row}",
                "decode_warnings": decode_warnings}
    raw = hit_cells[2] if len(hit_cells) > 2 else ""
    word = raw.strip().strip("*").strip()
    valid = word in sm.WORD_LEVEL
    return {
        "found": True,
        "row": int(index_row),
        "section": hit_section,
        "status_raw": raw,
        "status_word": word if valid else None,
        "invalid_word": (not valid),
        "tid_in_row": bool(_tid_pat(tid).search(hit_line)),
        "row_head": hit_cells[1][:60] if len(hit_cells) > 1 else "",
        "remark": hit_cells[3] if len(hit_cells) > 3 else "",  # DS-DEV-077 ①：免复核关键词命中区
        "source": str(path),
        "decode_warnings": decode_warnings,
        "row_corrupted": hit_degraded,
    }


# ---------- 读② 台账 ----------

# DS-DEV-078：结论主语归属（确定性文本规则，禁语义推理）
# 标题/署名行先切子句，子句内的结论词只归**该子句主语单号**——防他单结论污染本单级别：
#   PM-998「DS-DE-267 结案 + DS-DE-270 受理」→ 5 级主语是 267，270 只是受理。
# 括号内是备注/引述：括号里的他单不算主语（结论词仍归子句主语）。
#   DEV-068「DS-DEV-072 交付（…DS-AR-070 裁定落地）」→ 070 不是 2 级主语。
_SUBJECT_BRACKETS = re.compile(r"（[^）]*）|\([^)]*\)")
_TASK_ID_IN_TEXT = re.compile(r"(?:DS|SL)-(?:DE|DEV|QA|AR)-\d{2,4}(?:-[A-Z])?")
# 2026-12-10 修复（三源一致误判）：简写单号展开。
# 背景：台账回合标题常写 DS-DEV-291/292 这种简写，_TASK_ID_IN_TEXT 只认完整前缀，
#   `/292` 匹配不到 → 该单在该回合被判"非主语" → 证据级偏低 → 与索引不一致 → 误 drift。
# 实测：全台账 359 处简写，其中 64 处在判级行（标题 48 + 第一条署名 16），
#   正文 295 处本就不参与判级；修复后对在途 9 单 evidence_level 零变化。
# 严格限定：仅「完整单号 + /数字」形式；`/#613`（行号引用）与日期不受影响。
_SHORT_ID = re.compile(r"((?:DS|SL)-(?:DE|DEV|QA|AR)-)(\d{2,4})((?:/\d{2,4})+)")

def expand_shorthand(line: str) -> str:
    """把 `DS-DEV-291/292` 展开为 `DS-DEV-291 DS-DEV-292`；多级与 SL 线同样适用。

    `DS-DEV-293/#613` 因 `/` 后为 `#613` 不匹配，原样保留（行号不是单号）。
    `2026-12-10` 无单号前缀，不匹配（日期安全）。
    """
    if not line:
        return line

    def _rep(m: "re.Match[str]") -> str:
        prefix, base, rest = m.group(1), m.group(2), m.group(3)
        parts = [base] + rest.lstrip("/").split("/")
        return " ".join(prefix + p for p in parts)

    return _SHORT_ID.sub(_rep, line)


_ROUND_ID_RE = re.compile(r"^## 回合\s+((?:DS|SL)-)?(PM|DE|DEV|QA|AR)-(\d+)")


def _round_id(line: str) -> str | None:
    """回合号（如 QA-202 / DE-280 / PM-998）；非回合标题 → None。"""
    m = _ROUND_ID_RE.match(line)
    return f"{m.group(2)}-{m.group(3)}" if m else None


def _split_clauses(line: str) -> list[str]:
    """按子句分隔符切分，括号内的分隔符不切（如「（回补+对拍）」）。"""
    out: list[str] = []
    buf: list[str] = []
    depth = 0
    i = 0
    while i < len(line):
        ch = line[i]
        if ch in "（(":
            depth += 1
        elif ch in "）)" and depth:
            depth -= 1
        if depth == 0:
            if line.startswith(" · ", i):
                out.append("".join(buf))
                buf = []
                i += 3
                continue
            if ch in "+、；;|":
                out.append("".join(buf))
                buf = []
                i += 1
                continue
        buf.append(ch)
        i += 1
    out.append("".join(buf))
    return out


def subject_level(line: str, tid: str, round_id: str | None = None) -> int | None:
    """DS-DEV-078：本单作为**结论主语**的行内最高级；不是主语 → None。

    a. 子句主语 = 去掉括号内容后子句内全部单号；
    b. 本单是「本回合号」（回合 QA-202 ↔ 单号 DS-QA-202）且行内出现本单 → 也算主语；
    c. 子句内按 LEVEL_PATTERNS 优先序取首个命中（受理/被取代/提及等无级别词天然不参与）；
    d. 行内未出现本单 → 不判（防回合号复用把他单结论记到本单头上）。
    """
    if not line:
        return None
    line = expand_shorthand(line)   # 2026-12-10：简写先展开，再判主语/级别
    if not _tid_pat(tid).search(line):
        return None
    seg = tid.split("-", 1)[1] if tid.count("-") == 2 else None
    own_round = bool(round_id and seg and round_id == seg)
    best = None
    for clause in _split_clauses(line):
        subjects = set(_TASK_ID_IN_TEXT.findall(_SUBJECT_BRACKETS.sub(" ", clause)))
        if own_round:
            subjects.add(tid)
        if tid not in subjects:
            continue
        for lv, pp in LEVEL_PATTERNS:
            if pp.search(clause):
                best = lv if best is None else max(best, lv)
                break
    return best


def _is_genuine_rollback(block: dict, tid: str) -> bool:
    """DS-DEV-344：本回合是否**真**是本单回退（而非他单回退误挂本单）。

    旧判定：标题/署名含回退词即重置本单证据级棘轮。SL-330 标题「SL-AR-031 前置
    数据链派单越权撤回」里本单只是前置定语、真被撤回的是他单（DS-DE-297，仅在
    正文「越权事实」），被误判本单回退 → 证据级 5→1 → 永久 drift。

    新判定（确定性文本，禁语义推理，遵循 ROLLBACK_RE 注释「只认确定性措辞」原则）：
      - 标题/署名无独立回退词 → False（同旧行为，B3/J4）；
      - 回退词嵌在中文复合词内（如任务名「三读回退棘轮」，A4-b/B6）→ 不计为回退事件；
      - 引用行（回退词后紧跟「依据/报告/裁定…」如「作废依据：DS-QA-322 复核报告」，
        A4/B2）里的他单号是依据来源，不构成他单回退证据；
      - 正文阶段只认**带明确任务号**的行（回退词前最近任务号=本单 → 本单回退；
        前最近任务号≠本单 → 他单回退）；无任务号的描述行（如「回退误判无关」）
        不计入本单证据（返工点 2.2，防他单回退描述被误当本单真回退而遮蔽 A4，C2/C3）；
      - 证据汇总（本单证据优先，不被正文他单行遮蔽）：
          · 标题/署名/正文任一处能确定是本单回退（回退词前最近任务号=本单，或
            标题/署名省略主语）→ True；
          · 仅确定是他单回退且没有任何本单真回退证据 → False；
          · 有回退词但判不出主语 → 保守 True（审计类从严，旧行为）。

    不改变 subject_level / LEVEL_PATTERNS / read_index / r11_exempt 既有口径。
    """
    header = block.get("header") or ""
    sign = block.get("sign") or ""
    rollback_lines = block.get("rollback_lines") or []

    def _compound_at(text: str, m: re.Match) -> bool:
        """回退词 m 是否嵌在中文复合词内（任务名成分，非独立回退措辞）。"""
        if not (m.start() > 0 and m.end() < len(text)
                and "\u4e00" <= text[m.start() - 1] <= "\u9fff"
                and "\u4e00" <= text[m.end()] <= "\u9fff"):
            return False
        # DS-DEV-344 A2：回退词后紧跟状态/动作词（如「回退执行中」「退回执行中」），
        # 属纲领/01 打回回边表的标准独立措辞，前后虽带汉字也不当复合词。
        tail = text[m.end():]
        if re.match(r"执行中|执行|返工|已派发|待复核|复核通过|结案|暂缓|已交付|驳回|打回", tail):
            return False
        return True

    def _standalone_rb(text: str) -> bool:
        """text 内是否含「独立」（非复合词内）回退词。"""
        return any(not _compound_at(text, m) for m in ROLLBACK_RE.finditer(text))

    # 门：标题/署名无独立回退词 → 旧行为 False（B3/J4；B6 任务名内回退词在此被排除）
    if not (_standalone_rb(header) or _standalone_rb(sign)):
        return False

    body_own = False
    body_other = False
    # 标题/署名行单独判定（见下方 header/sign 循环），不重复计入正文证据；
    # 否则 SL-330 标题「SL-AR-031 前置…撤回」会被当正文 OWN 遮蔽真正的他单证据。
    _meta_lines = {header, sign}
    for line in rollback_lines:
        if line in _meta_lines:
            continue
        stripped = _SUBJECT_BRACKETS.sub(" ", line)
        for m in ROLLBACK_RE.finditer(stripped):
            if _compound_at(stripped, m):  # 复合词内回退词（任务名成分）→ 跳过
                continue
            # 引用行 → 跳过（他单号是依据来源，非被回退对象，A4/B2）
            if _RB_REF_RE.search(stripped[m.end():m.end() + 8]):
                continue
            pre = stripped[:m.start()]
            pre_tids = _TASK_ID_IN_TEXT.findall(pre)
            all_tids = set(_TASK_ID_IN_TEXT.findall(stripped))
            others = {t for t in all_tids if t != tid}
            if pre_tids and pre_tids[-1] == tid:
                body_own = True
            elif pre_tids and pre_tids[-1] != tid:
                body_other = True
            elif not pre_tids and others:
                body_other = True
            elif not pre_tids:
                pass  # 省略主语的正文描述行不计入本单证据（保守 True 仅在标题/署名阶段做，见下方）
    # 正文阶段只收集、不返回：按 A4 次序——任一处确定本单回退即 True，
    # 确定是他单回退且无本单真回退证据才 False，判不清保守 True（返工点 2.3，C1）。
    if body_own:
        return True  # 本单真回退证据优先，不被正文他单行遮蔽（A4/B2）
    # body_other 只标记"正文有他单回退证据"，不直接否决标题/署名（C1 反例）
    # 正文无定论 → 回看标题/署名
    for src_line in (header, sign):
        if not src_line:
            continue
        for clause in _split_clauses(expand_shorthand(src_line)):
            if not _standalone_rb(clause):
                continue
            stripped = _SUBJECT_BRACKETS.sub(" ", clause)
            for m in ROLLBACK_RE.finditer(stripped):
                if _compound_at(stripped, m):
                    continue
                pre = stripped[:m.start()]
                pre_tids = _TASK_ID_IN_TEXT.findall(pre)
                if not pre_tids:
                    return True  # 省略主语 → 保守 True（旧行为）
                # A1/B1：本单作「前置定语」（如「SL-AR-031 前置数据链派单越权撤回」），
                # 真被撤回的是正文他单 → 不算本单回退主语。
                _last = pre_tids[-1]
                _after = pre[pre.rfind(_last) + len(_last):]
                if _last == tid and _after.lstrip().startswith("前置"):
                    return False
                return _last == tid
    # 标题/署名无定论：正文有他单回退证据 → False（确定是他单且无本单真回退证据，A4 次序）
    if body_other:
        return False
    return False

def read_ledger(tid: str, override: str | Path | None = None) -> dict:
    pat = _tid_pat(tid)
    src = Path(override) if override else AUTHORITY["ledger"]

    def parse(lines) -> tuple[list, list, list, list[str]]:
        levels: list[tuple[str, int]] = []
        owned: list[tuple[str, int]] = []
        cur: dict | None = None
        cur_degraded = False
        rounds_local: list = []
        rounds_bad: list[str] = []

        def close(block: dict | None, degraded: bool) -> None:
            if block is None:
                return
            title = block["header"].lstrip("# ").strip()[:70]
            if degraded:
                rounds_bad.append(title)
                return
            best = None
            best_owned = None
            rid = _round_id(block["header"])
            for line, kind in ((expand_shorthand(block["header"]), "标题"),
                               (expand_shorthand(block["sign"] or ""), "署名")):
                if line and pat.search(line):
                    for lv, pp in LEVEL_PATTERNS:
                        if pp.search(line):
                            best = lv if best is None else max(best, lv)
                            break
                lv_own = subject_level(line, tid, rid)
                if lv_own is not None:
                    best_owned = lv_own if best_owned is None else max(best_owned, lv_own)
            if block["mentions"]:
                rounds_local.append(None)
            if best is not None:
                levels.append((title, best))
            if best_owned is not None:
                _rb = _is_genuine_rollback(block, tid)
                owned.append((title, best_owned, _rb))

        for line in lines:
            degraded = _REPLACEMENT_CHAR in line
            if line.startswith("## 回合 "):
                close(cur, cur_degraded)
                cur = {"header": line.rstrip(), "sign": None,
                       "mentions": bool(pat.search(line)),
                       "rollback_lines": []}
                cur_degraded = degraded
                continue
            if cur is None:
                continue
            if degraded and _is_critical_corruption(line):
                cur_degraded = True
            if pat.search(line):
                cur["mentions"] = True
            if ROLLBACK_RE.search(line):
                cur["rollback_lines"].append(line.rstrip())
            if cur["sign"] is None and _SIGN_LINE_RE.match(line):
                cur["sign"] = line.rstrip()
        close(cur, cur_degraded)
        return levels, owned, rounds_local, rounds_bad

    (levels, owned, rounds_local, rounds_bad), decode_warnings = _read_tolerant(src, parse, "台账")
    for title in rounds_bad:
        decode_warnings.append(
            f"读② 台账回合「{title}」关键区（回合头/签署行）含坏字节，该回合证据不可判 → "
            "已排除判级并按 fail-safe hold（不得据此放行在办单）")
    # DS-DEV-077 ②：证据级取可判级回合中 level **最高**者，同 level 取最晚一条。
    # 旧口径 levels[-1]（最后一条提及）会被后续单顺带提及污染：
    # DS-AR-070 结案(PM-1101,5) 被 DEV-068 交付(2) 覆盖 → 误判「台账证据级 2」。
    # DS-DEV-078：叠加主语归属——只有本单作为结论主语的回合参与比较；
    # 他单结论（PM-998 的 267 结案）不再把本单（270 受理）抬成 5。
    # 2026-12-11：**显式回退重置棘轮**。此前只取最高级，导致任何单一旦被记过"结案"(5)
    # 就永久无法退回（索引改回已派发(1) → 永久三源不一致 → 永久 drift）。现以
    # "本单为主语 + 写明回退/撤回/作废/退回"的**最近一次**回合为分界，只在该回合
    # 及其之后比较级别；之前的高级别结论作废。无回退回合时行为与原来完全一致。
    last_rb = max((i for i, it in enumerate(owned) if it[2]), default=-1)
    scope = owned[last_rb:] if last_rb >= 0 else owned
    best_round = None
    for item in scope:
        if best_round is None or item[1] >= best_round[1]:
            best_round = item  # owned 按台账顺序追加，>= 保证同 level 取最晚
    evidence_level = best_round[1] if best_round else None
    return {
        "tid": tid,
        "rounds_mentioning": len(rounds_local),
        "evidence_level": evidence_level,
        "judged_rounds": [{"round": h, "level": lv} for h, lv in levels],
        "subject_rounds": [{"round": h, "level": lv, "rollback": rb}
                           for h, lv, rb in owned],
        "peak_level": max((lv for _, lv in levels), default=None),
        "last_judged_round": best_round[0] if best_round else None,
        "source": str(src),
        "decode_warnings": decode_warnings,
        "decode_critical": bool(rounds_bad),
        "unjudgeable_rounds": rounds_bad,
    }


# ---------- 读③ 交付件/复核报告 ----------

def _entry(p: Path) -> dict:
    return {"name": p.name, "mtime": datetime.fromtimestamp(p.stat().st_mtime,
            timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "epoch": p.stat().st_mtime}


# ---------- DS-DEV-351：R11.1 mtime 污染识别（确定性 git 证据） ----------
POLLUTION_RESET_WINDOW_SECONDS = 300   # 复核单 mtime 距 reflog reset 时刻的最大邻域（秒）
_GIT_TIMEOUT_SECONDS = 10              # 单条 git 命令超时 → 证据缺失 → 回退原判据


def _git_bytes(cwd: Path, args: list[str]) -> bytes | None:
    """本地 git 命令（无网络）；非 0/超时/异常 → None（调用方从严回退）。"""
    try:
        r = subprocess.run(["git", "-C", str(cwd)] + args,
                           capture_output=True, timeout=_GIT_TIMEOUT_SECONDS)
        return r.stdout if r.returncode == 0 else None
    except Exception:  # noqa: BLE001 - 证据采集失败按缺失处理
        return None


def _git_text(cwd: Path, args: list[str]) -> str | None:
    out = _git_bytes(cwd, args)
    return None if out is None else out.decode("utf-8", "replace")


def _git_toplevel(p: Path) -> Path | None:
    """p 所在 git 仓库顶层；不在仓库内 → None。"""
    out = _git_text(p.parent, ["rev-parse", "--show-toplevel"])
    if not out or not out.strip():
        return None
    return Path(out.strip())


def _first_add(toplevel: Path, rel: str) -> tuple[str | None, int | None]:
    """路径首次入库的 (commit, epoch)；无入库记录（未跟踪）→ (None, None)。"""
    out = _git_text(toplevel, ["log", "--diff-filter=A", "--format=%H %ct",
                               "-1", "--", rel])
    if not out or not out.strip():
        return None, None
    parts = out.strip().split()
    if len(parts) < 2:
        return None, None
    try:
        return parts[0], int(parts[1])
    except ValueError:
        return None, None


def _reset_epochs(toplevel: Path) -> list[int] | None:
    """HEAD reflog 里全部「reset: moving to」的时刻（unix 秒）；读取失败 → None。"""
    out = _git_text(toplevel, ["reflog", "--date=unix"])
    if out is None:
        return None
    epochs: list[int] = []
    for line in out.splitlines():
        if "reset: moving to" not in line:
            continue
        m = re.search(r"@\{(\d+)\}", line)
        if m:
            epochs.append(int(m.group(1)))
    return epochs


def _sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _mtime_pollution(report_path: Path, order_path: Path) -> dict:
    """R11.1 mtime 污染识别证据（DS-DEV-351 A1/A3）。

    只写 snapshot.artifacts 的附加键，不改 epoch/mtime 语义。polluted=True 需三条同时成立：
      (1) 报告已入库 + 工作区 sha256 == 首次入库 blob sha256（报告内容自入库未变）；
      (2) 复核单 mtime 早于其首次入库时刻（该 mtime 不可能来自提交 → 写入时未跟踪）；
      (3) 复核单 mtime 落在某次 reflog「reset: moving to」的 <=300s 非负邻域。
    任一证据缺失/异常 → polluted=False + error（调用方保持原两向，从严 hold）。
    """
    ev: dict = {"polluted": False, "error": None}
    try:
        toplevel = _git_toplevel(report_path)
        if toplevel is None:
            ev["error"] = "报告不在 git 仓库内（无入库事实可核）"
            return ev
        rel = report_path.resolve().relative_to(toplevel.resolve()).as_posix()
        orel = order_path.resolve().relative_to(toplevel.resolve()).as_posix()
        commit, report_epoch = _first_add(toplevel, rel)
        ev["report_git_epoch"] = report_epoch
        if commit is None:
            ev["error"] = "报告未入库（无首次 add 记录）"
            return ev
        blob = _git_bytes(toplevel, ["show", f"{commit}:{rel}"])
        if blob is None:
            ev["error"] = "读取首次入库 blob 失败"
            return ev
        ev["report_sha256"] = _sha256_file(report_path)
        ev["report_git_sha256"] = hashlib.sha256(blob).hexdigest()
        ev["report_sha_matches_git"] = (ev["report_sha256"]
                                        == ev["report_git_sha256"])
        order_epoch = int(order_path.stat().st_mtime)
        ev["order_mtime_epoch"] = order_epoch
        _, order_first = _first_add(toplevel, orel)
        ev["order_first_add_epoch"] = order_first
        ev["order_at_mtime_untracked"] = (order_first is None
                                          or order_epoch < order_first)
        resets = _reset_epochs(toplevel)
        if resets is None:
            ev["error"] = "reflog 读取失败"
            return ev
        best = None
        for r in resets:
            d = order_epoch - r
            if 0 <= d <= POLLUTION_RESET_WINDOW_SECONDS and (best is None or d < best[1]):
                best = (r, d)
        ev["reset_match"] = (None if best is None else
                             {"reset_epoch": best[0], "delta_seconds": best[1]})
        ev["polluted"] = bool(ev["report_sha_matches_git"]
                              and ev["order_at_mtime_untracked"]
                              and best is not None)
    except Exception as e:  # noqa: BLE001 - 证据采集异常 → 从严回退
        ev["error"] = f"证据采集异常：{e}"
        ev["polluted"] = False
    return ev


# DS-DEV-077 ③：交付件三前缀并存**读取**（照现状，不改命名口径——命名归 DS-AR-071）
# D7（C-8）：增 `复核报告-*.md`，仅用于**读③存在性**（QA 卡真实产物是复核报告）；
# R11 的配对逻辑（reports）不变。
ARTIFACT_GLOBS: tuple[str, ...] = ("交付-*.md", "裁定-*.md", "架构判定-*.md",
                                   "复核报告-*.md")


def _report_entry(p: Path, qa: str | None, flow: Path) -> dict:
    """组装单份复核报告的产物条目（qa 单号 + R11 时序对账 + 污染标记）。

    DS-DEV-740 C1：把原 read_artifacts 内联的报告条目逻辑抽出，供「直接匹配」与
    「QA 单号反解」两条路径复用，避免重复实现口径漂移。
    """
    item = _entry(p)
    item["qa_order"] = qa
    item["order_timing"] = None
    if qa:
        orders = [q for q in list(flow.glob(f"复核单-{qa}-*.md")) + list(flow.glob(f"派单-{qa}-*.md"))]
        if orders:
            o = max(orders, key=lambda q: q.stat().st_mtime)
            item["order_file"] = o.name
            item["order_timing"] = "ok" if item["epoch"] >= o.stat().st_mtime else "inverted"
            if item["order_timing"] == "inverted":
                # DS-DEV-351：倒挂才采污染证据（正常序零额外 git 开销）；
                # 证据缺失 → polluted=False，check() 保持原两向（从严 hold）。
                item["mtime_pollution"] = _mtime_pollution(p, o)
        else:
            item["order_timing"] = "no_order_file"
    return item


def read_artifacts(tid: str, flow_override: str | Path | None = None) -> dict:
    flow = Path(flow_override) if flow_override else AUTHORITY["flow"]
    pat = _tid_pat(tid)
    deliverables: list[dict] = []
    for g in ARTIFACT_GLOBS:
        for p in sorted(flow.glob(g)):
            if pat.search(p.name):
                item = _entry(p)
                item["prefix"] = g.replace("*.md", "")
                deliverables.append(item)
    deliverables.sort(key=lambda d: d["epoch"])
    reports = []
    seen: set[str] = set()
    for p in sorted(flow.glob("复核报告-*.md")):
        if not pat.search(p.name):
            continue
        m = re.match(r"^复核报告-((?:DS|SL)-QA-\d+)-", p.name)
        qa = m.group(1) if m else None
        seen.add(p.name)
        reports.append(_report_entry(p, qa, flow))
    # DS-DEV-740 C1：策略线 R11 报告按 QA 单号命名（`复核报告-SL-QA-147-*`），
    # 被审单号（如 SL-AR-041）直接匹配不到 → 经 `派单-<QA号>-*<被审单号>*` 反解补入。
    # 仅收「派单名同时含 QA 号与被审单号」的复核派单，避免误吞他单报告。
    for p in sorted(flow.glob("派单-*.md")):
        if not pat.search(p.name):
            continue
        m = re.match(r"^派单-((?:DS|SL)-QA-\d+)-", p.name)
        if not m or m.group(1) == tid:
            continue
        qa = m.group(1)
        for rp in sorted(flow.glob(f"复核报告-{qa}-*.md")):
            if rp.name in seen:
                continue
            seen.add(rp.name)
            reports.append(_report_entry(rp, qa, flow))
    return {"tid": tid, "deliverables": deliverables, "reports": reports,
            "flow_dir": str(flow)}


# ---------- 一核 ----------

def r11_exempt(idx: dict, tid: str) -> tuple[bool, str]:
    """DS-DEV-077 ①：05 §四 免复核口径判定（确定性文本/单号段命中，禁语义推理）。

    返回 (是否免复核报告要求, 命中依据)。判定范围 = 单号段 + 索引行**备注列**。
    """
    # 2026-12-11（用户裁决"涉及代码改动必须复核"）：**删除按单号段整体豁免**。
    # 05 §四 唯一源明写"判依据是单的性质，不是派给哪个角色"，并点名 DS-AR-046 必派、
    # DS-AR-047 不派。此前的 tid.startswith("DS-AR-") 整体豁免使 DS-AR-074 在无交付、
    # 无复核的情况下被推到结案。免复核只能由索引备注的确定性关键词声明（PM 立单时写），
    # 未声明即视为必派——宁可要求复核，也不静默放行。
    remark = idx.get("remark") or ""
    for kw in R11_EXEMPT_KEYWORDS:
        if kw in remark:
            return True, f"索引备注命中免复核关键词「{kw}」"
    return False, ""


def check(task: dict) -> dict:
    """返回 {ok, reasons[], warnings[], snapshot{}}；ok=False → 调用方必须 hold。"""
    tid = task["task_id"]
    reasons: list[str] = []
    warnings: list[str] = []

    drift = sm.selfcheck(AUTHORITY["state_def"])
    if drift:
        return {"ok": False, "reasons": ["C3 映射层漂移："] + drift, "warnings": [],
                "snapshot": {}, "checked_at": now_iso()}

    idx = read_index(task["index_row"], tid, task.get("index_override"))
    led = read_ledger(tid, task.get("ledger_override"))
    fo = task.get("flow_override")
    art = read_artifacts(tid, (Path(__file__).resolve().parent / fo) if fo else None)
    warnings.extend(idx.get("decode_warnings", []))
    warnings.extend(led.get("decode_warnings", []))
    if idx.get("row_corrupted"):
        reasons.append(f"读① 索引行 #{task['index_row']} 含坏字节，状态不可判 → fail-safe hold")
    if led.get("decode_critical"):
        reasons.append("读② 台账回合头/签署行含坏字节，相关回合证据不可判 → fail-safe hold")

    if not idx["found"]:
        reasons.append(f"读① {idx['reason']}")
    else:
        if idx["invalid_word"]:
            reasons.append(f"读① 状态列无效写法「{idx['status_raw']}」（01 §二：受控六词之外一律视为无效）")
        if not idx["tid_in_row"]:
            reasons.append(f"读① 行#{task['index_row']}不含本单号 {tid}（行↔单锚定失败）")
        if idx["status_word"] and task.get("line") and idx["section"] != task["line"]:
            warnings.append(f"行#{task['index_row']}位于 {idx['section']} 区，与单号线别 {task['line']} 不符")

    seg = sm.role_segment(tid) if sm.TASK_ID_RE.match(tid) else None
    if seg is None:
        reasons.append(f"单号 {tid} 非法（真单号格式 DS-/SL- + DE|DEV|QA|AR）")
    elif task.get("role") and task["role"] != seg:
        reasons.append(f"读① 角色段不符：task.role={task['role']} ≠ 单号段 {seg}（公共条款 §八）")

    if idx.get("found") and idx.get("status_word"):
        ilv = sm.level(idx["status_word"])
        if led["evidence_level"] is None:
            if ilv >= 1:
                reasons.append(f"读② 台账无该单任何结论回合，索引却标「{idx['status_word']}」（无依据）")
        elif led["evidence_level"] != ilv:
            reasons.append(
                f"三源不一致：索引级 {idx['status_word']}({ilv}) ≠ 台账证据级 {led['evidence_level']}"
                f"（末判回合：{led['last_judged_round']}）")

    ilv_now = sm.level(idx["status_word"]) if idx.get("status_word") else None
    if ilv_now is not None:
        if ilv_now >= 3 and not art["deliverables"]:
            reasons.append(f"读③ 索引「{idx['status_word']}」但流转区无 "
                           f"交付-/裁定-/架构判定-{tid}*.md")
        if ilv_now >= 4 and not art["reports"]:
            exempt, why = r11_exempt(idx, tid)
            if exempt:
                warnings.append(
                    f"读③ 索引「{idx['status_word']}」无 复核报告-*{tid}*，但{why}"
                    " → 按 05 §四 降为二读（台账回合 + 交付件 mtime），复核报告要求免除")
            else:
                reasons.append(f"读③ 索引「{idx['status_word']}」但无 复核报告-*{tid}*"
                               "（未命中 05 §四 免复核口径 → 停单 hold）")
    # DS-DEV-054 E7：R11.1 倒挂两向——名单内（PM 登记既判）→ 警告不 hold；名单外 → hold 停单
    exceptions = load_exceptions()
    for r in art["reports"]:
        if r.get("order_timing") == "inverted":
            qa = r.get("qa_order")
            pol = r.get("mtime_pollution") or {}
            if pol.get("polluted"):
                # DS-DEV-351 A1：确定性污染识别成立 → 警告不 hold（不进 reasons）
                matched = pol["reset_match"]
                warnings.append(
                    f"R11.1 元数据污染（非真实倒挂）：{r['name']} mtime 早于 "
                    f"{r.get('order_file')} 系复核单 mtime 被工作区复原刷新所致"
                    f"（该 mtime 早于其首次入库 {pol.get('order_first_add_epoch') or '未入库'}，"
                    f"并落在 reflog reset 时刻 {matched['reset_epoch']} 的 "
                    f"{matched['delta_seconds']}s 邻域；报告首次入库 "
                    f"{pol.get('report_git_epoch')} 且工作区 sha256 与入库 blob 一致）"
                    " → 警告不 hold，报 PM 追核")
            elif qa and qa in exceptions:
                warnings.append(
                    f"R11.1 既判豁免（名单内）：{r['name']} mtime 早于 {r.get('order_file')}"
                    f"（QA={qa} 已在 PM 维护的既判豁免名单 → 警告不 hold，报 PM 追核）")
            else:
                reasons.append(
                    f"R11.1 时序倒挂未在豁免名单：{r['name']} mtime 早于 {r.get('order_file')}"
                    f"（QA={qa or '未知'} 不在 orchestrator/v1/config/justified_exceptions.json"
                    " → 停单 hold；既判历史须 PM 先登记名单，否则不得静默放行）")

    snapshot = {"index": idx, "ledger": led, "artifacts": art}
    return {"ok": not reasons, "reasons": reasons, "warnings": warnings,
            "snapshot": snapshot, "checked_at": now_iso()}


if __name__ == "__main__":
    import sys
    tid = sys.argv[1] if len(sys.argv) > 1 else "DS-DE-256"
    row = int(sys.argv[2]) if len(sys.argv) > 2 else 535
    print(json.dumps(check({"task_id": tid, "index_row": row, "role": sm.role_segment(tid)}),
                     ensure_ascii=False, indent=2))
