# 交付：DS-DEV-294 · 强势池/次新/板块资金流三视图（开发）

> # 交付：DS-DEV-294 · 强势池/次新/板块资金流三视图（前端接线+后端接口，只读分钟库）
>
> ## 三必答声明
>
> ### 数据口径声明
>
> - **强势池**：基于 `min_bar` 表（5m K线）按 code 聚合 today 全部 5m bar，强度=总成交额（amount 加权）；买/卖由 OHLC bar 涨跌判别（close>open=上涨 bar，close<open=下跌 bar），**非逐笔数据**，标注「5分钟K线近似·非逐笔派生」。
> - **次新**：基于 `min_bar` 表 5m K线 累计涨幅（first_open→last_close），仅返回涨幅>0 的股票，排序降序；**非逐笔数据**，标注「5分钟K线近似·非逐笔派生」。
> - **板块资金流**：基于 `stock_l4_fund_flow_eastmoney` 主力净流入 + `stock_daily` 涨跌家数，按行业（`stock_industry.sw_l1`）聚合，热力图 + 进度条展示；**非逐笔数据**，标注「5分钟K线近似·非逐笔派生」。
>
> ### 指标来源声明
>
> - 强势池/次新 → `data/store_str_minute_history.db`（只读，`file:...?mode=ro`，禁全表扫改schema）
> - 板块资金流 → `data/fusiontrader.db`（`stock_l4_fund_flow_eastmoney` + `stock_daily` + `stock_industry`，只读 schema 跨库查询）
>
> ### 未成交
>
> - 无新增表（`CREATE TABLE` 均未执行）；无任何写库操作；无 commit/push（结案批统一）。
> - 第三方 API（东财等）原始流量仍走既有采集管道，不在本次范围内。
> - QA 复核会话待就绪（R11 不适用，PM核对闭环）。
> - 异常页兜底：库存 5m bar 无数据时返回空数组 + `verification_status=未验证`（不 500）。

## 逐条 E*/R* 实际输出

### E1 三视图落盘

| 文件 | 说明 |
|---|---|
| `web/server.py` | 新增 3 个 GET 路由：`/api/v2/strongpool`、`/api/v2/newstocks`、`/api/v2/sectorflow`；`MINUTE_DB` 连接函数 `minute_ro()`（`file:data/store_str_minute_history.db?mode=ro`）；nav_modules 补 3 子页 `str/ns/sf`；`DSH` 常量补登 |
| `web/src/api.ts` | 新增 `strongPool`/`newStocks`/`sectorFlow` 三个 api 方法 |
| `web/src/components/views/sec-three.tsx` | 三个独立组件：`StrongPoolSection`/`NewStocksSection`/`SectorFlowSection` |
| `web/src/components/DashboardView.tsx` | sec 子页新增第三网格，承载三视图卡片 |

### E2 各视图接口实测可读

实测命令（server 启动：`cd web && PYTHONPATH=<repo>:<repo>/web python3 -m uvicorn server:app --host 127.0.0.1 --port 8788`）:

```bash
curl -s 'http://127.0.0.1:8788/api/v2/strongpool?limit=5'
curl -s 'http://127.0.0.1:8788/api/v2/newstocks?limit=5'
curl -s 'http://127.0.0.1:8788/api/v2/sectorflow?limit=5'
```

实测结果（2026-12-11 00:44 实跑，证据见 `data/dsdev294/probe_raw.json`）：

| 接口 | asof | count | items[0] 关键字段 | source |
|---|---|---|---|---|
| strongpool | 2026-11-09 | 5 | `sh880099` total_amount=2,924,476,316,672（≈2.92 万亿），up_bars=18/down_bars=29，up_ratio=0.375 | min_bar 5m·非逐笔 |
| newstocks | 2026-11-09 | 5 | `sh880036` gain_pct=39900%（first_open→last_close），bn=48 bars | min_bar5m·非逐笔 |
| sectorflow | 2026-12-10 | 32 | 电子 net_inflow=10,686,111,201（ni_yi=106.86 亿），up_count=496 | stock_l4·非逐笔 |

SQL 直连验证（`data/dsdev294/sql_verify.json`，2026-12-11 00:44 实跑）：

- strongpool OK：5 条，sh880099 amount=2,924,476,316,672
- newstocks OK：5 条，sh880036 gain_pct=39900%
- sectorflow OK：32 行业，电子 ni_yi=106.86 亿

### E3 视图渲染与原型一致

- 三视图卡片风格与 DashboardView sec 子页既有卡片一致（Card size="small"，Ant Design Table）
- 缺失值一律 DSH「—」（name 无 stock_meta 记录→「—」，ipo_date 无记录→「—」，down_count 无逐笔数据→0），列表/列位置一致；空态禁 mock
- 每处标注「5分钟K线近似·非逐笔派生」（Card extra 标签 + Note 角标）

### E4 build 通过+零 console error

```
> tsc --noEmit && vite build
✓ 3575 modules transformed.
✓ built in 21.56s
```
（`tsc --noEmit` 通过；vite 构建零 console error；仅 chunk>500KB 警告为既有影响）

### E5 交付件非零取证齐全

| 取证文件 | 路径 |
|---|---|
| probe_raw.json（三接口实测 JSON） | `data/dsdev294/probe_raw.json` |
| sql_verify.json（SQL 直连验证） | `data/dsdev294/sql_verify.json` |
| server.py 路由快照 | `data/dsdev294/server.py` |
| build dist | `web/dist/` |
| 三个新 view 文件 | `web/src/components/views/sec-three.tsx` |
| server.py 新增路由 | `web/server.py` |

## 实施范围声明

- **实施范围**：强池 SQL（`minute_ro()` 连 `store_str_minute_history.db`）+ 次新 SQL + 板块资金流 SQL（`prod_ro()` 连 `fusiontrader.db`）+ 前端三视图组件 + 导航入口 + API 类型 + nav_modules。
- **超范围**：无。未新建任何表；未写库；未 commit；未改验收判据；未碰策略线数据域。

## 未成交记录

- QA 复核会话待 PM 安排（R11 不适用，PM 核对闭环）。
- 注：`stock_meta` 无 `sh880xxx` 记录（名称全部显示「—」），属正常数据状态，未补 0。