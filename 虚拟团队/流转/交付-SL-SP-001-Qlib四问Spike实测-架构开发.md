# 交付 · SL-SP-001 · Qlib 四问 Spike 实测（架构 · 开发）

> **承接角色**：架构（执行）+ 开发（独立复核与补强） | **派单角色**：策略线守门人
> **派单**：`派单-SL-SP-001-Qlib四问Spike实测-架构开发.md`（2026-11-13 20:1x）
> **交付时间**：2026-11-13 21:2x（晚于派单，R11 时序成立）
> **性质**：Spike 实测，只读、隔离环境，**未改 `src/`、未改 `data/*.db`**，不计入 R6

---

## 〇、首屏结论

**Qlib 可用作执行通道，但两件事必须自己补：过拟合防护（R3）与 A 股交易规则适配（ST±5%、动态成分池）。**

| 问 | 结论 | 一句话 |
|---|---|---|
| 环境 | **PASS** | Python 3.11.9 + pyqlib 0.9.7，独立 venv，不污染项目 3.14 解释器 |
| 数据导出 | **PASS（含 1 处修复）** | 三表 → Qlib bin，5,498 票 / 4,089 交易日 / 597MB；漏 `change` 字段已补 |
| Alpha158 跑通 | **PASS** | 官方 LightGBM workflow 跑通（含回测），IC=0.0211 / Rank IC=0.0240 |
| **Q1** 基本面/另类字段 | **PASS（否）** | 158 个表达式只引用 6 个量价字段，无 PB/PE/ROE/新闻/情绪 |
| **Q2** PBO/CPCV/PurgedKFold/DSR | **FAIL（全无）** | 12 个关键词 0 命中；连 KFold/TimeSeriesSplit 都没有 |
| **Q3** ST±5% 能否映射 | **PARTIAL（运行期实证）** | 标量抓不到（+4.987% 未拦截）；tuple 表达式 + 预计算列可拦 |
| **Q4** 退市票/成分池/市值 | **PASS（有缺口）** | 三者可写入；64 只退市票无行情、274 票无市值 |

---

## 一、验收对照

| # | 验收项 | 结果 | 证据 |
|---|---|---|---|
| 1 | 四问逐项 PASS/FAIL + 证据命令/输出 | 达成 | `spike_report.md` §4；`spike_summary.json` |
| 2 | 证据可复现 | 达成 | `collect_evidence.sh` 一条命令重跑四问 → `evidence/` 14 份原始输出（00~11 + 07a/07b 拆两份） |
| 3 | 零改动 | 达成 | `find src -newermt 20:28` 无输出；库 20:02、3,675,115,520 字节不变 |
| 4 | 一轮内完成 | 达成 | 20:28–21:2x（含复跑与复核） |

---

## 二、本轮最重要的一条发现（开发复核新增）

**导出漏一个 `change` 字段，就能让回测收益虚高约 10 个百分点。**

| 指标 | 补字段前 | 补字段后 | 差异 |
|---|---|---|---|
| IC / ICIR | 0.021136 / 0.189157 | 0.021136 / 0.189157 | 0（信号未变） |
| 超额年化（含成本） | 17.59% | **7.03%** | −10.56pp |
| 超额 IR（含成本） | 0.433 | **0.177** | −0.256 |

机制：Qlib 的 float 型 `limit_threshold` 依赖 `$change`；缺字段时 `$change` 全 NaN，`NaN >= 0.095` 恒为 `False`，涨跌停约束**静默失效**，回测里"涨停买入 / 跌停卖出"全部成交。补字段后约束生效（33 买 / 10 卖命中），收益回落到现实水平。

> 教训：**回测通道跑通 ≠ 回测可信**。Qlib 不会因缺字段报错，只会静默降级，必须用"字段完整性 + 约束生效性"两项自检。

---

## 三、四问要点

1. **Q1**：`Alpha158DL.get_feature_config()` 共 158 条表达式，字段集 = {open, high, low, close, volume, vwap}，`fundamental_or_alt_hits = []`。需要基本面因子只能自建字段。
2. **Q2**：`grep -rIn --include=*.py -iw` 12 个关键词全部 0 命中。`DatasetH` 只有静态 `segments`（train/valid/test），**无任何交叉验证切分器**。R3 的 Purged K-Fold + Embargo、PBO、DSR 必须自研或引第三方（如 `mlfinlab`）。
3. **Q3**：`trade_unit=100`、`min_cost=5.0` 直接支持；ST±5% 需 `limit_threshold: ("$limit_buy","$limit_sell")` + 逐日预计算布尔列（按 `stock_st_period` + 板块 ±10%/±20%/±30%），属数据工程。
4. **Q4**：退市 338 只中 274 只有行情、64 只无；202 期成分池可展开为 21,920 行区间（4,612 票、3,777 票多段进出），Qlib 按日期筛选正确（1,496 / 1,721 / 3,027）；`$circulating_mv` 覆盖 5,224 票。

---

## 四、缺陷登记（不修饰）

| # | 缺陷 | 处置 |
|---|---|---|
| 1 | 首版 `instruments` end_datetime 输出 `nan` | 已重生成，`nan` 残留 0 |
| 2 | Q1 首版子串匹配把 `open` 误判为 `pe` | 已改精确字段匹配 |
| 3 | `volume=0` 行数首版误统计为 14,196,628 | 已修正为 1,571 |
| 4 | mlflow 3.18 禁用 file store | 设 `MLFLOW_ALLOW_FILE_STORE=true` |
| 5 | 回测末日 `IndexError`（calendar 越界） | backtest end_time 改 2026-11-04 |
| 6 | `adj_factor` 706,787 行 NULL | 导出 `fillna(1.0)`，**近似处理**，正式使用须回填 |
| 7 | 600 票子集 + benchmark 替代 | 已在报告 §3.3 限定，不可作策略结论 |
| 8 | **缺 `change` 字段致涨跌停失效** | 已补 5,498 个 bin 并复跑，影响量化见 §二 |
| 9 | `limit_threshold=None` 实为回落全局 0.095 | 文档语义与实现不一致，已在报告标注 |
| 10 | workflow 代码快照任务在非 git 仓库告警 | 不影响训练/回测；零改动改用 mtime 验证 |

---

## 五、边界声明

- 未改 `src/`、未改 `data/*.db`、未建表、未写业务库、未发预注册、未判 gate、未恢复策略线；
- 所有写入均在 `data/spike_qlib_155/`（`qlib_data/`、`qlib_data_st/`、`evidence/`、脚本、日志、`mlruns/`）；
- 报告内 IC/收益数字**不得**作为策略结论（子集 + benchmark 替代 + 无多重检验）；
- 未查证项（Qlib 在 A 股生产环境的业界实践）未作定论。

---

## 六、交付物

| 文件 | 说明 |
|---|---|
| `data/spike_qlib_155/spike_report.md` | 四问实测报告（含 §3.5 补字段前后对照、§9 证据索引、§10 复核记录） |
| `data/spike_qlib_155/spike_summary.json` | 机器可读 PASS/FAIL + 关键数字 + 证据映射 |
| `data/spike_qlib_155/evidence/` | 13 份原始输出（环境、导出、四问、运行日志、零改动） |
| `data/spike_qlib_155/collect_evidence.sh` | 一条命令重跑四问并生成 evidence/ |
| `data/spike_qlib_155/q3b_st_limit_runtime.py` | ST 涨跌停运行期三对照（新增） |
| `data/spike_qlib_155/q3c_change_field_check.py` | change 补字段后核验（新增） |
| `data/spike_qlib_155/dump_change_field.py` | 补写 change 字段（5,498 只） |
