# 复核单：DS-QA-240 · 独立复核 DS-DEV-078（最高级取回合主语归属修复）

> **委托方**：PM（系统线）　**承接**：测试/质量　**性质**：R11 独立复核（改判定层算法，05 §四 必派）
> **前置**：PM 粗评 PASS（`粗评-DS-DEV-078-最高级取回合主语归属修复-PM.md`，PM-1139）；受理检查见台账 PM-1138
> **复核对象**：`交付-DS-DEV-078-最高级取回合主语归属修复-开发.md` + `orchestrator/v1/three_read.py`（+153/−11）+ `orchestrator/v1/tests/test_three_read_078.py`（16 测）+ `tests/fixtures/dsdev078/` + 取证 `data/dsdev078/`

## 一、R11 五重点（独立重跑，不采信交付自述与 PM 粗评）

1. **E1 主语归属判据独立核**：`subject_level` / `_split_clauses` / `_SUBJECT_BRACKETS` / `_round_id` 逐项复算 —— 括号内他单不为主语、子句内多主语共享该结论、行内未提本单不判；用自造夹具双向验证（改判据即应翻红）
2. **E2 三单取样独立复算**：DS-DE-270 → 4（QA-202）、DS-DE-271 → 4（QA-203）、DS-AR-070 → 5（PM-1101）；并核 `peak_level` 与 `evidence_level` 分离是否**只**影响判定用值、不丢审计可见性（270 的 peak 仍 5）
3. **E3 免 R11 与 HOLD 行为不回归**：五单（DS-DE-278/DS-DEV-059/060/DS-DE-267/269）`r11_exempt=True` 且 evidence=5；`test_three_read_077` 15 测 + `test_state_map`/`test_sign_gate` 全绿
4. **E4 不凑绿灯独立证**：在索引未回退前提下，DS-DE-270/271 `check()` 必须 `ok=False`（index_regress）——若发现任何为通过而放宽的判据（如把 4 当 5 采信、忽略索引差），判 FAIL
5. **E5 零越权独立核**：`git diff` 本单面仅 `three_read.py` + 新增单测/夹具；`justified_exceptions.json` 仍空数组、`state_map.py`/台账/索引无开发写入（开发署名=0、开发新增台账回合=0）

## 二、重点抽验（PM 转交，非结论）

- **并行改动归单**：同工作区另有 `sign_gate.py`(+31，DS-DEV-079 Path A)、`test_done_guard.py`/`test_state_map.py`/`tests/test_080_isolation_guard.py`（DS-DEV-080）在途未交付 —— 请按各自派单面分别判，**勿因它们的存在判本单越界**，也勿把它们的缺陷算进本单
- **测试执行安全**：跑本单复核时**不要在仓库内运行 `test_done_guard.py` 或整套 v1 单测**（该用例 tearDown 会 rmtree 实盘 `sessions/`、`state/receipts/`、`state/done_inbox/`，已造成过损失，修复单 DS-DEV-080 在途）；需跑请复制 `orchestrator/v1` 到 /tmp 沙箱
- **回执凭据**：`state/receipts/DONE_DS-DEV-078.md` 已归档在案（本单 receipt 未受上述删除事件影响）

## 三、反例（≥3）

| # | 反例 | 期望 |
|---|---|---|
| R1 | 270 取样回落到 PM-998（5 级主语是 267） | FAIL |
| R2 | 为让 270/271 变绿而采信索引级或放宽差值 | FAIL |
| R3 | 改 `state_map.py`/`justified_exceptions.json`/台账/索引凑通过 | FAIL |
| R4 | 破坏 DS-DEV-077 ② 能力（后续单顺带提及拉低本单最高级） | FAIL |
| R5 | 只改文档不改代码 / 单测无双向断言（改坏判据不翻红） | FAIL |

## 四、交付要求

`复核报告-DS-QA-240-独立复核-DS-DEV-078-最高级取回合主语归属修复-测试质量.md` 落 `虚拟团队/流转/`；首屏「产出会话：测试/质量」+ 复核对象 + 本复核单；mtime 晚于本复核单；取证 `data/qa240/`（不入 git）非零。完成后由你的会话自行落 `orchestrator/v1/sessions/qa/DONE_DS-DEV-078.md`（front-matter `task_id: DS-DEV-078` / `stage: test` / `role: qa`）并交接回 PM。与在途的 DS-QA-239（复核 DS-DEV-077，DONE 文件名为 `DONE_DS-DEV-077.md`）互不冲突，两单请分别交件。

*PM · 2026-12-08 · PM-1139 · 复核单 DS-QA-240（DS-DEV-078 R11 派单）*
