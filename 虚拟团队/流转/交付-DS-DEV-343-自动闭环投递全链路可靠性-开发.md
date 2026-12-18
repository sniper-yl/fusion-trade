# 交付：DS-DEV-343 · 自动闭环投递全链路可靠性（完成契约 + 投递路由 + parked 出口 + 342 并入）

> **单号**：DS-DEV-343　**索引**：#669　**台账回合**：PM-1451 / DEV-091
> **派发角色**：PM　**承接角色**：开发　**派发时间**：2026-12-17　**交付时间**：2026-12-17
> **R11 适用**：是 → 本单统一预取 **DS-QA-320**（342 原预取 DS-QA-319 作废，见必答三）
> **交付件**：本文件
> **patch**：`虚拟团队/流转/patch-DS-DEV-343-自动闭环投递全链路可靠性-开发.patch`（1188 行 / 6 文件）
> 　MD5 `f57b40ca5f7b0867c55405efb4d03aa1`
> 　SHA256 `d20f4fff70305ab5aaa1ff20902acaccc37bda6453b4c8a615bbccc247765943`
> **纳入的既有交付**：DS-DEV-342（DONE_DS-DEV-342.md + patch-DS-DEV-342-... + 交付件）以 3 文件原样纳入统一 patch，见必答一④。

---

## 一、交付概览

三处失效点按派单 §一 逐项修复，并把已交付的 DS-DEV-342（发射端 -32010 自动重试 + 发送端幂等去重）统一到本单交付面，一次 R11 过：

| 项 | 改动落点 | 效果 |
|---|---|---|
| ① 完成契约 | `wakeup.py`：DONE 文件唯一判据 + 墙钟超时重投 + turn_state 降级为提示 | 不再依赖易失的 turn.completed 通知判完成；通知丢了也能靠 DONE 文件/墙钟回收 |
| ② 路由修复 | `wakeup.py::resolve_role`：check/dev 阶段优先按卡片 role 路由 | DE-296 式「卡片 role=DE 投给 dev 会话」误投消除 |
| ③ parked 出口 | `wakeup.py` max_wakes 分支：continue 永久卡死 → 墙钟窗口重投 | 升级后不再失联，1h 窗口按 cron 重投且只升级一次 |
| ④ 342 并入 | 统一 patch（6 文件）+ 本交付件显式声明 | 342 原 patch 内容不丢、哈希不复用；R11 一次过 |

零越权：未改 `data/`、分钟线库、timer 配置、角色定义；未放宽 sign/three_read gate；未引入第三套完成口径。

---

## Evidence Matrix（原二、证据矩阵）

> E 项列只写裸标签（DS-DEV-341 gate 打回先例）；命令与输出摘要分列；产物路径/mtime/size/MD5 为 dev 自存实测值。

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `git apply --numstat patch-DS-DEV-343-自动闭环投递全链路可靠性-开发.patch` | 改动面与意图：6 文件 +970/−29；必答二文件级行数与 patch 实测一致；意图见 §一 | `虚拟团队/流转/patch-DS-DEV-343-自动闭环投递全链路可靠性-开发.patch` | epoch 1797510637（2026-12-17 20:30:37 +0800） | 59974 | `f57b40ca5f7b0867c55405efb4d03aa1` |
| E2 | `cd orchestrator/v1 && python3 -m unittest tests.test_wakeup_completion_contract -v`（stdout 重定向） | 行为亲跑：Ran 15 tests OK；a01–a08 路由、b01–b03 DONE/turn_state、c01–c02 parked、d01–d02 墙钟逐项覆盖 | `data/dsdev343/E2_wakeup_completion_contract.txt` | epoch 1797532045（2026-12-18 02:27:25 +0800） | 2429 | `53ed62deb18a1d66d57ffd5a6209785c` |
| E3 | 无 patch 的 HEAD worktree 与 patch 后工作区分别跑 `python3 -m unittest tests.test_wakeup_completion_contract -v`（stdout 分别重定向） | 红→绿对照：无 patch 的 HEAD worktree + 新测试 → `FAILED (failures=8)`；应用 patch 后 → 15/15 OK；干净 worktree 另测 342 的 27 项 → 42/42 OK | `data/dsdev343/E3_red_green_before.txt`；`data/dsdev343/E3_red_green_after.txt` | before epoch 1797532050（2026-12-18 02:27:30 +0800）；after epoch 1797532054（2026-12-18 02:27:34 +0800） | before 6935；after 2429 | before `ca25fc13d2b5e495f9c3f9f3c15ccee7`；after `e370bce54f9ba5bc889afef821bd9118` |
| E4 | `cd orchestrator/v1 && python3 -m unittest discover -s tests`（stdout 重定向） | 全量测试：7 failures，均为环境基线（5 zcode 宿主探针 + 2 m6 cron race，HEAD 无 patch 同跑为 13 failures = 8 新红 + 5 环境基线）；零新增红 | `data/dsdev343/E4_full_suite.txt` | epoch 1797532101（2026-12-18 02:28:21 +0800） | 13088 | `1e5862314e3e70ea0c61a4978dfede09` |
| E5 | `git apply --check <abs patch>`（HEAD 分离 worktree） | patch 可应用性 + 三源一致：APPLY_CHECK_OK；索引 #669 已派发 / 台账 PM-1451 + DEV-091 / patch+交付件+DONE 本批落盘；dev 不改索引状态 | `虚拟团队/流转/patch-DS-DEV-343-自动闭环投递全链路可靠性-开发.patch` | epoch 1797510637（2026-12-17 20:30:37 +0800） | 59974 | `f57b40ca5f7b0867c55405efb4d03aa1` |

