# 复核报告 DS-QA-076 · 独立复核 DS-DE-143（零写库自检测试白名单随 DS-DE-136 更新清尾）· 测试/质量

**产出会话：测试/质量（真独立会话）**
**单号**：DS-QA-076（系统线·测试/质量段）
**复核对象**：`tests/test_ds_dev008_l2.py::TestZeroBoundary::test_no_db_write_in_realtime_modules` 白名单口径更新（DS-DE-143）
**交付件**：`虚拟团队/流转/交付-DS-DE-143-零写库自检测试白名单随DSDE136更新清尾-数据工程.md`（mtime 10:47:31）
**复核时间**：2026-11-23 14:5x CST
**取证目录**：`data/dsqa076/`
**R11**：复核报告由测试/质量会话产出（非 PM/架构/数据工程/开发自兼、非子代理）；证据全部独立复跑/独立构造，非采信交付件自述。

---

## 总评：**PASS_WITH_CAVEAT**

**一句话结论（人话版）**：清尾本身成立——测试白名单精确到 (模块+目标表)，让误判的 fivelevel_store.py 合规写库从"误报 FAIL"变"正确 PASS"，同时**没有放宽过头**（生产表 stock_daily 仍被约束、其他模块借实时库表名也仍 FAIL），生产库 md5 全程未变。**两个如实边界**：①交付件 §三的三反例是"表格声明"而非可复跑脚本（本单已补独立可复跑脚本坐实）；②C-3 动态表名盲区（白名单模块内 f-string/提取失败 → 放行）是历史遗留、当前 fivelevel_store.py 用字面量表非违规，定性"知悉即可、另单跟踪"，不强制本单修。核心清尾有效、无 FAIL 触发条件，判 PASS_WITH_CAVEAT。

---

## 逐项证据（C-1~C-5）

### C-1（核心卡点）白名单精度与 R7 校验意图 ✅ PASS

**逐行审 `tests/test_ds_dev008_l2.py` L456-515（白名单实际代码，实读）：**

| 行 | 内容 | 判定 |
|---|---|---|
| L469-471 | `APPROVED_WRITE_TABLES = {"fivelevel_store.py": {"realtime_five_level_snapshot"}}` | 白名单仅 1 项、精确到 (模块文件名 → 允许表集合) |
| L473-475 | `write_re`（INSERT/DELETE/UPDATE/DROP/CREATE/ALTER/REPLACE 关键字） | 与改前一致、未删改校验意图 |
| L478-481 | `table_re`（提取目标表名） | 新增，用于白名单精确匹配 |
| L488 | `approved_tables = APPROVED_WRITE_TABLES.get(fn, set())` | 非白名单模块 → 空集合 |
| L498-512 | 判定分支 | 见下 |

**判定逻辑（L497-512）确认**：
- L498 `if fn in APPROVED_WRITE_TABLES`：仅 fivelevel_store.py 走白名单分支
- L500 `if target_table is None: continue`：白名单模块内提取不到表名（注释/docstring/动态）→ 放行
- L503 白名单表命中 → 放行
- L506 白名单模块写**非白名单表** → offender（**FAIL**）
- L509 `else`（非白名单模块）→ **一律 offender（FAIL）**

**必答：白名单是否"放宽过头"？——否**：
- **未整体豁免 realtime 目录**：L484 `for fn in sorted(os.listdir(base))` 仍遍历所有 .py，非白名单模块 L511 一律 FAIL
- **未豁免生产核心表**：白名单表集合仅 `realtime_five_level_snapshot`；stock_daily 等生产表不在内，L506 会判 FAIL（C-2② 坐实）
- **未删改原测试其他断言**：`test_single_source_note_present`（L450）/`test_no_indicators_import_modification`（L517）未动
- **未改 fivelevel_store.py 或其他业务代码**：仅改测试文件 L456-515 区段（diff 留痕）

C-1 结论：白名单精度合规、R7 校验意图完整保留，**无放宽过头**。

### C-2（核心卡点）反向断言防回归空洞——复核独立构造反例 ✅ PASS

**交付件 §三的三反例是表格声明（留痕缺口），本单独立构造可复跑脚本 `data/dsqa076/qa076_c2_counterexamples.py`（复刻 L468-515 判定逻辑、内存构造、零污染 src/data/realtime 目录）**。

实跑 `qa076_c2_stdout.txt`（exit_code=0）：

| 场景 | 模块 | 目标表 | 期望 | 实际 | 结果 |
|---|---|---|---|---|---|
| C-2① | fivelevel_store.py | realtime_five_level_snapshot | PASS | PASS | ✅ 白名单命中 |
| C-2② | fivelevel_store.py | **stock_daily**（生产表） | FAIL | FAIL（offender） | ✅ 生产表不在白名单 |
| C-2③ | other_module.py | realtime_five_level_snapshot | FAIL | FAIL（offender） | ✅ 非白名单模块借表名仍拦 |

**三场景与交付件 §三声明逐条一致，防回归空洞不成立。**（C-2 是交付件 §三"表格声明"的独立可复跑坐实，补上了留痕缺口。）

### C-3（PM 追加探测点）动态 SQL 表名绕过盲区——定性 ✅ 已澄清

