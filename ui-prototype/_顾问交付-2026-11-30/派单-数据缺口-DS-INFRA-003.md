# 派单 · 数据缺口修复与未用资产接入（修订版 R2）

> 建议单号：**DS-INFRA-003**（承接 DS-INFRA-002）
> 台账起始：**PM-768** 起取号，逐动作单独取号
> 派发方：PM ｜ 执行方：系统线（数据工程）
> 性质：新派单，**非返工**
> 依据：**2026-11-30 00:40 二次全库实测**，见《数据接入对照表-v4.md》
> **修订记录（R2）**：修 5 处与实测不符的判断（§〇 新增第四类问题、动作 1 现状、动作 2 根因表、§〇-A 数据源、动作 6 口径），新增动作 13（分钟线），消解 3 处口径冲突。**R1 中「systemd 仅 de152-monitor」「lianban/zhaaban 脚本未找到」「breadth 仍 except:pass」三条已作废。**

---

## 〇、为什么现在必须做

上线前实测发现三类问题，都会让用户在页面上看到**看似正常、实则错误的数字**：

1. **派生表停更**：`stock_limit_up` / `stock_lianban` / `stock_zhaaban` 最新只到 **2026-11-06**（落后 15 个交易日），`daily_market_cap` 到 **11-19**（落后 6 个），而主表 `stock_daily` 到 **11-27**。
2. **接口静默吞错**：`/api/market/breadth` 查到空日期时 `except: pass` 后返回 0，页面显示「涨停 0 家、连板 0、炸板率 0%」。**用户会以为当天真的没有涨停，而不是数据没更新。**
3. **非交易日写入脏行**：`realtime_daily_snapshot` 与 `market_judgement` 均存在 `trade_date` 为周末（11-28/11-29）的行，内容是 11-27 的。
4. **分钟线其实没在入库**：`min_bar` 停在 **11-09**（落后 14 个交易日）。表面看每天 20:00 有任务在跑，但配置是 `policy=detect_only`，**只检测文件新鲜度、不写库**。这一条最容易被误判为「有调度所以有数据」。

同时，库内 **31 张有数据的表未被页面使用**，其中 6 张是短线核心资产（主力资金流、业绩预告、披露日程、除权事件、高管增减持、ST 历史），属"已采集白放"。

---

## 〇-A、接口契约：前端 v5 已改成「零改版式」，只需后端返回这些字段

**这一节是本单与 UI 单的唯一衔接点，务必与 UI 单同步交付。**

原型已升到 **v5**（`sha256 b1988677…`，见《原型版本记录.md》）。v5 的核心是：**页面不再写死任何日期，也不再把"缺数据"显示成 0。** 它靠后端返回的下面三个值决定显示什么。字段不给，页面就退化成「未接入」——不会错，但也不会有内容。

> **R2 更正**：`web/server.py` 已有一个 `/api/data/assets`（L1185），它读 `data_source_registry` 的 52 行、返回 7 列（name/kind/cover_start/cover_end/frequency/quality_status/notes），**没有 `latest`、没有 `lag`，且 registry 只登记了 13 张核心表中的 3 张**。所以本文不是「从零新建接口」，而是两步：① 新建视图 `v_data_asset_freshness`；② 把 `/api/data/assets` 改为读该视图并补 `latest`/`lag`。**不要把 registry 当数据源**——它覆盖不到 10 张表。

| 字段 | 含义 | 计算口径 | 缺失后果 |
|---|---|---|---|
| `dataThrough` | 数据截止日 | `MAX(stock_daily.trade_date)` | 状态条首项显示空 |
| `derivedLimitThrough` | 派生表最新日 | `MIN( MAX(stock_limit_up), MAX(stock_lianban), MAX(stock_zhaaban) )` | 涨停类数值恒显示「未更新」 |
| `derivedLimitLag` | 派生表落后交易日数 | `COUNT(trade_calendar WHERE trade_date > derivedLimitThrough AND trade_date <= dataThrough)` | 状态条第二项不显示落后天数 |

外加数据资产表每条需要一个 `lag`：

| 字段 | 含义 | 口径 |
|---|---|---|
| `latest` | 该表 `MAX(日期字段)` | 逐表不同，见《数据接入对照表-v4.md》§二 |
| `lag` | 落后主表交易日数 | 同上式，基准为 `dataThrough` |

**视图 `v_data_asset_freshness` 的字段（固定 13 行，不随 registry 变化）**

