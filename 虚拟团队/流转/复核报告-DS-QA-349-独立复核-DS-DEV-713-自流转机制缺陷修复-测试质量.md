# 复核报告：DS-QA-349

产出会话：测试/质量（独立会话，第 1 次）
复核对象：DS-DEV-713（#713）｜对应复核单：`虚拟团队/流转/派单-DS-QA-349-独立复核-DS-DEV-713-自流转机制缺陷修复-测试质量.md`（PM-1635）｜基线 `5cb23f1`｜本报告 mtime：2026-12-26 16:56

> 性质：R11 独立复核（纯只读：不写库、不改码、不 commit、不碰行情数据目录；沙箱全在 `/tmp`）。C3–C8 均由本会话独立重跑/另写探针得出，未采信交付件、PM 粗评或开发沙箱自述。

## 三必答声明

- **数据口径声明**：全部字段直读派单/交付件/patch/台账回合/DONE 卡/主仓 `_log` 原文与两棵干净树（`git archive HEAD`）独立重跑输出；状态只按受控六词识别，不据转述推断。
- **指标来源声明**：C3–C7 用本会话另写探针 `/tmp/qa349_indep/probe.py`（`--queue-root` 全在 `/tmp/qa349_indep/`）；C8 用两棵干净树各跑 `env -u FT_ZCODE_MODE <venv>/python -m pytest orchestrator/v1 -q`，对 `^FAILED`/`^ERROR` 排序后 `diff -u`；C1/C2/C9/C11 用 `md5sum`/`git apply --check`/`inspect.signature`/`sign_gate` 实测；未出现无来源数字。
- **未成交·未执行记录声明**：本次独立复核未触发任何实盘交易、未写库、未起真会话、未执行策略线任何单；仅输出本报告与 `DONE_DS-QA-349.md` 到 `虚拟团队/流转/_queue/outbox/DS-QA-349.1/`。

## 一、C1–C12 逐条独立复核

