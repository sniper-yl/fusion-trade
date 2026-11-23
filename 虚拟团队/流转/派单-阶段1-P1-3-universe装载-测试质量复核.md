# 派单 · 阶段 1 P1-3 universe 装载 · 测试/质量独立复核

> 派单人：**项目经理（兼产品 · 兼架构）**　日期：2026-11-04 14:35
> 被审对象：`交付-P1-3-universe装载-数据工程.md`（数据工程）
> PM 审核结论：`审核-阶段1-P1-3-universe装载-PM.md`（通过，8 项验收全 PASS，R-2 已裁决关闭）
> 性质：**独立复核**（非 PM 自审）；按轻量版补偿纪律，gate1 重跑前必须由测试/质量独立核对 R1/R4/R5

---

## 一、人话版任务说明

数据工程这次把选股池的数据全部装好了——5275 只股票、24 个月末截面、每期 2500–3000 只。PM 已经审核通过了 8 项验收，R-2（流动性排名基准）也已裁决关闭。现在需要你**独立复核**：不是重复 PM 做过的验收，而是**从测试/质量的角度** independently 验证三条死线（造数/过拟合/口径漂移）是否守住，以及 PM 的裁决是否站得住脚。

你有独立放行权——如果发现问题，直接打回，不必等 PM 同意。

---

## 二、必复核项

### 2.1 R1 造数（缺失留 NULL，不填充/不插值/不倒推）

| # | 检查项 | 验证方式 | 通过标准 |
|---|---|---|---|
| 1 | `stock_daily` OHLCV / `amount` IS NULL = 0 | SQL 查询 | 0 行 |
| 2 | `filled=1` 行数 = 0 | SQL 查询 | 0 行 |
| 3 | `daily_market_cap.circulating_mv` IS NULL = 0（无值不落行） | SQL 查询 | 0 行 |
| 4 | 52 只 `NO_SHARE_HISTORY` 票未用当前值倒推 | 检查 `daily_market_cap` 中这 52 只代码的行数 | 0 行（不落行 = NULL） |
| 5 | `stock_meta.ipo_date` IS NULL = 1（sh.688827） | SQL 查询 | 1 行 |
| 6 | `stock_daily.adj_factor` 99.96% NULL（仅除权事件日有值） | SQL 查询 | 966 行有值，其余 NULL |
| 7 | `stock_st_history` 覆盖 5,275 只 / 2,496,693 行 | SQL 查询 | 符合 |

### 2.2 R4/R5 口径单点

| # | 检查项 | 验证方式 | 通过标准 |
|---|---|---|---|
| 1 | `stage_market_cap` 函数体内无 `adj_factor` / `apply_hfq` / `adjust` / 复权 | grep + awk | 全部 0 命中（docstring 声明除外） |
| 2 | 全模块 `apply_hfq` 零命中 | grep | 0 命中 |
| 3 | `circulating_mv` 输入价格 = `stock_daily.close`（原始价） | 代码审查 stage_market_cap | 确认 |
| 4 | 复权唯一定义于 `adjust.py` | grep | 仅 `factors/pipeline.py` 和 `trades/logger.py` import |
| 5 | `universe_snapshot` 为三方唯一消费点（R5） | 代码审查：因子校验/回测/选股是否只读 universe_snapshot | 确认无各自写筛选逻辑 |

### 2.3 股票池正确性（独立复核，不重复 PM 的恒等式）

| # | 检查项 | 验证方式 | 通过标准 |
|---|---|---|---|
| 1 | 落库 distinct code 数 vs Baostock 时点列表 ±2% | `crosscheck_universe_pool.py` | PASS |
| 2 | 时点列表有而库内无 = 0（零遗漏） | 同上 | 0 |
| 3 | 库有而全历史列表无 = 0（无非股票混入） | 同上 | 0 |
| 4 | 20 个抽样代码人工核验为股票非基金 | 抽样查询 stock_meta | 全部为股票 |
| 5 | 北交所未混入（bj 前缀代码 = 0） | SQL 查询 | 0 |

### 2.4 circulating_mv 正确性（独立复核）

