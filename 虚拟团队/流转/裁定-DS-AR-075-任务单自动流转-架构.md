# 裁定：DS-AR-075 · 任务单自动流转 · 架构（9 项）

> **单号**：DS-AR-075｜**索引**：#691｜**立单回合**：PM-1553
> **裁定方**：架构｜**派发方**：PM｜**性质**：纯文档裁定（**不建表 / 不写库 / 不改代码 / 不改 agents.yaml / 不 commit**）
> **上游输入**：`流转/需求分解-任务单自动流转-PM.md`（F1–F8 / S1–S7 / §八 异常处置矩阵 38 行 / §九 分级·熔断·告警）+ `流转/提案-自动流转最小方案-以手动流程为基线-PM.md`
> **验收**：本件满足派件 §五 E1–E6｜**R11 不适用**（同 DS-AR-074 先例，PM 核对闭环）
> **基线**：工作区 `/home/super/workbuddy/fusion-trade`（=PM 主仓，`git-dir`==`git-common-dir`）· branch `master` · 立单提交 `92af158`（PM-1553）；**代码核对基准 = 当前 HEAD `16f8049`**（`agents.yaml` 在 `92af158` 之后经 `4a3193f`/`35a5756` 等提交改过链序，本件以 HEAD 现码为准，见 §〇）
> **边界遵守声明**：本件为唯一交付物，落 `虚拟团队/流转/`（PM 主仓权威落点）；未 `git add/commit/push`、未写索引行、未改 `agents.yaml`/代码、未建 `state/claims|heartbeat`、零写库。

---

## §〇 代码事实核准（前置 · 以 HEAD 现码为准，纠派件/提案/旧快照 5 处前提）

> 依 §九「先检索后裁决」，下列为本架构**逐文件实测**（`file:line` 可复核）。派件/提案及会话早期快照有 5 处与 **HEAD 现码**不符；照其裁定会落错，先纠再裁。**尤其 P6 决定链序方向，务必先读。**

| # | 派件/提案/旧快照说法 | HEAD 现码真相 | 影响 |
|---|---|---|---|
| **P1** | 派件 §一:36「dev 链**只有 `fs_queue`**」 | **属实且系用户裁定**：`agents.yaml:23-34 dev.adapters=[fs_queue]`（提交 `4a3193f` **PM-1519 用户裁定** dev 改走 GUI 常驻人工单通道；`zcode_oneshot`+`zcode_app` 两行**注释保留为恢复口径** :32-33，待 353/354/355 结案加回）。`agents_runtime.json` 有 `dev.zcode_app` 绑定但**链未引用→休眠无效** | 裁定 1② 非"dev 已在常驻"，而是**须尊重 PM-1519 在效人工裁定**（见裁定 1②） |
| **P2** | 旧快照「qa 链含 `resident`」 | **HEAD qa = `[zcode_oneshot, zcode_app, orca_cli, fs_queue]`（`agents.yaml:40-43`），已无 `resident`**；`adapters/` 亦无 `resident.py`，`loader.py:38-44 ADAPTER_TYPES` 未注册，若再引入 `type: resident` → **`UnimplementedAdapter`**（loader.py:89） | 幻影 `resident` 现不在链；勿据此设"常驻优先" |
| **P3** | 派件 §一:37 / §五候选表「`ACCEPTED_STALL_S`」 | `wakeup.py` 实际仅 `DONE_TIMEOUT_S=3600`（:66）与 `PARKED_REDELIVER_S=3600`（:69）；**无 `ACCEPTED_STALL_S`**。另有独立进程墙钟 `zcode_oneshot.py:53 DEFAULT_MAX_RUNTIME_S=7200` | 裁定 4 用真名；两层超时并存 |
| **P4** | 提案 §三.2/§五「角色**读 `state/dispatch/` 机读自取**」+「PENDING 增 `dispatch:` 字段」 | `state/dispatch/` **无任何代码消费者**（`fs_queue.py` 只写不读）；但 **push 交付侧已带路径**：`pointer_message`=`{单号,阶段,任务单 pointer_path,指令}`（`zcode_cli.py:38-42`），经 oneshot `--prompt`（`zcode_oneshot.py:227`）/ zcode_app `session/send` 注入；缺的是 **PENDING 文件侧**（`ensure_pending` 产出无 `pointer_path`，`orchestrator.py:224`）与字段命名（现名 `pointer_path` 非 `dispatch:`，`wakeup.py:218-227`） | 裁定 1/3/8：自取=人读面 or spawn 首条输入；勿臆造机读 dispatch 消费者 |
| **P5** | 裁定 1 候选 b 依据「done_receipt `_resolve` 只读 `state/hold/`」 | **无 `_resolve`**；实为 `_candidates`（`done_receipt.py:52`）扫 `state/receipts/`+`sessions/<role>/`，**不读 `state/hold/`**；DONE 按 front-matter `(task_id, stage)` 匹配（:138-148），归档名 `DONE_<task>_<stamp>.md`（:46） | 复合键 DONE 判定**已存在**（裁定 7），非待建 |
| **P6** | 派件 §二/候选 A「**常驻优先 + oneshot 降级**」 | **方向反了**。现网为 **oneshot 主链、zcode_app 观察期回滚兜底**（`agents.yaml:15-19` "删去 zcode_oneshot 即回落 zcode_app"）；因 zcode_app `session/send` 的 `accepted:true` 实测常伴**"假 running/静默"（§八8.2 / DS-DE-296）**，而 oneshot **detached spawn 非 resume**、`PM-1463` 实测 `--prompt` exit 0 可落 DONE（`zcode_oneshot.py:50`）——**oneshot 才是可靠唤醒**。`-32004` 是**旧常驻 resume** 问题，oneshot 从根规避（:10 "没有常驻运行时，从根消除 resident_deactivated/-32004/turn_killed"） | **裁定 1/8 主链=oneshot，非"常驻优先"** |
| **P7** | 需求 §八8.6 / `zcode_oneshot.py:13` "advance_cron 的 wakeup 无 timeout" | 现挂 crontab：`*/5 * * * * … scripts/advance_cron.sh`（`DS-DEV-330`，含 advance+wakeup、`last_rc` 探活、日志 `state/advance_cron.log`）；**历史事故 `PM-1388`：某次切换致 advance 推进器静默关停（log 停 2026-12-15），hold 永不新增→wakeup 无卡可扫→全局静默停摆** | 此事故正是**裁定 4 骨架心跳**要防的对象 |

