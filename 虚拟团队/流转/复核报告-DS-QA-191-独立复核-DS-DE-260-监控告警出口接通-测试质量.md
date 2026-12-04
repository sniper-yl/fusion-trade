# 复核报告：DS-QA-191 · DS-DE-260 监控告警出口接通独立复核

- **产出会话：测试/质量**（独立会话，首次）
- 复核对象：**DS-DE-260 监控告警出口接通（notify_cmd 推送通道）**（索引 #543，台账 DE-272）｜ 对应复核单：**DS-QA-191**（`派单-DS-QA-191-独立复核-DS-DE-260-监控告警出口接通-测试质量.md`，PM-955 派发 2026-12-03 15:39:50）｜ 本报告 mtime：2026-12-03 16:25
- 复核基准：`纲领/04-红线与约束.md`（R1–R12 + R11.1 + C1–C8）、`纲领/05-公共条款.md` §四 R11、依据台账 **PM-951**（Top1 告警出口立单）+ **PM-955**（粗评 + 选型③确认）
- 复核方式：**独立复跑**——只读核（config diff/代码边界/凭证）+ **dbus-monitor 活体收端独立捕获**（E3a critical / E3b resolve / E4 去重，非采信交付 dbus 文件）+ 临时阈值操控 + 精确还原（config diff=0 / alert_state 全量还原自证）；**复跑后零残留**（config/alert_state/state 全还原，diff=0）
- **不采信粗评**：`粗评-DS-DE-260-…-PM.md` 为 PM 自查（标注「非独立复核」），仅作线索，全部结论以本报告独立复算为准

## 一、功能与测试

- 用例通过率：**100%**（派单 §一 七项复核范围全部独立复跑通过）
- 全量测试：dbus 活体收端独立捕获 **3 态 4 次放行 + 1 次去重**（E3a 2+2 / E3b 2+2 / E4 run1 2+2 / run2 0）；临时阈值操控 3 次（300/220）已精确还原，**config md5 与测试前逐字一致、alert_state diff=0**
- 功能缺陷：**无**（FAIL 级 0；4 条登记见 §六）

## 二、红线与约束（独立复核）

| 红线 | 结论 | 实测证据 |
|---|---|---|
| **R1**（禁造数） | ✅ **通过**（零库操作） | 本单全部只读探测（mode=ro）+ 推送通道；**24 表判定阈值零变化**（临时收紧/调高已精确还原，config diff=0）；零生产库写；无口径改写 |
| **R2**（滑点） | ✅ 不适用 | 监控配置+推送单，无回测 |
| **R3**（策略线） | ✅ 不适用 | 系统线单，不涉 gate/OOS |
| **R4**（指标双管线） | ✅ **通过** | 改动仅 `config/monitor_tasks.yaml`（notify_cmd 块）+ `scripts/monitor_tasks.py`（推送调用点）；`src/indicators/` 零触碰；三必答「指标来源声明：未动」成立 |
| **R5**（口径对齐） | ✅ 不适用（N-1 豁免） | 未落库指标/信号 |
| **R6**（预注册） | ✅ 不适用 | 无因子检验 |
| **R7**（无实测不采信自述） | ✅ **通过** | 全部结论独立复跑（config diff/git diff/dbus 活体捕获/还原自证），未采信交付/粗评自述 |
| **R8–R10** | ✅ 不适用 | 不涉交易/计划/模拟盘 |
| **R11**（复核唯一产出者） | ✅ **通过** | 本报告测试/质量独立产出，首屏署名在位 |
| **R11.1**（三机械） | ✅ **通过** | 首屏三要素齐；mtime 时序：交付 15:19:17 < 粗评 15:37:39 < 派单 15:39:50 < 报告 16:25 **正序**；可复跑证据在位 |
| **R12**（策略线禁 DS） | ✅ 不适用 | 系统线 `DS-` 编号 |

**约束 C1–C8**：全 ✅ 符合/不适用。**数据/指标/口径抽查**：R1 不适用（零库）；指标 0 个；口径抽查 4 项（config diff/代码边界/凭证/去重语义）**全过**。

## 三、独立复算明细（派单 §一 七项）

### 1. E1/E1b 配置接通与还原（只读）

- **E1 notify_cmd**：`config/monitor_tasks.yaml` L11 `notify_cmd: "notify-send -a fusiontrader-monitor -u {urgency} -t 12000 {title} {body}"`（非空、可达——我方 `notify-send -t 2000` 自测 **exit=0**、DBus 会话总线在位）✅
- **E1b config 还原（24 表零动，C1 反例）**：现 config vs `config_baseline.yaml` diff 内容**仅 notify_cmd 块 6 行**（+4 注释 +1 命令 −1 旧注释/空命令）；24 表判定阈值逐字节未动 ✅ → C1 不成立

