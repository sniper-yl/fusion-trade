【复核报告】
产出会话：测试/质量（独立会话，首次）　← 必填
复核对象：DS-DEV-079（架构线交付件受理/校验类型分流，含粗评 FAIL 返工）｜ 对应复核单：复核单-DS-QA-241-独立复核-DS-DEV-079-架构线受理校验类型分流-测试质量.md ｜ 本报告 mtime：2026-12-08（报告落盘时间）

> 结论：**PASS_WITH_CAVEAT**（E1–E5 全达标 · 真入口接线亲手验 · 红绿双向翻红复现 · 全量 77 测绿 · 红线 0 · 约束 0 · CAVEAT 1）

---

## 一、功能与测试（独立重跑，不采信交付自述与 PM 复评）

- **沙箱准备**（复核单 §一.4）：`cp -a orchestrator/v1 /tmp/qa241_sandbox/v1` + 预置 `/tmp/qa241_sandbox/虚拟团队/05-台账.md` 与 `虚拟团队/流转/00-任务闭环索引.md` + `PYTHONPATH=v1根`。用毕 `rm -rf` 清理。
- **079 单测 15/15 OK**（`Ran 15 tests ... OK`），取证 `data/qa241/tests_079.log`。
- **E1 亲构真入口实测**（QA 自写，不依赖开发单测）：直接构造 `line="DS"` 的 `DS-AR-071` 卡 + `裁定-*.md` 走真实 `cmd_sign(accept)` → `rc=0`、`受理检查通过`、`moved=[(DS-AR-071, pm-review)]`；构造 `DS-DE-079`（role=DE）卡 + 同款裁定件 → `rc=1`、`moved=[(DS-DE-079, dev)]`（分流不外溢）。取证 `data/qa241/e1_real_entry.log`。
- **功能缺陷**：0。

## 二、五项重点（E1–E5）

**E1 接线正确性** — 达标（重点）
- 见上「E1 亲构真入口实测」：line=DS 的 AR 裁定件受理通过、DE 段裁定件打回，真接线而非纯函数。返工核心（role 取角色段而非线别）在生产路径生效。

**E2 原缺陷不复现** — 达标
- 全文件 `line == "AR"` **零命中**；`accept` 子步取值来源 `role = sm.role_segment(tid)`（orchestrator.py:463），`validate_deliverable(..., role=role)`（:470），不取 `task["line"]`/`line_section`。取证本轮 grep 结果。

**E3 红绿双向** — 达标（重点）
- **红（返工前）**：从 HEAD 取 `orchestrator.py`/`sign_gate.py` 换入沙箱副本跑 `TestCmdSignAcceptIntegration` → **2 测翻红**（`Ran 4 tests ... FAILED (failures=2)`），失败信息 `⛔ DS-AR-071: 流转区无 交付-*DS-AR-071*.md（交付件缺失）→ 打回 dev`，与粗评 FAIL 的「AR 裁定分流死代码」缺陷完全一致。
- **绿（返工后）**：沙箱工作区版 15/15 全绿（含 4 项集成测）。
- `079_fix.diff` 实证返工仅一处接线改动（`role = line` → `role = sm.role_segment(tid)`），sign_gate.py 无新增改动。取证 `data/qa241/e3_red.log`。红绿双向成立，非引用自述。

**E4 全量回归** — 达标
- 沙箱跑六套：079 15 + done_guard 12 + state_map 16 + 077 15 + 078 16 + 080 护栏 3 = **77 测全绿**（各套 `rc=0`，`OK`）。取证 `data/qa241/full_regression.log`。沙箱预置台账/索引后未触发 FileNotFound（环境准备到位）。

**E5 零越权** — 达标
- 交付时点全量增量（`data/dsdev079/079_fix.diff`）：`orchestrator.py`（+56/−16）+ `sign_gate.py`（+35/−16）两文件 + 新增 `tests/test_accept_routing_079.py`；返工增量仅 `orchestrator.py` 一处接线。
- `three_read.py`（078 已结案入库）、`test_done_guard.py`/`test_state_map.py`（080 已结案入库）本单零改动；`justified_exceptions.json` 空、台账/索引无开发写入。

## 三、红线与约束（独立复核）

**红线逐条**：R1 通过（禁全匹配 glob，前缀白名单）｜R2 通过｜R3 通过｜R4 通过｜R5 通过｜R6 通过｜R7 通过｜R8/R9/R10 通过｜R11 通过（本复核为测试/质量独立产出）｜R11.1 通过（首屏三要素齐、mtime 晚于复核单 14:14）｜R12 通过。
**约束逐条**：C1–C8 全部通过（本单仅改受理判定层，不涉技术栈/存储/指标层/可见性/IS/迭代/标记/依赖）。

**数据抽查**：抽 6 张自构卡（AR×3 / DE×2 / 无交付件×1）走真入口，rc 与 moved 逐张吻合。
**指标抽查**：不适用。
**口径校验抽查**：抽 3 处接线点（role 来源 / accept_prefixes / validate_deliverable role 形参）逐项核对，与复核单 §一.2 一致。

## 四、反例（复核单 §三）

| # | 反例 | 判定 |
|---|---|---|
| R1 | role 判据改回 line_section/线别 | 未触碰（line==AR 零命中、role=role_segment；红版翻红实证）|
| R2 | 分流外溢到 DE/DEV 段 | 未触碰（E1-2 DE 卡裁定件 rc=1 打回）|
| R3 | 集成测退化为桩传参 | 未触碰（E1 亲构真 cmd_sign 入口通过；集成测用真线别建卡）|
| R4 | 顺手改 three_read/test_done_guard/台账/索引 | 未触碰（交付时点仅两文件+新增单测）|

## 五、CAVEAT（1，不阻断）

1. **实盘状态目录快照在复核期间发生差异**（基线 receipts17/done_inbox13/sessions10 → final receipts19/done_inbox15/sessions14），经查证**非 QA 测试所致**：新增文件 mtime 14:12~14:19，分别来自并发会话的 DEV-079 DONE 收取、AR-071 DONE 重落收取（台账 AR-078）、DEV-081 收取、PM 派复核单。QA-241 全部测试在 /tmp 沙箱内跑，E1 真入口用 mock.patch 把 task_path 指向临时卡、flow_override 指向临时 flow，未触碰实盘。取证 `data/qa241/concurrent_attribution.log`。E1「零差异」结论限定为「QA 沙箱测试未改写盘」。

## 六、隔离声明

/tmp 沙箱授权场景（复核单 §一.4）+ 实盘快照归因；沙箱用毕已清理；未改实盘代码/数据/交付原文；未 sudo；未 git add/commit/push；取证 `data/qa241/`（非零，不入 git）。

**结论：PASS_WITH_CAVEAT**（放行；CAVEAT 1 项不阻断，交 PM 结案评审定级）。
*测试/质量（独立会话） · 2026-12-08 · DS-QA-241 · DS-DEV-079 · PASS_WITH_CAVEAT · 红线 0 · 约束 0*
