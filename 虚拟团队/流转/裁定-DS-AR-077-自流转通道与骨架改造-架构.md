# 裁定 · DS-AR-077 · 自流转通道与骨架改造（队列 + 通用唤醒 + 角色认领 + DONE 工具化）

> **单号**：DS-AR-077｜**索引**：#698｜**派发回合**：PM-1571｜**承接角色**：架构
> **性质**：纯文档裁定（不写库、不改码、不 commit）
> **设计基线**：commit `2184c2d`（DS-DEV-356 已结案；DS-DEV-357 在途 D1–D9）
> **交付**：本文件 + `orchestrator/v1/sessions/ar/DONE_DS-AR-077.md` 回执 + 台账回合 AR-136（取号见文末更正注记）
> **撰写会话**：架构（骨架投递唤醒，2026-12-23）

---

## 总览（裁定结果摘要）

| 裁定项 | 结论 |
|---|---|
| A1 | 采用：`ready(role)` 四条件为唯一判定点，判定只在入队/认领处落一次，唤醒侧零业务判断 |
| A2 | 采用：唤醒消息通用化（禁带单号/任务单路径）；人工「定位待派单」诉求由登记件保留 |
| A3 | 采用：`next_task(role)` 原子认领（复用 claims O_EXCL / TTL 7200 / 三态）；无 ready 卡则结束回合、不轮询 |
| A4 | 采用：DONE 由 `scripts/role_done.py` 产出（角色契约校验通过才原子写） |
| A5 | 采用：进程边界交 OS（`timeout` + setsid + killpg）；超时 = 放回队列 + 记 `timed_out`；禁自研看门狗状态机 |
| A6 | 采用：常驻面收缩至 PM·守门人；dev/qa/de/ar worker 化（supervisor 属 §四待拍板） |
| A7 | 采用：zcode_app 降为可选（仅 PM 通知用）；fs_queue = 死信留痕，不记 `delivered` |
| A8 | 采用：resume 生命周期（`config/role_sessions.json` 登记；失效回落新建；上下文 60% 轮换） |
| A9 | 采用：工具稳定性基线 N=10（spawn 成功/真开工/完成/挂起 四维）+ 换工具门槛（完成率 ≥90%、挂起 ≤5%） |
| A10 | 采用：灰度 qa→dev→de→ar；量化验收（误唤醒率 = 0 等）+ 单点回滚 |

---

## A1 队列谓词 ready(role) —— 唯一判定点

- **现状**：唤醒 tick 内条件堆叠（`wakeup.py` tick 顺序：backoff → 熔断 → hold.kind → D3 三条投递守卫（`_done_any_stage_mtime_after` / `_claim_fresh` / `_artifact_after_pending`）→ claims.acquire → nonce → pre-done → deliver_chain → downgraded）；判定分散在函数与 reason 分支（`state/wakeup.jsonl` 可见 reason: drift / guard / done / claim / backoff / paused）。这正是用户指出「看门狗=增加更多判断条件、又回到老路」的机制形态。
- **候选**：(a) ready(role) 只在自取登记/认领处落一次；(b) 维持唤醒侧条件堆叠。
- **结论**：**采用 (a)**。`ready(role)` 四条件（缺一不可）：
  1. 卡片处于该角色可执行态（状态机已推进到该阶段）且 `pending_at` 已落；
  2. 无本阶段 DONE（复合键 task_id+stage）；
  3. 无新鲜 claims 持有（`is_fresh`，TTL 内不抢占）；
  4. 索引状态非「暂缓」。
  判定只在入队/认领处落**一次**；wakeup tick 只按 ready 投递或记 `skipped/drift`，不做业务判断。
- **依据（业界）**：beanstalkd `reserve` 为唯一 exclusive claim（beanstalkd protocol.txt）；PostgreSQL `SELECT ... FOR UPDATE SKIP LOCKED`（已锁行跳过、并发 worker 各取各的）；`claims.py:31` O_EXCL（`open(..., "x")`）同款原子性。
- **可执行落点**：`wakeup.py` 删除 D3 三条守卫调用与对应 reason 分支；四条件判定并入 `ensure_pending` / `claims.acquire`；claim 过期按 `claims.py:73 is_fresh` 可接管。

## A2 唤醒消息通用化（禁带单号/任务单路径）