| 字段 | 取值 |
|---|---|
| `t` | 展示名（如「stock_daily 日线」） |
| `db` | 所在库（PROD / BENCH / RT / MIN） |
| `date_col` | 该表的日期列名（**注意：`stock_xdxr_event` 用 `ex_date`，不是 `trade_date`**） |
| `latest` | `MAX(date_col)` |
| `lag` | `COUNT(trade_calendar WHERE trade_date > latest AND trade_date <= dataThrough)` |
| `scope` | 覆盖范围（行数或标的数，**运行时 COUNT，不写死**） |
| `src` | 数据来源标签 |

13 张表的 `db` 与 `date_col` 对照（实现视图时的清单，**照抄**）：

```
PROD.fusiontrader.db : stock_daily(trade_date) / stock_xdxr_event(ex_date) /
                       stock_l4_fund_flow_eastmoney(trade_date) / stock_lhb_detail(trade_date) /
                       stock_dzjy_detail(trade_date) / daily_market_cap(trade_date) /
                       stock_st_history(trade_date) / stock_limit_up(trade_date) /
                       stock_lianban(trade_date) / stock_zhaaban(trade_date)
BENCH.store_sys_benchmark.db : index_benchmark(trade_date)
RT.store_sys_realtime.db     : realtime_daily_snapshot(trade_date)
MIN.store_str_minute_history.db : min_bar(trade_date)
```

**建议接口**
- `GET /api/data/freshness` → 上文 `DATA_STATUS` 三项 + `lastSync`/`lastIngest`（给顶部状态条）
- `GET /api/data/assets` → **改造现有接口**，返回 `assets: [...]`（13 行，字段同上表）

```json
{
  "dataThrough": "2026-11-27",
  "derivedLimitThrough": "2026-11-06",
  "derivedLimitLag": 15,
  "lastSync": "2026-11-29 23:10",
  "lastIngest": "2026-11-29 23:12",
  "assets": [
    {"t": "stock_daily 日线", "latest": "2026-11-27", "lag": 0, "scope": "5,219", "src": "tdx_local"},
    {"t": "stock_limit_up 涨停", "latest": "2026-11-06", "lag": 15, "scope": "229,104", "src": "tdx_local"}
  ]
}
```

（原 R1 此处写 `"scope": "全A 5,212"`，与实测 5,219 不符，已更正；`scope` 应运行时算，不得写死。）

**三个必须遵守的约束**

1. **`lag` 必须后端算**。前端不得用 `today - latest` 推，因为周末、节假日会算错（11-28 是周六，日历差 1 天但交易日差 0 天）。
2. **缺表或缺数据一律返回 `null`，不得返回 `0`**。前端对 `null` 显示「未接入」，对 `0` 显示真实数字——两者语义不同，混了就回到本单要解决的问题。
3. **补完数据 `lag` 归零后，前端自动转正常，不允许再提 UI 改动需求。** 这是 v4 的设计前提，也是验收项。

---

## 一、必读清单（按序）

1. `ui-prototype/数据接入对照表-v4.md` —— 库拓扑、行数、最新日期、口径缺陷 14 条、**调度现状精确清单（§七.5）**
2. `ui-prototype/原型版本记录.md` —— 冻结判据；**v5 新增「演示值可识别」判据**
2b. `ui-prototype/fusiontrader-prototype.html` —— **v5 基准**，`sha256 b1988677c15c4df2a0fbfb3d69d1d5ec64333d1647a5ddb83e6f7cf73d51675b`，1,861 行
3. `web/server.py` L676–745（`/api/market/breadth`）—— 动作 1、5 的目标
4. `web/server.py` L1185–1200（`/api/data/assets`）—— 动作 6 的改造对象
5. `scripts/rt_realtime_poll.py` L200–300 —— 动作 3 的目标（L204 即 `trade_date = datetime.now(CST)`）
6. `scripts/de080_ingest_limit_marks.py` —— **动作 2 唯一需要改的脚本**：一个脚本同时产出涨停 / 连板 / 炸板三表（L96–151 建表、L129–151 写入；主库与副本各一套）
7. `scripts/dsde155/daily_update.py` —— 确认它**只更新 `stock_daily`**，不产派生表、不产分钟线
8. `config/dsde155/dsde155_update.yaml` L36–64 —— **动作 13 的目标**：`minute.policy=detect_only`

---

## 二、动作清单

### 动作 1 · 修「0 值」语义（最高优先，独立一单，先于此单其余全部）