> 其余实测锚点（供引用）：`orchestrator.py:269-271` `cmd_create` 对已存在 task 拒绝不覆盖（**一 task 一卡单态**）；`:58 NEXT_AFTER_DONE_RECEIPT`；`:195-207 alarm→state/alarm.jsonl`（现 5513 行）；`state/escalations.jsonl`(53)/`history.jsonl`(9391) 均在；**无** `state/heartbeat/`、**无** `state/claims/`。drift 实际写入 kind = `drift/index_regress/receipt_rejected/await_done/await_sign`（`orchestrator.py:348/384/404/411`，**无** `receipt_pending`/`no_next`）。

---

## §一 裁定 1 · F2 触发通道选型（唤醒走哪条链）

**① 问题**：qa 链首 `zcode_oneshot` 每次 spawn 新进程，实测偶发三类失败（Cloudflare 400 僵进程 / 1 请求半截 / 跑完不落盘，DS-QA-337 run2）；且 P6 显示链序方向、P1 显示 dev 在效人工裁定，选型须与现码一致。

**② 候选**：A 常驻优先 + oneshot 降级 / B 纯常驻 / C 纯 oneshot + 看门狗。

**③ 裁定 = 采纳「oneshot 主 + zcode_app/orca_cli 兜底 + fs_queue 人工自取」**（即对候选 A 的**方向修正**：主链不是常驻而是 oneshot；对候选 C 的**吸收**：配看门狗）：
- **主链**（现网已灰度，本件确认其为架构基线，**改配置归 DS-DEV-356/PM，本件不动 yaml**）：
  - 自动角色 `pm/qa/de`：`[zcode_oneshot, zcode_app, orca_cli, fs_queue]`（oneshot spawn 为可靠唤醒）；
  - `ar/guardian/supervisor`：保持 `[zcode_app, fs_queue]`（有绑定活会话，直推即可）；
  - 看门狗 = 裁定 4 心跳 + `DONE_TIMEOUT_S=3600` 墙钟重投。
- **③-1 投递自取路径**：可靠唤醒 = **oneshot detached spawn**，交付内容 = `pointer_message{单号,阶段,pointer_path,指令}`（`zcode_oneshot.py:227` + `zcode_cli.py:38-42`），**被 spawn 的一次性会话首条输入即"提醒"**，据 `pointer_path` 读派单；`state/dispatch`/`PENDING` 为**人读自取面**（P4：无代码消费者，**不新建机读消费者**——提案 §三.4-C 最慢 + §八8.2 死信）。
- **③-2 dev 纳入常驻/自动**：**尊重 PM-1519 在效用户裁定，本批暂维持 `dev=[fs_queue]` 人工通道**——实测 oneshot 与常驻 GUI 会话**并发时挂在启动阶段不发模型请求**（`agents.yaml:26-27`，墙钟 22min/零请求），故强推自动反致挂起。**冲突与解法**：2026-12-22 用户裁定 dev=GUI 人工单通道（`4a3193f`）；**恢复自动须按 `agents.yaml:32-33` 既定恢复口径**（353/354/355 三单结案后原样加回 `zcode_oneshot`+`zcode_app(FT_DEV_SESSION)` 两行，不改代码），**非本批强推**，并须先消解"并发挂起"根因。
- **③-3「qa 已验证常驻失效」表述须修正**：失效的是 **(a) 旧常驻 `resume` 会话（`-32004`，`zcode_oneshot.py:7` DS-DE-296 实测）**；**`zcode_oneshot`（spawn 非 resume）是解法**且已灰度通过，**不是**失效对象；qa 现偶发失败是 **spawn 侧**（400 僵进程 / 半截 / 不落盘）+ **假 running**，由 `DONE_TIMEOUT_S` 墙钟重投 + 裁定 4 心跳兜底。故 qa **不回退常驻**，而是保留 oneshot 主 + 兜底。

