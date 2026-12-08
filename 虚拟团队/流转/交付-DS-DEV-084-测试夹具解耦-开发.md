# 交付：DS-DEV-084 · test_three_read_078 实盘台账断言改冻结夹具（测试解耦小单）

> **产出会话**：开发（真独立执行会话）
> **派单**：`虚拟团队/流转/派单-DS-DEV-084-测试夹具解耦-开发.md`（索引 #600 · 台账 PM-1169 立单 · 2026-12-08 · 用户裁决「立小单修夹具：断言改读样例台账」）
> **性质**：测试代码改动（数据源解耦）——本单走全链复核（R11 预取 DS-QA-245）
> **授权范围**：`orchestrator/v1/tests/test_three_read_078.py` + 新增夹具文件 + 本交付件；`three_read.py`/`orchestrator.py`/`sign_gate.py`/其他测试类/实盘台账零改动

---

## 首屏 · 结论先行

1. **修法（最小）**：`TestRealLedgerSubjectOwnership` 四测（含同病的 `test_ar070_still_5_by_own_subject`）的 `read_ledger(tid)` 改为 `read_ledger(tid, LED_REAL)`——数据源换成**冻结夹具** `orchestrator/v1/tests/fixtures/ledger_078_real_snapshot.md`；类名按派单 §一.3 顺手改 `TestSubjectOwnershipSnapshot`。**测试方法名与断言一字未改**（J3 实测 diff 中 `self.assert*` 改动行 = 0）。
2. **夹具口径**：从实盘台账提取**全部**提及 DS-DE-270/271、DS-AR-070、DS-DE-267 的回合块 51 块，逐字冻结（提取时点 2026-12-08T08:19Z 注明在夹具前言）；**剔除** PM-1158/1159 两个「结案登记补记」回合（派单 §一.2 点名：与本组历史判据无关）。正确性论证：`read_ledger` 只在含目标单号的**标题/署名行**判级判主语，未提及目标单号的块对这四个 tid 的返回值零贡献——故「提及块子集」与「提取时点全量台账」对本组断言**逐位等价**（J4 实测判据值 270=4/QA-202、271=4/peak 4、070=5/PM-1101 全部复现）。
3. **J1 ☑ 全量回归绿**：`Ran 105 tests ... OK`（修复前 102 OK + 3 FAIL → 全绿；084 未新增测、只换数据源，总数不变）。
4. **J2 ☑ 漂移免疫（双向实证）**：向实盘台账临时追加 `TEST-DRIFT-084` 假回合（「DS-DE-270 结案 + DS-DE-271 结案」5 级主语回合，正是当初翻红 PM-1158/1159 的同型注入）→ 本文件 16 测**仍全绿**；随即还原，`cmp` 与备份零差异、`grep` 台账零残留。日志 `data/dsdev084/j2_drift.log`。
5. **J3 ☑ 断言语义不变**：diff ±行全集仅三类——4 行 `read_ledger(..., LED_REAL)` 数据源、类名/docstring/模块注释、LED_REAL 常量定义；`grep -cE '^[+-].*self\.(assert|fail)'` = **0**。
6. **J4 ☑ 历史判据保真**：夹具 51 块与实盘台账回合**逐字节一致**（块文本集合比对，非逐行抄写）；实盘中提及目标单号而不在夹具的块**恰为** PM-1158/1159 两个（期望集）；台账 2026-12-05 段既有 8 处逐字重复块（历史写入事故）照原样保留——`read_ledger` 同 level 取最晚，重复不改变结果。日志 `data/dsdev084/j4_fixture_fidelity.log`。
7. **J5 ☑ 零越权**：diff 面 = `test_three_read_078.py`（+17/−6，全部为上述三类）+ 新增夹具文件；`three_read.py`/`orchestrator.py`/`sign_gate.py`/其他测试类不在 diff 面；实盘台账经 J2 实验后已还原（cmp 零差异）；未 commit/push。

---

## 【交付】

- **任务对应**：DS-DEV-084 test_three_read_078 实盘台账断言改冻结夹具（索引 #600）
- **改了什么**：
  - `orchestrator/v1/tests/fixtures/ledger_078_real_snapshot.md`（**新增**，80,898 字节）：前言注明提取时点/来源/剔除口径/重复块说明 + 51 个逐字回合块；
  - `orchestrator/v1/tests/test_three_read_078.py`：
    - 新增 `LED_REAL = fixtures/ledger_078_real_snapshot.md` 常量；
    - `TestRealLedgerSubjectOwnership` → `TestSubjectOwnershipSnapshot`（docstring 记明裁决依据与「断言语义一字未改」）；
    - 四测 `read_ledger(tid)` → `read_ledger(tid, LED_REAL)`；
    - 模块 docstring 覆盖清单补一行夹具口径注记。
