# 交付：DS-DE-260 · 监控告警出口接通（notify_cmd 推送通道 + 端到端告警实测）

- 线别：系统线 · 角色：数据工程 · 索引 #543 · 派单 PM-951 · pre_dispatch EXIT=0
- 执行范围：派单 §一~§三为限；零写生产库 / 零 gate / 零 admission / 不碰在办单（#541/#542/#529/#505）
- 台账回合：**DE-272**（落盘前 `grep -c '回合 DE-272'`=0 自证；DE 段水位 DE-271）
- R11：预取 PM-952（配置+代码改动；QA 重点抽验 E3 端到端推送真实到达 + E4 去重语义不破）

## 〇、执行摘要

| 项 | 结果 |
|---|---|
| 通道选型（§一.1） | 勘察：SMTP 不可行（无本地 SMTP 监听/客户端/postfix/凭证）、webhook 不可行（无 URL、禁自造外部账号）、notify-send 实测 exit=0 可行 → **上报 PM 确认选型③**（硬门全守） |
| 接通（§一.1/§二） | `config/global/notify_cmd` 由 `""` → `notify-send -a fusiontrader-monitor -u {urgency} -t 12000 {title} {body}`；`_send_notification` 按 `notification_templates.default` 填充正文 + `shlex.quote` 注入占位符（29 增 1 删，全在推送调用点） |
| 双写（§一.2） | 推送 + 落文件双写：告警先落 `monitor_*.jsonl`（_handle_result 先行），再推送；推送失败 `rc!=0` 如实打印（不静默） |
| E1~E4 验收 | E1 配置接通（非空/可达/零凭证）✅ · E2 模板填充正确（四占位符）✅ · E3 两态推送到达（critical+resolve）✅ · E4 去重不破（30min 二次同 WARNING 不重复推送）✅ |
| 端到端延迟 | 触发→收端到达 **36ms**（≤30s 达标）✅ |
| C1/C2/C3 反例 | C1 notify_cmd 非空有效 ✅ · C2 推送失败不静默（rc 检查）✅ · C3 去重语义未破 ✅ |
| 还原 | 临时阈值（daily_market_cap 3↔1 / stock_disclosure_schedule 192↔300↔220↔192）已精确还原；终检 config 与基线差**仅 notify_cmd 块**；测试表状态文件已恢复基线 |

## 一、通道选型与 PM 确认（§一.1 · 硬门）

- **勘察结论**（data/dsde260/channel_config.md）：
  - ① 邮件 SMTP：**不可行**——无本地 SMTP 监听（25/465/587）、无 msmtp/sendmail/mail 客户端、postfix 未装、config/代码零 SMTP 引用、无凭证文件/环境变量。
  - ② webhook：**不可行**——无飞书/钉钉/企业微信机器人 URL、无凭证；派单禁「自造外部服务账号」。
  - ③ notify-send 本地桌面通知：**可行**——`/usr/bin/notify-send` 实测 exit=0（DBus 会话总线 `unix:path=/run/user/1000/bus` 在位，本机有桌面会话），零外部凭证、零账号创建，满足「同机守候时可用」。
- **上报与确认**：按 §一.1「选型先报 PM 确认，不得自造外部服务账号」→ 上报三通道勘察证据 + 推荐 ③ → **PM 确认选型③（notify-send）**。通道确认记录见交付件；会话内确认。

## 二、实施（§二 · 最小 diff）

**`config/monitor_tasks.yaml`**（相对 DS-DE-260 基线仅 notify_cmd 块，24 表阈值与模板零变化）：

```yaml
global:
  notify_cmd: "notify-send -a fusiontrader-monitor -u {urgency} -t 12000 {title} {body}"
```

- 模板 `notification_templates.default` 原样使用（level/timestamp/task_name/message/details 四占位符），未改。
- 凭证：**零**——本地 DBus 会话通知，无外部账号/密码/URL；§二「凭证不得入库」条件自然满足（无凭证）。
- `monitor_tasks.py` `_send_notification`（29 增 1 删，全在推送调用点；`should_alert`/`_handle_result`/判定/去重逻辑**零触碰**）：
  - 按模板填充正文（level/timestamp/task_name/message/details → 模板渲染）；
  - `{body}/{title}/{level}/{urgency}` 经 `shlex.quote` 注入命令（防注入/引号破损）；
  - `subprocess.run` 后检查 `returncode != 0` → 如实打印 stderr（**推送失败不静默**，§二）；
  - 告警已由 `_handle_result` 先行落文件（双写），失败仍留证 + 下次心跳/窗口重试（R5/AGENTS N-5 同源）。

## 三、验收（§三 · E1~E4 + 延迟）

| # | 验收项 | 结果 | 证据 |
|---|---|---|---|
| E1 | notify_cmd 配置真实可达 | ✅ 非空、可达（smoke+E3 到达）、凭证零 | channel_config.md / smoke_test.md |
| E2 | 模板填充（四占位符）+ 双写 | ✅ body=`[CRITICAL] 2026-12-03T15:10:00 - ...\n...详情: {...}`；落文件 monitor_*.jsonl + 推送 | smoke_dbus_capture.txt |
| E3a | critical 推送到达 | ✅ `🔴 [CRITICAL] daily_market_cap 容忍1`（升级放行）；收端 Notify 含 body+详情(heartbeat_count=1) | e3a_critical_dbus.txt |
| E3b | resolve 推送到达 | ✅ `✅ [RESOLVED] ...（此前 CRITICAL）`；收端 Notify 含 `"resolved": true, "previous_level": "critical"` | e3b_resolve_dbus.txt |
| E4 | 去重语义不破（30min 二次同 WARNING 不重复推送） | ✅ 跑#1 `⚠️ [WARNING]` 放行（收端 4 命中）；跑#2（5s 后）`🔇 [去重]` 抑制（收端 0 命中） | e4_run1/run2_*_dbus.txt |
| 延迟 | 触发→到达 ≤30s | ✅ **36ms**（调用→收端 Notify） | latency.md |

