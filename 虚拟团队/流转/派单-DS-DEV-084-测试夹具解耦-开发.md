# 派单 · DS-DEV-084 · test_three_read_078 实盘台账断言改夹具（测试解耦小单）

- **单号**：DS-DEV-084（系统线·开发段）｜**索引**：#600｜**立单回合**：PM-1169｜**结案预取**：PM-1170｜**R11 预取**：DS-QA-245
- **归属线**：协调线（PM 派发）→ 开发承接
- **性质**：测试代码改动——按 05 §四 表第一行「有代码改动必派 R11」，本单走全链复核（验证解耦本身）
- **依据**：用户 2026-12-08 裁决（item「test_three_read_078 三个实盘台账数据断言测试」轮内选 1）：「立小单修夹具：断言改读样例台账」。缺口实证：`TestRealLedgerSubjectOwnership` 三测（test_270_takes_qa202_level4_not_pm998 / test_271_never_5 / test_271_takes_qa203_level4）直读实盘台账做数据断言，PM-1158/1159 补结案回合把 270/271 evidence 4→5 后翻红（DS-DEV-083 期间开发发现并如实上报，PM-1165 复现归因、台账 PM-1165/1166 挂账）

## §一 修法方向（用户裁定口径，实现细节归你）

`orchestrator/v1/tests/test_three_read_078.py` 的 `TestRealLedgerSubjectOwnership` 类：

1. **解耦**：三测（及同类 test_ar070_still_5_by_own_subject 若同病）改读**冻结夹具台账**——`three_read.read_ledger(tid, override)` 已支持 override，同类 `TestFixtureSubjectOwnership` 已在用样例台账（LED fixture），照该模式做；夹具文件建议 `orchestrator/v1/tests/fixtures/ledger_078_real_snapshot.md`（内容=从实盘台账摘取的 270/271/070 判据回合，含各自结论级：270=QA-202 level4、271=QA-203 level4 且 peak≤4、070=PM-1101 level5），**断言语义一字不改**——只换数据源，不放宽判据
2. 夹具内容以**修复前实盘台账的历史判据回合**为准（冻结快照，此后不随实盘漂移）；270/271 的 PM-1158/1159 补记回合（5 级、主语为结案登记）与本组断言无关，不必入夹具——但若入夹具须证明不改变断言结果
3. 类名/文档串可顺手改为夹具口径（如 `TestSubjectOwnershipSnapshot`），但**测试方法名与断言不动**
4. 零触碰：three_read.py、orchestrator.py、其他测试类、实盘台账/索引/流水

## §二 判据（全部机械可验）

| # | 判据 | 验证 |
|---|---|---|
| J1 | **全量回归绿**：修复后仓库内跑全量 v1 单测 = 全绿、0 FAIL（当前 105 测 102 OK + 3 FAIL → 105+ 全 OK） | 测试日志 |
| J2 | **漂移免疫**：临时改动实盘台账任一回合（沙箱副本或改后即还原+diff 自证）后，本文件全部测试仍绿——证明不再耦合实盘 | 双向日志 |
| J3 | **断言语义不变**：三测断言逐条 diff 核——仅数据源换 override，assertEqual/assertIn/assertFalse 内容与期望值零改动 | diff 核 |
| J4 | **历史判据保真**：夹具中 270/271/070 的判据回合与实盘台账对应回合逐字段一致（提取时点注明） | 夹具 vs 台账对照 |
| J5 | **零越权**：diff 面 = test_three_read_078.py + 新增夹具文件；three_read/orchestrator/其他测试零改动；未 commit/push | diff 核 |

## §三 边界（越界即 FAIL）

1. 只动 `orchestrator/v1/tests/test_three_read_078.py` + 新增夹具文件；`three_read.py`/`orchestrator.py`/`sign_gate.py` 零改动
2. 不动实盘台账/索引/流水/任务卡/状态目录（J2 实验用副本或改后即还原并 diff 自证）
3. 不顺手修：QA DONE 收集窗口缺口、流转索引清单滞后等其他挂账不属本单
4. 回归须含全量测试套（现 105 测 + 本单新增），沙箱禁令已解除可仓库内跑
5. 不 commit/push（PM 结案后合并提交）

## §四 交付物

- `交付-DS-DEV-084-测试夹具解耦-开发.md` 落 `虚拟团队/流转/`，三必答齐全（`validate_deliverable(role='DE')=(True,[])`）；正文含 J1~J5 落点与全量日志摘录
- 取证 `data/dsdev084/`（不入 git）
- DONE：等 PM 推卡投 PENDING 后由你的会话自落 `sessions/dev/DONE_DS-DEV-084.md`（front-matter `task_id: DS-DEV-084 / stage: dev / role: dev`）——照 081/082/083 流程

## §五 角色提示词（PM-032 强制附）

你是 FusionTrader 的开发，工作区 = 仓库根 `/home/super/workbuddy/fusion-trade`，所有路径相对仓库根，禁止到仓库外读写。本单是测试解耦的最小改动：断言语义一字不改、只换数据源为冻结夹具；判据见 §二（全量绿+漂移免疫为主），边界见 §三（实盘零触碰），越界即返工。改完不 commit，DONE 等 PENDING。

---

*项目经理（PM） · 2026-12-08 · PM-1169 · DS-DEV-084 立单派发（测试夹具解耦，全链复核验证解耦本身）*
