```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["虚拟团队/流转/_queue/outbox/DS-DEV-739.1", "虚拟团队/流转/_evidence/PM-1789-739-粗评", "虚拟团队/流转/粗评-DS-DEV-739-骨架并发缺陷治本-PM.md", ".worktrees/DS-DEV-739-R11"]
  parallel_ok: true
```

# 派单：DS-QA-379 · R11 独立复核 DS-DEV-739（#768）骨架并发缺陷治本（advance/move_task 互斥 + HOLD 合并）· 测试质量

> **单号** DS-QA-379｜**索引** #772｜**派单回合** PM-1789（2026-12-31）
> **承接角色**：测试质量（R11 独立复核，只读）｜**优先级** P1｜**model_tier**：`standard`
> **被复核单**：DS-DEV-739（#768，系统线）· attempt 1 交付（outbox `DS-DEV-739.1`；PM 受理+粗评 PASS PM-1789，`粗评-DS-DEV-739-骨架并发缺陷治本-PM.md`）
> **来源**：派单 `派单-DS-DEV-739-骨架并发缺陷治本-开发.md` §三 验收标准 C1–C4 + 反例门槛 R1–R4

## §零 前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 被复核单状态 | 索引 #768 + `orchestrator.py show` | PM 受理通过 + 粗评 PASS（PM-1789）→ 已 r11 派发 → test（等 QA 报告） | PM 2026-12-31 |
| 施工基线 | `git log -1 953a4c45` | `953a4c45`（PM-1780） | PM 2026-12-31 |
| 独立 worktree 状态 | `git -C .worktrees/DS-DEV-739-R11 status --short` | patch 已应用（`orchestrator/v1/orchestrator.py` M）；md5 见 §二 | PM 2026-12-31 |
| 解释器 | `.venv/bin/python -c 'import sys;print(sys.version.split()[0])'` | `3.14.10` | PM 2026-12-31 |

## §一 复核范围与判据

对 `_queue/outbox/DS-DEV-739.1/`（交付件/patch/DONE/evidence E1–E8 + repro 9 件）与 worktree `.worktrees/DS-DEV-739-R11`（基线 `953a4c45` + patch 应用后）独立重跑，**不采信开发/PM 自述**：

1. **C1**（advance/move_task 互斥）：并发迁卡不再产生同单号重复卡；任一时刻 `tasks/*/<tid>.json` 唯一；复现 r1（3 迭代）`duplicate=false`。
2. **C2**（HOLD 合并）：已有更严重类型（如 `arch_escalation`）时 `advance` 重算不降级覆盖；追加原因/保留原 `kind`（r2）。
3. **C3**（零回归）：`orchestrator/v1/tests/` 全量通过（含既有骨架单测）；与基线对照无新增回归。
4. **C4**（形式件齐全）：交付件 = 交付说明 + 证据矩阵七列 + 完整 patch + 回执。
5. **R1–R4**：零越界（仅 `orchestrator/v1/orchestrator.py`）、不碰 `data/`、不改 `纲领/`/台账/索引。

## §二 取件指纹（G-4，逐件实核）