| # | 检查项 | 验证方式 | 通过标准 |
|---|---|---|---|
| 1 | 5 只 × 3 日期 = 15 个样本偏差 <0.5% | `verify_p1_3_universe.py` 验收 3 | PASS |
| 2 | 股本 as-of 规则：`change_date ≤ trade_date` 取最近一次 | 代码审查 stage_market_cap | 确认 bisect_right |
| 3 | 股本变更点晚于交易日 → 留 NULL（不倒推） | 代码审查 | 确认 |

### 2.5 无前视（独立复核）

| # | 检查项 | 验证方式 | 通过标准 |
|---|---|---|---|
| 1 | ST as-of：只取 reb 及之前的 ST 记录 | grep bisect_right(ks, reb) | 确认 |
| 2 | 流动性：只取 reb 及之前的成交额 | grep d <= reb | 确认 |
| 3 | 上市/退市：ipo_date / out_date 与 reb 比较 | grep reb < ftd / out_date <= reb | 确认 |
| 4 | 股本 as-of：change_date ≤ trade_date | grep bisect_right(cap_keys, td) | 确认 |
| 5 | 未读取任何 reb 之后的数据 | 代码审查 stage_snapshot | 确认 |

### 2.6 R-2 裁决确认

PM 裁决：流动性排名基准取全样本空间（5,275 只），与产品规范 3.1.1 剔除层级一致。请独立确认：

| # | 检查项 | 验证方式 | 通过标准 |
|---|---|---|---|
| 1 | 产品规范 3.1.1 的剔除层级顺序是否支持全样本基准 | 阅读产品规范行 190–198 | 确认流动性剔除在市值选取之前 |
| 2 | 全样本基准的剔除结果是否合理（剔除 134 只带内票） | SQL 查询 universe_snapshot exclude_reason='low_liquidity' | 确认数量与报告一致 |
| 3 | 是否存在「只在带内排」更合理的论据 | 独立判断 | 如有异议，提出并说明理由 |

### 2.7 零污染（独立复核）

| # | 检查项 | 验证方式 | 通过标准 |
|---|---|---|---|
| 1 | pytest 68 passed | 运行 pytest -q | 68 passed |
| 2 | 测试前后全表计数 diff 为零 | `--dump-tables` before/after diff | 无差异 |
| 3 | 本单新增表计数与报告一致 | SQL 查询 | trade_calendar=686、stock_meta=5563 等 |

### 2.8 其他检查

| # | 检查项 | 验证方式 | 通过标准 |
|---|---|---|---|
| 1 | R-9 ST 历史补到全量 5,275 只后，回退分支不再触发 | 代码审查 + SQL 查询 stock_st_history 代码数 | 5,275 只 |
| 2 | 52 只 NO_SHARE_HISTORY 全期累计入池 0 次 | SQL 查询 universe_snapshot | sum(included)=0 |
| 3 | 剔除原因 7 类可完全分解（mv_out_of_band 46192 + no_data 6912 + new_listing 3944 + st 3791 + low_liquidity 3510 + delisting 1248 + suspended 290 = 65887） | SQL 查询 | 合计 = included=0 行数 |
| 4 | `rule_version=cs_mv_30e_200e_hs_v1` 一致 | SQL 查询 universe_snapshot | 全部一致 |
| 5 | 交付物清单文件存在 | 文件检查 | 全部存在 |

---

## 三、复核报告要求

请按 `复核报告-S4-独立复核补做-测试质量.md` 的格式输出 `复核报告-阶段1-P1-3-universe装载-测试质量.md`，包含：

1. **人话版结论**（一句话说清「能不能放行」）
2. **必复核项逐条结果**（PASS/FAIL + 证据）
3. **PM 裁决的独立确认**（R-2 是否认同）
4. **非阻塞观察**（如有，登记为后续跟踪项）
5. **最终结论**（放行/打回/条件放行）

---

## 四、放行标准

- 全部必复核项 PASS → 放行，进入外部监督者抽查
- 任一必复核项 FAIL → 打回，数据工程返修
- 非阻塞观察 → 登记，不阻塞放行

---

## 五、时间要求

本单为数据装载复核，不涉及策略研究，预计 1–2 小时完成。