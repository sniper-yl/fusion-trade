# PM 范围界定：DS-DEV-337 · 全自动流转剩余需求收口

> **单号**：DS-DEV-337（拟）　**索引**：#662（待 PM 新建）　**界定时间**：2026-12-16
> **界定人**：PM（本会话）　**前置依赖单**：DS-DEV-330（#655 结案）、DS-DEV-334（#659）、DS-DEV-336（#661 结案）
> **R11 适用**：是（代码改动 + 告警/计数判据裁定，不属纯文档单）

---

## 一、先划清边界：已闭环的不重做

| 单号 | 索引 | 闭环内容 | 状态 |
|---|---|---|---|
| DS-DEV-330 | #655 | M1–M5 适配层主体：`adapters/{base,null,fs_queue,orca_cli,zcode_cli}.py`、`config/agents.yaml`、`wakeup.py`、`advance_cron.sh`；删除 `~/.orca/wb-sign-notify/hold_wakeup.py` 与 `zcode_bridge.py`（迁入 `zcode_cli.py`） | 结案 |
| DS-DEV-334 | #659 | wakeup 投递改为可触发执行：`session/send` 对 idle 角色会话由"只入队"改为"触发执行" | 结案 |
| DS-DEV-336 | #661 | 投递失败兜底告警：`delivery_watch.py` 读 `state/wakeup.jsonl`，连续 N 轮无 `delivered` → 写 `state/alarm.jsonl` | 结案 |

**结论**：设计文档 `虚拟团队/任务全自动流转闭环的设计方案.md` §4 的 **M1–M5 已全部落地**，七角色投递链已就位（`pm/dev/qa/ar/de/guardian/supervisor`，注册表 7 键齐，`load_chain` 零警告）。

---

## 二、剩余缺口（逐项有实测证据，非推测）

### G1：`max_wakes` 升级阀锁死不退（336 实测根因，**高**）
- **证据**：`state/escalations.jsonl` 现存 3 条——`DS-DEV-334/check/dev`、`DS-DEV-336/test/qa`、`DS-DEV-336/pm-review/pm`。一旦某（单号, 阶段）触发 `wakes >= max_wakes(3)`，`wakeup.py` **永久停止对该阶段投递**。
- **缺陷**：`_successes()` 只按 `(task_id, stage)` 计数，**阶段推进后不清零**。336 实测：`test` 阶段锁死后，`advance` 进到 `pm-review`，`pm-review` 仍被锁（因同名 task_id 的历史计数残留）。
- **后果**：不是"告警了"，而是**投着投着就静默断了**，且无任何一方感知——这是"全自动流转"最大的单点故障。
- **337 动作**：
  - (G1-a) 阶段切换时 `_successes` 清零（推进即视为"上一阶段已响应"）。
  - (G1-b) 升级后自动降级：角色补落 DONE / `advance` 推进后，`escalate(...)` 返回 `False` 的幂等判据外，新增 `clear_on_progress` 推进即清除升级记录。
  - (G1-c) 退避计数与升级计数分离：`backoff exhausted` 不等于"角色不响"（336 实测 `wakeup.jsonl` 74.7% 为 `skipped/backoff`，属正常限速），不得混用同一计数器。

### G2：DONE 回执命名不兼容（336 实测，**高**）
- **证据**：`v1bridge.collect()` 期望 `sessions/<role>/DONE_<task_id>.md`；QA 实际落盘 `DONE_DS-QA-312.md`（自身单号）→ 不认，`advance` 无法消费，336 因此触发 PM 定向补救投递。
- **现状**：命名约定已写入 `v1bridge.expected_role`，但**只有正向校验、无兼容层**——对方落错名就断链，无容错。
- **337 动作**：
  - (G2-a) `collect()` 增加双路径回退：先找 `DONE_<task_id>.md`，未找到则扫 `sessions/<role>/DONE_*.md`，按内容解析 `task_id`；命中则记录 `warning=命名不合规` 但**接收**。
  - (G2-b) 告警：不合规命名写 `state/alarm.jsonl`（`naming_drift` 原因），推动对方改习惯，**同时不阻断流转**。
  - (G2-c) 加固文档：`v1bridge.py` 头部 + `agents/<角色>.md` 交付章节双处写明命名约定。

