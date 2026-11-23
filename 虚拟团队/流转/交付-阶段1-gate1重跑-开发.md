# 交付 · 阶段1 gate1 因子准入重跑（开发）

> 日期：2026-11-06 03:00　角色：**开发工程师**
> 派单：`虚拟团队/流转/派单-阶段1-gate1重跑-开发.md`
> 预注册：`gate单-阶段1-gate1-预注册-守门人正式.md`（**PR-阶段1-gate1-001**，已签收登记）
> 标签：**【未经新样本外验证】**（R3 D-6；重跑报告 / 复核报告 / 复裁单三处均须挂）
> 状态：⛔ **本单未产出任何因子准入结论；gate1 仍未放行；gate2~gate6 不得推进**
> 角色边界：开发只交付「跑」的事实；不判 admitted、不做 Bonferroni 换算、不写复核报告 / gate 单 / 派单（R11）

---

## 一、人话版结论（先看这里）

**这次重跑执行了，但没跑出结果。原因不是程序算错、也不是因子不好，而是数据库里几乎所有股票都缺一个必需的价格修正值（复权因子）。系统按项目红线 R1 明确规定「缺这个值的价格不许拿来算」，所以在第一只股票就主动停下并报错退出。**

用一句话说：**考卷题目已经事先锁死封存了，但答题要用的原始数据不齐，卷子没法批。目前仍是 0 个因子可采信，gate1 没有放行。**

几个必须说清楚的点：

1. 我**没有补造数据、没有改程序、没有放宽任何标准、没有换 codes 让它"看起来能跑完"**。补齐复权因子必须从真实数据源重新装载，属于数据工程另立单；是否调整复权实现属于架构决策。两者都不在本单权限内，也不该在看到结果后顺手做。
2. 程序这一次是**正确拒绝**，不是故障：R1 禁止用填充/插值/倒推的价格做回测和因子计算，硬拒绝恰恰是红线在起作用。
3. 磁盘上那个 `data/factor_admission.csv` 是 **2026-11-04 的旧文件**（46 行单票时序结果），本轮**没有覆写**。⚠️ 它**不是本轮结果，任何角色不得拿它当 gate1 重跑结论使用**。
4. 重跑中断前，程序已经做了两件预期内的事：给结果表补上 2 个字段、把 46 行旧结果归档。**库现在没有「最新」结果行**——这是半执行状态，我未擅自恢复、未擅自补写，如实登记在 §六，请上游裁定。
5. 派单验收 3 / 4 要求的「23 行 CSV、逐因子指标、逐期有效 N」**本轮无法产出**，原因是上面的数据缺口，不是漏做。逐条对照见 §四。

---

## 二、三个必答字段（04-协议 §2）

- **数据口径声明**：**本轮未动任何数据清洗 / 填充 / 插值 / 倒推逻辑，未写入任何行情、成分股或标签数据。** 只读访问 `universe_snapshot` / `stock_daily` / `trade_calendar` / `stock_meta`。写入仅限 `factor_validation_results` 的 `is_latest` 归档（46 行 1→0）与 `init_schema → migrate_schema` 幂等补 2 列。复权口径未改动：`adjust.apply_hfq` 单点，由 `pipeline.load_hfq` 提供；`rule_version` 保持 `cs_mv_30e_200e_hs_v1` 唯一值。
- **指标来源声明**：**本轮未动任何指标计算代码，未修改阈值 / 判据 / 权重层。** 盘后与实时共用 `src/factors/` 同一套实现（R4/R5）。`src/factors/validation.py`、`cross_section.py`、`pipeline.py`、`admission.py`、`storage.py`、`src/selection/engine.py` 全部零改动；等权 1/N 冻结未动（预注册 §七）。本轮 IC / RankIC / ICIR / t 值**未产出任何新值**（截面因子数 = 0）。
- **未成交 / 未执行记录**：本单无回测、无交易信号、无下单，故**「无」**（R9/R10）。另按 R7 如实登记**因中断而未执行**的动作：① 单票诊断 46 行未落库；② 截面编排落库 23 行未执行；③ `data/factor_admission.csv` 未覆写；④ `factor_pool_scale` 第 53 条登记未执行。四项详见 §四验收 3/5 与 §六。

---

## 三、执行记录（派单原命令，实测输出原文）

### 3.1 实际命令与参数

```
$ python -m src.factors.admission --db data/fusiontrader.db --csv data/factor_admission.csv
```

