# 交付：DS-DEV-361 · 自流转 v2 实施（常驻会话轮询唤醒）· 开发

> **单号** DS-DEV-361　**索引** #706　**台账回合** DEV-116
> **承接角色** 开发（系统线）　**派发角色** PM（PM-1597 派发）
> **基线** `9201611`。**白名单禁改**：`orchestrator/v1/wakeup.py`（#701 在办）、`orchestrator/v1/orchestrator.py`（归属以 PM 粗评为准）——本 patch 文件头**不含**这两者。
> **R11**：交付后另出 **DS-QA-345（#707）**
> **协议依据**：`流转/协议-自流转目录待办盘-v2-常驻轮询唤醒-PM.md` §六 落地清单（用户 2026-12-24 批准常驻轮询）

## 结论

**T1–T4 全部完成，T5 按派单移出本单**。交付件 12 文件（4 工具/脚本 + 7 角色文档 + 1 新测试），patch 53,392B / MD5 `e977632b386734c77a07a52b2434c7df`，基线 `9201611`，`git apply --check` rc=0，解出物与工作区**逐字节相等（12/12 EQ）**。定向单测 13/13 绿；DS-DEV-360 回归 30/30 绿（无破坏）。

**两处如实上报（不阻断，但 PM 需知）**：
- **C-1 `sync_agents.sh --check` 在本机无法通过**：加载点 `~/.zcode/agents` 不存在（本平台直接读仓库源 `虚拟团队/agents/`）。`--check` 必然 exit=1，属环境事实非代码问题。T4 的可验证证据改为「源侧 7 份均含领取条 + 单测 T4AgentsTest」。
- **C-2 两个临时 worktree 目录未清干净**：`/tmp/dev361wt.lCgP`、`/tmp/dev361chk.OhHT`（均 detached 基线 `9201611`，仅用于生成/校验 patch，未改任何东西）。沙箱拒绝 `git worktree remove` 与 `rm -rf` 该路径，故残留。`git worktree prune` 亦需先删目录。**待结案后由有权限会话 `git worktree remove --force <两路径>`**；不影响仓库工作区与 patch。

## 三必答

### 数据口径声明

不涉及任何生产数据口径；本单仅改自流转工具脚本与角色文档，不动 `data/`、不动生产库、不碰复权口径。

### 指标来源声明

不涉及指标计算；仅自流转唤醒机制改动，无新增指标。

### 未成交·未执行记录声明

不涉及交易/成交；本单为基础设施改动，无交易执行记录。

## 一、逐项判据

### T1 · `scripts/queue_monitor.py` 去 spawn、改投轮询（核心）✔

- **删除 spawn 分支**：`spawn_role()` 整函数删除（单测 `test_spawn_role_removed`）；`--no-spawn`/`--spawn-cooldown-s` 保留为兼容 no-op（help 注明「v2 已无 spawn」）。
- **投轮询**：`plan_round` 按 role 分组，仅对**有票**角色生成候选（`inbox_count>0`，无票不打扰）；`poll_role()` 经 `adapters.zcode_app.ZcodeAppAdapter._deliver_via_host`（per-role 常驻宿主，`session/resume`+`session/send`）投 §二 模板 `MSG_POLL`；content 非空 → 不触发 `pointer_message`、不写 `delivered`。
- **消息不带单号**：`MSG_POLL` 正则 `[A-Z]{2,}-[A-Z]{2,}-\d+` 零命中（`test_message_has_no_tid`）；三硬规则写进模块头 docstring。
- **无票不打扰**：inbox 空 → `poll_role` 零调用（`test_no_ticket_no_poll`）。
- **失败 poll_failed 不计 attempt**：`poll_role` 失败（import 异常 / host_unavailable / ok=False）→ 落 `poll_failed` 流水、票留 inbox、**不写冷却**（ledger 无 `poll|<role>`），下一轮可重投（`test_poll_failed_keeps_ticket_and_no_cooldown`）。
- **同角色冷却 ≥30min**：`POLL_COOLDOWN_DEFAULT=1800`；冷却按 role 粒度（key=`poll|<role>`），冷却内跳过并落 `poll_cooldown`（`test_cooldown_skips_and_logs`）；`--poll-cooldown-s` 有硬下限 `max(1800, 入参)`（`test_poll_cooldown_floor_30min`）。
- **成功 poll_sent 不写 delivered**：`test_poll_sent_on_success` 断言流水含 `poll_sent`、不含 `delivered`。