**现状（R2 更新）**：`/api/market/breadth` 已于 2026-11-29 被 DS-DEV-030 重写（现 L676–745），改为「按 `trade_calendar` 回退取最近开市日 `asof`」。**但缺日仍返回 0**：L717–733 对 `stock_limit_up` / `stock_limit_down` / `stock_lianban` / `stock_zhaaban` 逐表 `COUNT(*) WHERE trade_date=asof`，异常 `pass` 后保留 0；注释自称「表缺/日缺如实 0」——**这正是要改的**：当日派生表最新只到 11-06、`asof` 是 11-27，`COUNT` 必为 0，页面就显示「涨停 0 家」。

**问题**：0 有两种含义——"这天真的没有涨停"和"表里根本没这天"，接口把两者混成一个数，前端无法区分。

**执行**
1. 每个派生表先查 `SELECT MAX(trade_date) FROM <table>`，与 `asof` 比对。
2. 若 `MAX(trade_date) < asof`：该字段返回 `null`，并在响应里加 `"stale": {"limit_up": "2026-11-06", ...}`。
3. 响应新增 `"data_completeness"` 字段，取值 `ok | partial | stale`。
4. `stock_limit_down` 表不存在的情况，单独返回 `"limit_down": null` + `"missing_table": "stock_limit_down"`，**不得返回 0**。
5. `bomb_rate` 在 `limit_up + lianban + zhaaban` 全为 null 时返回 `null`，不得算成 0。

**判据**
- 在派生表未补更的状态下请求该接口，`limit_up` 必须为 `null`、`data_completeness` 必须为 `stale`
- 前端在收到 `null` 时渲染「数据未更新至 11-06」，不渲染 0
- 补更后同一请求返回真实数值且 `data_completeness=ok`

---

### 动作 2 · 派生表补更（数据工程，独立一单）

**现状与目标**

| 表 | 当前最新 | 目标 | 缺口 |
|---|---|---|---|
| `stock_limit_up` | 2026-11-06 | 2026-11-27 | 15 个交易日 |
| `stock_lianban` | 2026-11-06 | 2026-11-27 | 15 个交易日 |
| `stock_zhaaban` | 2026-11-06 | 2026-11-27 | 15 个交易日 |
| `daily_market_cap` | 2026-11-19 | 2026-11-27 | 6 个交易日 |
| `stock_st_history` | 2026-11-19 | 2026-11-27 | 6 个交易日 |

**已排查到的根因（2026-11-30 00:40 实测，结论已确定，不必复核）**

| 核查项 | 实测结果 |
|---|---|
| 三张涨停派生表的脚本 | **已确认同属 `scripts/de080_ingest_limit_marks.py` 一个脚本**（L96/L110/L119 建三表、L129/L138/L147 写入；另在副本库重复一套）。R1 说「lianban/zhaaban 脚本未找到」**作废**，无需再找 |
| `daily_market_cap` 的脚本 | `scripts/de059_ingest_*.py` 系列（a/c/d 等），非单一脚本 |
| `stock_st_history` 的脚本 | `scripts/slde108_st_history_incr.py`（增量），配套 `build_stock_st_period.py` |
| 用户 crontab | **空**（`no crontab for super`） |
| systemd timer | **共 8 个，不是「仅 de152-monitor」**。R1 此条**作废**。其中 `dsde155.timer` 每天 20:00 在跑主表，`calendar-retry` 20:30，`dsde118-disclosure` 周五 16:00（**服务 failed**），`dsde119-spotcheck` 18:30，`dsde125-guard` 17:30，`dsde122-monthly` 每月 1 日（**服务 failed**），`live-sampler-sina` 工作日 09:30/13:00，`de152-monitor` 每分钟。**但没有任何一个覆盖 de080 / de059 / slde108** |
| 结论 | **派生表有脚本、无调度**。主表每天在跑，所以「库整体最新到 11-27、派生表停在 11-06」这种现象会一直存在。补数与挂调度必须同一次做完 |

**执行**
1. 用 `de080_ingest_limit_marks.py` 正常回补 `stock_limit_up` / `stock_lianban` / `stock_zhaaban` 至 11-27，**不得手写 SQL 插入**；`daily_market_cap` 走 `de059`、`stock_st_history` 走 `slde108`，同样不得手写。
2. 三张派生表补完后，在 `dsde155.timer` 之后（20:10 左右）挂一个新 timer 调 de080；`de059` / `slde108` 按其原设计频率挂。**挂调度与补数同一批次交付**。
3. 补完对每张表执行 `SELECT MAX(trade_date), COUNT(*)` 并与 `stock_daily` 同日均值比对（`stock_limit_up` 单日通常在 20–200 行区间；`daily_market_cap` 应与 `stock_daily` 单日行数 5,219 接近，偏差 < 1%）。
4. 补更完成后，把三张表的 `MAX(trade_date)` 接入动作 6 的新鲜度检查（前端会自动转「正常」，无需改前端）。

