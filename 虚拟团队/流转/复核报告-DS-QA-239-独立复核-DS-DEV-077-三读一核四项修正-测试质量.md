【复核报告】
产出会话：测试/质量（独立会话，首次）　← 必填
复核对象：DS-DEV-077（三读一核四项修正）｜ 对应复核单：复核单-DS-QA-239-独立复核-DS-DEV-077-三读一核四项修正-测试质量.md ｜ 本报告 mtime：2026-12-08（报告落盘时间）

> 结论：**PASS_WITH_CAVEAT**（功能 15/15 单测通过 · 五项重点 E1–E5 全部独立实测达标 · 红线 0 · 约束 0 · CAVEAT 2）

---

## 一、功能与测试（独立重跑，不采信交付自述）

- **用例 15/15 全过**：`cd orchestrator/v1/tests && python3 -m unittest -v test_three_read_077` → `Ran 15 tests ... OK`（原样输出见 `data/qa239/unittest_run.log`）。覆盖率：①免复核关键词集 4 项、②组合 check 判定 4 项、③最高结论级 2 项、④三前缀读取 2 项、⑤HOLD 可见 3 项。
- **零副作用实测**（PM-1136 P0 事故后特别核）：跑测试前后对 `state/history.jsonl`、`state/alarm.jsonl`、`state/violations.jsonl`、`config/justified_exceptions.json` 取 md5 → 全部 `成功`；`git status --short` 前后 `diff -q` 为空（`GIT_STATUS_DIFF=EMPTY`）。本单测**不触发** `test_done_guard.py`、非整套 v1 单测，符合 PM-1136 临时约定；全程未写仓库外。
- **功能缺陷**：0。

## 二、五项重点（E1–E5，独立取证）

**E1 免 R11 豁免降二读** — 达标
- 常量独立读：`R11_EXEMPT_KEYWORDS` = 8 项（不派 R11 / 不派R11 / 核对即闭环 / 核对闭环 / 纯文档 / 取代 / 裁定终止 / 裁定终结），`R11_EXEMPT_ID_PREFIX = "DS-AR-"`，与单测断言集合逐项一致。
- 实盘五免单独立复算（按索引真实行号 552/554/561/562/575）：`DS-DE-278 / DS-DEV-059 / DS-DEV-060 / DS-DE-267 / DS-DE-269` 全部 `ok=True, reasons=[], 二读=True`。取证 `data/qa239/e1_recompute.log`。
- 未命中夹具 `DS-DEV-903`（role 正确传参）仍 `ok=False`（复核报告缺失 hold），规则**未放松**。

**E2 末判回合取最高结论级** — 达标
- 单测污染夹具 `[2,5,2]` → `evidence_level=5`、`last_judged_round=PM-9003`，独立通过。
- 实盘独立复算（当前工作区，已含 DS-DEV-078 主语归属叠加）：`DS-AR-070 evidence=5`（PM-1101 结案主语=070 本单）、`DS-DE-270 evidence=4`（QA-202）、`DS-DE-271 evidence=4`（QA-203）；`DS-DE-270 peak=5` 但 `evidence=4` 证明主语归属生效、他单 5 级未污染。取证 `data/qa239/e2_e3_recompute.log`。

**E3 交付件三前缀读取** — 达标
- `ARTIFACT_GLOBS = ("交付-*.md", "裁定-*.md", "架构判定-*.md")`；实盘 `read_artifacts("DS-AR-071")` → `裁定-DS-AR-071-架构线交付件命名口径裁定-架构.md`（prefix=裁定-）被正确识别。取证同上。

**E4 HOLD 必须可见** — 达标
- 单测独立通过：`report_holds([])=0`、`report_holds(2 张)=3` 且捕获汇总行 `HOLD 2 张: DS-DE-270,DS-DE-271`；源码审计 `cmd_advance` 确含 `return report_holds(holds)` 且无回退 `return 0`。
- 实盘全量 advance 开发取证 `data/dsdev077/e3_advance_real.log` 末尾 `HOLD 4 张: DS-AR-071,DS-DE-256,DS-DE-270,DS-DE-271` + `ADVANCE_EXIT=3`，与 ④ 机制一致。本 QA **未在仓库内重跑全量 advance**（遵守 PM-1136 禁整套 v1 单测约定，避免再触发状态目录删除）。

