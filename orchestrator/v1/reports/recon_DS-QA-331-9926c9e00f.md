# 对账裁决取证报告：DS-QA-331（索引 #679）

**卡号**：t-ftb-28f264b763f2　**fp**：9926c9e00f　**类型**：recon　**角色**：PM
**生成时间**：2026-12-21T23:58Z（UTC+8 本地 2026-12-22 07:58）
**数据源**：ssh super@172.18.56.80（.80），全部只读；本报告不修改索引/台账/流水/任务 JSON/hold 文件，不执行 orchestrator sign/advance/create/repoint，不写 DONE/PENDING，不改动既有交付件。

---

## 一、hold 指出的不一致（原始线索）

`orchestrator/v1/state/hold/DS-QA-331.md`（sha256 `3f30c9fa61229e92468cb4f39dd1bdcace9ab54ed1b27f8214df13dd8ab23b62`，mtime 2026-12-21 23:40:02.561708006 +0800，2515 B）：

- 类型 **drift**，处置：停在该态、禁自动推进/禁伪造。
- 原因：「三源不一致：索引级 **已派发**(1) ≠ 台账证据级 **3**（末判回合：回合 DEV-100 · 2026-12-21 · DS-DEV-351 交付：R11.1 mtime 污染型表观倒挂判据根治（开发））」
- 三源快照见 hold 内 JSON 块（索引 status_word=`已派发`、ledger evidence_level=3、artifacts deliverables=[]）。

---

## 二、独立复核（逐项核对，含当前实测）

### 2.1 三源快照与 hold 一致 → drift 判据成立

远端 2026-12-21 23:49 直接跑 `three_read.check({"task_id":"DS-QA-331","index_row":679,"role":"QA"})`（`three_read.py` 纯读，不写文件）：

| 源 | 字段 | 值 | 路径/行号 |
|---|---|---|---|
| ① 索引 | row/section/status_word | 679 / DS / **已派发**（当时） | `虚拟团队/流转/00-任务闭环索引.md:395` |
| ① 索引 | status_word 级别 | `sm.level("已派发")` = **1** | `state_map.py` LEVEL_PATTERNS |
| ② 台账 | evidence_level / peak_level | **3** / 3 | `虚拟团队/05-台账.md`（read_ledger） |
| ② 台账 | 末判回合 | 回合 DEV-100 · 2026-12-21 · DS-DEV-351 交付：R11.1 mtime 污染型表观倒挂判据根治（开发），level 3 | 同上 |
| ③ 流转件 | deliverables / reports | [] / [] | `虚拟团队/流转/`（glob 交付-*.md、裁定-*.md、架构判定-*.md、复核报告-*.md） |

**结论**：hold 快照与源码逻辑一致，`1 ≠ 3` 的不一致**真实存在**，drift hold 成立。

### 2.2 索引当前已被人工改为「待复核」——读② 不一致项消失，但 hold 未解除

- 2026-12-21 23:49 实测：`虚拟团队/流转/00-任务闭环索引.md:395` 行 #679 状态列 = **`待复核`**（`sm.level("待复核")` = 3），行 mtime 2026-12-21 23:46:31。
- 此时 `check()` 的**读② 分支不再触发**（3 == 3）。
- 但 `check()` 仍返回 `ok=false`，reason 只剩一条：
  > `读③ 索引「待复核」但流转区无 交付-/裁定-/架构判定-DS-QA-331*.md`
- 原因：`read_artifacts()`（`three_read.py:569`）对 `ARTIFACT_GLOBS = ("交付-*.md","裁定-*.md","架构判定-*.md")` 与 `复核报告-*.md`（:581）全匹配为空；`ilv_now=3 >= 3` 且 `deliverables` 为空 → 触发读③。
- **结论**：改索引只消掉读②，随即触发读③，仍 hold。

### 2.3 台账「证据级 3」的根因：他单回合的附带提及被误算为本单主语

