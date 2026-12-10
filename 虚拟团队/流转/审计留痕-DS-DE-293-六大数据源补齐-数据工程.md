# 审计留痕：DS-DE-293 · 六大数据源补齐（数据工程）

> **单号**：DS-DE-293｜**索引**：#614｜**立单**：PM-1240｜**承接角色**：数据工程
> **性质**：交付件 3/6（E5 · 审计）｜**配套主交付**：`交付-DS-DE-293-六大数据源补齐-数据工程.md`

## 一、写库审计链（每一步都留证，可独立复核）

| 步 | 动作 | 留证 | 文件 |
|---|---|---|---|
| 1 | 干跑（只算不写） | 计划写入量 + 写前 md5 + 表数 | `data/dsde293/dry_run_plan.json` |
| 2 | 写前快照 | sqlite backup API 一致性快照 + `PRAGMA quick_check` | `data/dsde293/snapshots/backup_prod_dsde293_*.db` |
| 3 | 写前逐表指纹 | 每表行数 + 逐行 sha256 | `data/dsde293/table_digest_pre.json` |
| 4 | 写库（单事务） | 9 张新表建表 + 落库；失败整体 ROLLBACK | 脚本 stdout（`data/dsde293/apply_log.txt`） |
| 5 | 写后逐表指纹 | 每表行数 + 逐行 sha256 | `data/dsde293/table_digest_post.json` |
| 6 | 对账 | 既有表差异清单 / 新表清单 / verdict | `data/dsde293/reconciliation.json` |
| 7 | md5 前后对照 | WAL checkpoint(FULL) 后取，明确口径 | `data/dsde293/md5_before.txt`、`md5_after.txt` |
| 8 | 源摘要 | 六源表/行数/覆盖区间/源标签 | `data/dsde293/six_sources_summary.json` |

## 二、行级审计字段（随数据落库，可按行追溯）

- `source_tag`：血缘标记（源库表 × 口径维度），逐行可查源。
- `caliber_note`：口径备注（与既有端点同源聚合的说明），逐行留口径。
- `ingested_at`：入库时间 UTC ISO（与源快照时刻可对照）。
- `settings_history`：配置每次 set/soft_delete 的 old→new 全量留痕（追加式，含 actor/reason/at）。
- `backtest_equity_snapshot.partial` / `original_backtest_equity`：净值口径标记逐行落库，禁事后补注。

## 三、审计目录（持续追加，不清空）

`data/dsde293/` 为本单审计目录；后续重跑只追加新证据文件与新快照（keep=2 轮转），**既有证据文件不覆盖**。
快照轮转：`scripts/db_snapshot.py` 同族只保留最新 2 份，更旧者连 `-wal/-shm` 一并删除并记日志（DS-DE-277 统一助手，禁裸复制活库）。

## 四、审计纪律

- 审计记录只追加，不改写既有结论行（与 05 §三 台账纪律一致）。
- 任何"已完成"必须有实测证据：命令原样输出 + 文件 mtime + 件数 + 非零校验（见主交付「自查结果」）。
- 指纹口径明示：**md5 受 WAL 影响可能滞后**，故以「写前快照 vs 写后活库」的逐表逐行 sha256 对账为准，md5 仅作辅助锚点（与 DS-DE-289-A 同一口径）。
