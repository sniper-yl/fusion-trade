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

---

## §十二 R7（PM-1609 · 2026-12-25）：退回返工 —— 必改项 M1（阻断）

> **背景**：v2 真单彩排首环即失败。原 §十一 R7 只处理基线口径，本次是**功能缺陷**。粗评件 R7 已把 #706 由 PASS_WITH_CAVEAT 改判退回，证据全文见 `粗评-DS-DEV-361-自流转v2实施-常驻轮询唤醒-PM.md` 末尾 R7。

### M1 缺陷：`poll_role` 未注入 session，轮询链路结构性死路

- **落点**：`scripts/queue_monitor.py:115` `zc.ZcodeAppAdapter(binary=zbin, cwd=str(repo_root))` 缺 `session`；`adapters/zcode_app.py:732` 的 `__init__` 无回退；`_deliver_via_host` 首行 `if not self._session: return None`。
- **后果**：`FT_ZCODE_MODE=host` 环境下实测恒 `host_unavailable` —— 票不动、租约不产生、DONE 不收、pm_inbox 不写。本单交付的核心能力（T1/T2 常驻轮询唤醒）零生效。

### M1 修复要求（方向已定，勿另起一套）

1. session 解析**复用既有正路** `orchestrator/v1/adapters/loader.py`（其已按 `state/agents_runtime.json` 注册表覆盖 `config/agents.yaml` 解析 per-role 会话 id），或由 `poll_role` 读同一注册表 `role → zcode_app` 后传入 `session=`。**禁止硬编码会话 id**，禁止新增第三种解析入口。
2. 注册表缺该角色 / id 为空时，detail 必须区分（`no_registry` / `no_session`），**不得与宿主启动失败混为 `host_unavailable`**，否则下次仍要靠人肉定位。
3. `_ensure_host` 的 mode 依赖须显式：cron 未导 `FT_ZCODE_MODE=host` 时，detail 记 `mode_inline` 之类可辨识值，并在交付件写「部署口径」。

### 验收判据（PM 彩排会逐条真跑，不接受自述）

| # | 判据 | 取证方式 |
|---|---|---|
| V1 | inbox 有 qa 票 + `FT_ZCODE_MODE=host` → `queue_monitor.py --json` 返回 `polled[0].ok=true`，`_log` 落 `poll_sent` | 真跑贴输出 |
| V2 | 无票角色不投（`polled` 空、无 `poll_*` 日志行） | 真跑 |
| V3 | 同角色 30 分钟内二次跑 → `poll_cooldown` 跳过、不重复投 | 真跑 |
| V4 | 失败路径票留 inbox、attempt 不变 | 真跑或可控故障注入 |
| V5 | **单测须含非 mock 用例**：拦截 `ZcodeAppAdapter` 构造参数，断言 `session` 非空且来自注册表。仅 mock `poll_role` 返回值不计为证据 | 代码 + 跑测 |
| V6 | 其余 T1–T5 与 13 项单测、dev360 回归 30 项保持绿；全量 v1 无新增红 | 真跑 |

### 部署口径（本轮已落地，写进交付件避免误判）

```
* * * * * . /home/super/.orca/wb-sign-notify/wakeup_env.sh && cd /home/super/workbuddy/fusion-trade \
  && timeout 300 flock -n /tmp/fusion-trade-queue-monitor.lock \
     .venv/bin/python scripts/queue_monitor.py --repo-root /home/super/workbuddy/fusion-trade \
     --poll-cooldown-s 1800 >> orchestrator/v1/state/queue_monitor.log 2>&1
```

- 必须 source `wakeup_env.sh`（提供 `ZCODE_BIN` / `ZCODE_APP_BIN` / `FT_ZCODE_MODE=host` / `FT_ZCODE_HOST_IDLE_S=1800`），缺 `FT_ZCODE_MODE` 时 `_env_mode()` 缺省 `inline`，与 D-1 症状相同、易误判。
- `--repo-root` 必带（缺省路径歧义是 360 的 C-15 教训）。
- 备注：样例文件 `orchestrator/v1/config/cron_queue_monitor.sh.example:15` 写了 `FT_QUEUE_POLL_COOLDOWN_S`，但代码全仓 **0 处读取**（只有 `--poll-cooldown-s`，下限硬取 `max(1800, n)`）——文档-代码不一致，返工同件顺手改掉（登记 C-19，非阻断）。

