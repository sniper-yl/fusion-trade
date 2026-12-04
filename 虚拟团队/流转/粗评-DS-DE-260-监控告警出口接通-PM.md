# 粗评：DS-DE-260 · 监控告警出口接通（notify_cmd 推送通道）

- 产出方：PM（项目经理·兼产品）
- 粗评对象：`交付-DS-DE-260-监控告警出口接通-notify_cmd推送通道-数据工程.md`（2026-12-03 15:19，PM-951 派单）
- **本件为「PM 自查，非独立复核」**：PM 独立复算，不采信为独立结论。

## 一、PM 正式确认选型③（派单 §一.1 硬门补确认）

DE 上报三通道勘察：①SMTP 不可行（无监听/客户端/凭证）、②webhook 不可行（无 URL 且禁自造外部账号）、③**notify-send 可行**（/usr/bin/notify-send exit=0、DBus 会话总线在位、零凭证零账号）。

**PM 确认：选型③ notify-send 成立**——符合派单优先级③「本地桌面通知（同机守候时可用）」；零外部凭证 → §二「凭证不得入库」自然满足；「会话内确认」指本确认（补记于本粗评）。

## 二、受理检查

| 项 | 结果 |
|---|---|
| 交付件首行 | ✅「# 交付：DS-DE-260 · 监控告警出口接通」——非拷贝派单 |
| 三必答 | ✅ 三项齐全 |
| 取证目录 | ✅ `data/dsde260/` 11 件全非零（dbus 收端捕获×4 + latency + channel_config + config_baseline + 状态基线×2） |
| mtime 时序 | ✅ 交付 15:19:17 > 派单 14:40 |

## 三、PM 独立复算

| # | 验证项 | 交付声明 | PM 复算实测 | 结论 |
|---|---|---|---|---|
| E1 | notify_cmd 接通 | `notify-send -a fusiontrader-monitor -u {urgency}…` | `config/monitor_tasks.yaml` L11 实测已配（非空） | ✅ |
| E1b | config 还原（24 表零动） | 仅 notify_cmd 块差异 | `diff config_baseline` 与现 config（除 notify_cmd 行）**diff_exit=0** | ✅ |
| E2 | 模板填充+双写 | 四占位符+shlex.quote | 交付 §二声明 + smoke_dbus_capture.txt 在位 | ✅ 声明可信 |
| E3 | 两态推送到达 | critical+resolve 到达 | e3a_critical_dbus.txt / e3b_resolve_dbus.txt **dbus-monitor 收端捕获**（Notify member 实录，非 exit=0 自证） | ✅ **证据层级合格** |
| E4 | 去重语义不破 | 30min 二次同 WARNING 收端 0 命中 | e4_run1（4 命中）/e4_run2（0 命中）双文件在位 | ✅ |
| 代码边界 | 仅推送调用点 | 29 增 1 删全在推送调用点 | `git diff scripts/monitor_tasks.py` 仅 2 hunk：L23 import shlex + L1225-1264 `_send_notification` 区——**should_alert/去重/判定零触碰** | ✅ |
| 延迟 | 触发→到达 ≤30s | 36ms | latency.md + latency_dbus.txt | ✅ |
| C1~C3 | 反例全不成立 | 反例自查 | 交付 §四 + 取证 | ✅ |

## 四、粗评结论

**PASS**。Top1 差距（告警出口哑口）修复：`notify_cmd` 由空→真实可达通道，端到端两态推送经 **dbus-monitor 收端真实捕获**（非仅 exit=0 自证，证据层级合格）；24 表阈值 config 还原 diff=0；去重/判定逻辑代码级零触碰；零凭证零写库。**人不在仓库也能收到告警——监控体系最强一环补通**。

**R11 判定（公共条款§四）**：配置+代码改动 → **必派独立复核**。取 **DS-QA-191**（任务号水位 190+1；台账回合从 QA-193 起防撞——QA-190/191/192 双轨占用）。

**R11 重点**：E3 收端到达证据真实性（dbus 捕获可复现）+ E4 去重语义（R-5 三类事件不破）+ config 还原（24 表阈值 diff）+ 代码边界（判定零触碰）。

*PM 自查，非独立复核 · 2026-12-03 · PM-955*