- `read_ledger("DS-QA-331").subject_rounds` 两条：
  1. `回合 DEV-100 · 2026-12-21 · DS-DEV-351 交付：R11.1 mtime 污染型表观倒挂判据根治（开发）`，level 3
  2. `回合 PM-1506 · 2026-12-21 · 派单 DS-QA-331（mtime污染判据根治·测试质量）`，level 1
- **关键证据（实测坐实）**：`05-台账.md:83265` 签名行
  ```
  *开发（本会话） · 2026-12-21 · DEV-100 · DS-DEV-351 交付 · 转 PM 受理 + DS-QA-331 独立复核（R11）*
  ```
  被 `subject_level(line, "DS-QA-331", round_id)` 判为 **level=3**（实测 `sub_level=3`），而该行属于 **DS-DEV-351 的交付回合 DEV-100**（回合头 `05-台账.md:83245`），并非 DS-QA-331 的主语回合；该行仅以「+」连带提及 DS-QA-331 并命中「独立复核」词。
- 相反，PM-1506 派单行 `05-台账.md:83274`（本单真正的主语行）因含「独立复核」词也被判 level 3，而 PM-1505 口径裁定回合（`:83267` 回合头、`:83271` 署名行）被判 level 1。
- PM-1506 已把此缺陷登记为 **DS-DEV-352** 修复项（台账末段「three_read 主语归属误判（他单署名行附带提及被算作本单主语）登记 DS-DEV-352 修」）。
- **结论**：台账证据级 3 由**他单回合的附带提及**抬升，非本单真实结论；`1 ≠ 3` 的 drift 是「主语归属缺陷」的产物，不是某源数据写错。

### 2.4 索引手改未按流程留痕（独立缺口）

- `虚拟团队/流转/01-任务变更流水.md` 对 `#679` 与 `DS-QA-331` 的 grep 均 **0 命中**；末条为 #678（PM-1502 新增 → 已派发）。
- 按 `01-状态与流程定义.md` §二「已派发行」：「按线分权改主表（系统线=PM…）；**状态变化同步追加 `流转/01-任务变更流水.md`**」。
- **结论**：索引从「已派发」改为「待复核」（用户裁定 A）未在变更流水登记，属流程留痕缺口。

### 2.5 R11 复核链路现状：QA 已唤起，但复核未执行、无交付件

- `orchestrator/v1/sessions/qa/PENDING_DS-QA-331.md` 存在（358 B，created_at 2026-12-21T15:50:56Z，stage=test，role:QA）→ QA 已被唤起并处于待执行（与 PM-1506「改按历史无卡模式唤起：PM 经 adapter 链投递 task_id=DS-QA-331 / stage=test / pointer=PENDING」一致）。
- `sessions/qa/` **无** `DONE_DS-QA-331.md`；流转区**无** `复核报告-DS-QA-331-*.md`。
- **结论**：R11 独立复核尚未执行，不存在任何交付件/复核报告；读③ 未满足是客观事实。

### 2.6 drift hold 文件本身未随原因变化刷新（陈旧风险）

- `write_hold()`（`orchestrator/v1/orchestrator.py:155`）：`idempotent` 且 `_hold_kind(p) == kind` 时**直接 `return None`，不刷档**（保持 mtime 安静）。
- 故 `state/hold/DS-QA-331.md` 仍持 23:40 的「已派发(1) ≠ 证据级 3」原因，board hold 列可能陈旧；**这不是数据错误，是 idempotent 设计的副作用**。

### 2.7 佐证：「待复核」非 QA 复核单的惯用状态词

- 索引表实测（`read_index` 全表扫描）：54 行 QA 行状态词分布 = **结案 52、已派发 2**，**无「待复核」**；132 行 DEV 行 = 结案 296、暂缓 5、待复核 2。
- 历史 QA 单（DS-QA-330、DS-QA-323）交付物均只有 `复核报告-DS-QA-xxx-…-测试质量.md`，无 `交付-*.md`；`read_artifacts` 对其 deliverables 同样为空。
- **结论**：对 QA 复核单，「已派发 → 复核通过/结案」是常态；把索引 #679 标为「待复核」既非惯用词，也不满足 read_artifacts 的交付件门槛。

