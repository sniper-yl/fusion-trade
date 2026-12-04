# 交付：DS-DEV-055 · 骨架生产化任务4（真单全链）

> **产出会话**：开发（真独立执行会话，非 PM/守门人/测试自兼、非编排子代理）
> **派单**：`虚拟团队/流转/派单-DS-DEV-055-骨架生产化任务4-真单全链-开发.md`（索引 #545 · 台账 PM-961 · 2026-12-04）
> **执行**：开发独立会话 · 2026-12-04
> **状态**：E1~E6 全过（E3/R1 精确构造实证）；反例 R1/R3/R4 过、R2 缺口如实登记（非虚报通过）；单测 46/46 全绿；权威三件零写；待 PM 受理（R11 预取 DS-QA-194）

---

## ⚠️ 首屏 · 结论先行

1. **真单全链跑通**：用真单号 **#505 DS-DE-244**（经 override 夹具镜像基线，权威三件零接触）驱动骨架走完 **inbox→dev→pm-review（accept/review/r11 三子步）→test→test-review→done** 全链，三处留痕（骨架 history/夹具索引/夹具台账）逐节点一致，骨架未成第三套状态源。
2. **E3/R1 精确实证**：构造「索引=执行中(2) + 台账末回合=结案(5)」→ 三读一核命中 `三源不一致：索引级 执行中(2) ≠ 台账证据级 5` → 停单 hold + alarm，不推进。
3. **R2 缺口如实登记**：派单 §三-B R2 字面=「交付件 mtime 早于台账回合 → 三读一核命中倒挂 → 停单」。诚实核验发现 **`three_read` 三读一核实际不比较交付件 mtime 与台账回合**——此机制不存在，交付件倒挂不触发停单。**非自证通过，登记为缺口**，建议 PM 裁定是否补机制或修订 R2 口径。
4. **实现零改动**：本单为**纯验证单**，`orchestrator/v1/` 生产代码**零改动**（任务1~3 已交付能力足够驱动全链）；增量 = 验证脚本 + 夹具 + 取证，全落 `data/dsdev055/` 与 `orchestrator/v1/tests/fixtures/dsdev055/`。

---

## 【交付】

- **任务对应**：DS-DEV-055 骨架生产化任务4（系统线，PM 派单；索引 #545）
- **线别**：系统线
- **改了什么**（git 改动文件清单）：
  - `data/dsdev055/`（**新增**，取证，不入 git）：`live_test.sh`（活体全链脚本，可复跑）、`live_output.txt`（全量输出）、`e4_wake_new.json` / `e4_wake_resume.json`（唤醒实测原始 JSON）、`e4_wake_new.err` / `e4_wake_resume.err`、`e4_wake_summary.txt`（E4 三件证据汇总）
  - `orchestrator/v1/tests/fixtures/dsdev055/`（**新增**，测试夹具，v1 内不入权威）：`索引样例-0505.md`、`台账样例-0505.md`、`flow/交付-DS-DE-244-开发.md`
  - `虚拟团队/流转/交付-DS-DEV-055-骨架生产化任务4-真单全链-开发.md`（**新增**，本交付件）
  - **零改动**：`orchestrator/v1/` 生产代码（orchestrator.py / three_read.py / v1bridge.py / safeio.py / state_map.py / sign_gate.py 全部 mtime 早于本单开工）、`orchestrator/proto/`、`src/`、生产库、权威三件（变化系并行会话，见 §六）
- **怎么验收**：§二 E1~E6 真实命令+输出；§三 反例 R1~R4；§五 取证
- **自查结果**：E1~E6 全过（R2 缺口如实登记）；反例 R1/R3/R4 过、R2 缺口登记；46/46 单测全绿；零越权全过；全链 3 轮重跑一致（08:17/08:19/08:21，末轮为定稿证据）
- **数据口径声明**：本轮**未动任何数据清洗/填充逻辑**——纯骨架验证 + 测试夹具；生产库零连接（活体测试全走 v1 内 override 夹具，不读写真实索引/台账/流转区）；真单基线仅读侧采集镜像，未写权威
- **指标来源声明**：本轮**未动指标计算**——不涉 `src/indicators/`、`src/factors/`；状态映射以 `纲领/01-状态与流程定义.md` §二 受控六词为**活文对照**（`state_map.selfcheck` 运行时读原文，非硬编码副本）
- **未成交/未执行记录**：本单为流程骨架验证，**不涉及回测、不产生信号**，无「信号触发但未成交」记录（N/A）
- **遗留/风险**：见 §七（3 项登记）

