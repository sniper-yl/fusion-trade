# 派单：DS-DE-259 · stock_daily trade_date 索引建设（UI 性能 P1 修复：GD-004 ≤2s）

- 线别：系统线 · 角色：数据工程 · 索引 #540 · 派发回合 PM-945 · pre_dispatch EXIT=0
- 依据：PM-943 UI 冒烟验收发现的 P1 性能缺陷 + 产品定义 GD-004（关键页面加载≤2秒）
- **来源事实**（PM-943 实测）：
  - `/api/market/breadth` 恒 4.2~5.0s（3 次复测非冷缓存）
  - 根因：`stock_daily`（14,285,324 行）PK=(code,trade_date)——trade_date 为第二列，最左前缀原则下 `WHERE trade_date=?`/`MAX(trade_date)` 全表扫；实测 `MAX(trade_date)` 1.6s、`SUM(volume) WHERE trade_date=?` 2.1s
  - 波及端点：panorama 1.6s / selection/results 1.9s / signals 1.4s / account/equity 2.0s——均贴 GD-004 红线，数据增长即越线

## §一 任务目标

为 `stock_daily` 建 trade_date 单列索引，使按日查询走索引，全线端点回到 2s 线内：

```sql
CREATE INDEX IF NOT EXISTS idx_stock_daily_trade_date ON stock_daily(trade_date);
```

- 预期效果：`MAX(trade_date)` 与 `WHERE trade_date=?` 从全表扫降至毫秒级；`/api/market/breadth` ≤2s
- ANALYZE 一并跑（更新统计信息帮助查询计划器）：`ANALYZE stock_daily;`

## §二 执行要求（写库纪律，硬）

1. **窗口**：14.2M 行建索引耗时可能数十秒到分钟级，期间持有 DB 写锁——**必须在非链时段执行**（建议 09:00~16:00 或 22:30 后值守完成时；**严禁 19:30~21:30 链窗口**，与 dsde155/adjfactor/postclose/daily-chain/fundflow 写库冲突）
2. **前置备份**：沿用 256 纪律——sqlite backup API 独立备份（勿整库 cp；`data/dsde259/backup_pre_index.db`），记录备份文件 md5
3. **前后留痕**：建索引前后各跑——`SELECT COUNT(*) FROM stock_daily`（应 14,285,324 不变）、`EXPLAIN QUERY PLAN SELECT MAX(trade_date) FROM stock_daily`（前=SCAN，后=USING INDEX）、关键查询计时对照
4. **完整性**：完成后 `dsde125_integrity_guard.py --quiet` EXIT=0
5. **DDL 边界**：**只允许本条 CREATE INDEX + ANALYZE**；禁其他任何 ALTER/DROP/DELETE/UPDATE；禁重建表
6. 磁盘：`df -h` 建索引前后对照（索引约占数十~百余 MB）；剩余空间 <20GB 即停手报 PM

## §三 取证与交付

- 交付件首行「# 交付：DS-DE-259」；取证 `data/dsde259/`（备份 md5、前后 COUNT/EXPLAIN/计时对照、guard 输出、df 对照、索引清单 `PRAGMA index_list(stock_daily)`）
- **端到端验收**（不只 DB 层）：起服后实测 `/api/market/breadth` ≤2s（curl 计时原样输出）+ panorama/selection/signals 三端点计时对照
- 台账回合 DE-2xx（落盘前 grep 自证=0，只增不复用）
- 三必答
- 反例 C1：建索引后 COUNT 变化 → 驳回；C2：EXPLAIN 仍 SCAN → 未生效驳回；C3：breadth 复测仍 >2s → 未达标驳回

## §四 边界

- 禁 sudo、禁改 server.py/任何代码（本单纯 DB DDL）、禁碰其他表索引、禁 git add 数据
- `data/` 永不进 git；备份件结案后按 PM 指示清理

R11：预取 **PM-946**（写库变更必派，QA 独立复验索引生效+性能达标）。

*PM · 2026-12-03 · PM-945 · DS-DE-259 · stock_daily 索引 · GD-004 修复 · 窗口硬约束 · 待执行*
