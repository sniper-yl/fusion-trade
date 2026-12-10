# 派单：DS-DEV-291 · live 实盘接口（后端）+ 前端实盘页接线

> **单号**：DS-DEV-291｜**索引**：#611｜**立单回合**：PM-1240｜**结案预取**：PM-1242
> **派发角色**：PM｜**承接角色**：开发
> **任务性质**：后端接口 + 前端接线（代码改动）｜**优先级**：P0｜**立单时间**：2026-12-10
> **上游来源**：外部顾问《全量核查-问题与解决方案-数据完备与业界交互-给PM-2026-12-10.md》§一（P0-1 前端侧）；数据契约前置 DS-DE-292（#610）

## §零 前置状态核实
- 索引实行：#603/#602 已结案；#610 DS-DE-292（数据契约）在途；live 库存在（顾问实查 433 笔等）。
- 顾问方案：后端加 4 个 live 接口（仿 /api/sim/trades 模式，读 fusiontrader_live.db 只读）；前端实盘页改引 live；SIM 旧模拟数据单独归「模拟回测」。

## §一 任务目标
UI 实盘页（执行/成交/持仓/盈亏）从 SIM 旧模拟（61 行 9-30）切换到 **live 真实成交**（433 笔），符合业界「实盘=真实成交记录」交互预期。

## §二 范围（白名单）
1. 后端 `server.py` 新增（只读 live 库，禁写）：
   - `GET /api/live/trades` → live_trade ORDER BY trade_date（字段按 DS-DE-292 契约）。
   - `GET /api/live/positions` → 未平仓聚合（买入累计−卖出累计>0；成本/市值/盈亏口径按契约）。
   - `GET /api/live/equity` → live_equity_snapshot。
   - `GET /api/live/cash-flow` → live_cash_event + live_transfer。
2. 前端实盘页改引 live 接口：WatchView L60/82 `api.trades()` → `api.liveTrades()` 等；持仓/盈亏读 live 持仓/净值；SIM 旧数据归「模拟回测」区，不与真实成交混。
3. 10 只 unmatched 股 UI 显示「代码待核」（不猜 code）。
4. 红线 caption：数据源口径标注（文案用 DS-DE-292 产出）。
5. 缺失数据「—」不填 0；原型 v8-advisor 为唯一基准（交互形态对齐）。

## §三 验收门槛
- [ ] E1 四接口实现 + 只读 live 库（live db 零写入断言；PROD/SIM 零触碰）。
- [ ] E2 实盘页读 live：433 笔成交可见（抽样对账 xlsx）；持仓=未平仓聚合正确；equity 展示。
- [ ] E3 SIM 旧数据与 live 分离（模拟回测区）；unmatched 10 只「代码待核」；红线 caption 在位。
- [ ] E4 build 通过 + 交互实测（行点击→抽屉等既有交互不回归；console 0）。
- [ ] E5 交付件 `流转/交付-DS-DEV-291-live实盘接口与前端接线-开发.md` + 取证目录。

## §四 R11 适用范围
**适用**（05 公共条款四：代码改动必派 R11），预取 **DS-QA-261**（QA-256~260 预留给其余单）。

## §五 执行约束
- 前置：DS-DE-292 数据契约到账（positions/equity 口径）以契约为准；契约歧义处停手问 PM。
- live 库只读（URI mode=ro 或 query_only）；禁写 live/PROD/SIM。
- 不与 DS-DE-291（#609）并发写库（本单只读 live，无冲突）；前端改动与在途 UI 单无并发（#602/#603 已结案）。

## §六 零越权边界
- 不改 live 库数据；不改 SIM/PROD；契约外字段不加。
- 不把 SIM 模拟数据当实盘展示。

## §七 结案预取
结案预取 **PM-1242**（PM-1240 为本批立单回合）。
