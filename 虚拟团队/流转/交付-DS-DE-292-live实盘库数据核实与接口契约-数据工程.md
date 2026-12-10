# 交付：DS-DE-292 · live 实盘库数据核实 + 接口数据契约

## 任务目标
为 UI 实盘接线（DS-DEV-291 / #611）产出**数据契约**：live 库七表只读核实 + 四接口字段映射 + 10 只未匹配股口径 + 红线 caption 文案。纯文档只读，零代码、零写库。

## E1 七表只读核实报告（mode=ro URI 实查，与顾问口径对账）

| 表 | 行数 | 关键字段 | 核实结论 |
|---|---|---|---|
| live_trade | 433 | id/trade_seq/src_row/trade_date/trade_time/direction/stock_name/stock_code/price/quantity/amount/fee/evidence_shots/note/sync_key/src_sha256/calendar_is_open/bar_exists/close/adj_factor/align_status | 买入 252 笔/68,400 股（2015-05-06~2026-10-28）；卖出 181 笔/67,950 股（2015-07-06~2026-10-23）。与顾问口径一致 ✅ |
| live_cash_event | 161 | id/src_row/event_type/event_date/event_time/item/stock_code/amount/note/sync_key | 6 类：红利 40/股息税 45/证券转银行 41/银行转证券 26/送股 5/其他 4 |
| live_transfer | 67 | id/src_row/transfer_date/transfer_time/transfer_type/amount/source/note/sync_key | 银行转证券 26 + 证券转银行 41 |
| live_equity_snapshot | 1 | snapshot_date/total_asset/market_value/available_cash/withdrawable_cash/tplus0_cash/position_name/position_qty/position_cost/unrealized_pnl/initial_capital/source_note | 唯一行：2026-11-30，total_asset=15,906.45，unrealized_pnl=-314.97，康强电子 200 股 |
| live_stock_map | 60 | stock_name/stock_code/db_name/match_status/trade_count/first_date/last_date/evidence | 50 matched + 10 unmatched |
| live_meta | 9 | key/value | src_file=股票交易记录_去重.xlsx、src_sha256、build_at 2026-12-02、433/161/67/50/10、账户=东吴证券 5738 |
| live_dividend_share | 12 | id/src_row/event_type/event_date/item/amount/keyword/shares/record_kind/matched_text | 送股/红利配套 |

**差异与口径说明（对账差异全部登记）**：
1. `align_status` 三态：aligned 352 / code_unmapped 80 / date_not_in_calendar 1（中国中冶 sh.601618，2017-02-25 周六非交易日，close/adj_factor=NULL）。
2. `adj_factor` NULL=95、close NULL=81（= code_unmapped 80 + date_not_in_calendar 1；另 14 行 aligned 但 adj_factor NULL，close 在位——复权因子缺不影响 close 现值展示，市值口径不受阻）。
3. **amount 符号口径**：买入 amount<0（资金流出）、卖出 amount>0（资金流入），fee 恒正。聚合计算须取绝对值。
4. **live_transfer 与 live_cash_event 转入转出 67 行完全重复**（(event_date,event_type,amount) 精确重叠 67/67，ce-only=0/tr-only=0）→ cash-flow 合并视图**必须去重**，以 live_cash_event 为主表、live_transfer 作证据交叉校验，合并后唯一 161 行。
5. **康强电子成本口径差**：派生买入均价=25,732/1,400=**18.3586**；App 资产页 position_cost=**21.47**（2026-11-30 快照）。两口径并存，UI 须注明。
6. **派生持仓 vs App 快照差**：派生未平仓 3 组（含中顺洁柔 300 股，2015 买入未卖）；App 快照仅列康强电子 1 组。positions 端点按派生口径展示，账户级快照单独走 equity 端点。

## E2 四接口数据契约（供 DS-DE-291 实现）

