# 派单：DS-QA-183 · DS-DEV-038 独立复核（个股页事件区停更数据标注）

- 线别：系统线 · 角色：测试/质量 · 索引 #498 · 派发回合 PM-925
- 依据：PM-925 粗评 PASS（代码改动在位，原型 sha256 不变，公共条款 §四有代码改动必派 R11）
- 复核对象：`交付-DS-DEV-038-个股页事件区停更数据标注-开发.md`（2026-12-01 13:05，台账 DEV-038）+ `粗评-DS-DEV-038-个股页事件区停更数据标注-PM.md`（PM 自查，非独立复核）
- 取证目录：`data/dsdev038/`（8 件，含副本库 2 件）

## §一 复核范围

1. **R-1 事件区分桶与文案**（只读连库 mode=ro + 只读端点）：
   - `web/server.py` panorama() 事件区：asof=MAX(trade_date)、calendar_asof、lag_sessions（按 trade_calendar 开市日计数，禁自然日）
   - `stale_trading_days` 逐事件计算；>5 交易日归 stale_events、近期留 events
   - N3 降级：event_date>asof 或日历缺覆盖 → stale_trading_days=null（不误报）
   - events_note 文案（无近期/无事件两态）
2. **N1~N4 负向用例独立复跑**（副本库）：
   - N1 全停更 → events=[] + events_note「数据截至 MM-DD」
   - N2 当日有龙虎榜 → 近期事件正常列（非一刀切）
   - N3 日历缺覆盖 → stale_trading_days=null 降级
   - N4 无事件票 → 「无事件」文案非假数据
3. **零写 PROD**：测试仅副本库 `data/dsdev038/testcopy*.db`；原型 sha256 不变（b1988677…）
4. **R-2/R-3 实测记录核验**：/api/data/assets lhb lag=13/dzjy lag=8；三表 web/src/ grep 0 命中
5. **取证时序**：交付件 mtime 12-01 13:05 > 派单；三必答齐全

## §二 复核约束

- 只读连库 `file:data/fusiontrader.db?mode=ro&immutable=1`，不写库、不改任何交付件/派单/脚本
- 结论须经测试/质量独立复跑，不采信交付件与 PM 粗评自述
- 复核报告落盘后，由 PM 结案评审（状态「复核通过」）

*PM · 2026-12-03 · PM-925 · DS-QA-183 · DEV-038 独立复核*