---

## §十三 R7（PM-1610 · 2026-12-25）：再退回返工 —— 必改项 M2（唤醒通道改正）

> **背景**：DEV-117 已把 M1 修好（PM 亲核通过：18/18、apply rc=0、解出物 2/2 相等、无硬编码）。但 V1 真跑 4/4 撞 `-32004: Session runtime is not ready`（zcode_app 常驻通道），且用户 2026-12-25 更正口径：**只要稳定的自流转方案，不限制任何方式**；「常驻轮询」系 PM 转述非用户拍板。按 `裁定-DS-AR-077`（AR-136）A6/A7/A8：常驻面收缩至 PM·守门人，**worker 角色（qa/dev/de/ar）走 oneshot 一次性、永不 resume 为主**，zcode_app 降为可选。→ 本单唤醒通道改回 AR-077 口径。**M1 修复不得回退。**

### M2 要求：值班员唤醒 worker 角色改回 oneshot（一次性）

1. `scripts/queue_monitor.poll_role` 不再只走 `_deliver_via_host`（zcode_app 常驻）；改为**任一稳定的「随用随建」通道**，二选一：
   - (i) 恢复 v1 `spawn_role` 式：`zcode --prompt <§二 通用模板> --mode guarded --no-browser --json` + `setsid` + `timeout`（见 DS-DEV-358 版 `scripts/queue_monitor.py` 历史实现）；
   - (ii) 走 `adapters.loader.load_chain(role)` 角色适配器链（`agents.yaml` 现链首即 `zcode_oneshot`）投 §二 通用模板。
2. **消息仍不带单号**（AR-077 A2）：通用模板，票只做 inbox 索引；角色自己 `claim` 取票。
3. **链式降级**：首通道失败按链降级，全链失败落 `poll_failed`（票留 inbox，不计 attempt）。
4. 保留现有：无票不打扰、同角色冷却 ≥1800s、租约回盘、3 次死信。
5. **`agents.yaml` 若需改动**（如 worker 角色链首改成 oneshot），一并给出 diff 并在交付件写理由；常驻 zcode_app 只留 PM/守门人。
6. **不得**把 `FT_ZCODE_MODE=host` 当隐含前提：`FT_ZCODE_MODE` 未设（缺省 inline）时链也必须能投出去。

### 验收判据（PM 复测会逐条真跑，不接受自述/mock）

| # | 判据 | 取证方式 |
|---|---|---|
| W1 | 缺省 env（不 source，`FT_ZCODE_MODE` 未设）下，inbox 有 qa 票 → 一轮后 `ok=true`、`_log` 落 `poll_sent` | 真跑贴输出 |
| W2 | 通道为 oneshot/spawn 类（日志/回执可辨），不再依赖常驻 host；`-32004` 不构成阻断 | 同上 |
| W3 | 无票不投；30 分钟冷却内不重复；失败落 `poll_failed` 且票留 inbox | 真跑或沙箱 |
| W4 | 端到端：投轮询后角色会话 `claim` 拿到票并有 `sealed`/DONE 链可走（PM 用 345 真单在放行时复测） | 放行时 PM 做 |
| W5 | M1 不回退：18 单测保持绿（含 session 注入非 mock 用例）+ dev360 回归 30 + 全量 v1 602 无新增红 | 真跑 |
| W6 | 零越权：只动 `scripts/queue_monitor.py` / 单测 /（如必要）`agents.yaml`；`wakeup.py`、`data/`、纲领零改 | `git diff --stat` |

---

## §十四 R7（PM-1611 · 2026-12-25）：再退回返工 —— 必改项 M3（修自引入的回归红）

> **依据**：粗评件 R7-3。M1/M2 的方向与实现**不回退**（oneshot 随用随建已 PM 实测可用：缺省 env 下 `ok=true / channel=zcode_oneshot`、`poll_sent` 落盘、前台直跑真会话 `sess_65d7c1af…` 回 `oneshot-probe-ok`）。本次只修一件事：**M2 把 `ar` 链首改成 `zcode_oneshot` 时漏改两处测试断言，引入 2 个新红灯**，且交付件「全量 v1 602 passed」不可复现。