### GET /api/live/trades
- SQL：`SELECT * FROM live_trade ORDER BY trade_date, trade_seq`（全 21 字段透传，不做聚合）
- 字段映射：UI「日期」←trade_date｜「时间」←trade_time｜「代码」←stock_code（NULL→名称+「代码待核」）｜「名称」←stock_name｜「方向」←direction（买入/卖出）｜「价格」←price｜「数量」←quantity｜「金额」←amount（符号口径见 E1-3，UI 展示绝对值或按流入/流出着色）｜「费用」←fee｜「对齐状态」←align_status
- 样本行：`2015-05-06 | 11:26 | 买入 | 澳洋顺昌 | code=NULL | 10.00 | 500 | -5005.00 | fee=5.00 | code_unmapped`

### GET /api/live/positions（当前持仓口径=买入累计−卖出累计>0）
- 聚合 SQL 口径：`GROUP BY stock_code`（code 为 NULL 的 10 只未匹配股按 stock_name 分组、code 输出 null），`net_qty = SUM(买入quantity) − SUM(卖出quantity)`，`net_qty > 0` 才进持仓
- **成本**=买入均价 = `SUM(买入(-amount)) / SUM(买入quantity)`（绝对值口径）
- **市值**=close 现值 × net_qty；close 取该 code 最后一个 `align_status='aligned' AND close IS NOT NULL` 交易日的 close（复权对齐在位）；无 close → 市值=null，UI 显示「市值待核」
- **浮动盈亏口径（明确裁定）**：`live_equity_snapshot.unrealized_pnl` 为**账户级单行**（2026-11-30，-314.97），源数据无单票分摊依据，**不可按票分摊**。裁定：positions 端点**不展示单票盈亏**；账户级浮动盈亏仅 `/api/live/equity` 展示。如前端需要单票参考值，只能以「市值−成本市值」派生并标注「派生口径·非源数据」，且不得与 equity 快照混算
- 实测派生持仓 3 组：澳洋顺昌（代码待核）500 股、sz.002119 康强电子 200 股（close 20.25，市值 4,050）、sz.002511 中顺洁柔 300 股（close 10.95，市值 3,285）
- caption 必带：「持仓由交易记录推算，与券商 App 资产页口径可能不同」

### GET /api/live/equity
- SQL：`SELECT * FROM live_equity_snapshot`（13 字段全透传，单行）
- 字段映射：总资产←total_asset｜市值←market_value｜可用资金←available_cash｜可取现金←withdrawable_cash｜T+0 现金←tplus0_cash｜持仓名称←position_name｜持仓数量←position_qty｜持仓成本←position_cost（App 口径）｜浮动盈亏←unrealized_pnl（账户级）｜初始资金←initial_capital｜快照日←snapshot_date｜来源←source_note