- **现状**：`adapters/zcode_cli.py:38` `pointer_message(task_id, pointer_path, stage)` 把「单号 + 任务单路径 + 阶段 + 一行指令」整体塞进消息（`zcode_cli.py:40-42` 实文），唤醒本质仍是「点名单推」。
- **候选**：保留点名单 vs 通用化。
- **结论**：**采用通用化**。唤醒消息只携带「触发原因」类通用模板；单号/路径不进入消息。
- **人工「定位待派单」诉求如何保留（必答）**：登记件仍是唯一可定位来源——①PENDING 登记 `sessions/<role>/PENDING_<id>.md`（含 `task_id/stage/role/pointer_path/created_at`）；②`state/dispatch/<role>/<task_id>.md`（fs_queue 死信留痕）；③索引行（派单方写「已派发」）。三点任一可查「哪张卡进了哪个角色的队列」，人工定位不依赖唤醒消息正文。
- **依据（业界）**：Maildir（每封信独立成文件、无 per-task 负载）；提案「以手动流程为基线」——只把「人推下一步」换成「机器推下一步」，不改判定。
- **可执行落点**：`adapters/zcode_cli.py` 泛化 `pointer_message`（移除 task_id / pointer_path 参数）；wakeup 不再附加 task_id/路径。

## A3 角色自取认领（next_task 原子取）

- **现状**：`claims.py` 原子认领：O_EXCL 创建 `state/claims/<task_id>__<stage>.json`（O_EXCL 见 `claims.py:31`；TTL 7200 / 心跳 / conflict 三态见模块头）；conflict（他人持有且心跳新鲜）→ 后来者跳过、不重试。
- **结论**：**采用**。`next_task(role)`：从该角色阶段任务卡中取**第一张 ready 卡** → O_EXCL 原子认领 → 冲突则跳过（不重试）；**无 ready 卡 → 结束本回合，不循环轮询**（沿用提案 §3.3 自取协议「无任务则报待命，不循环轮询」）。claim 过期可接管（`is_fresh` 判据）。
- **依据（业界）**：beanstalkd `reserve`（"This will return a newly-reserved job"，exclusive reservation + TTR 过期可重投）；Maildir 唯一文件名（无需锁）。
- **可执行落点**：自取入口统一 `next_task`（复用 claims.acquire）；与 A1 的四条件合并为同一判定点。

## A4 DONE 由工具产出（role_done.py）

- **现状**：`done_receipt.py` 只做读、校验、重命名归档（`done_landed` 复合键 `task_id+stage`，见 `done_receipt.py:184`）；交付件齐全判定（`structure_gate.expected_artifact_count` + 三必答）只在 sign 阶段（C2）；**没有「交付件齐全才产 DONE」的工具**。
- **结论**：**采用**。新增 `scripts/role_done.py`：按角色交付契约校验（交付件存在 / 最小尺寸 / mtime ≥ `pending_at` / 三必答）→ 全部通过才**原子写**（临时文件 + `os.replace`）`sessions/<role>/DONE_<id>.md`；缺一件 fail-closed（不写 DONE）。`done_receipt.py` 保留只读校验（双保险：`safeio.guard_write` 对 `DONE_*` 一律拒写）。
- **依据（业界）**：beanstalkd `delete`（确认 work 完成才删除 job）；Maildir move-to-cur（确认完成才归档）。
- **可执行落点**：新增 `scripts/role_done.py`；DONE 产出唯一入口指向该工具。

## A5 进程边界交 OS timeout（禁自研看门狗；357 D3/D5 过渡判定）

- **现状**：`adapters/zcode_oneshot.py` 用 `Popen + start_new_session`（`zcode_oneshot.py:282`）+ `_killpg`（TERM 1s → KILL，`:146`）做进程组终止；`adapters/zcode_app.py` D9 已修：`-32004` 两类分治（`:313/:363`）、`turn.killed` → fail-closed、`restart ≤1 / 重投 ≤1` 有界（`:431-443`）。
- **候选**：自研 watchdog/心跳判活 vs OS 边界。
- **结论**：**采用 OS 边界（用户 2026-12-23 原话：看门狗无非增加更多判断条件、回到老路）**：
  - 一次性执行边界 = OS `timeout` 语义 + `setsid` + 进程组 killpg（TERM→KILL 有界）；**超时处置 = 放回队列 + 记 `timed_out`**（不原地重试、不叠加判定）；
  - **禁止**自研看门狗状态机/心跳判活新增判定；
  - 357 **D6（zcode_app restart/重投有界）的真正确性修复保留**（fail-closed / -32004 分治 / turn.killed），仅随 A7 从业务链降级；**D3（wakeup 守卫）/ D5（finalize_response 诊断）按 A1/A5 重构**，属过渡实现。
- **依据（业界）**：coreutils `timeout(1)`（默认 TERM，`-k` 指定 KILL 延迟，超时 exit 124）；`PR_SET_PDEATHSIG`（父进程终止时子进程收信号）；systemd `TimeoutStopSec`。
- **可执行落点**：oneshot 边界保留；不新增 wake 侧 watchdog。

