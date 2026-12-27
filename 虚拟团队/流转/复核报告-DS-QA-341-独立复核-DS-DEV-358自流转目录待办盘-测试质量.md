# 复核报告：DS-QA-341 · R11 独立复核 DS-DEV-358 自流转目录待办盘实现

> **单号**：DS-QA-341｜**索引**：#700｜**派发回合**：PM-1581｜**承接角色**：测试/质量
> **被复核单**：DS-DEV-358（#699）｜**基线**：`7561162`｜**性质**：R11 独立复核（**只读**：不写库、不改码、不 commit、不写真实 `_queue` 业务票）
> **上位协议（判据源）**：`虚拟团队/流转/协议-自流转目录待办盘-v1-PM.md`
> **取证目录**：`/tmp/qa341_probes/`（含独立 worktree `/tmp/qa341_wt` 与基线对照 `/tmp/qa341_base`；取证留至结案）

## §〇 结论

**PASS_WITH_CAVEAT**。

C1–C9 九项判据**全部独立实测通过**：三件齐 + MD5 与派单一致 + patch 在 `7561162` 干净 worktree `apply --check`/`apply` rc=0（6 文件）；票生命周期、并发抢票唯一性、租约 3 次进 `bad/`、六反例 + 一正例 fail-closed 盖章、值班员四件事与排序/并发/防饿死、起会话 `setsid`+`timeout`+无单号 prompt+`ZCODE_BIN` 必填、真实 `_queue` 零误伤、91 用例顶层套件绿且禁改域零 diff 均成立。

登记 **3 条非阻断 CAVEAT**（K-1 协议 §五「禁改路径 grep」体检项未实现；K-2 `cmd_expire` CLI 未校验 `lease_until`；K-3 协议 §九 `timed_out` 流水行未单独落、以 `spawn`/`lease_expired` 替代；另附基线 discover 环境性失败集完全一致，零回归）。**无阻断缺陷，可进 PM 粗评/结案评审；CAVEAT 由 PM 决定是否另单补齐。**

## §一 C1–C9 判据逐项复核（可复跑命令与输出）

### C1 — 三件齐 + MD5 + patch 在 `7561162` 干净 worktree apply（PASS）

- 三件齐：派单 `虚拟团队/流转/派单-DS-QA-341-独立复核-DS-DEV-358自流转目录待办盘-测试质量.md`（3,974B / MD5 `3ac3d33dc8c3bee189fd42fb4af6ebc4`）、交付 `虚拟团队/流转/交付-DS-DEV-358-自流转目录待办盘实现-开发.md`（12,169B / MD5 `64385e6b41541adf20bb550fc736ad43`）、patch `虚拟团队/流转/patch-DS-DEV-358-自流转目录待办盘实现-开发.patch`（56,779B / MD5 `d36e7bb4dbe50bd9100c409c0a5ed47c`）；回执 `orchestrator/v1/sessions/dev/DONE_DS-DEV-358.md`（2,477B / MD5 `b88a1af0e9d88e779539613e4c531b9f`），交付件与派单第三节 MD5 记录一致。
- 复跑：`git worktree add --detach /tmp/qa341_wt 7561162`；`git -C /tmp/qa341_wt apply --check <patch>` rc=0；`git apply <patch>` rc=0。
- `git status --short`：`.gitignore`、`scripts/dispatch_template.md` 修改 + `orchestrator/v1/config/cron_queue_monitor.sh.example`、`scripts/queue_monitor.py`、`scripts/queue_ticket.py`、`scripts/role_prompt.py` 新增 = **6 文件**，与交付 §一一致。

### C2 — 票生命周期（PASS）