**判据**
- 五张表 `MAX(trade_date)` 均 ≥ 2026-11-27
- `daily_market_cap` 11-27 行数与 `stock_daily` 11-27 行数（5,219）偏差 < 1%
- **`crontab -l` 或 `systemctl list-timers | grep fusion` 中存在派生表补更条目**（当前两者均无）；次日自动更新，不依赖手工执行

---

### 动作 3 · 修非交易日写入（独立一单，与动作 2 并行）

**现状**
- `rt_realtime_poll.py` L204：`trade_date = datetime.now(CST)`，不判交易日。周末照跑，写入 `trade_date=11-28/11-29` 各 2,731 行，`quote_ts` 全是 11-27。
- `market_judgement` 同样存在 `trade_date=2026-11-29`（周日）一行。

**执行**
1. **只读盘点**：导出所有 `trade_date` 落在非交易日、或 `trade_date <> date(quote_ts)` 的行清单（含表名、日期、行数），落 `虚拟团队/流转/交付-非交易日脏行盘点.md`。
2. 经 PM 确认后删除上述行；删前记录各库文件 sha256 与删除行数，删后复算。
3. `rt_realtime_poll.py` 改两处：
   - 交易日判定：以 `trade_calendar` 为准。**该表只存交易日**（4,128 行，`is_open` 全为 1，覆盖 2010-01-04 ~ 2026-12-31），判定方式是"该日期是否存在于表中"——**存在即交易日，不存在即非交易日**，不要写成 `WHERE is_open=1` 后再判空。已核实 11-28/11-29 不在表内、11-30 在表内。
   - 写入前断言 `trade_date == date(quote_ts)`，不等则拒写并告警
4. `market_judgement` 的写入路径同样加交易日判定（游标定位到产出该行的脚本）。
5. 非交易时段（09:15 前、15:05 后）不轮询——11-28 09:25 那次崩溃前空转了 3 小时 CPU。

**明确禁止**：不得把 11-28、11-29 当作"缺失数据"补 —— **这两天是周六周日，本就没有交易数据**。正确处理是清脏行 + 修脚本。

**判据**
- 全库不再存在 `trade_date` 为周末/节假日、或与 `quote_ts` 不同日的行
- 用非交易日试跑，0 行写入且日志有跳过记录
- 用 11-27 试跑，正常写入且 `trade_date == date(quote_ts)`

---

### 动作 4 · 清理 SIM 库脏数据

**现状**（`data/fusiontrader_sim.db.trade_log`，65 行）
- 存在 `exit_date=2026-11-29`（周日）的行
- `sh.600519` 在 11-28 存在两行记录（一行未平仓、一行已平仓）
- `sh.600001` 价格 10.0（疑似老代码/退市标的）

**执行**
1. 只读导出上述异常行清单，标出每行判定依据（周末平仓 / 重复 / 代码失效）。
2. 按 PM 确认结论处理：删除、保留并标注、或移入 `_archive` 表。
3. 在 SIM 库写入路径加校验：`exit_date` 必须是交易日；同一 `(code, entry_date)` 不得重复开仓。

**判据**
- 复盘页「胜率 / 盈亏比」在清理前后数值变化可解释（PM 台账记录两次数值）
- 新增交易无法写入非交易日日期

---

### 动作 5 · 修涨跌家数口径

**现状**：`/api/market/breadth` 用 `SUM(CASE WHEN close > open ...)`，即「收盘 vs 开盘」，属当日振幅方向，不是涨跌幅。

**问题**：低开高走但收盘仍低于前收的票被算成"涨"，涨跌家数系统性偏乐观。这会直接误导"今天赚钱效应好不好"的判断。

