【复核报告】
产出会话：测试/质量（独立会话，首次）　← 必填
复核对象：DS-DEV-084（test_three_read_078 实盘断言改冻结夹具）｜ 对应复核单：复核单-DS-QA-245-独立复核-DS-DEV-084-测试夹具解耦-测试质量.md ｜ 本报告 mtime：2026-12-08（报告落盘时间）

> 结论：**PASS_WITH_CAVEAT**（E1 两套 105 测全绿 · E2 漂移免疫主判据通过且零残留 · E3 断言零改动 · E4 夹具逐字节保真 · E5 零越权 · 红线 0 · 约束 0 · CAVEAT 1）

---

## 一、功能与测试（独立重跑，不采信交付自述与 PM 粗评）

- **E1 两套全量回归**（复核单口径 59+46=105）：
  - tests/ 套：`python3 -m unittest discover -s tests -p 'test_*.py'` → `Ran 59 tests ... OK`；
  - v1 根套：`python3 -m unittest discover -s . -p 'test_*.py'` → `Ran 46 tests ... OK`。
  - 合计 **105 测全绿 0 FAIL**，078 的 16 测在 tests/ 套内全过。取证本轮命令输出。
- **功能缺陷**：0。

## 二、五项重点（E1–E5）

**E1 全量回归** — 达标（见上）。两套口径与复核单/PM 粗评一致，route 无遗漏。

**E2 漂移免疫（主判据）** — 达标
- 亲测：备份实盘台账（md5 `456500f0…`、96788 行）→ 向 `虚拟团队/05-台账.md` 临时注入同型 5 级主语回合（DS-DE-270 结案登记补记，模拟 PM-1158/1159 漂移）→ 跑 `test_three_read_078` → **16/16 仍绿**（解耦生效）。取证 `data/qa245/e2_drift_injected.log`。
- **还原自证零残留**：`cp` 还原后 `cmp`=IDENTICAL、md5 校验 `成功`、`grep -c QA-9999`=0，且我的 QA-247 回合仍在（还原未误删）。取证 `data/qa245/ledger_before.md5`、`e2_restore.log`。

**E3 断言语义不变** — 达标
- `git diff -- test_three_read_078.py` 逐行核：只有数据源（`LED_REAL` override）、类名（`TestRealLedgerSubjectOwnership`→`TestSubjectOwnershipSnapshot`）、docstring 改动；过滤 `self.assert*`/`self.fail*`/期望值行 → **零改动**（grep 无命中）。`self.assertEqual(led["evidence_level"], 4/5...)` 等断言与期望值全部保留。

**E4 夹具保真** — 达标
- 夹具块数 `grep -c '^## 回合'`=**51**（与复核单/交付件一致）；我用标题去重解析得 43 唯一标题 + 8 逐字重复块 = 51，与交付件「8 处重复块」口径吻合。
- QA 自写逐字节抽验：43 唯一块全部在实盘找到同题块且**逐字节一致 43/43**，缺失 0、不一致 0；实盘提及目标四单但夹具不含的块**恰为 2**：PM-1158、PM-1159（派单 §一.2 点名的剔除集）。取证 `data/qa245/e4_fidelity_check.log`。
- 判据值复现：`270 evidence=4/QA-202`（peak=5）、`271 evidence=4/peak=4/QA-203`、`070 evidence=5/PM-1101`，污染回合 PM-998 在场（反例不空转）。取证 `data/qa245/e4_fixture.log`。

**E5 零越权** — 达标
- diff 面仅 `test_three_read_078.py` + 新增 `fixtures/ledger_078_real_snapshot.md`；`three_read.py`/`orchestrator.py`/`sign_gate.py`/其他测试零改动（git status 仅两项）。
- 实盘台账除 E2 临时注入（已还原零残留）外零写入。

## 三、红线与约束（独立复核）

**红线逐条**：R1 通过（无造数，夹具为逐字节快照）｜R2 通过｜R3 通过｜R4 通过｜R5 通过｜R6 通过｜R7 通过｜R8/R9/R10 通过｜R11 通过（本复核为测试/质量独立产出）｜R11.1 通过（首屏三要素齐、mtime 晚于复核单 16:33）｜R12 通过。
**约束逐条**：C1–C8 全部通过（本单仅换测试数据源，不涉技术栈/存储/指标层/可见性/IS/迭代/标记/依赖）。

**数据抽查**：抽 43 块夹具逐字节比对 + 2 剔除集 + 3 单判据值 → 逐项吻合。
**指标抽查**：不适用。
**口径校验抽查**：抽 3 处（evidence/peak/last_judged_round）与夹具复现值逐项核对一致。

## 四、反例（复核单 §二）

| # | 反例 | 判定 |
|---|---|---|
| R1 | 断言被顺手放宽（期望值改动） | 未触碰（E3 断言行零改动）|
| R2 | 夹具被手写简化（判据值走样） | 未触碰（E4 逐字节一致 43/43，判据值复现）|
| R3 | 漂移注入后仍红 / 实验后台账有残留 | 未触碰（E2 注入后 16/16 绿、还原零残留）|
| R4 | diff 越界（three_read/orchestrator 被顺手改） | 未触碰（E5 仅两文件）|

## 五、CAVEAT（1，不阻断）

1. **实盘状态目录快照与上轮有差异**（receipts21→22、sessions22→25、tasks73→75），经查来自并发会话的机械链推进（15:50~16:33 的 DONE 收取、084 任务卡流转、PM-1172 批量结案），非 QA 测试所致；本轮 QA 唯一写操作是 E2 台账临时注入（已还原并 cmp/md5/grep 三证零残留）。测试全程未改实盘代码/状态目录。

## 六、隔离声明

实盘台账临时注入实验已完整还原（cmp/mdl/grep 三证）；未改代码/数据/交付原文；未 sudo；未 git add/commit/push；取证 `data/qa245/`（非零，不入 git）。

**结论：PASS_WITH_CAVEAT**（放行；CAVEAT 1 项不阻断，交 PM 结案评审定级）。
*测试/质量（独立会话） · 2026-12-08 · DS-QA-245 · DS-DEV-084 · PASS_WITH_CAVEAT · 红线 0 · 约束 0*
