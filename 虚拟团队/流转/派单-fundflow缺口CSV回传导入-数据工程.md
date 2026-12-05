# 派单 · fundflow 缺口 CSV 回传导入 · 数据工程

- 派单人：协调线 PM（协调线 PM 持主表写权）
- 承接：数据工程会话
- 日期：2026-12-05
- 编号：DS-DE-fundflow-csv-import（临时编号，结案时归档对齐）

## 一、背景

fundflow（`stock_l4_fund_flow_eastmoney`）缺 2026-11-30 / 12-01 / 12-02 三个交易日数据（12-03 已由 THS 回补、12-04 已入库）。根因：东财 push2his kline 端点对本机 IP WAF 封禁（curl=52，12-01 起持续）。

处置：用户另备 Windows 主机（不同出口 IP）抓取东财 daykline，回传 CSV 到项目目录。**本单只做 CSV → SQLite 导入**，抓取不在本单范围。

## 二、任务

1. 编写导入脚本 `scripts/slde094_csv_import.py`（或你认为更合适的位置/命名），读取 `data/fundflow_backfill/fundflow_1130_1202.csv`，写入 `data/fusiontrader.db` 的 `stock_l4_fund_flow_eastmoney` 表。
2. 入库后跑增量刷新：`scripts/slde108_market_cap_incr.py`、`scripts/slde108_st_history_incr.py`（如受影响）。
3. 更新 `data_source_registry`：fundflow 源补数记录（source=eastmoney, vendor=eastmoney, 补数批次 2026-12-05）。

## 三、输入契约（CSV 格式，已与用户确认）

- 路径：`data/fundflow_backfill/fundflow_1130_1202.csv`（Windows 端产出，回传后放入该目录）
- 列（14 列，首行为表头）：

```
code,trade_date,main_net_inflow,small_net_inflow,medium_net_inflow,large_net_inflow,super_large_net_inflow,main_net_inflow_pct,small_net_inflow_pct,medium_net_inflow_pct,large_net_inflow_pct,super_large_net_inflow_pct,close,pct_chg
```

- 字段顺序同东财 klines 逗号分隔 13 字段：`日期,主力净额,小单净额,中单净额,大单净额,超大单净额,主力净占比,小单净占比,中单净占比,大单净占比,超大单净占比,收盘价,涨跌幅`
- code 格式 `sh.600000` / `sz.000001`；数值列可能为空字符串（NULL 入库，不造数）

## 四、目标表结构

```sql
CREATE TABLE stock_l4_fund_flow_eastmoney (
    code TEXT NOT NULL, trade_date TEXT NOT NULL,
    close REAL, pct_chg REAL,
    main_net_inflow REAL, main_net_inflow_pct REAL,
    super_large_net_inflow REAL, super_large_net_inflow_pct REAL,
    large_net_inflow REAL, large_net_inflow_pct REAL,
    medium_net_inflow REAL, medium_net_inflow_pct REAL,
    small_net_inflow REAL, small_net_inflow_pct REAL,
    source TEXT NOT NULL DEFAULT 'eastmoney',
    vendor TEXT NOT NULL DEFAULT 'eastmoney',
    as_of TEXT, ingested_at TEXT,
    PRIMARY KEY (code, trade_date)
)
```

## 五、验收判据

1. 三日各约 5200 行（±停牌容差），`SELECT trade_date, COUNT(*) ... GROUP BY trade_date` 输出 2026-11-30 / 12-01 / 12-02 三行。
2. 抽样对拍：随机取 10 只票 × 3 日，与东财页面同票同日数值一致（净额绝对值误差 < 1 元，占比误差 < 0.01pp）。
3. 幂等：重复执行导入脚本不产生重复行（UPSERT/INSERT OR REPLACE）。
4. 空值口径：CSV 空字符串 → NULL，不填 0、不插值（红线 R1 禁造数）。
5. `ingested_at` 统一打导入时刻 ISO 时间戳；`as_of` 打数据所属交易日。
6. registry 补数记录落库，`data_source_registry` md5 变化列入交付件指纹集。

## 六、交付件要求（三必答）

- 数据口径声明：CSV 列 → 表列映射、NULL 口径、对拍抽样方法
- 指标来源声明：上游=东财 push2his daykline（Windows 主机出口 IP 抓取），本单仅做格式转换入库
- 未成交：CSV 尚未回传前不实施；回传后按判据验收

## 七、未成交/阻塞

- 若 Windows 抓取失败率 >10%（脚本会告警），本单挂起，等用户换环境重抓，不入库残数。
