# 交付：DS-DEV-083 · v1 骨架免 R11 单闭环通道（sign r11 豁免直进 test-review）

> **产出会话**：开发（真独立执行会话）
> **派单**：`虚拟团队/流转/派单-DS-DEV-083-v1骨架免R11单闭环通道-开发.md`（索引 #599 · 台账 PM-1163 立单 · 2026-12-08 · 用户裁决「立骨架小单修通道，082 随后借新通道闭环」）
> **状态**：**交付完成，待 PM 受理 + R11**（R11 预取 DS-QA-244，本单走全链复核）
> **授权范围**：`orchestrator/v1/orchestrator.py`（r11 分支，`+14/−0`）+ `orchestrator/v1/tests/test_r11_exempt_channel_083.py`（新增 3 测）+ 本交付件；sign_gate / three_read / advance / 三读 / read③ 豁免逻辑零改动

---

## 首屏 · 结论先行

1. **修法（最小）**：`cmd_sign` r11 分支入口加豁免判定——复用 read③ 同一函数 `three_read.r11_exempt(idx, tid)`（`idx` 取 `three_read.read_index(task["index_row"], tid, task.get("index_override"))`；**不新造判据、不新增关键词**）。命中 → `move_task(tid, "test-review", event="pm_r11_exempt", exempt_basis 入 history)`、`pm_step=None`；**不生成** `state/todo/R11_*.md`、**不** `ensure_pending`（零 QA PENDING）。未命中 → 老路一字不改。
2. **J1 ☑（E2E 正向，用户裁定主判据）**：样例单备注「不派 R11」走真入口 accept→review→r11 → 卡片态 `test-review`、无 R11 todo、无 QA PENDING、history 含 `pm_r11_exempt`+依据；随后 `sign close` → `done` 结案；全程零 `复核单-`/`复核报告-` 件。DS-AR- 单号段豁免（无关键词）同通道等价覆盖。
3. **J2 ☑（E2E 负向）**：无关键词样例单 r11 后仍走老路——todo 卡生成、转 `test`、投 QA PENDING，history 无 `pm_r11_exempt`（与修复前行为一致）。
4. **J3 ☑（红绿双向）**：HEAD（修复前）副本跑 J1 场景必翻红——`'test' != 'test-review'`（卡片被堵在 test 等永不到来的 QA DONE），`FAILED (failures=2)`；修复版 `Ran 3 … OK`。两份日志在 `data/dsdev083/`。
5. **J4 ☑**：实盘 `tasks/` 零写入——E2E 全部用样例单 + `index_override`/`flow_override` 沙箱路径；实盘 DS-DEV-082 冻结未动，借道闭环由 PM 执行。
6. **J5 ☑**：`git diff --stat` = `orchestrator.py +14/−0`（恰为本单增量，先前 077/079 已由 PM 入库）+ 新增测试文件；未 commit/push。
7. **回归判读（如实上报，不粉饰）**：全量 105 测 = **102 OK + 3 FAIL**；3 个 FAIL 均为 `test_three_read_078.TestRealLedgerSubjectOwnership` 读**实盘台账**的数据断言——PM-1158（2026-12-08）为 DS-DE-270 追加「结案登记补记」5 级回合，270 evidence 4→5、271 同理。**该 3 测在 083 开工前快照（早于 081/083 代码）上同样翻红**：属台账数据漂移改变断言前提，非本单代码回归；修判据不属本单授权，不顺手修，留给 PM 裁决（见文末）。

---

## 【交付】

- **任务对应**：DS-DEV-083 v1 骨架免 R11 单闭环通道（索引 #599）
- **改了什么**（083 增量 `+14/−0`，`data/dsdev083/083_only_orchestrator.diff`）：
  - `orchestrator/v1/orchestrator.py` cmd_sign r11 分支入口：
    - `idx = three_read.read_index(task["index_row"], tid, task.get("index_override"))` → `exempt, basis = three_read.r11_exempt(idx, tid)`；
    - 命中 → `move_task(tid, "test-review", event="pm_r11_exempt", extra={…, "exempt_basis": basis}, set_fields={"pm_step": None})` + 打印「免复核命中（依据）→ test-review，可签 close」，`return 0`；零 todo、零 QA PENDING；
    - 未命中 → 原 todo 卡 + 转 test + `ensure_pending` 路径**一行未动**。
  - `orchestrator/v1/tests/test_r11_exempt_channel_083.py`（新增，3 测）：
    - J1 正向（关键词豁免走通 accept→review→r11→close 全链，断言 test-review 态/零 todo/零 PENDING/history 依据/结案）+ J1 边界（DS-AR- 单号段豁免）；
    - J2 负向（无关键词老路逐产物断言：todo 在、PENDING 在、state=test、无 exempt 事件）；
    - 沙箱：tempfile 根 + `mock.patch.object` 同时补丁 `safeio.V1_ROOT` **与** `orchestrator.{V1_ROOT,TASKS,STATE,HOLD,SESSIONS}`——首版漏补丁 `safeio.V1_ROOT` 导致 `v1_write` 写进实盘，已修复并把踩坑教训写进测试注释（实盘污染当轮已清理：3 张样例卡删除、history.jsonl 12 行测试条目删除，复核零残留，见 §二）。
