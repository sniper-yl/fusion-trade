# 复核报告：DS-QA-379 · R11 独立复核 DS-DEV-739 骨架并发缺陷治本 · 测试质量（attempt 3，打回重做）

> **单号** DS-QA-379（#772，系统线）｜**被复核** DS-DEV-739（#768，attempt 1）｜**基线** `master@953a4c45`｜**施工 worktree** `.worktrees/DS-DEV-739-R11`（R11 只读复核，未改代码）
> **本回合**：打回重做（PM-1791 6 项改正）｜claim attempt 39｜证据目录 `虚拟团队/流转/_evidence/DS-QA-379/`
> **说明**：票头「重复票」标注与 §十二 冲突；按 §十二「本票为打回重做，不得以 attempt 2 已 seal 为由退回」，本回合执行重做并重交。

## §一 复核结论

结论：PASS_WITH_CAVEAT

> 复核结论：DS-DEV-739 骨架并发缺陷治本（advance/move_task 互斥 + HOLD 合并）修复版通过 R1–R4 全部反例门槛与 G-4 指纹前置；全量 pytest（`FT_ZCODE_MODE=inline`）**3 failed / 791 passed / 3 skipped / 111 subtests**，3 失败均为基线既有 `test_g4_fingerprint_check` 环境（worktree 无真实流转域实物），非被复核代码缺陷。Caveat：`test_a5_three_stages_independent` 存在 /tmp 临时目录清理竞态 flaky（部分运行 1 次 teardown `Directory not empty` 错误，非断言失败、非代码缺陷；本次记录运行未触发）。

**三必答**：
- **数据口径声明**：R11 只读复核，无数据口径变更；本次重跑未导入/改动任何数据（worktree 与实盘 state 只读）。
- **指标来源声明**：本单不涉及指标来源；pytest 计数与复测结果均来自本会话实跑日志（`_evidence/DS-QA-379/E5_pytest_full.md` / `E6_pytest_full.txt`）。
- **未成交·未执行记录声明**：R11 不产交付代码；除本报告与 `_evidence/DS-QA-379/` 取证外，未执行任何未成交/未记录操作；worktree 代码与 4 项 G-4 实物零篡改（§四）。

## §三 验收复测（R1–R4 反例 + 全量 pytest）

### 三-A-1 反例复跑（worktree 修复版，`repro_DS-DEV-739.py`）

| 案 | 轮次 | 结果 | 产物 |
|---|---|---|---|
| r1 并发 advance+move_task | 3 | 3/3 `duplicate=false`，单卡 `pm-review/DS-DEV-931.json`，`mover_err=[]` | `E1_r1_fixed.md` |
| r2 HOLD 合并 | 1 | `kind=arch_escalation` 保留并追加原因（`原 kind 保留`），`mover_err=[]`，rc=3（HOLD 预期） | `E2_r2_hold_merge.md` |
| r3 move 后 advance | 3 | 单卡 `inbox/DS-DEV-931.json`，`hold_exists=false`，`three_read_ok=true`，rc=0 | `E3_r3_move_then_advance.md` |
| r4 正常 advance | 1 | `cards=[dev/DS-DEV-931.json]`，`hold_kind=null`（零 HOLD 误触），rc=0 | `E4_r4_normal_advance.md` |
| r5 重复卡去重 | 3 | `before=[dev,pm-review]` → `after=[pm-review]`，`archived=[DS-DEV-931_..._dup_dev.json]`（保留 pm-review、归档 1 张），随后 HOLD await_sign（rc=3 预期） | `E7_r5_duplicate_auto_dedupe.md` |

### 三-A-2 全量 pytest（`FT_ZCODE_MODE=inline`，worktree 修复版）

命令：`cd .worktrees/DS-DEV-739-R11 && FT_ZCODE_MODE=inline PYTHONPATH=$PWD/orchestrator/v1 ../../.venv/bin/python -m pytest orchestrator/v1/tests/ -q`

结果：**3 failed, 791 passed, 3 skipped, 111 subtests passed in 106.56s**（与 §三-A-2 及 PM-1789 粗评 `pytest_full.txt` 口径一致）。

3 失败均为基线既有 G-4 指纹环境（与 patch 无关，patch 仅触 `orchestrator/v1/orchestrator.py`）：
- `test_g4_fingerprint_check.py::test_dump_existing_tid` — 依赖真实流转域 `DS-DEV-721.1` 实物，worktree 无该实物 → rc=1
- `test_g4_fingerprint_check.py::test_verify_pass` — 依赖真实流转域中 md5 `5e3a7637cfba180684882d34c4cc3f67` 实物 → MISSING → rc=1
- `test_g4_fingerprint_check.py::test_verify_size_mismatch` — 同上 md5 实物缺失 → rc=1

8 failed / 786 passed 口径已纠正：`test_zcode_adapters` 4 条经 `FT_ZCODE_MODE=inline` 转绿；旧第 8 条系把 `test_verify_size_mismatch` 重复计数，本次不再出现。完整日志 `E6_pytest_full.txt`。

### 三-A-3 patch apply

