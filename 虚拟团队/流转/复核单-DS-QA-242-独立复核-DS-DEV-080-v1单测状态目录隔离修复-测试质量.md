# 复核单：DS-QA-242 · 独立复核 DS-DEV-080（v1 单测状态目录隔离修复）

> **委托方**：PM（系统线）　**承接**：测试/质量　**性质**：R11 独立复核（P0：单测 tearDown rmtree 实盘状态目录，05 §四 必派）
> **前置**：PM 粗评 PASS（`粗评-DS-DEV-080-v1单测状态目录隔离修复-PM.md`，PM-1146）
> **复核对象**：`交付-DS-DEV-080-v1单测状态目录隔离修复-开发.md` + `orchestrator/v1/test_done_guard.py`（99 行改动）+ `test_state_map.py`（+14）+ `tests/test_080_isolation_guard.py`（3 测）+ 取证 `data/dsdev080/`

## 一、R11 五重点（独立重跑，不采信交付自述与 PM 粗评）

1. **E1 隔离有效性独立证**：在 /tmp 沙箱副本跑修复版全套（`tests/` discover + `test_done_guard` + `test_state_map`），跑前跑后对**实盘** `orchestrator/v1/{sessions,state/receipts,state/done_inbox}` 做文件数+md5 全量快照比对，必须零差异
2. **E2 负向复现独立证（J5 复跑）**：自取 HEAD 版 `test_done_guard.py` 在沙箱复现「跑完 receipts/done_inbox 被删」，再跑修复版同种子「全在且 md5 一致」——不许只引用交付件日志
3. **E3 断言不放松独立核**：既有 77 测逐一在册（12+18+16+15+16 口径），新增 3 护栏测具备双向性（去掉 monkeypatch/指向实盘即翻红——可自行改坏验证）
4. **E4 沙箱环境敏感性**：`test_state_map`/`test_three_read_*` 对仓库根路径推断敏感（沙箱缺 `虚拟团队/05-台账.md` 会 FileNotFound）——请确认失败模式是环境缺件而非代码缺陷，并在报告中写明沙箱准备步骤以便复跑
5. **E5 零越权独立核**：`git diff` 本单面仅 `test_done_guard.py`/`test_state_map.py`/新增单测；同工作区 `three_read.py`（DEV-077/078）、`sign_gate.py`+`orchestrator.py`（DEV-079，已打回返工中）在途——**勿因它们的存在判本单越界，也勿把它们的缺陷算进本单**

## 二、反例（≥3）

| # | 反例 | 期望 |
|---|---|---|
| R1 | 恢复实盘 rmtree（去掉 mkdtemp/monkeypatch） | 隔离护栏测翻红 |
| R2 | 为凑绿删改既有用例 | J4 口径核出测数缺口，FAIL |
| R3 | monkeypatch 漏一个路径（如 v1bridge.STATE） | E1 快照比对出现差异，FAIL |
| R4 | 顺手改 `sign_gate.py`/`orchestrator.py`/台账/索引 | 越权，FAIL |

## 三、交付要求

`复核报告-DS-QA-242-独立复核-DS-DEV-080-v1单测状态目录隔离修复-测试质量.md` 落 `虚拟团队/流转/`；首屏「产出会话：测试/质量」+ 复核对象 + 本复核单；mtime 晚于本复核单；取证 `data/qa242/`（不入 git）非零。完成后由你的会话自行落 `orchestrator/v1/sessions/qa/DONE_DS-DEV-080.md`（front-matter `task_id: DS-DEV-080 / stage: test / role: qa`）并交接回 PM。**注意与 DS-QA-240（复核 DS-DEV-078，DONE 为 `DONE_DS-DEV-078.md`）并行**：两单报告与 DONE 各自按 task_id 命名（本单 `DONE_DS-DEV-080.md`），front-matter 的 task_id 勿写错。

*PM · 2026-12-08 · PM-1146 · 复核单 DS-QA-242（DS-DEV-080 R11 派单）*