### G3：产出态判据可被"僵尸回合"绕过（336 实测，**中-高**）
- **证据**：`_hold_after_delivery` 以 `stateRevision` 变化 / "回合已起" 判定对方已干活；实测存在 assistant 零输出但回合已起的情形（336 冷唤醒 QA 首投即如此）。
- **后果**：`max_wakes` 升级阀据此计数 → 误判"对方不响应" → 锁死。
- **337 动作**：
  - (G3-a) 产出内容指纹校验：`pointer_message` 注入的 `task_id` 必须出现在对方回合输出文本中，否则不计 `delivered`、计 `no_content`。
  - (G3-b) 僵尸回合阈值：连续 2 轮 `no_content` 才触发升级，单轮只告警。

### G4：升级事件无人消费（设计 §4.10 验收标准 #4 未实测，**中**）
- **证据**：`escalations.jsonl` 3 条记录**只写不读**；`delivery_watch.py` 只盯 `wakeup.jsonl` 的 delivered 缺失，不读 escalation。
- **后果**：336 的 3 条升级事件直到 PM 人工看日志才发现，全自动链路里就是"静默断链"。
- **337 动作**：
  - (G4-a) `supervisor` 角色定时消费 `escalations.jsonl`（`digest_sec=10800` 口径），按线汇总写 `state/alarm.jsonl` 推 PM。
  - (G4-b) `board` 显示 `esc=N`（设计 §4.5 已留接口，未连线）。

### G5：git 提交仍纯手工（设计 §4.12 现状 20%，**中**）
- **证据**：336 结案 `commit 1475301` 由 PM 手动拼 message、手动 `git add -u` 逐个点名。
- **337 动作**：
  - (G5-a) 新建 `scripts/commit_release.py`：读 `state/done_inbox/<tid>__<stage>.json` 的四字段锁定表（归属线 / 编号 / 判据 / 交付物边界），显式 `git add` 点名（**禁 `git add .`/`-A`**），生成带编号 commit message，`git push`。
  - (G5-b) 前置校验：`scripts/pre_dispatch_check.sh` 的三源一致性在提交前再跑一次（只读）。
  - **红线保留**：提交**判据**仍由 PM/守门人人工拍板，脚本只负责"拍板后一键执行"；不自动提交。

### G6：`done_inbox` 清理（330 P3 承诺未落地，**低**）
- **证据**：`orchestrator/v1/state/done_inbox/DS-DEV-336__test.json` 仍存在（mtime 12-16 02:04）；330 派单 §P3 承诺"清理前逐条核实 + 安全快照"。
- **337 动作**：逐条核实（收据仍在 `state/receipts/` + 任务已结案台账可查）→ `scripts/db_snapshot.py` 快照 → 清理 → 落 `state/done_inbox/_cleared.jsonl` 留痕。

### G7：dev 会话注册表漂移（**中**）
- **证据**：`state/agents_runtime.json` 的 `dev` 键指向 `sess_1038e082`，但该会话 rollout 已被平台回收（336 实测 SendToSession 返回 `sessionNotFound` 级失败）→ dev 阶段投递链实际断链，所有 DS-* 单 dev 阶段只能落到 `fs_queue`（人工轮询）。
- **337 动作**：
  - (G7-a) `loader.load_chain` 增加存活探活：目标会话无 live rollout 时自动降级 `fs_queue` 并写 `state/alarm.jsonl`（`session_dead`），**不阻塞 advance**。
  - (G7-b) 建议用户新建 dev 会话后补注册表（337 只改探测逻辑，不代会话创建——会话 ID 由用户侧平台生成，PM 无法代填）。

### G8：三场设计验收演练未实测（设计 §4.10 标准 #3/#4/#5，**中**）
- **证据**：330 结案时仅验证了 M1–M5 功能等价（零平台回归 + 换平台演练），**降级演练**（kill 目标会话 → 30s 落 `fs_queue`）、**升级演练**（45min 内 escalation 可见）、**红线回归**（代写 DONE 被 `safeio` 拒绝）三者均未实测。
- **337 动作**：补 `orchestrator/v1/tests/` 用例覆盖三条，复用现有 `test_done_guard.py` 框架。

