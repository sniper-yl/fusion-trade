# 派单｜DS-DEV-337 · 全自动流转剩余需求收口（max_wakes 跨 stage 清零 + DONE 命名兼容 + 产出态指纹 + 升级消费 + 提交脚本 + 注册表探活 + 三场演练）

> **单号**：DS-DEV-337　**索引**：#662　**台账回合**：PM-1415（派单）／PM-1413（范围界定）
> **派发角色**：PM　**承接角色**：开发
> **任务性质**：新派单（设计 §4.12 收尾：G1–G8 八项实测缺口，单张收口）　**立单时间**：2026-12-16
> **优先级**：P1　**R11 适用**：是（代码改动 + 告警/计数判据裁定，不属纯文档单）
> **基线**：`1475301`（DS-DEV-336 结案后 HEAD）　**派单时间**：2026-12-16
> **前置依赖**：DS-DEV-330（#655 结案，M1–M5 适配层）、DS-DEV-334（#659 投递可触发）、DS-DEV-336（#661 结案，兜底告警）
> **预取 R11**：DS-QA-313（台账/流转真实最高为 DS-QA-312，313 空闲已核）　**预取结案编号**：PM-1418（PM-1416 实测修正、PM-1417 范围修正已占 1416/1417，只增不复用故顺延）

---

## §零 前置状态核实确认（派单前必填，不填不准派单）

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| **白名单检查** | `grep DS-DEV-337 虚拟团队/白名单.md` | ☑ 否（白名单：DS-QA-034、DS-AR-046、DS-DE-101、DA-SYS-05、hm_map registry 写库、DA-SYS-05 解锁）→ 不适用 | PM / 2026-12-16 |
| **读索引实行** | `grep -n "DS-DEV-337" 索引文件` | 零命中，#662 空闲；末行 #661（DS-DEV-336，结案） | PM / 2026-12-16 |
| **读台账最新回合** | `tail -n 30 台账文件` | 末尾 PM-1413（DS-DEV-337 范围界定），无本单执行回合 | PM / 2026-12-16 |
| **读交付件/报告 mtime** | `stat 交付件路径` | 无交付件（新派单）；依赖单 336 交付件 mtime 2026-12-16 09:11 | PM / 2026-12-16 |
| **hm_map 专项核查** | 不适用（不改 `stock_lhb_hm_map`） | — | — |
| **三源一致性** | 索引#662空闲 / 台账无在办 / 无交付件冲突 | ☑ 一致 | PM / 2026-12-16 |
| **派单前置脚本** | `./scripts/pre_dispatch_check.sh DS-DEV-337` | ✅ 通过（EXIT=0，PM 人工确认三源一致）| PM / 2026-12-16 |

---

## §一 目标

### 1.1 背景

设计文档 `虚拟团队/任务全自动流转闭环的设计方案.md` §4.12 给出端到端无人值守 现状约 40% → M1–M6 完成后约 85%。实测当前卡在 **55% 左右**。

已闭环（不再重做）：

| 单号 | 索引 | 闭环内容 |
|---|---|---|
| DS-DEV-330 | #655 | M1–M5：`adapters/{base,null,fs_queue,orca_cli,zcode_cli}.py`、`config/agents.yaml`、`wakeup.py`、`advance_cron.sh`；删除 `~/.orca/wb-sign-notify/hold_wakeup.py` 与 `zcode_bridge.py` |
| DS-DEV-334 | #659 | wakeup 投递改为可触发执行（`session/send` 对 idle 角色会话触发执行，而非只入队） |
| DS-DEV-336 | #661 | `delivery_watch.py`：连续 N 轮无 `delivered` → 写 `state/alarm.jsonl` |

**M1–M5 已全部落地**，七角色投递链就位（注册表 7 键齐，`load_chain` 零警告）。

**但实测仍断链**——336 结案全程暴露四个互相咬合的机制缺陷：