- 复跑：`python3 /tmp/qa341_probes/probe.py`（沙箱 `/tmp/qa341_probes/q_c2`，输出 `evidence/C2.json`）。
- `init` rc=0（新建 10 个目录：五区 + `claimed/{dev,qa,de,ar}`）；`issue DS-DEV-9991`（stage=test/P1）→ `inbox/DS-DEV-9991.1.md`；`claim --role dev --claimant probe1` rc=0 → `claimed/dev/DS-DEV-9991.1.md`；构造合格 outbox 后 `seal --tid DS-DEV-9991 --stage test --repo-root /tmp/qa341_wt --baseline 7561162` rc=0 → 写 `DONE_DS-DEV-9991.md`（fm：`tid/role=dev/stage=test/attempt=1/status=done`）；`return --reason "R11 打回"` rc=0 → `inbox/DS-DEV-9991.2.md`；`claim --role dev --claimant probe2` rc=0 → `claimed/dev/DS-DEV-9991.2.md`，`attempt=2`、`claimant=probe2`、`lease_until` 在位。
- 票字段齐全：`tid/role/stage/priority/attempt/pointer/created_at/claimant/lease_until` 全在（`fields_complete=True`）。

### C3 — 并发抢票唯一性（PASS）

- 复跑：`probe.py` C3 段（`evidence/C3.json`）；两个进程同时 `claim --role dev` 同一票 `DS-DEV-9992`。
- 结果：A `rc=0`「[claim] 领到」；B `rc=0`「无任务，待命」；`claimed/dev/` 恰 **1 份**，claimant 仅一个（`B` 胜出，另一进程未拿到）。抢票唯一性成立。

### C4 — 租约与超时（PASS）

- 复跑：`probe.py` C4 段（`evidence/C4.json`）；`claimed/dev/DS-DEV-9993.1.md` 的 `lease_until` 改为 `2020-01-01T00:00:00+08:00`，连续跑 3 轮 `queue_monitor.py --no-spawn --json`。
- 结果：第 1、2 轮 `inbox=['DS-DEV-9993.1.md']`、`bad=[]`、流水 `lease_expired` count=1/2；第 3 轮 `inbox=[]`、`bad=['DS-DEV-9993.1.md']`、流水 `lease_expired` count=3 + `report_pm`「连续 3 次租约过期」。attempt 不变、不无限重排（`expire_round` 校验 `lease_until < now`，见 `queue_monitor.py:144-159`）。

### C5 — 盖章 fail-closed（PASS）

- 复跑：`probe.py` C5 段 + `probe_extra.py` C5b/C5c（`evidence/C5.json`、`evidence/extra.json`）。
- 六反例：缺件 `rc=1`/零 DONE；空文件（<200B）`rc=1`/零 DONE；首行错 `rc=1`/零 DONE；矩阵缺 `rc=1`/零 DONE；patch 失败 `rc=1`/零 DONE；`seal --stage done` `rc=1`「stage 禁写 done（fail-closed）」/零 DONE。另测**预置回执 `stage: done`**：`seal rc=1`「既有回执 stage 写成 done（禁）」/`[seal] 失败：检查未过 → 不写 DONE、不删产物`（保留原缺陷回执待 PM 处置，未签发新 DONE）。
- 正例：`seal rc=0`，DONE `stage=test`（= 票上阶段）、`status=done`；六项机械体检逐项 ✅ 并记流水 `seal`。

### C6 — 值班员四件事与排序（PASS）

- 复跑：`probe.py` C6 段 + `probe_extra.py` C6b/C6c（`evidence/C6.json`、`evidence/extra.json`、`evidence/final.json`）。
- **看待办起会话**：`--dry-run --json` 输出 `would_spawn`（plan_round 每角色每轮取排序第一张，受并发上限与冷却窗口约束），`reminders` 为「PM 有 N 件待验收」「role=dev 有 3 张票可领」等**不含单号**提醒。
- **排序**：P0 `DS-DEV-9103` 插队排 P1 之前；同 P 级按 `created_at` 先到先得（`queue_ticket.py:225-241` `order_key=(effective_rank, created_at, tid, attempt)`）；把 `DS-DEV-9003` 的 `starved` 设为 3 后，该 P2 票`effective_rank=0` 跃居 dev 首位（防饿死 3 次生效）。
- **并发上限**：`ROLE_LIMITS={"dev":1,"qa":2,"de":1,"ar":1}`；手工 claim 一张 dev 票后 dry-run 的 `would_spawn` 无 dev；手工 claim 两张 qa 票后 dry-run 无 qa（`C6c_qa_cap2`）。
- **收件盘体检 → `pm_inbox`**：合格 outbox `DS-DEV-9010.1` 跑 `--no-spawn --json` → `routed[0].ok=true`、`pm_pending=1`，写 `pm_inbox/DS-DEV-9010.md` 六字段 `单号 | 角色 | 自称结论 | 机械检查 | 改动行数 | 风险标记`（+ stage/attempt），`_log` 记 `accepted`；不合格件走 `bad/` + `rejected` + `report_pm`（`queue_monitor.py:247-310`）。

