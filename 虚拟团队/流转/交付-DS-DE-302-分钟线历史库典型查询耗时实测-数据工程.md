# 交付：DS-DE-302 · 分钟线历史库典型查询耗时实测（只读基线） · 数据工程

- 单号：DS-DE-302｜索引 #796｜角色：数据工程（DE）｜交付 attempt：1
> **patch**：`虚拟团队/流转/patch-DS-DE-302-分钟线历史库典型查询耗时实测.patch`（11,247 B / MD5 fb472d3d1070920ee52e554e0f2190f1）
- 解释器：`.venv/bin/python -V` = Python 3.14.10（绝对路径见 E1 产物，勿入正文）
- 基线：`master@f5e814842704aaa157cb0648bb78551e5aa82cc4`（tree=dirty，`git status --porcelain` 674 项；本单零 tracked 写入）
- 产物目录：`虚拟团队/流转/_queue/outbox/DS-DE-302.1/_evidence/DS-DE-302/probe/`
- 只读保证：`sqlite3.connect("file:data/store_str_minute_history.db?mode=ro", uri=True)` + `PRAGMA query_only=1`；DB size/mtime 前后一致（E1 BEFORE = E7 AFTER）
- 执行：2027-01-02；每查询均带 `trade_date` 范围，脚本侧软超时 115 s（progress handler），外层 `timeout 125` 兜底

结论：只读基线已取得——4 条查询全部跑通、无卡死（最长 Q2 全市场单日聚合 2266 ms，远低于 10–15 s 预算），DB 前后 size/mtime 完全一致（104071122944 B / 1798708015），全程只读无副作用。

## 一、库规模 / 表结构事实

| 项 | 实测值 | 证据 |
|---|---|---|
| 文件路径 | `data/store_str_minute_history.db` | 本单唯一路径 |
| 文件大小 | 104,071,122,944 B = 96.92 GiB | E1 / E7 |
| 文件 mtime | 1798708015（本地 2026-12-31 17:06），前后一致 | E1 = E7 |
| `min_bar` 主键 | `sqlite_autoindex_min_bar_1` UNIQUE `(code, freq, trade_date, bar_time)` | E2 |
| 次级索引 | `idx_min_bar_trade_date ON min_bar(trade_date)` | E2 |
| `sync_state` 主键 | `sync_state.freq`（autoindex） | E2 |
| freq 取值域 | `CHECK (freq IN ('5m','1m'))` | E2 DDL |
| 行数（sync_state 记） | 1m = 49,569,688；5m = 9,914,299（合计 ≈ 59.5M 行） | E6 |
| `last_synced_date` | 1m / 5m 均 = `2026-12-30`，`updated_at` = `2026-12-31T12:58:56` | E6 |
| trade_date 跨度 | 最早 `2024-11-12`、最新 `2026-12-30`（有界内省，非本单证据行） | 内省 |

与派单口径差异（标注为不确定项，见第六节）：派单 / AGENTS 记迁移基线 81.4 GiB，实测 96.92 GiB；本单未重建、未改动库，差异原因 `未实测`。

## 二、索引

- `PRAGMA index_list(min_bar)`（E2）：`sqlite_autoindex_min_bar_1`（unique，origin=pk）、`idx_min_bar_trade_date`（origin=c）。
- PK 列序 `code, freq, trade_date, bar_time`：单码 / 单码+日期范围查询可走 PK 前缀覆盖索引；单日全市场按 trade_date 走 `idx_min_bar_trade_date`。
- 四条查询的执行计划（E3/E4/E5）全部命中索引，**无全表扫**、无无范围 COUNT(*)。
- 对照教训（见 `虚拟团队/流转/_queue/outbox/DS-DE-302.1/_evidence/DS-DE-302/probe/run_probe.py` 编写过程）：无 `trade_date` 范围的 `GROUP BY trade_date` 曾超 120 s 被 SIGTERM，故本单所有查询强制带范围。

## 三、每条查询（SQL + 依据 + 耗时 + 行数 + 计划）

### Q1a · 单码近 5 交易日（1m）
- 依据：§三「单码最近 5 交易日分钟线」——强势池 / 新股日线来源。
- SQL：`SELECT trade_date, COUNT(*) AS bars, SUM(volume) AS vsum, SUM(amount) AS asum FROM min_bar WHERE code='sh600000' AND freq='1m' AND trade_date BETWEEN '2026-12-24' AND '2026-12-30' GROUP BY trade_date ORDER BY trade_date`
- 计划（E3）：`SEARCH min_bar USING INDEX sqlite_autoindex_min_bar_1 (code=? AND freq=? AND trade_date>? AND trade_date<?)`
- 行数：5 行；elapsed **1.9 ms**（冷启动首跑约 191 ms）。每日 240 根 1m bar，数据完整。

