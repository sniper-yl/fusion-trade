# 交付：DS-DEV-739 · 骨架并发缺陷治本（advance/move_task 互斥 + HOLD 合并）· 开发（attempt 1）

> **单号**：DS-DEV-739（#768，系统线）｜**基线** `master@953a4c45`｜**施工 worktree** `.worktrees/DS-DEV-739`（独立 worktree，未提交 git、未写台账/索引）
> **本回合**：第 1 次交付（领票 attempt 1）
> **产出会话声明**：本交付由开发角色按 `虚拟团队/流转/派单-DS-DEV-739-骨架并发缺陷治本-开发.md` 独立施工；全部结论基于本 worktree 实跑与机出指纹，未代写 PM / 测试质量产出；交付 patch 只改 `orchestrator/v1/orchestrator.py`，未越界改 `data/`、`scripts/`、`纲领/`、`config/`、`queue_ticket.py`/`queue_monitor.py`；不实现 SL-455（DS-DEV-740），不派 QA、不判 gate、不签放行、不执行结案评审；开发只交付，不自行提交业务代码（§十 结案人=PM）。
> **三必答**：
> - **数据口径声明**：无（本单为骨架状态机并发修复，无数据口径变更）。
> - **指标来源声明**：无（本单不涉及指标来源）。
> - **未成交·未执行记录声明**：无（本单不产生成交/未执行记录）。

## §一 交付范围（与派单 §一/§四 对照）

只动 `orchestrator/v1/orchestrator.py`，实现三件套：

1. **advance / move_task 互斥**（根因一）：新增 `_tasks_lock()`（`fcntl.flock`，锁文件 `V1_ROOT/state/.tasks.lock`，同线程可重入、跨进程互斥），`cmd_advance` 整轮持锁、`move_task` 全段持锁——并行会话/定时 cron 的 `advance` 与 `sign`/`move_task` 不再交错。
2. **原位写回防护 + 重复卡检测/自动去重**（根因一的兜底与「竞态窗口已触发」场景）：
   - `save_task(..., in_place=True)` 仅在卡片仍在该态目录时写回；卡片已被迁到别态 → 记 `in_place_missing_skip` 并跳过（绝不写回旧目录）。
   - `dedupe_duplicate_cards()` 在 `advance` 每轮开头运行：同单号多态并存时保留 history 最完整的一张（条数 → 末条 at → 末条 to 匹配目录），其余归档 `tasks/archive/{tid}_{ts()}_dup_{态}.json` 并记 `dup_card_archived` 事件。
3. **write_hold HOLD 合并**（根因二）：新增 `_hold_severity()`——advance 自产类型（`_HOLD_AUTO_KINDS`）按 50 级，人工/裁定/未知类型（如 `arch_escalation`）按 100 级保护。`write_hold` 遇到既有更高严重级 HOLD 时不降级覆盖、不归档旧件，只在原卡追加未出现过的新原因（记 `hold_merge` 事件）；`advance` 路径对受保护 HOLD 不自动解除（`resolve_hold(..., skip_protected=True)`）、不自动迁卡（索引对齐/受理通过迁移均跳过），只合并原因，保留「停在该态」语义。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `PYTHONPATH=.worktrees/DS-DEV-739/orchestrator/v1 .venv/bin/python evidence/repro_DS-DEV-739.py --case r1 --iterations 3` | R1 并发复现（修复后）：3/3 迭代无重复卡，卡片唯一 | evidence/E1_r1_fixed.md | 1798648923 | 1038 | 95733323b9a25428356c6afa8bf2473f |
| E2 | `PYTHONPATH=<baseline 953a4c45>/orchestrator/v1 .venv/bin/python evidence/repro_DS-DEV-739.py --case r1 --iterations 3` | R1 基线对照：3/3 迭代 duplicate=true（dev 旧卡 + pm-review 新卡并存）——缺陷复现 | evidence/E2_r1_baseline.md | 1798648923 | 1117 | b5834fe0f6b84b9c44c51f9acf9dcd74 |
| E3 | `PYTHONPATH=.worktrees/DS-DEV-739/orchestrator/v1 .venv/bin/python evidence/repro_DS-DEV-739.py --case r2` | R2 修复后：kind 保持 `arch_escalation`、原原因保留、追加原因已写入 | evidence/E3_r2_hold_merge.md | 1798648923 | 1198 | de186653bbe50646d0efe8db6d6e7850 |
| E4 | `PYTHONPATH=.worktrees/DS-DEV-739/orchestrator/v1 .venv/bin/python evidence/repro_DS-DEV-739.py --case r3` | R3：move 后立即重跑 `advance --only` → rc=0、无 HOLD、三读一致、卡片唯一 | evidence/E4_r3_move_then_advance.md | 1798648923 | 400 | 6ed9469b7adc670cf0f424aef277af61 |
| E5 | `PYTHONPATH=orchestrator/v1 FT_ZCODE_MODE=inline .venv/bin/python -m pytest orchestrator/v1/tests/ -q` | C3 零回归：修复后与基线同为「3 failed / 791 passed / 3 skipped」；3 个失败为基线既有 `test_g4_fingerprint_check` 三例（G-4 取件指纹校验样例），非本单回归 | evidence/E5_pytest.md | 1798648990 | 2053 | d7d1a8030ca7d5f0faf0c1685591309b |
| E6 | `PYTHONPATH=<orchestrator/v1> .venv/bin/python evidence/repro_DS-DEV-739.py --case r4`（基线/修复后各一次） | R4 正常 advance（dev 无 DONE → 投 PENDING）：rc/cards/hold_kind 基线与修复后完全一致 | evidence/E6_r4_normal_advance.md | 1798648924 | 749 | 0b0f75f529967cab11703e711e01c193 |
| E7 | `PYTHONPATH=.worktrees/DS-DEV-739/orchestrator/v1 .venv/bin/python evidence/repro_DS-DEV-739.py --case r5` | R5 竞态窗口已触发场景：双卡并存 → advance 检测并归档其一，保留 pm-review（history 最全），终态单卡 | evidence/E7_duplicate_auto_dedupe.md | 1798648924 | 849 | a0e6805ebe55aa7628e313f251ff6632 |
| E8 | `PYTHONPATH=<baseline 953a4c45>/orchestrator/v1 .venv/bin/python evidence/repro_DS-DEV-739.py --case r2` | R2 基线对照：`arch_escalation` 被降级为 `await_sign`、原原因丢失——缺陷同源表现复现 | evidence/E8_r2_baseline.md | 1798648923 | 950 | 87a0d8bced8c40117bca9d02161ec89f |

