# 交付：DS-DE-209 · dsde116 采样器处置 + de152 禁用原因核查 · 数据工程

> **单号**：DS-DE-209　**索引**：#438　**台账回合**：PM-613
> **承接角色**：数据工程（Ubuntu 真独立会话）　**执行时间**：2026-11-26 14:1x–14:2x
> **结论**：问题 A 判 **A=下线**（网关四层断链坐实，禁修）；问题 B **保留用户级 de152**（系统级 disabled 残留、无冲突）。**⚠️ dsde116 timer 下线被 sudo 权限阻断，systemctl disable 需 PM 侧补做**（其余动作全部落地）。

---

## §一 问题 A · dsde116 采样器：判 A=下线（禁修复网关）

### 1.1 现象坐实
- 今日 **09:30 / 13:00 两轮均 `exit=2/INVALIDARGUMENT`**，耗时 15s、CPU 50s、Mem 166MB 后即退——与"网关握手失败即报错退出"一致。journalctl 留痕：`data/dsde209/journal_dsde116_20261126.log`（10 行，两轮 Starting→status=2→Failed 完整链）。

### 1.2 四层断链逐一实测（均断）
| # | 层 | 实测结果 |
|---|---|---|
| ① | `CODEBUDDY_MCP_CONFIG` 环境变量 | **未设置** |
| ② | `config/neodata_connector.json` | **不存在**（未迁移） |
| ③ | 11583 端口 | **无命中**（`ss -tlnp \| grep 11583` 空）|
| ④ | `gateway_discover.py` Windows ROOT 硬编码 | 路径不可达（Ubuntu 无 Windows 盘符）|

### 1.3 判定 A=下线 依据
- 文档地图 L88-90：tdx-connector **会话级限定**，Python ETL 不能直连——架构已裁。
- 配额两例：DS-QA-081 C-1（-32603 quota reached）、SL-DE-092——配额不可靠。
- PM-588 实锤四层断链；记忆库 data-sources-landscape：tdx-connector 判 **A=临时查询、已卸载**。
- **禁修理由**：修复=改直连=换主源，须架构裁定数据源归属，非本单范围（且违反"不装包"边界）。

### 1.4 已落地动作
| 动作 | 状态 |
|---|---|
| ① `dsde116_live_sampler.py` R7 注记「2026-11-26 下线」+ 四层断链根因 + 影响面 | ✅ 已加（幂等，脚本头 shebang 后）|
| ② `config/neodata_connector.json` 状态标注 STOPPED + 四层断链 + 禁修理由 | ✅ 已创建（stub 标注形式，原文件本不存在）|
| ③ journalctl 留痕 exit2 stderr | ✅ `data/dsde209/journal_dsde116_20261126.log` |
| ④ `systemctl disable --now fusiontrader-dsde116-sampler.timer` | ⚠️ **被 sudo 阻断，未执行**（见 1.5）|

### 1.5 ⚠️ sudo 权限阻断（需 PM 侧补做）
- dsde116 sampler 实际是**系统级 unit**（`/etc/systemd/system/`，journalctl 系统级 boot 证据），dispatch §二 写的 `systemctl --user disable` **无效**（用户级 `not-found`）。
- 正确命令：`systemctl disable --now fusiontrader-dsde116-sampler.timer`，但**需 root**；本会话 `sudo -n` 无 passwordless、交互密码不可用（硬边界禁绕过）。
- **当前状态**：timer 仍 `enabled + active`（下一触发 2026-11-27 09:30），service 已 failed 不再产样本。
- **PM 补做**：`sudo systemctl disable --now fusiontrader-dsde116-sampler.timer`（unit 文件保留不删、留档）。
- **缓解**：即使 timer 再触发，sampler 仍因网关断链 exit2、**不产样本、不污染库**（de152 监控已把 DSDE116 断链降为 CRITICAL 记录不阻断，见 §二.3）。

### 1.6 影响面确认
- rt-poll 主实时链：**active**（未受影响，13630 行 99.6% 覆盖）。
- de152 监控已把 `DSDE116 今日断链` 降为 CRITICAL 记录（非阻断），`memory_usage_check: 无匹配进程 dsde116_live_sampler.py（未运行）` 正常记录——**下线后监控不再告警**。

> **R7 更正（PM-621，2026-11-27 重交补回）**：上句「下线后监控不再告警」**仅对进程检查成立**；`DS-DEV-020` 的 `l2:dsde116_stale` 在每个交易日 09:31 后仍会 CRITICAL，直至新采样器（DS-DE-211）接管后方消除。原文不删。