1. `_successes()` 按 `(task_id, stage)` 计数，**阶段推进后不清零** → `test` 阶段锁死后 `pm-review` 仍被锁（`DS-DEV-336/pm-review` 进了 escalation，与 `test` 同名 task_id 的残留计数有关）；
2. `_hold_after_delivery` 以 `stateRevision` / "回合已起" 判定对方已干活，实测 assistant 零输出但回合已起 → 误判"已响应"的反面是**误判"未响应"**（计数方向取决于哪条路径触发）；
3. `collect()` 只认 `DONE_<task_id>.md`，QA 落 `DONE_DS-QA-312.md`（自身单号）→ 不认，`advance` 无法消费；
4. `escalations.jsonl` **只写不读**，3 条升级事件直到 PM 人工看日志才发现。

**单独修任何一个都会被另外三个再断一次**：修 G1（清零）后 G3 误判会重新触发；修 G2（命名）后 G1 锁死照样投不出去；修 G3（指纹）没 G4 的 escalation 消费则无人感知。**必须同批修**。这正是 DS-QA-122/123 三连 FAIL 的根因（自测各过、合起来仍断）。

### 1.2 目标清单（8 项，逐项可独立验收）

| 编号 | 目标 | 对应缺口 |
|---|---|---|
| T1 | `_successes` 阶段切换时清零；推进即清除 `escalations.jsonl` 同（单号,阶段）升级记录 | G1-a, G1-b |
| T2 | 退避计数与升级计数分离（`backoff exhausted` ≠ 角色不响应） | G1-c |
| T3 | `collect()` 双路径回退：先 `DONE_<task_id>.md`，未找到则扫 `sessions/<role>/DONE_*.md` 按内容解析 task_id；不合规命名记 warning 并接收、同时写 `naming_drift` 告警 | G2 |
| T4 | **`_hold_after_delivery` 打断在途回合（本轮实测新证，最高优先）**：`HOLD_AFTER_DELIVERY_MAX=20s` 到点即由调用方 terminate app-server → 回合以 `ZCode Protocol owner disconnected` 被杀、`text_len=0`。真实开发单需数分钟，20s 上限在结构上保证打断。改为「产出落盘（DONE 出现）或回合终态」才收尸，未达成不得 terminate；**但不得靠加长 `deliver()` 等待达成**——那会阻塞 cron 并违反既有不变量；正确解法是把执行宿主与 deliver() 解耦（per-role 常驻/detached app-server：deliver() 投完即返回、不 terminate，回合由常驻宿主跑到完成）；投递结果细分三态 `accepted / turn.completed / turn.killed`，`turn.killed` 不得计为 `delivered`；并同步修订 `test_hold_after_delivery_max_is_bounded` 口径（断言「不杀在途回合」而非「≤20s」） | G3 |
| T5 | `supervisor` 角色按 `digest_sec=10800` 消费 `escalations.jsonl` 汇总写 `state/alarm.jsonl`；`board` 显示 `esc=N` | G4 |
| T6 | `scripts/commit_release.py`：读 `state/done_inbox/<tid>__<stage>.json` 四字段锁定表，显式 `git add` 点名（**禁 `git add .`/`-A`**），生成带编号 commit message，`git push`；提交判据仍人工拍板 | G5 |
| T7 | `loader.load_chain` 存活探活：目标会话无 live rollout 时自动落 `fs_queue` 并写 `session_dead` 告警，advance 不中断；探活判据用 **产出态**（rollout 存在 + 可 resume），不用进程态 | G7 |
| T8 | 补 `orchestrator/v1/tests/` 用例覆盖降级/升级/红线三场演练 | G8 |

#### 1.2.1 派单后实测修正（PM-1416，2026-12-16 11:50）

本单实际投递 dev 时取得两条硬证据，据此修正派单判断：

1. **G3 根因升级**：原表述「僵尸回合绕过产出态判据」不准。实测 `session/send accepted` 后两条回合均在 **17.7s** 以 `error={'message': 'ZCode Protocol owner disconnected'}` 终止，`response.text` 长度 0。即**回合是被适配器 `_hold_after_delivery` 到点 terminate 主动杀掉的**，不是对方空转。这条直接解释「334 已修投递可触发、为何仍投而不醒」——触发成功了，但 20s 内做不完就被杀。T4 因此列为本单最高优先。
2. **G7 前提作废**：派单初稿称「dev rollout 已被平台回收、dev 阶段断链」。实测**不成立**——`~/.zcode/cli/rollout/model-io-sess_1038e082-….jsonl` 存在（2,309,041 B，mtime 12-16 11:50，含 64 条历史消息），且本次投递的指针消息（含派单文件路径）已确实进入 dev 会话上下文。七角色会话均可达。G7 保留为「探活能力建设」，但**不再以 dev 已死为由**。