### C7 — 零误伤（PASS）

- 真实 `_queue` 目录树实测：`_state/`、`pm_inbox/`、`outbox/`、`_log/`、`bad/`、`inbox/`、`claimed/{qa,dev,ar,de}` 全部空目录（仅由 `init` 建空目录，无业务票）；`git status --short` 无 `_queue` 泄漏（`.gitignore` 已覆盖）。
- 真实目录显式 dry-run：`python3 /tmp/qa341_wt/scripts/queue_monitor.py --queue-root /home/super/workbuddy/fusion-trade/虚拟团队/流转/_queue --repo-root /home/super/workbuddy/fusion-trade --dry-run --json` rc=0，`would_spawn=[]`、`expired=[]`、`routed=[]`、`pm_pending=0`，零写入。
- 读码 grep `queue_monitor.py`：写操作仅 `_state/spawned.json`、`pm_inbox/<tid>.md`、`bad/<tid>.<attempt>.md`、`outbox` 内票移动与 DONE、`_log` 流水；**无** `00-任务闭环索引` / `05-台账` / 卡片写入，无 `PASS|FAIL|粗评|独立复核|判词` 判定，无 `issue(` 派单。

### C8 — 起会话边界（PASS）

- 复跑：`probe_extra.py` C8 段（`evidence/extra.json`）。
- 缺 `ZCODE_BIN`：`qm --json --spawn-cooldown-s 0`（env `ZCODE_BIN=""`）→ **rc=2**，`[queue_monitor] 失败：ZCODE_BIN 未设置：拒绝静默降级到 fs_queue（派单 §三.7）`，零 `spawned`。
- 假 bin 探针：`argv = ["setsid","-f","timeout","1800", <fake_zcode>, "--prompt", <prompt>, "--cwd", <repo>, "--mode", ...]`（ar 1800s）；qa 探针 timeout=3600s；prompt 文本为启动词 + 「去 `_queue` 领 `<role>` 的票」，`C8_prompt_has_tid=False`（正则 `[A-Z]{2,}-[A-Z]{2,}-\d+` 无命中），符合派单 §三.7 与协议 §九。
- `spawn_role` 写 `_state/spawned.json` 冷却台账保证幂等（`queue_monitor.py:85-106, 316-369`）。

### C9 — 零回归 / 零越权（PASS）

- 禁改域 diff：`git diff --stat HEAD -- orchestrator/v1/wakeup.py orchestrator/v1/orchestrator.py orchestrator/v1/v1bridge.py orchestrator/v1/three_read.py orchestrator/v1/state_map.py 虚拟团队/纲领/` → **空**；patch `diff --git` 仅 6 文件（`.gitignore`、`scripts/dispatch_template.md`、`scripts/{queue_ticket,queue_monitor,role_prompt}.py`、`orchestrator/v1/config/cron_queue_monitor.sh.example`），零 `data/` 零 `SL-*` 零纲领正文。
- 顶层 91 用例：`cd /tmp/qa341_wt/orchestrator/v1 && python3 -m unittest test_state_map test_sign_gate test_done_guard test_claims_356 test_levels_356 test_structure_gate_356` → `Ran 91 tests in 1.112s / OK`（rc=0）。
- `tests` discover 全量 A/B 对照：基线 `/tmp/qa341_base`（7561162 未打 patch）`Ran 448 tests / FAILED (failures=5, errors=1)`；+patch `/tmp/qa341_wt` `Ran 448 tests / FAILED (failures=5, errors=1)`，**失败集完全一致、零新增失败**（环境性：`FT_ZCODE_MODE=host` 下 `test_zcode_adapters` 若干用例 + 缺 `test_ds_dev_354_stage` 模块，基线即存在；证据 `evidence/base_discover.err` vs `evidence/wt_discover.err`）。