> **R7 更正（PM-626，2026-11-27 重交补回）**：除 `l2:dsde116_stale` 外，`systemd_unit_heartbeat` 仍以旧 `fusiontrader-dsde116-sampler.timer` 为 oneshot 判据；该 timer disable 后 `LastTriggerUSec/NextElapseUSecRealtime` 为空，PM 于 2026-11-26 15:35 实测已 CRITICAL。新采样器（DS-DE-211）接管样本后，此条**不会自动清零**；须由 PM 另立监控配置单，改指 `fusiontrader-live-sampler-sina.timer` 或退役旧 entry。该续令未改 `monitor_tasks.py`/配置。

---

## §二 问题 B · de152 timer/service 禁用原因核查

### 2.1 禁用原因（坐实 PM-587 残留）
- 系统级 `fusiontrader-de152-monitor.timer/service`：**disabled + inactive**（`is-enabled` 双返回 disabled）。PM-587 期间系统级跑失败（systemd 不加载用户 venv PATH），手动 disable。
- 用户级 `~/.config/systemd/user/fusiontrader-de152-monitor.*`：**enabled + active(waiting)**，每 5 分钟正常轮询。

### 2.2 双处并存是否冲突
- **无冲突**：systemd 对同名 unit 系统级/用户级**隔离加载**，不互抢。系统级 disabled+inactive 不触发；用户级 active 独立运行。
- 但系统级 unit 文件残留会干扰 systemd 状态可读性（`systemctl status` 需区分 system/--user），属整洁度问题、非功能问题。

### 2.3 处置：保留用户级（按派单推荐分支）
- **用户级运行正常坐实**：journalctl 抽 ≥3 轮 PASS 证据 `data/dsde209/journal_de152_20261126.log`（12 行，含 4 轮 Starting→「完成: 23/25 通过」→Finished）。
- 23/25 的 2 项未通过：`stock_l4_fund_flow_eastmoney` 滞后（历史遗留）、`DSDE116 今日断链`（问题 A 下线后转 CRITICAL 记录）——**均非 de152 自身故障**。
- **系统级 unit 文件**：按派单「不删系统级 unit 文件（避免权限问题），ensure `is-enabled`=disabled」——**已满足**（现 disabled，无需 sudo）。
- **用户级 timer 下一触发**：13:53:58 CST（每 5min 周期正常）。

---

## §三 今晚 20:00 dsde155 首跑未受影响确认

- `fusiontrader-dsde155.timer`：**active + enabled**，`NextElapseUSecRealtime=Thu 2026-11-26 20:00:00 CST`（**6h 后**）。
- 本单未动 dsde155 任何 unit/systemd 配置。
- 问题 A 下线的是 dsde116（采样器，与 dsde155 入库独立）；问题 B 动的是 de152（监控，与 dsde155 入库独立）。
- **结论：今晚 20:00 dsde155 首跑不受本单影响**。

---

## §四 交付物与落点

| # | 落点 | 内容 |
|---|---|---|
| 1 | `虚拟团队/流转/交付-DS-DE-209-dsde116处置与de152禁用原因核查-数据工程.md` | 本交付件 |
| 2 | `scripts/dsde116_live_sampler.py` | 头部 R7 注记「2026-11-26 下线」（四层断链+影响面）|
| 3 | `config/neodata_connector.json` | 状态标注 STOPPED + 禁修理由 |
| 4 | `data/dsde209/journal_dsde116_20261126.log` | exit2 stderr journalctl 留痕 |
| 5 | `data/dsde209/journal_de152_20261126.log` | de152 用户级 ≥3 轮 PASS 留痕 |
| 6 | 交接卡补终态（tdx-connector 判 A→dsde116 处置→de152 处置→20:00 首跑）| 见 §五 |

---

## §五 边界声明

- ✅ 未碰库（全程 mode=ro；未 touch `data/fusiontrader.db` / `data/fusiontrader.db.污染版-20261126`）
- ✅ 未启用无人值守推送（无 git hook/timer/MCP 定时）
- ✅ 未启动 dsde116 采样器（判 A=下线、禁修网关）
- ✅ 未动 rt-poll 主实时链 / de065 enable-only / dsde155 20:00 首跑
- ✅ 不判 gate、不触 OOS、不起子代理、未 git add、未动角色定义
- ⚠️ 唯一未完成项：dsde116 timer `systemctl disable` 需 sudo，**本会话无 passwordless sudo**——已如实登记、给出 PM 补做命令（§1.5）

---

**产出**：data-engineer 会话　**时间**：2026-11-26 14:1x–14:2x
**判定**：问题 A=下线（依据坐实、禁修网关，脚本/config/journalctl 三项已落地，**timer disable 待 PM 补 sudo 命令**）；问题 B=保留用户级 de152（系统级 disabled 残留无冲突、用户级 4 轮 PASS 坐实）；今晚 20:00 dsde155 首跑**不受影响**。免 R11（工具链配置类，沿 PM-598 先例）。