| 项 | 实际值 |
|---|---|
| `--codes` | **未显式指定**；CLI 默认解析为最近一期（`2026-10-30`）`included=1` 按 code 升序前 2 只 → **`sh.600004`, `sh.600006`**（只读 SQL 实测） |
| `--cs-max-codes` | **空（None = 全量）**，未带该参数 |
| `--db` | `data/fusiontrader.db`（生产库，751,644,672 bytes） |
| `--csv` | `data/factor_admission.csv` |
| 期号参数 | **未传任何 `cs_reb_dates` / OOS 期号**（守门人封存段未被接触） |
| Python | `C:\Users\Administrator\.workbuddy\binaries\python\versions\3.13.12\python.exe` |
| 开始时间 | 2026-11-06T02:57:33.922640 |
| 退出码 | **1** |
| 实测耗时 | **3.42 s**（中断执行，非全量计算耗时；不可外推数据齐备后的耗时） |
| 峰值内存 | **126,440 KB ≈ 123.5 MiB**（Windows `GetProcessMemoryInfo.PeakWorkingSetSize` 采样） |

> 耗时 / 内存由只读观测包装脚本采集（启动上述 CLI 子进程并采样其进程资源），**未调用 `run_admission`、未传期号、未改变 CLI 行为**。本机无 `psutil`、无 `/usr/bin/time`，故用 ctypes 直采。

### 3.2 stdout（原文）

```
(empty)
```

### 3.3 stderr（原文，traceback 完整）

```
Traceback (most recent call last):
  File "<frozen runpy>", line 203, in _run_module_as_main
  File "<frozen runpy>", line 88, in _run_code
  File "D:\文档\WorkBuddy\FusionTrader\src\factors\admission.py", line 118, in <module>
    main()
    ~~~~^^
  File "D:\文档\WorkBuddy\FusionTrader\src\factors\admission.py", line 107, in main
    res = run_admission(codes, db_path=args.db, csv_path=args.csv,
                        cross_section=not args.no_cross_section,
                        cs_max_codes=args.cs_max_codes)
  File "D:\文档\WorkBuddy\FusionTrader\src\factors\admission.py", line 67, in run_admission
    res = pipeline.run(code, db_path=db_path)
  File "D:\文档\WorkBuddy\FusionTrader\src\factors\pipeline.py", line 44, in run
    hfq = load_hfq(code, db_path)
  File "D:\文档\WorkBuddy\FusionTrader\src\factors\pipeline.py", line 25, in load_hfq
    raise ValueError(f"adj_factor NULL for {code} (R1: reject)")
ValueError: adj_factor NULL for sh.600004 (R1: reject)
```

### 3.4 CSV 前后状态（证明未覆写）

```
CSV BEFORE: (47, '7ee19496f06671a657f93f3749a191de', '2026-11-04T13:01:23.434879')
CSV AFTER : (47, '7ee19496f06671a657f93f3749a191de', '2026-11-04T13:01:23.434879')
```

旧文件为 **46 条数据行 + 1 行表头**，`evaluation_method` 全部是单票时序长文案，**不含 `cross_section_periods` 列**（`csv.DictReader` 实测）。

### 3.5 副本 smoke（派单允许，仅诊断，不冒充正式结果，跑完已清理）

```
SMOKE CMD: python -m src.factors.admission --db <临时副本> --csv <临时csv> --codes sh.600000 sz.000001 --cs-max-codes 10
smoke copy: 0.7 s / 751644672 bytes
SMOKE exit=0 elapsed=12.4 s
admission ts: 2026-11-06T02:57:03.035262
csv: <临时csv> rows: 0
  diag sh.600000: factors=23 passed=0 sg002=pending_fundamental_data
  diag sz.000001: factors=23 passed=0 sg002=pending_fundamental_data
cross_section: {'factors': 0, 'admitted': 0, 'unverified': 0}
SMOKE 落库 is_latest=1 行数: 46
SMOKE 按方法: [('SINGLE_STOCK_TIMESERIES', 46)]
SMOKE factor_pool_scale 行数: 54
SMOKE CSV 行数(含表头): 1
smoke 副本已清理: True
```

> smoke 把 `--codes` 换成库内唯二有复权因子的两只票（`sh.600000`/`sz.000001`）以绕开单票阶段报错，**结论仍是 `cross_section.factors = 0`**。这排除了「只是 codes 选错」的解释，把根因锁定为全市场成分股缺复权因子。smoke 用了 `--cs-max-codes 10`，**不是正式结果**，正式结果仍以 §3.1 生产库全量命令为准。

### 3.6 代码零改动核验（派单禁止改阈值 / 判据 / 逻辑）