- **怎么验收**：
  - J1：`cd orchestrator/v1 && python3 -m unittest test_state_map test_sign_gate test_done_guard tests.test_080_isolation_guard tests.test_three_read_077 tests.test_three_read_078 tests.test_accept_routing_079 tests.test_hold_refresh_081 tests.test_r11_exempt_channel_083` → `Ran 105 ... OK`
  - J2：按 `data/dsdev084/j2_drift.log` 命令序列重放（备份→注入同型 5 级主语回合→跑本文件仍绿→还原→cmp 零差异）
  - J3：`git diff orchestrator/v1/tests/test_three_read_078.py | grep -cE '^[+-].*self\.(assert|fail)'` → 0
  - J4：重放 `data/dsdev084/j4_fixture_fidelity.log` 的块集合比对脚本（夹具块 ∈ 实盘块全集、剔除集 = {PM-1158, PM-1159}、三单判据值复现）
  - J5：`git diff --stat` + `git status --porcelain orchestrator/v1/tests/`
- **自查结果**：§二 J1~J5 全 ☑；§三 边界 1~5 全守。
- **数据口径声明**：本轮**未动任何数据口径/写库/清洗/填充**；仅测试数据源解耦（夹具=实盘台账历史回合逐字快照，判据语义不变）。
- **指标来源声明**：本轮**未动指标计算**；无 `indicators/` 双写。
- **未成交/未执行记录**：N/A（测试单，无回测/信号/交易语义）。
- **遗留/风险**：
  1. 夹具是**时点快照**：若日后实盘台账对 270/271/070 追加**新的历史判据回合**（非补记类），本组断言不会跟进——这是「不耦合实盘」的定义本身；需要更新判据时应另立单显式重冻夹具。
  2. 台账 2026-12-05 段的 8 处逐字重复块是既有数据事故，本单照原样冻结、不修（不属授权）；如 PM 要清理台账重复段，应另立单，清理后夹具无需动（夹具已独立）。

---

## 一、为什么选「提及块全集子集」而非手写样例（实现细节说明）

派单给了两条路：照 `TestFixtureSubjectOwnership` 手写样例台账，或提取实盘历史判据回合冻结。选了**提取**：

- 手写样例无法机械证明与实盘判据「逐字段一致」（J4），且容易顺手简化掉 R1 反例的前提——`PM-998`（5 级主语 DS-DE-267 + 提及 270 受理）与 `PM-1002`（「270/271 结案」写在标题但非完整单号主语）这类**边界回合**必须原样在场，断言 `assertNotIn("PM-998", ...)` / `assertEqual(peak, 4)` 才不是空转；
- 提取 + 集合比对让 J4 变成**逐字节**可复核（夹具块 ∈ 实盘块集合），不存在转写误差；
- 子集等价性由 `read_ledger` 的实现保证（判级只看含目标单号的标题/署名行），J4 脚本同时用修复前期望值（270→4/QA-202、271→4/peak4、070→5/PM-1101）做了结果回归对照。

## 二、取证清单（`data/dsdev084/`，不入 git）

| 文件 | 内容 |
|---|---|
| `tests_full.log` | J1 全量 105 测 OK（含命令与时间戳） |
| `j2_drift.log` | J2 漂移免疫：同型 5 级主语回合注入 → 16 测仍绿 → 还原 cmp 零差异 → grep 零残留 |
| `j3_j5.log` | J3 ±行全集（断言改动 0）+ J5 diff 面（仅 1 测试文件 +17/−6 + 夹具新增） |
| `j4_fixture_fidelity.log` | J4 保真：51 块逐字节一致、剔除集 = {PM-1158, PM-1159}、三单判据值、重复块 8 处注记 |

## 三、§三 边界自查

| # | 边界 | 自查 |
|---|---|---|
| 1 | 只动 test_three_read_078.py + 新增夹具；three_read/orchestrator/sign_gate 零改动 | ☑ J5 diff 面 |
| 2 | 不动实盘台账/索引/流水/任务卡/状态目录（J2 改后即还原+diff 自证） | ☑ j2_drift.log：cmp 零差异、grep 0 |
| 3 | 不顺手修 QA DONE 收集窗口、流转索引清单滞后等挂账 | ☑ 全部未触碰 |
| 4 | 仓库内跑全量回归（沙箱禁令已解除） | ☑ J1 在仓库内执行 |
| 5 | 不 commit/push | ☑ 未提交 |

---

*开发 · 2026-12-08 · DS-DEV-084 · 测试夹具解耦（全链复核 DS-QA-245）*
