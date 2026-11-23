# 复核单 DS-QA-076 · 独立复核 DS-DE-143（零写库自检测试白名单随 DS-DE-136 更新清尾）

**任务性质**：系统线·测试/质量·独立复核（新派单）
**单号**：DS-QA-076（QA 段前最大 DS-QA-075 → 076）
**派单方**：PM
**承办方**：测试/质量（**真独立会话**——非 PM/架构/数据工程/开发自兼，非子代理。R11 铁律：复核报告只能由测试/质量会话产出）
**派单时间**：2026-11-23 10:5x
**前置核查**：`pre_dispatch_check.sh DS-QA-076` EXIT=0；单号前缀与文件名查重=0

---

## 一、复核对象

- 交付件：`虚拟团队/流转/交付-DS-DE-143-零写库自检测试白名单随DSDE136更新清尾-数据工程.md`（mtime 10:47:31）
- 派单：`虚拟团队/流转/派单-DS-DE-143-零写库自检测试白名单随DSDE136更新清尾-数据工程.md`（mtime 10:26:34）
- 被改文件：`tests/test_ds_dev008_l2.py::TestZeroBoundary::test_no_db_write_in_realtime_modules`（mtime 10:46:03）
- 取证目录：`data/dsde143/`（4 文件：before_pytest_output.txt 10:44:38 / before_md5.txt 10:44:46 / after_pytest_output.txt 10:46:19 / after_md5.txt 10:47:03）
- 历史渊源：DS-QA-070 §二 C-5 遗留尾巴 → PM-480 立清尾单 → 本单验证。关联 `fivelevel_store.py`（DS-DE-136 合规新增的实时库写模块，**本单不得改它**）

## 二、PM 粗评已独立复跑的项（正向，复核仍须独立再跑确认）

PM 未采信交付件自述，已独立跑：
- 目标单测 `test_no_db_write_in_realtime_modules` **1 passed**（1.10s）；全量 `test_ds_dev008_l2.py` **48 passed**（无连带破坏）。
- 取证原文：before FAILED（3 offenders，fivelevel_store.py 的 CREATE TABLE/INSERT INTO）、after PASSED（0 offenders）；before/after md5 均 `4c3164482ca10697ed6edaf883afd650`，一致。
- mtime 正序：派单 10:26 < before 取证 10:44 < 测试文件改 10:46:03 < after 取证 10:46:19 < 交付 10:47:31；生产库 md5 复算未变。
- 白名单代码实际落地：`APPROVED_WRITE_TABLES = {"fivelevel_store.py": {"realtime_five_level_snapshot"}}`，精确到 (模块文件名 → 允许表集合)；判定逻辑：模块在白名单且目标表在集合→放行、模块在白名单但目标表不在集合→FAIL、模块不在白名单→FAIL、target_table=None（注释/docstring）→放行。R7 校验意图保留、非整体豁免。
- **PM 独立构造三反例验证防回归空洞**（复刻判定逻辑、内存跑、不碰 realtime 目录）：①白名单模块+白名单表→PASS（期望PASS）②白名单模块+生产表 stock_daily→FAIL（期望FAIL）③非白名单模块+实时表→FAIL（期望FAIL）。三者与交付件 §三声明一致。

## 三、复核必答项

### C-1（核心卡点）白名单精度与 R7 校验意图
- 逐行审 `tests/test_ds_dev008_l2.py` L456-515：确认白名单精确到 (模块, 目标表)，**未整体豁免 realtime 目录、未整体豁免生产核心表**；未删改原测试的其他断言；未改 `fivelevel_store.py` 或其他业务代码/测试文件。
- **必答**：白名单是否存在"放宽过头"（如把整个 realtime 目录或 stock_daily 等生产表也豁免）？如有一律 FAIL 并指出具体行。

### C-2（核心卡点）反向断言防回归空洞——复核独立构造反例
- 交付件 §三的三场景证据只是**表格声明**，取证目录 `data/dsde143/` 无独立可复跑的反例脚本/输出（这是留痕缺口，非结论错误）。
- **必答**：复核须独立构造反例（可复刻判定逻辑在内存跑、或临时造隔离样例，**不得污染 src/data/realtime 目录**），亲自验证：①白名单模块写白名单表→PASS ②白名单模块写生产核心表（stock_daily 等）→FAIL ③非白名单模块写实时库表→FAIL。三场景须与交付件 §三一致，否则 FAIL。