**执行**
1. 改为 `close vs prev_close`。**统一只建一张表 `market_snapshot`，主键 `(trade_date, session)`，`session ∈ pre / mid / close`** —— 这是 R2 的口径裁定：R1 在这里写 `market_daily_summary`、UI 侧写 `market_snapshot(trade_date, session)`，两个名字并存会做出两张表。**以 `market_snapshot` 为准，不建 `market_daily_summary`。**

   ```sql
   CREATE TABLE market_snapshot (
     trade_date TEXT NOT NULL,
     session    TEXT NOT NULL CHECK (session IN ('pre','mid','close')),
     up_cnt INTEGER, down_cnt INTEGER, flat_cnt INTEGER,
     limit_up INTEGER, limit_down INTEGER, bomb_rate REAL, max_board INTEGER,
     amount REAL, cyb_amount REAL,
     as_of TEXT,                 -- 该份快照实际取数时点
     coverage INTEGER,           -- 覆盖标的数（午盘必填，日线口径可为 NULL）
     PRIMARY KEY (trade_date, session)
   );
   ```
   - `close` 与 `pre`（上一交易日收盘口径）由日线表算；`mid` 由 `realtime_daily_snapshot` 算，`coverage` 必须写实际只数（约 2,700，**不写 2,731**）。
   - 页面按「当前看哪一天 + 哪个时段」读一行；无该行则空态，**不得用相邻时段顶替**。
2. 若暂不建表，须用 `JOIN` 前一交易日 `stock_daily` 计算，但**必须实测单次响应时间**，超过 2 秒不得上线。
3. 该表同时作为三时段（盘前 / 午盘 / 收盘）的数据基座，`bomb_rate` 与 `max_board` 一并入库（当前接口把这两项硬编码为 0 与 None）。

**判据**
- 任取三个交易日，新口径涨跌家数与同花顺/东财公开数据偏差 < 2%（允许口径微差）
- 页面响应 < 2 秒
- 汇总表行数等于交易日数

---

### 动作 6 · 状态条纳入派生表新鲜度

**现状**：原型 v5 的状态条已有第四项「派生表」（`DATA_STATUS.derivedLimitThrough` / `derivedLimitLag`），但**后端没有任何接口返回这两个值**，页面只能读常量。v5 之前的版本状态条只有三项，都以 `stock_daily` 为准，派生表停更 15 天仍显示正常。

**口径裁定（R2，与 §〇-A 统一）**：状态条第四项**只取涨停三表** `stock_limit_up` / `stock_lianban` / `stock_zhaaban` 的 `MAX(trade_date)` **最小值**，即 `derivedLimitThrough`。理由：它直接决定「涨停 / 跌停 / 炸板 / 连板」四项能不能显示数字，是这个页面唯一的硬依赖。

**R1 此处写的是「取 limit_up / daily_market_cap / stock_st_history 三者最小值」，与 §〇-A 的 `derivedLimitThrough` 定义冲突，作废。** `daily_market_cap` 与 `stock_st_history` **不进状态条**，只在数据资产表里逐表显示自己的 `lag` —— 否则「状态条说落后 6 天、资产表说落后 15 天」会同时出现。

**执行**
1. `/api/data/freshness` 返回 `derivedLimitThrough`、`derivedLimitLag`（口径见 §〇-A）。
2. 前端已就位：`derivedLimitThrough >= dataThrough` 为真才显示涨停类数值，否则一律「未更新」。**不改前端。**
3. 落后超 3 个交易日，状态条该项标黄；`dataStaleWarnDays` 已在 `ui-config.json`。

**判据**
- 接口返回真实 `derivedLimitLag`（当前应为 15），页面状态条第四项显示「派生表 2026-11-06（落后 15 个交易日）」并标黄
- 补更后接口返回 lag=0，页面自动转正常，**不改前端**
- 数据资产表里 `daily_market_cap` / `stock_st_history` 各自显示落后 6 日，与状态条的 15 日不冲突（口径不同、位置不同）

---

### 动作 7 · 接入主力资金流

**表**：`stock_l4_fund_flow_eastmoney`（PROD，192,617 行，最新 **11-27**，18 列）

**执行**
1. 盯盘页个股面板加一行「主力净流入」：`main_net_inflow` 与 `main_net_inflow_pct`，单位换算为「万元」与「%」，涨红跌绿。
2. 选股左栏加一列「主力净流入占比」（`main_net_inflow_pct`）。
3. 无当日数据时显示「—」，不得显示 0。
4. 该表 2026-05-11 起才有数据，早于此的区间不展示该列。

**判据**
- 取 11-27 任一只股票，页面数值与库内 `main_net_inflow` 一致（÷10000 后保留 2 位）
- 无数据日显示「—」

---

### 动作 8 · 风险日历（新建视图 + 个股页区块）

**这是本单最有价值的一项**：五张表全有数据，只是没人接。目标是"买入前一眼看到未来 30 天有什么雷"。