```
$ stat -c '%y  %n' src/factors/admission.py src/factors/cross_section.py \
      src/factors/pipeline.py src/factors/validation.py src/data/storage.py src/selection/engine.py
2026-11-05 17:53:04  src/factors/admission.py
2026-11-05 22:53:23  src/factors/cross_section.py
2026-11-05 17:50:37  src/factors/pipeline.py
2026-11-05 17:54:22  src/factors/validation.py
2026-11-05 17:48:26  src/data/storage.py
2026-11-05 15:53:29  src/selection/engine.py
```

6 个核心文件 mtime 全部停留在 2026-11-05（本轮交付文件为 2026-11-06），**本轮未编辑任何 `src/` 代码**。本轮唯一新建文件为 `虚拟团队/流转/交付-阶段1-gate1重跑-开发.md`；`data/factor_admission.csv` 未被覆写。

---

## 四、派单验收口径逐条对照

| # | 验收要求 | 实测结果 | 判定 |
|---|---|---|---|
| 1 | 前后各一次 22 表指纹 + diff；除 `factor_validation_results` 外其余 21 表行数+md5 完全一致；schema 仅补 2 列 | diff 仅 1 处 md5 变化；其余 21 表全一致；列 23→25，仅追加 2 列且未重建表 | ✅ **达成**（见 §4.1 / 附录 A） |
| 2 | 全量测试 ≥86 passed，附输出 | `86 passed, 117 warnings in 21.27s`，exit=0，`.pytest_tmp` 39M 跑完即清 | ✅ **达成**（见 §4.2） |
| 3 | `is_latest=1` 约 69 行；CSV 恰 23 行且只含 `CALIBRATED_CROSS_SECTIONAL` | `is_latest=1` = **0**；CSV 未覆写，仍是旧 47 行文件 | ❌ **未达成**，原因见 §4.3（数据阻断，非漏做） |
| 4 | 逐因子列出 ic/rankic/icir/t_value/cross_section_periods/min_period_n/passed/gates/per_period_n + 逐期逐因子有效 N 分布（头两期长窗口单列） | 截面因子数 = 0，无任何指标值可列 | ❌ **未达成**，逐因子「未产出」清单见 §4.4；头两期数据边界见 §4.5 |
| 5 | 写明 --codes 值、--cs-max-codes 是否为空、耗时/峰值内存、schema 前后差异、第 24 期跳过证据、factor_pool_scale 第 53 条内容 | 前 6 项已写明（§3.1 / §4.1 / §4.5）；第 53 条**实际未产生**，如实报「无新增」 | ⚠️ **按「缺一不可」口径未完全达成**：第 53 条无法产出，原因见 §4.6 |
| 6 | 三个必答字段齐 | §二齐 | ✅ **达成** |
| 7 | 挂「未经新样本外验证」标签 | 头注已挂，§七重申 | ✅ **达成** |
| 8 | 声明 CSV passed 仅初筛 + Bonferroni 由守门人复裁；G5/G6 未实现、G7 恒 True；不写「六硬门槛全过」 | §七逐条声明 | ✅ **达成** |

### 4.1 验收 1：指纹与 schema

```
$ diff ft_gate1_before.json ft_gate1_after.json
39c39
<     "md5": "299c966b30ea7e063d14f6e897e90744",
---
>     "md5": "eb61deb300c298a804dad7083a3d423b",

表数 before/after: 22 22
发生变化的表: ['factor_validation_results']
未变化的表数: 21
  factor_validation_results: rows 1196 -> 1196
其余 21 表行数+md5 完全一致: True
```

- 两份指纹完整 JSON 原文 + diff 见**附录 A**。生产库指纹单次耗时 32.1 s。
- **与派单表述的偏差（如实登记）**：派单写「除 `factor_validation_results` **行数**变化外」，本轮该表**行数未变（1196→1196）**，变化的是 md5，来自两件事：① `archive_all_latest` 把 46 行 `is_latest` 由 1 置 0；② 补 2 列后每行 repr 改变。原因：CLI 在任何 INSERT 之前就中断了。**其余 21 表逐表行数 + md5 确实完全一致**，验收实质要求满足。
- **schema 前后差异**：before 23 列（末尾 `n_samples`）→ after 25 列（末尾追加 `cross_section_periods`, `min_period_n`），前 23 列顺序与类型不变；`passed` 列 `notnull=0`（before 只读核实），故 `migrate_schema` 走 `ALTER TABLE` 幂等补列、**未触发表重建**（`storage.py` L257–286 的重建分支仅在 `passed NOT NULL` 时进入）。符合预注册 §十一 #1 与派单「不重建表」。

### 4.2 验收 2：全量测试（只跑 1 次，遵守磁盘纪律）

