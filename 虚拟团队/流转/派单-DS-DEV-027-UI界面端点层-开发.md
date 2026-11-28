# 派单 DS-DEV-027 · UI 界面端点层开发（DS-AR-066 §八 D-1~D-4 后端）

| 项 | 值 |
|---|---|
| 单号 | **DS-DEV-027** |
| 索引条目 | **#463**（PM 派单后回写主表） |
| 台账回合 | PM-705（本派单回合） |
| 派发角色 | PM（系统线） |
| 承接角色 | 开发 |
| 性质 | **新单**（后端端点层开发，含代码改动 → 必派 R11） |
| 前置 | DS-AR-066 架构裁定（AR-071，已结案）§八 D-1~D-4 |
| 派单前置核查 | 非白名单、无同主题在办、三源一致 ✅ |

---

## 一、背景

DS-AR-066 架构裁定已结案，§八 D-1~D-5 给出下游开发可执行清单。本单承接 **D-1~D-4 后端端点层部分**——前端四页签改造前，先把端点层跑通（前端落地时直接消费）。

**本单不含前端改动**（前端待你设计方案确认后另派）。本单交付后端：`web/server.py` 新增/扩展端点 + 建表 DDL 建议 + 字段白名单实现。

---

## 二、执行范围（限本节，依架构裁定）

### 2.1 `/api/watch` 补 OHLC（D-1 / §七.5）

现状：`/api/watch` 仅返回 `close+volume`。
补齐：返回完整 `open/high/low/close/volume`（复权口径如实标注 `apply_hfq`）。
依据：裁定 §七.5 + AR-046 A1 路径。

### 2.2 `/api/panorama` 全景页五块数据（D-1）

DS-DEV-010 附注 A-1 留白，需补全景端点。
返回五块数据，字段白名单依裁定 §一.1。

### 2.3 大盘研判页端点（D-3）

| 端点 | 返回 | 数据源 | 字段白名单（裁定 §一.1） |
|---|---|---|---|
| `/api/market/breadth` | 涨跌家数、涨停/跌停/炸板/连板统计 | `stock_daily` + `stock_limit_up`/`stock_lianban`/`stock_zhaaban` | up/flat/down/limit_up/limit_down/bomb_rate/prev_limit_perf/max_board（**事实统计**） |
| `/api/market/indices` | 指数 OHLC + `as_of` | `store_sys_benchmark.db`（跨库只读） | index_code/open/high/low/close/as_of（**仅 3 指数实源**：沪深300/中证500/中证1000；中证2000/北证50 无源不返回） |
| `/api/market/judgement` | 当日研判 | `market_judgement`（待建表） | **仅 stage/basis/risk 上页**；position_advice/allow_action/forbid_action **端点白名单排除**（裁定 §四.2） |

**关键红线**：`/api/market/judgement` 端点返回中**禁出现** position_advice/allow_action/forbid_action 字段（仅前端隐藏不够，后端白名单排除）。

### 2.4 回测页端点（D-2 / §一.1）

| 端点 | 返回 | 数据源 |
|---|---|---|
| 回测配置 + 指标卡 | strategy/params/start_date/end_date/initial_capital/slippage/commission + total_return/annual_return/max_drawdown/sharpe/win_rate/n_trades(+n_unfilled) | `backtest_results` |
| 净值曲线 | run_id/d/equity | `backtest_equity`（待建） |
| 成交明细 | code/direction/entry_date/exit_date/entry_price/exit_price/shares/pnl/return/mae/mfe/holding_days/exit_reason | `backtest_trades` |
| 未成交与放弃 | unfilled: signal_date/signal_type/reason；abandoned: reason_abandoned/subsequent_return_5d/subsequent_return_10d/opportunity_cost | `backtest_unfilled` ∥ `trade_abandoned` |
| 实盘反哺对照 | 双侧胜率/收益/成本差异 | `trade_log` × `backtest_trades` 聚合 |

**禁返回**：参数优化（`backtest_param_sweep`，§一.2 转后台）、IC/ICIR/t/门槛/通过率、因子有效性（裁定 §一.2）。

**OOS 标注**：`end_date > 2026-11-06` 的 run **禁标「验证通过」**，端点返回须含封存区间标记。

### 2.5 手工录入写接口（D-4 / §五 C-5）

| 项 | 实现 |
|---|---|
| 接口 | `POST /api/trades`（`web/server.py` 新增） |
| 网络边界 | `127.0.0.1` 回环绑定（现状若为 0.0.0.0 须一并收敛） |
| 鉴权 | 单用户个人版，回环绑定 + `confirm=true` 参数 + 操作留痕三件套 |
| 写库管道 | **必须走 DS-DE-008 六步**（备份→副本验证→主库→前后指纹→差异核对→新锚点），禁直写 |
| 写入动作分型 | ①开仓录入：direction/signal_date/entry_date/entry_price/quantity/position_value/cost/planned_price/stop_loss/target_price/setup_tag/decision_basis/execution_status + source='manual'；②成交回填：exit_date/exit_price/actual_price/r_result/mae/mfe |
| 字段契约 | **不新增/不改字段**（数据字典 trade_log 契约已定版）；`decision_basis`/`setup_tag` 维持自由文本 |
| 历史补录 | **不派补录单**（trade_log 18 行、position_snapshot 1 行，页面只读解禁上线即有数据） |