> 上表 mtime/size/MD5 为 2026-12-18 02:31:54 +0800 用 `stat -c '%Y %s'` + `md5sum` 对落地文件实测（补正回合 PM-1455/PM-1459，E2/E3/E4 为 dev 自存 stdout 重定向文件，E1/E5 共用同一份 patch）。

### E1 · 改动面与意图（文件级）

| 文件 | 改动 | 行数 |
|---|---|---|
| `orchestrator/v1/wakeup.py` | DONE_TIMEOUT_S / PARKED_REDELIVER_S 常量、resolve_role 卡片 role 路由、`_last_escalation_at` / `_last_delivered_at`、DONE/completed/timeout_redeliver/parked_redeliver/turn_killed 事件路径 | +120/−13 |
| `orchestrator/v1/adapters/zcode_app.py` | 342：`_send_with_32010_retry`、dedup family、`_deliver` 幂等接入 | +206/−12 |
| `orchestrator/v1/adapters/base.py` | 342：`DeliveryResult.skipped_duplicate` + 包装层透传 | +5/−1 |
| `orchestrator/v1/tests/test_wakeup.py` | max_wakes 单测期望改为升级后墙钟窗口重投 4 次（仍只升级 1 次） | +4/−3 |
| `orchestrator/v1/tests/test_wakeup_completion_contract.py` | 新建 240 行：路由 8 + DONE/turn_state 3 + parked 2 + 墙钟 2 | +240/−0 |
| `orchestrator/v1/tests/test_zcode_app_delivery_idempotency.py` | 342 新建 395 行，27 项幂等/重试回归随本单统一取证 | +395/−0 |

### E2 · 行为亲跑（15 项逐组）

| 组 | 用例 | 实测断言 |
|---|---|---|
| 路由 a01–a08 | check/dev 按卡片 role；test/pm-review/test-review 保持；缺 role 回退 | DE/AR/QA 均路由到小写角色并留 warning；默认角色零 warning；pm 两阶段不变 |
| 完成契约 b01–b03 | DONE 落盘 → completed(done_file=True)、零 delivered；无 DONE → delivered(turn_state=accepted)；turn_state=completed 但无 DONE → 仍 delivered、零 completed | 15/15 OK |
| parked c01–c02 | 升级后窗口内多轮 cron 零重投、零重复升级；窗口过后重投一轮 + parked_redeliver、仍只升级一次 | 4 次投递 / 1 次升级 / 1 条 parked_redeliver |
| 墙钟 d01–d02 | 无 DONE 且 ≥3600s → timeout_redeliver + 重投；DONE 已落盘 → completed、零 timeout | 1 条 timeout_redeliver / 2 次 delivered；DONE 路径零 timeout |

### E3 · 红→绿对照

- 无 patch 的 HEAD 分离 worktree（`be206f2`），仅拷入新测试文件：`Ran 15 tests ... FAILED (failures=8)`；全量 `Ran 273 tests ... FAILED (failures=13)` = 8 新红 + 5 环境基线。
- 主工作区应用改动后：`Ran 15 tests ... OK`；全量 7 failures（环境基线，零新增红）。
- 干净 worktree（`git apply --check` + `git apply`）后：`Ran 42 tests in 21.988s ... OK`（343 的 15 + 342 的 27）。