### 1.3 不纳入（避免范围蔓延，硬边界）

- 新增适配器（Trae / DeepSeek harness）——适配器契约已固化为 `adapters/base.py` 接口，新增只需实现接口 + 改 `agents.yaml`，属配置变更；
- 策略线全自动（SL-*）——守门人线，PM 不越线；
- `data/` 入库链（dsde155）——与任务流转无关；
- ~~常驻 app-server 保活，属运维优化~~ **PM-1417 撤回本条排除**：实测证明「不杀在途回合」与「不阻塞 cron 周期」无法靠加长等待同时满足（`test_hold_after_delivery_max_is_bounded` 已把 20s 上限锁成不变量），唯一自洽解是让执行宿主脱离 `deliver()` 存活 → 常驻/detached 并入 T4，属本单核心而非范围外；
- 第三套复权口径 / `adj_factor` 缺口——红线 R11 禁止引入第三套复权口径。

---

## §二 交付范围与零越权边界

### 2.1 纳入改动的文件

| 文件 | 改动内容 |
|---|---|
| `orchestrator/v1/wakeup.py` | `_successes` 跨 stage 清零（T1-a）；`clear_on_progress` 推进清升级（T1-b）；退避/升级计数分离（T2） |
| `orchestrator/v1/v1bridge.py` | `collect()` 双路径回退 + 命名漂移告警（T3） |
| `orchestrator/v1/adapters/zcode_app.py` | `_hold_after_delivery` 内容指纹校验（T4） |
| `orchestrator/v1/adapters/loader.py` | `load_chain` 存活探活 + `session_dead` 告警（T7） |
| `orchestrator/v1/supervise.py`（新增） | 消费 `escalations.jsonl` 按线汇总（T5） |
| `scripts/commit_release.py`（新增） | 四字段一键提交（T6） |
| `scripts/clean_done_inbox.py`（新增） | done_inbox 清理 + 留痕（G6，330 P3 遗留） |
| `orchestrator/v1/tests/test_*.py`（新增 ≥10 用例） | 降级/升级/红线三场演练（T8） |

### 2.2 零越权边界（红线）

- ❌ **不改** `advance` / `sign_gate` / `three_read` / 证据门主流程（设计 §4.11 不变量 1）；
- ❌ **不改** `state/hold/*.md` 格式、`state_map.py` 受控六词；
- ❌ **不改** 角色定义 `虚拟团队/agents/*.md`（角色身份由文件确定，非本单范围）；
- ❌ **不改** `data/` 任何内容；写库前必须 `scripts/db_snapshot.py` 快照（轮转 N=2）；
- ❌ **不自动提交**——`commit_release.py` 只负责"拍板后一键执行"，提交判据由 PM/守门人人工拍板；
- ❌ **不代写 DONE**、**不注入提示词**、**密钥不入 git**（设计 §4.11）；
- ❌ **不删** `state/escalations.jsonl` / `state/wakeup.jsonl` 历史（只读+追加）；
- ❌ **禁 `git add .` / `git add -A`**——已跟踪用 `git add -u`，未跟踪逐个点名。

### 2.3 改动量约束

- 新增约 350 行（E1–E9），**主路径零改动**——与 336 的 `delivery_watch.py`（533 行新增、主路径零改动）同模式；
- 行数口径：**目标函数本体**净增/净改行，辅助函数单独计，不得并入本体判超（§五 行数约束）。

---

## §三 验收门槛

