# 复核单：DS-QA-241 · 独立复核 DS-DEV-079（架构线交付件受理/校验类型分流，含粗评 FAIL 返工）

> **委托方**：PM（系统线）　**承接**：测试/质量　**性质**：R11 独立复核（改受理判定层，05 §四 必派）
> **前置**：粗评 FAIL→返工→复评 PASS（`粗评-DS-DEV-079-架构线受理校验类型分流-PM.md` 复评段，PM-1150）
> **复核对象**：`交付-DS-DEV-079-架构线受理校验类型分流-开发.md`（含「⚠ 粗评 FAIL 修复记录」段）+ `orchestrator/v1/orchestrator.py`（accept_prefixes/find_deliverable/accept 子步）+ `sign_gate.py`（RULING_FIRST_LINES/validate_deliverable role= 形参）+ `tests/test_accept_routing_079.py`（15 测，含 TestCmdSignAcceptIntegration）+ 取证 `data/dsdev079/`

## 一、R11 五重点（独立重跑，不采信交付自述与 PM 复评）

1. **E1 接线正确性独立证**：亲自构造 line="DS" 的 AR 段任务卡 + `裁定-*.md` 交付件，走**真实 cmd_sign 入口**跑 accept——必须通过；再构造 DE 段卡 + 裁定件首行——必须拒（类型分流不外溢）
2. **E2 原缺陷不复现**：核 `line == "AR"` 全文件零命中；核 accept 子步取值来源是 `role_segment` 而非 `task["line"]`/`line_section`
3. **E3 红绿双向独立证**：自取返工前版本（git 历史或按 079_fix.diff 逆向还原）跑集成测，必须翻红且失败信息与接线缺陷一致；修复版全绿
4. **E4 全量回归**：沙箱跑全套（079 15 + done_guard 12 + state_map 16 + 077 15 + 078 16 + 080 护栏 3 = 77），沙箱准备需预置 `虚拟团队/05-台账.md`、`流转/00-任务闭环索引.md`（缺件报 FileNotFound 属环境非缺陷，见 QA-242 CAVEAT 同口径）
5. **E5 零越权独立核**：diff 面 = orchestrator.py accept 相关 + sign_gate.py 分流 + 079 单测 + 交付件；`three_read.py`（已结案入库）、`test_done_guard.py`/`test_state_map.py`（已结案入库）零改动；`justified_exceptions.json`/台账/索引无开发写入

## 二、返工背景（判读用）

首版粗评 FAIL 原因：cmd_sign 传线别（DS/SL）而判据比角色段（"AR"），恒假 → AR 裁定件受理死代码；首版 14 测因 `_run_accept` 硬编码 line="AR" 而全绿。返工按 PM 粗评件 §二 修法完成。复核时请重点验「测的是接线而非纯函数」是否真落实。

## 三、反例（≥3）

| # | 反例 | 期望 |
|---|---|---|
| R1 | role 判据改回 line_section/线别 | E1 的 AR 受理翻红 |
| R2 | 分流外溢到 DE/DEV 段（裁定首行免三必答） | E1 第二问翻红 |
| R3 | 集成测再退化为桩传参（不经真 cmd_sign） | E3/E1 核出，FAIL |
| R4 | 顺手改 three_read/test_done_guard/台账/索引凑通过 | 越权，FAIL |

## 四、交付要求

`复核报告-DS-QA-241-独立复核-DS-DEV-079-架构线受理校验类型分流-测试质量.md` 落 `虚拟团队/流转/`；台账回合按新格式「回合 QA-2xx · DS-QA-241 DS-DEV-079 …」；mtime 晚于本复核单；取证 `data/qa241/`（不入 git）。完成后由你的会话自落 `orchestrator/v1/sessions/qa/DONE_DS-DEV-079.md`（front-matter `task_id: DS-DEV-079 / stage: test / role: qa`）并交接回 PM。

*PM · 2026-12-08 · PM-1150 · 复核单 DS-QA-241（DS-DEV-079 R11 派单）*