**数据源**

| 表 | 行数 | 取哪一类 | 关键字段 |
|---|---|---|---|
| `stock_disclosure_schedule` | 241,615 | 财报预约披露 | `first_scheduled_date` / `actual_disclosure_date` / `report_period` |
| `stock_yjyg_report` | 105,253 | 业绩预告 | `announce_date` / `forecast_type` / `change_pct` / `forecast_indicator` |
| `stock_xdxr_event` | 51,219 | 除权除息 | `ex_date` / `event_type` / `bonus_total_ratio` / `cash_dividend_ratio` |
| `stock_gdhq_change` | 71,266 | 高管增减持 | `change_date` / `person_name` / `position` / `change_shares` / `avg_price` / `change_reason` |
| `stock_st_history` | 2,499,558 | ST 状态 | `trade_date` / `is_st`（取最新一行） |

**执行**
1. 建视图 `v_stock_risk_calendar`，字段统一为：
   `code, risk_type(披露/预告/除权/增减持/ST), risk_date, summary(一句话), severity(高/中/低), source_table`
2. 严重度规则（写死在视图或后端，不得前端判断）：
   - **高**：`ex_date` 在未来 10 日内；`is_st=1`；业绩预告类型为预亏/预减且 `change_pct < -50`
   - **中**：披露日在未来 10 日内；高管净减持且 `change_shares > 流通股本 0.5%`
   - **低**：其余
3. 个股页新增「未来 30 天风险事件」区块，按 `risk_date` 升序，最多 8 条，超出折叠。
4. 该区块只陈述事实（"11-30 预约披露三季报"），**不得出现"建议回避"类判断**——遵守未放行期不输出研判。
5. 无事件显示「未来 30 天无已知事件」，不得显示空白块。

**判据**
- 任取 3 只股票，风险日历内容与五张表原始数据逐条对应
- 严重度判定全部由后端给出，前端无判断逻辑
- 无事件时显示明确文案而非空白

---

### 动作 9 · 核清融资融券库（只读核查，不接入）

**现状**：`data/store_sys_margin.db` 1.37 GB，5 张表（`sys_margin_market_daily` / `sys_margin_stock_daily` / `sys_margin_stock_pool_daily` / `sys_margin_account_daily` / `sys_margin_stock_daily_hist`），行数与日期范围**本轮未查完**（`COUNT(*)` 全表扫描超时）。

**执行**
1. 逐表查 `COUNT(*)` 与 `MIN/MAX(trade_date)`，用 `LIMIT 1` 抽样看字段。
2. 结论只回答一个问题：**「全市场融资余额 + 个股融资余额」是否完整覆盖到 11-27。**
3. 结果落 `虚拟团队/流转/交付-margin库核查.md`，**本单不做接入**，是否接入由下一单决定。

**判据**
- 报告含每表行数、日期范围、字段清单
- 明确给出「可用 / 部分可用 / 不可用」结论

---

### 动作 10 · 补 `signals` / `selection_results` 的日期维度

**现状**：两表均无 `trade_date`，只有 `ts`（时间戳）。`selection_results` 最新 11-04、`signals` 最新 11-02，且 `selection_results` 只有 16 行。

**执行**
1. 接口层统一按 `date(ts)` 过滤，禁止用 `ts LIKE '%日期%'`。
2. 页面按「无当日数据」处理：显示「最近一次选股：11-04（距今 18 个交易日）」，**不得把 11-04 的结果当作今日候选展示**。
3. 查明这两个模块为何停止产出（`postclose_runs` 最新是什么时候），根因写入交付文档，**本单不修产出链路**，另立单。

**判据**
- 页面明确显示最近一次选股日期
- 接口在无当日数据时返回 `data_date` 字段指向真实日期

---

### 动作 11 · 补 A 档能力（数据源已有，只是没入库）

**背景**：对标 2026 年业界通用数据分层，我们缺的不全是"没有数据源"，有三项目前已有原料、只差入库或聚合。

**执行**
1. **逐笔成交 / 五档盘口**：同步脚本的 `fzline`（分笔线）已在传输范围，但库内无对应表。先只读确认远端 `fzline` 目录的文件覆盖度（多少只股票、多少天），再建 `stock_tick(code, trade_date, ts, price, volume, direction, PRIMARY KEY(code, trade_date, ts))` 与 `stock_l2_snapshot(code, trade_date, ts, bid1..bid5, ask1..ask5, PRIMARY KEY(code, trade_date, ts))`。**入库量级大，必须先测算单日体积再决定保留天数。**
2. **强势 / 次新 / 一字板池**：建视图，不新增数据源。规则写死在视图里：
   - 强势：`stock_limit_up.lianban >= 2`
   - 次新：`stock_meta.ipo_date` 距今 ≤ 60 个交易日
   - 一字板：`stock_daily.open = high = low = close` 且当日涨停