```
$ FT_TEST_DB=data/fusiontrader_slim.db bash scripts/run_tests.sh -q
exit=0
86 passed, 117 warnings in 21.27s
[n5] temp dir size before cleanup: 39M
[n5] cleaned .pytest_tmp
=== .pytest_tmp 是否清理 === cleaned (不存在)
=== 精简库体积 === 2375680 bytes (2.27 MB)
```

### 4.3 验收 3：落库与导出（未达成，原因可复现）

```
$ sqlite3 (mode=ro)
factor_validation_results 列数: 25
末尾两列: ['cross_section_periods', 'min_period_n']
总行数: 1196
is_latest=1 行数: 0
CALIBRATED_CROSS_SECTIONAL 行数: 0
factor_pool_scale 行数 / max(id): (52, 52)
末期 2026-10-30 之后交易日: 0
规则版本: [('cs_mv_30e_200e_hs_v1',)]
CSV: 行数(含表头)=47 md5=7ee19496f06671a657f93f3749a191de mtime=2026-11-04T13:01:23.434879
生产库: size=751644672 bytes mtime=2026-11-06T02:57:37.066223
```

预期 69 行 = 46 单票诊断 + 23 截面，实际 0 行：**CLI 在 `pipeline.run` 第一只 codes 的 `load_hfq` 处抛错退出，46 行归档已发生、46 行新单票与 23 行截面均未插入**。CSV 因 `write_csv` 位于 `run_admission` 末行而未执行，仍是旧文件。

### 4.4 验收 4：逐因子清单（全部「未产出」，不得填数）

预注册锁定的 23 个内置因子，本轮 `ic / rankic / icir / t_value / cross_section_periods / min_period_n / passed / gates / per_period_n` **全部无值**（`run_cross_sectional` 返回 `factors=0`，`_persist` 未执行）：

| # | 因子 | ic | rankic | icir | t_value | cross_section_periods | min_period_n | passed | gates | per_period_n |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | amount_ma5 | 未产出 | 未产出 | 未产出 | 未产出 | 未产出 | 未产出 | 未产出 | 未产出 | 未产出 |
| 2 | amount_ratio | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 |
| 3 | boll_lower | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 |
| 4 | boll_mid | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 |
| 5 | boll_pctb | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 |
| 6 | boll_upper | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 |
| 7 | boll_width | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 |
| 8 | dollar_volume_proxy | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 |
| 9 | flow_proxy | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 |
| 10 | limit_streak | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 |
| 11 | limit_up_flag | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 |
| 12 | ma_5 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 |
| 13 | ma_10 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 |
| 14 | ma_20 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 |
| 15 | ma_60 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 |
| 16 | ma_bias_20 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 |
| 17 | macd_dea | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 |
| 18 | macd_dif | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 |
| 19 | macd_hist | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 |
| 20 | rsi_14 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 |
| 21 | turnover_anomaly | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 |
| 22 | vol_ma5 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 |
| 23 | vol_ratio | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 | 同上 |

> **逐期、逐因子实际有效 N：本轮无有效 N 可披露。** 下表是 `included` 成分股只数与交易日数，**不是有效 N**，按预注册 §3.3 失效条件 4 明确标注「不得冒充有效 N」。

### 4.5 验收 5 补充：逐期明细 / 第 24 期自然跳过 / 头两期长窗口

```
期号 | 调仓日     | included 只数 | 该期之后交易日 | 该期累计交易日 | 有 adj_factor 的 included 票
 1 | 2024-11-29 |  2658 | 463 |  20 | 0
 2 | 2024-12-31 |  2566 | 441 |  42 | 0
 3 | 2025-01-27 |  2557 | 423 |  60 | 0
 4 | 2025-02-28 |  2686 | 405 |  78 | 0
 5 | 2025-03-31 |  2676 | 384 |  99 | 0
 6 | 2025-04-30 |  2658 | 363 | 120 | 0
 7 | 2025-05-30 |  2747 | 344 | 139 | 0
 8 | 2025-06-30 |  2861 | 324 | 159 | 0
 9 | 2025-07-31 |  2898 | 301 | 182 | 0
10 | 2025-08-29 |  2918 | 280 | 203 | 0
11 | 2025-09-30 |  2892 | 258 | 225 | 0
12 | 2025-10-31 |  2945 | 241 | 242 | 0
13 | 2025-11-28 |  3004 | 221 | 262 | 0
14 | 2025-12-31 |  2950 | 198 | 285 | 0
15 | 2026-01-30 |  2990 | 178 | 305 | 0
16 | 2026-02-27 |  3025 | 164 | 319 | 0
17 | 2026-03-31 |  2924 | 142 | 341 | 0
18 | 2026-04-30 |  2952 | 121 | 362 | 0
19 | 2026-05-29 |  2863 | 103 | 380 | 0
20 | 2026-06-30 |  2681 |  82 | 401 | 0
21 | 2026-07-31 |  2706 |  59 | 424 | 0
22 | 2026-08-31 |  2855 |  38 | 445 | 0
23 | 2026-09-30 |  2878 |  17 | 466 | 0
24 | 2026-10-30 |  2735 |   0 | 483 | 0
```

