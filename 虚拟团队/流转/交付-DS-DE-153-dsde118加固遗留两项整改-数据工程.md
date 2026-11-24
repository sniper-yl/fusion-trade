# 交付 · DS-DE-153 · DSDE118 加固遗留两项整改 · 数据工程

- 交付人：数据工程（独立执行会话）
- 日期：2026-11-24 10:3x
- 性质：**整改小单**（PM-518，落地 DS-QA-086 R11 PASS_WITH_CAVEAT 两项遗留 CAVEAT）
- 单号：DS-DE-153
- 台账回合：**DE-183**（数据工程 DE 段自取号，落盘前 grep 实际最大值只增不复用；前最大 DE-182）
- 派单：派单-DS-DE-153（PM-518）

---

## 一、一句话结论

DS-DE-151 加固遗留两项 CAVEAT 已整改：**R-A** `test_r2_degrade` 从零 assert 假绿补为 3 条实质 assert（单票 504 不中断、失败票收录、error log 调用），反向验证证明非恒真；**R-B** DS-DE-151 交付件 CONFLICTS 路径自述（第 26/113 行）经 R7 更正为符合实际的"现随 EVID 落 `data/dsde118/conflicts/`；`slde090r/conflicts/` 历史目录未迁移未扰动"。**生产代码零改动、零写生产库**。

---

## 二、R-A 整改：test_r2_degrade 补实质 assert

### 2.1 整改前（假绿）

原 `test_r2_degrade`（tests/test_dsde118_hardening.py L78~121）全函数只有 print、零 assert，无论 `build_records` 是否真降级都恒 PASS。

**整改前单测输出**（`data/dsde153/pytest_before.txt`）：
```
tests/test_dsde118_hardening.py::test_r2_degrade PASSED            [ 60%]
============================== 5 passed in 1.31s ==============================
```

### 2.2 整改后（3 条实质 assert）

| assert | 验证内容 | 反向验证 |
|---|---|---|
| assert 1（核心降级） | `build_records` 单票 504 失败后不抛出、返回四元组、东财兜底票 sh.600000/sz.000001 保留 | 去掉 RetriesExhausted 后 out 仍为 list（恒真——但 assert2 会失败） |
| assert 2（失败票收录） | `cninfo_fail_codes` 含 code6="600000"、last_status=504、reason 含"504" | **去掉 RetriesExhausted → fail_codes 为空 → 必失败**（非恒真 ✅） |
| assert 3（辅助） | `write_error_log` 被调用（失败票触发错误记录） | 去掉 RetriesExhausted → 未调用 → 必失败（非恒真 ✅） |

### 2.3 关键技术细节

生产代码 `build_records` 在 try 块内（L360）调用 `fetch_cninfo_active`，**但 try 块外（L374）还会无条件再调一次**。若用有限列表做 `side_effect`，第二次调用耗尽列表会触发 StopIteration。故用**基于 code6 的无限 side_effect 函数**，所有调用都稳定抛 `RetriesExhausted`（600000→504、000001→503），确保测试只走降级确定路径。

### 2.4 整改后单测输出

```
tests/test_dsde118_hardening.py::test_r0_print_bug_fix PASSED
tests/test_dsde118_hardening.py::test_r1_retry PASSED
tests/test_dsde118_hardening.py::test_r2_degrade PASSED ← 3 条实质 assert
tests/test_dsde118_hardening.py::test_r3_progress PASSED
tests/test_dsde118_hardening.py::test_r4_cleanup PASSED
============================== 5 passed in 1.51s ==============================
```

### 2.5 反向验证（验收口径要求）

```python
# 去掉 RetriesExhausted（fetch_cninfo_active 返回空）
mock_fetch.return_value = []
out, hit, req, fail = build_records(...)
# fail(600000) = []  → assert2 必失败 → 断言有效（非恒真）
```

---

## 三、R-B 整改：CONFLICTS 路径文字 R7 更正

### 3.1 事实核查

| 目录 | 状态 | 说明 |
|---|---|---|
| `data/dsde118/conflicts/` | 存在（11-24 09:49 建，空目录） | 随 `EVID` 常量（WORK/dsde118）继承 |
| `data/slde090r/conflicts/` | 存在（2 个历史文件，未扰动） | `conflicts_20261122_090402.json`、`conflicts_20261123_172709.json` |

### 3.2 更正内容

**只改文字、不改代码、不迁移任何目录**。在 DS-DE-151 交付件文末追加 R7 注记（并在第 26/113 行就地更正并标注）：