### M3 要求

1. 修掉本单自引入的两处红（PM 实测 `2 failed, 509 passed, 89 subtests`）：
   - `orchestrator/v1/tests/test_done_stage_352.py:249`（A4 不变量断言 `ar` 链首 = `zcode_app`）
   - `orchestrator/v1/tests/test_zcode_adapters.py::TestLoaderWiring::test_e7_real_config_file`（链序 `[zcode_app, zcode_oneshot, fs_queue]`）
   - 两种改法**任选其一**并在交付件写理由：① 保留 `ar` = oneshot 链首（合 AR-077 A6/A8），则两处断言按新语义改写、注释标 `DS-DEV-361 M2`；② 回退 `ar` 链序，则同步说明 worker 化的角色范围。
   - **`guardian` / `supervisor` 必须仍是 `zcode_app` 链首**（AR-077 A6 居民面只含 PM/守门人，不得顺手动）。
2. **数字必须真跑可复现**：交付件贴出命令、cwd 与 pytest 原始末段（含收集数），禁再出现未注明口径的「602 passed」。
3. 新增 W7（端到端半成品证据，替代「ok=true 即通过」）：沙箱票盘走一轮 → 除 `poll_sent` 外，还须给出**被拉起会话 `claim` 成功的痕迹**（`claimed/<role>/<tid>.<n>.md` + `_log` 的 `claim` 行）。`ok=true` 只代表进程被拉起，不得当交付证据。

### 验收判据（PM 会逐条真跑）

| # | 判据 | 取证 |
|---|---|---|
| X1 | `cd orchestrator/v1 && python -m pytest tests/ -q` → **0 failed**（贴原始末段与收集数） | PM 真跑 |
| X2 | W1–W6 全部保持（含缺省 env 下 `poll_sent`、冷却、无票不投） | PM 真跑 |
| X3 | W7 领票痕迹可指到具体文件路径 + mtime | 交付件 + PM 复核 |
| X4 | 单测 24 项保持绿；`grep -c sess_ scripts/queue_monitor.py` = 0 | PM 真跑 |
| X5 | 零越权：`wakeup.py`、`orchestrator.py`、`data/`、纲领零 diff；改动仍限 `scripts/queue_monitor.py`、`scripts/test_dev361_unit.py`、`orchestrator/v1/config/agents.yaml`、`orchestrator/v1/tests/test_*` | `git diff --stat` |

交付同前：更新交付件 + patch（新 MD5、写明基线 = 当前 HEAD）+ 台账回合（回合头把「DS-DEV-361」与级别词放括号外同一子句）+ 回执 `sessions/dev/DONE_DS-DEV-361.md`（`stage: dev`）。

---

## §十五 R7（PM-1617 · 2026-12-25）：M3 追加必改项 —— 轮询消息不得留角色占位符

> **依据**：DS-DEV-362 结案后 20:02 真单验证现场：`queue_monitor.py` 的 `MSG_POLL` 以 `<你的角色>` 占位符下发（`scripts/queue_monitor.py:49-50`），QA 会话误猜 `claim --role dev`、回「无票，待命」空转；票仍在 inbox，靠 PM 显式 `role=qa` 重唤才领到（DS-QA-346）。属 361 T1 消息模板缺陷，非 362 问题。

### 追加要求（M3 合并交付）

1. `MSG_POLL` 必须按被唤醒角色生成具体角色值（如 `role=qa` → `claim --role qa`），**不得**再出现 `<你的角色>` 占位符；实现可复用 `role_prompt.py` 的角色常量，但消息仍**不带单号**（AR-077 A2）。
2. 配套单测：对 dev/qa 两角色生成的消息断言含 `--role <role>` 且不含 `<你的角色>`；并跑一次真实/沙箱 `poll_role('qa', ...)` → 被拉起会话能 `claim` 到 qa 票（W7 口径，勿 mock claim）。
3. 验收补充 X6：`grep -n '<你的角色>' scripts/queue_monitor.py` 为 0 命中；qa 角色消息含 `claim --role qa`。

*PM · 2026-12-25 · PM-1617 · 361 恢复执行（M3 + §十五）*