**④ 依据与落点**：`agents.yaml:15-19/40-43/26-34`；`zcode_oneshot.py:10/50/227`；`zcode_app.py:23`（次级）；`loader.py:89`；`wakeup.py:516-523`。**E1**：通道=oneshot spawn `--prompt`/zcode_app session/send、消费者=spawn 起的一次性会话（或绑定活会话）、落盘=`sessions/<role>/DONE_<tid>.md`（归档 `state/receipts/DONE_<tid>_<stamp>.md`），三段齐全。

---

## §二 裁定 2 · F4 claims 抢占协议规格

**① 问题**：提案 §三.2 有"取任务/销 claim"，但 claim 格式/落点/过期/查活性/留痕/原子性均未定；两角色同时取一张卡如何防竞态。现**无 `state/claims/`**，属规格设计。

**② 候选**：文件锁（`O_EXCL`）vs 目录锁（`mkdir` 原子）。

**③ 裁定（文件锁 + 复合键命名，对齐 oneshot 惯例）**：
- **落点/格式**：`state/claims/<task_id>__<stage>.json`（沿用 oneshot `__` 复合名，`zcode_oneshot.py:67-69`）。字段：`{task_id, stage, role, claimant:{session_id,pid}, claimed_at, heartbeat_at, ttl_s:7200, pointer_path, nonce}`。
- **过期=2h 依据**：对齐进程墙钟 `DEFAULT_MAX_RUNTIME_S=7200`（`zcode_oneshot.py:53`）；超时未续期即视为 abandoned 可抢占。
- **抢占前查活性判据（双条件，防误抢到在跑会话）**：`_pid_alive(claimant.pid)==False`（复用 `zcode_app.py:122`/`zcode_oneshot.py:99`）**且** `heartbeat_at` 超 `ttl_s` 才允许抢占；任一不满足 → 拒抢。
- **续期周期**：`heartbeat_at` 每 ≤`TTL/2`（建议 **900s = `agents.yaml:51 repeat_sec`**）touch。
- **抢占/冲突留痕**：`preempted_from`+`preempt_at`+`preempt_reason`（`dead_pid`/`ttl_expired`），写 `state/history.jsonl`（复用 `orchestrator.py:66-72`）。
- **与 PENDING 先后/原子性**：**PENDING=骨架可取清单**（`ensure_pending` 写 `sessions/<role>/PENDING_<tid>.md`，`orchestrator.py:224`），**claim=取件时锁**；取件动作=读 PENDING → 对 `<task>__<stage>` 以 **`O_EXCL` 原子创建**（复用 `fs_queue.py:31-44 _atomic_write` 语义）；同 (task,stage) 仅一个 claim 成功，其余 `EEXIST` 即弃。

**④ 依据与落点**：新建 `state/claims/`（现无）；原子写复用 `fs_queue.py:31`；活性复用 `zcode_app.py:122`。

---

## §三 裁定 3 · F3 `dispatch:` 字段解析约定

**① 问题**：`PENDING_<tid>.md`（`ensure_pending` 产出）现仅含 `task_id/stage/role/created_at`，**无派单路径**；角色据 PENDING 人工自取时须猜路径（违 §八8.3「不猜路径」）。注：push 侧 `pointer_message` 已带 `pointer_path`（P4），本裁定补 **PENDING 文件侧**一致性。

**② 候选**：PENDING 增 `dispatch:` 字段 / 复用既有 `pointer_path` / 其他。

**③ 裁定（复用既有命名，不引入第三套）**：
- **不新增 `dispatch:` 名**（dispatch pointer 与 `pointer_message` 均已用 **`pointer_path`**，`wakeup.py:218-227`；再造 `dispatch:` = 第三套命名，违同源精神）。
- **裁定 = `PENDING_<tid>.md` front-matter 增 `pointer_path:` 字段**，值 = 派单**仓相对路径**（与 push 侧同源），角色解析 = `repo_root / pointer_path`。
- **样例（供 E3 直接开读，取本单真实 pointer）**：
  ```
  ---
  task_id: DS-AR-075
  stage: check
  role: ar
  pointer_path: 虚拟团队/流转/派单-DS-AR-075-任务单自动流转-架构裁定-架构.md
  created_at: 2026-12-22T17:09:22Z
  ---
  ```
- **可解析判据**：`repo_root/pointer_path` 存在且可读 → 开读。
- **不可解析处置（§八8.3）**：字段缺失 或 路径不存在 → **跳过该卡 + L3 告警"dispatch 待补"**，**绝不猜路径**。

