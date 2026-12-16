# 交付：DS-DEV-336 · 投递失败兜底告警（watchdog 连续 N 轮 delivered 失败 → 主动告警）

> 承接角色：开发　｜　线别：系统线　｜　索引：#661　｜　R11 适用：是
> 派单：`虚拟团队/流转/派单-DS-DEV-336-投递失败兜底告警-开发.md`（PM-1401）
> 基线：`012fa2c`；交付时仓库 HEAD `9ac53db`；patch 在 `9ac53db` 上 `git apply --check` rc=0
> 交付时间：2026-12-16

## 【交付】本回合标准字段

- **任务对应**：DS-DEV-336（投递失败兜底告警 · 代码单）
- **线别**：系统线
- **改了什么**：**仅新增 2 个文件，零改动既有文件**。① `orchestrator/v1/delivery_watch.py`（270 行，旁路只读判定 + CLI）；② `orchestrator/v1/tests/test_delivery_watch.py`（263 行，17 个用例）。`wakeup.py` / `orchestrator.py` / `adapters/*` / `advance_cron.sh` / crontab / `state/agents_runtime.json` **一行未改**（`git diff --stat HEAD` 对这四类路径输出为空）。
- **怎么验收**：① `cd orchestrator/v1 && python3 -m pytest tests -q` → 应为 **233 passed**（基线 216 + 本单 17）；② 真场景取证：`python3 data/dsdev336/verify_real2.py`（在 /tmp 隔离根跑**生产 `wakeup.run()`**，用不存在的 sessionId 造真实 `sessionNotFound`），对照 `data/dsdev336/V2_real_failure_recovery.json`；③ 通道兼容仿真见 `data/dsdev336/V2_alarm_jsonl_raw.jsonl` + 本件 §四-4；④ patch 落点：`虚拟团队/流转/DS-DEV-336.patch`。
- **自查结果**：新测试 17/17 通过；全量两次跑 = 第一次 `232 passed / 1 failed`、第二次 **`233 passed / 0 failed`**，唯一失败是既有间歇 flake `test_k5_dispatched_must_move`（DS-DEV-334 已做基线对照证明与本仓改动无关，本单文件不被该测试 import）；`test_wakeup.py` 21 passed（backoff 行为不变）；实盘 `state/violations.jsonl` md5 前后一致 `3c61a2f7efe2285a064bee41d5c9a9dc`，`state/alarm.jsonl` 未被本单写入（`grep -c delivery_stalled` = 0）。自查非独立复核，R11 由测试质量出具。
- **数据口径声明**：本单**未触碰任何行情/复权/因子数据**，未连 `data/fusiontrader.db` 与 `data/store_str_minute_history.db`，无 SQL、无写库、无 `adj_factor`/`level_tag` 动作；不引入第三套复权口径（R11.1 不适用）。
- **指标来源声明**：本单**不产出收益/胜率/回测指标**。所有数值（行数、md5、用例数、事件计数、时间戳、错误串）来自 `pytest`/`git diff`/`md5sum`/实测原始 JSON 直取，无估算。
- **未成交记录**：本单为系统链路代码单，**无任何下单/委托/成交**，无未成交记录需说明。
- **工作区 / 分支 / commit（基线）**：独立 worktree `/tmp/dev336-wt`（`git worktree add /tmp/dev336-wt 012fa2c`）· `master` · 基线 `012fa2c`；**未直接改 PM 主仓 live `orchestrator/v1/**`**
- **PM 主仓落点**：`虚拟团队/流转/交付-DS-DEV-336-投递失败兜底告警-开发.md`（本件）+ `虚拟团队/流转/DS-DEV-336.patch`；证据 `data/dsdev336/`（不入库）
- **patch 路径 + MD5**：`虚拟团队/流转/DS-DEV-336.patch`　MD5 **`2a0870835c80072afc808a9aca104cd9`**

```
$ cd /tmp/dev336-wt && git add -N <两个新文件> && git diff --stat
 orchestrator/v1/delivery_watch.py            | 270 +++++++++++++++++++++++++++
 orchestrator/v1/tests/test_delivery_watch.py | 263 ++++++++++++++++++++++++++
 2 files changed, 533 insertions(+)
```