---

## 三、明确**不纳入** 337 的项（避免范围蔓延）

| 项 | 理由 | 去向 |
|---|---|---|
| 新增适配器（Trae / DeepSeek harness） | 适配器契约已固化为 `adapters/base.py` 接口，新增只需实现接口 + 改 `agents.yaml`，属"配置变更"非"架构缺口" | 按需单派，不入 337 |
| 策略线全自动（SL-*） | 守门人线状态机与 DS- 线共用同一套 `orchestrator`，但 SL- 派单/判据由守门人定，PM 不越线 | 守门人视需要另立 SL- 单 |
| `data/` 入库链（dsde155） | 与任务流转无关，属数据工程线（R-4 滞后已由同步落地自愈） | 不纳入 |
| 常驻 app-server 保活（每 role 一个长期进程） | 336 已实证 `zcode_app._deliver` 冷启动可行（冷起 8.2s session/send accepted），常驻是运维优化而非流转正确性前提 | 如需，另立运维单 |
| 第三套复权口径 / `adj_factor` 缺口 | 红线 R11 禁止引入第三套复权口径；缺口由 PM 另派 DS-DE-200 路线 | 严禁纳入 |

---

## 四、337 交付物清单（派单时锁定）

| # | 产物 | 改动面 | 对应缺口 |
|---|---|---|---|
| E1 | `wakeup.py`：`_successes` 跨 stage 清零 + `clear_on_progress` | `orchestrator/v1/wakeup.py` | G1-a, G1-b |
| E2 | `wakeup.py`：退避计数与升级计数分离 | `orchestrator/v1/wakeup.py` | G1-c |
| E3 | `v1bridge.collect()` 双路径回退 + 命名漂移告警 | `orchestrator/v1/v1bridge.py` | G2 |
| E4 | `zcode_app._hold_after_delivery` 内容指纹校验 | `orchestrator/v1/adapters/zcode_app.py` | G3 |
| E5 | `supervisor` 消费 `escalations.jsonl` 汇总 | `orchestrator/v1/` 新增 `supervise.py` | G4 |
| E6 | `scripts/commit_release.py` 四字段提交脚本 | `scripts/` 新增 | G5 |
| E7 | `done_inbox` 清理脚本 + 留痕 | `scripts/` 新增 | G6 |
| E8 | `loader.load_chain` 存活探活 + `session_dead` 告警 | `orchestrator/v1/adapters/loader.py` | G7 |
| E9 | 降级/升级/红线 三场演练用例 | `orchestrator/v1/tests/` | G8 |

**基线**：`1475301`（336 结案后 HEAD）
**预估改动**：~350 行新增（E1–E9），**主路径零改动**——与 336 的 `delivery_watch.py`（533 行新增、主路径零改动）同模式。
**预估 R11**：`DS-QA-313`（312 之后号段，派单时重算）
**预估结案编号**：`PM-1413`（台账 PM 线当前最大 1411，漂移则重算）

---

## 五、派单前置核实（PM 已填）

| 核查项 | 结果 |
|---|---|
| 白名单检查 | DS-DEV-337 不在白名单（白名单：DS-QA-034、DS-AR-046、DS-DE-101、DA-SYS-05、hm_map registry 写库、DA-SYS-05 解锁）→ 不适用 |
| 索引实行已读 | 系统线末行 #661（DS-DEV-336，结案）；#662 空闲（grep 零命中） |
| 台账最新回合已读 | 末尾 PM-1411（de/guardian/supervisor 产出态确认完成）；无 337 执行回合 |
| 交付件 mtime | 无交付件（新派单）；336 交付件 `交付-DS-DEV-336-投递失败兜底告警-开发.md` mtime 2026-12-16 09:11，sha256 首 16 `657369e22ef65376` |
| 三源一致性 | **一致**（索引结案 / 台账无在办 / 无交付件冲突） |
| `scripts/pre_dispatch_check.sh DS-DEV-337` | ✅ 通过（EXIT=0，PM 人工确认三源一致） |

