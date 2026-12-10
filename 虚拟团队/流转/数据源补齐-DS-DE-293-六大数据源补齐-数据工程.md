# 数据源补齐：DS-DE-293 · 六大数据源补齐（数据工程）

> **单号**：DS-DE-293｜**索引**：#614｜**立单**：PM-1240｜**承接角色**：数据工程
> **性质**：交付件 6/6（E5 · 数据源补齐）｜**配套主交付**：`交付-DS-DE-293-六大数据源补齐-数据工程.md`
> **统一固化清单**（表名/字段/路径/标准化字段表/测试命令）：`data/dsde293/data_source_spec.json`

## 一、六源逐项（真实源 → 新表 → 端点状态）

### 1. 板块热力日历
- **表**：`sector_heat_calendar`（PK trade_date+sector_code，10 字段）
- **真实源**：`daily_market_cap`（流通市值，2010-01-04~2026-12-09，14,275,008 行）× `stock_industry.sw_l1`（31 个申万一级）
- **口径**：与既有 `GET /api/sector/heat` **同源聚合**（SUM(circulating_mv)、COUNT(*)、COALESCE(sw_l1,'未分类')），由「只给最新日」扩展为逐交易日历；另加 `heat_rank`（当日名次，纯排序派生）
- **写入量**：131,543 行（date×sector 组合）
- **端点**：既有 `/api/sector/heat` **未改**；新增契约 `GET /api/sector/heat/calendar`（≤120 交易日 / 60s 冷却 / 空态 items:[]）
- **缺口**：`/api/sector/kth`（板块 K 线全字段）——库内 `zs_index` 仅块元数据，无真实点位序列 + 外网不可达 → **沿用 `/api/sector/K` 显式空态口径，不画假线**；`message_holders_ticker` 无真实源 → **只登记缺口，不建空表**

### 2. 资金流板块表（板块×日线，a/b/c 三档量级）
- **表**：`moneyflow_sector`（PK trade_date+sector_code，15 字段）
- **真实源**：`stock_l4_fund_flow_eastmoney`（146 个资金流交易日 × 5,303 码，260,812 行；主力/超大单/大单/中单/小单 5 档净流入）× `stock_industry.sw_l1`
- **口径**：板块×日线求和（主力档 + 超大/大/中/小 4 档），另给 `n_members`（当日有流量成分数）与 `n_members_total`（板块成分总数）供覆盖率披露、`flow_rank` 当日名次
- **写入量**：4,234 行（2026-05-11 ~ 2026-12-09，**源覆盖窗如实标注**，不外推）
- **端点**：新增契约 `GET /moneyflow/sector/daily`（≤60 交易日 / 60s 冷却 / 超限 429 + 告警落 alerts.jsonl）
- **既有**：`/api/sector/quad`（个股级 5 日涨幅×主力资金流）未改，互补不改

### 3. 连板历史（板历历史 + 板历日历）
- **表**：`board_history`（PK code+trade_date，11 字段）+ `board_calendar`（PK trade_date+board，11 字段）
- **真实源**：`stock_lianban`（231,083 行 / 5,357 码 / 2010-01-05~2026-12-09，键无重复）+ `trade_calendar`（仅作交易日判定）
- **口径**：`board`=板块类型（主板/创业板/科创板）、`lianban`=连板数 **原样**；派生列 `prev_lianban`（LAG）、`is_continuation`（连板延续）、`max_lianban_history`（累计窗口最高连板）、日历侧 `n_stocks/n_first_board/n_second_plus/n_continuation/max_lianban`
- **写入量**：231,083 + 8,736 行
- **端点**：新增契约 `GET /api/board/history`、`GET /api/board/calendar`（单日明细 ≤200 行 / 30s 冷却）；既有 `/api/limit-up`、`/api/zhaban` 未改
- **降级**：`trade_calendar` 覆盖 2010-01-04~2026-12-31（4,128 日，is_open 全 1）→ 实测全部连板日均命中，`in_trade_calendar` 全为 1、NULL=0；若日后台历出现空洞则该列落 NULL（**不判 0**）