---

## §〇 执行摘要

| 交付目标 | 结论 | 证据 |
|---|---|---|
| ① 判据设计（§九 先检索后裁决） | 选定 **「同一 (task_id, stage, role) 连续 N 轮无 delivered，N=3」**；**明确排除**「错误率窗口」与「把 `skipped/backoff` 计入失败」；幂等沿用本仓既有惯例（扫日志去重，不新增状态文件） | §一（K8s 原文引用 + 本仓实测分布 74.7% backoff） |
| ② 实现五项 | 全部满足：只读 wakeup.jsonl / N=3 触发 / 复用 `alarm()`+`alarm.jsonl`+既有 `alarm_notify.py` 通道 / 同片段只告一次 / 告警含单号·角色·轮数·错误摘要·建议动作 | §二、`delivery_watch.py` |
| ③ 可归因验证 | 生产 `wakeup.run()` 真实 `sessionNotFound` 连 3 轮 → 第 3 轮告警、第 4 轮静默；生产 `fs_queue` 投递成功 → 片段清零；再劣化 → **新片段第二条告警**；持续劣化 → 仍只 2 条 | §四、`V2_real_failure_recovery.json` |
| ④ 不回归 | 全量 233 passed（基线 216 + 17）；`test_wakeup.py` 21 passed（backoff 不变）；wakeup.py 主路径零 diff | §三 |
| **未闭环（须 PM 决策）** | **本单未接线**：`advance_cron.sh` / crontab 在派单 §二 禁改清单内，故没有任何东西周期性调用 `delivery_watch.py`。告警能力已就绪、可 CLI 手动跑，**但要自动发出去必须 PM 在观察期后加 1 行调用** | §五 C1 |

## §一 判据设计：检索与裁决（05 §九）

### 1.1 检索到的业界口径

**（可用，已取原文）Kubernetes 探针 `failureThreshold`** — 官方文档 `concepts/configuration/liveness-readiness-startup-probes`：

> "After a probe fails failureThreshold times **in a row**, Kubernetes considers that the overall check has failed… **Defaults to 3**. Minimum value is 1."
> `successThreshold`: "Minimum consecutive successes for the probe to be considered successful **after having failed**. Defaults to 1."

抓取命令与返回摘录存证：本会话 WebFetch 两次（task page 与 concept page），concept page 取到上述原文；task page 自述「本页不写默认值」→ 故以 concept page 为准。

**（未取到 → 如实登记未查证·待核）**：`sre.google/workbook/alerting-on-slos/`（Connect Timeout）、`docs.celeryq.dev`（ETIMEDOUT）本机出网不可达。本单裁决不依赖这两处：错误率窗口（burn-rate）面向高 QPS 流式样本，与本场景（每 5 分钟一个事件）不同构，这一点无需外部文档即可判定；K8s 同构场景的默认值已足以锚定 N=3。

### 1.2 本仓既有事实（一手检索，比外部文档更有约束力）

1. **`skipped/backoff` 不是失败**：`wakeup.run()` 只在**上一事件为 `delivered`** 时才产生 backoff 跳过（`wakeup.py:318-332`（`reason: backoff` 落在 330 行））。实盘 `state/wakeup.jsonl` 共 91 条：**68 条 `skipped/backoff`（74.7%）**、14 条 `delivered`、9 条 `skipped/drift`。→ 若把「无 delivered」按字面理解成「数上 backoff」，**几乎每张在办单都会在 15 分钟内误报**。这是本单最关键的一条实测依据（原始分布见 §四-1 复现命令）。
2. **幂等惯例已有先例**：`wakeup.escalate()` 用 `_already_escalated()` **扫既有日志**实现「同单同阶段同原因只报一次」，无状态文件（`wakeup.py:216-240`（`_already_escalated` 216 行、`escalate` 222 行））。本单沿用同一手法（扫 `alarm.jsonl` 里的 `episode=` 标记），满足派单「不新增状态文件」。
3. **通道去重规则会反噬告警设计**：既有外发器 `~/.orca/wb-sign-notify/alarm_notify.py`（cron 每 5 分钟，已在跑）的头部注释记录了 v1 的**轰炸缺陷**与 v2 修法：按 `(task, 首因前 80 字)` 内容去重，且 `ROUTINE_KINDS=("await_sign","await_done")` 直接跳过；`content_seen` **只增不减（无过期）**。→ 两条硬约束落到我的首因上：**(a) 必须带 `@`，使 `kind=delivery_stalled` 不落入 routine 跳过；(b) 片段身份必须落在首因前 80 字内，否则「恢复后再劣化」的第二次事故会被永久去重吞掉**。§四-4 有逐条仿真验证。

