# 派单 · 阶段 1 B-3 返修 + gate1 截面编排 + N-5 方案 B（开发）

> 派单人：**项目经理（兼产品 · 兼架构）**　日期：2026-11-05 17:25
> 派单对象：**开发**
> 依据：`粗评-阶段1-B2与N5-PM.md`（PM 独立核验）、`交付-阶段1-B2-开发.md`、`交付-阶段1-N5方案A-测试质量开发.md` §三/§四
> 性质：B-2 部分返修 + gate1 重跑的最后一块拼图（截面编排）+ N-5 根治。**本单完成并经测试/质量独立复核前，守门人不得重跑 gate1。**

---

## 一、背景（人话）

上一单 B-2 把「三模块读 universe 数据」接上了，但我独立核验发现三件事没做完：① ST 股 ±5% 涨跌停的分支写了却没接线（永远走不到）；② 该有的单测没写；③ gate1 需要的「截面 IC」函数写好了但没人调用——现在跑的仍是「每只票自己算自己」，标签却挂着「截面方法」，这样重跑 gate1 结果无效。另外测试每次要在 D 盘留下 11.2G 且不释放，精简 fixture 库（方案 B）必须马上做。

---

## 二、任务清单（6 项）

### 任务 1 · P1-1 接线（修复死代码，B-3-1）
`src/backtest/engine.py`：`_limit_pct(code, is_st=False)` 已有 ST ±5% 分支，但两处调用点 `:204`（卖出）/ `:253`（买入）只传 `code`。改为传入该票当期的 ST 状态：
- ST 状态来源必须为 **as-of 数据**（`stock_st_history` 按 exec_date 判定），**禁止**用当前快照（R2 前视）。
- 建议在回测初始化时一次性载入 ST 历史索引，运行期 O(log n) 查询；无 ST 历史的票（覆盖缺口）按普通票处理并记 `dirty_data_ledger`。
- 验收：调用点 grep 含 `is_st` 实参；构造「ST 股 ±5%」与「普通股 ±10%」两条单测（mock 数据即可，不依赖生产库）。

### 任务 2 · 截面 IC 编排层（gate1 阻断项，B-3-2，本单核心）
现状：`validate_factor_cross_sectional`（`validation.py:263`）零调用；实际准入走 `admission.run_admission → pipeline.run(code) → validate_factor`（逐票时序 IC），`validate_factor` L204-207 因 `EVALUATION_METHOD == CALIBRATED_CROSS_SECTIONAL` 恒成立而直接给布尔 `passed`——**单票时序结果挂截面标签**。
改法：
- 新增截面编排：按 `universe_snapshot` 各 `rebalance_date` 期，取该期 `included=1` 成分；对每个因子在每个 reb 期构造「横截面因子值 vs 未来 5 日收益」（**未来收益须用各票 as-of 复权价经 `apply_hfq` 单点，且窗口落在 reb 之后**，禁止任何前视）；逐期调用 `cross_sectional_ic_one_period`（N<30 自动剔除），聚合走 `validate_factor_cross_sectional`。
- 因子值的横截面构造：同一 reb 期，各票用**截至该日的同一套因子定义**计算因子值（复用现有单票因子函数，仅截断到 reb 日，禁止用到 reb 之后的数据）。
- 准入落库：`factor_validation_results` 的截面结果须带 `evaluation_method=CALIBRATED_CROSS_SECTIONAL` **且**新增可区分字段（如 `cross_section_periods`、`min_period_n`），使「逐票时序」与「截面」结果可区分（R4/R5：不允许两种口径混在同一个 `passed` 字段无差别落库）。
- `validate_factor`（单票）与截面编排的关系：单票路径保留（测试/诊断用），但其结果**不得**进入 gate1 准入判断；或给 `validate_factor` 的 `passed` 强制 `None`（pending）+ 注释「单票时序不作为准入依据」。二选一，交付说明选哪个。
- 验收：grep `validate_factor_cross_sectional` 在 src/ 至少 1 处真实调用；单测覆盖「24 期截面、N≥30 聚合、N<30 剔除」三路径（mock 数据）。

### 任务 3 · N-6 逐期 ST 覆盖度断言（B-3-3）
`src/data/universe_etl.py::stage_snapshot`：派单 v2 要求「对每个 reb，检查『有成交且已上市未退市』的票是否都有 as-of ST 记录；缺口超阈值告警/失败」。现缺失。实现建议：快照生成后统计各期 `st_unknown` 计数，>0 记 `etl_progress` 告警；可在 `quality_stats` 加 `st_unknown_total` 字段。
- 验收：构造一条无 ST 历史的票（mock），断言被标 `st_unknown` 剔除且告警触发。

### 任务 4 · docstring 更正（B-3-4）
`universe_etl.py:370`：落 `stock_st_history` 的 docstring 仍写「无历史则快照回退当前 ST 快照并标注」，与实现（`st_unknown` 剔除）不符。改为准确描述。

### 任务 5 · N-5 方案 B（精简 fixture 库，P0 升级）
依据 `交付-阶段1-N5方案A-测试质量开发.md` §三 清单：
1. 新增脚本从生产库抽取精简库：2 只测试票（sh.600000 / sz.000001）行情区间 + `stock_meta` / `factor_validation_results`（最小集）/ `factor_pool_scale` / `trade_calendar` / `universe_snapshot`（至少最近一期）等用例真正需要的表与行集，目标 <10 MB。
2. `tests/test_s2_factors.py:21`、`test_s3_selection.py:20`、`test_s4_backtest.py:25` 的 `SOURCE_DB` 改为读环境变量 `FT_TEST_DB`（默认仍生产库路径，保持向后兼容）；`FT_TEST_DB` 指向精简库时全量测试通过。
3. **保留**「读真实数据、写只落副本」零污染设计（R11 依赖）；22 表 before/after diff 为空。
4. 注意 O-2：方案 B 落地后并发冲突代价可忽略，但本轮仍建议串行。
- 验收：`FT_TEST_DB=data/fusiontrader_test.db bash scripts/run_tests.sh` 68 passed；精简库 <10 MB；生产库 22 表零污染。

### 任务 6 · 自测与交付
- 自测标准命令：`bash scripts/run_tests.sh`（全量 + 自动清理）。精简库就绪后改用任务 5 验收命令。
- 交付 `交付-阶段1-B3返修与gate1截面编排-开发.md`：6 项任务的 grep 证据 + 关键 SQL/单测输出。
- **禁止项**：不得改 `rule_version`；不得重跑 gate1；不得引入任何当前快照回退；不得删减测试覆盖。

## 三、复核与放行（交付后）
1. **测试/质量独立复核**：B-3 三项 + 截面编排真实性（确认 `validate_factor_cross_sectional` 真实进入准入路径、N 门禁生效）+ 方案 B（FT_TEST_DB 切换通过）+ 4 条 SQL 证据（`rule_version` 唯一值、库计数、逐期 included、逐期 ST as-of 覆盖度）+ O-1 复查（D 盘空间是否回落）。
2. 复核通过 → PM 确认 → **守门人重跑 gate1**（截面 IC，单期 N ≥ 30，预注册见 `gate单-阶段1-gate1-预注册.md`；重跑前守门人须先落因子级预注册）。
