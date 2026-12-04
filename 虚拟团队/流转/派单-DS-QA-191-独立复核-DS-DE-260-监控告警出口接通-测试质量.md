# 派单：DS-QA-191 · DS-DE-260 独立复核（监控告警出口接通）

- 线别：系统线 · 角色：测试/质量 · 索引 #543 · 派发回合 PM-955
- 依据：PM-955 粗评 PASS（notify_cmd 配置 + monitor_tasks.py 推送函数改动，公共条款 §四必派 R11）
- 复核对象：`交付-DS-DE-260-监控告警出口接通-notify_cmd推送通道-数据工程.md`（2026-12-03 15:19，台账 DE-272）+ `粗评-DS-DE-260-监控告警出口接通-PM.md`（PM 自查，非独立复核，含选型③正式确认）
- 取证目录：`data/dsde260/`（11 件：dbus 收端捕获×4 + latency + channel_config + config_baseline + 状态基线×2）

## §一 复核范围

1. **E1/E1b 配置接通与还原（只读）**：`config/monitor_tasks.yaml` notify_cmd 非空且为 `notify-send…`；**`config_baseline.yaml` 与现 config 除 notify_cmd 块外 diff=0**（24 表判定阈值逐字节未动，C1 反例）
2. **E3 端到端两态推送（重点，QA 独立复现）**：独立跑一次收紧阈值 → `--once` 触发 critical → `dbus-monitor --session` 捕获 Notify 实录到达 → 还原 → resolve 同测；**收端捕获可复现**（非采信交付 dbus 文件）
3. **E4 去重语义不破（重点）**：R-5 三类事件独立复测——WARNING 30min 内二次同告警收端 0 命中、CRITICAL 持续态心跳、resolve 恢复确认；**should_alert/去重/判定代码零触碰**（git diff hunk 范围核：仅 L23 import + L1225-1264 推送函数区）
4. **代码边界（最小 diff）**：`monitor_tasks.py` diff 仅 2 hunk（import shlex + `_send_notification`）；`should_alert`/`_handle_result`/判定逻辑字节零变化
5. **凭证与安全**：notify_cmd 零凭证（无外部账号/密码/URL 入库）；shlex.quote 注入防护核
6. **推送失败不静默**：returncode!=0 检查 + stderr 打印 + 落文件先行（双写）
7. **取证时序**：交付 mtime 15:19:17 > 派单 14:40；三必答齐全

## §二 复核约束

- 只读连库；dbus/notification 活体测试可执行（业务零写）；临时阈值操控**必须精确还原**（复跑 config diff=0 自证）
- 结论须经测试/质量独立复跑，不采信交付件与 PM 粗评自述
- 复核报告落盘后，由 PM 结案评审（状态「复核通过」）

*PM · 2026-12-03 · PM-955 · DS-QA-191 · DE-260 独立复核*
