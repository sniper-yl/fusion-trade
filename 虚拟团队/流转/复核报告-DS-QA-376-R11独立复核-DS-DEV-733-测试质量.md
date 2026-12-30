# 复核报告：DS-QA-376 · R11 独立复核 DS-DEV-733（#752）CodeBuddy 唤醒三件套修复 attempt 2 · 测试质量

> **单号** DS-QA-376｜**索引** #767｜**被复核单** DS-DEV-733（#752）
> **复核人**：测试质量（R11 独立复核，不自兼）｜**复核时间**：2026-12-30
> **解释器**：`.venv/bin/python -V` → `3.14.10`
> **复核对象**：`_queue/outbox/DS-DEV-733.2/`（交付件 9,390B / `4b4bdedc…`、patch 53,066B / `36faa938…`、DONE 255B / `4d11b3f0…`、evidence 6 件，seal 14:22:47 attempt=2 stage=check）
> **施工基线**：`a3056591`（SL-447）；独立 worktree `.worktrees/DS-DEV-733-R11`

## §一 取件指纹核验（§二 表）

对派单 §二 取件指纹表 13 项逐一实算 size+MD5 比对：

| 路径（简） | 期望 size | 期望 md5 前缀 | 实算 size | 实算 md5 前缀 | 结果 |
|---|---|---|---|---|---|
| `.worktrees/…/queue_monitor.py` | 80962 | f111f984… | 80962 | f111f984… | OK |
| `.worktrees/…/queue_ticket.py` | 64347 | 4b59dc07… | 64347 | 4b59dc07… | OK |
| `.worktrees/…/test_codebuddy_wakeup_hardening.py` | 19700 | dae3fbb5… | 19700 | dae3fbb5… | OK |
| `outbox/DS-DEV-733.2/交付-…-开发.md` | 9390 | 4b4bdedc… | 9390 | 4b4bdedc… | OK |
| `outbox/DS-DEV-733.2/patch-….patch` | 53066 | 36faa938… | 53066 | 36faa938… | OK |
| `outbox/DS-DEV-733.2/DONE_DS-DEV-733.md` | 255 | 4d11b3f0… | 255 | 4d11b3f0… | OK |
| `粗评-…-attempt2-PM.md` | 4783 | 92957b3f… | 4783 | 92957b3f… | OK |
| `evidence/E0_interpreter.txt` | 8 | 2222cf36… | 8 | 2222cf36… | OK |
| `evidence/E1_hardening_pytest.txt` | 99 | 3ca34737… | 99 | 3ca34737… | OK |
| `evidence/E2_dev361_baseline.txt` | 793 | 10cd8a51… | 793 | 10cd8a51… | OK |
| `evidence/E3_patch_apply.txt` | 84 | 405f6b38… | 84 | 405f6b38… | OK |
| `evidence/E4_c5_evidence.txt` | 351 | c6d04f35… | 351 | c6d04f35… | OK |
| `evidence/E5_full_regression.txt` | 209 | 3112494c… | 209 | 3112494c… | OK |

**结论**：13/13 指纹一致。patch 独立树（`/tmp/ft736e3`，`git archive a3056591` → `patch -p1`）应用后 3 文件 MD5 与 worktree 逐一 SAME（E3）。

> 形式注记（P3，不影响实质）：派单 §二 标题写「11/11」但表内实列 13 项；`verify-dispatch` 在 `queue_ticket.py` CLI 中无此子命令（非有效命令）。

## §二 C1–C6 实质重跑

### C1 存活判定（心跳+租约联合）

**27 单测独立重跑**（patch 后 worktree `.worktrees/DS-DEV-733-R11`，`test_codebuddy_wakeup_hardening.py`）：**27 passed, 0 failed**（E1）。

