#!/usr/bin/env python3
"""orchestrator/v1 · sign_gate.py —— approve 签字闸门纯逻辑层（DS-DEV-054 任务3）

依据：立项单 §三 项3、派单-DS-DEV-054 §一（两件+遗留两件）、纲领/01 §三 流程链。
原型 `orchestrator/proto/approve.py`（T-9xxx 已验）复刻三拒 + --back-to，**proto 只读零污染**。

职责边界（本文件=纯逻辑，不做 I/O）：
  - 闸门三拒判定：C1 无 who（由 orchestrator.py 的 argparse required=True 承担，argparse 拒）
    / C2 打回无 reason / C3 单不在闸门态（含已结案不可重复 sign）
  - PM 态五步子步序（pm-review 内 accept→review→r11；test-review 只许 close）
  - 受理检查（交付件按首行类型分流：`# 交付` 校验三必答；AR 段 `# 裁定`/`# 架构判定` 仅验首行）→ 不过则返回打回原因
  - 五步↔纲领01 §三流程链映射表（E4 selfcheck 对照源）

五步语义（派单 §一.2，索引不落词、状态机内子步）：
  ③ 受理检查 = pm-review/accept   （不过 → 打回 dev，E5）
  ④ 粗评     = pm-review/review  （PM 判定字段 --verdict，fail → 打回 dev）
  ⑤ 派 R11   = pm-review/r11     （生成 R11 待办 + 转 test）
  ⑤ 独立复核 = test（QA DONE → test-review，任务2 已实现）
  ⑥ 结案评审 = test-review/close （派单方签字，通过 → done=⑦ 结案）

签者归属（纲领01 §三：③④⑥ 均为派单方动作）：系统线 DS→pm，策略线 SL→gk（守门人）。
"""
from __future__ import annotations

import re

# 闸门态（未签字 advance 推不过去；E1）
GATE_STATES = ("pm-review", "test-review")

# pm-review 内三子步（顺序固定，禁压缩/跳步——反例 C2）
PM5_STEPS = ("accept", "review", "r11")
CLOSE_STEP = "close"
ALL_STEPS = PM5_STEPS + (CLOSE_STEP,)

WHO_CHOICES = ("pm", "gk", "qa", "dev", "test")

# 签者归属：派单方签字（PM=系统线 / 守门人=策略线）
SIGN_ROLE = {"DS": "pm", "SL": "gk"}

# DS-DEV-723：打回迁出态（纲领 01 §三 回边表四行，迁入态一律 dev）
BACK_TO_STATES = ("pm-review", "test", "test-review")

# 受理检查三必答标记（开发/数据工程交付件必答字段，缺一即不过）
ACCEPT_REQUIRED_MARKERS = ("数据口径声明", "指标来源声明", "未成交")

# DS-DEV-079（DS-AR-071 裁定 §二 Path A）：架构裁定件首行白名单——仅 AR 段识别，
# 只要求首行标记，不校验三必答（架构不写库、不做交易，无「未成交」语义）。
RULING_FIRST_LINES = ("# 裁定", "# 架构判定")

# E4：五步映射 ↔ 纲领01 §三 流程链（①派单→⑦结案；⑧ Git 提交不属骨架，不映射）
# 键=纲领节点号，value=(v1 节点, 纲领节点标签, 说明)
FLOW_CHAIN_MAP: dict[str, tuple[str, str, str]] = {
    "①": ("check",           "派单",     "任务单落盘 + PENDING 投递（check 态收单）"),
    "②": ("dev",             "执行",     "承接角色执行，DONE 执行方自落盘、骨架只校验"),
    "③": ("pm-review/accept", "受理检查", "交付件齐全+三必答校验，不过打回 dev"),
    "④": ("pm-review/review", "粗评",     "PM 判定字段（--verdict），fail 打回 dev"),
    "⑤": ("test",            "独立复核", "pm-review/r11 派 R11 待办→转 test；QA DONE→test-review"),
    "⑥": ("test-review/close", "结案评审", "对照 R11 报告结论，派单方签字通过转 done"),
    "⑦": ("done",            "结案",     "验收通过、状态列落「结案」"),
}


def expected_signer(line: str) -> str:
    """闸门签字人：派单方（DS→PM，SL→守门人）。"""
    return SIGN_ROLE.get(line, "pm")


def expected_step(state: str, pm_step: str | None) -> str | None:
    """当前态应签的下一步子步；None=该态无子步或未知态。"""
    if state == "pm-review":
        return pm_step if pm_step in PM5_STEPS else "accept"
    if state == "test-review":
        return CLOSE_STEP
    return None