### 4. 回测净值 / 月度 equity
- **表**：`backtest_equity_snapshot`（PK run_id+trade_date+source，10 字段）+ `backtest_equity_monthly`（PK run_id+month+source，11 字段）
- **真实源**：① `data/dsde288/s3_threshold_equity.json`（DS-DE-288 真实 full-curve artifact，483 个交易日逐日净值）② `backtest_trades` 已平仓重建（6 个 run_id 有真实成交：1/3/4/6/8/9），算法与既有 `GET /api/backtest/equity` 兜底**同源**
- **口径标记逐行落库**：`partial`（重建=1 / artifact=0）、`original_backtest_equity`（**原始 `backtest_equity` 库表仍为 0 行**，本单未冒充）、`matching_backtest_results_id`、`note`
- **月度**：`equity_start/equity_end/pnl_month/ret_month/n_trades`（当月平仓笔数）
- **端点**：既有 `/api/backtest/equity` **返回不变**（累积读者）；新增契约 `GET /api/backtest/equity/monthly`（≤60 个月 / 30s 冷却）

### 5. 参数扫描（基线口径）
- **表**：`param_scan_results`（PK scan_id+top_n+stop_loss_pct，24 字段）
- **真实源**：`data/dsde288/parameter_grid.json`（DS-DE-288 基线：topN=[5,8,10,15,20] × 日收盘止损=[-4,-5,-6,-8]%，20 格**真实回测**，非 mock）
- **写入量**：20 行（含 n_trades / n_stop_loss_trades / n_open_positions / **n_unfilled 未成交如实留档** / annual_return / sharpe / max_drawdown）
- **端点**：既有 `GET /api/backtest/parameter-grid` **返回不变**（仍读 artifact）；新增契约扫描扩展 `POST /api/backtest/parameter-grid/scan`（≤100 格 / 60s 冷却）

### 6. 设置配置读写
- **表**：`settings_kv`（PK key，11 字段）+ `settings_history`（追加式，8 字段）
- **真实源**：`config/daily_chain.yaml`、`config/monitor_tasks.yaml`、`config/proxy_pool.yaml`（YAML 叶子键扁平为 `config.<文件>.<点分路径>`）+ `config/factor_weight_config.json`、`config/factor_weight.json`、`config/factor_catalog.json`、`config/alpha158_subset_20.json`（JSON 整档存 `config.<文件>`，原样可回读）
- **写前读快照对比**：`set --expect-old <json>` 先读当前值比对，不一致即拒写（409）
- **删除项永不删除**：只置 `deleted=1`，行与历史一律保留；本模块**无物理 DELETE 语句**
- **history**：seed/set/soft_delete 全部追加 old→new + actor + reason + at
- **端点**：新增契约 `GET /api/settings/kv`、`POST /api/settings/kv`（写 1 键 / 30s 冷却 / 409 冲突）；现阶段可直接用 `scripts/dsde293/settings_kv.py` 读写

## 二、验收命令（可独立复核；本机无 `sqlite3` CLI，用 Python 标准库只读连接）

```
python3 - <<'PY'
import sqlite3
con = sqlite3.connect('file:data/fusiontrader.db?mode=ro', uri=True)
q = lambda s: con.execute(s).fetchall()
print('heat', q('SELECT COUNT(*), MIN(trade_date), MAX(trade_date) FROM sector_heat_calendar')[0])
print('flow', q('SELECT COUNT(*), MIN(trade_date), MAX(trade_date) FROM moneyflow_sector')[0])
print('board', q('SELECT COUNT(*) FROM board_history')[0][0], q('SELECT COUNT(*) FROM board_calendar')[0][0])
print('equity', q('SELECT source, COUNT(*), COUNT(DISTINCT run_id) FROM backtest_equity_snapshot GROUP BY source'))
print('monthly', q('SELECT COUNT(*) FROM backtest_equity_monthly')[0][0])
print('scan', q('SELECT COUNT(*) FROM param_scan_results')[0][0])
print('settings', q('SELECT COUNT(*), COUNT(DISTINCT source_file) FROM settings_kv')[0], q('SELECT COUNT(*) FROM settings_history')[0][0])
PY
```

## 三、边界

- 本单**未改** `web/server.py`（0 行）、未改既有 58 张表（逐行 sha256 对账 0 差异）、未改既有配置文件、未改既有端点返回。
- 端点接入待 PM 核收本清单后由开发实施（派单 §五：数据源统一固化 → PM 核收再接入接口生成）。
- R11 预取 **DS-QA-264**；结案预取 **PM-1245**；不代 PM 下结案结论。
