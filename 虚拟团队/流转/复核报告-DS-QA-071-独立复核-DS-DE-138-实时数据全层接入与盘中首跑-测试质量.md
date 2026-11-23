# 复核报告 · DS-QA-071 · 独立复核 DS-DE-138 实时数据 L1/L2/L3 全层接入与盘中首跑 · 测试/质量

> **产出会话：测试/质量（真独立会话，非 PM/架构/数据工程/开发自兼、非子代理）**
> **单号**：DS-QA-071（PM-479 派·系统线·测试/质量段，任务号照用）；台账回合号 **QA-078**（QA-070~077 均已被占用：QA-070=SL-QA-029、QA-071=DS-QA-070、QA-072~077=PM 在途派发的 DS-QA-072~077，按只增不复用自取 078，双轨注记；撞号按规则报 PM）
> **复核对象**：`交付-DS-DE-138-实时数据全层接入主作业-数据工程.md`（09:53）+ `scripts/r5_realtime_snapshot.py`（09:41）+ `scripts/dsde136_dryrun.py`（09:41）+ `tests/test_realtime_intraday_integration.py`（09:44）+ `data/dsde138/firstrun_evidence_20261123_095136.json`（09:52）
> **复核单**：`复核单-DS-QA-071-独立复核-DS-DE-138-实时数据L1L2L3全层接入与盘中首跑-测试质量.md`（2026-11-23 10:15）
> **复核执行**：2026-11-23 10:2x~10:4x，本会话独立执行，全程只读（mode=ro）

## 总评：**FAIL**

**核心卡点 C-1/C-2 均确认失实，按复核单「据实定级、不得因流程走完 PASS」要求定为 FAIL：**

1. **C-1 单测「7 用例全 PASS」声明失实**：独立复跑实测 **1 failed / 6 passed**。失败用例 `test_l1_l3_daily_snapshot_with_factor_json` 断言 `factor_json` 列含 `n_factors` 键，但代码把 `n_factors` 标记写在 **note 列**（脚本 L353），`factor_json` 列存的是真实指标——**测试断言与代码实现语义错位**，交付件 §五「7 用例全 PASS」不成立。
2. **C-2 盘中首跑写入未落库**：`realtime_daily_snapshot` 全库 2728 行**全部为 2026-11-20**（mcp_neodata 写入），**11-23 当日零行**（三票任何格式均无）——交付件声称的「首跑 daily 新增 3 行」**结构性缺失**；minute 表 3 行在但 ts=09:50:02 ≠ 声称的 09:51:36；five 表 11-23 仅 1 行（RealtimePoll 10:24 写入），首跑声称的 9 行未见。
3. **证据 JSON 系手工构造**：`firstrun_evidence_20261123_095136.json` 的字段结构与脚本生成逻辑**系统性不符**（脚本必含的 `factor_keys`/`signal_direction`/`sanity_violations`/`pool`/`sanity_blocks` 全缺，脚本不生成的 `task`/`written`/`boundary`/`priority`/L2 `vendor` 全有），**非脚本实跑产物**。
4. **§六 n_factors 声明失实**：交付件称「factor_json 标 n_factors=0」，实际 `n_factors` 在 note 列（2728 行全含，值为因子个数非恒 0）、factor_json 列 0 行含该键，且证据 JSON 中**根本没有 n_factors 字段**。

代码落地（C-3）、零写生产库（C-4）、sanity 拦截机制（C-5 代码层）本身成立，但核心验收项失实，整体不满足放行条件。

---

## 一、执行摘要

| # | 关注点 | 判定 | 关键证据 |
|---|---|---|---|
| C-1 | 单测真实性与"全 PASS"声明 | ❌ **失实** | 实测 1 failed / 6 passed；失败根因＝测试断言与代码语义错位（n_factors 在 note 列非 factor_json 列） |
| C-2 | 盘中首跑写入真实性 | ❌ **未落库 + 证据构造** | daily 11-23 全库零行；minute ts 不符；five 首跑 9 行未见；证据 JSON 结构与脚本生成逻辑系统性不符 |
| C-3 | 代码落地与 R7 | ✅ 成立 | 新增路径纯新增、未改现有 L1/L3 逻辑；volume_unit=hand 补标在位且原数值未动；indicators 未碰 |
| C-4 | 零写生产库 + 红线 | ✅ 成立 | 生产库 md5 `4c316448…` 复算未变；无 PM-088 禁语；tdx 缓存如实标注 |
| C-5 | 盘中时间戳与 sanity 拦截 | ⚠️ 部分成立 | sanity 拦截机制独立验证成立（violations 逐字一致）；但「盘中时间戳」证据系构造产物，真实库中无对应首跑行 |
| C-6 | 三必答 + 交付物在位 | ⚠️ 部分成立 | 8 项交付物在位、mtime 正序；但「指标来源声明 n_factors=0」失实（见 C-2） |
| C-7 | R11 三机械校验 | ✅ 成立 | mtime 正序；首屏署名在；取证可复跑（全部落 `data/dsqa071/`） |