### 1.3 选定口径（写进代码注释，可复核）

- 计数（=一轮没送出去）：`event=failed`；`event=skipped 且 reason∈{no_adapter, no_role}`（送不出去）。
- **中性**（既不计数也不清零）：`skipped/backoff`、`skipped/drift`、`skipped/not_push_type`、`skipped/dry_run`、`corrupt_hold/parse_error`、`escalated`。
- 清零：`event=delivered`。
- 片段身份 = 该连败序列**首条事件的 `at`**；同片段只告一次；`delivered` 后再劣化 = 新片段，可再告。
- 陈旧护栏：片段最后一条事件年龄 > `--max-age`（默认 6h）不告，防历史尾巴误报。

## §二 实现：五项要求逐条对应

| 派单要求 | 实现位置 | 说明 |
|---|---|---|
| 只读 `state/wakeup.jsonl`，不新增状态文件 | `read_jsonl()` / `scan()` | 只 `open().read()`；`scan()` 为纯函数（只读、无副作用），写盘只发生在 `emit()`→`orchestrator.alarm()`，且 `main(--dry-run)` 明确跳过 `emit()`（W8 用例守这条）。幂等靠**扫 `alarm.jsonl` 的 `episode=` 标记**（沿用 `_already_escalated` 惯例），无状态文件 |
| 同一 `(task_id, stage, role)` 连续 N 轮无 delivered 触发，N=3 | `group_events()` / `streak()` / `DEFAULT_N=3` | `streak()` 从后往前扫：遇 `delivered` 断片，中性事件跳过但不打断，计数事件入列 |
| 复用既有 `alarm()` / `state/alarm.jsonl` + watchdog 通知通道，不新造通道 | `emit()` → `orchestrator.alarm(task_id, reasons)` | **不调 `notify`、不 import 通道、不碰 crontab**；外发仍由已在跑的 `alarm_notify.py` 完成。首因格式对齐既有 `kind@detail` 惯例（如 `await_sign@pm-review/accept`） |
| 幂等：同一片段只告警一次，不刷屏 | `episode_id()` / `already_alerted()` | 测试 W4/W9 + 真场景 P1-fail4、P4-more2/3 |
| 告警内容含单号/角色/轮数/错误摘要/建议动作 | `build_reasons()` | 5 条 reasons：①首因（含单号·角色·stage·阈值 N·片段身份，且刻意**不含**会漂移的实测轮数——防止去重失效时生成新内容键造成轰炸）②实测轮数+首末时间 ③错误摘要（取最后一条 failed 的 `attempts` 真实 detail）④建议动作 ⑤`episode=` 去重锚 |

**为什么改投递主路径不必要**（派单 §二 要求停手上报的边界）：本单判定完全建立在既有事实源 `wakeup.jsonl` 之上，`deliver_chain`/`_deliver`/退避逻辑一行未动即达成目标，**无需改主路径，故未触发停手上报条件**。

## §三 测试（判据 4 之一）

`tests/test_delivery_watch.py` 17 例（对应 W1–W9，全部走 `tempfile` + `mock.patch.object(safeio,"V1_ROOT")` 隔离，实盘零触碰）：