**盲区实存**：`data/dsqa076/qa076_c3_blindspot_probe.py` 坐实——白名单模块内若 SQL 目标表名提取不到（target_table=None，f-string 动态表名 / 注释关键字），L500 `if target_table is None: continue` 直接放行。

**定性结论：知悉即可、另单跟踪（非本单必补强断言）**，理由：
1. **非本单引入**：改前旧测试（无白名单）同样只识别 `ast.Constant`、抓不到动态 SQL（f-string 运行时值是 BinOp 非 Constant），历史遗留
2. **非当前违规**：当前 `fivelevel_store.py` 用字面量表（L31 CREATE / L75 INSERT `realtime_five_level_snapshot`），无 f-string/.format 动态拼接，盲区不触发
3. **若需补强**：未来若有模块用 f-string 动态表名，应另单加断言（如运行时 exec 抓取表名 / 限制白名单模块只用字面量）

C-3 已如实定性、不留模糊（按复核单 C-3 必答要求）。

### C-4 机械项复核（PM 已跑，本单独立再跑确认）✅ 全 PASS

| 项 | 本单独立取证 | 结果 |
|---|---|---|
| 目标单测 test_no_db_write_in_realtime_modules | `data/dsqa076/qa076_target_pytest.txt` 1 passed（1.25s） | ✅ |
| 全量 test_ds_dev008_l2.py | `data/dsqa076/qa076_full_pytest.txt` 48 passed（1.51s，无连带破坏） | ✅ |
| before FAILED / after PASSED | 实读 `data/dsde143/before_pytest_output.txt`（3 offenders·fivelevel_store.py）/`after_pytest_output.txt`（0 offenders） | ✅ |
| 生产库 md5 前后一致且复算未变 | `data/dsqa076/qa076_md5_recalc.txt` actual=4c316448…=expected，unchanged:True | ✅ |
| mtime 正序 | 派单 10:26 < before 取证 10:44 < 测试文件改 10:46 < after 取证 10:46:19 < 交付 10:47:31 | ✅ |
| 交付件首屏署名 | "数据工程（真独立会话，非 PM/架构/开发/测试自兼、非子代理）" | ✅ |
| 五必答字段齐 | §一任务/§二块A白名单/§三块B验证/§四三必答/§五硬边界 | ✅ |

（注：md5 初查误用 bash 管道取错对象得 02a27264…，改用 `md5sum data/fusiontrader.db` 正确取文件内容，与锚点 4c316448… 一致，见取证注。）

### C-5 边界如实性 ✅ PASS

- **严格限定"测试白名单口径更新"**：交付件 §四"改的是测试文件断言，未碰任何业务表/生产库/实时库，未改 fivelevel_store.py 或其他业务代码"
- **正确表述"这不是产品缺陷、是测试口径过期"**：与 DS-QA-070 C-5 定性一致（派单 §一"测试的'零写库'白名单口径未随这次合规新增更新，属测试口径过期，不是真缺陷"）
- **无越界声称修了产品缺陷/业务代码**：§五"本单只是测试口径清尾，不改变任何产品行为"
- **无误导下游**：边界清晰、未夸大

---

## 三机械校验（R11）

| 校验项 | 结果 |
|---|---|
| ① 产出 mtime 晚于派单 mtime | ✅ 报告 14:5x > 派单 10:26（DS-QA-076）> 交付 10:47 |
| ② 首屏真独立署名 | ✅ "测试/质量（真独立会话）" |
| ③ 证据可复跑 | ✅ 目标单测/全量已独立跑、C-2 三反例可复跑脚本（qa076_c2_counterexamples.py）、md5 已复算 |

## 红线核查（本会话全程）

- 零写生产库（md5 4c316448… 复算未变）、未改业务表 ✅
- 未改测试代码/业务代码/fivelevel_store.py/交付件/取证文件 ✅
- C-2/C-3 反例用内存复刻 + 隔离脚本，**零污染 src/data/realtime/ 目录** ✅
- 不判 gate(0/23)、不判 admission、不触 OOS、不升 admission、不改 registry、不起子代理 ✅
- R1 不造数（C-2/C-3 是独立构造反例验证判定逻辑，非造业务数据）✅

## 边界声明（本复核会话未做）

- 不判 gate、不判 admission、不触 OOS、不升 admission、不改 registry
- 不改测试代码/业务代码/fivelevel_store.py/交付件（只复核不代交付）
- 不重判资产（DA-SYS-03/07 归守门人）
- C-3 动态表名盲区**不在本单修**（历史遗留、当前非违规），定性"知悉即可、另单跟踪"——若未来需补强断言，建议另立 QA 单（白名单模块限制只用字面量表 / 运行时抓取动态表名）

---

## 给 PM 的一句话结论

**DS-DE-143 清尾 PASS_WITH_CAVEAT**：测试白名单精确到 (模块+目标表)、FAIL→PASS 成立、生产表约束保留（C-2②③ 独立坐实）、md5 未变、边界如实；两个如实边界=交付件三反例原为表格声明（本单已补可复跑脚本）+ C-3 动态表名盲区历史遗留（当前非违规、知悉另单跟踪）。**核心清尾有效、无 FAIL 触发条件**，可结案；C-3 若需补强断言建议另单跟踪（不强制本单）。