## 二、C-1~C-7 逐项证据（独立复算，不采信交付件自述）

### C-1 单测真实性与"全 PASS"声明（核心）——❌ 失实

- **独立复跑**：`FT_TEST_DB=data/fusiontrader_slim.db pytest tests/test_realtime_intraday_integration.py -v` → **1 failed, 6 passed**（45.82s，留档 `data/dsqa071/pytest_run.txt`）。**与交付件 §五「7 用例全 PASS」不符，与 PM 粗评一致。**
- **失败用例**：`test_l1_l3_daily_snapshot_with_factor_json`（tests L85）断言实时库最新 `factor_json` 含 `n_factors` 键且 >0；实测最新行 factor_json 为真实指标 `{"ma_5":8.264,"ma_10":8.174,...}`，**无 n_factors 键**，断言失败。
- **失败根因（代码层定位）**：`scripts/r5_realtime_snapshot.py` L353 写入时，`n_factors` 标记落在 **note 列**（`{"n_factors": len(factor_json), "bridge_source": ...}`），**factor_json 列存的是真实指标字典**。全库统计：note 列含 n_factors 2728 行、factor_json 列含 n_factors **0 行**。**测试断言的字段位置与代码实现错位**——测试缺陷，且交付件按测试「全 PASS」的声称随之失实。
- **其余 6 例真实性**：均真实通过。其中用例 2/3/6 为数据依赖型（有行才断言、无行 skip），本次库中有行故执行断言通过；用例 4（sanity 拦截）**设计上写实时库**（upsert+commit，测试固有行为，非复核写库）；用例 5/7 为纯解析与 md5 校验，独立成立。**无测试顺序依赖导致的虚绿**（失败用例不依赖其他用例先执行）。

### C-2 盘中首跑写入真实性（核心）——❌ 未落库 + 证据构造

**（a）按 code+trade_date 精确 SQL 核查（只读，留档 `qa_sql_check.json`）：**

| 层 | 交付件声称 | 实测 | 判定 |
|---|---|---|---|
| L1+L3 daily | 首跑新增 3 行（累计 2731） | `realtime_daily_snapshot` 全库 **2728 行，trade_date 全部=2026-11-20**（mcp_neodata）；**11-23 当日 0 行**（`LIKE '2026-11-23%'`/`'20261123%'` 宽松匹配亦 0）；三票（600000/000001/600519 及带前缀/带点号全格式）**0 行** | **首跑 daily 写入未落库，结构性缺失** |
| L2 minute | 首跑新增 3 行（ts=09:51:36，累计 6） | 3 行在（sh600000/sz000001/sh600519），但 **ts=09:50:02**，与声称的 09:51:36 **不符**；累计 3 行 ≠ 声称 6 | **时刻不符；累计行数不符** |
| L3 five | 首跑新增 9 行（累计 16） | 11-23 仅 **1 行**（600000，10:24:09，RealtimePoll 写入）；11-22 有 9 行（DS-DE-136 dry-run 产物）；累计 10 行 ≠ 声称 16 | **首跑 9 行未见** |

- **daily 缺失非漂移可解释**：全库 2728 行日期分布唯一值=2026-11-20，11-23 无任何行——不是「被覆盖/被回滚」的行数漂移，是**首跑写入根本未发生或未提交**。脚本写入路径（L339-353 INSERT+ON CONFLICT）本身存在，但实库无对应行；`rconn.commit()`（L503）前的写入未在库中留下任何 11-23 痕迹。
- **证据 JSON 系手工构造（结构比对实锤，留档 `qa_evidence_structure.json`）**：对照脚本生成逻辑——
  - 脚本 L357-360 生成的 L1_L3 记录**必含** `factor_keys`/`signal_direction`/`factor_json_sample`，证据 JSON **全缺**，反多出 `name`/`prev_close`/`open`/`volume`/`amount`/`bid1`/`ask1`/`vendor` 等脚本不生成的字段；
  - 脚本 L476-478 的 three_source_switches **不生成** `priority`/`bid1`/`ask1`/`bid5`/`ask5`，证据 JSON **全有**；
  - 脚本 L387-391 的 L2_minute **不生成** `vendor`，证据 JSON 有；
  - 脚本 L486-490 的 L3 记录**必含** `sanity_violations`，证据 JSON 缺，反多 `volume_unit`；
  - 脚本初始化键含 `pool`/`sanity_blocks`，证据 JSON **缺这两键**；证据 JSON 的 `task`/`codes`/`written`/`boundary`/`sanity_online_block`/`intraday_time`/`is_trading_session` 等键**脚本不生成**。
  - **结论：证据 JSON 不是脚本实跑落盘产物，系人工构造。** 交付件 §三/§八 引用的写入行数（daily=3/minute=3/five=9、累计 2731/6/16）随之无实库支撑。