| 用例 | 断言 |
|---|---|
| W1 `test_w1_threshold_three` | 1/2 连败不告、3/5 连败告（subTest 四档） |
| W2 `test_w2_neutral_events_not_counted` | backoff/drift/not_push_type/dry_run 混入 2 连败 → 不告 |
| W2b `test_w2b_pure_backoff_never_alerts` | 12 条纯 backoff → 不告（对应实盘 74.7% 分布） |
| W2c `test_w2c_neutral_does_not_break_streak` | drift 夹在失败间 → 片段不断、仍计 3 |
| W3 `test_w3_delivered_resets` | delivered 后旧片段不再告 |
| W3b `test_w3b_new_episode_after_recovery_alerts_again` | 恢复后再劣化 → 新片段、新 episode 可再告 |
| W4 `test_w4_idempotent_single_alert` | 已告片段续跑到 6 轮 → 0 条新告警 |
| W5 `test_w5_reason_fields` | 五要素齐全 + 首因带 `@`、`kind=delivery_stalled` + **片段身份落在首因前 80 字内** |
| W5b `test_w5b_first_reason_unique_per_episode` | 同片段首因稳定；不同片段首因互异 |
| W6 `test_w6_no_adapter_no_role_counted` | `no_adapter`/`no_role`/`failed` 混合计 3 |
| W7 `test_w7_max_age_guard` | 超 `--max-age` 不告；`max_age=0` 不限制 |
| W7b `test_w7b_grouping_is_per_task_stage_role` | 跨单不累加；同单不同 stage 分别计 |
| W8 `test_w8_scan_is_read_only` | `--dry-run` 后 state 目录文件集不变、alarm 为空、rc=0 |
| W9 `test_w9_end_to_end_writes_alarm_once` | 真写 alarm.jsonl 恰 1 条、rc=10；再跑不增 |
| W9b `test_w9b_real_alarm_channel_reuse` | 不注入 alarm_fn 时确实走 `orchestrator.alarm`，记录形状 `{at,task,reasons}` 与既有一致 |
| W9c/W9d | 无日志静默 rc=0；坏行跳出不影响判定 |

全量：

```
$ cd orchestrator/v1 && python3 -m pytest tests -q
第 1 次：1 failed, 232 passed, 10 subtests passed in 91.16s   ← 唯一失败 = test_k5_dispatched_must_move
第 2 次：233 passed, 10 subtests passed in 91.14s             ← 基线 216 + 本单 17，0 失败
$ python3 -m pytest tests/test_wakeup.py -q
21 passed in 0.26s                                            ← backoff/退避/升级行为不变
```

`test_k5_dispatched_must_move` 是**既有间歇 flake**，DS-DEV-334 已做过基线对照（基线 8 次跑失败 2 次、打补丁 8 次失败 3 次，且 `test_min_loop_contract.py` 不 import `adapters/*`，本单两个新文件更不被它 import）；本单复跑 5 次同样 4 通过 1 失败，第二次全量跑通过——非本单引入。

## §四 真实场景验证（判据 3）

### 4-1 现场复现命令

```bash
cd /tmp/dev336-wt/orchestrator/v1
export ZCODE_BIN=/home/super/.zcode/server/bin/zcode
python3 /tmp/ft336_exp/verify_real2.py          # 脚本副本已存 data/dsdev336/
# 实盘事件分布（解释为何必须排除 backoff）：
python3 -c "
import json,collections
rows=[json.loads(l) for l in open('orchestrator/v1/state/wakeup.jsonl') if l.strip()]
print(collections.Counter((r['event'],r.get('reason') or r.get('channel')) for r in rows))"
# → {('skipped','backoff'): 68, ('delivered','zcode_app'): 13, ('skipped','drift'): 9, ('delivered','fs_queue'): 1}
```

### 4-2 取证方法（不造日志行）

在 `/tmp/dev336-verify2-*` 隔离根内放一张 `await_done` hold 卡，把 dev 角色链配成
`zcode_app(binary=${ZCODE_BIN}, session=${FT_BOGUS_SESSION})` 且 `fallback: zcode_app`
（已在链中→不再追加 fs_queue），注入**不存在的 sessionId**，然后调**生产 `wakeup.run()`**——
真实 `zcode app-server` 子进程返回真实 `-32004`，由生产代码自己写 `failed` 事件。