**第 24 期被自然跳过的证据（两组独立、不受复权缺口干扰）：**

1. 只读 SQL：`SELECT COUNT(DISTINCT trade_date) FROM stock_daily WHERE trade_date > '2026-10-30'` → **0**（上表第 24 行实测）。
2. 代码分支原文（`src/factors/cross_section.py` L61–63，本轮未改）：
   ```
   future = hfq[hfq["trade_date"] > reb]
   if len(future) < HORIZON:      # HORIZON = 5
       continue
   ```
   第 24 期 `future` 长度 0 < 5，故每只票都被 `continue`，`build_period_frame` 返回空，该期不进入 `collect_periods` 的因子序列。

> ⚠️ **证据严谨性说明（R7）**：我也跑了 `build_period_frame('2026-10-30', ...) → 因子数 0`，但在当前复权因子缺失的数据状态下，这个 0 **同时**可能由 `load_hfq` 拒读造成，**不能单独作为末期跳过的证据**。故以上述 SQL + 代码分支为准。本轮未补造任何数据凑期数（R1）。

**头两期长窗口因子（单列，按派单要求）：** 只读 SQL 实测第 1/2 期累计交易日 **20 / 42**；`src/factors/technical.py::ma_system(df, windows=(5, 10, 20, 60))` 决定 `ma_60` 需 60 个交易日。据此可确定 `ma_60`（窗口 60）在头两期必然全 NaN → 这两期对 `ma_60` 不构成有效截面期；其余长窗口因子是否有同类缺值，须待数据齐备后按实际非 NaN 期数逐因子核验，本轮不作推断。该结论是**数据边界 + 代码窗口的确定性推断**，不是本轮截面实测值（本轮无截面结果）；预注册 §3.3 已要求「有效截面期按实际非 NaN 期数计，不得拿 23 期或成分股数凑数」。

### 4.6 验收 5 补充：factor_pool_scale 第 53 条

```
factor_pool_scale 行数 / max(id): (52, 52)
```

**实际没有产生第 53 条登记**，内容为空。原因：该 INSERT 位于 `pipeline.run` 末尾（`src/factors/pipeline.py` L79–82），CLI 在 L44 的 `load_hfq` 已抛错，未执行到该行。最后一仍是 id=52（2026-11-04T13:01:23.420761，caveat 仍为「IC method not calibrated: single-stock time-series correlation… Pending universe expansion.」）。

> 按预注册 §十一 #6，第 53 条的 caveat「应更新为本次截面重跑的口径说明」。**本单未做、也不能做**：派单明确禁止改 `src/factors/pipeline.py`，caveat 文案在该文件里硬编码。如实登记为待办，请上游另立单。

---

## 五、数据阻断根因（只读证据链，未改任何代码 / 数据）

| # | 证据 | 实测输出 |
|---|---|---|
| 1 | 生产库 `stock_daily` 复权因子覆盖 | 2,490,328 行中 **2,489,362 行 `adj_factor IS NULL`**，仅 **966 行非 NULL**（= 2 只票 × 483 行） |
| 2 | 有复权因子的票 | `['sh.600000', 'sz.000001']`，两者在 `universe_snapshot.included=1` 中出现期数均为 **0**（`mv_out_of_band`） |
| 3 | 成分股覆盖 | `included=1` 全期 distinct **3,992** 只；有复权因子的仅 2 只；**逐期 24 期「有 adj_factor 的 included 票」全部为 0**（§4.5 表末列） |
| 4 | R1 硬拒绝 | `pipeline.load_hfq` L24–25：`if df["adj_factor"].isna().any(): raise ValueError("adj_factor NULL for ... (R1: reject)")` |
| 5 | 单票 / 截面两级验证 | 只读探针：`sh.600004 load_hfq REJECT -> ValueError adj_factor NULL ...`；`build_period_frame(2026-09-30, 5只) → 因子数 0`；`collect_periods(max_codes=10) → 因子数 0` |
| 6 | 副本 smoke 排除 codes 因素 | 换成唯二有复权因子的 2 只票后，CLI exit=0 但 `cross_section: {'factors': 0}`，CSV 0 行（§3.5） |

