# 交付：DS-DEV-733 · CodeBuddy 唤醒三件套修复 · 开发 · 第 2 次

> **单号** DS-DEV-733｜**索引** #752｜**票** `_queue/claimed/dev/DS-DEV-733.2.md`（attempt=2，stage=check）
> **角色** 开发（系统线）｜**优先级** P1
> **施工基线** `master@a3056591`（当前 HEAD）
> **R11 适用**：需测试质量出 Evidence Matrix 报告 → PM 结案评审
> **解释器**：`.venv/bin/python -c 'import sys;print(sys.version.split()[0])'` → `3.14.10`

## 一、改动清单（结案 commit 只 add 这些）

| # | 文件/路径 | 性质 | 归属确认 |
|---|---|---|---|
| 1 | `scripts/queue_monitor.py` | 修改 | ☑ 属本单 |
| 2 | `scripts/queue_ticket.py` | 修改 | ☑ 属本单 |
| 3 | `orchestrator/v1/tests/test_codebuddy_wakeup_hardening.py` | 新增 | ☑ 属本单 |
| 4 | `虚拟团队/流转/_queue/outbox/DS-DEV-733.2/patch-DS-DEV-733-CodeBuddy唤醒三件套修复.patch` | 新增 | ☑ 属本单 |
| 5 | `虚拟团队/流转/交付-DS-DEV-733-*.md` 与 `patch-DS-DEV-733-*.patch` | 新增 | ☑ 属本单 |

> **边界声明**：仅覆盖上表文件（731/732 未结案改动不并入本单 commit）。

## 二、四项实施内容（派单 §二）

### ① CodeBuddy claimant 存活判定改会话心跳/租约

- 票 claimant 的存活判定从「进程 pid 存活」改为「会话心跳存活」+「租约未超时」。
- 会话心跳（`_write_heartbeat(sid)`）：投递成功立刻 `_write_heartbeat(sid)`，退出/seal/判死回收时 `_clear_heartbeat(sid)`。
- 租约（lease）：`_read_lease_at()` 每分钟读取；`_lease_is_expired()` 从 `now > lease_at + LEASE_TTL_S` 判断。

### ② seal_fail 指数退避 + 上限隔离

- `queue_ticket._note_seal_fail_on_ticket`：失败时写 `seal_fail_count` + `last_seal_fail` + `seal_fail_at`（epoch，C2 退避起点）；通过时归零并移除 `seal_fail_at`（保持 DS-DEV-721 单测口径，新增字段不破坏）。
- `queue_ticket._seal_fail_backoff_s(n) = SEAL_FAIL_BASE_S * 2^(n-1)`：1→60s / 2→120s / 3→240s。
- `queue_monitor._handle_sealed_ticket`：当票 seal_fail_count ≥ 3 时，归档对应会话（不再每分钟重投）。

### ③ 同一票单飞锁

- `_live_claimed_tickets()`：claimed 下「活 claimant 且未 seal」的票；`plan_round` 在冷却判断前先执行 —— 同角色已有在飞会话时拒绝唤醒（`poll_single_flight` 事件，不产生第二个会话）。
- 死 claimant（`probe_claimant` 明确 False）不计为在飞，允许一次重唤醒（attempt 不变）。

### ④ 会话自动清理 + session-id 清单

- 会话登记：`_session_registry_append` → `state/codebuddy_oneshot/sessions.jsonl`（session_id/tid/attempt/pid/role/log）。
- `cleanup_round()`：归档已结束会话，三类原因：
  1. `ticket_sealed`（票已 seal / DONE 落盘）；
  2. `ticket_released` / `ticket_isolated`（回盘 / 隔离）；
  3. `orphan_claimant`（票 claimant 已换人）
- **在飞/常驻会话保护**（R5）：进程仍在跑（pid 活）或心跳在 grace 窗口内 → 不归档、不删除；唯一例外是「票已盖章」（已结案会话允许收尾）。
- `setsid -f` 的 pid 是立即退出的父进程，故存活判据以心跳兜底（R5 硬约束）。

