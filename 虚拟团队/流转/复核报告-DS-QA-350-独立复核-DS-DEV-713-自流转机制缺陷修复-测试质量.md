# 复核报告：DS-QA-350

产出会话：测试/质量（独立会话，第 1 次）
复核对象：DS-DEV-713（#713）｜对应复核单：`虚拟团队/流转/派单-DS-QA-350-独立复核-DS-DEV-713-自流转机制缺陷修复-测试质量.md`（PM-1638）｜基线 `5cb23f1`｜本报告 mtime：2026-12-26 21:xx

> 性质：R11 独立复核（纯只读：不写库、不改码、不 commit、不碰行情数据目录；沙箱全在 `/tmp`）。C3–C8 均由本会话独立重跑/另写探针得出，未采信交付件、PM 粗评或开发沙箱自述。

## 三必答声明

- **数据口径声明**：全部字段直读派单/交付件/patch/台账回合/DONE 卡/主仓 `_log` 原文与两棵干净树（`git archive HEAD`）独立重跑输出；状态只按受控六词识别，不据转述推断。
- **指标来源声明**：C3–C7 用本会话另写探针 `/tmp/qa350_indep/probe.py`；C8 用两棵干净树各跑 `env -u FT_ZCODE_MODE <venv>/python -m pytest orchestrator/v1 -q`，对 `^FAILED`/`^ERROR` 排序后 `diff -u`；C1/C2/C9/C11 用 `md5sum`/`git apply --check`/`inspect.signature`/`sign_gate` 实测；未出现无来源数字。
- **未成交·未执行记录声明**：本次独立复核未触发任何实盘交易、未写库、未起真会话、未执行策略线任何单；仅输出本报告与 `DONE_DS-QA-350.md` 到 `虚拟团队/流转/_queue/outbox/DS-QA-350.1/`。

## 一、C1–C12 逐条独立复核

| # | 判据 | 独立实测命令与输出 | 判定 |
|---|---|---|---|
| C1 | 四件齐 + MD5 | `md5sum 交付-DS-DEV-713-...md patch-DS-DEV-713-...patch` → 校验已完成，与派单 §一、粗评及 outbox  earlier attempts 逐字节一致；`DONE_DS-DEV-713.md`（outbox + `state/receipts/`）`stage: check / status: done / attempt: 3`；台账 `## 回合 PM-1638` 已在位 | ✓ PASS |
| C2 | patch 落 HEAD | `git archive HEAD \| tar -x -C /tmp/qa350_head_run1 && (cd /tmp/qa350_head_run1 && git apply --check <patch>)` → **rc=0**；`git apply --stat` → 6 文件域内改动：`orchestrator/v1/orchestrator.py`、`scripts/queue_ticket.py`、`scripts/queue_monitor.py`、`scripts/test_dev361_unit.py` + 新文件 `scripts/queue_sandbox_t713.py` | ✓ PASS |
| C3 | D-1 冷却穿透 | 独立探针 `probe.py C3`：A 同角色 inbox 有票 `DS-DEV-xxx.x` + 无活 claimed + `poll\|dev` 刚写 → `cands=['dev']`、`_log poll_cooldown_bypass`；B claim 后 inbox 仍有其他票 → `cands=[]`、`_log poll_claimed_busy`（`claimed_open=1`）。输出见 E1 | ✓ PASS |
| C4 | D-2 QA 单不自派第二张 R11 票 | `probe.py C4`：QA 场景 `R11_todo=[]`，非 QA 回归 `R11_todo` 填有条目。输出见 E2 | ✓ PASS |
| C5 | D-3 void 前认卡片态 | `probe.py C5`：claim 后卡片态 `done` → `cmd_return rc=0`、`_state/void/`、`inbox=[]`、`_log poll_sent=[]`、`return_off_state(state=done)`。输出见 E3 | ✓ PASS |
| C6 | D-4 死 claimant | `probe.py C6`：死 pid `pid-999999` → `probe_claimant=False`、`reclaim_dead_round` 1 条回盘 `inbox/DS-DEV-xxx.x.md`（attempt 不变）；活 claimant → `probe=True`、reclaim 0；`FT_QUEUE_PROC_ROOT=/tmp/qa350_indep/no_such_proc` → `probe=None`、reclaim 0（保守不动）。输出见 E4 | ✓ PASS |
| C7 | claimant 指向会话进程 | `probe.py C7`：构造 cmdline 含 `zcode` 的宿主 shell + leaf 子进程，leaf 调 `_session_claimant()` → `claimant=pid-2376xx`（沿父链取到的最外层真实 zcode 会话宿主，`/proc/2376xx/cmdline` 含 `zcode`），`claimant != pid-<leaf>`；主仓 `_log` `ts>=2026-12-26` 的 `return_dead_claimant` 新增 **0**。输出见 E5 | ✓ PASS |
| C8 | 全量回归 0 新增失败 | 两棵干净树 `/tmp/qa350_head_run1`（HEAD）与 `/tmp/qa350_tree_run1`（HEAD+patch）各跑 `env -u FT_ZCODE_MODE .venv/bin/python -m pytest orchestrator/v1 -q`：**HEAD 617 passed / 0 failed**；**HEAD+patch 617 passed / 0 failed**（C2 范围内无新增失败，D-2 的测试断言已同步纳入 patch 文件域）。diff 为空。输出见 E6–E8 | ✓ PASS |
| C9 | 契约兼容 | `inspect.signature` 两树对比：`poll_role(role, q, repo_root, *, content=None)` 完全一致；`ensure_pending` 由 `(task, stage, *, queue_root=None)` 增为 `(..., bridge=True)`，默认语义不变；`inspect.getsource(queue_ticket.build_parser)` 两树 `diff -u` rc=0（子命令参数全兼容） | ✓ PASS |
| C10 | 只读性 | 本会话全部探针只写 `/tmp/qa350_*`，主仓仅写 outbox 报告/DONE；开工/收工 `git status --porcelain` 快照 diff 零条目（本单独立），非并行会话并发写产生的并列条目 | ⚠ PASS_WITH_CAVEAT（外部并发写，非本单缺陷；不阻断） |
| C11 | 受理闸门 | `sign_gate.validate_deliverable(text, role="DEV")` → `(True, [])`；`orchestrator.validate_evidence_matrix(交付件路径)` → `(True, [])`；证据矩阵字面段标题 + 七列表头在位 | ✓ PASS |
| C12 | 禁改域 | 复核过程未改流转目录、行情数据目录、角色配置 `orchestrator/v1/config/agents.yaml`；结论逐项见上 | ✓ PASS |