## A6 常驻面收缩至 PM·守门人

- **现状**：`config/agents.yaml`：ar / guardian / supervisor 链 = `[zcode_app, zcode_oneshot, fs_queue]`（D9 后 app 优先）；dev / qa = `[zcode_oneshot, zcode_app, fs_queue]`。
- **结论**：**采用**。常驻面收缩至 **PM / 守门人**；dev / qa / de / ar **worker 化**（去 zcode_app，oneshot 为主）。**supervisor 归属属 §四待用户拍板**（PM-1571 原文列 dev/qa/de/ar，未列 supervisor）。
- **依据**：`state/wakeup.jsonl` 2026-12-23 实测：交付 13 次全 `zcode_oneshot` + 1 次 `fs_queue`，**0 次 `zcode_app`**；zcode_app `turn_killed` 累计 725 vs delivered 51（6.6%）。
- **可执行落点**：`config/agents.yaml` 链调整（逐角色，见 A10 灰度）。

## A7 zcode_app 降可选；fs_queue 只留痕（死信）

- **现状**：`fs_queue` 写指针 `state/dispatch/<role>/<task_id>.md`（trace）；zcode_app 曾为各角色主渠道。
- **结论**：**采用**。zcode_app 降为可选（仅 PM 通知用途），不再作为业务链主渠道；**fs_queue = 死信留痕，不记 `delivered`**（`wakeup.jsonl` 中 fs_queue 投递不计入 delivered 计数，仅审计可查）。
- **可执行落点**：`config/agents.yaml` 链调整；`wakeup.py` 投递记录口径（fs_queue 不计 delivered）。

## A8 resume 生命周期

- **现状**：`adapters/zcode_oneshot.py:8` 一次性 = 永不 `--resume`（`:197`）；`adapters/zcode_app.py` 支持 session/resume 重启（-32004 分治已修）。
- **结论**：**采用**：
  1. 非居民角色走 oneshot（一次性、永不 resume）；
  2. 居民角色（PM/守门人）resume 生命周期：sessionId 登记于 `config/role_sessions.json`（或环境注入）；登记失效（-32004 两类分治）→ **回落新建会话**；
  3. 上下文轮换：达 **60%** 即换新会话（避免长会话漂移，与 AGENTS.md §〇 防跑偏一致）。
- **可执行落点**：oneshot 保持非 resume；app 在 pm/gatekeeper 链内保留 resume + 失效回落 + 60% 轮换。

## A9 工具稳定性基线 N=10 与换工具门槛

- **现状**：PM-1570 实测——今日 13 次全 oneshot/fs_queue；zcode_app turn_killed 725 vs delivered 51；#697 DS-QA-340 在被复核单未交付前被提前 spawn（idle 1h02m，0% CPU）。
- **结论**：**采用**。基线 N=10，四维计数（每维 N=10 次样本）：
  1. spawn 成功（进程拉起）；
  2. 真开工（落盘/首动作）；
  3. 完成（DONE + 交付件齐全）；
  4. 挂起（无进展超时）。
  **换工具门槛**：完成率 ≥90%（≥9/10）且挂起 ≤5%（≤1/20）才允许换入；**换工具不改变 A1–A5 架构**（工具是通道，架构判定点不随工具变）。
- **依据**：PM-1570 量化口径 + 业界 SLO/错误预算思想（以可测指标定门槛，不凭印象换工具）。
- **可执行落点**：基线记录随测试件提交；门槛进配置/文档。

## A10 灰度与量化验收

- **结论**：**采用**。灰度顺序 **qa → dev → de → ar**（逐角色切链，观察期只改 `config/agents.yaml`，不动代码）；量化验收指标：
  1. **误唤醒率 = 0**（ready 判定后投递且实际开工的比率；分母 = 投递次数，分子 = 误唤醒次数，目标 0）；
  2. 有效开工率 = 投递后落盘首动作 / 投递次数；
  3. 完成率 = DONE+交付件齐全 / 投递次数；
  4. 回收时限 = spawn 后无进展被 OS timeout 回收的时长上限（记 `timed_out`）；
  5. **单点回滚**：任一角色指标不达标 → 该角色链配置单点回滚（不改其他角色）。
- **依据**：PM-1570/PM-1571 量化验收口径；灰度按角色隔离风险。

---

## 三、可成单落点（PM 可直接转派单）

