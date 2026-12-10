# 交付：DS-DEV-291 · live 实盘接口（后端）+ 前端实盘页接线

任务对应：DS-DEV-291（索引 #611）· 派单 PM-1240 · R11 预取 DS-QA-261 · 结案预取 PM-1242
线别：系统线（后端只读接口 + 前端实盘页）
基线：在 DS-DEV-290 最终构建之上增量；086R/087/290 成果未回退（二级菜单 80/80）。

## 一、改动文件（git 工作区未提交）

| 文件 | 改动 |
|---|---|
| `web/server.py` | 新增 `LIVE_DB`、`live_ro()`（URI mode=ro + PRAGMA query_only）与 4 个接口：`GET /api/live/trades|positions|equity|cash-flow`；未改任何写路径 |
| `web/src/api.ts` | 新增 live 类型（LiveTrade/LivePosition/LiveEquity/LiveCashFlowItem）与 4 个方法 |
| `web/src/components/WatchView.tsx` | 实盘三页改读 live：`pos` 未平仓聚合 + 账户权益卡片；`attr` live 权益/持仓结构/敞口；`trade` live 433 笔成交 + 资金流水 + SIM 分区说明；待核行动作、红线 caption |
| `web/src/components/BacktestView.tsx` | 模拟盘页新增「模拟成交（SIM · 旧模拟数据）」表（61 笔），与 live 分隔 |
| `web/evidence_291_live.mjs`（新增） | E1~E4 取证脚本（接口 + 真实点击） |

## 二、接口（只读 live 库）

- `GET /api/live/trades` → live_trade 全字段，433 笔，`ORDER BY trade_date, trade_time, id`；含 `align_status`（aligned / code_unmapped 等）。
- `GET /api/live/positions` → `COALESCE(stock_code, stock_name)` 分组，`SUM(买入qty)−SUM(卖出qty)>0`；返回数量、成本均价（买入金额/买入数量）、首次买入、最后成交、match_status；单票市值/浮盈亏 `null`（无现价源，UI 显「—」）。
- `GET /api/live/equity` → live_equity_snapshot 最新 1 期（total_asset 15906.45 / market_value 3986.0 / available_cash 11920.52 / unrealized_pnl -314.97 / initial_capital 5005.0）。
- `GET /api/live/cash-flow` → live_cash_event(161) + live_transfer(67) 合并 228 行，保留 kind/date/time/type/item/amount/note。
- 每个响应带 `caption` 红线文案：`数据源：用户实盘记录（live 库只读）· 复权对齐见 live_trade.align_status · SIM 模拟数据不混入`。

## 三、前端

- 实盘›持仓：总资产/现金/持仓市值/持仓数/浮动盈亏/初始资金 6 卡（账户级 snapshot），未平仓 3 行（澳洋顺昌 500 待核、中顺洁柔 300、康强电子 200）；已匹配行点击→个股抽屉 5 页签；待核行→「代码待核」说明抽屉（不猜 code）。
- 实盘›交易与监控：live 433 笔分页表（时间/方向/代码名称/价格/数量/金额/对齐），aligned 行→个股抽屉；`code_unmapped` 行→待核说明；右侧资金流水（161/67）与 SIM 分区卡（61 笔，跳转模拟盘）。
- 实盘›盈亏与风险：live 权益 6 格 + 持仓结构饼（成本口径）+ 风险敞口（成本口径）；已实现盈亏/净值曲线因 live 仅 1 期快照、无逐笔盈亏字段，如实「—」并注明，未用 SIM 填充。
- 回测验证›模拟盘：新增 SIM 成交表 61 笔（开仓日/方向/代码/开仓价/净盈亏/执行状态），标注「不与 live 实盘混」。

## 四、验收自测

| 判据 | 结果 | 证据 |
|---|---|---|
| E1 四接口 + 只读 | PASS | 4 接口 200：433/3/1/228；`live_db_readonly.log`：live md5 `32c10075…` 前后一致、mtime 未变、`PRAGMA query_only` 写被拒（attempt to write a readonly database）；PROD `848a6647…`/SIM `6010fd01…` 未变 |
| E2 实盘读 live | PASS | 持仓 3 行、总资产 ¥15906.45；交易页「433 笔」；12 行/页渲染 |
| E3 SIM 分离 / 待核 / caption | PASS | 模拟盘页 SIM 61 笔独立表；交易/持仓表含「代码待核」；页面 caption 含「live 库只读」「SIM 模拟数据不混入」 |
| E4 build + 交互 + console | PASS | `npm run build` EXIT=0；aligned/已匹配行→抽屉 5 页签；待核行→说明抽屉；console/pageerror=0；086R 二级菜单 80/80 OK、BAD=0 |
| 取证 | PASS | `data/dsdev291/`：build.log、interaction.log/json（16/16）、live_db_readonly.log、verify_086r.log、E2/E3/E4 截图 |