def gate_three_rejects(*, state: str, line: str, who: str,
                       reason: str | None, back_to: str | None) -> tuple[int, str] | None:
    """闸门三拒判定（C1 无 who 在 argparse 层，此处为 C2/C3 + 签者归属）。

    返回 None=放行到子步解析；否则 (exit_code, 拒绝文案)。
    检查顺序：C2 打回无 reason → C3 单不在闸门态（含已结案）→ 签者归属。
    """
    # C2：打回（--back-to）必须带 reason
    if back_to and not (reason or "").strip():
        return 2, "⛔ 闸门三拒：打回无 reason（--reason 必填）——拒绝打回"
    # DS-DEV-723：--back-to 白名单仅 dev（纲领 01 §三 回边表四行迁入态全部为 dev）
    if back_to and back_to not in ('dev',):
        return 2, f"⛔ 闸门三拒：--back-to 非法值 {back_to}（仅允许 dev）E001——拒绝打回"
    # DS-DEV-723：打回迁出态仅回边表三行（pm-review / test / test-review），
    # 表外迁出态（check/inbox/dev/done…）一律 E001，卡片零移动。
    if back_to and state not in BACK_TO_STATES:
        return 2, (f"⛔ 闸门三拒：--back-to 迁出态非法（当前 {state}；回边表仅允许 "
                   f"{'/'.join(BACK_TO_STATES)}）E001——拒绝打回")
    # C3：单不在闸门态（打回走 BACK_TO_STATES 校验，见上）
    if not back_to and state == "done":
        return 2, f"⛔ 闸门三拒：单不在闸门态——已结案不可重复 sign"
    if not back_to and state not in GATE_STATES:
        return 2, f"⛔ 闸门三拒：单不在闸门态（当前 {state}；闸门态=pm-review/test-review）"
    # 签者归属：打回按回边表「触发人权限」——派单方打回 / 测试质量打回；
    # 派单方按线别取（DS→pm、SL→gk），不得跨线越权（DS 单不许 gk 打回）。
    if back_to:
        allowed = (expected_signer(line),) if state != "test" \
            else ("qa", "test")
        if state == "test-review":
            allowed = (expected_signer(line), "qa", "test")
    else:
        allowed = (expected_signer(line),)
    if who not in allowed:
        action = "打回须由" if back_to else "须由"
        return 2, (f"⛔ 闸门拒：{state} {action} {'/'.join(allowed)} 触发，"
                   f"收到 who={who}（线别 {line}）")
    return None


def resolve_step(state: str, pm_step: str | None, step: str | None) -> tuple[bool, str, str | None]:
    """子步解析：缺省=当前应签步；显式指定必须等于应签步（五步不可压缩，反例 C2）。"""
    exp = expected_step(state, pm_step)
    if exp is None:
        return False, f"⛔ 单不在闸门态（{state}），无子步可签", None
    given = step or exp
    if given not in ALL_STEPS:
        return False, f"⛔ 未知子步「{given}」（可选：{'/'.join(ALL_STEPS)}）", None
    if given != exp:
        return False, (f"⛔ 五步不可压缩/跳步：当前态 {state} 应签子步「{exp}」，收到「{given}」"
                       f"（子步序 {'→'.join(PM5_STEPS)}→test→close）"), None
    return True, "", given


# DS-DEV-735 C2/D2：结论字段行首锚定正则——允许引用块（>）与列表前缀（-/*/+）及其组合、
# 行首空白与加粗；禁止全文 re.search（R2：正文段落中的「本节结论如下」不得误识别）。
_CONCLUSION_LINE_RE = re.compile(
    r"^[ \t]*(?:(?:[-*+][ \t]+|>[ \t]*))*(?:\*\*)?结论(?:\*\*)?[ \t]*[:：][ \t]*(?P<value>.*)$"
)


def conclusion_line(text: str) -> tuple[int, str, str] | None:
    """返回 (1 起行号, 原文行, 结论值)；仅行首锚定识别结论字段，供输出侧打印复核。"""
    for lineno, line in enumerate(text.splitlines(), 1):
        m = _CONCLUSION_LINE_RE.match(line.rstrip("\r"))
        if m:
            return lineno, line.rstrip("\r"), m.group("value").strip()
    return None


