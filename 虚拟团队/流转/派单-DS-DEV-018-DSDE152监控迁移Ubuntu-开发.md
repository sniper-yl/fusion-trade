# 派单：DS-DEV-018 · DS-DE-152 监控迁移 Ubuntu

> **单号**：DS-DEV-018　**索引**：#421　**台账回合**：PM-575
> **派发角色**：PM　**承接角色**：**开发**
> **任务性质**：代码实现（协调线 PM 结案）
> **立单时间**：2026-11-26　**优先级**：P0 · 明日切换前必须完成

---

## §一 任务目标

把 DS-DE-152 监控守护进程（`scripts/monitor_tasks.py`）从 Windows 迁移到 Ubuntu，跑通 8 项检查且无误报。

---

## §二 改造范围（3 处 Windows 依赖）

### 1. `scripts/monitor_tasks.py` L181–209 心跳

**现状**：PowerShell `Get-ScheduledTaskInfo`，Ubuntu 无此命令。

**改为**：`systemctl` 读法，按对象类型分流：

| kind | 对象 | 判定逻辑 |
|------|------|----------|
| `service` | 2 个常驻（realtime-poll / de065-bmonitor 之外的一般常驻） | 按 `ActiveState/SubState`：active=通过，否则告警 |
| `enable_only` | `de065-bmonitor`（设计上只 enable 不 start） | 按「已 enable 且 is-failed=假」判通过；inactive 是正常 |
| `timer` | 5 个 oneshot service（经对应 timer 判） | 按 timer 的 `LastTriggerUSec` 判延迟 |

**过渡期关键**：7 个业务 unit 尚未安装（`systemctl is-enabled` 返回 `not-found`），心跳须区分：
- `not-found` → **warning（transitional，installed=false）**
- `inactive/dead` → 正常判定路径（oneshot 跑完退出不误报）

---

### 2. `config/monitor_tasks.yaml` 路径 + 任务名

**改动**：
- L91/92（D:/.../data、C:/）→ `/home/kelvin/workbuddy/fusion-trade/data`、`/`
- L107（D:/.../fusiontrader.db）→ `/home/kelvin/workbuddy/fusion-trade/data/fusiontrader.db`
- L35–53 Windows 任务名 → systemd unit 名（映射见 `scripts/systemd/install_all_units.sh`）

**映射表**：

| Windows 任务名 | systemd unit | kind |
|---------------|--------------|------|
| FusionTrader-RealtimePoll | fusiontrader-realtime-poll.service | service |
| FusionTrader-DE065-BMonitor | fusiontrader-de065-bmonitor.service | enable_only |
| FusionTrader-DSDE116-Sampler | fusiontrader-dsde116-sampler.timer | timer |
| FusionTrader-DSDE118-DisclosureScheduler | fusiontrader-dsde118-disclosure.timer | timer |
| FusionTrader-DSDE119-Spotcheck | fusiontrader-dsde119-spotcheck.timer | timer |
| FusionTrader-PostCloseIntegrityGuard | fusiontrader-dsde125-guard.timer | timer |
| FusionTrader-DSDE122-MonthlySpotcheck | fusiontrader-dsde122-monthly.timer | timer |
| （新增）DSDE155-DailyUpdate | fusiontrader-dsde155.timer | timer |

**阈值调整**（按各 timer 触发周期）：
- dsde116（交易日 09:30/13:00）：warn 8h / crit 40h
- dsde118（每周五 16:00）：warn 170h / crit 176h
- dsde119（每日 18:30）：warn 26h / crit 30h
- dsde125（每日 17:30）：warn 26h / crit 30h
- dsde122（每月 1 日 17:40）：warn 744h / crit 800h
- dsde155（每日 20:00）：warn 26h / crit 30h

---

### 3. 磁盘检查（无需改代码）

`os.statvfs` Linux 分支已存在（`scripts/monitor_tasks.py` L668–698），只改配置路径。

---

