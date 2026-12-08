# 复核单：DS-QA-243 · 独立复核 DS-DEV-081（v1 骨架 hold 文件类型陈旧修复）

> **委托方**：PM（系统线）　**承接**：测试/质量　**性质**：R11 独立复核（改骨架 hold 写入判定辅助，05 §四 口径必派）
> **前置**：PM 粗评 PASS（`粗评-DS-DEV-081-v1骨架hold文件类型陈旧修复-PM.md`，PM-1155）
> **复核对象**：`交付-DS-DEV-081-v1骨架hold文件类型陈旧修复-开发.md` + `orchestrator/v1/orchestrator.py`（`_hold_kind` + write_hold 幂等分支，+15/−1）+ `tests/test_hold_refresh_081.py`（7 测）+ 取证 `data/dsdev081/`

## 一、R11 五重点（独立重跑，不采信交付自述与 PM 粗评）

1. **E1 异型刷新独立证**：自构场景让同一任务先后以不同 kind 落 hold（如 drift → await_done），实跑后核 `state/hold/<ID>.md` 头部类型与 `_resolved/` 留档（沙箱内做，勿触实盘）
2. **E2 同型幂等独立证**：同 kind 连续多轮（≥5），mtime 不变、`_resolved/` 零新增——幂等初衷（不逐轮刷档）必须保留
3. **E3 判定层零回归独立核**：advance 的 HOLD 判定、退出码、三读前置门零变化；全套单测（含 081 新 7 测）沙箱全绿；`resolve_hold`/非幂等路径语义不变
4. **E4 红绿双向独立证**：自取 HEAD 版（修复前）跑 E1 场景必须复现陈旧残留（翻红）；修复版全绿
5. **E5 零越权独立核**：diff 面仅 orchestrator.py hold 相关 + 新增单测；**注意同文件在途**：`accept_prefixes`/accept 子步段属 DS-DEV-079（返工后待 QA-241 复核）——勿因它们的存在判本单越界，也勿把 079 的缺陷算进本单；台账/索引/justified_exceptions 零开发写入

## 二、反例（≥3）

| # | 反例 | 期望 |
|---|---|---|
| R1 | 异型也 return None（回到修复前） | E1/E4 翻红 |
| R2 | 同型也重写（幂等被破坏） | E2 翻红 |
| R3 | 顺手改 resolve_hold/判定层/退出码 | E3/E5 翻红 |
| R4 | 把 079 在途改动算进本单 | 判读错误，报告须区分 |

## 三、交付要求

`复核报告-DS-QA-243-独立复核-DS-DEV-081-v1骨架hold文件类型陈旧修复-测试质量.md` 落 `虚拟团队/流转/`；台账回合新格式「回合 QA-2xx · DS-QA-243 DS-DEV-081 …」；mtime 晚于本复核单；取证 `data/qa243/`（不入 git）。完成后由你的会话自落 `orchestrator/v1/sessions/qa/DONE_DS-DEV-081.md`（front-matter `task_id: DS-DEV-081 / stage: test / role: qa`）并交接回 PM。沙箱准备同前（预置 `虚拟团队/05-台账.md` 等权威件；DS-DEV-080 已入库，仓库内跑测现已允许，但为守 exit code 对照仍以沙箱为准）。

*PM · 2026-12-08 · PM-1155 · 复核单 DS-QA-243（DS-DEV-081 R11 派单）*