1. **零平台回归**：`null` 适配器下 `advance` / `sign` / `board` / `three_read` / 证据门全过（复用设计 §4.10 #1）；
2. **G1 清零**：构造"跨 stage"场景，`_successes` 计数归零且不停投，同（单号,阶段）升级记录随推进清除；
3. **G2 兼容**：落 `DONE_DS-QA-XXX.md` 命名仍被 `collect()` 接收并记 `warning=命名不合规`；
4. **G3 不打断在途回合**：到 `HOLD_AFTER_DELIVERY_MAX` 时若回合未达终态且 DONE 未落盘，**不得 terminate**；投递结果三态可区分（`accepted` / `turn.completed` / `turn.killed`），`turn.killed`（`ZCode Protocol owner disconnected`）不得计 `delivered`，改计 `turn_killed` 并告警；
5. **G4 消费**：`supervise.py` 读 `escalations.jsonl` 产出汇总，`board` 显示 `esc=N`；
6. **G5 提交**：`commit_release.py` 读全四字段、显式 `git add` 点名、生成带编号 commit message；
7. **G7 探活**：模拟 dead session 自动落 `fs_queue` + `session_dead` 告警，`advance` 不中断；
8. **G8 三场演练**：降级（kill 目标会话 → 30s 落 `fs_queue`）、升级（45min 内 escalation 可见）、红线（代写 DONE 被 `safeio` 拒绝）用例全过；
9. **测试基线**：`python3 -m unittest discover orchestrator/v1/tests` 全过（基线 38 passed，目标 ≥48）；
10. **维护自检**：`scripts/pre_dispatch_check.sh DS-DEV-337` 重跑通过 + `python3 scripts/doc_maintenance_check.py` 零 WARN。

### §三-B 反例门槛（必填，不得留空，不得少于 3 条）

| # | 反例输入（怎么造） | 期望行为（必须拒绝/告警/不落盘） |
|---|---|---|
| R1 | `DS-DEV-999` 在 `check` 阶段达 max_wakes 后 `advance` 推进到 `dev` | `_successes` 在 `check`→`dev` 切换时清零，`dev` 阶段正常投递，`escalations.jsonl` 中 `DS-DEV-999/check` 记录被清除 |
| R2 | QA 落 `sessions/qa/DONE_DS-QA-777.md`（命名不合规） | `collect()` 接收该回执，解析出 `task_id=DS-DEV-777`，返回 `warning=命名不合规`，并写 `state/alarm.jsonl`（`naming_drift`）；advance 不因命名断链 |
| R3 | 投递后回合在 `HOLD_AFTER_DELIVERY_MAX` 到点时仍未达终态（模拟 dev 需 >20s 的任务） | 适配器**不得 terminate** 杀回合；若确需收尸，落盘结果必须标 `turn_killed` 而非 `delivered`，`_successes` 不因此计数，并写 `state/alarm.jsonl`（`turn_killed`） |
| R4 | 目标会话 rollout 被平台回收（`sess_1038e082` 现状） | `load_chain` 自动落 `fs_queue`，写 `session_dead` 告警，`advance` 正常推进不中断 |
| R5 | 某模块尝试写 `sessions/qa/DONE_DS-DEV-999.md`（代写 DONE） | `safeio` 拒绝并留痕，复用现有 `test_done_guard.py` 框架 |

**判定**：五条全过才算交付；任一未验 = 交付不完整，PM 不予入库。

---

## §四 结论分档

- **PASS**：§三 门槛 1–10 全过 + §三-B 五条全过；
- **PASS_WITH_CAVEAT**：主体过，附 ≤3 条 CAVEAT（须写明覆盖范围与未覆盖范围，不得用「N/N 通过」代替）；
- **FAIL**：任一门槛未过，或 §三-B 任一条未验。

---

## §五 执行约束

- ❌ 禁止用「N/N 通过」代替范围声明。交付件须写明：用例覆盖了什么、**没覆盖什么**；
- 📏 行数约束须区分「本体」与「辅助函数」：目标函数本体净增/净改行，辅助函数单独计；
- 改 `agents.yaml` 前 `cp` 留底，改后 `diff` 逐行核对；
- 写 `state/` 任何 jsonl 前读现有内容确认追加语义，不改历史；
- `advance_cron.sh` / crontab 不改（本单不涉及调度入口）；
- 探索用临时副本只放 `/tmp`，结案同批删除。