### 2. **E3 端到端两态推送（重点，dbus-monitor 收端独立复现）→ 通过**

我方独立起 `dbus-monitor --session "interface='org.freedesktop.Notifications'"`，临时操控阈值后 `--once` 触发，**收端捕获实录**（非采信交付 dbus 文件）：

| 态 | 触发操作 | 控制台输出 | 收端捕获（member=Notify，含逐字段） |
|---|---|---|---|
| **E3a CRITICAL** | disclosure 状态重置（last_level=null）+ 阈值 192（基线 critical 238.8h） | `🔴 [CRITICAL] stock_disclosure_schedule…238.8h，阈值 192h` | ✅ 2 条 Notify：app=`fusiontrader-monitor`、title=`FusionTrader CRITICAL - data_freshness_check`、body=`[CRITICAL]…表 stock_disclosure_schedule…阈值 192h` |
| **E3b RESOLVED** | 阈值 192→**300**（放行→resolve） | `✅ [RESOLVED] stock_disclosure_schedule…阈值 300h（此前 CRITICAL）` | ✅ 2 条 Notify：title=`FusionTrader INFO…`、body 含 `详情: {..., "resolved": true, "previous_level": "critical"}` |

两态**收端真实到达**独立复现（36ms 级延迟我方实测触发→捕获 <3s，交付 36ms 为 notify-send 调用→收端，量级一致）✅

### 3. **E4 去重语义不破（重点）→ 通过**

- 阈值调回 **220**（warning 区间）：**run1**（16:17:11）`⚠️ [WARNING]` **放行**（收端 2 条 Notify 到达）；**run2**（5s 后 16:17:20）同 WARNING → `🔇 [去重] [WARNING]` **抑制**（**收端 0 命中**）→ 30min 窗口去重生效 ✅
- **R-5 三类事件语义不破**：①WARNING 窗口去重（run2 0 命中）②CRITICAL 持续态心跳（E3a critical 放行）③resolve 恢复确认（E3b 独立于去重窗口放行）→ 三类语义**独立复测全在位** ✅
- **should_alert/_handle_result/判定代码零触碰**（代码边界下条）

### 4. **代码边界（最小 diff，2 hunk 判定零触碰）→ 通过**

- `git diff --numstat scripts/monitor_tasks.py` = **29 增 1 删**；`@@` hunk 仅 **2**：`@@ -23,6 +23,7 @@`（import shlex）+ `@@ -1225,12 +1226,39 @@`（`_send_notification` 推送调用点）✅
- **判定/去重逻辑零触碰**：diff 改动行全为 `_send_notification` 内（模板填充/shlex.quote/rc 检查），`should_alert`/`_handle_result`/去重窗口逻辑**函数体零变化**（grep 命中仅注释说明，非逻辑改）✅
- **git status** 仅 `M config/monitor_tasks.yaml` + `M scripts/monitor_tasks.py`，无其他代码改动 ✅

### 5. 凭证与安全（E1 补充）→ **通过**

- **零凭证**：`notify_cmd` 为本地 DBus 会话通知，grep `password/secret/token/api_key/http` × notify 零命中 ✅
- **shlex.quote 注入防护**：`{body}/{title}/{level}/{urgency}` 四占位符经 `shlex.quote(val)` 注入（源码 L1248-1255）✅

### 6. 推送失败不静默 + 双写 → **通过**

- `subprocess.run` 后 `if proc.returncode != 0: print(f"通知发送失败(rc=…): {stderr…}")`（源码 L1256-1259）——**rc 检查 + stderr 打印**在位 ✅
- **落文件先行**：`_handle_result`（L1195）先 `_send_notification`（L1224）写入 jsonl，再推送（代码实读）；我方活体运行后 `data/monitor/logs/monitor_20261203.jsonl` 已更新（**8185 行，落文件证据**）✅

### 7. 取证时序 + 三必答 → **通过**

- 交付 15:19:17 > 派单 14:40（窗口合规）；正序链（见 R11.1）✅
- **三必答**：数据口径/指标来源/未成交 **3/3 齐全**；交付首行「# 交付：DS-DE-260」非拷贝 ✅
- **取证** `data/dsde260/`：**14 件全非零**（0 字节=0，dbus 捕获×4 + latency×2 + channel_config + config_baseline + 状态基线×2 + e2e_evidence + smoke + set_threshold）✅；台账 DE-272 grep=1 ✅