1. `wakeup.py` 删除 D3 三条守卫（`_done_any_stage_mtime_after` / `_claim_fresh` / `_artifact_after_pending`）及 reason 分支；四条件 ready 判定并入自取登记/认领处。
2. `adapters/zcode_cli.py` 泛化 `pointer_message`（移除 task_id / pointer_path 参数）。
3. `config/agents.yaml` 链调整（dev/qa/de/ar 去 zcode_app，oneshot 为主；PM/守门人保留 resident）。
4. 新增 `scripts/role_done.py`（DONE 工具化 + 交付件齐全门禁 + 原子写）。
5. `adapters/zcode_app.py` D9 真正确性修复（-32004 分治 / fail-closed / 有界重启）保留，但从业务链降级。
6. `wakeup.py` fs_queue 投递不计 `delivered`（死信留痕口径）。

## 四、须改纲领清单（待用户拍板）

1. **A6 链形状**：PM / 守门人是否保留 zcode_app 优先（resident）；supervisor 是否 worker 化；zcode_app 降可选的具体启用条件（仅 PM 通知的边界）。
2. `纲领/01 §三`（标准流转链）：新增唤醒语义行——唤醒消息通用化（禁带单号/路径）、`ready(role)` 唯一判定点、DONE 由 `scripts/role_done.py` 产出。
3. `纲领/05 §一`（唤醒语义）：骨架投递视为已派单的口径保持不变，补「唤醒消息不含单号/路径」与「登记件可定位」。
4. 台账回合号：PM-1571 预号 AR-135 与守门人已落盘回合冲突（见更正注记），本回合取 AR-136。

## 五、Evidence Matrix（七列）

| E | 证据来源（命令） | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | 代码定位 grep | `wakeup.py:436/468/479`（D3 三守卫）、调用 `814/819`；`orchestrator.py:231/255`（resolve/ensure_pending）；`claims.py:31/73`（O_EXCL/is_fresh）；`done_receipt.py:184`（done_landed）；`zcode_cli.py:38-42`（pointer_message 实文）；`zcode_app.py:313/363`（-32004 分治）、`:431-443`（有界重启）；`zcode_oneshot.py:8/146/197/282`（一次性非 resume + killpg + start_new_session） | 定位完毕，无产物 | — | — | — |
| E2 | `grep -a 2026-12-23 state/wakeup.jsonl` | 今日交付 14 行：13 × `zcode_oneshot` + 1 × `fs_queue`，0 × `zcode_app`；turn_killed 累计 725；今日 -32004 计 12 | `orchestrator/v1/state/wakeup.jsonl` | 2026-12-23 | — | — |
| E3 | 业界文献 fetch | beanstalkd protocol.txt（reserve = exclusive claim + TTR）；PostgreSQL SELECT SKIP LOCKED；`timeout(1)` man（TERM then KILL，exit 124）；`PR_SET_PDEATHSIG` man（父终止→子收信号） | — | — | — | — |
| E4 | 基线 commit / patch | `2184c2d`（设计基线）；`689d8be`（357 基线）；patch 98,956 B / 23 文件（D1–D8 基线 75,856 B @ `ecd34c0`，D9 追加后 98,956 B） | `虚拟团队/流转/patch-DS-DEV-357-自流转框架修复批-开发.patch` | — | 98956 | — |
| E5 | `cd 虚拟团队/纲领 && sha256sum *.md` | 06-协议格式.md 现值 `33312e9e…` vs VERSION.md 登记 `57d27d6d…` 不一致（工作区 +13 行未提交：DS-DEV-357 D2 回执示例）→ 已随本回合上报 | — | — | — | — |

## 六、三必答（派单 §三；按 06 §0 裁定为简要声明）

- **数据口径**：无（纯文档裁定，不写库、不改码）。
- **指标来源**：无。
- **未成交 / 未执行记录**：无。

---

## 更正与偏差注记

1. **06-协议格式.md 指纹不一致**：工作区未提交改动（DS-DEV-357 D2 回执 front-matter 示例 +13 行）致 VERSION.md 登记指纹与现文件不符。本单未改纲领正文；该变动系在途单工作区变化，按启动模板第 8 步口径随本回合上报（需 PM 同步 VERSION.md 指纹）。
2. **台账回合号**：PM-1571 预取 AR-135，与守门人已落盘回合「## 回合 · AR-135 · SL-DEV-060+SL-QA-140 结案评审」冲突；本回合按 05 §三 取 **AR-136**（台账 `^## 回合 · AR-136` 校验 0 次）。
3. **357 过渡实现判定**：D3（wakeup.py 守卫）/ D5（finalize_response 诊断）按 A1/A5 重构；D6 真正确性修复（fail-closed / -32004 分治 / turn.killed）保留。