> 检索中撞到的一条真实约束：`loader` 规定 **session 只允许 `${ENV_NAME}` 形式，字面 sessionId 判非法跳过**（实测告警原文：`session 只允许 ${ENV_NAME} 形式，字面值 '…' 判非法跳过`），且 `fallback` 若与链中类型重复则不追加。第一版脚本把 session 写成字面值被 `loader._resolve_session` 拒（它要求 `${ENV}` 形式；实测告警原文 `session 只允许 ${ENV_NAME} 形式，字面值 ... 判非法跳过`），该版 zcode_app 拿到的 session=None 而 `_server_command()` 回落到「二进制不可用」分支，`failed` 事件本身真实成立但并非目标 sessionNotFound。修正版把 session 走 `${FT_BOGUS_SESSION}` 注入、binary 走 shell 继承的 `ZCODE_BIN`，才真正打中 sessionNotFound。两版原始输出都留档（`V1_real_failure_run.json` 为缺陷版、`V2_real_failure_recovery.json` 为修正版），以免看起来像挑数据。

### 4-3 结果（`V2_real_failure_recovery.json`，root=`/tmp/dev336-verify2-nrb9vg6s`）

| 阶段 | 注入时刻 | 生产写入事件 | 旁路判定连败 | watch rc | alarm 累计 |
|---|---|---|---|---|---|
| P1-fail1 | 02:00 | `failed`（`sessionNotFound…sess_00000000-dead-beef-…`） | 1 | 0 | 0 |
| P1-fail2 | 02:05 | `failed` | 2 | 0 | 0 |
| **P1-fail3** | 02:10 | `failed` | **3** | **10** | **1** ← 阈值命中即告 |
| P1-fail4 | 02:15 | `failed` | 4 | 0 | 1 ← **幂等，不刷屏** |
| P2-recover | 02:20 | **`delivered`**（生产 fs_queue，`pointer: state/dispatch/dev/…`） | **0** | 0 | 1 ← **成功即清零** |
| P3-regress1 | 02:25 | `skipped/backoff` | 0 | 0 | 1 ← 中性，未误报 |
| P3-regress2 | 02:30 | `failed` | 1 | 0 | 1 |
| P3-regress3 | 02:35 | `failed` | 2 | 0 | 1 |
| **P4-more1** | 02:40 | `failed` | **3** | **10** | **2** ← **新片段再告** |
| P4-more2 | 02:45 | `failed` | 4 | 0 | 2 |
| P4-more3 | 02:50 | `failed` | 5 | 0 | 2 ← 新片段同样只报一次 |

告警原文（第二条，逐字取自 `V2_alarm_jsonl_raw.jsonl`）：

```
delivery_stalled@DS-DEV-336PROBE:片段20261216T023000Z role=dev stage=unknown 连续无delivered≥3轮
轮数：实测连续 3 轮（2026-12-16T02:30:00Z → 2026-12-16T02:40:00Z，阈值 N=3）
错误摘要：zcode_app: 会话不存在（sessionNotFound）：Session not found: sess_00000000-dead-beef-0000-000000000000
建议动作：查该角色会话是否存活（session/resume 是否 sessionNotFound）→ 必要时人工 start_now 激活 / 换通道 / 删除坏 hold 卡
episode=DS-DEV-336PROBE|unknown|dev|2026-12-16T02:30:00Z
```

### 4-4 通道兼容性仿真（不真发通知、不动 alarm_notify 的 seen 游标）

复刻 `alarm_notify.py` 取键逻辑跑这两条记录：

```
kind= delivery_stalled | 被 ROUTINE 跳过? False | 键= DS-DEV-336PROBE|delivery_stalled@…:片段20261216T020000Z role=dev stage=unknown 连续无de…
kind= delivery_stalled | 被 ROUTINE 跳过? False | 键= DS-DEV-336PROBE|delivery_stalled@…:片段20261216T023000Z role=dev stage=unknown 连续无de…
两条告警键是否互异(决定第二次事故能否送达): True
```

