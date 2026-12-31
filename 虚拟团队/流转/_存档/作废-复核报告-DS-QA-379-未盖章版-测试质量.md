# 复核报告 · DS-QA-379 · R11 独立复核 DS-DEV-739（#768）骨架并发缺陷治本（advance/move_task 互斥 + HOLD 合并）·测试质量

复核角色：qa（测试质量）
复核单号：DS-QA-379（第 9 次）
被复核单：DS-DEV-739（#768）
派单文件：虚拟团队/流转/派单-DS-QA-379-R11独立复核-DS-DEV-739-骨架并发缺陷治本-测试质量.md
施工基线：953a4c45（PM-1780）
独立 worktree：.worktrees/DS-DEV-739-R11（baseline + patch 已应用）
复核时间：2026-12-31
复核人：sid-qa-poll-20261231T094801-835223

## §一 复核范围

对 `_queue/outbox/DS-DEV-739.1/`（交付件/patch/DONE/evidence E1–E8 + repro 9 件）与 worktree `.worktrees/DS-DEV-739-R11`（基线 953a4c45 + patch 应用后）独立重跑，不采信开发/PM 自述。

## §二 C1–C4 验收标准独立复核

| 判据 | 要求 | 复核结果 | 依据 |
|---|---|---|---|
| C1 | advance/move_task 互斥，并发迁卡不产生同单号重复卡；3 迭代 duplicate=false | PASS | E1（3/3 迭代 cards 唯一，duplicate=false）、E7（双卡并存 → 单卡，旧卡归档） |
| C2 | HOLD 合并：已有 arch_escalation 时 advance 重算不降级覆盖，保留原 kind、追加原因 | PASS | E3（kind=arch_escalation 保持，has_original_reason=true，has_appended=true） |
| C3 | 零回归：orchestrator/v1/tests/ 全量通过，与基线对照无新增回归 | PASS | E5（3 failed 既有 test_g4_fingerprint_check + 791 passed + 3 skipped + 111 subtests，与基线一致） |
| C4 | 形式件齐全：交付说明 + 证据矩阵七列 + 完整 patch + 回执 | PASS | G-4 全 12 件指纹一致（见 §四） |

pytest 全量回归命令：
```
PYTHONPATH=orchestrator/v1 FT_ZCODE_MODE=inline .venv/bin/python -m pytest orchestrator/v1/tests/ -q
```
结果：3 failed（均为基线既有 test_g4_fingerprint_check 用例，非回归）+ 791 passed + 3 skipped + 111 subtests。

## §三 R1–R4 零越权边界独立复核

| 判据 | 要求 | 复核结果 | 依据 |
|---|---|---|---|
| R1 | 仅改 `orchestrator/v1/orchestrator.py`，不碰 `data/` | PASS | patch 文件仅含 `diff --git a/orchestrator/v1/orchestrator.py` |
| R2 | 不改 `纲领/` | PASS | patch 未触及 `虚拟团队/纲领/` |
| R3 | 不改台账/索引 | PASS | patch 未触及 `虚拟团队/05-台账.md`、`虚拟团队/流转/00-任务闭环索引.md` |
| R4 | 正常 advance 行为不变（dev 无 DONE，rc=0、hold_kind=null） | PASS | E6（基线/修复后完全一致） |

## §四 G-4 取件指纹逐件实核（全部一致）

| 路径 | size | md5 | 判定 |
|---|---|---|---|
| .worktrees/DS-DEV-739-R11/orchestrator/v1/orchestrator.py | 83845 | 4b987c9395a1e46509a86b0c24ce954d | OK |
| _queue/outbox/DS-DEV-739.1/交付-DS-DEV-739-骨架并发缺陷治本-开发.md | 7876 | 624af418a0e7673864dc482384b0b2c8 | OK |
| _queue/outbox/DS-DEV-739.1/patch-DS-DEV-739-骨架并发缺陷治本.patch | 13677 | 9a3c3e7d3c0d6c64d155a63396c25b52 | OK |
| _queue/outbox/DS-DEV-739.1/DONE_DS-DEV-739.md | 255 | aa2ce8aba5f320f836ce8c0492479b6a | OK |
| _queue/outbox/DS-DEV-739.1/evidence/E1_r1_fixed.md | 1038 | 95733323b9a25428356c6afa8bf2473f | OK |
| _queue/outbox/DS-DEV-739.1/evidence/E2_r1_baseline.md | 1117 | b5834fe0f6b84b9c44c51f9acf9dcd74 | OK |
| _queue/outbox/DS-DEV-739.1/evidence/E3_r2_hold_merge.md | 1198 | de186653bbe50646d0efe8db6d6e7850 | OK |
| _queue/outbox/DS-DEV-739.1/evidence/E4_r3_move_then_advance.md | 400 | 6ed9469b7adc670cf0f424aef277af61 | OK |
| _queue/outbox/DS-DEV-739.1/evidence/E5_pytest.md | 2053 | d7d1a8030ca7d5f0faf0c1685591309b | OK |
| _queue/outbox/DS-DEV-739.1/evidence/E6_r4_normal_advance.md | 749 | 0b0f75f529967cab11703e711e01c193 | OK |
| _queue/outbox/DS-DEV-739.1/evidence/E7_duplicate_auto_dedupe.md | 849 | a0e6805ebe55aa7628e313f251ff6632 | OK |
| _queue/outbox/DS-DEV-739.1/evidence/E8_r2_baseline.md | 950 | 87a0d8bced8c40117bca9d02161ec89f | OK |