## §三 交付件清单（机出指纹）

| 件 | 路径 | mtime | size | MD5 |
|---|---|---|---|---|
| 修改后源文件 | `orchestrator/v1/orchestrator.py`（worktree） | 见 E5 记录 | 83845 | 4b987c9395a1e46509a86b0c24ce954d |
| 基线源文件 | `orchestrator/v1/orchestrator.py`（953a4c45） | — | 76139 | d3f98074400453eb8f4f6770008cd9f5 |
| 补丁 | `patch-DS-DEV-739-骨架并发缺陷治本.patch` | 1798648990 | 13677 | 9a3c3e7d3c0d6c64d155a63396c25b52 |
| 复现脚本 | `evidence/repro_DS-DEV-739.py` | 1798648923 | 10181 | 见文件 |

补丁校验：`git apply --check` 在 clean HEAD（该文件与基线 md5 一致：`d3f98074…`）上 **APPLY_CHECK_OK**；补丁仅含 `orchestrator/v1/orchestrator.py` 一个文件（170 insertions / 4 deletions），默认上下文 diff。

## §四 结论与边界说明

- **C1 达成**：`advance` 与 `move_task` 互斥（整轮持锁）+ 原位写回防护 + 每轮重复卡检测/自动去重——E1/E2（修复后无重复卡、基线复现）、E7（已触发窗口自动去重）。
- **C2 达成**：`write_hold` HOLD 合并——更高严重级（人工/裁定，如 `arch_escalation`）不被降级覆盖，原因追加、原 kind 保留——E3（修复后）/E8（基线降级复现）；`advance` 路径不自动解除、不自动迁卡受保护 HOLD。
- **C3 达成**：全量回归与基线一致（3 failed / 791 passed / 3 skipped，3 failed 均为基线既有 `test_g4_fingerprint_check` 三例）——E5。
- **C4 达成**：本交付件 = 交付说明 + Evidence Matrix（七列）+ 完整补丁 + 复现脚本；交付件同时落 `虚拟团队/流转/` 根。
- **R4 达成**：正常 advance 行为不变——E6。
- **说明**：锁文件 `orchestrator/v1/state/.tasks.lock` 为运行时文件（不入库），随沙箱 V1_ROOT 重定向；`advance` 整轮持锁期间并发 `move_task` 阻塞等待（跨进程，flock），无死锁（同线程重入计数）。锁文件会以未跟踪文件出现在 git status，未改 `.gitignore`（越界）。
- **已知提示（非本单问题，开工自检项）**：`虚拟团队/纲领/VERSION.md` 登记的 `05-公共条款.md` 指纹 `4c4d098e…` 与文件实际 sha256 `a07ecfc7…` 不一致（PM-1783 `feca5f1d` 加 §十三后未同步登记，纲领变更属 PM 权责）；已按 AGENTS.md 第〇节第 8 步报告用户与 PM。