### GET /api/live/cash-flow（live_cash_event + live_transfer 合并视图）
- **去重规则**：live_transfer 67 行与 live_cash_event 转入转出完全重复 → 以 live_cash_event 为主表全量 161 行，live_transfer 仅作证据字段（source 标注「App核对」），不重复输出
- 字段映射：日期←event_date｜类型←event_type（6 枚举：红利/股息税/银行转证券/证券转银行/送股/其他）｜金额←amount（银行转证券>0、流出<0）｜股票←stock_code（红利/股息税/送股有值）｜备注←note
- 视图建议 SQL：`SELECT event_date, event_type, amount, stock_code, note, 'cash_event' AS src FROM live_cash_event UNION ALL SELECT transfer_date, transfer_type, amount, NULL, note, 'transfer' FROM live_transfer WHERE NOT EXISTS（同键已在 cash_event）——实现层按主表口径输出 161 行即可

## E3 10 只未匹配股（映射不到 → UI「代码待核」，禁猜 code）

| 名称 | 交易笔数/股数 | 精确匹配 stock_meta.name | 模糊匹配 | 结论 |
|---|---|---|---|---|
| 华西能源 | 5/3,200 | 0 命中 | 0 命中 | 代码待核 |
| 国风塑业 | 2/1,000 | 0 命中 | 0 命中 | 代码待核 |
| 宝馨科技 | 3/2,000 | 0 命中 | 0 命中 | 代码待核 |
| 庞大集团 | 21/13,400 | 0 命中 | 0 命中 | 代码待核 |
| 春兴精工 | 2/200 | 0 命中 | 0 命中 | 代码待核 |
| 洲际油气 | 4/1,000 | 0 命中 | 0 命中 | 代码待核 |
| 澳洋顺昌 | 25/10,900 | 0 命中 | 0 命中 | 代码待核（且派生净持仓 500 股，进 positions 待核组） |
| 皇庭国际 | 6/4,800 | 0 命中 | 0 命中 | 代码待核 |
| 达华智能 | 10/3,400 | 0 命中 | 0 命中 | 代码待核 |
| 龙蟒佰利 | 2/200 | 0 命中 | 0 命中 | 代码待核 |

尝试证据（本会话实查，read-only）：① PROD `stock_meta.name` 精确匹配 10/10 全 miss；② 双向模糊（包含匹配）0 命中；③ 次级源 `stock_lhb_detail.name` 精确 0 命中。10 只均为历史记录名称（更名/退市后当前名称库无此名，如龙蟒佰利→龙佰集团、国风塑业→国风新材），**不猜 code**，UI 统一显示「代码待核」。映射修复需用户提供代码或历史名称库，另立口径。

## E4 红线 caption 文案（供前端空态/口径标注）

1. 数据源 caption（trades 页眉）：**「数据源：用户实盘记录（东吴证券 5738）·共 433 笔·复权对齐」**
2. 持仓口径 caption（positions 页眉）：**「持仓由交易记录推算（买入累计−卖出累计>0）·与券商 App 资产页口径可能不同」**
3. 代码待核 caption（trades/positions 单元格）：**「代码待核」**（灰字，不猜代码）
4. 市值待核 caption（positions 无 close 行）：**「市值待核（无复权对齐收盘价）」**
5. equity 页眉：**「账户级快照 2026-11-30（App 资产页）·浮动盈亏为账户级，不按票分摊」**
6. cash-flow 页眉：**「资金流水 161 行（转入/转出/红利/股息税/送股）·与转账记录已去重」**

## 验收门槛
- E1 ✅ 七表只读核实报告（上表，顾问口径对账一致，6 项差异/口径全部登记）
- E2 ✅ 四接口契约（字段映射表 + positions 聚合口径 + equity 账户级不分摊裁定）
- E3 ✅ 10 只清单+三层尝试证据（精确/模糊/次级源全 0 命中）
- E4 ✅ 红线 caption 文案 6 条
- E5 ✅ 交付件落盘（本件）

反向门槛核验：R1 只读零写库（mode=ro URI，全程未写）；R2 未猜 code/未造数；R3 未触达 live 库外数据写操作（对照 PROD 仅只读查询名称库）；R4 差异全部对账登记；R5 无并发写窗口（本单无写库）。

## 三必答
数据口径声明：本单产出为**接口契约文档**（数据字段映射+聚合口径），非新数据指标；数据源=fusiontrader_live.db 七表（用户实盘记录去重 xlsx 入库，src_sha256 03b3970a…在 live_meta）。
指标来源声明：positions 聚合口径（买入累计−卖出累计>0、成本=买入均价、市值=close 现值）系派生口径，来源 live_trade 实查计算；equity 浮动盈亏为 App 资产页账户级快照直读，不分摊。
未成交：本单无交易、无写库、无代码改动；仅只读核实+文档产出，live 库 mtime 不变（208,896 B，12-02 01:10）。

## R7 追加
依据 `05-公共条款.md` 第 10 章/4 门：交付件=`虚拟团队/流转/交付-DS-DE-292-live实盘库数据核实与接口契约-数据工程.md`。

*数据工程 · 2026-12-10 · DS-DE-292 · PM-1240*