**收端证据法**：`dbus-monitor --session "interface='org.freedesktop.Notifications'"` 捕获守护进程实际收到的 `member=Notify`（app_name=`fusiontrader-monitor`/title/body/详情逐字段）——为收件端（通知守护进程）真实到达记录，非仅 `notify-send exit=0`。

**E3/E4 触发法（受控、还原）**：临时阈值操控——E3a 收紧 daily_market_cap `max_age_days` 3→1（warning→critical 升级，维度二无窗口拦截→放行）；E3b 调高 stock_disclosure_schedule `max_age_hours` 192→300（→info/passed，维度三 resolve 放行）；E4 调至 220（warning 区间，E3b 后 last_alert_time=null → 首次放行，二次去重）。**全部精确还原**，终检 config 与 `config_baseline.yaml` 差仅 notify_cmd 块（24 表阈值逐字节未动）；测试表状态文件已恢复基线（消除测试痕迹）。

## 四、反例自查（§三 · C1/C2/C3）

1. **C1（notify_cmd 为空/无效 → 驳回）**：`notify_cmd` 非空、命令真实可达（E1/E3 到达实证）→ 不成立 ✅
2. **C2（推送失败静默 → 驳回）**：`returncode != 0` 检查 + stderr 如实打印；失败时告警已落文件（_handle_result 先行），下次心跳/窗口重试 → 非静默，不成立 ✅
3. **C3（去重语义破坏 → 驳回）**：E4 实测 30min 内二次同 WARNING 不重复推送（收端 0 命中）；resolve/critical 心跳逻辑未触碰 → 语义未破，不成立 ✅

## 五、三必答

- **数据口径声明**：**未动**——本单全部只读探测（mode=ro）+ 推送通道；24 表判定阈值零变化（临时收紧/调高已还原，diff=仅 notify_cmd 块）；零生产库写；无任何口径改写、无第三套复权/价格口径。
- **指标来源声明**：**未动**——`src/indicators/` 与盘后/实时管线零改动；本单不触碰指标计算/因子/选股模块，R4/R5 不受影响。
- **未成交/未执行记录**：不涉及——无回测、无信号、无交易。

## 六、交付硬自检（PM-892 定版 · 三行）

1. **交付件**：`虚拟团队/流转/交付-DS-DE-260-…-数据工程.md`，首行「# 交付：DS-DE-260」✅；mtime 晚于派单（PM-951）✅
2. **取证**：`data/dsde260/` 逐文件非零自查=0（0 字节无）；清单——`channel_config.md`(1,272) / `config_baseline.yaml`(16,621) / `e2e_evidence.md`(2,803) / `e3a_critical_dbus.txt`(2,941) / `e3b_resolve_dbus.txt`(3,105) / `e4_run1_warning_dbus.txt`(35,869) / `e4_run2_dedup_dbus.txt`(372) / `latency.md`(479) / `latency_dbus.txt`(2,550) / `set_threshold.py`(1,219) / `smoke_test.md`(797) / `smoke_dbus_capture.txt`(2,619) / `state_baseline_*.json`(113/161) ✅
3. **关键验收命令原样输出**：`notify-send` 实测 exit=0 · dbus 捕获 `member=Notify ... "fusiontrader-monitor" ... "FusionTrader CRITICAL - data_freshness_check"` · `🔴 [CRITICAL] daily_market_cap 容忍1` · `✅ [RESOLVED] ...（此前 CRITICAL）` · `🔇 [去重] [WARNING]`（收端 0 命中）· 延迟 0.036s ✅

## 七、边界与遗留

- **状态**：**交付件已落盘，待 PM 受理检查→粗评**。有配置+代码改动 → 公共条款 §四 必派 R11（PM-952 预取）。索引 #543 状态行与变更流水由 PM 本线追加，数据工程不改主表。
- **代码改动**：`scripts/monitor_tasks.py`（+29/-1，仅 `_send_notification` + `import shlex`）；`config/monitor_tasks.yaml`（notify_cmd 块 +3 行）。未 commit；`data/` 不入 git。DS-DE-257/258 的 config 既有改动未受影响（本单只叠加 notify_cmd）。
- **未碰**：派单文件、unit/timer、sudo、server.py/任何代码（除推送调用点）、在办单（#541/#542/#529/#505）、其他表索引、git add 生产数据、monitor 判定/去重逻辑（should_alert/_handle_result/阈值）。
- **遗留**：notify-send 为同机通知（守护进程在桌面会话内才可达）——如后续需异地可达，按 §一.1 重新报 PM 换 webhook/SMTP（需凭证）；`set_threshold.py` 为测试辅助（`data/` 不入 git，可留作复验工具）。
- **真实告警现状（非本单造成）**：基线探针显示 5 表存量 CRITICAL（stock_disclosure_schedule/stock_l4_fund_flow_eastmoney/stock_dzjy_factor/stock_gdhq_factor/stock_industry）+ 多表 WARNING（含 stock_daily 滞后 2 工作日）——为数据侧真实滞后，本单仅接通出口使这些告警可推送，未改判定阈值。

*数据工程 · 2026-12-03 · DE-272 · DS-DE-260 · 待 PM 受理*