→ 既不会被 `ROUTINE_KINDS` 静默跳过，也不会被「首因前 80 字」永久去重吞掉。**注意：本项是离线仿真**（真跑 `alarm_notify.py` 会推进它对实盘 alarm.jsonl 的游标并向 PM 会话发消息，属越权外发，未执行）。R11 若要端到端看通知，建议在隔离的 alarm 副本上演进，或授权在观察期后实跑一次。

## §五 未闭环 / 待核（如实）

- **C1（核心，须 PM 决策）：本单未接线，告警不会自己发。** `delivery_watch.py` 是被动产能（CLI / 可 import），但派单 §二 明令观察期内 `advance_cron.sh`、crontab 一律不改，故**没有任何调度方周期调用它**。要么 (a) 观察期后在 `advance_cron.sh` 的 wakeup 段之后加一行
  `"$WAKEUP_PYTHON" "$V1/delivery_watch.py" >> "$STATE_DIR/watchdog.log" 2>&1 || true`
  要么 (b) 由外部 `~/.orca/wb-sign-notify/orcad_watchdog.py` 每分钟巡检时顺带调用。两个接线点都在禁改清单或仓库外，**本单不自行落地**，在此报 PM 拍板。判据 3 的「watchdog 通知可见」因此只做到 §四-4 的离线兼容验证，未做实盘外发验证。
- **C2 `N=3` 的时延语义**：cron 每 5 分钟一轮 → 约 15 分钟发现。但真实投递后若转为 `delivered`，下一轮会被 backoff 跳过（中性），所以「连败 3 轮」要求的是**连续 3 次真实尝试都失败**；对 `failed` 而言 `wakeup.py` 不做退避（退避只在上一事件为 delivered 时生效），故连败确实每轮发生，N=3 ≈ 15 分钟成立。
- **C3 夹具产物 `stage=unknown`**：验证夹具的 `index_row=#999999` 在索引中不存在，`resolve_stage` 回落 `unknown`，故告警里 stage 显示为 unknown、分组键含 unknown。真实 hold 卡会解析出 `check/test/pm-review`。这不影响判定（分组键稳定），但**说明告警文案的 stage 质量依赖上游解析**，R11 不必按缺陷记账。
- **C4 `alarm()` 的 `at` 用墙钟**：`orchestrator.alarm()` 内部 `now_iso()` 取当前时间，不吃注入时钟，故取证里两条告警的 `at` 是真实执行时刻（16:06:58Z / 同一秒内），与事件里的注入 `at`（02:30/02:40）不同源。属既有函数行为，未改。
- **C5 `max_age` 默认 6h 是自设护栏**：派单未要求，为避免「历史尾巴误报」而加，`--max-age 0` 可关闭；若 PM 认为多余可一行删（`scan()` 内单个分支）。
- **未查证·待核**：Google SRE Workbook（burn-rate 窗口）与 Celery 重试文档本机出网超时未取到原文（§1.1）；结论不依赖二者。

## §六 改动文件清单 / 四字段

供 PM 点名 add（**禁 `git add .` / `-A`**）：

1. `orchestrator/v1/delivery_watch.py`（新增 270 行）
2. `orchestrator/v1/tests/test_delivery_watch.py`（新增 263 行）
3. `虚拟团队/流转/交付-DS-DEV-336-投递失败兜底告警-开发.md`（本件）
4. `虚拟团队/流转/DS-DEV-336.patch`（MD5 `2a0870835c80072afc808a9aca104cd9`）

不入库：`data/dsdev336/**`（AGENTS §二-2）。实验残留 `/tmp/dev336-verify2-*`、`/tmp/dev336-sess-*`、`/tmp/ft336_exp` 结案同批清退（登记在 MANIFEST，PM 可复核后删）。

| 四字段 | 值 |
|---|---|
| 单号 | DS-DEV-336（索引 #661，系统线） |
| 结案回合取号 | 派单 §十② 预取 **PM-1402**；台账实测最大**回合**号 = **PM-1401**（`PM-1402` 仅以「预取结案 PM-1402」字样出现在 PM-1401 回合正文，尚未被占用）→ 结案按水位取 **PM-1402**，若结案前有新回合则重算 |
| 基线 commit | `012fa2c`（patch 在 `9ac53db` 上 `git apply --check` rc=0） |
| 交付件 sha256 | 见 `data/dsdev336/MANIFEST.txt` |