**④ 依据与落点**：`ensure_pending`（`orchestrator.py:224-237`）写 PENDING 时附 `pointer_path`（DS-DEV-356 落码）；命名对齐 `wakeup.py:221` / `zcode_cli.py:40`。

---

## §四 裁定 4 · F6/F7 心跳与超时（两层）

**① 问题**：现仅 DONE 墙钟 `DONE_TIMEOUT_S=3600`；无周期心跳文件，分不清"角色慢"与"骨架停"；且 `PM-1388` 曾发生 **advance 推进器静默关停致全局停摆而无人知**（P7）——自动流转后此风险放大。

**② 候选**：复用 `state/oneshot/<task>__<stage>.json`（有 pid/spawned_at 无周期 tick）/ 新建专用心跳。

**③ 裁定（两层心跳，分离触发）**：
- **(a) 骨架存活心跳**：新建 `state/heartbeat/skeleton.json`，`advance_cron.sh` 每跑写 `{at, rc}`；**停摆判据** = 连续 3× cron 间隔（`*/5`=300s → **900s**）未更新 → **L3 全局告警**（正是 P7 `PM-1388` 事故要捕获的）。reason=`heartbeat.stall`。
- **(b) 任务级心跳**：新建 **`state/heartbeat/<role>_<task>.json`**（E4 指定格式），spawn 进程每 ≤`TTL/2`（900s）写 `{task_id, stage, role, pid, last_tick}`；**卡死判据** = `last_tick` 超 **1800s（=宿主 idle_s）** 且 `_pid_alive(pid)==False` → 判 hang → 走 L0 重投。reason=`task.hang`。
- **超时取值锁定**：DONE 重投 **3600s**（保留 `wakeup.py:66`，**勿引用不存在的 `ACCEPTED_STALL_S`**，P3）；parked 重投窗口 **3600s**（`wakeup.py:69`）；进程墙钟 killpg+重 spawn **7200s**（保留 `zcode_oneshot.py:53`，同 §九9.1 L4">2h"）；idle 心跳超时 **1800s**。各为独立 reason。

**④ 依据与落点**：新建 `state/heartbeat/`；`_pid_alive` 复用 `zcode_app.py:122`；cron 落点 `scripts/advance_cron.sh`。**E4**：「骨架心跳停 900s」与「任务卡 7200s」两条**不同 reason**（`heartbeat.stall` vs `max_runtime`/`task.hang`）可分别判。

---

## §五 裁定 5 · F8 单层判定合一 —— ⚠️ 须用户拍板

> **本节单列：改动对象为 `纲领/01-状态与流程定义.md`，本裁定只给方向、不改制度文本；须经用户拍板后方可作为 DS-DEV-356 实现依据**（派件 §二-5/§五 锁定）。

**① 问题**：骨架 `state` / 卡片 `stage` / 索引 `status_word` / 快照四方，在 `pm-review` 处本就断链；四层判定互相矛盾。

**② 候选**：卡片为唯一事实源（索引降级视图）/ 保留四层互为校验 / 其他。

**③ 裁定（单层：卡片 stage 为唯一事实源）**：
- **确证断链**：`state_map.py:27-41 STATE_TO_WORD`，`pm-review`/`test-review` 两 key → **None**（:68-69 `state_word` 返回 None 不抛错；`:10` 注释"pm-review 索引不落词"）→ 卡片有 `stage=pm-review`、索引 `status_word=None`，**现"四层"在 pm-review 处已天然断链**，`advance` drift（`orchestrator.py:315`）在此易误报。
- **裁定 = 以卡片 `stage` 为唯一事实源，索引 `status_word` 降级为派生视图**（§八8.8"卡片为唯一事实源，索引降级为视图并提示刷新"L2）；drift 不再因"卡片进 pm-review 而索引无词"报错——`state_word=None` 视为"骨架内部态，索引无对应词"而非"漂移"。
- **单一结论规则**：冲突样本"卡片=pm-review、索引=复核通过" → **取卡片 stage**，索引侧仅提示"刷新为 pm-review 视图"，不判 FAIL。

**④ 须用户拍板项（明列）**：
1. 是否将"卡片 stage 为唯一事实源、索引 status_word 降级为视图"写入 `纲领/01`（**动制度文本，架构不擅改**）；
2. 拍板通过后，DS-DEV-356 依此调整 `advance` drift 语义（`orchestrator.py:315`/`three_read`），**不改受控六词本身、不改索引状态列写入分权**。

**⑤ 依据与落点**：`state_map.py:10/27-41/68-69`；`orchestrator.py:315`；`纲领/01`（改动对象，待拍板）。**E5**：单层判据对冲突样本产出单一结论（卡片为准），不再互相矛盾。

---

## §六 裁定 6 · 环节 3/4「pending 无动作」告警等级