---

## 三、处置建议（供人裁决；本卡不替改数据）

### A. 立即项（流程留痕）
PM 补记 `虚拟团队/流转/01-任务变更流水.md` 中 #679 的「已派发 → 待复核」变更（记录时间、裁定依据「用户裁定 A」、操作者），消除 01 §二 的留痕缺口。**不改索引、不改台账。**

### B. 根因项（代码缺陷，已登记 DS-DEV-352）
修 `three_read.py` 的 `subject_level()`：他单回合（round_id 主语 ≠ 本单 tid）的**附带提及**（如 `+ DS-QA-331 独立复核`）不得抬升本单证据级；主语判定应基于回合头/署名行的主语归属，而非关键词命中。
- **修前临时缓解**：以 `ledger_override` 指向不含 DEV-100 签名行的台账片段，或配置排除该行，让 DS-QA-331 的 ledger evidence_level 回落到其真实主语回合（PM-1506 派单，level 1）。
- 修后重跑 `three_read.check(DS-QA-331)`，若 `ok=true` 则由人工/骨架解除 drift hold。

### C. 链路项（R11 复核执行与状态收口）
1. QA 执行 R11 独立复核（按派单 §三-A A1–A6 + §三-B E1–E6 门槛 + R4「先入库后改 mtime 不得判污染」），交付件落盘为 `虚拟团队/流转/复核报告-DS-QA-331-<fp>-测试质量.md`（`read_artifacts` 的 reports 正则 `^复核报告-((?:DS|SL)-QA-\d+)-`）。
2. 复核通过后，按 read_artifacts 口径（reports 非空）把索引 #679 收口为与证据一致的状态词（历史 QA 常态为「结案」/「复核通过」，**非「待复核」**）。
3. **三源一致（check ok=true）后，再解除 drift hold**；在读③ 未满足前**不要手工解除**，否则违反 01 §二 / DS-DEV-052 §一.4「绝不伪造」。

### D. 需人裁决的遗留问题
- 索引 #679 已手改为「待复核」，该状态是否须随 R11 链路结案回写为「结案」/「复核通过」？（当前「待复核」在 QA 行非常态，且与 read_artifacts 交付件门槛冲突。）
- drift hold 文件原因陈旧（仍写「已派发(1) ≠ 证据级 3」）是否需在解除前由人工显式刷新？（`write_hold` idempotent 不刷新，属设计副作用。）

---

## 四、结论

**verdict = CONFIRM_DRIFT**：hold 成立，三源不一致客观存在且已独立复核证实；但根因是 `three_read.py` 主语归属缺陷（他单回合附带提及抬升本单证据级至 3）+ 索引状态词与 `read_artifacts` 交付件语义错配，**不是**索引或台账数据写错。当前人工改索引为「待复核」只消掉读②，随即触发读③（流转区无交付件），仍 hold；QA 已唤起（`sessions/qa/PENDING_DS-QA-331.md`）但复核未执行、无交付件；另存在变更流水未登记的流程留痕缺口。

---

## Verdict（机读）