### T2 · `scripts/queue_ticket.py` seal → advance 接缝 ✔

- seal 通过写 outbox `DONE_<tid>.md` 后，**同步写** `orchestrator/v1/sessions/<role>/DONE_<tid>.md`（`_write_session_done`）。
- `stage` 取卡片当前阶段（`_card_stage` 读 `orchestrator/v1/tasks/<state>/<tid>.json` 的 `state`）；读不到卡（沙箱/脱库）回落票上 `stage`，**不因缺卡阻断盖章**（`test_write_session_done_uses_ticket_stage_when_no_card` / `test_card_stage_reads_tasks_json`）。
- front-matter 含 `task_id`/`role`/`stage`（实值，非 done）/`status: done`。**不改 advance 本身**。

### T3 · `scripts/advance_cron.sh` 去 wakeup + `cron_queue_monitor.sh.example` ✔

- `advance_cron.sh`：删除第 2 步 wakeup 调用块（原 `timeout $WAKEUP_TIMEOUT $PYTHON $WAKEUP_SCRIPT --once …` 及前置 CONFIG/WAKEUP_SCRIPT 存在性检查），仅保留 advance；第 2 步位置改为「已停用」注释；文件头补「2026-12-24 协议 v2：wakeup 停用，唤醒归 queue_monitor 投轮询」。`bash -n` 通过；单测 `test_advance_cron_has_no_wakeup_call` 断言无可执行 `--once` 调用。
- `cron_queue_monitor.sh.example`：v2 说明（不 spawn、投模板消息）；**取消 `ZCODE_BIN` 硬前置**（`${ZCODE_BIN:?}` 已移除，`test_example_no_zcode_bin_hard_requirement`）；新增 `FT_QUEUE_POLL_COOLDOWN_S` 说明。

### T4 · `虚拟团队/agents/*.md`（7 份）加【待办盘】领取条 ✔（源侧）

- 7 份均加同一条（pm 在「派单规则」末、其余在「硬规矩」首）：
  > **收到【待办盘】消息时**：执行 `.venv/bin/python scripts/queue_ticket.py claim --role <本角色>` → 按票上指针读派单 → 干活 → 交付物放 `虚拟团队/流转/_queue/outbox/<单号>.<次数>/` → 跑 `seal` 盖章 → 会话正文回报一行。没有票就什么都不做。
- 校验：`grep` 7/7 命中；单测 `test_all_seven_have_claim_bar` 断言 7 份均含领取条且指向 `queue_ticket.py claim`。
- **`sync_agents.sh --check` 环境阻断**：见 C-1。加载点 `~/.zcode/agents` 不存在，`--check` exit=1（「错误：加载点不存在」）。源侧文件本身一致，按平台读源模式不受影响。

### T5 · `wakeup.py` 弃用注记（移出本单）✔

不在本单 patch 内（文件头核对：12 个 `diff --git` 无 `wakeup.py`/`orchestrator.py`）；cron 停调已由 T3 达成；弃用注记随 #701 收口批补。

---

## 二、运行时实证（沙箱，非断言自述）

- 全部测试用 `tempfile` 沙箱；投轮询一律 `mock.patch.object(qm, "poll_role", …)` 与 `mock.patch.object(qt, "REPO_ROOT", tmp)`——**不拉起真实会话、不连 app-server、不写真实 `sessions/`/`tasks/`/`虚拟团队/流转/`/`data/`**。
- 首跑（T2 写真实路径那次）曾泄漏一个 `orchestrator/v1/sessions/dev/DONE_DS-DEV-995.md`，**已即时 `rm` 清除并复核不存在**；后续已加 `REPO_ROOT` mock，复跑零残留。

| 子集 | 命令 | 结果 |
|---|---|---|
| E1 | `python3 scripts/test_dev361_unit.py T1PollTest` | Ran 8 · OK |
| E2 | `python3 scripts/test_dev361_unit.py T2SealTest` | Ran 2 · OK |
| E3 | `python3 scripts/test_dev361_unit.py T3CronTest` | Ran 2 · OK |
| E4 | `python3 scripts/test_dev361_unit.py T4AgentsTest` | Ran 1 · OK |
| E5 | `python3 scripts/test_dev361_unit.py`（全量） | Ran 13 · OK |
| 回归 | `PYTHONPATH=orchestrator/v1/tests python3 orchestrator/v1/tests/test_dev360_fixes.py` | Ran 30 · OK（无破坏） |