> **原文**（第 26 行 R-5 表格行 + 第 113 行遗留项 3）：
> "CONFLICTS 仍按裁定路径 `data/slde090r/conflicts/`"
>
> **更正为**：
> "CONFLICTS 现随 `EVID` 常量落 `data/dsde118/conflicts/`；`data/slde090r/conflicts/` 为历史目录，本单未迁移、未删除、未扰动。"

### 3.3 未越界

- ❌ 未迁移/未删除 `data/slde090r/conflicts/` 或 `data/dsde118/conflicts/`（只改交付件文字描述）
- ❌ 未改生产代码 `dsde118_disclosure_scheduler.py`（CONFLICTS 实际行为正确）
- ✅ R7 只增不改：在交付件文末追加 R7 注记，不删改原有结论/单测结果/生产库判据

---

## 四、必答声明（三必答）

### 4.1 数据口径声明

- **未动任何数据清洗/填充逻辑**：本单只改单测 + 交付件文字，未触任何业务数据取数/清洗/入库；
- **缺值如实置 NULL**：无涉及；
- **不虚构**：assert 3 条均为真验降级行为的实质断言，反向验证证明非恒真。

### 4.2 指标来源声明

- **未动任何指标计算**：`selfcheck_s1~S5` 逻辑未动，S5 阈值 ≥95% 未动；
- **无盘后 vs 实时同步问题**：本单不涉指标计算。

### 4.3 未成交/未执行记录

- 本单为单测+交付件文字整改，**非回测/信号任务**，无信号触发、无成交/未成交（N/A）。

---

## 五、硬边界自查

| 红线 | 要求 | 自查 | 结果 |
|---|---|---|---|
| 不改生产代码 | `scripts/dsde118_disclosure_scheduler.py` 一律不动 | mtime `2026-11-24 09:52:47` 未变（加固时已定，本单未触） | ✅ |
| 不改 `selfcheck_s5`/S1~S4/东财取数/交易日判定/任务触发器 | 未涉 | 未改 | ✅ |
| 不碰生产库 | 单测跑 `FT_TEST_DB=data/fusiontrader_slim.db`；本单不实跑调度器、不写库 | md5 `7620ac73c05de56d2b960b88a63bd00b` 前后一致 | ✅ |
| 不碰 `data/slde094/`/l4 表/registry/gateway_discover.py | 未涉 | 未碰 | ✅ |
| 不迁移/不删除 conflicts 目录 | 只改交付件文字描述 | `data/slde090r/conflicts/`（2 文件）、`data/dsde118/conflicts/`（空目录）均在 | ✅ |
| 不动计划任务触发器 | 周一/三/五 16:00 不变 | 未动 | ✅ |
| R7 只增不改 | 交付件文字更正走 R7 注记 | 文末追加 + 就地标注（原有结论/单测结果/生产库判据未删改） | ✅ |

---

## 六、取证目录 `data/dsde153/`

| 文件 | 内容 |
|---|---|
| `pytest_before.txt` | 整改前单测输出（5 passed，test_r2_degrade 零 assert 假绿） |
| `pytest_after.txt` | 整改后单测输出（5 passed，test_r2_degrade 3 条实质 assert） |
| `md5_recalc.txt` | 生产库 md5 复算（`7620ac73…` 零写库判据） |
| `boundary_mtime.txt` | 边界 mtime 核查（生产代码、slde090r/conflicts） |
| `evidence_summary.txt` | 取证汇总 |

---

## 七、遗留/风险

1. **生产代码 L360/L374 双调**（build_records 在 try 块内外各调一次 fetch_cninfo_active）：测试已用无限 side_effect 规避，但生产代码本身有**一次冗余调用**（每次票多请求一次 CNINFO）。**非本单范围**（派单硬约束"不改生产代码"）；可另单收尾。
2. **DS-DE-151 遗留项③（首跑证据）**：不在本单范围，由 PM-517 登记的一次性自动化跟踪（周三 11-25 16:30）。

---

## 八、下一步

1. PM 粗评（职责 8）
2. 派 R11 独立复核（`复核单-DS-QA-XXX-独立复核-DS-DE-153-…-测试质量.md`）
3. 守门人 gate：等 R11 独立复核报告后再出 gate 单

**交付 ≠ 闭环**：待 PM 粗评 + R11 独立复核后方可 gate。

---

*交付人：数据工程（2026-11-24 10:3x）*  
*依据：派单-DS-DE-153、PM-518、DS-QA-086 R11 PASS_WITH_CAVEAT、01-红线与约束.md R1/R4/R5/R7、数据工程启动提示词.md*  
*红线：不改生产代码/不碰生产库/不迁移 conflicts/R7 只增不改/零写库/三必答声明齐*