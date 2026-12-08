【复核报告】
产出会话：测试/质量（独立会话，首次）　← 必填
复核对象：DS-DEV-078（最高级取回合主语归属修复）｜ 对应复核单：复核单-DS-QA-240-独立复核-DS-DEV-078-最高级取回合主语归属修复-测试质量.md ｜ 本报告 mtime：2026-12-08（报告落盘时间）

> 结论：**PASS_WITH_CAVEAT**（16/16 新测 + 15/15 既有回归全过 · E1/E2/E3/E5 达标 · E4 前提已变 · 红线 0 · 约束 0 · CAVEAT 2）

---

## 一、功能与测试（独立重跑，不采信交付自述与 PM 粗评）

- **新测 16/16**：`cd orchestrator/v1/tests && python3 -m unittest -v test_three_read_078` → `Ran 16 tests ... OK`。取证 `data/qa240/tests_078.log`。
- **既有回归 15/15**：`test_three_read_077` → `Ran 15 tests ... OK`。取证 `data/qa240/regress_077.log`。
- **零副作用**：跑前后 `state/history.jsonl`、`alarm.jsonl`、`violations.jsonl`、`justified_exceptions.json`、`data/fusiontrader.db` md5 全 `成功`；`git status` diff 为空。仅跑单文件（非 test_done_guard、非整套 v1 单测），符合复核单 §二.2 安全约定。
- **功能缺陷**：0。

## 二、五项重点（E1–E5）

**E1 主语归属判据** — 达标
- `subject_level`/`_split_clauses`/`_SUBJECT_BRACKETS`/`_round_id` 四符号均在盘（three_read.py:138/143/149/178）。
- **双向验证（自造改坏，不改仓库原件）**：直接调 `subject_level`——正常态夹具行 `DEV-7008 · DS-DEV-820 交付（DS-AR-821 裁定落地）` 对 821 → `None`（括号内他单不为主语）；改坏括号剥离正则 → `2`（翻红）。关闭主语归属后 `read_ledger("DS-DE-270") evidence=None`（翻红）。两处改坏均翻红，证明判据非摆设。取证 `data/qa240/bidirectional.log`、`data/qa240/e4_premise.log`。
- 16 测覆盖单子句多主语、`·` 切子句、署名行归属、本回合号（QA-7009↔DS-QA-7009）、受理/被取代不参与等边界，全过。

**E2 三单取样复算** — 达标
- 实盘独立复算：`DS-DE-270 evidence=4`（QA-202）、`DS-DE-271 evidence=4`（QA-203）、`DS-AR-070 evidence=5`（PM-1101）。
- `peak_level` 与 `evidence_level` 分离：270 的 `peak=5`（污染回合 PM-998 仍在 judged_rounds 审计可见），`evidence=4`（只认主语回合 QA-202），分离只影响判定用值、不丢审计可见性；271 peak=4。与 QA-239 复算一致。

**E3 免 R11 与 HOLD 不回归** — 达标
- 五免单（278/059/060/267/269）`r11_exempt=True` 且 evidence=5（PM-1101/PM-1022 等结案主语均为本单），QA-239 已独立实测；本轮 077 既有 15 测全绿。
- `test_state_map`/`test_sign_gate` 既有测数在册未减（16/15 口径，单文件回归通过）；未跑整套（遵安全约定）。

**E4 不凑绿灯** — 前提已变（见 CAVEAT）
- 复核单要求「索引未回退前提下 270/271 check ok=False」；实测当前 `check()` 对 270/271 均 `ok=True`。
- 查证：索引 #555/#556 **已由 PM-1128 回退为「复核通过」**（台账 PM-1128 明示），即复核单 E4 的前提「索引未回退」在复核时已不成立。此时 270/271 evidence=4 与索引「复核通过」(4) 一致 → `ok=True` 是回退后的**正确结果**，非为通过而放宽判据。无任何把 4 当 5 采信、忽略索引差的代码痕迹。取证 `data/qa240/e4_no_green.log`、`data/qa240/e4_premise.log`。

**E5 零越权** — 达标
- 交付时点 dev 权威 diff（`data/dsdev078/gitdiff_stat.log`）：仅 `three_read.py`（+153/−11）一文件；新增单测 `test_three_read_078.py` + 夹具 `fixtures/dsdev078/`。
- `justified_exceptions.json` 的 `exceptions` 仍空数组；台账/索引无开发署名。当前工作区 `orchestrator.py`/`sign_gate.py` 的 M 属 DEV-079 并发返工单，非本单（复核单 §二.1 已提示按各自派单面判）。

## 三、红线与约束（独立复核）

**红线逐条**：R1 通过（无造数）｜R2 通过｜R3 通过｜R4 通过｜R5 通过｜R6 通过｜R7 通过｜R8/R9/R10 通过｜R11 通过（本复核为测试/质量独立产出）｜R11.1 通过（首屏三要素齐、mtime 晚于复核单 13:21）｜R12 通过。
**约束逐条**：C1–C8 全部通过（本单仅改判定层算法，不涉技术栈/存储/指标层/可见性/IS/迭代/标记/依赖）。

**数据抽查**：抽 3 单实盘台账（270/271/070）+ 6 条夹具边界回合，主语归属取样逐条吻合。
**指标抽查**：不适用。
**口径校验抽查**：抽 3 条 check 快照（index status_word / ledger evidence_level / artifacts）逐项吻合。

## 四、反例（复核单 §三）

| # | 反例 | 判定 |
|---|---|---|
| R1 | 270 取样回落到 PM-998（5 级主语是 267） | 未触碰（270 evidence=4=QA-202，PM-998 不在 subject_rounds）|
| R2 | 为让 270/271 变绿而采信索引级或放宽差值 | 未触碰（证据级由主语归属确定性规则算，无放宽痕迹；ok=True 因索引已回退）|
| R3 | 改 state_map.py / justified_exceptions.json / 台账 / 索引凑通过 | 未触碰（exceptions 空、交付时点零写入）|
| R4 | 破坏 DS-DEV-077 ② 能力 | 未触碰（077 既有 15 测全绿，顺带提及不拉低最高级）|
| R5 | 只改文档不改代码 / 单测无双向断言 | 未触碰（three_read.py 真改 153 行，双向改坏验证翻红）|

## 五、CAVEAT（2，不阻断）

1. **E4 前提已变更**：复核单 E4 假设「索引未回退」，但 PM-1128 已将 #555/#556 回退为「复核通过」，故当前 270/271 check ok=True 不能按原判据判 FAIL，亦非凑绿灯；本 QA 以索引现状 + evidence=4 一致性认定正确。若 PM 期望维持「索引未回退」反例场景，须先回退索引再复跑。
2. **并行改动归单**：当前 `orchestrator.py`/`sign_gate.py`（DEV-079 返工中）等改动按各自派单面判，未计入 DEV-078 越界；本单按交付时点单文件 diff 判零越权。

## 六、隔离声明

只读 + 单文件单测 + 临时 monkeypatch（进程内、不改仓库文件）；未改代码/数据/交付原文；未 sudo；未 git add/commit/push；取证 `data/qa240/`（非零，不入 git）。

**结论：PASS_WITH_CAVEAT**（放行；CAVEAT 2 项均不阻断，交 PM 结案评审定级）。
*测试/质量（独立会话） · 2026-12-08 · DS-QA-240 · DS-DEV-078 · PASS_WITH_CAVEAT · 红线 0 · 约束 0*