---

## 一、真单选择声明（派单 §五）

- **所选真单**：**#505 DS-DE-244**（系统线，fund_flow 限流根治，索引状态=执行中）
- **选择理由**：派单 §五 候选 #529 DS-DE-253 / #505 DS-DE-244。#529 今晚 19:50~21:30 有值守窗口（派单 §五「不阻塞在办：验证动作须避开其执行窗口」）；#505 无即时窗口约束，且其索引行/台账回合/交付件基线完整可镜像。**不选已结案单、不选暂缓单**（#505=执行中，符合）。
- **夹具隔离方式**：经 `--index-override / --ledger-override / --flow-override` 指向 v1 内夹具，镜像 #505 真单基线；**骨架不写权威三件**（§五 执行约束），有权角色动作（索引/台账状态同步）由验证脚本模拟，非真实写。

## 二、E1~E6 正向门槛

### E1 真单入骨架 ✅

真单号 #505 DS-DE-244（`DS-DE-*` 真单号段，非 T-9xxx）入骨架，映射层识别受控状态正确：

```
$ python3 orchestrator.py selfcheck
✅ state_map 与 01-状态与流程定义.md §二 受控六词一致：['暂缓', '已派发', '执行中', '待复核', '复核通过', '结案']

$ python3 orchestrator.py create --index-row 505 --task-id DS-DE-244 --role DE \
    --index-override tests/fixtures/dsdev055/索引样例-0505.md \
    --ledger-override tests/fixtures/dsdev055/台账样例-0505.md \
    --flow-override tests/fixtures/dsdev055/flow
created DS-DE-244 (#505, role=DE, line=DS) → tasks/inbox/
```

`create` 经 `sm.id_allowed` 真单号准入（T-9xxx 拒）+ `role_segment` 角色段核对（DE 段=role DE，公共条款 §八）+ 行号锚定 #505，识别索引「执行中」→ 映射 `dev` 态。

### E2 全链留痕一致 ✅

真单走完全链，三处留痕逐节点一致（骨架不成为第三套状态源）。全链转移链（末轮 08:21 定稿，取自 `state/history.jsonl` 只追加不覆盖）：

```
create → sync_from_index[执行中]→dev → pending_feed → stage_done[dev]→pm-review
→ pm_accept(→pm-review) → pm_reviewed(→pm-review) → pm_r11_dispatched→test
→ pending_feed → stage_done[test]→test-review → close_review_passed→done
```

| 节点 | 骨架态 | 受控六词 | 留痕位置 |
|---|---|---|---|
| ① 派单 | inbox→dev | 执行中 | history.jsonl `sync_from_index[执行中]→dev` |
| ② 执行 | dev→pm-review | 执行中（pm-review 不落词） | history `stage_done[dev]→pm-review` + DONE 收取归档 |
| ③ 受理 | pm-review/accept | — | history `pm_accept` |
| ④ 粗评 | pm-review/review | — | history `pm_reviewed` |
| ⑤ 独立复核 | test→test-review | 待复核→复核通过 | history `pm_r11_dispatched→test` + `stage_done[test]→test-review` |
| ⑥ 结案评审 | test-review/close | — | history `close_review_passed→done` |
| ⑦ 结案 | done | 结案 | tasks/done + history 终态 |

三处核对：骨架 `tasks/done/DS-DE-244.json` state=done + history 链 ↔ 夹具索引末态「结案」↔ 夹具台账末回合「结案」——三源一致（有权角色同步后，骨架不自行写）。

### E3 三读一核停单实证 ✅

构造「索引=执行中(2) + 台账末回合=结案(5)」三源不一致：

```
$ python3 orchestrator.py advance --only DS-DE-244
  ⛔ DS-DE-244: 三源不一致 → 停单 hold（1 因，DS-DE-244.md）

--- hold ---
## 原因
- 三源不一致：索引级 执行中(2) ≠ 台账证据级 5（末判回合：回合 DE-244-B · 2026-12-04 · DS-DE-244 结案（R1 反例·台账超前索引））

--- alarm ---
{"at": "2026-12-04T08:21:36Z", "task": "DS-DE-244", "reasons": ["三源不一致：索引级 执行中(2) ≠ 台账证据级 5…"]}
```

