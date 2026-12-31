# 粗评：DS-DEV-739 · 骨架并发缺陷治本（advance/move_task 互斥 + HOLD 合并）· attempt 1

> **单号** DS-DEV-739（#768，系统线）｜**粗评回合** PM-1789（2026-12-31）｜**角色** PM（系统线）
> **复核对象**：outbox `DS-DEV-739.1`（交付件 `交付-DS-DEV-739-骨架并发缺陷治本-开发.md`、patch `patch-DS-DEV-739-骨架并发缺陷治本.patch`、DONE、evidence E1–E8）
> **粗评结论**：**PASS（转 R11）**

## 一、受理检查（已过，`sign accept --round PM-1789`）

交付件首行/必答校验通过；`patch` 仅含 `orchestrator/v1/orchestrator.py`（+170/−4），对当前 HEAD `git apply --check` rc=0。

## 二、PM 亲跑复核（不采信自述）

| 项 | 命令 | 结果 |
|---|---|---|
| 1 | `git apply --check`（隔离 worktree `.worktrees/PM-1789-739-verify` @`953a4c45` + patch） | rc=0，仅 `orchestrator/v1/orchestrator.py` 改动 |
| 2 | 隔离 worktree 复跑 `repro_DS-DEV-739.py --case r1 --iterations 3` | 3/3 `duplicate=false`（与 E1 一致） |
| 3 | 隔离 worktree 复跑 `repro_DS-DEV-739.py --case r2` | `kind=arch_escalation` 保留、原原因保留、追加原因写入（与 E3 一致） |
| 4 | 隔离 worktree 复跑 `repro_DS-DEV-739.py --case r3` | `hold_exists=false`、三源一致（与 E4 一致） |
| 5 | 隔离 worktree 复跑 `repro_DS-DEV-739.py --case r4` | 正常 advance 无重复卡（与 E6 一致） |
| 6 | 隔离 worktree `pytest test_drift_hold_zombie_DSDEV331 + test_hold_cleanup_347 + test_hold_refresh_081 + test_pending + test_done_stage_352 + test_accept_routing_079` | **54 passed** |
| 7 | 隔离 worktree 全量 `pytest orchestrator/v1/tests/` | 3 failed（均为基线既有 `test_g4_fingerprint_check` 用例：`test_dump_existing_tid`/`test_verify_pass`/`test_verify_size_mismatch`，与 E5 基线记录一致），其余通过；**无新增回归** |

## 三、粗评意见

- 交付范围与派单一致：只动 `orchestrator/v1/orchestrator.py`；三件套（advance/move_task 互斥、原位写回防护 + 重复卡检测、HOLD 合并保留原 kind）均有独立复现证据（E1–E8）。
- 修复后 vs 基线对照成立：基线 r1 复现 `duplicate=true`（E2），修复后 `duplicate=false`（E1）。
- 未发现越权改动（`data/`、`纲领/`、台账/索引未触碰）。

**结论：粗评 PASS，转 R11（派测试质量独立复核）。**
