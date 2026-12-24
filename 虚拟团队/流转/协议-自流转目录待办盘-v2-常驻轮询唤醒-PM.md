# 协议 · 自流转目录待办盘 v2 · 常驻会话轮询唤醒 · PM

> **版本**：v2（**已获用户批准 2026-12-24，立单实施 DS-DEV-361 / #706**）｜**出具**：PM｜**回合**：PM-1596｜**日期**：2026-12-24
> **v1**：`协议-自流转目录待办盘-v1-PM.md`（DS-DEV-358 已交付工具，DS-QA-341 已复核）
> **v2 改什么**：只改**唤醒方式**。票的格式、领取、租约、交货、盖章、体检、PM 验收——全部沿用 v1，一字不改。
> **拍板依据（用户 2026-12-24）**：「允许角色的常驻会话（开着的 GUI 窗口）定时自动去读待办盘」

---

## 〇、为什么改（实测依据，不凭印象）

| 事实 | 出处 |
|---|---|
| `zcode_app` 常驻通道累计 **715 次 `turn_killed`**，原因全是 `Session runtime is not ready` | `state/wakeup.jsonl` 全量统计 |
| `zcode_oneshot` 一次性会话跑多步任务会撞 `'array' not in 'string'`（API 400）或挂死，**只留派单复制品当交付件** | DS-DEV-359 两次（10:05/12:55）、DS-DEV-360 一次（14:15），PM 亲核 |
| 骨架假件触发 `no_receipt_but_artifact` 守卫，**永久卡死该单**，需 PM 手工删件 | 同上，PM-1593/PM-1595 |
| **但**：2026-12-24 15:4x 实测，对已注册的常驻会话发 `session/resume` + `session/send`，`de` 角色**成功**（`accepted: true`），`qa`/`ar`/`supervisor`/`guardian` 也能 resume | PM 探针 `/tmp/sessprobe/`（脚本已删，输出留存于本回合） |
| 同一次探针：`pm` 与 `dev` 两个会话 `resume` **20s 超时** | 同上 |

**结论**：一次性 spawn 这条路不稳；**向已常驻的会话投一条通用轮询消息**这条路当下可用。v2 就建在这上面。

---

## 一、v2 与 v1 的唯一差别

| | v1（已交付） | **v2（本草案）** |
|---|---|---|
| 谁去干活 | 值班员**新起**一个一次性会话（spawn） | **已开着的常驻 GUI 会话**自己读盘领票 |
| 值班员做什么 | 起会话 + 收件体检 + 超时回盘 + 提醒 | **只发一条轮询消息** + 收件体检 + 超时回盘 + 提醒 |
| 会话怎么醒 | 被 spawn | 被 `session/send` 投一句「去看看有没有你的票」 |
| 失败形态 | 撞 400 / 挂死 → 留骨架假件 → 卡死单 | 会话没醒 → 票还在 inbox → 下轮再投；**不产生任何假交付** |

**不变的部分（v1 原文照用）**：六区目录、票格式、原子 rename 领取、2h 租约、3 次进 `bad/`、`seal` 八项机械体检（fail-closed）、`pm_inbox` 六字段摘要、PM 人工验收与签字。

---

## 二、轮询消息（通用，禁带单号）

值班员每轮对每个**有票可领**的角色，向该角色的常驻会话投一条：

```
【待办盘】你有 N 张票可领。请执行：
  .venv/bin/python scripts/queue_ticket.py claim --role <role>
按票上指针读派单、干活、把交付物放进 outbox，最后跑 seal 盖章。
没有票就什么都不做。
```

三条硬规则：
1. **不带单号**——只说「有 N 张票」，具体是哪张由会话自己 `claim`（防贴错窗口，也符合 AR-077 A2）；
2. **不代做判定**——消息里不含任何 PASS/FAIL/结论；
3. **无票不打扰**——`N=0` 时值班员**不发消息**（避免把常驻会话刷爆）。

---

## 三、值班员每轮做四件事（v1 的四件事去掉「起会话」）