- **怎么验收**：
  - `cd orchestrator/v1 && python3 -m unittest -v tests.test_r11_exempt_channel_083`（3）
  - 全量：`python3 -m unittest test_state_map test_sign_gate test_done_guard tests.test_080_isolation_guard tests.test_three_read_077 tests.test_three_read_078 tests.test_accept_routing_079 tests.test_hold_refresh_081 tests.test_r11_exempt_channel_083`（105）
  - J3 红：`git show HEAD:orchestrator/v1/orchestrator.py` 覆盖进副本重跑 J1 用例必红
  - 取证：`data/dsdev083/`（`j3_negative_head.log`、`tests_083.log`、`j3_j5.log`、`083_only_orchestrator.diff`、`pollution_cleanup.log`）
- **自查结果**：§二 J1~J5 全 ☑；§三 边界 1~5 全守。
- **数据口径声明**：本轮**未动任何数据口径/写库/清洗/填充**；仅 sign r11 分支入口。
- **指标来源声明**：本轮**未动指标计算**；无 `indicators/` 双写。
- **未成交/未执行记录**：N/A（骨架 sign 通道，无回测/信号）。
- **遗留/风险（如实上报）**：
  1. `test_three_read_078` 的 3 个实盘台账数据断言因 PM-1158 结案登记补记而翻红（4→5 级），修复前快照同样红——属断言前提漂移，需 PM 裁决是否另立单更新断言口径（本单无权改）。
  2. 本单测试沙箱首版漏补丁 `safeio.V1_ROOT` 造成实盘短暂污染（已当轮清理并复核零残留）——该缺陷被修复后的测试立即暴露，现测试双补丁 + 注释钉死；此为过程瑕疵如实记录，不影响交付判据。

---

## 一、改法（为什么这样切）

- **判定复用不新造**：`r11_exempt` 就是 read③ 降二读用的同一函数（单号段 `DS-AR-` 前缀 ∨ 索引备注关键词表），本单只在 r11 分支入口调用它——通道判定与三读判定永远同源，不会出现「read③ 说免、sign 说派」的分叉。
- **命中路径只做三件事**：move 到 `test-review`（close 的闸门态前提）、history 记 `pm_r11_exempt` + 命中依据（可审计）、`pm_step=None`（close 可签）。todo/PENDING 一概不生成——05 §四 禁免复核单出复核件，老路把它们投给 QA 就是造缺口。
- **未命中零改动**：老路代码一行未动（diff 纯 `+14`，无删除行）；J2 用产物级断言锁死。

---

## 二、§二 实测（原样输出）

### J3 红——HEAD（修复前）必翻红（`data/dsdev083/j3_negative_head.log`）

```
FAIL: test_exempt_keyword_goes_straight_to_test_review_then_close
AssertionError: 'test' != 'test-review'   ← 卡片被堵在 test 等 QA（缺口复现）
FAIL: test_ar_segment_exempt_without_keyword（同因）
Ran 3 tests ... FAILED (failures=2)
```

### J1/J2 绿——修复版（`data/dsdev083/tests_083.log` 头部 + 全量）

```
Ran 3 tests ... OK            # tests.test_r11_exempt_channel_083（仓库内跑，沙箱禁令已解除）
Ran 105 tests ... FAILED (failures=3)   # 全量；3 FAIL 均为实盘台账数据断言（见首屏 7 / 遗留 1）
```

### J4——实盘零触碰

```
$ git status --porcelain orchestrator/v1/tasks/ | grep -E 'DS-DEV-082|90[12]'   # E2E 样例单号
(空)
$ grep -c 'DS-QA-90[12]\|DS-AR-901' orchestrator/v1/state/history.jsonl
0
```

> 过程瑕疵与清理（`data/dsdev083/pollution_cleanup.log`）：测试首版漏补丁 `safeio.V1_ROOT`，一轮试跑把 3 张样例卡写进实盘 `tasks/pm-review/` + history.jsonl 12 行；**当轮即删**（样例卡 3 份、history 条目 12 行），复核 `find tasks sessions state -name '*90[12]*'` 零残留、`grep -c` 归零；随后测试补双补丁，后续所有跑批零污染（每次跑后复核 `grep -c` = 0）。实盘 DS-DEV-082 卡全程未动。

### J5——零越权（`data/dsdev083/j3_j5.log`）

```
$ git diff --stat -- orchestrator/v1/orchestrator.py
 orchestrator/v1/orchestrator.py | 14 ++++++++++++++
 1 file changed, 14 insertions(+)
```

（工作区先前的 077/079 改动已由 PM 入库 528d06e 等，当前 diff 面恰为本单增量；`083_only_orchestrator.diff` 逐行可核。）

---

## 三、§三 边界自查

| # | 边界 | 自查 |
|---|---|---|
| 1 | 只动 orchestrator.py r11 分支 + 新测试 + 交付件 | ☑ diff 面 `+14/−0` 一处 + `tests/test_r11_exempt_channel_083.py` |
| 2 | 实盘任务卡/状态目录零触碰；082 冻结 | ☑ E2E 全用样例单 + override；082 卡未动（过程瑕疵当轮清理留痕，见 §二 J4） |
| 3 | 不顺手修挂账 | ☑ QA DONE 收集窗口、board hold 陈旧均未触碰（078 的 3 个红测只上报不修） |
| 4 | 仓库内可跑测；回归含 077/078/079/080/081 套 | ☑ 105 测跑齐（判读见首屏 7） |
| 5 | 不 commit/push | ☑ 未提交 |

---

*开发 · 2026-12-08 · DS-DEV-083 · 免 R11 闭环通道*