def _conclusion_value(text: str) -> str:
    """取约定结论字段/段落中的结论值；不读取其余正文。"""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        m = re.match(
            r"^##\s+结论(?:\s*[:：]\s*(?P<value>.*))?\s*$",
            line,
        )
        if not m:
            continue
        value = (m.group("value") or "").strip()
        if value:
            return value
        # ``## 结论`` 后空一行，取结论段第一条非空内容；下一小节不算。
        for following in lines[i + 1:]:
            if following.lstrip().startswith("#"):
                break
            if following.strip():
                return following.strip()
        return ""

    info = conclusion_line(text)
    return info[2] if info else ""


def has_blocking_verdict(text: str) -> bool:
    """R11 结论是否明确为 FAIL / BLOCK（DS-DEV-295）。

    只检查约定的「结论」字段/段落，不对报告其余正文做 ``FAIL|BLOCK``
    字面扫描；PASS 结论后的说明性字段名、引用或失败分析不改变 PASS。
    结论值以 FAIL / BLOCK 开头即为阻断，例如 ``FAIL（原因）`` /
    ``BLOCK: <reason>``。没有结论或结论为 PASS 时，本检查不新增阻断；
    交付/复核证据在场与 PASS 语义由其它闸门分别处理。
    """
    value = _conclusion_value(text).strip()
    value = value.lstrip("*_`").lstrip()
    return re.match(r"(?:FAIL|BLOCK)(?![A-Za-z0-9_])", value, re.IGNORECASE) is not None


def _qa_report_has_conclusion(text: str) -> bool:
    """QA 复核报告结论判定：`## 结论` 段优先；无则接受报告头部（前 15 行）的「结论：」行。

    两种写法都是实际在案格式（QA-348 用 `## 结论`，QA-347 用 `> **结论：PASS_WITH_CAVEAT**（…）`），
    只对 QA 报告放宽，不改变 `has_blocking_verdict` 的阻断口径。
    """
    if _conclusion_value(text).strip():
        return True
    head = text.splitlines()[:15]
    return any(
        re.match(r"[ \t]*(?:(?:[-*+][ \t]+|>[ \t]*))*(?:\*\*)?结论(?:\*\*)?[ \t]*[:：][ \t]*\**\s*(PASS|FAIL|BLOCK)", ln)
        for ln in head
    )


def _qa_report_fails(text: str) -> list[str]:
    """QA 复核报告受理要求：三必答齐全 + 有明确结论（不重复 structure_gate 的段结构校验）。"""
    fails: list[str] = []
    for marker in ("数据口径", "指标来源"):
        if marker not in text:
            fails.append(f"QA 复核报告缺「{marker}声明」")
    if not _qa_report_has_conclusion(text):
        fails.append("QA 复核报告缺「结论」（无法判 PASS/FAIL）")
    return fails


# 占位符闸门（PM-1633）：交付件只写了骨架就盖章＝假交付。只认「整行/整格就是占位」，
# 不认引述（真实在案件有「占位残留『（占位）』：否（PASS）」这类规则引述，误杀会挡住正常件）。
_PLACEHOLDER_CELL = re.compile(r"^[（(](?:占位|示例值|待填|待补|TODO)[）)]$")
_PLACEHOLDER_LITERAL = "need to compute after final"


def _placeholder_fails(text: str) -> list[str]:
    """返回占位残留清单（空=干净）。整行占位、表格单元格占位、已知占位字面串三类。"""
    hits: list[str] = []
    for ln in text.splitlines():
        s = ln.strip()
        if not s:
            continue
        if _PLACEHOLDER_CELL.match(s):
            hits.append(s[:24])
            continue
        if s.startswith("|") and s.endswith("|"):
            for cell in s.strip("|").split("|"):
                c = cell.strip()
                if _PLACEHOLDER_CELL.match(c):
                    hits.append(c[:24])
                    break
    if _PLACEHOLDER_LITERAL in text:
        hits.append(_PLACEHOLDER_LITERAL)
    return hits


