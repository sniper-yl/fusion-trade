# 布防方案：DS-DE-293 · 六大数据源补齐（数据工程）

> **单号**：DS-DE-293｜**索引**：#614｜**立单**：PM-1240｜**承接角色**：数据工程
> **性质**：交付件 5/6（E5 · 布防）｜**配套主交付**：`交付-DS-DE-293-六大数据源补齐-数据工程.md`

## 一、并发布防（禁与 DS-DE-291/#609 写库冲突）

- 写库前检查 `daily_chain` 进程锁（`scripts/_proc_lock.py`，`data/_locks/daily_chain.lock`）→ **被占用即中止本轮写库**（exit 3），不排队、不并发。
- 本单自身持锁 `dsde293_six_sources`（同目录 flock，非阻塞），进程退出自动释放，无残留锁文件。
- 实测：DS-DE-291（#609）写库量 0 且已结案 → 本单写**新表**，与任何既有写链无表级冲突。
- 实测并发的 `rt_realtime_poll.py`（实时轮询）与 `de065_baostock_monitor.py` 均声明**零写 fusiontrader.db** → 本单写库无并发写者。

## 二、幂等与可重放布防

- 脚本默认 **dry-run**（只算不写）；`--apply` 才落库。
- 落库为**单事务**：9 张新表 DDL + 全部 INSERT 同事务，异常整体 ROLLBACK（不留半成品）。
- 重跑幂等：自有新表先清后灌（仅限本单 9 张新表），配置播种对 `deleted=1` 的软删键**跳过**（不复活、不物理删）。
- 对账自证：重跑后既有表逐行 sha256 仍与写前快照一致（`reconciliation.json` verdict=PASS）。

## 三、性能布防（顾问 E4：每日数据限制 + 冷却超限告警）

| 端点（契约） | 每日/单次数据上限 | 冷却 | 超限行为 |
|---|---|---|---|
| `/api/sector/heat/calendar` | ≤120 交易日 × ≤32 板块 | 60s | 429 + reason（不静默截断） |
| `/moneyflow/sector/daily` | ≤60 交易日 × ≤32 板块 | 60s | 429 + reason + 告警落 alerts.jsonl |
| `/api/board/history` | 单日 ≤200 行（超出分页） | 30s | 分页游标 |
| `/api/board/calendar` | ≤3 板块 | 30s | 分页游标 |
| `/api/backtest/equity/monthly` | ≤60 个月 | 30s | 429 |
| `/api/backtest/parameter-grid/scan` | ≤100 格 | 60s | 429（每格真实回测，耗时如实） |
| `/api/settings/kv` | 读 ≤500 键 / 写 1 键 | 写 30s | 429 / 409（写前快照不一致） |

- 上限与冷却为**契约参数**，由开发接入时实现；数据侧已在 `data/dsde293/data_source_spec.json` 固化，口径单一来源。
- 告警只落 `data/daily_chain/alerts.jsonl`（NOTIFY_CMD 未配置 → 不外发）。

## 四、口径漂移布防（E3）

- 改卡 → 适配变更：新表不动既有端点返回，改卡只调前端取值。
- 异常单坚决卡担通知：空源 / 台历未覆盖 / 快照冲突 一律显式提示，不静默。
- 实时连续性规则变更走 **AD 更新**（口径台账追加），日志保留历史：本单新增 `caliber_note` 字段即为此留追溯位。

## 五、回归护栏

- R11 复核预取 **DS-QA-264**（本单写库建表 → 适用）。
- 结案预取 **PM-1245**；本单不代 PM 下结案结论。
- 回归面为零：既有 58 张表逐行摘要不变 + 既有端点返回不变 + 新表仅新增只读源。

## 六、残留风险（如实登记）

1. `daily_market_cap` 与 `stock_industry.sw_l1` 快照日不同（sw_l1 快照 2026-12-06），板块归属存在**归属漂移**风险 → 已在 `caliber_note` 标注，端点侧须随行展示 asof。
2. `trade_calendar` 覆盖 2010-01-04~2026-12-31（4,128 日），实测连板日 100% 命中（`in_trade_calendar` 全 1、无 NULL）——若日后台历出现空洞，该列自动为 NULL（不判 0），端点侧须随行展示 asof。
3. `stock_l4_fund_flow_eastmoney` 仅 2026-05-11 起 → 板块资金流日线历史短，前端不得暗示"多年历史"。
4. 外部行情源不可达 → 任何需实时外网补采的缺口（kth 点位、message_holders_ticker）**未补**，已登记。