| # | 动作 | 说明 |
|---|---|---|
| 1 | **投轮询** | 对每个 `inbox/` 里有票的角色，向其常驻会话投一条轮询消息（§二） |
| 2 | **超时回盘** | `claimed/` 里租约到期的票 → 回 `inbox/`，流水记 `timed_out`（v1 的 M5/K-2 要求：未到期**必须拒绝**，`--force` 才可强回） |
| 3 | **收件体检** | `outbox/` 有 `DONE_*` 的 → 跑 `seal` 八项；过 → 写 `pm_inbox/` 六字段摘要；不过 → 进 `bad/` + 退回 |
| 4 | **提醒 PM** | `pm_inbox/` 有新件 → 弹窗/清单提醒（提醒不带单号，PM 自己取） |

**值班员不做**：不判定、不签字、不代写交付、不代替 PM 验收。

---

## 四、角色会话侧（唯一新增要求）

每个常驻角色会话在开工自检里加一条（写进 `agents/*.md` 或启动词）：

> 收到【待办盘】消息时：执行 `queue_ticket.py claim --role <本角色>` → 按票上指针读派单 → 干活 → 交付物放 `outbox/<单号>.<次数>/` → 跑 `seal` 盖章 → 回报一行结果。没有票就什么都不做。

**并发**：同一角色窗口串行（一个窗口一次一回合），不同角色并行；`claim` 的原子 rename 保证同角色多窗口不抢同一张票。

---

## 五、失败与兜底（这是 v2 相对 v1 的核心改善）

| 情形 | v1 后果 | v2 后果 |
|---|---|---|
| 会话没醒 / 超时 | spawn 的进程挂了，留骨架件，**卡死单** | 票留在 `claimed/`，租约到期**自动回盘**，下轮重投；**零假交付** |
| 会话醒了但干砸了 | 同上 | `seal` 体检不过 → 进 `bad/` → 人工处理；票不会被误判为已交付 |
| 反复失败 | 无限重投撞同一道墙 | 3 次进 `bad/` 停手 |
| `pm`/`dev` 会话 resume 超时（实测存在） | — | 轮询消息投不进去 → 票留在 `inbox/` → 你在该窗口发一句「推进」即可（**人工兜底，不阻塞**） |

---

## 六、v2 落地清单（实施 DS-DEV-361 / #706；含机制取舍：停用 / 保留）

### 6.1 要改的东西（DS-DEV-361 承接，基线 `8fcdf1a`）

| # | 改哪 | 改什么 |
|---|---|---|
| 1 | `scripts/queue_monitor.py` | 删「起会话」；新增「向常驻会话投轮询消息」（复用 `adapters/zcode_app.py` 的 `session/resume`+`session/send`）：消息按 §二模板（**不带单号**、无票不打扰）；resume/send 失败 → 流水 `kind=poll_failed`、票留 `inbox/`，**不重试不计 attempt**；同角色轮询冷却 ≥30 分钟（可配），冷却内跳过并留痕；`--no-spawn`/`--spawn-cooldown-s` 保留为兼容 no-op |
| 2 | `queue_ticket.py seal` → `advance` 接缝 | seal 通过时同步写 `orchestrator/v1/sessions/<role>/DONE_<tid>.md`（`stage` 取卡片当前阶段，读不到卡用票上 stage；`status: done`），否则 `advance` 收不到货、卡片推不动 |
| 3 | `scripts/advance_cron.sh` + `orchestrator/v1/config/cron_queue_monitor.sh.example` | `advance_cron.sh` 去 `wakeup` 调用（flock/timeout/last_rc 语义不动）；example 更新为 advance + queue_monitor 两条；真实 crontab 由 PM 部署侧改 |
| 4 | `虚拟团队/agents/*.md`（7 份） | 各加「收到【待办盘】消息怎么办」一条（§四 文本）；改完跑 `./scripts/sync_agents.sh` 并 `--check` 确认（AGENTS 硬规矩 8） |
| 5 | `orchestrator/v1/wakeup.py` 弃用注记 | **本单 patch 禁含 `wakeup.py`**——该文件现挂 #701 在办未提交改动（M1 +86/−1）；弃用注记并入 #701 收口批（cron 停调已由 6.1-3 达成，注记不阻塞） |
| 6 | C-15/M5/K-1/K-3/C-11~C-14/M2 | #704（DS-DEV-360）已在途，v2 直接复用，本单不重复做 |