覆盖：C1Liveness（9 测：心跳新鲜+租约未过期→活；心跳过期→死；租约过期→死；心跳缺失→死；`hand@*`→保留；`pid-*` 旧判据不回退；cmdline 无 zcode 但心跳新鲜→活；`_lease_active` helper）；C2SealFailBackoff（7 测）；C3SessionCleanup（3 测）；C4WakeupHardening（8 测）；RunRoundWiring。

**代码核验**：`probe_claimant`（queue_monitor.py:960-1000）已接入 reclaim 主路径（line 1034：`if probe_claimant(claimant, t.get("lease_until")) is not False`），心跳文件为 in-flight 唯一权威信号，cmdline 不再作为判据。`_write_heartbeat` 在投递成功后立刻写（line 282），`_clear_heartbeat` 在退出/seal/判死时清（line 604）。

**结论**：达成。

### C2 seal 失败退避 + 上限隔离

**代码核验**：`_seal_fail_backoff_s(n) = 60 * 2^(n-1)`（queue_ticket.py:1072），`SEAL_FAIL_MAX_COUNT = 3`（line 1068）。独立实算：count=1→60s，count=2→120s，count=3→240s（E4）。`_seal_fail_isolate_round`（queue_monitor.py:636）将 `seal_fail_count >= 3` 的票移入 `bad/` 并报 PM。

**单测**：C2SealFailBackoff 7 测全通过（E1）。

**结论**：达成。

### C3 会话自动清理

**代码核验**：`_clear_heartbeat(session_id)` + `_session_registry_remove(session_id)` 在 exit/seal 路径（queue_monitor.py:604）执行。独立沙箱重放：`_write_heartbeat("x.y")` → True；`_clear_heartbeat("x.y")` → 删 1 文件，True（E4）。

**单测**：C3SessionCleanup 3 测全通过（E1）。

**结论**：达成。

### C4 唤醒加固（单飞守卫）

**代码核验**：`plan_round` 在冷却判断前先执行单飞检查——同角色已有在飞会话时拒绝唤醒（`poll_single_flight` 事件）。死 claimant（`probe_claimant` 明确 False）不计为在飞，允许一次重唤醒（attempt 不变）。

**单测**：C4WakeupHardening 8 测 + RunRoundWiring 全通过（E1）。

**结论**：达成。

### C5 机制级沙箱

**独立沙箱重放**（`/tmp/ft736r11`，真实 ticket 路径）：心跳写入/清理、退避序列、单飞守卫（E4）。交付件 E4 证据与 27 单测内 C5 覆盖一致。

**结论**：达成。

### C6 回归与证据（零新回归）

**独立全量回归**（`orchestrator/v1/tests/`，`pytest -q --continue-on-collection-errors`）：

| 基线 | 结果 | 时间 |
|---|---|---|
| clean HEAD a3056591（无 patch，`/tmp/ft733base`） | 8 failed, 736 passed, 3 skipped, 1 error, 97 subtests | 87.10s（E5） |
| patch 后 worktree | 8 failed, 763 passed, 3 skipped, 1 error, 97 subtests | 96.71s（E2） |

**FAILED/ERROR 逐条 diff：空**（`diff` 无输出）——零新回归。+27 passed 恰为新增 `test_codebuddy_wakeup_hardening.py` 的 27 个测试。

预存失败集（与 733 无关，两基线相同）：`test_g4_fingerprint_check` ×3、`test_zcode_adapters` ×5、`test_080_isolation_guard` collection error（`import safeio` 模块缺失，预存环境缺陷）。

**交付件 E5 范围注记（P3 caveat）**：交付件 E5 声称「873 passed, 14 failed, 13 errors」，口径为 `scripts/ + orchestrator/v1/tests` 全量；本次独立重跑口径为 `orchestrator/v1/tests/` only（736→763 passed, 8 failed, 1 error）。C6 判据「失败集与 clean HEAD 基线逐条相同、零新回归」在独立重跑口径内成立。交付件 E5 的 `scripts/` 范围未独立重跑（scripts/ 无 pytest 收集入口，测试入口在 orchestrator/v1/tests/）。