def validate_deliverable(text: str, *, role: str | None = None) -> tuple[bool, list[str]]:
    """受理检查（E5）：按首行类型分流；返回 (通过, 失败原因列表)。

    - 首行「# 交付」：开发/数据工程交付件 → 校验三必答齐全；
    - 首行「# 裁定」/「# 架构判定」：**仅 AR 角色段**架构裁定件 → 只要求首行标记，不校验三必答
      （DS-DEV-079 / DS-AR-071 裁定 §二 Path A；类型分流不得外溢到其他角色段）；
    - 其他首行：不过（含非 AR 段误用裁定件首行——反例 R3）。

    `role` = **角色段**（`state_map.role_segment`：DE/DEV/QA/AR），**不是线别**
    （`state_map.line_section` 只产 DS/SL，拿它判 AR 恒假 → 裁定分流成死代码，
    DS-DEV-079 粗评 FAIL 实证）。
    """
    fails: list[str] = []
    lines = text.splitlines()
    first = lines[0].strip() if lines else ""
    # 占位符闸门（PM-1633）：任何角色段、任何首行，占位残留一律不通过（骨架件不得过受理）
    ph = _placeholder_fails(text)
    if ph:
        fails.append(f"占位残留 {len(ph)} 处（{', '.join(ph[:3])}）→ 交付件未写完，不得过受理")
    if first.startswith("# 交付"):
        for marker in ACCEPT_REQUIRED_MARKERS:
            if marker not in text:
                fails.append(f"缺三必答字段「{marker}」")
        # L145 gap 补全：证据矩阵硬校验（深度校验由 validate_evidence_matrix 在 close 路径执行）。
        # 此处只查三必答是否齐全，且兼容既有写法，**不改变既有语义、不新增 fails 条数**：
        # - 三必答已由上方 ACCEPT_REQUIRED_MARKERS 检查；本处仅在「未成交」类证据以别样措辞出现
        #   （如未成交/未执行记录）时补一条可读缺口说明，绝不重复计缺失。
        # - 仅在存在「证据矩阵」迹象（## Evidence Matrix 段或 ## Evidence Matrix 表）时才审，
        #   避免对所有交付件追加要求。
        _has_matrix = "Evidence Matrix" in text or "证据矩阵" in text
        if _has_matrix:
            _evidence_ok = (
                ("数据口径声明" in text)
                and ("指标来源声明" in text)
                and ("未成交" in text)  # 与 ACCEPT_REQUIRED_MARKERS 同口径
            )
            if not _evidence_ok:
                fails.append("证据缺口(L145): 证据矩阵段存在但三必答不全")
        return (not fails), fails
    if any(first.startswith(p) for p in RULING_FIRST_LINES):
        if role != "AR":
            fails.append(f"首行「{first[:12]}」是架构裁定件专用，非 AR 角色段（role={role}）→ 不得走裁定分流")
        return (not fails), fails
    # QA 角色段：R11 独立复核报告首行「# 复核报告：<tid>」是 QA 的合法交付首行
    # （structure_gate 亦以此首行校验复核报告结构）。原无此分支 → QA 派单卡
    # sign accept 恒被「首行非 # 交付」打回（DS-QA-348 实证 2026-12-26）。
    if role == "QA" and first.startswith("# 复核报告"):
        fails.extend(_qa_report_fails(text))
        return (not fails), fails
    fails.append(f"首行非「# 交付」（实际：{first[:40] or '(空)'}）")
    return (not fails), fails


def five_step_selfcheck(authority_text: str) -> list[str]:
    """E4：五步映射对照 纲领01 §三 流程链逐节点一致；返回差异列表（空=一致）。

    只对照 ①~⑦（⑧ Git 提交属协调线，不在骨架映射范围）。
    """
    diffs: list[str] = []
    # 定位 §三 流程链代码块
    i = authority_text.find("## 三、标准流转链")
    if i < 0:
        return ["未在权威文本定位到「## 三、标准流转链」"]
    block = authority_text[i: authority_text.find("\n## ", i + 5)]
    if not block:
        block = authority_text[i:]
    for node, (v1_node, label, _note) in FLOW_CHAIN_MAP.items():
        line = None
        for ln in block.splitlines():
            if ln.strip().startswith(node):
                line = ln
                break
        if line is None:
            diffs.append(f"流程链缺节点 {node}（映射表有 {v1_node}）")
            continue
        if label not in line:
            diffs.append(f"节点 {line.strip()[:30]!r} 不含映射标签「{label}」")
    # 反向：映射必须恰好覆盖 ①~⑦
    expected = set("①②③④⑤⑥⑦")
    if set(FLOW_CHAIN_MAP) != expected:
        diffs.append(f"映射键集 {sorted(FLOW_CHAIN_MAP)} ≠ ①~⑦")
    # 五步子步序完整性（pm-review 三子步 + close）
    if PM5_STEPS != ("accept", "review", "r11"):
        diffs.append(f"pm-review 三子步序被改动：{PM5_STEPS}")
    if FLOW_CHAIN_MAP["⑥"][0] != "test-review/close":
        diffs.append("结案评审未挂 test-review→done 之间")
    return diffs