**① 问题**：骨架投递成功（`accepted:true`）但下游迟迟无动作，告警走 L 几级。

**② 候选**：L1 直接告警 / L2 hold / L3 人工介入。

**③ 裁定 = L2（hold + alarm，不静默），依 §九9.1 L2 定义"重试后同环节二次失败→hold 停本卡+告警"**：
- **升级路径**：首现"accepted 但 T(=3600s) 内无 claim 无 DONE" → **L0 重投 1 次并标"可疑投递"**（§八8.4，正是 zcode_app "假 running"，P6）；二次仍无动作 → **L2**（写 hold + alarm）；连续 3 次未成 或 45min 无进展 → 升 **L3**（§九9.1，`agents.yaml:54 upgrade_after_min=45`）。
- 告警落点：`state/alarm.jsonl`（复用 `orchestrator.py:195-207`）+ `state/escalations.jsonl` 待转发清单（§九9.3）。

**④ 依据与落点**：`orchestrator.py:384/404`（receipt_rejected/await_done hold）；`agents.yaml:52-54`（max_wakes=3/upgrade_after_min=45）；§九9.1。**E6** 之一：pending 无动作=L2 已定。

---

## §七 裁定 7 · 同键唯一 + done_receipt 复合键

**① 问题**：同 task 两阶段 DONE 能否区分；同 (task,stage) 两次投递队列文件不重复。

**② 候选**：DONE/PENDING 文件名加 stage / done_receipt 加 stage 匹配（键名不动）。

**③ 裁定（复合键已具能力，键名不改，按单态卡模型分层保证）**：
- **单态卡模型**：`cmd_create` 对已存在 task 拒绝（`orchestrator.py:269-271`）→ 一 task 一卡、同一刻仅一 stage 在途 → `PENDING_<tid>.md`/`DONE_<tid>.md` 按 task 键**不并发双 stage**。
- **跨阶段历史持久化**：DONE 落定归档为 `state/receipts/DONE_<task>_<stamp>.md`（带时间戳，`done_receipt.py:46/55`）→ 两阶段各自留痕，**可区分**。
- **stage 匹配已实现**：`done_landed(task_id, stage, role)` 按 front-matter `(task_id, stage)` 相等判定（`done_receipt.py:125-148`）→ **同 task 两阶段 DONE 天然不混淆**。
- **投递侧唯一**：claim 按 (task,stage) 命名（裁定 2）；`state/oneshot/<task>__<stage>.json` 复合名（`zcode_oneshot.py:67-69`）；dispatch pointer `<role>/<task>.md` 同键覆写（`fs_queue.py:75`，`_same_payload` 比对含 stage，:68-83）。
- **E7**：同 (task,stage) 两次投递 → dispatch 覆写=1 文件 + oneshot 存活 skip duplicate=1 → 队列内该键文件数 **== 1**（无重复）。

**④ 依据与落点**：`done_receipt.py:125-148`；`fs_queue.py:75/68-83`；`zcode_oneshot.py:67-69`；`orchestrator.py:269-271`。

---

## §八 裁定 8 · 「提醒如何被常驻会话感知」—— 唯一结论

**① 问题**：唤醒已实现（`wakeup.deliver_chain`），但未定的是"提醒如何被（角色会话）感知并转成取任务→落 DONE"。

**② 候选**：fs_queue 机读唤醒 / zcode_app session/send 推送 / oneshot spawn 首条输入 / 其他。

**③ 裁定（唯一结论，按角色链首分类，不留悬置）**：
> **可靠感知通道 = `zcode_oneshot` detached spawn 起一次性角色会话，交付内容 = `pointer_message`{单号, 阶段, `pointer_path`, 指令}（`zcode_cli.py:38-42`，经 argv `--prompt` 注入 `zcode_oneshot.py:227`）——该会话由本次 spawn 而生，其首条输入即"提醒"，故天然"感知"；据 `pointer_path` 读派单 →（建 claim，裁定 2）→ 执行 → 落 `sessions/<role>/DONE_<tid>.md` → 销 claim → 回报。**
> 分角色（唯一对应，无多选）：
> - **oneshot 链首（pm/qa/de）**：= 上句，**spawn 交付**（主，可靠，规避 `-32004` 假 running）；
> - **zcode_app 链首（ar/guardian/supervisor）**：`session/send` 推入 `agents_runtime.json` 已绑定活会话（`zcode_app.py:23`），但 **`accepted:true ≠ 开工`**（§八8.2 假 running），故为**次级/补充**，须叠 `DONE_TIMEOUT_S` 墙钟重投；
> - **dev（仅 fs_queue，PM-1519）**：骨架落 `state/dispatch/dev/<task>.md` 指针，**由人工读自取**（无代码消费者，P4）。

- **排除 B（会话内轮询）**：ZCode 会话回合制，无自触发后台喂回模型（提案 §三.4-B，实测成立）。
- **排除"新建 dispatch 机读消费者"**：现无消费者（P4），dispatch 文件仅任务级、需新建解析代码=最慢（§八8.2 死信）。
- **绑定表以 `state/agents_runtime.json` 为准（注册表 > yaml）**；链序与裁定 1 一致。