```json
{
  "task_id": "DS-QA-331",
  "card_id": "t-ftb-28f264b763f2",
  "card_type": "recon",
  "verdict": "CONFIRM_DRIFT",
  "summary": "hold 成立：索引已派发(1) ≠ 台账证据级 3 真实存在；根因为 three_read 主语归属缺陷（他单 DEV-100 回合附带提及被算作本单主语）+ 索引状态词与 read_artifacts 交付件门槛错配；当前人工改索引为「待复核」触发读③（无交付件）仍 hold，QA 已唤起但复核未执行。",
  "proposed_action": "先补记流转/01-任务变更流水.md 的 #679 状态变更留痕；再按已登记的 DS-DEV-352 修 three_read 主语归属（修前可用 ledger_override 剔除 DEV-100 行）；QA 落复核报告并复核通过后收口索引状态词，三源一致后再解除 drift hold，读③ 未满足前不手工解除。",
  "evidence": [
    "state/hold/DS-QA-331.md sha256=3f30c9fa61229e92468cb4f39dd1bdcace9ab54ed1b27f8214df13dd8ab23b62（未变），drift 原因：索引级已派发(1) ≠ 台账证据级 3",
    "虚拟团队/流转/00-任务闭环索引.md:395 行 #679 实测 status_word=待复核(sm.level=3)，mtime 2026-12-21 23:46:31（人工手改）",
    "three_read.check(DS-QA-331) 2026-12-21 23:49 实测 ok=false，唯一 reason：读③ 索引「待复核」但流转区无 交付-/裁定-/架构判定-DS-QA-331*.md；artifacts deliverables=[] reports=[]",
    "05-台账.md:83265 签名行（属 DS-DEV-351 交付回合 DEV-100，回合头 :83245）被 subject_level 判为 DS-QA-331 level=3 —— 他单附带提及误算主语（实测 sub_level=3）",
    "虚拟团队/流转/01-任务变更流水.md 对 #679/DS-QA-331 零命中，末条为 #678 PM-1502 → 违反 01 §二「状态变化同步追加变更流水」",
    "orchestrator/v1/sessions/qa/PENDING_DS-QA-331.md 存在(created_at 2026-12-21T15:50:56Z, stage=test, role:QA)，无 DONE_DS-QA-331.md，无复核报告 → R11 未执行",
    "3_read.py read_artifacts :569 ARTIFACT_GLOBS=(交付-*.md,裁定-*.md,架构判定-*.md)，复核报告 :581 正则 ^复核报告-((?:DS|SL)-QA\\d+)-；历史 QA 单(DS-QA-330/323) deliverables 亦为空",
    "orchestrator.py write_hold :155 idempotent 同型 return None 不刷档 → hold 文件原因陈旧",
    "索引全表实测：54 行 QA 行 = 结案 52 + 已派发 2，无「待复核」；132 行 DEV 行 = 结案 296 + 暂缓 5 + 待复核 2"
  ],
  "next": "人工裁决：补记变更流水 → DS-DEV-352 修主语归属 → QA 执行 R11 并落复核报告 → 三源一致后解除 drift hold；本卡不写权威数据。"
}
```

---

## 复核后进展（2026-12-22 00:08 实测，drift 已收敛）

本报告落盘（23:59）后，对账对象状态发生演进：	hree_read.py DS-QA-331 679 复测结果——

| 源 | 报告时（23:50） | 现在（00:08） |
|---|---|---|
| 索引 #679 状态词 | 已派发（1） | **结案**（5） |
| 台账证据级 / 末判回合 | 3 / 回合 DEV-100 | **5** / 回合 PM-1507 · DS-DEV-351 结案（R11 PASS）+ DS-QA-331 |
| 流转区交付件 / 复核报告 | 0 / 0 | **1 / 1** |
| 	hree_read.check() | ok=False（读② 1≠3） | **ok=True**（三源一致） |

即：QA 已执行 R11（复核报告 23:57:36 落盘、总评 PASS）、台账补记回合 QA-331 后，PM 于 00:01–00:08 间把索引 #679 推进到「结案」并补记 PM-1507 回合，三源一致、hold 解除条件满足。

**最终结论（本单对账）**：drift 曾成立（CONFIRM_DRIFT，报告为证），且根因是 three_read 主语归属缺陷 + QA 单证据级继承被复核单 DEV-351 的级别；PM 已按建议路径收口（QA 执行 R11 → 索引推进 → 补记流水），三源现已一致。建议后续仍修 three_read._round_level 的主语归属（他单回合提及不得计入本单证据级），否则同类「QA 单证据级继承」会再次制造表观 drift。