### Q1b · 单码近 60 交易日（1m）
- 依据：§三「单码最近 60 交易日」——训练样本取数。
- SQL：`SELECT COUNT(*) AS bars, MIN(trade_date) AS d0, MAX(trade_date) AS d1, SUM(volume) AS vsum, SUM(amount) AS asum FROM min_bar WHERE code='sh600000' AND freq='1m' AND trade_date BETWEEN '2026-10-08' AND '2026-12-30'`
- 计划（E4）：`SEARCH min_bar USING INDEX sqlite_autoindex_min_bar_1 (code=? AND freq=? AND trade_date>? AND trade_date<?)`
- 行数：1 行（聚合）；elapsed **21.9 ms**（冷启动首跑约 185 ms）；区间 2026-10-08~2026-12-30，共 14,400 根 1m bar。

### Q2 · 全市场单日聚合 GROUP BY code（日线派生）
- 依据：§三「全市场单日 SUM(amount)/SUM(volume) GROUP BY code」——日线 OHLCV 派生。
- SQL：`SELECT code, COUNT(*) AS bars, SUM(volume) AS vsum, SUM(amount) AS asum, MIN(bar_time) AS t0, MAX(bar_time) AS t1 FROM min_bar WHERE trade_date='2026-12-30' AND freq='1m' GROUP BY code`
- 计划（E5）：`SCAN min_bar USING INDEX idx_min_bar_trade_date` + `USE TEMP B-TREE FOR GROUP BY`
- 行数：5,590 个 code；elapsed **2266.0 ms**。

### Q3 · sync_state 读取
- 依据：§三「sync_state 读取」——入库水位核对。
- SQL：`SELECT freq,last_synced_date,rows,note,updated_at FROM sync_state ORDER BY freq`
- 行数：2 行；elapsed **1.5 ms**（全表仅 2 行，PK 覆盖）。

## 四、耗时分布结论

| 查询 | 行数 | elapsed (ms) | 计划类型 |
|---|---|---|---|
| Q1a 单码 5 日 | 5 | 1.9 | PK 覆盖索引 |
| Q1b 单码 60 日 | 1 | 21.9 | PK 覆盖索引 |
| Q2 全市场单日聚合 | 5,590 | 2266.0 | 索引 + TEMP B-TREE 分组 |
| Q3 sync_state | 2 | 1.5 | PK 覆盖 |

- 全部查询 < 3 s，**无 >=120 s 卡死**；10–15 s 预算判定：通过。
- 主要开销在 Q2 的整日分组排序（当日 1m 约 1.34M 行进临时 B-TREE），仍是秒级。
- 冷/热缓存差异明显：Q1a/Q1b 生成器复跑（page cache 命中）远快于首跑，报告采用生成器实测值。

## 五、对下游的影响

- **分钟缓存读取**（`scripts/sync_minute_store.py:223` 整日 `WHERE trade_date=? AND freq='1m'`、`:196` 单日计数）：单码/单日读 < 数十 ms，可行。
- **训练取数**（`scripts/verify_de021_minline.py:425` / `:449` 的 `code=? AND freq='1m' AND trade_date BETWEEN ? AND ?` 同型查询）：单码 60 交易日 21.9 ms，批量循环无压力。
- **日线派生**（Q2 全市场单日聚合，对应 `scripts/slde155_archive_minute_history.py:233` 的 `SELECT COUNT(DISTINCT code) FROM min_bar WHERE trade_date=? AND freq='1m'` 口径）：单交易日 1m 全市场聚合 2.3 s；若需多日批量，建议按 `trade_date` 逐日循环或范围分批，避免单次跨多日 GROUP BY。
- **总体判定**：当前库在「单码范围查 / 单日全市场聚合」两类典型负载下均在 10–15 s 预算内，无需改表结构或加索引即可支撑 5 日/60 日取数与日线派生。

## 六、未测项 / 不确定项

- `未实测`：5m 全市场单日聚合耗时（本单 Q2 用 1m 代表最细粒度；5m 行数更少，预期更快但未跑）。
- `未实测`：窗口函数（ROW_NUMBER/OVER）与多表 JOIN 形态查询。
- `未实测`：并发读压测、写入竞争下只读快照的时延抖动。
- 不确定：库实测 96.92 GiB 与派单/AGENTS 记的 81.4 GiB 迁移基线不一致，差异原因 `未实测`（本单未重建、未修改库）。

## 七、三必答声明

数据口径声明：本单所有耗时均为 `.venv/bin/python`（Python 3.14.10）下用 `sqlite3` 只读连接（`mode=ro` + `PRAGMA query_only=1`）在同一库 `data/store_str_minute_history.db` 上实跑所得；elapsed 用 `time.perf_counter()` 在脚本内测「execute + fetchall」；行数为查询真实返回行数；DB size/mtime 取自 `os.stat`，E1（BEFORE）与 E7（AFTER）逐字节一致。

