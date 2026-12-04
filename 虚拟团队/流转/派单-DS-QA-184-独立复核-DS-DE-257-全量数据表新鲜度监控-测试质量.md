# 派单：DS-QA-184 · DS-DE-257 独立复核（全量数据表新鲜度监控·重做）

- 线别：系统线 · 角色：测试/质量 · 索引 #536 · 派发回合 PM-932
- 依据：PM-932 粗评 PASS（PM-912 空报驳回后重做，yaml 扩围属配置实质变更，公共条款 §四必派 R11）
- 复核对象：`交付-DS-DE-257-全量数据表新鲜度监控-基线扩围与告警实证-数据工程.md`（2026-12-03 10:32，台账 DE-263 重做）+ `粗评-DS-DE-257-全量数据表新鲜度监控-PM.md`（PM 自查，非独立复核）
- 取证目录：`data/dsde257/`（重做新增 5 件：baseline_expanded_once / twostate_tighten_critical / twostate_restore_baseline / ui_inprocess_verify / md5_zero_write）

## §一 复核范围

1. **yaml 扩围独立复算**（只读）：
   - `config/monitor_tasks.yaml` `data_freshness_check.params.tables` = **24 表**（21 新增 LIVE + 3 原存量）
   - yaml mtime 12-03 10:23 > 派单 12-02 12:30
2. **--once 全量复跑**：EXIT=0、0 崩溃、24 表全出状态（5 CRITICAL / 16 WARNING / 3 INFO）
3. **两态告警实证**：收紧 daily_market_cap 容忍 3→1 出 CRITICAL → 还原回 WARNING——两份输出落取证
4. **UI 贯通**：in-process 调 monitor_tasks() / monitor_data_freshness()——条目 present、表级聚合 26 条全可见
5. **零写库**：fusiontrader.db md5 9d341f23 与 C 批交付后一致、WAL checkpoint(0,0,0)
6. **告警真信号核验**：5 CRITICAL（disclosure 232.9h / l4 滞后4 / dzjy_factor 滞后11 / gdhq_factor 滞后11 / industry 滞后16）是否为真停更信号而非误报
7. **取证时序**：交付件 mtime 12-03 10:32 > 派单；三必答齐全

## §二 复核约束

- 只读连库 `file:data/fusiontrader.db?mode=ro&immutable=1`，不写库、不改任何交付件/派单/脚本/yaml
- 结论须经测试/质量独立复跑，不采信交付件与 PM 粗评自述
- 复核报告落盘后，由 PM 结案评审（状态「复核通过」）

*PM · 2026-12-03 · PM-932 · DS-QA-184 · DE-257 重做独立复核*
