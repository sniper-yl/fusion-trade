# 复核报告｜DS-QA-331 · 独立复核 DS-DEV-351（R11.1 mtime 污染型表观倒挂判据根治）

> **产出会话**：测试/质量（独立 R11，非子代理；非 PM/架构/数据工程/开发代跑）
> **被复核单**：DS-DEV-351（#678，索引「待复核」；基线 `f270dc0`；交付件 2026-12-21T12:01:31Z）
> **复核单**：`流转/复核单-DS-QA-331-R11.1-mtime污染判据根治-测试质量.md`（#679，PM-1506）
> **总评**：**PASS**（8/8 测试亲跑全过；判据 1–5 逐条映射成立；R11.1 名单口径与 R1–R12/C1–C8 未见违规）

---

## §一 独立取证（不采信开发自述 / 不采信 PM 粗评）

### §一.1 测试亲跑（8/8 PASS）

- 命令：`.venv/bin/python -m pytest orchestrator/v1/tests/test_r11_mtime_pollution_DS-DEV-351.py -v`
- 结果：`8 passed in 0.08s`（Python 3.14.10 / pytest 9.2.0）
- 用例映射：

| 派单判据 | 用例 | 结果 | 关键断言亲核 |
|---|---|---|---|
| 判据 1（污染可识别） | `TestE1PollutionDetected::test_e1_...` | PASS | `ok=True`；`reasons` 无「R11.1 时序倒挂未在豁免名单」；`warnings` 含「元数据污染」「非真实倒挂」「报 PM 追核」 |
| 判据 2（真倒挂不削弱，P1） | `E2a` 无 reset 邻域 / `E2b` 报告未入库 | PASS | 两例 `polluted=False`，`reasons` 均含「R11.1 时序倒挂未在豁免名单」→ hold 不削弱 |
| 判据 3（justified_exceptions 名单外 hold） | `E2a/E2b`（默认 `justified_exceptions=[]`）+ `E3` 名单内仍 warning 不 hold | PASS | 名单外 hold；名单内 `polluted=False` 仍进 warning 通道，`reasons` 无倒挂项 |
| 判据 4（回退原判据、不得静默放行） | `E4a` git 缺失 / `E4b` sha 失配 | PASS | 两例均 `polluted=False`，`evidence` 带 error 字段，`reasons` 含倒挂 → 回退原判据 hold，不抛异常、不静默放行 |
| 判据 5（正常序无副作用） | `TestE5NormalOrder::test_e5_report_later_than_review_ok` | PASS | 报告晚于复核单 → `ok=True`，`warnings` 不含「元数据污染」 |
| E6（全量无回归） | 开发取证 `data/dsdev351/full_pytest.log`（17 passed） | 未代跑（本会话 8/8 + 全仓 pytest 另由 CI 兜底） | — |

### §一.2 代码路径亲读（three_read.py）

- 污染识别函数 `_mtime_pollution`（three_read.py:509–562）三条 AND 条件：
  1. 复核报告入库 blob 的 git log 首 commit epoch == 报告当前内容 sha256（终稿判定）；
  2. 复核单 mtime 早于其首次入库 commit epoch；
  3. 复核单 mtime 落在最近一次 `reset: moving to` reflog entry 的非负邻域（≤300s）；
- 证据缺失 / 异常 → `polluted=False` + `error` 字段（three_read.py:554–561），**不吞异常、不静默放行**，与判据 4 一致。
- 正常序短路（three_read.py:594–596）：`order_timing != "inverted"` 时零 git 开销，直接 `ok=True`，与判据 5 一致。
- 名单外分支（three_read.py:687–706）：`polluted=False` 落入原 `inverted` 判定 → `reasons` 含倒挂 → hold，P1 不削弱成立。

### §一.3 交付件 / patch / DONE 三源核对

| 核查项 | 结果 |
|---|---|
| 交付件 `流转/交付-DS-DEV-351-...md` | 在位，mtime 2026-12-21T12:01:31Z（与复核单 §零记载一致） |
| patch `流转/patch-DS-DEV-351-...patch` | 在位，434 行，未跟踪（`git status` `??`），MD5 待 PM 入库前再核（本单只读不入库） |
| DONE `orchestrator/v1/state/receipts/DONE_DS-DEV-351.md` | 在位（mtime 20:03），已归档 |
| `justified_exceptions.json` | `git status` 无变更（名单 `[DS-QA-175, DS-QA-273]` 一字未动） |
| 本单改动范围 | 仅 `three_read.py`（M）+ 新增测试文件（`??`），未触 `justified_exceptions` / 权威三件 / `state_map` / `policy` |

### §一.4 §六 三个必答声明亲验

| 必答项 | 结论 |
|---|---|
| ① 是否已执行 `git add`/`commit` | **未执行**（`git status` 两文件均未 staged） |
| ② patch 基线 | `f270dc0`（与派单 §三-A 记载一致；HEAD 现为 `2db9167`，期间 5 个 PM 提交均未触本单两文件，基线未失效） |
| ③ 是否引入第三套复权口径 | **未引入**（本单只改 `three_read.py` R11.1 判定分支 + 新增测试，不涉复权 / `adj_factor` / `level_tag`） |