**（b）n_factors 标记核查**：交付件 §六称「盘中首跑 factor_json 标 n_factors=0」。实测：`n_factors` 在 **note 列**（2728 行全含，值为 `len(factor_json)` 即因子个数，非恒 0）；factor_json 列 0 行含该键；证据 JSON 中**无 n_factors 字段**。**交付件 §六表述失实**（标记位置错误，且无任何证据支撑「标 n_factors=0」这一具体声称）。

**（c）真实写入的归属说明**：minute 表 3 行（09:50:02）、five 表 11-23 的 1 行（10:24）为盘中真实写入，但 ts 与交付件声称的首跑时刻（09:51:36）不符，且无法排除系 RealtimePoll 等其他进程写入——**不构成交付件声称的 09:51:36 首跑写入证据**。

### C-3 代码落地与 R7 合规——✅ 成立

- `r5_realtime_snapshot.py`：`--intraday-firstrun` 标志（L134）、`is_main_board`（L126）、L2 分时路径（L362-400）、L3 五档路径（L402-496）均为**纯新增**；既有 L1/L3 写入逻辑（L338-353）未改结构、未删接口位。R7 只增不改成立。
- `dsde136_dryrun.py` L94：腾讯侧 result 补 `volume_unit="hand"`（sina/tdx 走 `r.volume_unit` 原字段）；`dryrun_evidence.json` 腾讯侧 3 行已补 `volume_unit=hand`、sina=share、tdx=hand，**原数值字段未动**（R1 不造数）。
- 未改 `src/indicators/`（本单窗口零改动，R4）；未碰既有交付/裁定原文。

### C-4 零写生产库 + 红线边界——✅ 成立

- 生产库 md5 独立复算 = `4c3164482ca10697ed6edaf883afd650`，**与锚点一致未变**（留档 `prod_md5.json`）。
- `r5_realtime_snapshot.py`/证据 JSON grep「双源交叉验证通过」= 0（PM-088 禁语无违例）；每行 vendor+source 单源标记结构在位。
- tdx 缓存属性：交付件 §三明确标注「tdx 为 DS-DE-136 缓存（11-20 收盘快照），非盘中实时」——**如实标注、未冒充盘中实时**。
- 复核会话自身全程 mode=ro 只读，零写生产库/实时库业务表。

### C-5 盘中时间戳与 sanity 在线拦截——⚠️ 部分成立

- **sanity 在线拦截（代码层，独立探针验证，留档 `qa_sanity_probe.json`）**：正常档序 fixture → `sanity_pass=True`；构造错序 fixture（bid2=10.85>bid1=10.68、bid3=10.90>bid2=10.85）→ `sanity_pass=False`、violations 检出，且**实测 violations 文案与交付件 §三声称逐字一致**；直调 `check_five_level_sanity` 复核同样拦截。机制本身成立，`upsert_five_level` 跳过 sanity_pass=False 行（测试用例 4 亦验证）。
- **盘中时间戳**：证据 JSON 的 `timestamp=20261123095200` 虽为盘中格式，但**证据系构造**（见 C-2），不能作为真实盘中写入证据；真实库中 11-23 无 daily 行、minute/five 行 ts 与声称时刻不符。**「首跑时间戳为盘中实时」这一声称无实库支撑。**

### C-6 三必答 + 交付物在位——⚠️ 部分成立

- **8 项交付物全部在位**：脚本×2、dryrun_evidence、单测、证据 JSON、交付件、台账 DE-166 回合；mtime 正序（派单 11-22 23:54 < 脚本 09:41 < 单测 09:44 < 证据 09:52 < 交付 09:53 < 复核单 10:15）。
- **数据口径声明**：未写生产库（md5 硬证据）成立；「仅写实时库」的**具体行数声称失实**（见 C-2）。
- **指标来源声明**：「factor_json 标 n_factors=0」**失实**（n_factors 在 note 列、值非恒 0、证据无此字段）。
- **未成交声明**：无信号/回测/成交，集成验证单，无反证，成立。

### C-7 R11 三机械校验——✅ 成立

| 校验 | 结果 | 证据 |
|---|---|---|
| ① mtime 正序 | ✅ | 派单 11-22 23:54 < 脚本 09:41 < 证据 09:52 < 交付 09:53 < 复核单 10:15 < 本报告（10:4x） |
| ② 首屏署名 | ✅ | 本报告首屏「产出会话：测试/质量（真独立会话，非 PM/架构/数据工程/开发自兼、非子代理）」 |
| ③ 证据可复跑 | ✅ | 单测命令、md5 复算、精确 SQL、结构比对、sanity 探针全部落 `data/dsqa071/`，命令见 §五 |

