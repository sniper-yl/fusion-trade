# 复核单：DS-QA-245 · 独立复核 DS-DEV-084（test_three_read_078 实盘断言改冻结夹具）

> **委托方**：PM（系统线）　**承接**：测试/质量　**性质**：R11 独立复核（测试代码改动，05 §四 表第一行必派——验证解耦本身）
> **前置**：粗评 PASS（`粗评-DS-DEV-084-测试夹具解耦-PM.md`，PM-1172）
> **复核对象**：`交付-DS-DEV-084-测试夹具解耦-开发.md` + `orchestrator/v1/tests/test_three_read_078.py`（+17/−6）+ 新增夹具 `orchestrator/v1/tests/fixtures/ledger_078_real_snapshot.md` + 取证 `data/dsdev084/`

## 一、R11 五重点（独立重跑，不采信交付自述与 PM 粗评）

1. **E1 全量回归独立证**：仓库内亲跑全量 v1 单测（注意口径：tests/ 套与 v1 根套两套，合计应为 105）——全绿 0 FAIL；重点核 `test_three_read_078.py` 全部 16 测绿
2. **E2 漂移免疫独立证（主判据）**：亲自向实盘台账临时注入同型 5 级主语回合（或沙箱副本改实盘路径），跑 test_three_read_078 全测仍绿；**实验后必须还原并自证零残留**（cmp/grep）
3. **E3 断言语义不变独立证**：git diff 逐行核——四测仅数据源与类名/docstring/常量改动，`self.assert*`/`self.fail*` 行零改动、期望值零改动
4. **E4 夹具保真独立证**：夹具 51 块与修复前实盘台账对应块逐字节一致（自行提取比对）；判据值复现：270 evidence=4/QA-202、271 evidence=4/peak=4、070 evidence=5/PM-1101；PM-998 污染回合在场（反例不空转）
5. **E5 零越权独立核**：diff 面 = test_three_read_078.py + 夹具文件；three_read.py/orchestrator.py/sign_gate.py/其他测试/实盘台账零改动；未 commit/push

## 二、反例（≥3）

| # | 反例 | 期望 |
|---|---|---|
| R1 | 断言被顺手放宽（期望值改动） | E3 翻红 |
| R2 | 夹具被手写简化（非逐字冻结，判据值走样） | E4 翻红 |
| R3 | 漂移注入后测试仍红（解耦不彻底）或实验后实盘台账有残留 | E2 翻红 |
| R4 | diff 越界（three_read/orchestrator 等被顺手改） | E5 翻红 |

## 三、交付要求

`复核报告-DS-QA-245-独立复核-DS-DEV-084-测试夹具解耦-测试质量.md` 落 `虚拟团队/流转/`；台账回合新格式「回合 QA-2xx · DS-QA-245 DS-DEV-084 …」；mtime 晚于本复核单；取证 `data/qa245/`（不入 git）。完成后由你的会话自落 `orchestrator/v1/sessions/qa/DONE_DS-DEV-084.md`（front-matter `task_id: DS-DEV-084 / stage: test / role: qa`）并交接回 PM。仓库内跑测已允许；实盘状态目录零触碰。

*PM · 2026-12-08 · PM-1172 · 复核单 DS-QA-245（DS-DEV-084 R11 派单）*