**定性**：这是 **universe 扩样后全市场行情未装载复权因子**的数据缺口，不是 gate1 判据缺陷、不是代码回归、不是因子表现差。R1 禁止填充/插值/倒推，因此**不能靠补值让程序跑完**；派单同时禁止改 `pipeline.py` / `cross_section.py` 等代码，因此也**不能绕过复权单点**。两者叠加 → 本轮必然无结果。

---

## 六、库状态与偏差登记（请上游裁定，开发不擅自处置）

1. **半执行状态**：`factor_validation_results` 现有 1,196 行，`is_latest=1` 为 **0 行**；旧 46 行结果已被归档为 `is_latest=0`（数据本身未删除、未篡改）。schema 已补 2 列（预期内）。生产库 mtime 由 `2026-11-04 20:35:32` → `2026-11-06 02:57:37`，size 不变（751,644,672 bytes）。**我未恢复归档、未补写任何结果行**——恢复或重跑属上游裁定，擅自做会掩盖执行痕迹（R7）。
2. **旧 CSV 风险**：`data/factor_admission.csv` 仍是 2026-11-04 的 46 行单票时序文件，不含本轮结果。未删除、未改名（派单未授权删除）。**建议测试/质量在复核中显式确认其非本轮产物**，避免下游误取。
3. **派单内部口径冲突（如实指出，不擅自"修好"）**：
   - 派单验收 1 要求「除 `factor_validation_results` 外其余 21 表行数 + md5 完全一致」，但验收 5 / 预注册 §十一 #6 要求「`factor_pool_scale` 新增第 53 条登记」。
   - 副本 smoke 证明：只要 CLI 正常走完 `pipeline.run`，`factor_pool_scale` 会**新增 2 条**（2 个 codes 各 1 条，52→54），且 caveat 仍是旧文案（代码硬编码，本单禁止修改）。即「正常跑完」与「其余 21 表完全一致」**不可能同时成立**；且预期「第 53 条」实际会是第 53、54 两条。
   - 本轮因中断，恰好两条都没写，使验收 1 的「21 表一致」成立——但这是中断的副产品，**不应被记为达标功绩**。请测试/质量 / 守门人在复跑前明确口径（是否把 `factor_pool_scale` 列入允许变更表、caveat 文案是否另立单更新、登记条数按 1 还是按 codes 数）。
4. **验收 3/4 未达成**：原因见 §五，非漏做、非跳过步骤。本轮**没有**删因子、没有改阈值、没有取 IC 绝对值、没有补跑期号、没有接触 OOS（预注册 §五 / 派单 ★R2/R3 未触碰）。
5. **权重层**：冻结等权 1/N 未动；`caveat_A` 字段未删（预注册 §7.4）。

---

## 七、声明与边界（R2 / R3 / R11）

- **【未经新样本外验证】** 本轮结论（若有）仅基于样本内 23 期 + 拟由守门人执行的多重检验校正；OOS 段（2026-11-06 之后新期）由守门人封存，**开发未接触、未传入、使用次数仍为 0**。
- **CSV 的 `passed` 仅为代码初筛，最终 admitted 由守门人复裁侧按 Bonferroni 判定**（家族 α = 0.05/23 ≈ 0.00217，`p = 2 * scipy.stats.t.sf(abs(t), df=n-1)`）。开发**未**自行判定 admitted、**未**做 Bonferroni 换算、**未**给任何因子「通过 / 不通过」结论。
- **不得写成「六硬门槛全部通过」**：截面路径实际只判 5 项门（G1 IC/RankIC 正向 ≥0.03、G2 ICIR>0.5、G3 |t|≥2.0、G6 有效期数 ≥2、G7 共线性恒 True 空门）；**G5 换手率 / G6 IC 衰减截面路径未实现**（落库 NULL）、**单调性未输出**、**G7 因 `existing_factors=None` 恒 True 未实际生效**。阶段的准出表述只能是「在已实现的 5 项门 + Bonferroni 校正下的准入结论」，补齐 G5/G6/G7 属另立开发单并计入试验次数（预注册 §6.2）。本轮连这 5 项门都**未产生任何判定值**。
- **未跳 gate**：gate1 未放行，gate2~gate6 不得推进。
- **角色归属**：本文件为 `交付-*.md`；未产出 `复核报告-*.md` / `gate单-*.md` / `派单-*.md`。测试/质量独立复核 → 守门人 Bonferroni 复裁的链路保持不变。

---

## 八、给上游的裁定建议（开发不越权，仅陈述选项）