`git apply --check` 对基线副本 `/tmp/dsdev739_baseline`（基线 `orchestrator.py` md5 `d3f98074400453eb8f4f6770008cd9f5`）rc=0，补丁仅涉及 `orchestrator/v1/orchestrator.py`（见 E6）。worktree 内 patch 已应用，故对 worktree 直接 `--check` 会报「已应用」，不作此用途。

### 三-A-4 复核结论（与 §一 一致）

PASS_WITH_CAVEAT：修复版功能与并发/HOLD/去重行为均通过 R1–R4；唯一失败为 3 条 G-4 指纹环境（非代码缺陷），另有 a5 清理竞态 flaky（非断言）。结论不因环境失败降级为 FAIL。

## §四 G-4 指纹前置与零篡改

4 项 G-4 基线实物本次复核前后均未改动（MD5/size/mtime 与基线一致）：

| 文件 | size | mtime | MD5 |
|---|---|---|---|
| `.worktrees/DS-DEV-739-R11/orchestrator/v1/orchestrator.py` | 83845 | 1798655121 | 4b987c9395a1e46509a86b0c24ce954d |
| `outbox/DS-DEV-739.1/交付-DS-DEV-739-骨架并发缺陷治本-开发.md` | 7876 | 1798649035 | 624af418a0e7673864dc482384b0b2c8 |
| `outbox/DS-DEV-739.1/patch-DS-DEV-739-骨架并发缺陷治本.patch` | 13677 | 1798648990 | 9a3c3e7d3c0d6c64d155a63396c25b52 |
| `粗评-DS-DEV-739-骨架并发缺陷治本-PM.md` | 2407 | 1798655036 | 86da5682bcfd5fadcb3daa35f27513f9 |

零篡改结论：worktree 代码与上述 4 实物均为基线原值；本回合仅新增 `_evidence/DS-QA-379/` 取证与本报告，未改代码/未改基线实物。

## §五 R1–R5 改正项落实

| 项 | 改正 |
|---|---|
| R1 结论字段 | §一 增行首 `结论：PASS_WITH_CAVEAT`，与 §三-A-4 一致 |
| R2 E5 全量口径 | 带 `FT_ZCODE_MODE=inline` 实跑全量，记录 3 failed / 791 passed / 3 skipped / 111 subtests；3 失败为 g4 环境；8 条重复计数已消 |
| R3 Evidence Matrix 数字 | E1–E7 七行 mtime/size/MD5 均为真实值（本表），产物路径均为存在文件；解释器行仅 `3.14.10`、命令 `.venv/bin/python -V` |
| R4 G-4 复核 | §四 复跑 4 实物 MD5/size/mtime 与基线一致，零篡改；patch 仅触 orchestrator.py |
| R5 文件名 | 本报告按 `复核报告-DS-QA-379-R11独立复核-DS-DEV-739-骨架并发缺陷治本-测试质量.md` 落盘 |

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | `.venv/bin/python -V` | 3.14.10 | 虚拟团队/流转/_evidence/DS-QA-379/interpreter.txt | 1798687143 | 7 | 45038e2095c6dfda2831a0faebcf4c87 |
| E1 | `repro_DS-DEV-739.py --case r1 --iterations 3` | 3/3 无 duplicate、单卡 pm-review | 虚拟团队/流转/_evidence/DS-QA-379/E1_r1_fixed.md | 1798687143 | 411 | bdbedcccc396235e9dd4d0ce69482e6d |
| E2 | `repro_DS-DEV-739.py --case r2` | arch_escalation 保留并追加原因、rc=3 | 虚拟团队/流转/_evidence/DS-QA-379/E2_r2_hold_merge.md | 1798687143 | 416 | 741fc554adc5dbf283cd66bbecfe5d35 |
| E3 | `repro_DS-DEV-739.py --case r3 --iterations 3` | 单卡 inbox、hold_exists=false、three_read_ok=true | 虚拟团队/流转/_evidence/DS-QA-379/E3_r3_move_then_advance.md | 1798687143 | 358 | 55dbf5066b1c944681b2f6b4ce2a08ba |
| E4 | `repro_DS-DEV-739.py --case r4` | 单卡 dev、hold_kind=null、rc=0 | 虚拟团队/流转/_evidence/DS-QA-379/E4_r4_normal_advance.md | 1798687143 | 328 | 764be274b0d4eb3c5af9f7671881ee15 |
| E5 | `FT_ZCODE_MODE=inline pytest orchestrator/v1/tests/ -q` | 3 failed / 791 passed / 3 skipped / 111 subtests | 虚拟团队/流转/_evidence/DS-QA-379/E5_pytest_full.md | 1798687144 | 1030 | ceae85b8a2b4a7b74088ec11a533c38b |
| E6 | `git apply --check patch-DS-DEV-739-....patch` | rc=0、仅 orchestrator.py | 虚拟团队/流转/_queue/outbox/DS-DEV-739.1/patch-DS-DEV-739-骨架并发缺陷治本.patch | 1798648990 | 13677 | 9a3c3e7d3c0d6c64d155a63396c25b52 |
| E7 | `repro_DS-DEV-739.py --case r5 --iterations 3` | 保留 pm-review 归档 1 张重复卡、随后 HOLD | 虚拟团队/流转/_evidence/DS-QA-379/E7_r5_duplicate_auto_dedupe.md | 1798687143 | 522 | 196e3ba5f441f56d3625727365130486 |