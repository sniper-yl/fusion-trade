# 派单：DS-DEV-361 · 自流转 v2 实施（常驻会话轮询唤醒）· 开发

> **单号**：DS-DEV-361｜**索引**：#706｜**派发回合**：PM-1597｜**派发角色**：PM（系统线）
> **承接角色**：开发｜**性质**：代码 + 脚本 + 角色文档（不改纲领正文、不动 `data/`）
> **基线**：commit `9201611`
> **依据**：`流转/协议-自流转目录待办盘-v2-常驻轮询唤醒-PM.md`（§六 落地清单，用户 2026-12-24 已批准 v2）
> **R11**：交付后另出 **DS-QA-345（#707）**

---

## §零 硬前置（不满足不得开工）

**#704（DS-DEV-360）必须先结案入库**：本单 T1 依赖其 C-15（monitor 缺 `repo-root` fail-fast）与 M5（`expire` 租约校验）的已合入代码，T6 引用其 `data_copy_sweep.py`。放行由 PM 点名（届时索引 #706 由「暂缓」转「已派发」并建卡推进）。**收到本单后若 #704 未结案，只回执确认待命，不动手。**

---

## §一 任务表（T1–T5）

### T1 · `scripts/queue_monitor.py` 去 spawn、改投轮询（核心）

现状：值班员 `--no-spawn` 之外会 spawn 一次性会话（`zcode_oneshot` 形态），实测产骨架假件（359×2 / 360×1）。

要求：
1. **删除 spawn 分支**（`--no-spawn`/`--spawn-cooldown-s` 参数保留为兼容 no-op，help 里注明「v2 已无 spawn」）；
2. 新增「投轮询」：扫 `inbox/` 按 role 分组计数，对**有票**的角色，经 `orchestrator/v1/adapters/zcode_app.py` 的 `session/resume` + `session/send` 向其常驻会话（`state/agents_runtime.json` 注册表）投一条 §二 模板消息；
3. **消息不带单号**、无票不发（N=0 跳过）；
4. resume/send 失败（含超时）→ `_log` 落 `kind=poll_failed`（含 role/session 前 8 位/错误摘要），票**留在 inbox**，**不计 attempt、不重试**；
5. 同角色轮询冷却：默认 ≥30 分钟（`--poll-cooldown-s` 可配），冷却内跳过并留痕 `poll_cooldown`；
6. 投递成功 → `_log` 落 `kind=poll_sent`（role /票数/冷却窗口），**不写 delivered**（那是 wakeup 的词）。

### T2 · `seal` → `advance` 接缝（缺这个卡片推不动）

`scripts/queue_ticket.py seal` 通过时，除写 outbox 的 `DONE_<tid>.md` 外，**同步写** `orchestrator/v1/sessions/<role>/DONE_<tid>.md`：`stage` 取卡片当前阶段（读不到卡用票上 stage），`status: done`。目的：让现有 `advance` 直接收货推卡，不改 advance 本身。

### T3 · cron 去 wakeup

`scripts/advance_cron.sh`：**删除第 2 步（wakeup 调用块，约 L103-119）**，只保留 advance（flock / timeout / last_rc 探活 / 日志轮转语义一字不动；文件头注释补一行「2026-12-24 协议 v2：wakeup 停用，唤醒归 queue_monitor 投轮询」）。同步更新 `orchestrator/v1/config/cron_queue_monitor.sh.example` 为 advance + queue_monitor 两条。**真实 crontab 由 PM 部署侧改，你不碰。**

### T4 · `虚拟团队/agents/*.md`（7 份）加一条

每份在合适小节加：

> **收到【待办盘】消息时**：执行 `.venv/bin/python scripts/queue_ticket.py claim --role <本角色>` → 按票上指针读派单 → 干活 → 交付物放 `虚拟团队/流转/_queue/outbox/<单号>.<次数>/` → 跑 `seal` 盖章 → 会话正文回报一行。没有票就什么都不做。

改完跑 `./scripts/sync_agents.sh` 并用 `--check` 确认（AGENTS 硬规矩 8）。

### T5 · `wakeup.py` 弃用注记 —— **移出本单**

`orchestrator/v1/wakeup.py` 现挂 #701（DS-DEV-359）在办未提交改动（+101/−2），**本单 patch 禁含该文件**。cron 停调已由 T3 达成；弃用注记并入 #701 收口批。

---

## §二 轮询消息模板（一字不差）

```
【待办盘】你有 N 张票可领。请执行：
  .venv/bin/python scripts/queue_ticket.py claim --role <role>
按票上指针读派单、干活、把交付物放进 outbox，最后跑 seal 盖章。
没有票就什么都不做。
```

三硬规则：不带单号（防贴错窗口）；不代做判定（无 PASS/FAIL 字样）；无票不打扰。

---

## §三 patch 硬约束（工作区有他单在办改动）

工作区 `orchestrator/v1/wakeup.py`（#701）与 `orchestrator/v1/orchestrator.py`（归属以 PM 粗评为准）**均有未提交改动**：