---

## §六 交付物与取证

每项交付物须附：命令 + 输出摘要 + 产物路径 + mtime + size + MD5（七列证据矩阵）。证据门按 `re.fullmatch(r"E\d+")` 精确校验，E1–E5 齐全，E4 存量豁免。

| # | 产物 | 改动面 |
|---|---|---|
| E1 | `wakeup.py` `_successes` 跨 stage 清零 + `clear_on_progress` | `orchestrator/v1/wakeup.py` |
| E2 | `wakeup.py` 退避计数与升级计数分离 | `orchestrator/v1/wakeup.py` |
| E3 | `v1bridge.collect()` 双路径回退 + 命名漂移告警 | `orchestrator/v1/v1bridge.py` |
| E4 | `zcode_app._hold_after_delivery` 内容指纹校验 | `orchestrator/v1/adapters/zcode_app.py` |
| E5 | `supervise.py` 消费 escalation 汇总 | `orchestrator/v1/supervise.py` |
| E6 | `scripts/commit_release.py` 四字段提交脚本 | `scripts/` 新增 |
| E7 | `scripts/clean_done_inbox.py` 清理 + 留痕 | `scripts/` 新增 |
| E8 | `loader.load_chain` 存活探活 + `session_dead` 告警 | `orchestrator/v1/adapters/loader.py` |
| E9 | 降级/升级/红线三场演练用例（≥10 新增） | `orchestrator/v1/tests/` |

---

## §七 零越权边界

见 §2.2。越界 = FAIL，不论功能是否实现。

---

## §八 后续流程

1. 开发交付 → PM 受理检查 → PM 粗评 → 派 R11（DS-QA-313）→ QA 独立复核 → PM 审核复核结果 → 结案评审 → 结案 → 提交锁定四字段执行 → 索引/台账闭环。
2. 任一 FAIL 按 `纲领/01 §三⑤` 回边：退回原开发同一 worktree 修复后重新交付，PM 重粗评 → 重派 R11。
3. 标题行/署名行禁用「结案/复核PASS/派R11」等高级词（防 `LEVEL_PATTERNS` 误判），打回须用「退回」（`ROLLBACK_RE` 词表含「退回」不含「打回」）。

---

## §九 依据

- `虚拟团队/任务全自动流转闭环的设计方案.md` §4（松耦合会话适配层）、§4.10 验收标准、§4.12 与现状差距；
- `虚拟团队/纲领/01-状态与流程定义.md`（受控六词 + 流程顺序）；
- `虚拟团队/纲领/05-公共条款.md` §一（提示词五要素）、§九（遇事先检索后裁决）；
- `虚拟团队/纲领/03-开发规范.md` §六（提交单位、结案人标准动作）、§⑥-A（归属裁决规则库）；
- `scripts/dispatch_template.md` §十（Git 结案提交锁定四字段）。

---

## §十 Git 结案提交锁定（派单时预填，结案人不再改 · 2026-12-16 定版）

### ① 归属线
| 项 | 内容 |
|---|---|
| 线别 | ☑ 协调线（结案人 = PM）　☐ 策略线　☐ 跨线待用户裁 |
| 判定依据 | 前缀 DS-DEV-、改动 `orchestrator/v1/` + `scripts/`、未触验证层/gate、R11 由 DS-QA-313 承担 |
| 提交锁定 | 结案人按本表执行，不改归属 |

### ② 预取编号
| 项 | 内容 |
|---|---|
| 本线当前最大号 | PM-1417（派单 PM-1415 + 实测修正 PM-1416 + T4 范围修正 PM-1417） |
| 预取结案编号 | PM-1418（漂移则重算并说明；只增不复用） |
| R11 预取 | DS-QA-313（流转目录真实最高 DS-QA-312，313 已核实空闲） |
| 锁定时点 | 2026-12-16 |