### 6.2 停用清单（**只停用、不物理删除**；真单彩排 + 连续 10 单四指标（误售票=0 / 假交付=0 / 卡死单=0）全过后再分批删）

| 机制 | 停用方式 |
|---|---|
| `wakeup.py` 扫 hold 投递 | cron 不再调（6.1-3）+ 弃用注记（随 #701 收口批） |
| `zcode_oneshot` 自动 spawn | 值班员删除 spawn 分支（6.1-1） |
| `scripts/claims.py`（同角色防抢） | 由 `queue_ticket claim` 原子 rename 替代 |
| `orchestrator/v1/structure_gate.py`（dormant 未启用） | 由 `seal` 八项体检替代 |
| `levels.py` L0–L4 熔断 / `escalations.jsonl` | 由租约回盘 + 3 次进 `bad/` 替代 |
| `scripts/_pending_digest.py`（待转发清单） | 由 `pm_inbox` 提醒替代 |
| `scripts/role_prompt.py`（带单号提示词） | v2 轮询消息不带单号 |
| DS-DEV-359 M1（禁 PM 签字段 spawn） | v2 从不 spawn PM，原始威胁不复存在；代码留档，#701 按自身流程收口 |

### 6.3 保留清单（与唤醒无关，或 v2 直接复用）

| 机制 | 原因 |
|---|---|
| 票据协调层（`queue_ticket.py` / `queue_monitor.py` 的体检·回盘·提醒） | 方案 A 本体 |
| `adapters/zcode_app.py` 协议客户端（resume/send/-32010 自愈） | v2 投轮询直接复用（PM-1596 实测 `de` 可达） |
| `state/hold/*.md` 三读 drift 保护面 | drift 保护保留，只停 wakeup 对它的投递消费 |
| 卡片状态机 + `advance` + `sync_from_index` | 流程记录与推进，从未坏 |
| `sign` 闸门 / 三必答 / Evidence Matrix / R11 / 受控六词 / 三读一核 / 单号归属校验 / 台账·索引·流水 | 制度与判定，不可丢 |
| C-12 / C-13 / C-14（close 闸门缺陷修复，#704） | 不修则 QA/DEV 结案仍被拒、仍靠 sync 兜底 |
| M2 `data_copy_sweep.py`（#704） | 纯磁盘卫生，防 data 540G 复发 |

**不动**：`queue_ticket.py` 票逻辑与 `seal` 体检判据（只加 DONE 接缝）、卡片状态机、`advance`、索引/台账三件套、`sign` 闸门、三读一核、R11。

---

## 七、验收（v2 通过的标准）

1. 一张真单：值班员投轮询 → 常驻会话领票 → 交付 → `seal` 过 → `pm_inbox` 出现六字段摘要 → PM 验收签字 → 索引结案；
2. 故意让会话不响应（关掉窗口）→ 票在租约到期后**自动回盘**，且 `bad/` 里**没有**假交付件；
3. 连续 10 单：误售票 = 0、假交付 = 0、卡死单 = 0；
4. `pm`/`dev` resume 超时时有明确留痕（流水 `poll_failed`），不静默。

---

## 八、拍板与风险

- **已拍板（2026-12-24）**：用户批准 v2 生效——「允许角色的常驻会话（开着的 GUI 窗口）定时自动去读待办盘」；v1 的「值班员起会话」路径随实施（DS-DEV-361）下线。
- **已知风险**：`pm`/`dev` 会话实测 `resume` 20s 超时（会话重、历史长）→ 轮询失败只记流水不重试轰炸，票留 `inbox/` 等人工「推进」兜底；后续仍不稳再议会话裁剪。
- **PM-1596 时点声明**：本协议当时为草案，未改代码、未改 cron、未动 `wakeup.py`；实施以 DS-DEV-361 交付为准。

*PM · 2026-12-24 · PM-1596 出具 · PM-1597 补落地清单与拍板 · 协议 v2*
