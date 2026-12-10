# 变更清单：DS-DE-293 · 六大数据源补齐（数据工程）

> **单号**：DS-DE-293｜**索引**：#614｜**立单**：PM-1240｜**承接角色**：数据工程
> **性质**：交付件 1/6（E5 · 变更清单）｜**配套主交付**：`交付-DS-DE-293-六大数据源补齐-数据工程.md`

## 一、库变更（只增不改：9 张新表，既有 58 张表零改动）

| # | 新表 | 源 | 字段数 | 写入行数 | 覆盖区间 |
|---|---|---|---|---|---|
| 1 | `sector_heat_calendar` | daily_market_cap × stock_industry.sw_l1 | 10 | 见 `data/dsde293/six_sources_summary.json` | 2010-01-04 ~ 2026-12-09 |
| 2 | `moneyflow_sector` | stock_l4_fund_flow_eastmoney × stock_industry.sw_l1 | 15 | 同上 | 2026-05-11 ~ 2026-12-09（源覆盖窗） |
| 3 | `board_history` | stock_lianban | 11 | 231,083 | 2010-01-05 ~ 2026-12-09 |
| 4 | `board_calendar` | board_history 汇总 × trade_calendar | 11 | 8,736 | 同上 |
| 5 | `backtest_equity_snapshot` | dsde288 artifact + backtest_trades 重建 | 10 | artifact 483 点 ×1 + 重建 6 run | 2024-11-04 ~ 2026-12-31 |
| 6 | `backtest_equity_monthly` | 同上按月聚合 | 11 | 见摘要 | 同上 |
| 7 | `param_scan_results` | data/dsde288/parameter_grid.json | 24 | 20（20 格真实回测） | 2024-11-04 ~ 2026-10-30 |
| 8 | `settings_kv` | config/ 真实配置文件 | 11 | 见摘要（键数） | 当前可用配置 |
| 9 | `settings_history` | 同上 + 后续 set/soft_delete | 8 | 见摘要（追加式） | 同上 |

- **既有表零改动**：写前/写后逐表行数 + sha256 逐行摘要全表对账（`data/dsde293/table_digest_pre.json` ↔ `table_digest_post.json`），既有表差异数 = 0（`data/dsde293/reconciliation.json`）。
- **既有表 schema 零改动**：未执行任何 `ALTER TABLE` / `DROP` / `CREATE INDEX`（脚本 DDL 仅 9 条 `CREATE TABLE IF NOT EXISTS`）。
- **既有行零覆盖**：未对任何既有表执行 `UPDATE` / `DELETE` / `REPLACE`。
- **禁库 replace**：未做整库替换；写库为事务（失败整体回滚）。

## 二、代码变更（2 个新脚本，既有代码零改动）

| 文件 | 类型 | 说明 |
|---|---|---|
| `scripts/dsde293/build_six_sources.py` | 新增 | 六源建表 + 落库 + 写前快照 + 写后对账（dry-run 默认，--apply 才写） |
| `scripts/dsde293/settings_kv.py` | 新增 | 设置配置读写：播种 / get / list / set（写前读快照对比）/ soft-delete（永不物理删）/ history |

- `web/server.py`：**0 行改动**（§五 数据源统一固化 → PM 核收本清单后由开发接入接口生成；本单不写接口代码）。
- `src/`、`scripts/` 既有脚本、`config/` 既有配置文件：**0 行改动**。

## 三、数据文件变更（新增 `data/dsde293/`，既有 data/ 子目录零改动）

- 取证目录：`data/dsde293/`（规格清单 / 源摘要 / 对账结果 / 前后指纹 / 快照备份）。
- 写前备份：`data/dsde293/snapshots/backup_prod_dsde293_*.db`（sqlite backup API 一致性快照，keep=2 自动轮转）。

## 四、回归/影响面

- 既有端点返回**一律不变**（累积读者）：`/api/sector/heat`、`/api/sector/quad`、`/api/sector/K`、`/api/sector`、`/api/limit-up`、`/api/zhaban`、`/api/backtest/equity`、`/api/backtest/parameter-grid`、`/api/backtest/trades`、`/api/backtest/unfilled`。
- 新表均为**新增只读源**，不参与既有端点计算路径 → 无回归面。
- 性能面：新增 9 表合计 < 40 万行，索引为主键自带；既有查询路径不变。

## 五、审计锚点

- 写前 md5：`data/dsde293/md5_before.txt`；写后 md5：`data/dsde293/md5_after.txt`（WAL checkpoint 后取，明示口径）。
- 对账结论：`data/dsde293/reconciliation.json`（verdict + 既有表差异明细 + 新表清单）。
