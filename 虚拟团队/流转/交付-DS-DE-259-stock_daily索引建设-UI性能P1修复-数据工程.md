# 交付：DS-DE-259 · stock_daily trade_date 索引建设（UI 性能 P1 修复：GD-004 ≤2s）

- 线别：系统线 · 角色：数据工程 · 索引 #540 · 派单 PM-945 · pre_dispatch EXIT=0
- 执行范围：派单 §一~§四为限；纯 DB DDL——零 DML / 零代码改动 / 零 gate / 零 admission
- 台账回合：**DE-271**（落盘前 `grep -c '回合 DE-271'`=0 自证；DE 段水位 DE-270）
- R11：预取 PM-946（写库变更必派，QA 独立复验索引生效+性能达标）

## 〇、执行摘要

| 项 | 结果 |
|---|---|
| 窗口合规（§二.1） | 13:17 执行（在 09:00~16:00，非 19:30~21:30 链窗口）；期间仅 rt_realtime_poll 写 realtime DB（与 stock_daily 无关） |
| 前置备份（§二.2） | sqlite backup API → `data/dsde259/backup_pre_index.db`（4,124,741,632B，24.0s），md5=`a56b3e19fc7bf9ee3a01ece906d458ff`；备份主文件 `PRAGMA integrity_check`=ok、COUNT=14,285,324 一致 |
| DDL（§二.5） | 仅 `CREATE INDEX IF NOT EXISTS idx_stock_daily_trade_date`（16.0s）+ `ANALYZE stock_daily`（4.4s）；**零其他 ALTER/DROP/DELETE/UPDATE/重建** |
| 前后留痕（§二.3） | COUNT 14,285,324→**14,285,324 不变**；EXPLAIN `SUM WHERE trade_date` SCAN→**USING INDEX**；MAX 2.765s→0.0028s / COUNT 2.998s→0.0018s / SUM 3.414s→0.0062s |
| 完整性（§二.4） | `dsde125_integrity_guard.py --quiet` **EXIT=0**（首跑 EXIT=1 为 realtime DB 间歇锁，重试即 0，与索引无关——见 §四.4） |
| 磁盘（§二.6） | 可用 370G→366G（-4G 主因备份件落盘；索引本体数十 MB）；366G >> 20GB 红线，不停手 |
| 端到端（§三） | `/api/market/breadth` 0.217~0.220s（3+3 次复测，http=200，**原 4.2~5.0s**）；panorama 0.0023s / selection 0.050s / signals 0.0084s / equity 0.0099s——全线 <2s |
| C1/C2/C3 反例 | C1 COUNT 未变 ✅ / C2 EXPLAIN 已走索引 ✅ / C3 breadth ≤2s ✅（详见 §四） |

## 一、前置（§一 · 窗口/备份）

- **窗口**：13:17 执行。`ss` 确认 19:30~21:30 链窗口外；建索引持写锁时段内无 dsde155/adjfactor/postclose/daily-chain/fundflow 写库（唯一活跃写者为 rt_realtime_poll --loop → `store_sys_realtime.db`，非本表）。
- **备份（§二.2，勿整库 cp）**：sqlite backup API（`src.backup(dst)` 页级快照）→ `data/dsde259/backup_pre_index.db`，24.0s。md5=`a56b3e19fc7bf9ee3a01ece906d458ff`（`backup_md5.json`）。备份后主文件 `PRAGMA integrity_check`=ok、`COUNT(stock_daily)`=14,285,324 与生产一致 → 备份可用。backup API 的 WAL/shm 侧车在连接关闭后空置（0 字节），已 checkpoint+清理，取证目录无 0 字节残留。
- **前留痕**（`timing_before.json`）：MAX 2.765s / COUNT GROUP BY 2.998s / SUM WHERE trade_date 3.414s。EXPLAIN 前（`explain_before.md`）：MAX→`SEARCH ... USING COVERING INDEX sqlite_autoindex_stock_daily_1`（PK 覆盖扫，因 trade_date 非最左列仅局部可用）；SUM→`SCAN stock_daily`（全表扫，根因坐实）。

## 二、实施（§二.5 · DDL 严格限一条）

```sql
CREATE INDEX IF NOT EXISTS idx_stock_daily_trade_date ON stock_daily(trade_date);
ANALYZE stock_daily;
```

- 耗时：CREATE INDEX **16.0s** + ANALYZE **4.4s**（`ddl_elapsed.json`）。
- 索引清单（`index_list_after.md`，PRAGMA index_list）：`(0, 'idx_stock_daily_trade_date', 0, 'c', 0)` + `(1, 'sqlite_autoindex_stock_daily_1', 1, 'pk', 0)`——新索引 + 原 PK，**其他表索引零触碰**。
- 除本条 CREATE INDEX + ANALYZE 外，未执行任何 ALTER / DROP / DELETE / UPDATE / 重建表（§二.5 边界全守）。本单对生产库**零 DML**，row 数据零变化。

## 三、验收（§二.3/§三 · DB 层 + 端到端）

**DB 层（建索引后）**：

- COUNT（`timing_after.json`）：14,285,324 → **14,285,324 不变**（C1）。
- EXPLAIN（`explain_after.md`）：
  - MAX → `SEARCH stock_daily USING COVERING INDEX idx_stock_daily_trade_date`（原 PK 覆盖扫 → 新索引覆盖扫）
  - SUM WHERE trade_date → `SEARCH stock_daily USING INDEX idx_stock_daily_trade_date (trade_date=?)`（原 SCAN → 索引查找，C2）