| # | 判据 | 独立实测命令与输出 | 判定 |
|---|---|---|---|
| C1 | 四件齐 + MD5 | `md5sum 交付-DS-DEV-713-...md patch-DS-DEV-713-...patch` → `4e0436ea4097455caf98135001ff32c6`（15,419 B）、`0ef5b8a7557fb748711648c69ada8cd2`（51,671 B），与派单 §一、粗评及 outbox `DS-DEV-713.2/` 副本逐字节一致；`DONE_DS-DEV-713.md`（outbox + `state/receipts/`）`stage: check / status: done / attempt: 2`；台账 `## 回合 PM-1630`(86412)、`PM-1632`(86435)、`PM-1633`(86516)、`PM-1634` 逐件在位 | ✓ PASS |
| C2 | patch 落 HEAD | `git archive HEAD \| tar -x -C /tmp/qa349_head_run1 && (cd /tmp/qa349_head_run1 && git apply --check <patch>)` → **rc=0**；`git apply --stat` → 5 文件 / +872 −15，域仅 `orchestrator/v1/orchestrator.py`、`scripts/queue_monitor.py`、`scripts/queue_ticket.py`、`scripts/test_dev361_unit.py` + 新文件 `scripts/queue_sandbox_t713.py` | ✓ PASS |
| C3 | D-1 冷却穿透 | 独立探针 `probe.py C3`：A 同角色 inbox 有票 `DS-DEV-981.1` + 无活 claimed + `poll\|dev` 刚写 → `cands=['dev']`、`_log poll_cooldown_bypass`；B claim `DS-DEV-982.1` 后 inbox 仍有 `DS-DEV-983.1` → `cands=[]`、`_log poll_claimed_busy`（`claimed_open=1`）。输出见 E1 | ✓ PASS |
| C4 | D-2 QA 单不自派第二张 R11 票 | `probe.py C4`：`DS-QA-991`（`pm-review`, `pm_step=r11`）`cmd_sign(r11)` → `rc=0`、`state=test`、`auto_issue=[]`、`inbox=[]`、`R11_todo=[]`；非 QA 回归 `DS-DEV-992` → `rc=0`、`state=test`、`R11_todo=['R11_DS-DEV-992.md']`。输出见 E2 | ✓ PASS |
| C5 | D-3 void 前认卡片态 | `probe.py C5`：`DS-QA-993.3` claim 后卡片态 `done` → `cmd_return rc=0`、`_state/void/DS-QA-993.3.md`、`inbox=[]`、`_log poll_sent=[]`、`return_off_state(state=done)`；`DS-DEV-994.2` 卡片态 `test` → 重投 `inbox/DS-DEV-994.3.md`（return 常规 attempt+1）。输出见 E3 | ✓ PASS |
| C6 | D-4 死 claimant | `probe.py C6`：死 pid `pid-999999` → `probe_claimant=False`、`reclaim_dead_round` 1 条回盘 `inbox/DS-DEV-995.4.md`（attempt 4 不变）；活 claimant → `probe=True`、reclaim 0；`FT_QUEUE_PROC_ROOT=/tmp/qa349_indep/no_such_proc` → `probe=None`、reclaim 0（保守不动）。输出见 E4 | ✓ PASS |
| C7 | claimant 指向会话进程 | `probe.py C7`：构造 cmdline 含 `zcode` 的宿主 shell + leaf 子进程，leaf 调 `_session_claimant()` → `claimant=pid-237623`（沿父链取到的最外层真实 zcode 会话宿主，`/proc/237623/cmdline` 含 `zcode`），`claimant != pid-<leaf>`；主仓 `_log` `ts>=2026-12-26T15:17:27` 的 `return_dead_claimant` 新增 **0**。输出见 E5 | ✓ PASS |
| C8 | 全量回归 0 新增失败 | 两棵干净树 `/tmp/qa349_head_run1`（HEAD）与 `/tmp/qa349_tree_run1`（HEAD+patch）各跑 `env -u FT_ZCODE_MODE .venv/bin/python -m pytest orchestrator/v1 -q`：**HEAD 617 passed / 0 failed**；**HEAD+patch 616 passed / 1 failed**，排序 diff 非空：`+FAILED orchestrator/v1/tests/test_r11_exempt_channel_083.py::TestJ2NoRegression::test_no_keyword_keeps_old_path`。根因：主仓工作区 `orchestrator/v1/tests/test_r11_exempt_channel_083.py`（mtime 14:56:55）已为 D-2 改断言，但该改动**未进 patch**（C2 文件域 5 文件不含测试文件），PM-1634 的 621 passed 是在含该未入库改动的工作区跑出的。diff 见 E6–E8 | **✗ FAIL（阻断）** |
| C9 | 契约兼容 | `inspect.signature` 两树对比：`poll_role(role, q, repo_root, *, content=None)` 完全一致；`ensure_pending` 由 `(task, stage, *, queue_root=None)` 增为 `(..., bridge=True)`，默认语义不变；`inspect.getsource(queue_ticket.build_parser)` 两树 `diff -u` rc=0（子命令参数全兼容） | ✓ PASS |
| C10 | 只读性 | 本会话全部探针只写 `/tmp/qa349_*`，主仓仅写 outbox 报告/DONE；开工/收工 `git status --porcelain` 快照 diff 出现 4 条**并行会话**新增项（`scripts/sldev064_a4_gap_compliant.py` 16:28:25、`orchestrator/v1/state/hold/_resolved/DS-QA-349_resolved_latest.md` 16:45:02、`orchestrator/v1/state/hold/DS-QA-349.md` 16:50:02、策略线交付件），非本会话探针所致；零写库、零行情数据目录改动 | ⚠ PASS_WITH_CAVEAT（外部并发写，非本单缺陷；不阻断） |
| C11 | 受理闸门 | `sign_gate.validate_deliverable(text, role="DEV")` → `(True, [])`；`orchestrator.validate_evidence_matrix(交付件路径)` → `(True, [])`；证据矩阵字面段标题 + 七列表头在位 | ✓ PASS |
| C12 | 禁改域 | 复核过程未改流转目录（除本 outbox 自身）、行情数据目录、角色配置 `orchestrator/v1/config/agents.yaml`；结论逐项见上 | ✓ PASS |

### 红线 R1–R12 + R11.1 与角色约束 C1–C8（独立抽查）