| 路径 | size | md5 |
|---|---|---|
| `.worktrees/DS-DEV-739-R11/orchestrator/v1/orchestrator.py` | 83845 | `4b987c9395a1e46509a86b0c24ce954d` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-739.1/交付-DS-DEV-739-骨架并发缺陷治本-开发.md` | 7876 | `624af418a0e7673864dc482384b0b2c8` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-739.1/patch-DS-DEV-739-骨架并发缺陷治本.patch` | 13677 | `9a3c3e7d3c0d6c64d155a63396c25b52` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-739.1/DONE_DS-DEV-739.md` | 255 | `aa2ce8aba5f320f836ce8c0492479b6a` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-739.1/evidence/E1_r1_fixed.md` | 1038 | `95733323b9a25428356c6afa8bf2473f` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-739.1/evidence/E2_r1_baseline.md` | 1117 | `b5834fe0f6b84b9c44c51f9acf9dcd74` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-739.1/evidence/E3_r2_hold_merge.md` | 1198 | `de186653bbe50646d0efe8db6d6e7850` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-739.1/evidence/E4_r3_move_then_advance.md` | 400 | `6ed9469b7adc670cf0f424aef277af61` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-739.1/evidence/E5_pytest.md` | 2053 | `d7d1a8030ca7d5f0faf0c1685591309b` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-739.1/evidence/E6_r4_normal_advance.md` | 749 | `0b0f75f529967cab11703e711e01c193` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-739.1/evidence/E7_duplicate_auto_dedupe.md` | 849 | `a0e6805ebe55aa7628e313f251ff6632` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-739.1/evidence/E8_r2_baseline.md` | 950 | `87a0d8bced8c40117bca9d02161ec89f` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-739.1/evidence/repro_DS-DEV-739.py` | 10181 | `44b65a1ad72b46d6f402f059a9c689a5` |
| `虚拟团队/流转/粗评-DS-DEV-739-骨架并发缺陷治本-PM.md` | 2407 | `86da5682bcfd5fadcb3daa35f27513f9` |

## §三-A 正向门槛（须全部 PASS）

1. C1–C4 逐条独立复现（命令 + 输出 + rc=0）。
2. 独立 worktree 全量 `pytest orchestrator/v1/tests/`：3 failed（基线既有 `test_g4_fingerprint_check` 用例）+ 791 passed + 3 skipped + 111 subtests，与 E5 基线一致（无新增回归）。
3. G-4 取件指纹逐件实核一致。
4. 报告含 `## 结论`、`## Evidence Matrix`（七列表头）、三必答声明、解释器行。

## §三-B 反例门槛（须给出 ≥3 条）

1. 反例 1：并发 r1 仍产生重复卡（`duplicate=true`）→ FAIL。
2. 反例 2：已有 `arch_escalation` HOLD 被降级为 `drift`/`await_sign`、原原因丢失 → FAIL。
3. 反例 3：move 后立即 `advance --only <tid>` 出现三源不一致或重复卡 → FAIL。
4. 反例 4：改动触及授权外文件（`data/`、`纲领/`、台账/索引）→ FAIL。

## §五 执行约束

- 🐍 Python 一律 `.venv/bin/python`；禁裸 `python3`/`python`；禁升系统 Python。
- 证据文件须含实际运行输出（命令 + 输出 + rc），`rc` 非 0 的证据无效。
- 只读复核，不改源码；发现问题写报告。
- 报告须含 `## 结论`、`## Evidence Matrix`（七列表头）、三必答声明、解释器行。

## §六 交付物与取证

- `虚拟团队/流转/复核报告-DS-QA-379-R11独立复核-DS-DEV-739-骨架并发缺陷治本-测试质量.md`
- `DONE_DS-QA-379.md`（`stage: check`、`status: done`）落 `_queue/outbox/DS-QA-379.1/`
- 证据目录 `虚拟团队/流转/_evidence/DS-QA-379/`

## §七 零越权边界

只读复核；不写台账/索引/流水；不碰 `data/`；不改 `纲领/`；不修改被复核单源码；worktree 用完不删（PM 结案时清）。

## §八 后续流程

交付 → PM 受理检查 → 结案评审（`sign close`）→ 结案。

## §九 依据

`虚拟团队/流转/派单-DS-DEV-739-骨架并发缺陷治本-开发.md`（PM-1782）、`虚拟团队/流转/粗评-DS-DEV-739-骨架并发缺陷治本-PM.md`（PM-1789）、`虚拟团队/纲领/05-公共条款.md` §四/§十二/§十三。

## §十 Git 结案提交锁定

| 字段 | 值 |
|---|---|
| 归属线 | 系统线（PM 入库） |
| 预取编号 | PM-1791 |
| 交付物边界 | 复核报告 + DONE + 证据目录（不进 `data/`） |
| 提交人 | PM（结案时） |

## §十一 派单三步 + 出票