1. **数据侧（首选）**：另立数据工程单，从真实数据源装载全市场 `stock_daily.adj_factor`（或等价复权基准），走 as-of 校验与 R1 合规检查；完成后由守门人重新发重跑派单。**不得用填充 / 插值 / 倒推凑值。**
2. **架构侧（备选）**：若决定改用不依赖 `stock_daily.adj_factor` 的复权实现，须走架构口径决策 + 用户拍板 + 重新预注册 / 迭代计数（R4/R5），不能在本单顺手改。
3. **口径侧**：明确 `factor_pool_scale` 是否计入「允许变更表」、第 53 条 caveat 文案是否另立单、半执行状态如何处置（恢复归档 / 直接重跑）。
4. **本轮台账建议**：本次执行**未产出任何因子统计值**（截面因子数 0，无 ic / t_value / 有效期数）。此情形是否满足预注册 §八「重跑 = 1 次检验族 / 23 检验」的记账前提，**由守门人在复裁时裁定，开发不代记、不代定性**。

---

## 附录 A · 两份指纹 JSON 原文与 diff

### A.1 before（`python scripts/db_fingerprint.py data/fusiontrader.db`，耗时 32.1 s）

```json
{
  "backtest_results": {
    "md5": "82c479e5c7414aa602f2e36084df63f5",
    "rows": 9
  },
  "backtest_trades": {
    "md5": "803a29fe64b8a9a93abf4b824e943b5d",
    "rows": 58
  },
  "backtest_unfilled": {
    "md5": "d41d8cd98f00b204e9800998ecf8427e",
    "rows": 0
  },
  "custom_factor_registry": {
    "md5": "d41d8cd98f00b204e9800998ecf8427e",
    "rows": 0
  },
  "daily_market_cap": {
    "md5": "c6125eac04f9c768af105786dad7ddbf",
    "rows": 2478289
  },
  "data_source_registry": {
    "md5": "9475ba35ccafe2f780b322890e368b1d",
    "rows": 8
  },
  "dirty_data_ledger": {
    "md5": "5f7fd5e0d3dd399399f1a07ac0026405",
    "rows": 340
  },
  "etl_state": {
    "md5": "60b29a56e4b0093831467d8522010916",
    "rows": 5
  },
  "factor_pool_scale": {
    "md5": "73528d7af13b9f84d29c10a2ee1f8d4d",
    "rows": 52
  },
  "factor_validation_results": {
    "md5": "299c966b30ea7e063d14f6e897e90744",
    "rows": 1196
  },
  "position_snapshot": {
    "md5": "4a8c655b5077ad1e7718645537306894",
    "rows": 1
  },
  "quality_ledger": {
    "md5": "d41d8cd98f00b204e9800998ecf8427e",
    "rows": 0
  },
  "selection_results": {
    "md5": "1f292ad40f508bb82bc4a3e00b6d9a6f",
    "rows": 16
  },
  "share_capital": {
    "md5": "6306a4aa7eb58091d690bbaaf68979e5",
    "rows": 197841
  },
  "signals": {
    "md5": "d6e5128739c5946095ddafd63c6b2527",
    "rows": 14
  },
  "stock_daily": {
    "md5": "6b2def7220cb5eca460c1f8433fa3174",
    "rows": 2490328
  },
  "stock_meta": {
    "md5": "150294b85e1e3904cfb0239f2fe5f05f",
    "rows": 5563
  },
  "stock_st_history": {
    "md5": "907817725bfddc58f4176494374e1296",
    "rows": 2496693
  },
  "trade_abandoned": {
    "md5": "d41d8cd98f00b204e9800998ecf8427e",
    "rows": 0
  },
  "trade_calendar": {
    "md5": "c88009d0bfbe02259a0d4f0e8d523962",
    "rows": 686
  },
  "trade_log": {
    "md5": "35981263463a73a95647f86e0687f958",
    "rows": 18
  },
  "universe_snapshot": {
    "md5": "3dc30c36171e36b57ab2ca332285af67",
    "rows": 133512
  }
}
```

### A.2 after（同命令）