指标来源声明：耗时数字与产物指纹全部来自 `scripts/evidence_gen.py` 实跑生成（见下方 Evidence Matrix，`evidence_gen:v1` 标记行）；SQL / 执行计划 / 行数取自 E3–E6 产物原文，未手抄、未估算；schema 与索引取自 E2 的 PRAGMA 与 sqlite_master 输出。

未成交·未执行记录声明：本单纯只读实测，未执行任何 `INSERT/UPDATE/DELETE/REPLACE`、未建表/建索引、未 VACUUM、未 `integrity_check`、未 `count(*)` 全表扫、未复制生产库；因此不存在「成交 / 落库 / 改数」记录。唯一写动作在交付侧（outbox 下产物），仓库 tracked 文件零改动（tree=dirty 为既有状态，非本单引入）。

## Evidence Matrix

<!-- evidence_gen:v1 rows=7 fp=ac54a8d23f3eefae0cc32f4ec799d205 -->

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | .venv/bin/python -c "import sys;print(sys.version)" | `3.14.10` | 虚拟团队/流转/_queue/outbox/DS-DE-302.1/_evidence/DS-DE-302/probe/E1.log | 1798825004 | 465 | ec5da665547d6a2594ccc8f2b090b053 |
| E1 | timeout 125 .venv/bin/python 虚拟团队/流转/_queue/outbox/DS-DE-302.1/_evidence/DS-DE-302/probe/run_probe.py --probe env | [ENV] rc=0，0.3s，首行：### probe=env | 虚拟团队/流转/_queue/outbox/DS-DE-302.1/_evidence/DS-DE-302/probe/E1.log | 1798825004 | 465 | ec5da665547d6a2594ccc8f2b090b053 |
| E2 | timeout 125 .venv/bin/python 虚拟团队/流转/_queue/outbox/DS-DE-302.1/_evidence/DS-DE-302/probe/run_probe.py --probe idx | [IDX] rc=0，0.2s，首行：### probe=idx | 虚拟团队/流转/_queue/outbox/DS-DE-302.1/_evidence/DS-DE-302/probe/E2.log | 1798825005 | 1530 | 965010b4552867724b00d4cdf65a0a10 |
| E3 | timeout 125 .venv/bin/python 虚拟团队/流转/_queue/outbox/DS-DE-302.1/_evidence/DS-DE-302/probe/run_probe.py --probe q1a | [Q1a] rc=0，0.2s，首行：### probe=q1a | 虚拟团队/流转/_queue/outbox/DS-DE-302.1/_evidence/DS-DE-302/probe/E3.log | 1798825005 | 834 | a7364c122023f7b9d684a5605b75b7b1 |
| E4 | timeout 125 .venv/bin/python 虚拟团队/流转/_queue/outbox/DS-DE-302.1/_evidence/DS-DE-302/probe/run_probe.py --probe q1b | [Q1b] rc=0，0.2s，首行：### probe=q1b | 虚拟团队/流转/_queue/outbox/DS-DE-302.1/_evidence/DS-DE-302/probe/E4.log | 1798825005 | 647 | fe641bb689966217eb5339c8554f5356 |
| E5 | timeout 125 .venv/bin/python 虚拟团队/流转/_queue/outbox/DS-DE-302.1/_evidence/DS-DE-302/probe/run_probe.py --probe q2 | [Q2] rc=0，2.4s，首行：### probe=q2 | 虚拟团队/流转/_queue/outbox/DS-DE-302.1/_evidence/DS-DE-302/probe/E5.log | 1798825008 | 752 | 486cddf40be9f8ae7999f88d4d311fb1 |
| E6 | timeout 125 .venv/bin/python 虚拟团队/流转/_queue/outbox/DS-DE-302.1/_evidence/DS-DE-302/probe/run_probe.py --probe ss | [SS] rc=0，0.2s，首行：### probe=ss | 虚拟团队/流转/_queue/outbox/DS-DE-302.1/_evidence/DS-DE-302/probe/E6.log | 1798825008 | 481 | 48de94f062326f418e1e7ff5f81c2627 |
| E7 | timeout 125 .venv/bin/python 虚拟团队/流转/_queue/outbox/DS-DE-302.1/_evidence/DS-DE-302/probe/run_probe.py --probe stat | [STAT] rc=0，0.2s，首行：### probe=stat | 虚拟团队/流转/_queue/outbox/DS-DE-302.1/_evidence/DS-DE-302/probe/E7.log | 1798825008 | 285 | debb6dcf38552c0ab8999682daf26acf |