## §三 新增 de152 systemd 单元

### `scripts/systemd/fusiontrader-de152-monitor.service`

```ini
[Unit]
Description=FusionTrader DE152 Monitor · 业务任务监控守护（oneshot --once，每 5 分钟触发）
Documentation=file:///home/kelvin/workbuddy/fusion-trade/docs

[Service]
Type=oneshot
User=kelvin
WorkingDirectory=/home/kelvin/workbuddy/fusion-trade
Environment=PYTHONUNBUFFERED=1
ExecStart=/home/kelvin/workbuddy/fusion-trade/.venv/bin/python -u scripts/monitor_tasks.py --once
StandardOutput=append:/home/kelvin/workbuddy/fusion-trade/data/monitor/logs/de152_stdout.log
StandardError=append:/home/kelvin/workbuddy/fusion-trade/data/monitor/logs/de152_stderr.log
TimeoutStartSec=240

[Install]
WantedBy=multi-user.target
```

### `scripts/systemd/fusiontrader-de152-monitor.timer`

```ini
[Unit]
Description=DE152 monitor trigger · 每 5 分钟（原 Windows 每 5 分钟 --once 语义）

[Timer]
OnBootSec=2min
OnUnitActiveSec=5min
Persistent=false
AccuracySec=10s
Unit=fusiontrader-de152-monitor.service

[Install]
WantedBy=timers.target
```

### 纳入安装器 `scripts/systemd/install_all_units.sh`

- `fusiontrader-de152-monitor.service` 入 `ONESHOOT` 数组
- `fusiontrader-de152-monitor.timer` 入 `TIMERS` 数组

---

## §四 硬边界

- ✅ 写 `scripts/monitor_tasks.py`、`config/monitor_tasks.yaml`、`scripts/systemd/install_all_units.sh`、新增 `fusiontrader-de152-monitor.*`
- ❌ 不碰 `data/fusiontrader.db`（adj_factor 回补归数据工程 DS-DE-XXX，与本单无关）
- ❌ 不判 gate、不触 OOS、不升 admission、不起子代理
- ❌ 不装包（psutil 已在 requirements.txt，venv 已装）

---

## §五 验收门槛（逐项可勾选）

- [ ] **判据 1**：`scripts/monitor_tasks.py` py_compile 通过、import psutil/yaml 无错
- [ ] **判据 2**：`config/monitor_tasks.yaml` YAML parse 通过、8 项检查逐项标注改/未改
- [ ] **判据 3**：`fusiontrader-de152-monitor.service/.timer` systemd-analyze verify 通过（exit=0）
- [ ] **判据 4**：`install_all_units.sh` bash -n 通过
- [ ] **判据 5**：`--once` 实测 8 项检查，**逐项输出真实状态**（info/warning/critical），**无误报**（过渡期 7 unit 未装→warning 而非 critical「从未运行」）
- [ ] **判据 6**：self-check 报告落 `data/dsde152/self_check_report.md`，含实测命令输出、8 项逐项判定、误报清零证据

---

## §六 交付物

| # | 文件/路径 | 性质 |
|---|-----------|------|
| 1 | `scripts/monitor_tasks.py` | 修改 |
| 2 | `config/monitor_tasks.yaml` | 修改 |
| 3 | `scripts/systemd/install_all_units.sh` | 修改 |
| 4 | `scripts/systemd/fusiontrader-de152-monitor.service` | 新增 |
| 5 | `scripts/systemd/fusiontrader-de152-monitor.timer` | 新增 |
| 6 | `data/dsde152/self_check_report.md` | 新增 |

---

## §七 交付后流程

1. 开发交付 → 交回 PM 做粗评审（**PM 须自己跑 `--once` 验证，不只读交付件**）
2. PM 粗评通过 → PM 派测试/质量独立复核（DS-QA-XXX）
3. 测试/质量复核报告到账 → PM 采信结案

---

*PM 派单 · 2026-11-26 · DS-DEV-018*