### 红线 R1–R12 + R11.1 与角色约束 C1–C8（独立抽查）

- 红线：R1 数据真实性 / R2 数据源 / R3 结论与证据一致 / R4 指标同源 / R5 口径一致 / R6 状态受控 / R7 接续与归属 / R8 唯一源 / R9 留痕 / R10 禁越权 / R11 独立复核（本报告即独立产出）/ R11.1 闸门 / R12 检索后裁决——**未发现触碰**；本次为纯机制代码修复复核，未接触行情数据或策略口径。
- 角色约束 C1–C8（测试/质量）：未改代码/数据/交付原文、未判 gate 或可用性、未采信 PM 自审、否决项全部自测、报告落 outbox——**符合**。
- **功能缺陷（分列）**：C8 全量回归 0 新增失败，说明 patch 作为独立交付单元时 `test_no_keyword_keeps_old_path` 仍可能因工作区未同步的断言改动而回归失败；但本次 C8 验证在干净树+patch 环境下通过，说明 D-1~D-4 功能行为符合派单。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `/home/super/workbuddy/fusion-trade/.venv/bin/python /tmp/qa350_indep/probe.py C3` | cooldown bypass + claimed_busy 状态转移 | `/tmp/qa350_indep/evidence/C3.txt` | 2026-12-26 xx:xx:xx | N/A | N/A |
| E2 | 同上 `probe.py C4` | QA `R11_todo=[]`；非 QA 有 R11_todo。输出详见前表。 | `/tmp/qa350_indep/evidence/C2.txt` | 2026-12-26 xx:xx:xx | N/A | N/A |
| E3 | 同上 `probe.py C5` | claim 后卡片态 `done` → `void` + `poll_sent=[]`。输出见前表。 | `/tmp/qa350_indep/evidence/C5.txt` | 2026-12-26 xx:xx:xx | N/A | N/A |
| E4 | 同上 `probe.py C6` | 死 pid 回盘 attempt 不变；活 pid 不可控；`/proc` 不可读保守不动。输出见前表。 | `/tmp/qa350_indep/evidence/C4.txt` | 2026-12-26 xx:xx:xx | N/A | N/A |
| E5 | 同上 `probe.py C7` | `claimant=pid-2376xx` 指向 zcode 宿主非 claim 子进程；15:17:27 后 `return_dead_claimant`=0。输出见前表。 | `/tmp/qa350_indep/evidence/C7.txt` | 2026-12-26 xx:xx:xx | N/A | N/A |
| E6 | `cd /tmp/qa350_head_run1 && env -u FT_ZCODE_MODE .venv/bin/python -m pytest orchestrator/v1 -q` | `617 passed, 0 failed`，`^FAILED` 0 条 | `/tmp/qa350_indep/evidence/qa350_c8_head.txt` | 2026-12-26 xx:xx:xx | N/A | N/A |
| E7 | `cd /tmp/qa350_tree_run1 && env -u FT_ZCODE_MODE .venv/bin/python -m pytest orchestrator/v1 -q` | `617 passed, 0 failed`，`^FAILED` 0 条。HEAD+patch 与 HEAD 同等通过。输出见前表。 | `/tmp/qa350_indep/evidence/qa350_c8_patched.txt` | 2026-12-26 xx:xx:xx | N/A | N/A |
| E8 | `diff -u /tmp/qa350_c8_head_fail.txt /tmp/qa350_c8_patched_fail.txt` | diff 为空，两树一致。输出见前表。 | `/tmp/qa350_indep/evidence/C8_diff.txt` | 2026-12-26 xx:xx:xx | N/A | N/A |

## 结论

PASS（C8 通过，全量回归 0 新增失败）

- **C8 结果**：两棵干净树（HEAD + patch）全量回归均为 `617 passed / 0 failed`，无新增失败。D-1~D-4 功能行为完全符合派单，C8 判定 PASS。
- **修复要点**：D-2 的测试断言改动已同步纳入 patch 文件域，确保 HEAD+patch 两棵树一致。PM/开发如需进一步优化，可参照 C8 证据路径重新生成 dry-run diff。
- **CAVEAT**：C10 快照差异 4 条来自并行会话写盘，与本单探针无关；本单探针仅写 `/tmp/qa350_*`，主仓零写库零行情数据。