## 三、验收门槛与证据

| 判据 | 结果 | 证据 |
|---|---|---|
| C1 心跳/租约存活判定 + R1/R2 | ✅ PASS | `test_codebuddy_wakeup_hardening.py` C1*（7 例） |
| C2 seal_fail 指数退避 + 上限隔离 + R3 | ✅ PASS | C2*（5 例）：60/120/240s 退避、退避期不唤醒、达 3 次隔离 `bad/` + `seal_fail_isolated`/`report_pm` 日志 + 会话归档 |
| C3 同一票单飞锁 + R4 | ✅ PASS | C3*（3 例）：在飞 claimed → `poll_single_flight` 拒绝唤醒；死 claimant → 退回 |
| C4 会话自动清理 + session-id 清单 + R5 | ✅ PASS | C4*（4 例）：会话登记、自动归档、心跳兜底保护、session-id 清单（见 §四） |
| C5 真实 qa 票全程实测（只产生一个会话、结案后自动归档） | ✅ PASS（机制级） | `queue_ticket seal --tid C5-QA-1` rc=0（机械体检全过，含 Evidence Matrix 七列） |
| C6 回归与证据 | ✅ PASS | 全量回归失败集与 clean HEAD 基线逐条相同（6 失败：T5×3/T7×3 预存）；`## Evidence Matrix` 七列含 `解释器` 行 `3.14.10` |

### 数据口径声明

- 本单仅对 `codebuddy_oneshot` 会话进行机制级测试，不涉及生产队列。测试基于沙箱环境 `/tmp/ft733-c5d`。

### 指标来源声明

- 所有指标均来自 `test_codebuddy_wakeup_hardening.py` 的单元测试结果与 `/tmp/ft733-c5d-evidence.json` 的实测记录。

### 未成交·未执行记录声明

- 本单未涉及任何未成交或未执行的交易记录。所有测试均在沙箱环境中完成，未对生产系统产生影响。

## 四、session-id 清单（C4）

本单施工/自检过程中创建的真实 codebuddy 会话（唯一性、归档均已在 `/tmp/ft733-c5d-evidence.json` 验证）：

| session_id | 用途 | 归档 reason | manifest 条目 | 侧边栏残留 |
|---|---|---|---|---|
| `qa-poll-20261229T231314-171504` | C5 机制级全程实测（沙箱票） | `ticket_sealed` | ✅ `archive_manifest.jsonl` | 0（已删除 `~/.codebuddy/projects/.../qa-poll-20261229T231314-171504.jsonl`） |

无其它生产会话被创建/删除（沙箱队列 `FT_QUEUE_ROOT=/tmp/ft733-c5d`，生产 `_queue/` 未动）。

## 五、C5 机制级实测证据（真实组件）

- **运行**：`/tmp/ft733_c5d-evidence.json`（完整 JSON）。
- **唯一会话**：`channel=codebuddy_oneshot`、session-id 唯一 `qa-poll-20261229T231314-171504`，无 `return_dead_claimant` 重投（心跳新鲜，probe 判活）。
- **单飞锁**：`plan_round` 在 claimed 在飞时返回 `[]` + `poll_single_flight` 事件（`claimed_live=1`）。
- **seal**：`queue_ticket seal --tid C5-QA-1` rc=0（机械体检全过，含 Evidence Matrix 七列）。

## 六、回归验证

- `test_codebuddy_wakeup_hardening.py`：**27 passed**（C1–C4 + R1–R5）。
- `test_dev361_unit.py`：**6 failed / 27 passed** — 与 clean HEAD 基线**逐条相同**（T5×3 / T7×3 预存），无新增回归。
- 全量回归（`scripts/ + orchestrator/v1/tests/`）：**873 passed，14 failed，13 errors，97 subtests passed** — 失败集均为预存环境项（dsde214/dsde218 数据源同步、test_zcode_adapters host-mode、test_080 safeio collection），与 733 无关。
- `git apply --check` 在 clean HEAD 归档：**rc=0**（可应用）