**④ 依据与落点**：`zcode_oneshot.py:10/227`；`zcode_cli.py:38-42`；`zcode_app.py:23/328-348`；`agents_runtime.json`；`wakeup.py:523`。**E8**：通道=oneshot `--prompt`（主）/zcode_app session/send（次级）/dev 人工读 dispatch；消费者=spawn 起的一次性会话 / 已绑定活会话 / 人；感知=首条输入携 `pointer_path`→读派单；可直接写测试场景（oneshot spawn→断言会话据 pointer_path 读派单并落 DONE）。

---

## §九 裁定 9 · 幂等与时钟

**① 问题**：同 (单,阶段) 重复 create/投递如何幂等；`cmd_create` 幂等是否足够；时钟源用哪个。

**② 候选**：进程级幂等 / 文件存在即不重投。

**③ 裁定（两层幂等并存 + UTC 单调源）**：
- **建卡侧**：`cmd_create` 已幂等（`task_path` 非空即拒不覆盖，`orchestrator.py:269-271`）——**对建卡足够**。
- **投递侧**：**(a) 进程级**——oneshot `_pid_alive`→同 (task,stage) 存活即 skip duplicate（`zcode_oneshot.py:16-19`，已实现）；**(b) 文件级**——`done_landed(task,stage)` 命中→advance 不重投（`orchestrator.py:368`）。二者共保不重复投递。
- **破 dedup 窗**：重投时 content 附 **nonce**（§八8.2:99「600s dedup 窗吞重投」→ 变更指纹破窗）；`zcode_app` 现 `skipped_duplicate`（`zcode_app.py:357`）须带 nonce 才放行真重投。
- **时钟源**：统一 **UTC**（`spawned_at/created_at/last_tick` 均 `…Z`，如 oneshot json）；骨架写时间用 `now_iso()`；**禁本地时区混用**（§九9.4「单调时钟，系统时钟跳变不误触发」）。

**④ 依据与落点**：`orchestrator.py:269-271/368`；`zcode_oneshot.py:16-19`；`zcode_app.py:357`。**E9**：注入"同单重复 create"→拒（:271）；"DONE 已落再 advance"→done 命中不投（:368）；均不重复投、写 escalations 留痕。

---

## §十 E1–E6 验收映射（一屏）

| E | 判据 | 本件对应 | 结论 |
|---|---|---|---|
| E1 | 投递→开工三段齐全（通道/消费者/落盘名） | 裁定 1③ + 裁定 8③ | ✅ |
| E2 | 每条裁定给具体落点（文件+字段），PM 可据此派 DS-DEV-356 | §〇 + 各裁定④落点 + §十一汇总 | ✅ |
| E3 | PENDING 含派单路径样例，可解析打开 | 裁定 3③ 样例（`pointer_path`） | ✅ |
| E4 | 心跳落点 + 超时取值；骨架停/任务卡两条不同触发可判 | 裁定 4③（`heartbeat.stall` vs `max_runtime`/`task.hang`） | ✅ |
| E5 | 冲突样本"卡片=pm-review、索引=复核通过"按裁定 5 给单一结论 | 裁定 5③④（卡片为准，索引降级视图） | ✅ |
| E6 | §八每行 L 有取值来源；熔断三条件阈值有依据；pending 告警等级已定 | 裁定 6（L2）+ §十二阈值 + 裁定 7 | ✅ |

---

## §十一 落点汇总 + DS-DEV-356 实现边界

**待建（现不存在，DS-DEV-356 落码）**：`state/claims/`（裁定 2）、`state/heartbeat/{skeleton,<role>_<task>}.json`（裁定 4）。
**待补字段（改既有写函数，非本件）**：PENDING 增 `pointer_path`（裁定 3，`ensure_pending` `orchestrator.py:224`）；重投 nonce（裁定 9，`zcode_app` deliver）。
**链序现状确认（非本件改动，归 PM 配置）**：`pm/qa/de=[zcode_oneshot, zcode_app, orca_cli, fs_queue]`、`ar/guardian/supervisor=[zcode_app, fs_queue]`、**`dev=[fs_queue]`（PM-1519 在效，恢复须按 `agents.yaml:32-33` 口径 + 先消解并发挂起）**——本件仅确认其为架构基线，不改 yaml。
**待拍板（须用户）**：`纲领/01` 单层判定入文（裁定 5）。

**DS-DEV-356 硬边界（继承派件 §四 + 需求分解 §五）**：不改受控六词 / 不建第二状态表 / 不替角色作实质判定 / 不改 `sign --back-to` 语义 / 实质判定权归角色（§八8.7"机器至多校验证据格式与文件域"）/ 不强推 dev 自动（尊重 PM-1519）。

---