**Evidence Matrix**：交付件含 `## Evidence Matrix` 七列表头 + E1–E5 行 + `解释器` 行 `3.14.10`，E 表各列值均为实算数值/32 位小写 hex，无占位。patch 可干净应用（E3 独立树验证 rc=0 + 3 文件 MD5 SAME）。

**结论**：达成（C6 判据零新回归独立确认；E5 口径差异见 P3 caveat）。

## §三 红线与约束

| 红线 | 判据 | 结果 | 证据 |
|---|---|---|---|
| R1 数据完整性 | 不填充/插值/改数；本单仅改 `queue_monitor.py` + `queue_ticket.py` + 新增 `test_codebuddy_wakeup_hardening.py`，不涉及数据表 | 达成 | patch 3 文件（E3），无数据表变更 |
| R2 不碰生产 | 测试全沙箱（`/tmp/ft736r11`、`/tmp/ft736e3`、`/tmp/ft733base`），不写生产队列 | 达成 | E4/E5 沙箱路径 |
| R3 免复核必须显式声明 | 无免复核声明 | 达成 | N/A（本单 R11 适用） |
| R4 恢复不得跳校验 | 恢复回执仍须 front-matter + C-6 | 达成 | N/A（本单无恢复场景） |
| R5 不碰分钟线库 | 不涉及分钟线 | 达成 | N/A |

## §四 §十六 观察项实跑（心跳超时·进程消失·租约未满→联合判活）

**场景**：会话进程已消失（心跳超时），但租约未到期——联合判活是否提前判死（而非等满 2h 租约）？

**独立沙箱重放**（patch 后 worktree，`probe_claimant` / `_lease_active` 直接调用）：

| 场景 | 心跳 | 租约 | `_lease_active` 结果 | 判活 |
|---|---|---|---|---|
| A | 过期（2h 前） | 未满（+2h） | False | 死（提前回收） |
| B | 新鲜 | 未满 | True | 活 |
| C | 新鲜 | 已过期（-100s） | False | 死（租约兜底） |
| D | 缺失 | 未满 | None | 保留（不误收） |

**结论**：场景 A 按契约判死（提前回收，不等满租约）——§十六 观察项的「提前回收租约」需求**已满足**。

**P2 caveat**：心跳仅在投递成功时写一次（line 282），无周期性刷新。`HEARTBEAT_TTL_S = 3600`（1h），`lease_until = now + 2h`。若一个 oneshot 会话存活但超过 1h 未完成任务（进程仍在、心跳已过期），`probe_claimant` 会误判死。在实际运行中，CodeBuddy oneshot 会话（单轮）通常在数分钟内完成，>1h 未完成属异常态；但机制上缺少「存活会话周期刷新心跳」的通路，极端场景下存在误判风险。建议后续（非本单范围）在 oneshot 进程内增加心跳刷新（如每 30min 写一次），或提高 `HEARTBEAT_TTL_S` 至 ≥ lease TTL（2h）使租约成为唯一 in-flight 判据。

## §五 形式核验

| 检查项 | 结果 |
|---|---|
| 交付件首行前缀 `# 交付：` | OK（`# 交付：DS-DEV-733…`） |
| 三必答字段（数据口径声明 / 指标来源声明 / 未成交·未执行记录声明） | 齐（交付件 §判断 后） |
| `## Evidence Matrix` 七列表头 | OK（`E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5`） |
| E1–E5 行在位 | OK |
| `解释器` 行 `3.14.10` | OK（无 `python --version` 子串） |
| 交付件 size > 200B | OK（9,390B） |
| 粗评 PASS（PM-1777） | OK（`粗评-…-attempt2-PM.md` 4,783B / `92957b3f…`） |

### 数据口径声明