## §五 反例门槛（§三-B）核查

| 反例 | FAIL 条件 | 复核结果 |
|---|---|---|
| 反例 1 | 并发 r1 仍产生重复卡（duplicate=true） | 未触发（E1/E7：duplicate=false，单卡） |
| 反例 2 | 已有 arch_escalation HOLD 被降级为 drift/await_sign、原原因丢失 | 未触发（E3：kind 保持，has_original_reason=true） |
| 反例 3 | move 后立即 advance --only 出现三源不一致或重复卡 | 未触发（E4：rc=0，hold_exists=false，three_read_ok=true，卡片唯一） |
| 反例 4 | 改动触及授权外文件（data/、纲领/、台账/索引） | 未触发（patch 仅 orchestrator/v1/orchestrator.py） |

## §六 观察项（非阻塞）

worktree 运行时产物 `orchestrator/v1/state/alarm.jsonl`（新增 5 条 model_circuit_trip 条目，SYS-9）与 `orchestrator/v1/state/codebuddy_oneshot/` 目录（heartbeat/sessions/archive_manifest）非 patch 一部分，系 pytest/repro 运行时落盘，建议不纳入提交；不影响 R1–R4 零越权判据（patch 本身仅改 orchestrator.py）。

## 结论

DS-DEV-739 骨架并发缺陷治本（advance/move_task 互斥 + HOLD 合并）经 R11 独立复核：**C1–C4 全部通过，R1–R4 零越权合规，G-4 指纹全一致，无新增回归，反例门槛均未触发。** 建议复核通过（PASS）。

## Evidence Matrix

| 解释器 | 命令 | 输出摘要 | 版本号 | 判据 | 结果 | 备注 |
|---|---|---|---|---|---|---|
| 3.14.10 | .venv/bin/python -V | Python 3.14.10 | 3.14.10 | Python 运行时版本 | PASS | .venv/bin/python -V |
| 3.14.10 | PYTHONPATH=orchestrator/v1 FT_ZCODE_MODE=inline .venv/bin/python -m pytest orchestrator/v1/tests/ -q | 3 failed + 791 passed + 3 skipped + 111 subtests | 3.14.10 | C3 零回归全量回归 | PASS | E5 基线一致 |
| 3.14.10 | .venv/bin/python evidence/repro_DS-DEV-739.py --case r1 --iterations 3 | 3/3 迭代 duplicate=false，cards 唯一 | 3.14.10 | C1 并发互斥 | PASS | E1 |
| 3.14.10 | .venv/bin/python evidence/repro_DS-DEV-739.py --case r2 | kind=arch_escalation 保持，has_appended=true | 3.14.10 | C2 HOLD 合并 | PASS | E3 |
| 3.14.10 | .venv/bin/python evidence/repro_DS-DEV-739.py --case r3 | rc=0，hold_exists=false，three_read_ok=true | 3.14.10 | C1 move 后 advance | PASS | E4 |
| 3.14.10 | .venv/bin/python evidence/repro_DS-DEV-739.py --case r4 | rc=0，hold_kind=null，与基线一致 | 3.14.10 | C4 正常 advance 不变 | PASS | E6 |
| 3.14.10 | md5sum + stat -c%s | 12/12 文件 size+md5 一致 | 3.14.10 | C4 G-4 指纹 | PASS | §四 |

## 三必答声明

**数据口径声明**：本复核未读取 `data/store_str_minute_history.db` 及任意 `data/` 下库文件；全部判据基于 worktree 代码、patch 文件及 `_queue/outbox/DS-DEV-739.1/` 交付物与证据。

**指标来源声明**：所有 pass/fail 判据来源于独立重跑的 pytest 全量回归（E5）、repro_DS-DEV-739.py 分案执行（E1–E4、E6–E8）及 G-4 md5/size 逐件实核（§四），命令与输出已如实记录。

**未成交·未执行记录声明**：本复核为只读复核，未修改任何源码、未写库、未改数据；worktree 中 `alarm.jsonl` 与 `codebuddy_oneshot/` 为 pytest/repro 运行时产物，未纳入交付。