## §二 与协议 v1 §一–§十 逐条对照（落点函数 / 参数）

| 协议条 | 要求 | 落点（函数 / 参数） | 判定 |
|---|---|---|---|
| §一 目录结构 | `_queue` 六区 + `claimed/<role>` + `_state/`，不进 git | `queue_ticket.py:Queue.dirs()`、`REPO_ROOT/_queue`、`.gitignore` | ✅ |
| §二 票格式 | 七字段索引 + 不复制规则 | `queue_ticket.py:cmd_issue`（fm：tid/role/stage/priority/attempt/pointer/created_at/created_by/starved；body 指 `pointer`） | ✅ |
| §三 领取 | `os.replace` 原子抢票、claimant + `lease_until=now+2h`、领不到打印待命退出、3 次过期进 `bad/` | `queue_ticket.py:cmd_claim`（`LEASE_HOURS=2.0`）、`queue_monitor.py:expire_round`（`EXPIRE_LIMIT=3`）；`cmd_expire` 见 K-2 | ✅（K-2） |
| §四 交货 | outbox 放交付+patch+回执，`seal` 通过才写 DONE，DONE `stage`=票上阶段禁写 done | `queue_ticket.py:cmd_seal` / `check_delivery` / `_check_receipt` | ✅ |
| §五 值班员四件事 | 看待办 / 看超时 / 看结果 / 记流水；机械体检 7 项；不判内容 | `queue_monitor.py:plan_round` / `expire_round` / `route_round` / `run_round`；`queue_ticket.py:check_delivery`；禁改路径体检项见 K-1 | ✅（K-1） |
| §六 PM 验收 | `pm_inbox` 六字段摘要；值班员不写索引/台账/卡片、不判 PASS/FAIL、不派单 | `queue_monitor.py:_summary_fields`（单号/角色/自称结论/机械检查/改动行数/风险标记）、`route_round`；读码 grep 零命中 | ✅ |
| §七 并发与顺序 | dev1/qa2/de1/ar1；P0 插队 → 同 P 级 `created_at` FIFO；防饿死 3 次；3 次退回停单 | `queue_ticket.py:ROLE_LIMITS` / `PRIORITY_RANK` / `effective_rank` / `order_key`；`queue_monitor.py:plan_round` | ✅ |
| §八 提醒 | 提醒不带单号，事实源=目录 | `queue_monitor.py:run_round` reminders、`role_prompt.py:build_prompt` | ✅ |
| §九 进程边界与超时 | `setsid`+`timeout`（3600/1800）、env `ZCODE_BIN`、不写看门狗、记一行 `timed_out` | `queue_monitor.py:spawn_role`（`ROLE_TIMEOUT`）；超时归 `expire_round` + `lease_expired`/`report_pm`；独立 `timed_out` 行见 K-3 | ✅（K-3） |
| §十 验收标准 | 彩排四例（抢票/挂死/缺件/退回）机械层均已沙箱复跑；10 张真单统计属上线彩排范围，本单只读不跑真单 | C3（抢票）、C4（挂死回盘/3 次 bad）、C5（缺件进 bad）、C2（退回 attempt+1）；`_log` 流水齐 | ✅（机械层） |

## §三 三必答声明

> 数据口径声明：本报告全部结论基于 `/tmp/qa341_wt`（`7561162` + 交付 patch）与 `/tmp/qa341_base`（`7561162` 未打 patch）两独立 worktree、以及 `/tmp/qa341_probes` 沙箱自造票/交付件的独立实测；生产 `data/` 库、`虚拟团队/流转/_queue` 业务票与 git 索引均未写、未改、未提交。

> 指标来源声明：C1–C9 判据取自 `派单-DS-QA-341` §一与 `协议-自流转目录待办盘-v1-PM.md` §一–§十；91 用例与 448-test discover 数字取自 `python3 -m unittest` 实跑输出（`evidence/wt_top91.err`、`evidence/base_discover.err`、`evidence/wt_discover.err`）；MD5 取自 `md5sum` 实跑。

