# 派单 · DS-DE-153 · DSDE118 加固遗留两项整改（R-2 单测补 assert + 交付件 CONFLICTS 路径文字 R7 更正）· 数据工程

**派单方**：项目经理 PM（PM-518 台账回合）
**承接方**：数据工程
**单号**：DS-DE-153（DE 段下一位，全库前缀查重=0，`pre_dispatch_check.sh DS-DE-153` 三源一致）
**性质**：整改小单（遗留项收尾，非新功能、非返工返修）
**优先级**：P2（低）。来源＝DS-QA-086 R11 PASS_WITH_CAVEAT 的三项 CAVEAT 中的两项（R-2 单测假绿、CONFLICTS 文字不一致），测试已裁定不阻断 DS-DE-151 结案、登记为后续项，本单即落地该后续项。

---

## 一、触发原因

DS-QA-086（R11 全量独立复核 DS-DE-151 DSDE118 加固）总评 PASS_WITH_CAVEAT，遗留三项 CAVEAT：

| # | CAVEAT | 定性 | 处置 |
|---|---|---|---|
| 1 | R-2 `test_r2_degrade` 零 assert 假绿 | 测试强度不足（非生产代码缺陷，生产代码已由复核读核确认在位） | **本单 R-A 补 assert** |
| 2 | CONFLICTS 路径文档实现不一致 | 交付件自述"仍按 slde090r/conflicts/"、实落 dsde118/conflicts/；实质未删未扰 slde090r 历史 | **本单 R-B R7 文字更正** |
| 3 | 首跑证据未生成 | 代码已就绪、首跑未跑（周三 11-25 16:00 计划任务实跑后补齐） | **另由一次性自动化跟踪（PM-517 登记待观察项、周三 16:30 自动核验），不在本单范围** |

PM-517 已采信 PASS_WITH_CAVEAT 定级、DS-DE-151 已结案。本单落地遗留项 1、2；遗留项 3 另有自动化跟踪，不在本单。

---

## 二、必须交付的两项整改

### R-A · `tests/test_dsde118_hardening.py::test_r2_degrade` 补 assert（修复假绿）

**现状**（读 L78~121 验证）：`test_r2_degrade` 全函数**只有 print、没有任何 assert**，恒 PASS。mock 虽抛 `RetriesExhausted`，但无断言，无论 `build_records` 是否真降级都算过。属测试强度不足（假绿），非生产代码缺陷（R-2 生产代码 L354-372 已由复核读核独立确认在位）。

**整改要求**：

- 在 `test_r2_degrade` 中**至少补 2 条强 assert**，推荐断言：
  1. `build_records` 在 mock 抛 `RetriesExhausted` 后**不抛出、正常返回**（返回值含其他正常票，或返回空 list / 结构符合契约）；
  2. `cninfo_fail_codes` **收录了失败票**（code6="600000"、last_status=504、reason 含 "504"）；
- 保留现有 mock 构造（第 1 票抛 `RetriesExhausted`、第 2 票正常）；
- **不许**简单加 `assert True` 或 `assert result is not None` 充数——必须是真验降级行为的实质断言；
- 修后单测套件仍须全过：`FT_TEST_DB=data/fusiontrader_slim.db <项目解释器> -m pytest tests/test_dsde118_hardening.py -v`（预期 5 passed）。

### R-B · 交付件 CONFLICTS 路径文字 R7 更正（修复文档实现不一致）

**现状**（读交付件验证）：

- 第 26 行（R-5 表格行）：写「CONFLICTS 仍按裁定路径 `data/slde090r/conflicts/`」；
- 第 113 行（遗留项 3）：写「R-5 路径归位：CONFLICTS 仍按裁定路径 `data/slde090r/conflicts/`，未迁移」；
- **实际**（QA-086 读核坐实）：CONFLICTS **现随 `EVID` 常量落在 `data/dsde118/conflicts/`**（mtime 11-24 09:49 存在），`data/slde090r/conflicts/` 历史目录未删除、未扰动。

**整改要求**：

- **只改文字、不改代码、不迁移任何目录**（R7 只增不改；CONFLICTS 实际行为是正确的，问题只在文档自述文字与实现不符）；
- 用 R7 注记方式更正（在交付件文末追加 R7 更正段，或在原两处文字就地更正并标注 R7），把"仍按 `data/slde090r/conflicts/`"改为符合实际的表述：
  > "CONFLICTS 现随 `EVID` 常量落 `data/dsde118/conflicts/`；`data/slde090r/conflicts/` 为历史目录，本单未迁移、未删除、未扰动。"
- **不许**真的把 conflicts 目录迁回 slde090r（那会违背 R-5 "不要碰" 原意、扰动历史）；
- **不许**删改交付件原有结论/单测结果/生产库判据。

---

## 三、硬边界（逐条红线）