```json
{
  "backtest_results": {
    "md5": "82c479e5c7414aa602f2e36084df63f5",
    "rows": 9
  },
  "backtest_trades": {
    "md5": "803a29fe64b8a9a93abf4b824e943b5d",
    "rows": 58
  },
  "backtest_unfilled": {
    "md5": "d41d8cd98f00b204e9800998ecf8427e",
    "rows": 0
  },
  "custom_factor_registry": {
    "md5": "d41d8cd98f00b204e9800998ecf8427e",
    "rows": 0
  },
  "daily_market_cap": {
    "md5": "c6125eac04f9c768af105786dad7ddbf",
    "rows": 2478289
  },
  "data_source_registry": {
    "md5": "9475ba35ccafe2f780b322890e368b1d",
    "rows": 8
  },
  "dirty_data_ledger": {
    "md5": "5f7fd5e0d3dd399399f1a07ac0026405",
    "rows": 340
  },
  "etl_state": {
    "md5": "60b29a56e4b0093831467d8522010916",
    "rows": 5
  },
  "factor_pool_scale": {
    "md5": "73528d7af13b9f84d29c10a2ee1f8d4d",
    "rows": 52
  },
  "factor_validation_results": {
    "md5": "eb61deb300c298a804dad7083a3d423b",
    "rows": 1196
  },
  "position_snapshot": {
    "md5": "4a8c655b5077ad1e7718645537306894",
    "rows": 1
  },
  "quality_ledger": {
    "md5": "d41d8cd98f00b204e9800998ecf8427e",
    "rows": 0
  },
  "selection_results": {
    "md5": "1f292ad40f508bb82bc4a3e00b6d9a6f",
    "rows": 16
  },
  "share_capital": {
    "md5": "6306a4aa7eb58091d690bbaaf68979e5",
    "rows": 197841
  },
  "signals": {
    "md5": "d6e5128739c5946095ddafd63c6b2527",
    "rows": 14
  },
  "stock_daily": {
    "md5": "6b2def7220cb5eca460c1f8433fa3174",
    "rows": 2490328
  },
  "stock_meta": {
    "md5": "150294b85e1e3904cfb0239f2fe5f05f",
    "rows": 5563
  },
  "stock_st_history": {
    "md5": "907817725bfddc58f4176494374e1296",
    "rows": 2496693
  },
  "trade_abandoned": {
    "md5": "d41d8cd98f00b204e9800998ecf8427e",
    "rows": 0
  },
  "trade_calendar": {
    "md5": "c88009d0bfbe02259a0d4f0e8d523962",
    "rows": 686
  },
  "trade_log": {
    "md5": "35981263463a73a95647f86e0687f958",
    "rows": 18
  },
  "universe_snapshot": {
    "md5": "3dc30c36171e36b57ab2ca332285af67",
    "rows": 133512
  }
}
```

> 以上为 `db_fingerprint.py` 原始输出逐字（`indent=2, sort_keys=True`）；两份 JSON 文件另存于 `C:/Users/Administrator/AppData/Local/Temp/ft_gate1_before.json` 与 `ft_gate1_after.json`，可直接 `diff` 复现。

### A.3 diff（`diff before after` 原文）

```
39c39
<     "md5": "299c966b30ea7e063d14f6e897e90744",
---
>     "md5": "eb61deb300c298a804dad7083a3d423b",
```

---

## 附录 B · 复现命令（只读，供测试/质量独立核验）

```bash
# 1) 复权因子覆盖（只读）
python -c "
import sqlite3
c=sqlite3.connect('file:data/fusiontrader.db?mode=ro',uri=True)
print(c.execute('SELECT COUNT(*),SUM(adj_factor IS NULL),SUM(adj_factor IS NOT NULL) FROM stock_daily').fetchone())
print(c.execute('SELECT DISTINCT code FROM stock_daily WHERE adj_factor IS NOT NULL').fetchall())
print(c.execute(\"SELECT COUNT(DISTINCT u.code) FROM universe_snapshot u WHERE u.included=1\").fetchone())
"

# 2) 末期之后交易日 = 0（只读）
python -c "
import sqlite3
c=sqlite3.connect('file:data/fusiontrader.db?mode=ro',uri=True)
print(c.execute(\"SELECT COUNT(DISTINCT trade_date) FROM stock_daily WHERE trade_date>'2026-10-30'\").fetchone())
"

# 3) 落库状态（只读）
python -c "
import sqlite3
c=sqlite3.connect('file:data/fusiontrader.db?mode=ro',uri=True)
print(len(c.execute('PRAGMA table_info(factor_validation_results)').fetchall()))
print(c.execute('SELECT COUNT(*) FROM factor_validation_results WHERE is_latest=1').fetchone())
print(c.execute(\"SELECT COUNT(*) FROM factor_validation_results WHERE evaluation_method='CALIBRATED_CROSS_SECTIONAL'\").fetchone())
print(c.execute('SELECT COUNT(*),MAX(id) FROM factor_pool_scale').fetchone())
"

# 4) 指纹与全量测试
python scripts/db_fingerprint.py data/fusiontrader.db
FT_TEST_DB=data/fusiontrader_slim.db bash scripts/run_tests.sh -q
```

---

> 本交付**不构成 gate1 放行**。gate1 状态仍为「未放行」，详见 `gate单-阶段1-正式准入.md`。