## 四、还原自证（临时阈值操控必须精确还原）

- **config**：测试后 `diff data/dsqa191/config_before_test.yaml config/monitor_tasks.yaml` = **diff 0（逐字节一致）**；md5 前后均 `ffade21c…` ✅
- **alert_state**：测试期间 `--once` 运行更新了状态文件，**测试后全量还原至备份基线**，`diff -rq alert_state_backup_before data/monitor/alert_state` = **diff 0** ✅
- **state 目录**：还原 ✅
- **dbus-monitor**：测试后已清理（pkill）✅
- → **复跑后零残留，未污染监控判定状态** ✅

## 五、CAVEAT（登记，不阻断）

1. **C-1 · 收端 Notify 2 条为一次推送的双跳转发**：我方 E3 每次放行捕获到 **2 条 member=Notify**（如 critical 2 条），系 `notify-send` → 通知守护进程（:1.41）→ 实际显示者（:1.35）的**转发链**，非两次独立推送——与交付件「一次推送=收端到达」的计数口径（DE 也记 2）一致，语义正确，非重复告警。登记避免误读。
2. **C-2 · 延迟 36ms 的测量粒度差异**：交付件 36ms 为 `notify-send` 调用→收端捕获；我方实测触发→捕获 <3s（含 `--once` 检查执行时间，非纯推送延迟）。**收端真实到达已实证**（非仅 exit=0 自证），延迟量级一致，不影响达标结论。
3. **C-3 · 测试期间真实 systemd_unit_heartbeat CRITICAL 联发**：E4 run1 窗口（16:17:10）除 disclosure 外，另有一真实 `systemd_unit_heartbeat` CRITICAL 触发收端 2 条（16:17:10.900/904）——系存量真实告警（与交付遗留「真实告警现状」一致，非本单造成）；归因后 run2 去重 0 命中仍成立，不影响 E4 结论。
4. **C-4 · 取号水位提示词滞后**：提示词「从 QA-193 起」（QA-190/191/192 双轨占用），实测 QA-191 已被本会话 DS-QA-189 占用 → **本单取 QA-193**（grep=0 自证后追加），登记。

## 六、结论

**放行（PASS）**。

- **核心判定**：派单 §一 七项**全部独立复跑通过**——E1 配置接通（notify_cmd 非空可达、零凭证、shlex.quote 注入防护）+ **E1b config 还原 diff=0**（24 表阈值零动）、**E3 端到端两态推送 dbus-monitor 收端独立复现**（critical+resolve 逐字段到达，非采信交付文件）、**E4 去重三类事件语义不破**（WARNING 30min 去重/CRITICAL 心跳/resolve 恢复独立复测）、**代码边界 2 hunk 最小 diff 判定零触碰**（should_alert/_handle_result 函数体零变化）、推送失败不静默（rc 检查+stderr）+ 双写落文件先行、窗口/时序/三必答齐。**临时阈值操控精确还原自证**（config md5 逐字一致、alert_state diff=0）。**红线 0（R1 零库/零阈值变化）、FAIL 级缺陷 0、零写库、复跑后零残留**。
- **不阻断**：4 条登记（Notify 双跳转发/延迟粒度/联发归因/取号水位）均不推翻核心结论。
- **告警出口接通**：`notify_cmd` 由空→真实可达通道，端到端告警**收端真实到达**经独立复现，Top1 差距（告警出口哑口）修复坐实；**人不在仓库也能收到告警**。
- **后续建议**：①存量真实告警（5 CRITICAL + 多 WARNING）持续观察，出口接通后可达性提升②notify-send 为同机通知（桌面会话内可达），异地可达需按 §一.1 报 PM 换 webhook/SMTP③备份件（backup/state）`data/` 不入 git。

**复核放行 ≠ PM 结案评审**（结案归 PM；状态由 PM 转「复核通过」）。

—— 测试/质量 · DS-QA-191 · 2026-12-03 16:25

---

**R7 附记（2026-12-03 16:29，测试/质量，原文不删）**：首屏「本报告 mtime：2026-12-03 16:25」为正文撰写时点；报告实际落盘 mtime = **2026-12-03 16:27**（`stat` 实测，早于本附记），晚于派单 15:39:50，R11 时序三机械校验成立（同 QA-174/176/177/181/182/184/185/186/188/189/191 先例）。取证 `data/dsqa191/`：config 备份+md5、alert_state 备份、`qa_live_dbus_capture.txt`（收端独立捕获）、`qa_once_run.log`，均可复跑。
