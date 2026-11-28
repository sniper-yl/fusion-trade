# 返工单：DS-DE-214 续令① · 告警去重策略定版（修复 DS-QA-128 两条缺陷）

> **单号**：DS-DE-214（续令①）　**索引**：#446　**签发**：PM-679 · 2026-11-28 12:11
> **承接角色**：数据工程　**性质**：R11 FAIL 后返工
> **依据**：`复核报告-DS-QA-128-…-测试质量.md`（总评 FAIL、红线 0、功能缺陷 2 条）
> **⚠️ 补签说明**：返工交付已于 2026-11-28 10:25 先行落盘（`交付-DS-DE-214-返工1-…`，台账 DE-203），本单为**事后补签流程凭据**。故本单 mtime 晚于交付件，存在**时序倒挂**——R11 复核时须按「无正式派单先行返工」登记过程缺陷 G-1，不得据此判定交付无效，也不得在时序上倒填。

---

## §一 返工范围（只改这些，别扩）

| # | 缺陷 | 必须做到 |
|---|---|---|
| R-1 | 快速摆动时第二次升 CRITICAL 被吞 | 被 30min 窗口抑制的 WARNING，仍写 `last_level='warning'`、`suppressed_count+1`，**不刷新** `last_alert_time`；随后 CRITICAL 必须命中「升级立即放行」 |
| R-2 | WARNING 恢复后 10min 内复发被吞 | `resolved` 时 `last_alert_time=None`（恢复时刻不得成为下一次 WARNING 的去重锚点）；另存 `last_resolved_time` 留痕 |
| R-3 | 用例缺口 | 新增「快速摆动」「WARNING 恢复后复发」「状态损坏 fail-open」三类用例，原有 4 例不得删改判定 |
| R-4 | 交付描述失实 | 按 AGENTS R7 更正注记口径，向原交付件末尾追加更正 U1/U2（不删原文） |
| R-5 | 回归 | 7/7 用例 PASS；`--once` 只读实跑 exit 0；`config/monitor_tasks.yaml` 零改动；不写库、不改阈值、不关告警 |

## §二 禁止项

- 禁改 `warning_minutes` / `critical_heartbeat_hours` / `resolve_notify` 与默认值；
- 禁动 `_sqlite_readonly` / 监控只读模式；
- 禁删历史样本、禁改 QA-128 复核报告；
- 禁 `git add`/`commit`/`push`（入库由 PM 执行）；
- 禁以「自测通过」替代独立复核结论。

## §三 验收与反例门槛

| 反例 | 期望 |
|---|---|
| warning@0 → critical@5 → warning@10 → critical@15 | `[True, True, False, True]` |
| warning@0 → resolved@5 → warning@10 | `[True, True, True]` |
| 状态文件截断后 CRITICAL | fail-open 放行 |
| CRITICAL 持续 3h | 按 1h 心跳，不永久静默 |

## §四 交付要求

- 交付件落 `虚拟团队/流转/交付-DS-DE-214-返工1-告警去重策略定版-数据工程.md`（已有则追加，不另起新号）；
- 写明精确到分钟的完成时间、改动文件清单、`git diff` 范围自证、用例逐条输出；
- 交付后由 PM 另签 R11（新号 DS-QA-129），**不复用 DS-QA-128**。

---

*PM · 2026-11-28 · PM-679 · 事后补签 · 时序倒挂已声明 · 返工内容以此单 §一 为准*