> 未成交·未执行记录声明：未在真实 `_queue` 发票 / claim / seal / return；未执行真会话彩排（协议 §十 10 张真单统计待 PM 上线彩排）；未跑 `git add` / `git commit` / `git push`；未改索引、台账、派单、交付件或任何代码。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `git worktree add --detach /tmp/qa341_wt 7561162 && git apply --check/apply <patch>` + `md5sum` 三件 | apply_check rc=0 / apply rc=0 / 2 M + 4 ?? = 6 文件；交付 md5 `64385e6b41541adf20bb550fc736ad43`（与派单登记一致） | 本报告 §一 C1；`/tmp/qa341_wt` | 2026-12-24 08:46 | — | patch `d36e7bb4dbe50bd9100c409c0a5ed47c` |
| E2 | `python3 /tmp/qa341_probes/probe.py`（C2/C3） | init→issue→claim→seal→return→claim(attempt=2) 全 rc=0，字段齐全；并发两进程 claimed 恰 1 份 | `/tmp/qa341_probes/evidence/C2.json`、`C3.json` | 2026-12-24 08:48 | 见目录 | 见目录 |
| E3 | `probe.py`（C4/C5）+ `probe_extra.py`（C5b/C5c） | 3 轮过期 → 第 3 轮进 `bad/`+`report_pm`；六反例全 rc≠0 零 DONE，正例 rc=0 DONE `stage=test` | `evidence/C4.json`、`C5.json`、`extra.json` | 2026-12-24 08:48 | 见目录 | 见目录 |
| E4 | `probe.py`（C6）+ `probe_extra.py`（C6b/C6c）+ `probe_final.py` | P0 插队/starved=3 跃首/dev1 qa2 并发上限/pm_inbox 六字段；真实 `_queue` dry-run 零写、grep 零越权 | `evidence/C6.json`、`extra.json`、`final.json` | 2026-12-24 08:49 | 见目录 | 见目录 |
| E5 | `probe_extra.py`（C8）+ `cd /tmp/qa341_wt/orchestrator/v1 && python3 -m unittest test_state_map ...` + 基线/补丁 discover A/B | 缺 env rc=2；setsid+timeout 3600/1800 + 无单号 prompt；91 tests OK；448 tests 基线/补丁同失败集（5F/1E）零回归 | `evidence/extra.json`、`wt_top91.err`、`base_discover.err`、`wt_discover.err` | 2026-12-24 08:50 | 见目录 | 见目录 |

## §四 CAVEAT 登记

- **K-1（P2，协议 §五 体检项缺口）**：协议 §五机械体检表最后一行「是否新增改动了 `data/`、`SL-*`、纲领正文（grep 路径）」在 `queue_ticket.py:check_delivery` 中**未实现**（实装 6 项 + 交付目录存在，缺禁改路径提示；`pm_inbox` 六字段摘要亦无该栏）。非阻断：协议 §五明确「体检只报不判」，PM 仍按现行提交纪律点名 add；建议后续单补齐该 grep 项，或 PM 在验收时显式确认本版不做。
- **K-2（P3，CLI 越权风险）**：`queue_ticket.py:cmd_expire`（第 634–656 行）docstring 写「claimed 中 `lease_until < now`」，但代码未校验 `lease_until`，直接调用 `expire` 子命令可提前回盘未过期票；监控实际超时路径 `queue_monitor.py:expire_round`（第 144–159 行）**已校验**，协议 §三 路径不受影响。建议后续单在 `cmd_expire` 补 `lease_until < now` 守卫。
- **K-3（P3，协议 §九 流水字段）**：协议 §九「值班员只记一行 `timed_out`」未单独落 `timed_out` 事件；实际由 `spawn`（含 argv/timeout）+ `lease_expired` + `report_pm` 流水承载，取证信息不缺但事件名不一致。
- **K-4（基线环境，非本单缺陷）**：`tests` discover 全量在基线 `7561162` 与 +patch 均 448 tests / 5 failures / 1 error（`FT_ZCODE_MODE=host` 环境 + 缺 `test_ds_dev_354_stage` 模块）；两者失败集完全一致，零回归。顶层 91 用例套件绿。

---

*测试/质量 · 2026-12-24 · DS-QA-341 · R11 独立复核报告（C1–C9 全过，PASS_WITH_CAVEAT）*
