# 日志规范：DS-DE-293 · 六大数据源补齐（数据工程）

> **单号**：DS-DE-293｜**索引**：#614｜**立单**：PM-1240｜**承接角色**：数据工程
> **性质**：交付件 4/6（E5 · 日志）｜**配套主交付**：`交付-DS-DE-293-六大数据源补齐-数据工程.md`

## 一、本单产生的日志

| 日志 | 落点 | 格式 | 说明 |
|---|---|---|---|
| 落库执行日志 | `data/dsde293/apply_log.txt`（stdout 留存） | 逐行时间戳 + 步骤 + 结果 | 干跑/写库/对账三段，命令原样可重放 |
| 快照轮转日志 | `scripts/db_snapshot.py` 内置日志 | `时间戳  动作  文件名` | 同族 keep=2 轮转删除记录 |
| 源摘要（准日志） | `data/dsde293/six_sources_summary.json` | JSON | 六源表/行数/覆盖区间 |
| 对账日志 | `data/dsde293/reconciliation.json` | JSON | verdict + 差异明细 |

## 二、告警落点（沿用 DS-DE-289-A 已落地口径，不新造通道）

- 告警文件：`data/daily_chain/alerts.jsonl`（JSONL，一行一事件）。
- `NOTIFY_CMD` **未配置**（用户 2026-12-10 裁定：不装 webhook/SMTP/Slack 收件人）→ 告警**只落文件、不外发**；本单不接任何外发通道。
- 本单写入侧不产生告警事件；**接口侧**（待开发接入后）的冷却超限/每日上限触发告警时，按既有 alert_dedup 口径写同一文件，不另开通道。

## 三、端点侧日志口径（随端点契约交付给开发）

| 事件 | 级别 | 落点 | 必备字段 |
|---|---|---|---|
| 每日数据量超限（单次请求超过规定上限） | WARNING | `data/daily_chain/alerts.jsonl` | path / limit / actual / request_id / at |
| 冷却期内重复请求 | WARNING | 同上 | path / cooldown_s / retry_after |
| 源为空（当日无数据源） | INFO | 同上 | path / asof=null / reason |
| 写前快照不一致（配置写入被拒） | WARNING | 同上 | key / expect_old / current（不写库） |

## 四、日志纪律

- 日志不写业务推断结论，只写事实（时间、路径、参数、结果、计数）。
- 不在日志里回显完整配置值（`settings_kv` 的值含配置文本，日志只记 key 与冲突摘要）。
- 日志只追加不重写；`alerts.jsonl` 沿用既有格式与去重策略（DS-DE-214 去重窗口口径不变）。