① 派单件已落盘；② 索引 #772 状态列改「已派发」；③ `orchestrator.py create --index-row 772 --task-id DS-QA-379 --role QA --title "R11 独立复核 DS-DEV-739 骨架并发缺陷治本"`；出票：`queue_ticket.py issue --tid DS-QA-379 --stage check --priority P1 --pointer 虚拟团队/流转/派单-DS-QA-379-R11独立复核-DS-DEV-739-骨架并发缺陷治本-测试质量.md --role qa --attempt 1 --by PM --title "R11 独立复核 DS-DEV-739 骨架并发缺陷治本"`。

*PM · 2026-12-31 · PM-1789*

## §十二 返工说明（PM-1793，2026-12-31；受理闸门打回后补）

**票号与状态**：attempt 2 报告已 seal（`_queue/outbox/DS-QA-379.2/`），但 PM 受理检查（`sign accept`）**不过**，卡 `orchestrator/v1/tasks/dev/DS-QA-379.json` 已回 `dev`，索引 #772「执行中」。当前活票 `_queue/inbox/DS-QA-379.9.md`。**本票为打回重做，不得以「attempt 2 已 seal」为由退回**；重做后按 §六 重交报告 + DONE 落 `_queue/outbox/DS-QA-379.<n>/`。

**必须改正项（逐项照做，缺一不过）**：

| 项 | 现状（attempt 2 报告） | 要求 |
|---|---|---|
| R1 结论字段 | 只有 `## §一 复核结论` + 段内加粗 `**PASS_WITH_CAVEAT**`，闸门 `conclusion_value` 不识别 → 受理报「QA 复核报告缺「结论」」 | 报告须含行首 `结论：PASS_WITH_CAVEAT` 一行（或 `## 结论` 段），与 §三-A-4 一致 |
| R2 E5 全量口径 | 报告写 8 failed / 786 passed / 3 skipped，并把 4 条 `test_zcode_adapters` 失败归为「环境前置差异」 | 带 `FT_ZCODE_MODE=inline` 跑全量 `orchestrator/v1/tests/`，期望 **3 failed / 791 passed / 3 skipped / 111 subtests**（与 §三-A-2 及 PM 亲跑 `虚拟团队/流转/_evidence/PM-1789-739-粗评/pytest_full.txt` 一致）；3 failed 均为基线既有 `test_g4_fingerprint_check`（`test_dump_existing_tid`/`test_verify_pass`/`test_verify_size_mismatch`）。8 failed 中的第 8 条系把 `test_verify_size_mismatch` 重复计数，不得再出现 |
| R3 Evidence Matrix 数字 | E1–E7 七行 mtime/size/MD5 全为占位 `1735689600 / 100 / aecda56793bb67b58e0766ad02d7144e`，与实物不符（属 `05-公共条款` §十二 红线「证据与实物不符」，PM 不得代改） | 逐行填实物实测值：`stat -c '%Y %s' <file>` + `md5sum <file>`；产物路径写实际存在的文件 |
| R4 粗评陈述 | 报告称「PM 粗评（PM-1789）未报告此失败」 | 与事实不符：`粗评-DS-DEV-739-骨架并发缺陷治本-PM.md` §二 第 21 行已明列 3 项 `test_g4_fingerprint_check` 基线失败；删除该陈述 |
| R5 文件名 | `复核报告-DS-QA-379-R11独立复核-DS-DEV-739-测试质量.md`（缺「骨架并发缺陷治本」） | 按 §六 用 `复核报告-DS-QA-379-R11独立复核-DS-DEV-739-骨架并发缺陷治本-测试质量.md` |

**其余要求不变**：R1–R4 反例复跑（`.worktrees/DS-DEV-739-R11`，只读）、`git apply --check` rc=0、三必答声明、解释器行、证据目录 `_evidence/DS-QA-379/`。结论按实际复核结果给（若实质仍为 PASS_WITH_CAVEAT，保持）。

*PM · 2026-12-31 · PM-1793*