### C-3（新增卡点）潜在覆盖盲区——动态 SQL 表名绕过（PM 追加探测发现）
- PM 追加探测发现：白名单模块内若 SQL 目标表名**提取不到**（target_table=None，如 f-string 动态表名、注释关键字），判定逻辑 `if target_table is None: continue` 会直接放行。
- **PM 核实**：当前 `fivelevel_store.py` 用的是字面量表 `realtime_five_level_snapshot`（L31 CREATE / L75 INSERT），**无 f-string/.format 动态拼接**，故该盲区非当前违规；且改前旧测试同样只识别 ast.Constant、抓不到动态 SQL，非本单引入。
- **必答**：复核须判断——该盲区是否构成"防回归空洞"需本单补强（增断言覆盖动态 SQL / 收紧 None 分支），还是"知悉即可、另单跟踪"？给出明确处置结论与理由。**不要求本单必须修**（历史遗留盲区），但必须如实定性、不留模糊。

### C-4 机械项复核（PM 已跑，复核独立再跑确认）
- 目标单测 1 passed、全量 test_ds_dev008_l2.py 48 passed、before FAILED/after PASSED 取证、md5 前后一致且复算未变、mtime 正序、交付件首屏署名数据工程真独立会话、五必答字段齐。逐项 PASS/FAIL + 证据。

### C-5 边界如实性
- 交付件是否严格限定在"测试白名单口径更新"，未越界声称修了产品缺陷/业务代码？是否正确表述"这不是产品缺陷、是测试口径过期"（DS-QA-070 C-5 定性）？有无误导下游之处？

## 四、三档总评口径

- **PASS**：C-1~C-5 全部澄清，白名单精度合规、三反例复核独立验证成立、C-3 盲区有明确定性、机械项全 PASS、边界如实。
- **PASS_WITH_CAVEAT**：核心清尾成立（FAIL→PASS + 防回归有效），但存在如实标注的边界（如反例无独立取证脚本、C-3 盲区知悉另单跟踪），且 C-1/C-2 已给可信结论。
- **FAIL**：白名单放宽过头（生产表被豁免/整体豁免 realtime）、三反例有任一不符、越界改业务代码或 fivelevel_store.py、md5 变化、R1 造数、或 C-3 盲区被证实为当前实际违规。

## 五、交付物与落点

1. `虚拟团队/流转/复核报告-DS-QA-076-独立复核-DS-DE-143-零写库自检测试白名单随DSDE136更新清尾-测试质量.md`——首屏标注"产出会话：测试/质量（真独立会话）"，三档总评 + C-1~C-5 逐项证据。
2. 取证目录 `data/dsqa076/`：独立跑单测输出（目标 + 全量）、md5 复算、白名单代码逐行审查、C-2 三反例独立构造输出（建议落盘为可复跑脚本）、C-3 盲区定性、文件清单与 mtime。
3. 台账 QA 段自取回合号（以台账实际最大为准），只在文末追加变更记录，不整体重写台账、不改他人回合；索引主表状态行由 PM 改。

## 六、硬边界

- 只复核不代交付，不改测试代码/业务代码/`fivelevel_store.py`/交付件/取证文件/既有报告原文（R7）；不造数（R1）；构造反例**不得污染 `src/data/realtime/` 目录**（内存复刻或隔离目录，用完清理）。
- 零写生产库和实时库业务表（只读 `mode=ro`）；md5 须保持 `4c316448…`。
- 不判 gate(0/23)、不判 admission、不触 OOS、不升 admission、不改 registry、不重判资产（DA-SYS-03/07 归守门人）、不起子代理、不改索引主表。
- **C-1 白名单精度、C-2 三反例独立验证为核心卡点必须给结论**；禁止"流程走完即 PASS"；确认白名单放宽过头或反例不符即 FAIL。