### E4 · 全量测试与环境基线归因

- 主工作区：`python3 -m unittest discover -s tests` → 7 failures：`test_zcode_adapters` 5 项（宿主探针，342 既有）、`test_m6_e2e_drill` 2 项（cron race，间歇）。
- HEAD 无 patch 对照：5 项 zcode 稳定存在；m6 两次运行一次 2 红一次 0 红 → 判为环境基线，非本单引入。

### E5 · patch 可应用性与三源一致

- `git worktree add --detach /tmp/d343-verify-* HEAD` → `git apply --check <abs patch>` → APPLY_CHECK_OK → `git apply` → 42/42 OK；worktree 为分离头，未提交、未推。
- 索引 #669（PM 维护，dev 只读，本会话不改）· 台账 PM-1451 + DEV-091 · patch/交付件/DONE 本批落盘；三源一致由 PM/R11 复核时点核。

---

## 三、四必答

### 必答一 · 改了什么、为什么

**① 完成契约（哪一行从 turn_state 判完成改到 DONE 文件；墙钟值与判据）**

- 旧：`wakeup.py` 投递后按投递回执的 `turn_state`（通知驱动的 `turn.completed`）判完成；通知未进宿主 `_notices` 队列时 `turn_state` 永挂 running → DE-296 假活。
- 新：`orchestrator/v1/wakeup.py:691` `done_landed = _done_landed(hold.task_id, role)`；`wakeup.py:692–710` DONE 文件存在 → 记 `completed` 事件（`done_file: True`）、不递增 n、下一轮由 `clear_on_progress` 清 hold；DONE 未落盘 → 记 `delivered` 事件（`wakeup.py:711+`），`turn_state` 仅作为事件提示字段写入（`wakeup.py:735`）。
- 墙钟判据：`wakeup.py:64` `DONE_TIMEOUT_S = 3600.0`；`wakeup.py:713` `_last_delivered_at(recs, task_id, stage, cleared_dt)` 取上次 cleared 之后最近一次 delivered/completed 时刻，`now - last_delivered >= 3600s` 且 DONE 未落盘 → 写 `timeout_redeliver` 事件（`wakeup.py:721`）并重投，不重置退避计数 n。回收不再等通知。

**② 路由：旧映射 vs 新映射（stage → 卡目录 / 角色对应表）**

| stage | 卡目录 | 旧映射（STATE_ROLE） | 新映射 | 说明 |
|---|---|---|---|---|
| check | `tasks/check/` | dev | 卡片 `role` 小写优先：DE→de、AR→ar、QA→qa；无 role/缺省回退 dev | 修 DE-296：check 卡写 role=DE 却投 dev 会话 |
| dev | `tasks/dev/` | dev | 同 check（卡片 role 优先，缺省 dev） | 同上；带 `卡片 role=... 覆盖默认 ...` warning 留痕 |
| test | `tasks/test/` | qa | qa（卡片 role 不参与覆盖，仅 check/dev 阶段启用覆盖） | 保持既有 QA 投递语义 |
| pm-review | `tasks/pm-review/` | pm | pm | 保持 |
| test-review | `tasks/test-review/` | pm | pm | 保持 |

实现：`wakeup.py:173` `resolve_role`；卡 role 读取与 warning 在 `wakeup.py:189–194`；无卡时仍按 `HOLD_FALLBACK_ROLE` 兜底。卡片目录映射 `STAGE_CARD_DIRS` 未改，修复的是「角色解析」与「卡阶段目录映射对齐」。

**③ parked 出口：continue 改成什么；与退避计数的分离点**

- `max_wakes` 分支（原 `wakeup.py:581`、新 `wakeup.py:615–633`）：原 `_already_escalated(...)` 为真即 `continue`（永久 parked）；新逻辑先用 `_last_escalation_at` 取该 (单号, 阶段, 原因) 最近升级时刻，**未到 `PARKED_REDELIVER_S=3600s` 窗口才 continue**；窗口已过则写 `parked_redeliver` 审计事件并 fall through 到投递，只升级一次。
- 分离点：退避窗口仍按 `repeat_sec × backoff^n`（n = 上次 cleared 以来 delivered 次数）计算，parked 重投与墙钟超时重投都**不重置 n、不重置退避节奏**；墙钟只读 escalations 的升级时刻 / wakeup 的 delivered 时刻，与 n 正交。

**④ 342 并入：patch 重算哈希 or 直接沿用**