脚本：`node evidence_291_live.mjs ../data/dsdev291` → `SUMMARY total=16 pass=16 fail=0`。

## 五、三必答声明

数据口径声明：（本轮是否动过数据清洗/填充逻辑？动了什么、是否打标记）
未动数据清洗/填充逻辑，未写库、未改任何数据集、未造数、未打标记（无新增标记字段）。live 库经 URI `mode=ro` + `PRAGMA query_only` 只读访问，本单全程只读：live md5 `32c10075…` 前后一致、mtime 未变（`data/dsdev291/live_db_readonly.log`：query_only 连接实测读 ok=433、写被拒 `attempt to write a readonly database`）；PROD `848a6647…`、SIM `6010fd01…` 指纹未变。缺失值（单票市值/浮盈亏、已实现盈亏/净值曲线）一律显「—」，未填 0、未用 SIM 补。

指标来源声明：（本轮是否动过指标计算？盘后与实时是否已同步？是否走 indicators/）
未动既有指标计算、未新增指标口径、未改盘后/实时口径，未走 `indicators/`。实盘页数值均为 live 库既有记录的呈现层聚合：trades 433 笔原样取数（`ORDER BY trade_date, trade_time, id`）；positions 未平仓按 trades 聚合（`COALESCE(stock_code, stock_name)` 分组、`SUM(买入qty)−SUM(卖出qty)>0`、成本均价=买入金额/买入数量）；equity 读 `live_equity_snapshot` 最新 1 期；cash-flow 为 `live_cash_event`(161)+`live_transfer`(67) 合并 228 行。持仓结构饼与风险敞口为成本口径的呈现层汇总，非新指标。

未成交/未执行记录：（涉及回测或信号时，是否有信号触发但未成交；逐条列出，不假设成交）
本单为后端只读接口与前端接线，不产生信号、不执行交易、不回测撮合，无「信号触发但未成交」记录。live 成交 433 笔原样呈现，未假设成交、未补数；对齐状态按 `live_trade.align_status` 原样标注（aligned / code_unmapped），`code_unmapped` 行显「代码待核」、不猜 code。SIM 模拟成交 61 笔在「回测验证›模拟盘」独立呈现并标注「不与 live 实盘混」，其执行状态沿用 #609/#290 既有口径未改。

## 六、口径与开放问题（需契约/PM 裁定）

1. **positions 口径冲突（PM-1246 已裁定 A）**：以 trades 聚合为准，positions 的市值/浮盈亏字段留空待 #610 契约确认；契约到账后追查口径对齐。原冲突描述：按派单公式实算 3 只未平仓（澳洋顺昌 500 / 中顺洁柔 300 / 康强电子 200），而 live_equity_snapshot（2026-11-30）只有「康强电子 200 股、成本 21.47、浮亏 -314.97」。我按派单公式实现并如实并列展示账户快照，**未把两者强行对齐**；DS-DE-292 契约到账后若定「以快照为准」，positions 需改为快照单持仓或加对账说明。
2. **成本差异**：positions 成本均价=买入金额/买入数量（康强电子 18.38），snapshot.position_cost=21.47（可能含费用/不同口径）——契约需明确。
3. **单票市值/浮盈亏**：live 库无现价源，按红线显「—」，未读 PROD 行情（E1 要求 PROD 零触碰）。
4. **DS-DE-292 未到**：索引 #610 仍「已派发」，本次按派单 §二内联字段实现；契约若有字段增删，改动点集中在 server.py live 四函数与 api.ts 类型。
5. **290 断言变更**：290 的 J2c「交易记录首行→个股抽屉」与 J2c2「结算弹窗」基于 SIM 数据；291 后交易页为 live（首行为待核、无结算弹窗），该两条被本单取代，其余 290 断言不回归（本轮实测：J1a/J2a/J2b/J1b 通过；交易行 aligned→抽屉通过）。

## 七、边界

- 未写 live/PROD/SIM 库；未改数据、未造数、缺失「—」；未 commit/push；未改台账/索引/流水/角色文件。
- 服务已重启加载新后端与 dist（8788 HTTP 200）。

## 八、台账取号自证

`grep "^## 回合 DEV-" 虚拟团队/05-台账.md` 末条 DEV-072（DS-DEV-076）→ 本单应取 **DEV-073**（290 的登记回合为 PM-1226，未占用 DEV 号；由 PM 登记，开发不写）。

产出会话：开发（本会话） · 2026-12-10
