# 派单：DS-QA-189 · DS-DE-259 独立复核（stock_daily trade_date 索引建设）

- 线别：系统线 · 角色：测试/质量 · 索引 #540 · 派发回合 PM-947
- 依据：PM-947 粗评 PASS（生产库 CREATE INDEX 写库变更，公共条款 §四必派 R11）
- 复核对象：`交付-DS-DE-259-stock_daily索引建设-UI性能P1修复-数据工程.md`（2026-12-03 13:28）+ `粗评-DS-DE-259-stock_daily索引建设-PM.md`（PM 自查，非独立复核）
- 取证目录：`data/dsde259/`（9 件，含 4.1GB 独立备份）

## §一 复核范围

1. **索引与边界（只读 mode=ro）**：
   - `sqlite_master` 索引清单：`idx_stock_daily_trade_date` 在位，**无其他新增索引/DDL**（DDL 白名单核验）
   - `COUNT(*) FROM stock_daily` = 14,285,324 不变（C1 反例：任何变化→驳回）
   - `EXPLAIN QUERY PLAN SELECT MAX(trade_date)` / `SELECT sum(volume) WHERE trade_date=?` → 须 `USING INDEX idx_stock_daily_trade_date`（C2 反例：仍 SCAN→未生效驳回）
2. **端到端计时（GD-004 ≤2s，本单验收线）**：起服实测——`/api/market/breadth` ≤2s（PM 实测 0.218s，QA 独立复现）+ selection/signals/panorama/account 四贴线端点计时（C3 反例：breadth 仍 >2s→驳回）
3. **完整性**：`dsde125_integrity_guard.py --quiet` EXIT=0；备份件 `data/dsde259/backup_pre_index.db` 存在+md5 与交付记录一致
4. **写开销观测（R11 重点 ①）**：索引对 `stock_daily` 增量 INSERT 的维护开销——QA 可做只读 explain/统计分析；**今晚 20:00 dsde155 链跑后的写入延迟对照由结案后观察项承接**
5. **窗口合规**：交付 mtime 13:28、建索引取证时间 13:15~13:28 均在 09:00~16:00 窗口内（避 19:30~21:30 链）
6. **取证时序**：交付 mtime 13:28:47 > 派单 13:15；三必答齐全

## §二 复核约束

- 只读连库 `file:data/fusiontrader.db?mode=ro&immutable=1`；起服计时可执行（业务零写）；**禁止任何 DDL/写库**
- 结论须经测试/质量独立复跑，不采信交付件与 PM 粗评自述
- 复核报告落盘后，由 PM 结案评审（状态「复核通过」）

*PM · 2026-12-03 · PM-947 · DS-QA-189 · DE-259 独立复核*