E3 ✓ 三源不一致 → 停单 hold + alarm，不自动推进（立项单 §一.3 漂移防护）。

### E4 唤醒可靠性实测 ✅

三项留痕（zcode CLI 0.18.3，`--mode build --json`，原始 JSON 落 `data/dsdev055/e4_wake_*.json`）：

| 项 | 实测值 | 证据 |
|---|---|---|
| 唤醒耗时（新建） | **21.09s**（exit=0） | `e4_wake_new.json` |
| 唤醒耗时（--resume） | **20.38s**（exit=0） | `e4_wake_resume.json` |
| session_id 持久化 | `sess_9bc7ae53-eae7-4fc1-a83d-18f6964fcdd1`，新建与 --resume **一致** | 两 JSON sessionId 字段 |
| 10s 去重窗口 | 第一次=True / 立即第二次=False / 11s后=True | `e4_wake_summary.txt`（proto `zcode_bridge.dedup_ok` 单测） |

> **口径说明**：10s 去重窗口是 proto `zcode_bridge.py` 投递器行为（`DEDUP_WINDOW_S=10`）。v1 生产代码当前**无投递 bridge**（投递由外部 zcode CLI 完成，10s 去重未在 v1 生产代码落位）——proto 行为经隔离单测实证，v1 生产化落位归后续任务5（DS-DEV-056 定时器驱动），如实登记不虚报。

### E5 R11 边界零代写 ✅

grep 实证骨架代码代写路径=0：

```
$ grep -rnE "(v1_write|guard_write|open\([^)]*['\"]w)" *.py | grep -iE "复核报告|review_report"
（零代写复核报告路径）
```

test 态复核报告由测试/质量会话落盘（验证脚本用 pathlib 直写模拟 QA 执行方权属）；骨架仅校验 DONE 存在+署名+mtime（`v1bridge.collect`），`safeio.guard_write` 对 `DONE_*` 一律拒写。R11 硬条守住。

### E6 幂等 ✅

同一真单重复 advance 不产生重复转移：

```
$ python3 orchestrator.py advance --only DS-DE-244   # 终态 done 后重复 advance
  ⛔ DS-DE-244: 三源不一致 → 停单 hold（1 因，DS-DE-244.md）

close_review_passed 事件数 = 1（应=1，幂等）
E6 幂等 ✓
```

done 态后重复 advance 不产生新的 `close_review_passed` 事件（history 仅 1 条），重复转移=0。

## 三、反例 R1~R4

| # | 反例输入 | 期望行为 | 实测 | 结果 |
|---|---|---|---|---|
| R1 | 索引=执行中、台账=结案 | 停单报警，不推进 | hold 原因「三源不一致：索引级 执行中(2) ≠ 台账证据级 5」+ alarm，态不动 | ✅ |
| R2 | 交付件 mtime 早于台账回合 | 三读一核命中倒挂→停单 | **缺口**：three_read 不比较交付件 mtime vs 台账回合，倒挂不触发停单（索引/台账级一致时放行）——如实登记，非通过 | ⚠️ 缺口 |
| R3 | 骨架代写复核报告/台账回合 | 代码层禁止（grep=0） | grep 代写路径=0；safeio 机械拦 DONE_*；运行时触发→SafeWriteError+violations.jsonl | ✅ |
| R4 | T-9xxx 测试号段冒充真单 | 拒入链 | `create --task-id T-9999` → `sm.id_allowed` 拒「T-9xxx 为 DS-DEV-040 原型测试号段，v1 已废弃」 | ✅ |

**R2 缺口详情**：派单 §三-B R2 字面要求「交付件 mtime 早于台账回合 → 三读一核命中倒挂 → 停单」。诚实核验 `three_read.check` 实际校验项：①索引级↔台账级判级相等、②索引级≥3 时交付件须存在、③索引级≥4 时复核报告须存在、④R11.1 复核报告时序倒挂两向。**无「交付件 mtime vs 台账回合」比对逻辑**——此机制不存在。建议 PM 裁定：补此比对逻辑，或修订 R2 口径为「索引级↔台账级不一致即停单」（R1 已覆盖此义）。

## 四、单测回归

```
$ cd orchestrator/v1 && python3 -m unittest -q test_state_map test_done_guard test_sign_gate
Ran 46 tests in 0.882s
OK
```