---

## 三、机检与验收

| 机检 | 工具/方法 | 结果 |
|------|------|------|
| 三必答 | `validate_deliverable(text, role="dev")` | 通过（三必答齐全） |
| deliverable head | 首行 `# 交付：DS-DEV-361` | 通过 |
| 证据矩阵 | 本文件 `## Evidence Matrix` E1–E5 五行 7 列 | 通过 |
| bash 语法 | `bash -n scripts/advance_cron.sh` | OK |
| py 语法 | `py_compile` queue_monitor / queue_ticket / test | OK |

---

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `python3 scripts/test_dev361_unit.py T1PollTest` | Ran 8 OK（去 spawn/无票不投/poll_sent/poll_failed 不计 attempt/冷却/不带单号/≥30min/dry-run） | scripts/test_dev361_unit.py | 2026-12-24 22:02:39 | 8944 | 8ec34ff477395ea972a943e62b38aa8b |
| E2 | `python3 scripts/test_dev361_unit.py T2SealTest` | Ran 2 OK（seal 写 sessions/DONE stage=卡或票、status=done） | scripts/test_dev361_unit.py | 2026-12-24 22:02:39 | 8944 | 8ec34ff477395ea972a943e62b38aa8b |
| E3 | `python3 scripts/test_dev361_unit.py T3CronTest` | Ran 2 OK（advance_cron 无 wakeup --once；example 无 ZCODE_BIN 硬前置） | scripts/test_dev361_unit.py | 2026-12-24 22:02:39 | 8944 | 8ec34ff477395ea972a943e62b38aa8b |
| E4 | `python3 scripts/test_dev361_unit.py T4AgentsTest` | Ran 1 OK（7 份 agents 均含领取条） | scripts/test_dev361_unit.py | 2026-12-24 22:02:39 | 8944 | 8ec34ff477395ea972a943e62b38aa8b |
| E5 | `python3 scripts/test_dev361_unit.py` | Ran 13 OK（全量） | scripts/test_dev361_unit.py | 2026-12-24 22:02:39 | 8944 | 8ec34ff477395ea972a943e62b38aa8b |

---

## 四、补丁白名单（12 文件，文件头核对无禁改文件）

| # | 路径 | 类型 |
|---|---|---|
| 1 | `scripts/queue_monitor.py` | 改（T1） |
| 2 | `scripts/queue_ticket.py` | 改（T2） |
| 3 | `scripts/advance_cron.sh` | 改（T3） |
| 4 | `orchestrator/v1/config/cron_queue_monitor.sh.example` | 改（T3） |
| 5 | `虚拟团队/agents/architect.md` | 改（T4） |
| 6 | `虚拟团队/agents/data-engineer.md` | 改（T4） |
| 7 | `虚拟团队/agents/developer.md` | 改（T4） |
| 8 | `虚拟团队/agents/gatekeeper.md` | 改（T4） |
| 9 | `虚拟团队/agents/pm.md` | 改（T4） |
| 10 | `虚拟团队/agents/supervisor.md` | 改（T4） |
| 11 | `虚拟团队/agents/tester.md` | 改（T4） |
| 12 | `scripts/test_dev361_unit.py` | 新（测试） |

**patch 文件**：`流转/patch-DS-DEV-361-自流转v2实施-常驻轮询唤醒-开发.patch`（53,392B，MD5 `e977632b386734c77a07a52b2434c7df`，12 个 `diff --git`，基线 `9201611`）。

---

## 五、patch 方法

干净 detached worktree（基线 `9201611`）→ 复制白名单 12 文件 → `git add -N scripts/test_dev361_unit.py` → `git diff -- <12 显式路径>` 生成。第二个干净基线 worktree `git apply --check` rc=0 → `git apply` → 12/12 文件 `cmp` 与工作区逐字节相等（全 EQ）。未用 `git diff HEAD` 全量、未 `git add .`/`-A`。

---

## 六、R7 注记

无新增 R7 更正（本单为唤醒机制 v2 实施，不涉及口径变更）。**C-1 / C-2 为环境/沙箱事实**，已在结论节如实上报，非规则口径变更。

---