**写接口红线**（裁定 §五.2）：禁 `mode=rw`/`rwc`；禁返回其他表写能力；禁自动写入（无 confirm 不落库）；禁失败静默重试掩盖六步异常。

### 2.6 数据页端点（D-4 / §三 C-3）

| 端点 | 返回 | 数据源 |
|---|---|---|
| 数据资产总览 | name/kind/cover_start/cover_end/frequency/quality_status（notes 过滤禁用/L23 标记） | `data_source_registry` |
| 入库按钮触发 | 按数据集分流调用（日线=`dsde155/daily_update.py`；分钟线=`sync_minute_store.py`；除权除息=`de082_ingest_xdxr.py`）+ 落 `etl_run_log` | 执行脚本 |
| 同步按钮状态查询 | 各数据集最新 mtime 与批次日期（Ubuntu 侧只读） | `~/tdx_data/new_tdx` |

**禁展示**：ETL 状态（`etl_state`）、质量台账（`quality_ledger`/`dirty_data_ledger`）——移出页面（裁定 §三）。

**数据集选项**：`hq_cache` **必须独立成项**（11-27 漏同步实测，裁定 §六）。

### 2.7 建表 DDL 建议（D-2/D-3/D-4）

三张表：`market_judgement`（trade_date/stage/position_advice/allow_action/forbid_action/basis(json)/risk）、`backtest_equity`（run_id/d/equity）、`etl_run_log`（ts/action/dataset/mode/files/bytes/status/detail）。

建表 DDL 由本单**给出建议**（按数据字典 §九 加工型/事实型规则），实际建表走数据工程单（数据字典 §九 加工型/事实型规则落）。

---

## 三、验收门槛

| # | 判据 | 方法 |
|---|---|---|
| 1 | `/api/watch` 返回完整 OHLC | curl 实测 |
| 2 | `/api/panorama` 返回五块数据 | curl |
| 3 | `/api/market/breadth`/`indices`/`judgement` 三端点通 | curl；judgement 禁含 position_advice 等 |
| 4 | 回测端点只返回事实台账白名单字段 | 读端点返回 |
| 5 | `POST /api/trades` 走 DS-DE-008 六步、回环绑定、confirm 二次确认 | 实测写一笔 + 查 mode=ro |
| 6 | 数据页端点禁含 etl_state/quality_ledger | 读端点 |
| 7 | 数据集下拉 hq_cache 独立成项 | 读端点返回 |
| 8 | 建表 DDL 建议给出（3 表） | 读交付件 |
| 9 | server.py 绑定收敛为 127.0.0.1（若现状 0.0.0.0） | 读代码 |
| 10 | 生产库 `mode=ro` 不变、零直写 | grep + mtime |
| 11 | ECharts 仍为唯一图表库、无新增 | grep package.json |
| 12 | R11 独立复核 | 测试/质量 |

---

## 四、禁止事项

1. **不做前端改动**：`web/src/` React 组件/路由/样式一律不动（待设计方案确认后另派）
2. **不写生产库直连**：所有写入走 DS-DE-008 六步
3. **不引入新图表库**：ECharts 唯一（AD-046）
4. **不碰策略线 gate / OOS / 因子准入**
5. **不输出 score/rank/信号方向/IC/ICIR/门槛/通过率/参数优化**（前台端点白名单外）
6. **不造数**：无数据源（如中证2000/北证50）不返回 mock，留空 + caption

---

## 五、产出物

1. **后端代码**：`web/server.py` 新增/扩展端点 + 建表 DDL 建议
2. **交付件**：`虚拟团队/流转/交付-DS-DEV-027-UI界面端点层-开发.md`（含端点清单、字段白名单、curl 实测输出、DDL 建议）
3. **台账回合**：DEV 段自取号（DEV-027）
4. **回归自测**：原端点 + 新端点全部 curl 一遍
5. 完成后回写索引文末变更记录

---

## 六、时点

- **2026-12-05 前**完成（给 R11 + 前端单留窗口）

---

## 七、参考

- `裁定-DS-AR-066-UI界面方案7项口径裁定-架构.md` §八 D-1~D-4 + 字段白名单 + 判据写死
- `ui-prototype/FusionTrader_界面设计方案_派单依据_v1.md` §六.2 端点清单
- `ui-prototype/数据接入对照表.md`（字段实测）
- `docs/ui_data_access.md`（DS-DE-220 修订后契约）
- 产品定义 `纲领/02-产品定义.md` §五2 前台不输出方向
- R11：含代码改动 → 必派（测试/质量独立复核）