## §十二 阈值锁定（承 §九，本件确认取值）

- **L0 自动重试**：900s × 2ⁿ，max 3（`agents.yaml:51-52 repeat_sec=900, max_wakes=3`）；
- **L1 链内降级**：链序 `[zcode_oneshot, zcode_app, orca_cli, fs_queue]`（自动角色）；
- **L2 hold+告警**：同环节二次失败 / pending 无动作（裁定 6）→ 停本卡；
- **L3 人工**：连续 3 次未成 或 45min 无进展（`agents.yaml:54 upgrade_after_min=45`）/ dispatch 解析不到（裁定 3）/ 通道无消费者（§八8.2）/ 骨架心跳停 900s（裁定 4，P7 事故）；
- **L4 停单**：同 (单,阶段) 累计 ≥6 次失败 或 单卡故障 > 2h（= MAX_RUNTIME 7200）；
- **单卡熔断**：≥6 次 → hold + 告警"已停"；**角色熔断**：同角色连续 3 卡在环节 4 失败 → 停用该角色自动投递；**全局熔断**：5min 内 ≥5 卡失败 或 骨架心跳停 900s → 整体降级手动；
- **告警渠道**：`state/escalations.jsonl`（骨架写）+ 待转发清单（由会话转发，§九9.3，避免"告警需人看才能告警"死循环）。

---

## §十三 须用户拍板 / 移交 PM

**须用户拍板（阻塞 DS-DEV-356 实现依据）**：
1. **裁定 5** — `纲领/01` 单层判定入文（架构不改制度）；
2. **裁定 1②** — dev 是否结束 PM-1519 人工通道、恢复自动（须先消解 oneshot×常驻 GUI 并发挂起，按 `agents.yaml:32-33` 口径）。

**移交 PM（系统线 DS-\* 归 PM，本架构不代办）**：
- **台账回合**：本架构**未自行追加**——实测台账 `## 回合 PM-xxxx`（无点）与 `## 回合 · AR-xxx`（有点）两命名空间交叉，git message PM-1553 与 `## 回合 · PM-` 标题最大 PM-1546 已不同步，且 QA-342 回合正被并行会话写入（工作区 `M`）；**建议 PM 结案时统一记 `PM-15xx` 回合**，避免并发追加再撞号（AR-118 刚发生同类撞号）；
- 索引 #691 状态推进（已派发→待复核/结案，§六.4 架构不写索引行）；
- **DS-DEV-356 派单**（本裁定件为其 §六 输入；§十一 已列待建/待补/待拍板三类）；
- 派件 §十 基线 `d92b52d` 与提示词 `92af158` 之差：`92af158`(PM-1553) 为本单创建提交为准，`d92b52d` 为其父；**代码核对另以 HEAD `16f8049` 现链序为准**（P1/P2/P6）。

---

*架构 · 2026-12-23 · DS-AR-075 裁定件（9 项 · 纯文档 · 零代码/零写库/不改 yaml/不 commit · R11 不适用 · 裁定 5 须用户拍板 · §〇 以 HEAD 现码纠 5 处前提 · 落点均实测 file:line）*

---

## §十四 落点补正（DS-QA-338 C3/C4 补正 · DS-AR-076）

> **本节为 DS-QA-338 R11 复核 C3/C4 六项 CAVEAT 的补正**，按 `纲领/04` R7「追加同件、不删改原文」追加于裁定件末尾；**§一~§十三 原文一字未改**。**冲突时以本节为准**（E4）。
> **编号说明**：派件/索引称「§十三 落点补正」，因原文 §十三「须用户拍板/移交 PM」已占用，顺延为 **§十四**，内容与要求完全一致（E4）。
> **核对基准**：`git diff 766a25d..HEAD` 对 `fs_queue / writeback / done_receipt / zcode_oneshot / zcode_cli` **零改动**，下列行号两 commit 通用；**`agents.yaml` 工作区有并行会话未提交 +2 行，本节行号取 committed HEAD（=`766a25d`），非工作区**。

### 十四-A 行号/函数名补正（C3-1…C3-5，纯落点，不改结论）

| # | 原文位置（原引用） | CAVEAT | 正确落点（HEAD 实测） | 说明 |
|---|---|---|---|---|
| A1 | §二③「复用 `fs_queue.py:31-44 _atomic_write`」 | C3-4 | **`writeback.py:79 def _atomic_write`** | `fs_queue.py` 无此函数、无 `O_EXCL`；O_EXCL 原子写在 `writeback` |
| A2 | §〇P5 / §七③「`done_receipt.py:52 _candidates`」 | C3-5 | **`done_receipt.py:85 candidate_dirs` / `:94 iter_done_files`** | 无 `_candidates`；扫 receipts+sessions 的是这两函数 |
| A3 | §二③ / §十二「`agents.yaml:51 / 52-54 / 54`」 | C3-1/2/3 | **`:65 repeat_sec=900` / `:67 max_wakes=3` / `:68 upgrade_after_min=45`**（committed HEAD） | 工作区另有并行 +2 行未提交，**勿以工作区行号为准** |
| A4 | §二③ / §七③「`zcode_oneshot.py:67-69`」 | C3 汇总 | **`:75-80`**（`_oneshot_dir:75` / `_state_path:79` 构造 `{task_id}__{stage}.json` :80 / `_log_path:83` 构造 `.log:84`）；另 `:9-13`（docstring detached）/`:50`（PM-1463 实测 exit0）/`:219`（`--prompt pointer_message`）/`:224`（`start_new_session`） | 原 `:67-69` 因文件增长下移；`--prompt` 注入精确在 `:219`（QA 报告 `:232` 为 deliver 方法区，非注入点） |