| 红线 | 要求 |
|---|---|
| ❌ 不改生产代码 `scripts/dsde118_disclosure_scheduler.py` | 本单**只改单测 + 交付件文字**，生产代码六项加固 R-0~R-5 一律不动 |
| ❌ 不改 `selfcheck_s5` / S1~S4 / 东财取数 / 交易日判定 / 任务触发器 | 未涉，一律不动 |
| ❌ 不碰生产库 `data/fusiontrader.db` | 单测跑 `FT_TEST_DB=data/fusiontrader_slim.db`；本单不实跑调度器、不写库 |
| ❌ 不碰 `data/slde094/` / `stock_l4_fund_flow_eastmoney` / `data_source_registry` / `gateway_discover.py` | 未涉，一律不动 |
| ❌ 不迁移/不删除 `data/slde090r/conflicts/` 或 `data/dsde118/conflicts/` | 只改交付件文字描述，不动任何目录与文件 |
| ❌ 不动计划任务触发器 | 周一/三/五 16:00 不变 |
| ✅ R7 只增不改 | 交付件文字更正走 R7 注记，不删改原有结论/单测结果/生产库判据 |

---

## 四、验收口径（PM 粗评 + R11 独立复核）

| 项 | 验收方法 |
|---|---|
| R-A 补 assert 真验降级 | 读 `test_r2_degrade` 全函数，确认 ≥2 条实质 assert（非 `assert True`/非恒真）；独立复跑单测 5/5 全过；若 mock 去掉 `RetriesExhausted` 触发条件、断言应失败（反向验证断言有效） |
| R-B 文字更正到位 | 读交付件第 26/113 行或文末 R7 注记，确认已改为符合实际的 "dsde118/conflicts/ + slde090r 历史未迁移未扰动" 表述；`data/slde090r/conflicts/` 目录仍在未被扰动 |
| 零写生产库 | `md5sum data/fusiontrader.db` 前后一致（= `7620ac73…`） |
| 边界未越 | `scripts/dsde118_disclosure_scheduler.py` mtime 未变；`data/slde094/`、l4 表、registry、gateway_discover.py 未碰 |

---

## 五、交付物

1. `tests/test_dsde118_hardening.py`：`test_r2_degrade` 补 ≥2 条实质 assert（R-A）
2. `虚拟团队/流转/交付-DS-DE-151-…-数据工程.md`：CONFLICTS 路径文字 R7 更正（R-B，文末追加 R7 注记或就地更正并标注）
3. `data/dsde153/`：取证目录（整改前后单测输出 `pytest_before/after.txt`、生产库 md5 复算 `md5_recalc.txt`、边界 mtime 核查 `boundary_mtime.txt`）
4. 交付件落 `虚拟团队/流转/交付-DS-DE-153-…-数据工程.md`

台账回合号自取 DE 段下一位（落盘前 grep 实际最大值，只增不复用，撞号报 PM）。

---

## 六、给数据工程的提示词

> 📌 提示词（给数据工程，DS-DE-153）：
> 你是 FusionTrader 的数据工程。任务性质：**整改小单**（PM-518，落地 DS-QA-086 R11 PASS_WITH_CAVEAT 的两项遗留 CAVEAT）。
> 必读顺序：①`d:/文档/WorkBuddy/FusionTrader/虚拟团队/流转/派单-DS-DE-153-dsde118加固遗留两项整改R2单测补assert与交付件CONFLICTS路径文字R7更正-数据工程.md` ②`虚拟团队/流转/复核报告-DS-QA-086-…-测试质量.md` §1 假绿专项 / §7 CONFLICTS CAVEAT ③`tests/test_dsde118_hardening.py` L78~121（R-A 现场）④`交付-DS-DE-151-…md` 第 26/113 行（R-B 现场）⑤`虚拟团队/01-红线与约束.md` R1/R4/R5/R7。
> 交付物：`tests/test_dsde118_hardening.py`（R-2 补 ≥2 条实质 assert）+ 交付件 R7 更正（CONFLICTS 路径文字）+ `data/dsde153/` 取证 + 交付件落 `虚拟团队/流转/交付-DS-DE-153-…-数据工程.md`；台账回合号自取 DE 段下一位。
> ⚠️ 四条硬提醒：**①只改单测 + 交付件文字，生产代码 `dsde118_disclosure_scheduler.py` 一律不动；②R-B 只改文字，绝不真迁移 conflicts 目录（会扰动 slde090r 历史）；③R-A 必须是真验降级行为的实质 assert，不许 `assert True` 充数；④全程零写生产库，单测跑 FT_TEST_DB。**

---

## 七、备注：遗留问题③（首跑证据）不在本单

DS-DE-151 遗留问题③「首跑证据链未生成」由 **PM-517 登记的一次性自动化**跟踪：**周三 11-25 16:30 自动核验** run_log / cleanup_log / md5_before_after / fp_diff / S5 通过率，达标则闭环、不达标则汇总异常报用户。**不在本单范围，本单不处理首跑证据。**

---

*派单落盘时间：2026-11-24 10:2x，PM-518*