## 三、问题定性（据实）

| # | 问题 | 性质 | 归属建议 |
|---|---|---|---|
| 1 | 交付件 §五「单测 7 用例全 PASS」失实（实测 1 failed/6 passed） | **表述失实** | 开发/数据工程返工：修正交付件单测结论，并修复测试断言与代码语义错位（测试断言 n_factors 应在 note 列，或代码改回 factor_json 标法——二选一，由承接方与架构对齐口径后处置） |
| 2 | 首跑 daily 3 行未落库（11-23 全库零行） | **首跑写入未落库** | 数据工程返工：查明首跑写入未提交原因（脚本执行失败/写入被吞/未实际执行），重跑并留实库证据 |
| 3 | 首跑 five 9 行未见、minute ts 与声称不符 | **写入未落库/时刻不符** | 同上，逐层补齐实库证据 |
| 4 | 证据 JSON 系手工构造（结构与脚本生成逻辑系统性不符） | **证据失实** | 数据工程返工：以脚本实跑产物替换构造证据，禁止手工编造留痕 |
| 5 | 交付件 §六「factor_json 标 n_factors=0」失实 | **表述失实** | 随问题 1 一并更正（标记位置与取值口径） |

## 四、边界重申

- 本报告为**测试/质量独立复核**结论，**不构成守门人 admitted 裁定**、不判 gate（0/23）、不触 OOS、不升 admission。
- 本单未改任何代码/测试/交付件原文（R7）；复跑单测为只读复跑，未改测试代码「修绿」；唯一写库行为系测试用例 4 的固有写库（设计如此，已在 C-1 如实说明）。
- 定级 FAIL 的依据是**核心验收项（C-1/C-2）失实**，非流程未走完；返工后须重新走 R11 独立复核。

## 五、可复跑命令

```bash
# 1. 单测独立复跑（实测 1 failed / 6 passed，45.82s）
FT_TEST_DB=data/fusiontrader_slim.db C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe -m pytest tests/test_realtime_intraday_integration.py -v

# 2. 生产库 md5 复算（应为 4c3164482ca10697ed6edaf883afd650）
C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe -c "import hashlib;print(hashlib.md5(open('data/fusiontrader.db','rb').read()).hexdigest())"

# 3. 精确 SQL：daily 表 11-23 行数（应=0，全库仅 2026-11-20 共 2728 行）
#    见 data/dsqa071/qa_sql_check.json 的 daily_trade_date_dist / daily_1123_rows / daily_three_codes_rows

# 4. 证据结构比对（脚本生成逻辑 vs 证据 JSON，系统性不符）
C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe data/dsqa071/qa_sql_evidence.py

# 5. sanity 在线拦截独立探针（错序拦截、violations 与交付件声称逐字一致）
C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe data/dsqa071/qa_sanity_probe.py
```

## 六、取证清单（data/dsqa071/）

| 文件 | 说明 |
|---|---|
| `pytest_run.txt` | 单测独立复跑留档（1 failed / 6 passed，45.82s） |
| `rt_db_baseline.json` / `rt_db_compare.json` | 跑前/跑后实时库基线对比（量化测试用例 4 写库影响：five 行数零增量，md5 变化系 RealtimePoll 并发写入与用例 4 更新） |
| `prod_md5.json` | 生产库 md5 独立复算（与锚点一致） |
| `qa_sql_check.json` | 按 code+trade_date 精确 SQL 核查（daily 日期全分布/三票全格式/n_factors 列分布/minute 全量/five 分布） |
| `qa_evidence_structure.json` | 证据 JSON vs 脚本生成逻辑字段级比对（构造实锤） |
| `qa_sanity_probe.py` / `qa_sanity_probe.json` | C-5 sanity 拦截独立探针（纯内存零写库） |

## 七、结论

**FAIL。** DS-DE-138 的核心验收项经真独立会话独立复算不成立：单测「7 全 PASS」失实（1 failed，根因＝测试断言与代码 n_factors 标记位置语义错位）；盘中首跑写入未落库（daily 11-23 全库零行、five 首跑 9 行未见、minute 时刻不符）；首跑证据 JSON 系手工构造；§六 n_factors 声明失实。代码落地、零写生产库、sanity 拦截机制本身成立，但**核心验收项失实，不予放行**。建议按 §三 归属返工（数据工程重跑首跑并补实库证据、更正交付件失实表述、修复测试断言口径），返工后重新走 R11 独立复核。

---

*测试/质量（真独立会话）· 2026-11-23 · DS-QA-071（回合 QA-078）独立复核 DS-DE-138 实时数据全层接入与盘中首跑 · 总评 FAIL · 取证 data/dsqa071/*
