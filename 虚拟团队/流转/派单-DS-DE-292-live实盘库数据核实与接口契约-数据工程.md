# 派单：DS-DE-292 · live 实盘库（fusiontrader_live.db）数据核实 + 接口数据契约

> **单号**：DS-DE-292｜**索引**：#610｜**立单回合**：PM-1240｜**结案预取**：PM-1241
> **派发角色**：PM｜**承接角色**：数据工程
> **任务性质**：只读核实 + 数据契约（纯文档·无代码/写库）｜**优先级**：P0｜**立单时间**：2026-12-10
> **上游来源**：外部顾问《全量核查-问题与解决方案-数据完备与业界交互-给PM-2026-12-10.md》§一（P0-1 数据侧）

## §零 前置状态核实
- 索引实行：#603/#602 已结案（12-10）；#609 DS-DE-291 执行中（写库串行纪律仍适用）；live 库 `data/fusiontrader_live.db` 实查存在（208,896 B，12-02 01:10）。
- 顾问实查口径（PM 已复核）：live_trade 433 笔（买入252/卖出181，2015-05~2026-10）/ live_cash_event 161 / live_transfer 67 / live_equity_snapshot 1 / live_stock_map 60（50 matched + 10 unmatched）/ live_meta 9；复权对齐字段（adj_factor/close/align_status）在位。
- 三源一致：顾问实查 + 库存在 + 用户 xlsx（股票交易记录_去重.xlsx）口径一致。

## §一 任务目标
为 UI 实盘接线（DS-DEV-291）产出**数据契约**：live 库只读核实 + 接口字段映射 + 10 只未匹配股处理口径 + 红线 caption 文案。不写代码、不写库。

## §二 范围（白名单·只读）
1. 只读核实 live 库七表（mode=ro URI 或 query_only）：行数/字段/样本抽查（live_trade 433 笔按 direction 分组、date 范围；live_equity_snapshot 1 行字段；live_stock_map 10 只 unmatched 明细）。
2. 产出接口数据契约（文档，供 DS-DEV-291 实现）：
   - `GET /api/live/trades`：live_trade 全字段 SELECT ORDER BY trade_date；字段映射：代码/名称→stock_code/stock_name（经 live_stock_map）、买/卖→direction、日期→trade_date、价格→price、数量→quantity、金额→amount、费用→fee。
   - `GET /api/live/positions`：**当前持仓口径=该 code 买入累计−卖出累计>0（未平仓）**；成本=买入均价、市值=close 现值（复权对齐）、浮动盈亏→live_equity_snapshot.unrealized_pnl（口径需写明：equity 快照为账户级，单票盈亏如何分摊或仅展示账户级，须给明确口径）。
   - `GET /api/live/equity`：live_equity_snapshot 全部字段。
   - `GET /api/live/cash-flow`：live_cash_event + live_transfer 合并视图。
3. 10 只 unmatched：只读尝试名称↔code 映射（对照 PROD stock_daily/名称库）；**映射不到 → UI 显示「代码待核」口径**（不猜 code），文档列明 10 只清单+尝试证据。
4. 红线 caption 文案（供前端空态标注）：数据源口径 caption 文案草拟（如「数据源：用户实盘记录·复权对齐」等）。

## §三 验收门槛
- [ ] E1 七表只读核实报告（行数/字段/样本抽查，与顾问口径对账，差异说明）。
- [ ] E2 四接口数据契约文档（字段映射表+positions 聚合口径+equity 分摊口径明确）。
- [ ] E3 10 只 unmatched 清单 + 映射尝试证据 + 「代码待核」口径。
- [ ] E4 红线 caption 文案落盘。
- [ ] E5 交付件 `流转/交付-DS-DE-292-live实盘库数据核实与接口契约-数据工程.md`。

## §四 R11 适用范围
**不适用**（05 公共条款四：纯文档/只读核实，无代码/写库/阈值判据，PM 核对闭环）。交付件须显式写「R11 不适用 + 依据」。

## §五 执行约束
- 只读（禁写 live 库、禁写 PROD/SIM）；禁复制库文件。
- 与 DS-DE-291（#609）写库串行：本单只读，无冲突。
- 不 commit/push。

## §六 零越权边界
- 不写 server.py/前端代码（归 DS-DEV-291）；不改 live 库数据。
- 契约口径有歧义处（equity 分摊）必须显式给裁定建议，不得留「待定」。

## §七 结案预取
结案预取 **PM-1241**（PM-1240 为本立单回合）。