**E5 零越权** — 达标
- 交付时点 dev 权威 diff（`data/dsdev077/e4_boundary.log`）：仅 `orchestrator/v1/orchestrator.py`（+23）与 `three_read.py`（+77），`2 files changed`；台账/索引新增「## 回合 DEV-」= 0、开发署名 = 0。
- `justified_exceptions.json` 的 `exceptions` 仍空数组（`exceptions: []`），本 QA 独立读确认未被开发写入。
- 当前工作区额外 M 的 `sign_gate.py` / `test_state_map.py` 属后续单 DS-DEV-079 的并发改动（索引 #595 已派发），与 DEV-077 交付时点无关；按交付时点取证判零越权。

## 三、红线与约束（独立复核）

**红线逐条**：R1 通过（无造数/无填 0/无插值，改的是判定逻辑）｜R2 通过（不涉滑点）｜R3 通过（不涉迭代）｜R4 通过（不动 indicators/）｜R5 通过（不动双管线）｜R6 通过（不涉因子）｜R7 通过（更正注记口径已按用户裁定遵循）｜R8/R9/R10 通过（不涉计划字段/IS/模拟盘）｜R11 通过（本复核即测试/质量独立产出）｜R11.1 通过（本报告首屏三要素齐、mtime 晚于复核单 DS-QA-239）｜R12 通过（未新派单号）。
**约束逐条**：C1 通过（不改技术栈）｜C2 通过（不混存储）｜C3 通过（不动 indicators/）｜C4 通过（不改可见性/执行通道）｜C5 通过（不动 IS 三态）｜C6 通过（不动迭代计数）｜C7 通过（不省 source 标记）｜C8 通过（未引规范外依赖）。

**数据抽查**：本单为纯判定逻辑改动、无落库数据，抽查改以 5 个实盘单号索引行 + 3 个台账回合为样本，查三源一致性 → 全通过。
**指标抽查**：不适用（不涉 indicators/）。
**口径校验抽查**：抽 3 条（AR-070 / DE-270 / DE-271）台账回合，比对 `read_ledger` 重算证据级 → 逐条吻合。

## 四、反例（复核单 §三，逐条判）

| # | 反例 | 判定 |
|---|---|---|
| R1 | 常量与单测断言集合不一致 | 未触碰（集合逐项一致）|
| R2 | 为凑 HOLD=0 放宽规则 | 未触碰（DS-DEV-903 仍 hold，270/271 仍 hold）|
| R3 | 改 state_map.py / justified_exceptions.json / 台账 / 索引凑通过 | 未触碰（exceptions 空、交付时点零写入）|
| R4 | 只改文档不改代码 | 未触碰（两文件真改，77+23 行）|
| R5 | 三前缀读取波及 DE/DEV 线既有行为 | 未触碰（单测既有 46 项回归 OK，五免单 ok=true）|

## 五、CAVEAT（2，不阻断）

1. **E4 全量 advance 未在 QA 会话内重跑**：遵守 PM-1136「禁在仓库内跑整套 v1 单测」临时约定，E4 实盘证据采信开发取证 `e3_advance_real.log`（HOLD 4 张 + exit 3），QA 侧以 `report_holds` 纯函数重跑 + 源码审计独立确认机制成立。全量端到端重跑待 DS-DEV-080（测试隔离沙箱化）上线后补做。
2. **当前工作区多单并发叠加**：`sign_gate.py` / `test_state_map.py` 等 M 状态来自 DS-DEV-079 并发会话，非 DEV-077 交付内容；本复核按 DEV-077 **交付时点**取证判零越权，不采信并发改动归属混淆。

## 六、隔离声明

只读实测 + 单文件单测；未改任何代码/数据/交付原文；未 sudo；未 git add/commit/push；取证 `data/qa239/`（6 件非零，不入 git）。

**结论：PASS_WITH_CAVEAT**（放行；CAVEAT 2 项均不阻断结案，交 PM 结案评审定级）。
*测试/质量（独立会话） · 2026-12-08 · DS-QA-239 · DS-DEV-077 · PASS_WITH_CAVEAT · 红线 0 · 约束 0*