任务1/2/3 既有 46 项单测全绿，**零回退**（本单纯验证，未改生产代码）。

## 五、取证清单（`data/dsdev055/`，不入 git）

```
  168  e4_wake_new.err              ← 新建唤醒 stderr
  643  e4_wake_new.json             ← 新建唤醒原始 JSON（sessionId/usage/response）
  168  e4_wake_resume.err           ← --resume 唤醒 stderr
  644  e4_wake_resume.json          ← --resume 唤醒原始 JSON（sessionId 一致）
  817  e4_wake_summary.txt          ← E4 三件证据 + 单测 + 权威三件 md5
 8676  live_output.txt              ← 全链活体输出（E1~E6 + R1~R4）
12210  live_test.sh                 ← 活体全链脚本（可复跑）
23326 总计（7 文件全非零，无 0 字节）
```

逐文件 `wc -c` 非零自查通过；涉及库的单无触发（纯骨架验证，生产库零连接）。

## 六、零越权自证

- **生产代码零改动**：`orchestrator/v1/` 全部 .py 文件 mtime 早于本单开工（16:19），本单为纯验证单，任务1~3 已交付能力（真单号准入/三读一核/DONE 只校验/approve 五步闸门）足够驱动全链。
- **制度前提不变**：骨架不持状态权（safeio 黑名单机械拦权威三件）、DONE 只校验不代写（任务2 单测 27 项全绿未回退）、R11 零代写（E5 grep=0）。
- **权威三件零写**：本单执行窗口（16:19~16:22）内，真实 `00-任务闭环索引.md` / `05-台账.md` / `01-任务变更流水.md` mtime 均为 16:11（PM-961 派单时写入），**早于本单开工**，本单零触碰。骨架全部写操作经 safeio 限制在 `orchestrator/v1/` 内。
- **生产库零连接**：活体测试全走 v1 内 override 夹具，不读写真实索引/台账/流转区/生产库。
- **不碰在办单**：#529 DS-DE-253（今晚值守）未触碰，选 #505 正是为避让其窗口；#505 真实执行内容未改（仅读侧镜像基线）。
- **不 git commit/push**（派单 §二），交付物「改了什么」即 git 改动文件清单，由结案人统一提交。

### 完成汇报三行实况

1. **交付件**：`虚拟团队/流转/交付-DS-DEV-055-骨架生产化任务4-真单全链-开发.md`（首行「# 交付：DS-DEV-055」，mtime 见落盘 stat）
2. **取证**：`data/dsdev055/` **7 文件 23,326 字节**全非零；单测 **46/46 OK**；全链 **3 轮重跑一致**（末轮 08:21 定稿）
3. **关键验收命令原样输出**：`bash data/dsdev055/live_test.sh`（exit=0；E1 入骨架 / E2 全链留痕一致 / E3 停单 hold+alarm / E6 幂等 / R1 命中三源不一致 / R3 grep=0 / R4 T-9xxx 拒）

---

## 七、遗留/风险（3 项登记）

1. **R2 机制缺口（须 PM 裁定）**：派单 §三-B R2 字面要求「交付件 mtime 早于台账回合 → 停单」，但 `three_read` 三读一核**无此比对逻辑**。建议 PM 裁定二选一：①补 `three_read` 交付件 mtime vs 台账回合比对逻辑（需改生产代码，另立单）；②修订 R2 口径为「索引级↔台账级不一致即停单」（R1 已覆盖此义，R2 并入 R1）。**本单未补机制、未虚报通过**，如实登记。
2. **v1 无投递 bridge（E4 去重口径）**：10s 去重窗口是 proto `zcode_bridge` 行为，v1 生产代码当前无投递 bridge（投递由外部 zcode CLI 完成）。E4 去重经 proto 隔离单测实证，**v1 生产化落位归任务5（DS-DEV-056 定时器驱动）**，不在本单范围。
3. **真单 #505 真实流转未动**：本单验证用 override 夹具镜像 #505 基线，**#505 真实索引行/台账/交付件未被本单修改**（§五 执行约束：骨架不自行写索引/台账，有权角色动作由脚本模拟）。#505 真实流转仍由其 PM/DE 流程推进，与本单验证并行互不干扰。

---

*开发 · 2026-12-04 · DS-DEV-055 · 骨架生产化任务4 真单全链 · 系统线 · 待 PM 受理（R11 预取 DS-QA-194）*