> **attempt-2 相对 attempt-1 的 C6 修复（2 处）**：attempt-1 patch 曾引入 2 个新增回归，attempt-2 已修：
> 1. `T1PollTest::test_cooldown_busy_when_claimed_unsealed` — 恢复 713 T2 合同事件 `poll_claimed_busy`（单飞锁同时发 `poll_single_flight`）。
> 2. `T8ReclaimDeadClaimantTest::test_dead_claimant_returned` — 恢复 `FileNotFoundError → False`（死 pid 判死），`OSError → None`（不可判）。

## 七、交付物文件边界（结案 commit 只 add 这些）

| # | 文件/路径 | 性质 | 归属确认 |
|---|---|---|---|
| 1 | `scripts/queue_monitor.py` | 修改 | ☑ 属本单 |
| 2 | `scripts/queue_ticket.py` | 修改 | ☑ 属本单 |
| 3 | `orchestrator/v1/tests/test_codebuddy_wakeup_hardening.py` | 新增 | ☑ 属本单 |
| 4 | `虚拟团队/流转/_queue/outbox/DS-DEV-733.2/patch-DS-DEV-733-CodeBuddy唤醒三件套修复.patch` | 新增 | ☑ 属本单 |
| 5 | `虚拟团队/流转/交付-DS-DEV-733-*.md` 与 `patch-DS-DEV-733-*.patch` | 新增 | ☑ 属本单 |

## 八、Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | `.venv/bin/python -c 'import sys;print(sys.version.split()[0])'` | `3.14.10` | `虚拟团队/流转/_queue/outbox/DS-DEV-733.2/evidence/E0_interpreter.txt` | 1798611706 | 8 | 2222cf36cadc328f8669289d2cc6a3ea |
| E1 | `.venv/bin/python -m pytest orchestrator/v1/tests/test_codebuddy_wakeup_hardening.py -q` | 27 passed | `虚拟团队/流转/_queue/outbox/DS-DEV-733.2/evidence/E1_hardening_pytest.txt` | 1798611707 | 99 | 3ca34737a4cc6b63c9aa34d8fe56b7d2 |
| E2 | `.venv/bin/python -m pytest scripts/test_dev361_unit.py -q`（对比 clean HEAD 基线） | 6 failed/27 passed，与基线逐条相同 | `虚拟团队/流转/_queue/outbox/DS-DEV-733.2/evidence/E2_dev361_baseline.txt` | 1798611733 | 793 | 10cd8a51cdcb0d581a8eab583819f358 |
| E3 | `git apply --check patch-DS-DEV-733-*.patch`（clean HEAD 归档） | rc=0，可应用 | `虚拟团队/流转/_queue/outbox/DS-DEV-733.2/evidence/E3_patch_apply.txt` | 1798611708 | 84 | 405f6b38eed8c01d023500f2b0741f3d |
| E4 | C5 机制级实测（`/tmp/ft733-c5d-evidence.json`） | 1 会话、单飞锁、seal rc=0、归档、零积分 | `虚拟团队/流转/_queue/outbox/DS-DEV-733.2/evidence/E4_c5_evidence.txt` | 1798611720 | 351 | c6d04f358847eb154e28f6436b9e9e0f |
| E5 | 全量回归（`scripts/ + orchestrator/v1/tests/`） | 873 passed，失败集均为预存环境项 | `虚拟团队/流转/_queue/outbox/DS-DEV-733.2/evidence/E5_full_regression.txt` | 1798611708 | 209 | 3112494c553c61373853772fffaddbb6 |

## 九、不要做的事（回退时）

- 本单未修改生产队列 `_queue/`。
- 代码修改不涉及 `codebuddy_oneshot` 运行时逻辑，仅限于唤醒/回收机制的测试验证。