3. **板块 / 概念资金流**：建视图，用个股 `stock_l4_fund_flow_eastmoney` 按 `stock_industry`（通达信一级）与 `concept_membership` 聚合，输出 `(trade_date, block, net_inflow, net_inflow_pct)`。

**判据**
- 三个视图可查询，单次响应 < 1 秒
- 逐笔表建表前完成体积测算报告，PM 确认保留策略后再入库
- 板块资金流某日各板块净流入合计与个股合计偏差 < 1%（口径自洽）

---

### 动作 12 · 补 B 档能力（需新增数据源）

**优先只做前两项，后两项另行评估。**

1. **限售解禁（最高优先）**：建 `stock_unlock(code, trade_date, volume, ratio, holder_type, source_tag)`，接入东财/同花顺解禁日历，回补近 12 个月 + 未来 6 个月。**建表后，`server.py` L610 的解禁事件自动生效**（现因表不存在被 `except` 吞掉，个股页永远不显示解禁）。
2. **停复牌**：建 `stock_suspend(code, trade_date, suspend_type, reason, resume_date)`，接入交易所公告。**同时修正选股链路：停牌股不得进入候选池。**
3. **集合竞价**：新增 09:25 采集时点，落 `stock_auction(code, trade_date, auction_price, auction_volume, auction_amount)`。需先确认东财/腾讯竞价接口可用性与限频。
4. **公告（巨潮）**：只存 `(code, notice_date, title, category, url)`，**不做正文 NLP**。优先级最低，可延至下一单。

**判据**
- `stock_unlock` 建表并有数据后，个股页解禁事件可见且与源站一致
- 停牌股不出现在候选池
- 竞价数据在 09:26 前可查（若做）
- 公告表可查最近 30 天标题

---

### 动作 13 · 分钟线：先定性，再决定是否开启入库（R2 新增）

**现状（实测）**
- `store_str_minute_history.min_bar` 最新 **2026-11-09**，落后 **14 个交易日**（缺 11-10 ~ 11-27）。
- 历史区间 2024-11-12 ~ 2026-11-09，行数约 3.7 亿（5m 1.99 亿 + 1m 1.80 亿），覆盖全市场（含指数、北交所）。
- `sync_state` 的 `5m` / `1m` 两行同样停在 11-09。
- **根因不是「没有定时任务」**：`dsde155.timer` 每天 20:00 在跑，但 `config/dsde155/dsde155_update.yaml` 的 `minute.policy=detect_only`、`source.incremental_import=false` —— **每天只检测本地 `.lc1/.lc5` 文件新鲜度，不写 `min_bar`**。设计注释写明理由是「避免与手动全量灌入、实时采样双写冲突」。

**这一步先不要动手改配置。** 先回答一个问题：**页面要不要依赖分钟线？** 现有四页签（市场 / 盯盘 / 回测 / 数据）里，K 线走 `stock_daily` 日线，**没有任何一处依赖 `min_bar`**。所以本条的真实影响是「资产台账上有一个红格」，不是「页面缺功能」。

**执行**
1. 只读：查看 `data/dsde155/minute_status_check.json`（若不存在则 `python scripts/dsde155/dsde155_main.py --minute-check` 生成一次），确认本地 `.lc1/.lc5` 文件本身是否已同步到 11-27。
   - **若本地文件已到 11-27** → 只是没入库，属策略问题。
   - **若本地文件也停在 11-09** → 是同步链路问题，先修同步（`sync_tdx_to_ubuntu_v2.ps1 -Scope daily` 是否包含 `fzline` / `minline`）。
2. 把上面结论写成一句话交 PM：**「文件在不在、差多少、要不要开」**。
3. 由**守门人裁定**是否把 `minute.policy` 切为 `incremental_import`、`incremental_import: true`。**未裁定前不得改配置。**
4. 裁定为「开」→ 回补 11-10 ~ 11-27 + 挂 timer（可挂在 dsde155 之后）；裁定为「不开」→ 在 `ui-config.json` 与《原型版本记录》登记「分钟线不纳入本期」，资产表红格保留（如实反映）。
5. 无论开不开，**前端资产表已如实显示「停更 14 个交易日」，不需要改前端。**