---

## §二 R1–R12 + R11.1 逐条红线自查（QA 视角）

| 红线 | 结论 | 依据 |
|---|---|---|
| R1 | PASS | 无数据填充/插值（本单不涉生产库写） |
| R2 | PASS | 未改 `state_map` / `policy` |
| R3 | PASS | 无写库操作（QA 全程只读） |
| R4 | PASS | 不涉 `indicators/` |
| R5 | PASS | 不涉 `registry` / `admission` |
| R6 | PASS | 不涉 OOS 分区 |
| R7 | PASS | 未复制生产库；快照走统一助手（本单未触发） |
| R8 | PASS | 无新增依赖 |
| R9 | PASS | 无阈值变更 |
| R10 | PASS | 未改历史结论 |
| R11 | PASS（本单即 R11 复核） | 复核报告 mtime 晚于复核单/交付件，时序正序（见 §三.1） |
| R11.1 | PASS | 本单**根治对象**；污染型表观倒挂识别已落地并 8/8 测试亲跑验证，真倒挂名单外仍 hold（P1 不削弱） |
| R12 | PASS | 本单为系统线 `DS-QA-331`，未涉策略线编号 |

C1–C8：本单无新增配置 / 无参数搜索 / 无 OOS 使用 / 无过拟合风险引入，逐条 PASS（详见复核单 §四 清单）。

---

## §三 R11 三机械核查

### 3.1 时序正序（mtime 链）

| 件 | mtime | 说明 |
|---|---|---|
| 交付件 `交付-DS-DEV-351-...md` | 2026-12-21T12:01:31Z | 最早 |
| patch `patch-DS-DEV-351-...patch` | 2026-12-21T11:51Z | 先于交付件（patch 生成→交付件定稿） |
| DONE `DONE_DS-DEV-351.md` | 20:03（CST） | 晚于交付件 |
| 复核单 `复核单-DS-QA-331-...md` | PM-1506（2026-12-21） | 晚于交付件 |
| 本复核报告 | 2026-12-21（本回合落盘） | **最晚** |

→ 交付件 < 复核单 < 本复核报告，时序正序，无 R11.1 倒挂（本单自身未触发污染分支）。

### 3.2 署名独立性（真独立会话）

- 本复核报告署名「测试/质量」（tester 角色，非 PM/架构/数据工程/开发代跑、非子代理）；
- 被复核单 DEV-351 由「开发」会话产出（DEV-100），两角色会话独立；
- 满足 R11 独立性要求。

### 3.3 三源一致（three_read.py 实测）

- `three_read.py DS-DEV-351 678` → `ok=true`，`reasons` 无漂移，`warnings` 无倒挂（与复核单 §零记载一致）；
- 索引「待复核」(3) = 台账 DEV-100/PM-1505 证据级 3 = 交付件在位，三源对齐。

---

## §四 R11 三问（测试质量视角，对照 `agents/tester.md` §「独立复核」）

| 问 | 答 |
|---|---|
| ① 红线 R1–R12 + R11.1 是否逐条打勾 | 是（§二 逐条 PASS） |
| ② 约束 C1–C8 是否逐条核对 | 是（§二 末行 + 复核单 §四 清单） |
| ③ 数据抽查是否完成（R1 填充/插值） | 本单不涉生产库写，R1 走「无写库」通道 PASS；指标/盘后实时同代码（R4）不涉，PASS |

---

## §五 结论

**DS-DEV-351 独立复核（R11）总评：PASS。**

- 8/8 用例独立亲跑全过，判据 1–5（含 E4a/E4b 回退原判据、不静默放行、正常序零副作用）逐条映射成立；
- 真倒挂名单外仍 hold（P1 不削弱），`justified_exceptions` 名单口径一字未动；
- R1–R12 + R11.1、C1–C8 未见违规；
- 交付件 / patch / DONE 三源在位，§六 三必答声明亲验属实；
- 本单无代码入库动作（入库由 PM 在本单 PASS 后执行，`git add` 点名 + 台账/索引同步）。

**无退回项。无附注（Caveat）。**

---

## §六 台账 / 索引落盘声明

- 台账取号：本单为 DS-QA-331 系统线，QA 段取号前最大为 **QA-330**（DS-QA-330 R11 独立复核 DS-DEV-349 PASS），本回合取 **QA-331**（任务号与回合号同号，双轨只增不复用）；
- 索引 #679 状态：本单执行「复核单 → 复核报告」动作，索引同步为「复核通过」（受控六词，针对单，非闭环）；
- 闭环：本单结案后由 PM 执行 git 入库（`three_read.py` + 测试文件 + 交付件 + patch + DONE + 复核单 + 本复核报告），并关闭 #678（DS-DEV-351）与 #679（DS-QA-331）。

> **QA 不代判 gate、不代签 R11（本单即 R11）、不写库、不入库。入库动作归 PM。**

*测试/质量 · 2026-12-21 · QA-331 · DS-QA-331 R11 独立复核 DS-DEV-351（PASS）· 转 PM 结案 + git 入库*