### 十四-B 语义补正（C4-1 / C4-2，登记取舍，阈值数值不变）

**B1（C4-1 · 裁定 6 的 L2 语义引述不实）**
- 原 §六③ 引「依 **§九9.1 L2 定义**『重试后同环节二次失败→hold 停本卡+告警』」——**引述不实**。QA 实测 **§九 9.1 L2 原文 =「结构退回：回上游补齐，不判 PASS/FAIL（结构门/证据格式门）」**，与「下游无动作 hold」**语义不同**，且「§九 L2 = hold+告警」在 §九 原文不存在。
- **补正（取舍）**：§九 L2 = **结构退回**（结构门/缺章节，见 §八8.7），与「pending 无动作」是不同故障类。裁定 6 的「pending 无动作」应表述为 **「重试耗尽 hold（非结构退回）」**，**不复用 §九 的 L2 标签**：①首现 accepted 但 T(3600s) 内无 claim/无 DONE → L0 重投 1 次；②二次仍无动作 → **hold + alarm（称「重试耗尽 hold」，不叫 L2）**；③连续 3 次或 45min → 升 L3 人工。**结论不变**（hold+alarm、不静默、非直接 L3），仅澄清等级命名不与「结构退回」混淆。

**B2（C4-2 · §八8.4 与 §九 L4 矛盾未消解）**
- 矛盾：§八8.4 写「MAX_RUNTIME 到点 killpg(7200s) → 不计 delivered 重投；**同卡累计 ≥2 次即 L3**（任务粒度太大）」；§九 9.1 L4 写「同(单,阶段)累计 **≥6 次** 或 单卡 **>2h** → 停单」。裁定 4③(b) 采 §九 L4，未登记矛盾。
- **补正（取舍结论）**：**以 §九为主、吸收 §八8.4 的早期信号，三档叠加（不互斥）**：①单次 MAX_RUNTIME=7200s 到点 killpg + 重投（§九，保留）；②**同卡连续 2 次 killpg → L3 告警「任务粒度过大，建议拆单」**（采纳 §八8.4，不等到 6 次）；③同(单,阶段)累计 ≥6 次 **或** 单卡 >2h → **L4 停单**（§九）。
- **DS-DEV-356 实现以本取舍为准**：killpg 后按「2 次→L3 提示 / 6 次或 >2h→L4 停单」双阈值；**阈值数值（7200s / ≥6 / >2h）不变**。理由：§八8.4 的「≥2 次」是"粒度过大"的**早期诊断**，与 §九 L4 的"停单"是不同层级，叠加即可消解矛盾。

### 十四-C 补正后仍不适用的旧引用（E5 · DS-DEV-356 勿再引用）

- `fs_queue.py:31-44 _atomic_write` → 用 `writeback.py:79`
- `done_receipt.py:52 _candidates` → 用 `done_receipt.py:85/94`
- `agents.yaml:51 / 52-54 / 54`（退避阈值行）→ 用 `:65 / :67 / :68`（committed HEAD）
- `zcode_oneshot.py:67-69`（状态文件）→ 用 `:75-80`；`--prompt` 注入点用 `:219`（非 `:232`）
- 「§九9.1 L2 = 重试后二次失败→hold+告警」→ **该表述在 §九不存在**；裁定 6 的 hold 改称「重试耗尽 hold」（十四-B1）
- 裁定 4③(b) 单采「§九 L4 >2h」→ 改为「§八8.4 2 次→L3 + §九 ≥6次/>2h→L4」叠加（十四-B2）

### 十四-D 结论不变声明
本节仅补正落点行号与 L2/L4 语义登记；**DS-AR-075 九项裁定结论、§十二 阈值数值、裁定 5 须用户拍板项、裁定 1②（dev 人工通道 + 恢复口径）均不变**；补正后本件仍为 **DS-DEV-356 唯一设计基线**。

---

*架构 · 2026-12-23 · DS-AR-075 裁定件（9 项 · 纯文档 · 零代码/零写库/不改 yaml/不 commit · R11 不适用 · 裁定 5 须用户拍板 · §〇 以 HEAD 现码纠 5 处前提 · 落点均实测 file:line · §十四 DS-AR-076 落点补正）*