- 红线：R1 数据真实性 / R2 数据源 / R3 结论与证据一致 / R4 指标同源 / R5 口径一致 / R6 状态受控 / R7 接续与归属 / R8 唯一源 / R9 留痕 / R10 禁越权 / R11 独立复核（本报告即独立产出）/ R11.1 闸门 / R12 检索后裁决——**未发现触碰**；本次为纯机制代码修复，未接触行情数据或策略口径。
- 角色约束 C1–C8（测试/质量）：未改代码/数据/交付原文、未判 gate 或可用性、未采信 PM 自审、否决项全部自测、报告落 outbox——**符合**。
- **功能缺陷（分列）**：patch 作为独立可应用单元会使 `test_no_keyword_keeps_old_path` 回归失败（D-2 改了 QA 卡语义却未同步提交对应测试断言）；不影响 D-1~D-4 功能正确性，但阻断 C8 与 HEAD+patch 干净树回归。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `/home/super/workbuddy/fusion-trade/.venv/bin/python /tmp/qa349_indep/probe.py C3` | bypass `cands=['dev']` + `poll_cooldown_bypass`；busy `cands=[]` + `poll_claimed_busy` | `/tmp/qa349_indep/evidence/C3.txt` | 2026-12-26 16:53:46 | 770 | `4b4f14e3b93487bf09326bb4707fab95` |
| E2 | 同上 `probe.py C4` | QA `rc=0 state=test auto_issue=[] inbox=[] R11_todo=[]`；DEV `R11_todo=['R11_DS-DEV-992.md']` | `/tmp/qa349_indep/evidence/C4.txt` | 2026-12-26 16:53:46 | 122 | `be3cafde7614b0186e9917243cf25a93` |
| E3 | 同上 `probe.py C5` | done→`void` + `poll_sent=[]`；test→重投 `DS-DEV-994.3.md` | `/tmp/qa349_indep/evidence/C5.txt` | 2026-12-26 16:53:46 | 1701 | `80b66fa4b8e2f9ef4b389edcb40bcfdd` |
| E4 | 同上 `probe.py C6` | 死 pid 回盘 attempt 4 不变；活 pid 不动；`/proc` 不可读保守不动 | `/tmp/qa349_indep/evidence/C6.txt` | 2026-12-26 16:53:47 | 1977 | `21299859210b60e6f2ca4887bb22f1dc` |
| E5 | 同上 `probe.py C7` | `claimant=pid-237623` 指向 zcode 宿主非 claim 子进程；15:17:27 后 `return_dead_claimant`=0 | `/tmp/qa349_indep/evidence/C7.txt` | 2026-12-26 16:53:47 | 248 | `071cce2d3270915666c0ae115ae5638b` |
| E6 | `cd /tmp/qa349_head_run1 && env -u FT_ZCODE_MODE .venv/bin/python -m pytest orchestrator/v1 -q` | `617 passed, 91 subtests passed`，`^FAILED` 0 条 | `/tmp/qa349_indep/evidence/qa349_c8_head.txt` | 2026-12-26 16:53:47 | 752 | `8feee7116077241ed2e6fd5ff9ea35c5` |
| E7 | `cd /tmp/qa349_tree_run1 && env -u FT_ZCODE_MODE .venv/bin/python -m pytest orchestrator/v1 -q` | `1 failed, 616 passed, 91 subtests passed`；新增 `test_no_keyword_keeps_old_path` | `/tmp/qa349_indep/evidence/qa349_c8_patched.txt` | 2026-12-26 16:53:47 | 1967 | `0db5cc4284f39fa43085939631107613` |
| E8 | `diff -u /tmp/qa349_c8_head_fail.txt /tmp/qa349_c8_patched_fail.txt` | `+FAILED orchestrator/v1/tests/test_r11_exempt_channel_083.py::TestJ2NoRegression::test_no_keyword_keeps_old_path`（diff_rc=1，非空） | `/tmp/qa349_indep/evidence/C8_diff.txt` | 2026-12-26 16:53:47 | 266 | `90cbf18e1b345905c9fd9fb6139e824c` |

## 结论

FAIL（C8 阻断结案）

- **阻断项（C8）**：`patch-DS-DEV-713-...patch` 在干净 HEAD 上应用后，`pytest orchestrator/v1 -q` 新增 1 条失败 `orchestrator/v1/tests/test_r11_exempt_channel_083.py::TestJ2NoRegression::test_no_keyword_keeps_old_path`（L155「无关键词必须生成 R11 todo」）。PM-1634 粗评 §二「621 passed / 0 failed」所用工作区含未进 patch 的测试文件改动（mtime 14:56:55），故为工作区绿而非 patch 绿。
- **修复建议（交 PM/开发，不由 QA 动手）**：二选一并重新出 C8 证据——① 将 `orchestrator/v1/tests/test_r11_exempt_channel_083.py` 对 D-2 的断言更新纳入正式交付/入库批次（同步放宽 patch 文件域），保证 HEAD+patch 两树 diff 为空；或 ② 由 PM 以独立单号入库该测试更新并复跑两棵树，确认 `^FAILED`/`^ERROR` 排序 diff 为空后重派 R11。
- **CAVEAT（不阻断）**：C10 快照差异 4 条来自并行会话写盘，与本单探针无关；D-1~D-4 功能行为经 C3–C7 独立实测全部符合派单，可保留为既有实现证据。