- patch 只允许显式路径白名单生成（预期仅 `scripts/queue_monitor.py`、`scripts/queue_ticket.py`、`scripts/advance_cron.sh`、`orchestrator/v1/config/cron_queue_monitor.sh.example`、`虚拟团队/agents/*.md`、新增测试文件）；
- **禁止** `git diff HEAD` 全量、禁 `git add .` / `git add -A`；
- 交付件 E 项须贴 `git diff --stat` 证明**不含 `wakeup.py` 与 `orchestrator.py`**；
- patch 可应用性验证用干净基线独立 worktree（`9201611`），`apply --check` rc=0 截图进 E 项。

---

## §四 交付四件套（缺一即未交付）

1. `流转/交付-DS-DEV-361-自流转v2实施-常驻轮询唤醒-开发.md`：首行 `# 交付：DS-DEV-361`；`## 三必答`（`数据口径声明`/`指标来源声明`/`未成交·未执行记录声明` 三行字面）；`## Evidence Matrix` 七列表头、行首单元格恰为 `E1`…`E5`；
2. `patch-DS-DEV-361-自流转v2实施-常驻轮询唤醒-开发.patch`（相对基线 `9201611`）；
3. 回执 `orchestrator/v1/sessions/dev/DONE_DS-DEV-361.md`（**`stage: dev`**、`status: done`——写别的会被 v1bridge 判 stage_mismatch 拒收）；
4. 台账回合 = 落盘时 DEV 段水位+1（本单立单时点最高已用 `DEV-115`，即应写 `DEV-116`；落盘前必须重新 grep 确认仍空闲，撞号即顺延并在交付件与本派单各落一条 R7 更正）。一单一行，标题勿含「独立复核/复核单/派 R11」等分级词。

**落盘顺序**：先写交付件骨架（结论 TBD）→ T1→T2→T3→T4 逐项做一项落一节 → 单测跑通 → 回填结论与 E 项真实数字 → 出 patch → 写回执 → 追加台账回合。**任一步崩了前面的落盘也保得住。**

---

## §五 验收判据（单测 + 实测，E1–E5 覆盖）

| E | 判据 |
|---|---|
| E1 | 单测：inbox 有 1 张 dev 票 + mock 适配器 → `poll_sent` 落盘、消息文本=§二模板（N 与 role 正确）、**不含单号** |
| E2 | 单测：inbox 空（或该角色 0 票）→ **不投**、无 `poll_sent` |
| E3 | 单测：resume/send 抛错 → `poll_failed` 落盘、票仍 inbox、attempt 不变、无重试 |
| E4 | 单测：冷却窗口内第二次触发 → `poll_cooldown` 跳过 |
| E5 | 实测：沙箱 `_queue` 造票 → `seal` 通过 → `sessions/dev/DONE_<tid>.md` 出现且 stage 正确 → `advance --only <tid>` 能收货推卡；`bash -n scripts/advance_cron.sh` 通过且脚本内无 wakeup 调用残留 |

---

## §六 红线

- 不动 `data/`、纲领正文、任何 `SL-*`；
- 不动 `wakeup.py` / `orchestrator.py`（他单在办）；
- 不写库、不消耗 R3；禁 `git add .` / `git add -A`；
- 判定权不外包：轮询消息/值班员代码里不得出现任何 PASS/FAIL 结论逻辑；
- 真实常驻会话**不得**在单测里被调用（全部 mock；实测仅允许对 `de` 会话做一次真投，且只发 `queue_ticket status` 回报类消息）。

*PM · 2026-12-24 · PM-1597 · 派单 DS-DEV-361（协议 v2 实施）*

---


---

## §十一 R7（PM-1607）基线更正 + 回执收取缺陷登记

- **基线更正（C-1）**：本单派单 §四 写「基线 `9201611`」——该值在立单时正确，但 #704（DS-DEV-360）于 `2ad1517` 才把 C-15/M5/M6 合入主仓，**放行（PM-1606）时未刷新基线**。交付按 9201611 生成 patch，因此 patch 含 #704 改动、在 HEAD 上 `apply --check` 失败（fail-closed，无静默回滚）。**PM 已按 9201611 验证：apply rc=0、解出物 12/12 与工作区逐字节相同** → 交付成立，不返工。
- **后续规则**：放行单时若前置单已结案入库，**派单基线须刷新为当前 HEAD**；patch 只允许含本单改动（前置单改动不得重复入 patch）。
- **C-18（新，骨架缺陷）**：卡在 `check` 交付时，执行方写索引「待复核」→ 三源 drift hold → 回执不收取；PM 改索引「执行中」后 sync 把卡 `check→dev` 且 `move_task` 清 `pending_at` → `DONE(stage=check)` 被「无 PENDING 投递登记」拒收。PM 按四件齐人工确认交付后 `move_task(pm_accept_receipt_recovery)` 修复。建议转维护单（sync 顺序 / pending_at 保留 / carryover 兼容 check）。

*PM · PM-1607 · R7 追加*