### ③ 结案判据（逐项 pass/fail，全部 ☑ 即验收通过=结案）
- [ ] P1 零平台回归：`null` 适配器下 advance/sign/board/three_read/证据门全过
- [ ] P2 G1 清零：跨 stage 场景 `_successes` 归零 + 升级记录随推进清除
- [ ] P3 G2 兼容：不合规 DONE 命名被接收并记 warning
- [ ] P4 G3 不打断：回合未达终态不得 terminate；`turn.killed` 不计 delivered
- [ ] P5 G4 消费：`supervise.py` 产出 escalation 汇总，board 显示 esc=N
- [ ] P6 G5 提交：`commit_release.py` 读全四字段、显式 add、生成带编号 message
- [ ] P7 G7 探活：dead session 自动落 fs_queue + session_dead 告警，advance 不中断
- [ ] P8 G8 三场演练：降级/升级/红线 用例全过（≥10 新增用例）
- [ ] P9 测试基线：`unittest discover` 全过（≥48 passed）
- [ ] P10 维护自检：`pre_dispatch_check.sh` + `doc_maintenance_check.py` 零 WARN

### ④ 交付物边界
- **纳入**：`orchestrator/v1/`（wakeup.py, v1bridge.py, adapters/zcode_app.py, adapters/loader.py, supervise.py）、`scripts/`（commit_release.py, clean_done_inbox.py）、`orchestrator/v1/tests/`
- **不纳入**：`data/`、`虚拟团队/纲领/`、`虚拟团队/agents/`、`~/.orca/` 外部脚本、crontab
- **安全快照**：写库前 `scripts/db_snapshot.py`（轮转 N=2）；探索临时副本只放 `/tmp`，结案同批删除

---

*PM（本会话） · 2026-12-16 · 派单已生成。待开发交付后受理 → 粗评 → 派 R11 DS-QA-313。*

---

## §打回记录（PM-1418 · 2026-12-16）

PM 受理三读一核 FAIL，`sign accept --back-to dev` 退回。补齐两件事后重新交付：

1. **patch SHA256 更正**：交付件与 DONE 回执声明 `f8b2684e…` 与实测落地 `a3f85a9b…` 不符（MD5 `9cbe6f6b…` 三方一致、`git apply --check` rc=0 通过 → 判为算错对象非内容篡改）。重算落地 patch 的 SHA256 并更正交付件与回执中的声明值，两处须一致。
2. **补落 dev 交付回合**：台账 `虚拟团队/05-台账.md` 缺 `## 回合 DEV-…337`（dev 交付回合），按 `## 回合 DEV-XXX · 日期 · 单号 交付（…）` 格式补落，标题行/署名行禁用高级词（结案/复核PASS/派R11 等），打回用「退回」。

补齐后重新交付：交付件 + patch + DONE 回执（`sessions/dev/DONE_DS-DEV-337.md`）+ dev 台账回合，四件齐备再走受理。

*PM（本会话） · 2026-12-16 · PM-1418 · DS-DEV-337 退回 dev 补齐，索引 #662 转执行中。*

---

## §打回记录（PM-1419 · 2026-12-16）

PM 粗评发现判据 J1 口径失真（时钟条件性真），`sign accept --back-to dev` 退回 dev 更正；纯文档更正，patch 与 MD5/SHA256 声明不动；实质交付评价不变（瑕疵非质量退回）。

### 一、事实
- 交付时点 2026-12-16 13:37 CST 在炸弹点（14:00 CST）前 23 分钟，J1「247 OK（连跑 3 次稳定）」交付时属实；
- 受理时点已越点：隔离跑 `python3 -m unittest tests.test_delivery_watch` = 17 例 FAILED（failures=11, errors=1；2026-12-16 06:39 UTC 实测）；
- 根因在 336 已结案交付：`orchestrator/v1/tests/test_delivery_watch.py:60` 夹具 `t0 = datetime(2026, 12, 16, 0, 0, 0, tzinfo=timezone.utc)` 硬编码 + ~16 处 `dw.scan(...)` 裸调用未注入 now，而 `delivery_watch.py:206-219 scan()` 默认 `now = now or datetime.now(timezone.utc)` 且 `DEFAULT_MAX_AGE_SEC = 6*3600` staleness guard → 越点后夹具被判过期跳过，与 337 改动无关；
- 337 本单新增 21 例（test_dev337）+ done_guard 12 例全绿隔离复验属实。