- 计时：MAX **0.0028s**（原 2.765s，**~988×**）/ COUNT **0.0018s**（原 2.998s）/ SUM **0.0062s**（原 3.414s，**~550×**）。

**端到端（§三 · 起服实测，uvicorn pid 56056 :8000）**——`e2e_timing.json` + 终验复测：

| 端点 | 原（PM-943） | 本单实测 | GD-004（≤2s） |
|---|---|---|---|
| `/api/market/breadth` | 4.2~5.0s | **0.217/0.219/0.217 + 0.220/0.220/0.218s**（http=200） | ✅ |
| `/api/market/panorama` | 1.6s | 0.0023s | ✅ |
| `/api/market/selection/results` | 1.9s | 0.050s | ✅ |
| `/api/market/signals` | 1.4s | 0.0084s | ✅ |
| `/api/market/account/equity` | 2.0s | 0.0099s | ✅ |

全线端点回到 2s 线内，breadth 原 4.2~5.0s → **0.22s**（~20×），GD-004 达标（C3）。

**磁盘（§二.6 · `df_compare.md`）**：可用 370G→366G（-4G 主因备份件落盘，索引本体数十 MB）；366G >> 20GB 红线，未触发停手。

## 四、反例自查（§三 · C1/C2/C3 + 诚实记录）

1. **C1（建索引后 COUNT 变化 → 驳回）**：前后 `SELECT COUNT(*) FROM stock_daily` 均 **14,285,324**，逐位一致 → 不成立 ✅
2. **C2（EXPLAIN 仍 SCAN → 未生效驳回）**：`SUM WHERE trade_date` 前 `SCAN` → 后 `USING INDEX idx_stock_daily_trade_date (trade_date=?)`；MAX 亦转覆盖索引 → 已生效，不成立 ✅
3. **C3（breadth 复测仍 >2s → 未达标驳回）**：breadth 0.217~0.220s ≤2s（3+3 次，含终验复测 http=200）→ 达标，不成立 ✅
4. **guard 首跑 EXIT=1（如实记录，非缺陷）**：`dsde125_integrity_guard.py --quiet` 首跑 `sqlite3.OperationalError: database is locked`——锁在 `store_sys_realtime.db` 的 `post_close_daily_factors`，源为 rt_realtime_poll.py --loop 持续写入（间歇持有），**与本单 stock_daily 索引 DDL 无关**；重试（backoff 2s）即 **EXIT=0**。全程未改 guard 脚本。终取 `guard_after_index.md`（EXIT=0 = 完整性通过）。

## 五、三必答

- **数据口径声明**：**未动**——本单纯 DDL（CREATE INDEX + ANALYZE），生产库零 DML（禁 DELETE/UPDATE/INSERT/ALTER/重建），stock_daily 行数（14,285,324）、列、值零变化；无任何口径改写、无第三套复权/价格口径引入。
- **指标来源声明**：**未动**——`src/indicators/` 与盘后/实时管线零改动；本单不触碰任何指标计算/因子/选股模块，R4/R5 不受影响。
- **未成交/未执行记录**：不涉及——无回测、无信号、无交易。

## 六、交付硬自检（PM-892 定版 · 三行）

1. **交付件**：`虚拟团队/流转/交付-DS-DE-259-…-数据工程.md`，首行「# 交付：DS-DE-259」✅；mtime 晚于派单（PM-945）✅
2. **取证**：`data/dsde259/` 逐文件非零自查=0（0 字节无）；清单——`backup_md5.json`(156) / `backup_pre_index.db`(4,124,741,632) / `ddl_elapsed.json`(42) / `df_compare.md`(111) / `e2e_timing.json`(136+) / `explain_before.md`(147) / `explain_after.md`(245) / `guard_after_index.md`(570) / `index_list_after.md`(95) / `timing_before.json`(69) / `timing_after.json`(71) ✅
3. **关键验收命令原样输出**：`PRAGMA integrity_check`=ok（备份）· `EXPLAIN ... USING INDEX idx_stock_daily_trade_date (trade_date=?)` · `guard EXIT=0` · `curl breadth: 0.219991s http=200` · `COUNT(stock_daily)=14285324` ✅

## 七、边界与遗留

- **状态**：**交付件已落盘，待 PM 受理检查→粗评**。有写库变更（DDL 建索引）→ 公共条款 §四 必派 R11（PM-946 预取）。索引 #540 状态行与变更流水由 PM 本线追加，数据工程不改主表。
- **代码改动**：**零**（派单 §四 禁改 server.py/任何代码；本单纯 DB DDL）。未 commit；`data/` 库改动不入 git。
- **未碰**：派单文件、unit/timer、sudo、其他表索引、git add 生产数据、其他任何表。
- **遗留**：备份件 `backup_pre_index.db`（≈3.8GiB）结案后按 PM 指示清理（`data/` 永不进 git）。
- **R11 关联**：PM-946 预取——QA 独立复验索引生效 + 性能达标（C1/C2/C3 为数据工程自证，独立复核以复核单为准）。

*数据工程 · 2026-12-03 · DE-271 · DS-DE-259 · 待 PM 受理*