---

## 六、为什么是"一张收口单"而不是拆多张

设计 §4.12 给出端到端无人值守约 40% → M1–M6 后约 85%。**当前实测卡在 55% 左右**，瓶颈不是"功能没做"，而是**三个机制互相咬合的连环坑**：

```
投递成功但对方没干活
  → _hold_after_delivery 误判"回合已起" = 已干活（G3）
  → _successes 计一轮"未响应"，跨 stage 不清零（G1-a）
  → 达 max_wakes 停投，escalation 只写日志无人读（G1、G4）
  → advance 推进后 DONE 命名不认，消费失败（G2）
  → 四条链路同时断，全链路回到人工
```

**这四个节点必须同批修**：单修 G2（命名）会被 G1 锁死；单修 G1（清零）会被 G3 误判重新触发；单修 G3（指纹）没有 G4 的 escalation 消费则无人感知。拆成多张单会导致每张单"自测全过、合起来仍断"——正是 DS-QA-122/123 三连 FAIL 的根因（验收标准 §三-B 反例门槛的来源）。

因此 PM 裁定：**DS-DEV-337 单张收口，R11 一次性覆盖全部 9 项交付物**，避免二次合入的状态漂移。

---

## 七、Git 结案提交锁定（派单时预填，结案人不再改）

### ① 归属线
| 项 | 内容 |
|---|---|
| 线别 | 协调线（结案人 = PM） |
| 判定依据 | 前缀 DS-DEV-、改动 `orchestrator/v1/` + `scripts/`、未触验证层/gate、R11 由 DS-QA-313 承担 |

### ② 预取编号
| 项 | 内容 |
|---|---|
| 本线当前最大号 | PM-1411（台账 `grep -o 'PM-[0-9]\+' | sort -n \| tail -1`） |
| 预取结案编号 | PM-1412（漂移则重算） |
| 锁定时点 | 2026-12-16 |

### ③ 结案判据（逐项 pass/fail）
- [ ] P1：`null` 适配器下 `advance` / `sign` / `board` / `three_read` / 证据门全过（复用设计 §4.10 #1）
- [ ] P2：G1 清零 + 降级——构造"跨 stage"场景，`_successes` 计数归零且不停投
- [ ] P3：G2 兼容——落 `DONE_DS-QA-XXX.md` 命名仍被 `collect()` 接收并记 warning
- [ ] P4：G3 指纹——伪造"回合已起但无 task_id 输出"不计 delivered
- [ ] P5：G4 消费——`supervise.py` 读 `escalations.jsonl` 产出汇总
- [ ] P6：G5 提交——`commit_release.py` 四字段读全、显式 add、生成带编号 message
- [ ] P7：G7 探活——模拟 dead session 自动落 `fs_queue` + `session_dead` 告警，advance 不中断
- [ ] P8：G8 三场演练——降级/升级/红线 用例全过（目标 ≥10 新增用例）
- [ ] P9：`python3 -m unittest discover orchestrator/v1/tests` 全过（基线 38 passed，目标 ≥48）
- [ ] P10：`scripts/pre_dispatch_check.sh DS-DEV-337` 重跑通过 + `doc_maintenance_check.py` 零 WARN

### ④ 交付物边界
- **纳入**：`orchestrator/v1/`（wakeup.py, v1bridge.py, adapters/zcode_app.py, adapters/loader.py, supervise.py）、`scripts/`（commit_release.py, clean_done_inbox.py）、`orchestrator/v1/tests/`
- **不纳入**：`data/`、`虚拟团队/纲领/`、`虚拟团队/agents/`（角色定义不改）、`~/.orca/` 外部脚本（330 已清）
- **安全快照**：写库前 `scripts/db_snapshot.py`（轮转 N=2）；探索用临时副本只放 `/tmp`，结案同批删除

---

*PM（本会话） · 2026-12-16 · 范围界定完毕。待用户拍板后立单派 R11。*