### 二、退回要求（三件事，纯文档更正）
1. **交付件 J1（L61）**：改为「本单新增 21 例（test_dev337）+ done_guard 12 例全绿（无条件）；全量 247 全绿为时钟条件性真——test_delivery_watch 11 项失败 = 336 遗留夹具日期炸弹（t0 硬编码 + 6h 判龄，真实时钟越 2026-12-16 14:00 CST 必现），与本单改动无关，另立 DS-DEV-338 处置；交付时点在炸弹点前，当时 247×3 全绿属实」；
2. **交付件 L71 / L149 / L159**：复跑记录、命令注释（`# 247 OK`）、尾行署名「247×3 回归绿」同步限定同口径；
3. **DONE 回执** `orchestrator/v1/state/receipts/DONE_DS-DEV-337.md` tests 字段 `247×3 OK + done_guard 12 OK` 更正为同口径；并补落 dev 更正回合（`## 回合 DEV-084 · 2026-12-16 · DS-DEV-337 判据口径更正交付`）。

### 三、不动项与后续
- patch 文件、MD5/SHA256 声明、基线 1475301 均不动；R11 预取 DS-QA-313 保留（主单有代码改动，R11 仍适用）；更正落地、PM 受理核对口径后派 R11 DS-QA-313；
- 时钟炸弹另立 DS-DEV-338（#663，PM-1420 派单，R11 预取 DS-QA-314），不阻塞本单更正。

### 四、状态机
- `sign --step accept --verdict fail --back-to dev` 已执行（2026-12-16T06:40:43Z，who=pm，reason 已记 history）；
- 索引 #662 执行中不变，备注新增 PM-1419 条（含必写词 PM打回-回到执行中）；流水新增一行。

---

## §打回记录（PM-1421 · 2026-12-16）· 受理 E5 形式缺口

PM 受理三读一核**实质 PASS**（patch 哈希实测一致 / 独立树 `git apply --check` rc=0 / 338+337 同树全量 247 OK），但 `sign accept` 判 **E5 不过** → `--back-to dev` 退回。原因与要求：

### 一、缺口（`sign_gate.py:41 ACCEPT_REQUIRED_MARKERS` 精确匹配零命中）
`纲领/06-协议格式.md` §七（L95-97、L106）要求交付件含三个必答字段，**缺任一个监督者应直接打回**：
- `数据口径声明`
- `指标来源声明`
- `未成交/未执行记录`（闸门匹配字面量 `未成交`）

本单交付件现有三必答（口径一致性 / 来源可追溯 / 影响面）措辞不含上述字面量 → 闸门判缺。参照 `虚拟团队/流转/交付-DS-DEV-336-投递失败兜底告警-开发.md:15-17` 写法（系统链路代码单的标准措辞）。

### 二、要求（纯文档补三行，代码零改动）
1. 交付件「三必答」区补三条**独立条目**，标签逐字使用 `**数据口径声明**` / `**指标来源声明**` / `**未成交记录**`，内容按本单实际（系统链路代码单：未触碰行情/复权/因子数据、不产出收益指标、无下单委托成交）；
2. `sessions/dev/DONE_<单号>.md` 回执重落（补同样三行摘要）；
3. 台账补 dev 补交付回合（`## 回合 DEV-XXX · 2026-12-16 · <单号> 交付件三必答字段补齐`）。
4. **不动项**：patch 文件、MD5/SHA256、基线、代码一律不动；R11 预取编号保留。

### 三、PM 侧自纠（dev 无需处理）
派单 §六.2 原写 `交付件-<单号>-…md` 前缀，与全仓 514 份历史 `交付-<单号>-…md` 及受理闸门 `orchestrator.py:438`（非 AR 段只认 `交付-*`）不符 → PM 已将两份交付件改名为 `交付-…`、派单路径同步更正、索引/台账留痕。dev 后续只写 `交付-` 前缀。

*PM（本会话） · 2026-12-16 · PM-1421 · DS-DEV-337/338 退回 dev 补三必答字段，patch 与代码零改动。*