- 342 已交付件（`orchestrator/v1/sessions/dev/DONE_DS-DEV-342.md`、`虚拟团队/流转/交付-DS-DEV-342-zcode_app投递幂等与32010自动重试-开发.md`、`patch-DS-DEV-342-...`）在本交付件开头显式声明纳入，无静默吞并。
- 342 的 3 文件（base.py +5/−1、zcode_app.py +206/−12、新测试 +395/−0）原样进入本单统一 patch；统一 patch 的哈希**重算**：MD5 `f57b40ca5f7b0867c55405efb4d03aa1`、SHA256 `d20f4fff70305ab5aaa1ff20902acaccc37bda6453b4c8a615bbccc247765943`（对落地文件实测）。342 原 patch 哈希 `93e3f49b190e0e78b4ebd508daa8234b` / `66064d3c...` 保留为原单证据，**不复用**为新 patch 哈希。

### 必答二 · 怎么改的（文件级 +/− 行数，与 patch 实测一致）

| 文件 | +/− | 说明 |
|---|---|---|
| `orchestrator/v1/wakeup.py` | +120/−13 | 完成判据/parked 出口/路由/墙钟助手，见 E1 |
| `orchestrator/v1/adapters/zcode_app.py` | +206/−12 | 342 的 `_send_with_32010_retry` / dedup family / `_deliver`；本单未再调整其逻辑，仅统一纳入 |
| `orchestrator/v1/adapters/base.py` | +5/−1 | 342 的 `skipped_duplicate` 字段 + 包装层透传；本单未再调整 |
| `orchestrator/v1/tests/test_wakeup.py` | +4/−3 | max_wakes 单测期望从 3 次投递改为 4 次（升级仍 1 次），对齐 parked 出口新语义 |
| `orchestrator/v1/tests/test_wakeup_completion_contract.py` | +240/−0 | 新建 15 项，复用 WakeupSandbox 真实沙箱文件 I/O |
| `orchestrator/v1/tests/test_zcode_app_delivery_idempotency.py` | +395/−0 | 342 新建 27 项，随本单统一取证 |
| **合计** | **+970/−29** | patch 1188 行 / 6 文件 |

### 必答三 · 边界与取舍

**三态新用途（不说「不再用」）**

| 状态 | 新用途 |
|---|---|
| `accepted` | `session/send` 的通道受理回执仍记入 `delivered` 事件的 `turn_state: "accepted"`（折叠默认），表示「通道已收、仍等 DONE」；不当完成、不放宽 fail-closed gate |
| `turn.completed` | 仅作 wakeup.jsonl `delivered` 事件的提示字段 `turn_state: "completed"`（b03 实测：零 completed 事件）；不触发 clear_on_progress、不判完成、不再作为 idle 复位依据 |
| `turn.killed` | 命中即记 `turn_killed` 事件并 `_escalate_turn_killed`（告警/升级保留）；不算成功投递、不递增 n、不判完成 |

**墙钟取值依据**：`DONE_TIMEOUT_S = PARKED_REDELIVER_S = 3600s`。`idle_s=1800`（宿主空闲退出窗口）→ 2×idle_s=3600，给足宿主两轮空闲退出时间再判卡住；`repeat_sec=900`（cron 间隔）→ 4×repeat_sec=3600，约 4 轮 cron 未见 DONE 才重投；两常量同量级，且均大于退避窗口起始值，避免与 `repeat_sec × backoff^n` 退避节奏互相打架。

**R11 预取变更**：342 原预取 DS-QA-319 自本单交付起作废（其代码已并入本单统一 patch），统一走 **DS-QA-320** 独立复核；不重复开票、不双预取。

---

## 四、交付清单与边界

- [x] 统一 patch（6 文件）+ MD5/SHA256 实测声明
- [x] 新回归测试 15 项红→绿（HEAD 8 红 → patch 后 15 绿）；342 的 27 项干净 worktree 复测通过
- [x] 全量零新增红（环境基线 5–7 项已归因）
- [x] 本交付件 + `DONE_DS-DEV-343.md` + 台账 `## 回合 DEV-091` 同批落盘
- [x] 未改 `data/`、分钟线库、timer、角色定义；未放宽 gate；未引入第三套完成口径
- [ ] R11 独立复核 DS-QA-320（预取，PM 调度；dev 不自判 gate）

*开发（本会话） · 2026-12-17 · DS-DEV-343 交付；请转 DS-QA-320 独立复核。*