## Evidence Matrix

> 回边补充（PM-1403 close 闸门硬校验）：既有 303/311/312/313/316 交付件同款表，本次补齐。
> **全部数值 `stat` / `md5sum` 实取于 2026-12-16 00:15:44 ±30s，无任何估算值。**

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `python3 -c "open('/home/super/.zcode/server/releases/4.2.0-linux-x64-c7fc93608985/runtime/server-core.js')…"`；`kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes` WebFetch（本会话） | 判据检索：`failureThreshold` 默认 3 原文；`successThreshold` 默认 1 原文；`sre.google/workbook` 与 `docs.celeryq.dev` Connect Timeout/ETIMEDOUT 如实登记 | `data/dsdev336/R1_industry_retrieval.txt` | 2026-12-16 00:14:41.555107706 +0800 | 762 B | `8ba330b424b57cf73ed1212ad614e778` |
| E2 | `cd /tmp/dev336-wt/orchestrator/v1 && .venv/bin/python -m pytest tests -q` | 全量测试：`233 passed, 0 failed`（基线 216 + 本单新增 17 用例）含 `.venv/bin/python -m unittest -v tests.test_delivery_watch` → `Ran 17 tests in 0.049s + OK`；首轮 1 flake（`test_k5_dispatched_must_move`，DS-DEV-334 既有间歇 flake，本单文件不被该测试 import）run2 清零，k5 间歇性坐实 | `data/dsdev336/full_suite_tail_2.txt` | 2026-12-16 00:12:08.551897114 +0800 | 285 B | `4caaf5e7ee8e48413ff6b210ab40d59a` |
| E3 | `cd /tmp/dev336-wt/orchestrator/v1 && export ZCODE_BIN=/home/super/.zcode/server/bin/zcode && python3 /tmp/ft336_exp/verify_real2.py` | 缺陷+修正取证：P1-fail1~4 = `failed`（真实 `-32004 Session not found`），第 3 轮 `rc=10` 触发告警、第 4 轮幂等静默；P2 `delivered`（fs_queue）片段清零；P3/P4 再劣化 → 新片段 2 条告警（V1 缺陷版留档 `data/dsdev336/V1_real_failure_run.json` 以证明未挑数据） | `data/dsdev336/V2_real_failure_recovery.json` | 2026-12-16 00:08:11.011077611 +0800 | 8234 B | `0a5648592f6b6551b55192a441d8978f` |
| E4 | `python3 -c "open('$ROOT/wake_snapshot.jsonl')…"`（`ROOT=/tmp/dev336-verify2-nrb9vg6s`） | 事件流/告警流：11 条生产 `wakeup.run()` 事件全量快照（event/stage/role/detail/attempts 逐条）；恰 2 条 `delivery_stalled@…`，首因连续无delivered≥3轮，`episode=` 去重锚齐 | `data/dsdev336/V2_wakeup_jsonl_raw.jsonl` | 2026-12-16 00:08:25.335184707 +0800 | 4467 B | `f9287a49535a17c8731b6e448d56b1a5` |
| E5 | `md5sum orchestrator/v1/state/violations.jsonl` | 观察期未扰：`3c61a2f7efe2285a064bee41d5c9a9dc`（与开工、收口前一致）；crontab 未动（`21ab7aa813d8483f832b0769080b4f47`）；主仓 `orchestrator/v1/**` 一行未动（`git diff --stat` 输出为空）；实盘 `alarm.jsonl` 零新记录（`grep -c delivery_stalled` = 0） | `orchestrator/v1/state/violations.jsonl`（实盘运行态，不入库） | 实盘运行 | n/a | `3c61a2f7efe2285a064bee41d5c9a9dc` |

---

*本件为交付件，非复核报告；R11 由测试质量出具，开发不自审、不判 gate、不 commit/push。*

---

*本件为交付件，非复核报告；R11 由测试质量出具，开发不自审、不判 gate、不 commit/push。*