本单为 R11 独立复核，不改动任何数据表。独立重跑仅使用沙箱目录（`/tmp/ft733base`、`/tmp/ft736e3`、`/tmp/ft736r11`）和只读 worktree（`.worktrees/DS-DEV-733-R11`），不写生产库。

### 指标来源声明

所有指标均来自：①独立 worktree `.worktrees/DS-DEV-733-R11` 的 `pytest orchestrator/v1/tests/test_codebuddy_wakeup_hardening.py -q`（27 passed）；②独立基线树 `/tmp/ft733base`（a3056591 无 patch）与 worktree 的 `pytest orchestrator/v1/tests/ -q` 全量回归对比（失败集 diff 为空）；③patch 独立树 `/tmp/ft736e3` 的 `patch -p1` 应用 + MD5 比对；④独立沙箱 `/tmp/ft736r11` 的 `probe_claimant` / `_lease_active` / `_seal_fail_backoff_s` 直接调用实算。

### 未成交·未执行记录声明

本单为 R11 独立复核，不涉及任何交易或回测。所有测试均在沙箱环境完成，未对生产系统产生影响。

## 结论

**PASS_WITH_CAVEAT**

C1–C6 实质判据全部达成，§十六 观察项（提前回收租约）已满足，红线 R1–R5 全部达成，形式核验通过。

**Caveats**：
- **P2**：心跳无周期刷新（仅投递时写一次），`HEARTBEAT_TTL_S`（1h）< lease TTL（2h）。极端场景（oneshot 存活 >1h 未完成）下 `probe_claimant` 可能误判死。建议后续增加 oneshot 进程内心跳刷新或调高 `HEARTBEAT_TTL_S`。非本单阻塞。
- **P3**：交付件 E5 全量回归口径（scripts/ + orchestrator/v1/tests，873/14/13）与独立重跑口径（orchestrator/v1/tests only，736→763/8/1）有范围差异；C6 判据（零新回归）在独立口径内成立。
- **P3**：派单 §二 标题写「11/11」但表列 13 项；`verify-dispatch` 非 `queue_ticket.py` 有效子命令。纯形式，不影响实质。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | `.venv/bin/python -V` | 3.14.10 | evidence/QA_E0_interpreter.txt | 1798632834 | 15 | b701ed1bd823fffa52594f323a9e488e |
| E1 | `.venv/bin/python -m pytest orchestrator/v1/tests/test_codebuddy_wakeup_hardening.py -q`（worktree） | 27 passed in 0.30s | evidence/QA_E1_hardening.txt | 1798632835 | 107 | 118164ce0bf0a87780217e54563ea05f |
| E2 | `.venv/bin/python -m pytest orchestrator/v1/tests/ -q --continue-on-collection-errors`（worktree patch 后） | 8 failed, 763 passed, 3 skipped, 1 error | evidence/QA_E2_worktree_full.txt | 1798632950 | 2888 | fde15d0ad76a87b1f2686696152a9f10 |
| E3 | `patch -p1`（clean HEAD a3056591 独立树） | 3 文件 MD5 全 SAME vs worktree | evidence/QA_E3_patch_apply.txt | 1798633135 | 452 | 48b63402097d1e4c3c8309e46537574f |
| E4 | `probe_claimant` / `_seal_fail_backoff_s` / `_write_heartbeat`（独立沙箱直调） | 退避 60/120/240s；MAX=3；心跳写清 OK | evidence/QA_E4_c5_replay.txt | 1798633135 | 529 | 4d59de89b8b5d80893d41671e25deae8 |
| E5 | `.venv/bin/python -m pytest orchestrator/v1/tests/ -q --continue-on-collection-errors`（baseline a3056591 无 patch） | 8 failed, 736 passed, 3 skipped, 1 error；FAILED/ERROR diff vs E2 = 空 | evidence/QA_E5_baseline_full.txt | 1798633038 | 2888 | 12770b97862be1057d86d064145cbaab |
