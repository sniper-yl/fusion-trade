# 复核单 DS-QA-142 · DS-DE-224 定时任务退出码语义统一加固 独立复核（R11）→ 测试/质量

| 项 | 值 |
|---|---|
| **单号** | **DS-QA-142**（三重核查：流转文件 0 / 索引 0 / 台账 0） |
| 复核对象 | **DS-DE-224**（索引 #470，PM-741 派单，台账 DE-225） |
| 对应交付 | `交付-DS-DE-224-定时任务退出码语义统一加固-数据工程.md`（15:5x，取证 `data/dsde224/`） |
| 派单方 | PM（系统线） |
| 性质 | 脚本退出码语义复核（含脚本改动 → 必派 R11） |
| 台账回合 | QA-144（QA-143 已被 DS-QA-141 占用） |
| 时点要求 | 2026-12-08 前 |

---

## 一、必核项

| # | 必核项 | 判据 |
|---|---|---|
| 1 | de152 正常完成（含告警）→ exit0 | 独立跑 `--once`（当前 2 项 CRITICAL），EXIT=0；告警仍落 monitor_*.jsonl + alert_state |
| 2 | de152 崩溃 → exit1 + traceback | 自造崩溃场景（交付用 list 型 YAML 触发 run_once 内 AttributeError；复核须另造 ≥1 种，如 --task 指向不存在检查器），EXIT≠0 |
| 3 | dsde125 ALERT → exit0 | 真实跑（B 侧不对齐）EXIT=0；`--simulate-lag` 复验；guard_log/latest.json 仍写 |
| 4 | dsde125 崩溃 → exit1 | `--prod-db` 指向不可达路径，EXIT=1 + traceback |
| 5 | systemd 语义 | 读取 `/etc/systemd/system/fusiontrader-de152-monitor.service`，确认 ExecStart 未改；结合 journalctl 最近一次定时触发 result（交付称 15:45:50 后 status=0/SUCCESS，复核独立取证） |
| 6 | 告警逻辑零改动 | diff 仅退出码语义区 + 注释；阈值（74h/max_age_days=3/9000 亿/2%）与去重/状态文件路径逐字未变 |
| 7 | 范围零越界 | dsde155/dsde118/dsde122 三脚本 md5 与 HEAD 一致；systemd 单元文件未改；零写生产库（mtime/size） |
| 8 | **CAVEAT-1 独立复现与定性**（PM 粗评发现） | `--config /tmp/不存在.yaml`：run_once 内部 ConfigWatcher 优雅降级为空清单 → 0/0 → **EXIT=0**，异常仅落 stdout。复核独立复现并定性：该场景为"既有兜底"还是"真故障静默"？给出定性结论与后续建议（如升级为 results 内 FAILED 项）是否需要另单 |
| 9 | R-3 或分支复核 | 交付 §二.3 保留每日触发的 4 条理由是否成立（systemd 无法表达交易日历 / `*-*-01` 节假日漏检风险 / 无效触发代价 / Persistent=false）；若成立则 timer 未改合规 |
| 10 | R11 三机械 | mtime 时序 / 首屏署名 / 证据可复跑 |

## 二、自造反例

| # | 场景 | 目标 |
|---|---|---|
| R-a | 构造 alert_state 目录不可写 | 验证状态文件写失败时退出码语义（崩溃 or 吞错？） |
| R-b | de152 `--task` 指向不存在任务 | 验证单任务模式的退出码路径 |
| R-c | dsde125 `--simulate-lag` 后立即真实跑 | 验证真实态覆盖模拟态、latest.json 最终为真实 ALERT |

## 三、方式与边界

- 只读：生产库 mode=ro；不改被复核脚本/交付件；取证 `data/dsqa142/`
- 可在 /tmp 构造配置/库路径做崩溃场景，不触仓库文件
- 复核报告：`复核报告-DS-QA-142-独立复核-DS-DE-224-定时任务退出码语义加固-测试质量.md`

> 📌 提示词见会话正文（本文件不落提示词内容，公共条款 §一）。

*PM · 2026-11-29 · PM-747 · 派 DS-QA-142 独立复核 DS-DE-224 · 必派 R11*