**判据**
- PM 手上有一句明确定性：「本地文件到 X 日，min_bar 到 11-09，差 N 天，开 / 不开」
- 若开：`min_bar` 的 `MAX(trade_date)` ≥ 2026-11-27，且次日自动更新
- 若不开：页面依赖清单里明确没有 `min_bar`，且此项在台账中标注「本期不做」而非「待办」
- **任一情况下都不得为了让红格变绿而手写 SQL 插入分钟数据**

---

## 三、优先级与依赖

| 序 | 动作 | 依赖 | 是否独立单 |
|---|---|---|---|
| 1 | 动作 1 修 0 值语义 | 无 | **是（最先）** |
| 2 | 动作 3 非交易日写入 | 无 | 是 |
| 3 | 动作 2 派生表补更 | 动作 1 完成后才有意义（否则补完也看不见） | 是 |
| 4 | 动作 4 SIM 脏数据 | 无 | 并入动作 3 |
| 5 | 动作 5 涨跌口径 | 动作 2 的汇总表 | 并入动作 2 |
| 6 | 动作 6 状态条 | 动作 2 完成 | 并入 UI 单 |
| 7 | 动作 7 资金流 | 无 | 并入 UI 单 |
| 8 | 动作 8 风险日历 | 动作 2（st_history 需补到 11-27） | 独立单 |
| 9 | 动作 9 margin 核查 | 无 | 独立单（只读） |
| 10 | 动作 10 日期维度 | 无 | 并入 UI 单 |
| 11 | 动作 11 A 档（逐笔/强势池/板块资金流） | 动作 2（涨停表需先补更） | 独立单 |
| 12 | 动作 12 B 档（解禁/停复牌/竞价/公告） | 无 | 独立单，**解禁 + 停复牌先做** |
| 13 | 动作 13 分钟线定性 | 无 | 独立单（只读 + 守门人裁定），**可最后做，不阻塞上线** |

**动作 1 必须先于 UI 单结案**：它决定页面是显示错数字还是显示"数据未更新"。其余可与 UI 并行。

**动作 6 与 UI 单同一批交付**：前端 v5 已就位，缺的只是 `/api/data/freshness`。接口一上，状态条与资产表立即变真。

---

## 四、验收（逐条过，缺一不结案）

1. 派生表未补更时，`/api/market/breadth` 的 `limit_up` 为 `null`、`data_completeness=stale`，前端显示「数据未更新至 11-06」
2. `stock_limit_up` / `lianban` / `zhaaban` / `daily_market_cap` / `stock_st_history` 的 `MAX(trade_date)` 均 ≥ 2026-11-27
3. 全库无 `trade_date` 为周末/节假日、或与 `quote_ts` 不同日的行
4. 涨跌家数改用 `close vs prev_close`，与公开数据偏差 < 2%，响应 < 2 秒
5. 状态条第四项「派生表」可见，落后时标黄
6. 资金流数值与库内一致，无数据日显示「—」
7. 风险日历五类事件可查，严重度由后端给出，无事件有明确文案
8. SIM 库无周末平仓、无重复开仓
9. margin 库核查报告已出
10. 全程未使用 SLIM 库、未按需扫 MIN（87 GB）
11. 三个视图可查、响应 < 1 秒；逐笔表完成体积测算后再入库
12. `stock_unlock` 建表后个股页解禁事件可见；停牌股不进候选池
13. **`/api/data/freshness` 返回真实 `derivedLimitLag`（当前 15），且 `GET /api/data/assets` 由 `v_data_asset_freshness` 驱动、固定 13 行、含 `latest`/`lag`**
14. **分钟线有明确定性结论并落台账**（开 / 不开写清楚，不留「待查」）
15. 全程未改前端；v5 的 `sha256 b1988677…` 在所有交付后仍可复现

---

## 五、落点与取号

- 台账自 **PM-768** 起，逐动作取号；动作 1、2、3、8、9、13 各占一号（其余并入 UI 单或动作 2）
- 交付物落 `虚拟团队/流转/交付-*.md`，按新机制（任务表 + 流水）追加
- 涉及删行写库的（动作 3、4），**必须先备份库文件并记录删前删后 sha256 与行数差**，作为台账证据
- 本单不判 gate、不触 OOS、不升 admission
- 所有结论性判断（严重度、口径、可用性）由本单产出，**前端不得自行计算**
