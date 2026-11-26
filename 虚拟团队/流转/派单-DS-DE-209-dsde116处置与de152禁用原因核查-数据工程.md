# 派单：DS-DE-209 · dsde116 采样器处置（修复或下线）+ de152 禁用原因核查与处置

> **单号**：DS-DE-209　**索引**：#438　**台账回合**：PM-613
> **派发角色**：PM　**承接角色**：**数据工程**
> **任务性质**：核查+判定（可能含修复或下线）
> **立单时间**：2026-11-26　**优先级**：P1

---

## §一 背景与问题陈述

### 问题 A：dsde116 采样器网关断链
- **现象**：今日 09:30 / 13:00 两轮均 exit 2（MCP 网关发现失败：`CODEBUDDY_MCP_CONFIG` 无 + 11583 端口无命中 + `config/*_connector.json` 未迁），无今日样本
- **根因已锁**：PM-588 实锤——四层 fallback 全断，包括 `gateway_discover.py:29` Windows ROOT 硬编码（第四断链层）
- **在册依据**：记忆库 `data-sources-landscape.md`（tdx-connector 判 A=临时查询，已卸载）、台账 PM-588/DS-DE-206 §二

### 问题 B：de152 timer/service "disabled" 模糊态
- **现象**：系统级 `fusiontrader-de152-monitor.timer/service` 显示 disabled/inactive（PM-587 时点），但用户级 systemd 运行中正常（PM-601/PM-609 均记录）
- **疑似根因**：PM-587 期间服务被移至用户级 systemd（`~/.config/systemd/user/`），系统级旧 unit 未清理也未 disable，遗留 disabled 状态
- **需核实**：用户级是否正常、系统级为何 disabled（disable 操作来源）、二者是否冲突（同一名字双处注册）

---

## §二 任务 A：dsde116 判定与处置

### 判定方向（预期 A=下线）
- **文档地图 L88-90**：tdx-connector 会话级限定，Python ETL 不能直连——架构已裁
- **配额两例**（DS-QA-081 C-1 / SL-DE-092）— 配额不可靠
- **Ubuntu 切换后**：gateway_discover 四层断链（Windows ROOT / 无 env / 无 config / 11583 不在本机）

### 处置二选一
| 分支 | 动作 | 交付物 |
|---|---|---|
| **A 下线（预期）** | `systemctl --user disable --now fusiontrader-dsde116-sampler.timer` + 删除 unit 文件或迁移到 `~/.config/systemd/user/`；`config/neodata_connector.json` 标注"已停用"或删除；`scripts/dsde116_live_sampler.py` R7 注记"已于 2026-11-26 下线" | 下线记录 + 原因锚定文档地图 L88-90 |
| **B 修复** | 补 `CODEBUDDY_MCP_CONFIG`（需 Windows 会话侧导出）+ 迁 `config/neodata_connector.json` + 修 `gateway_discover.py:29 ROOT` → **须先架构裁定数据源归属（tdx 已判 A=临时查询，改直连=换主源）** | 修复记录 + 架构裁定引用 |

### 交付要求
- **A 分支**：①`fusiontrader-dsde116-sampler.timer` disable（保留 unit 文件）②`scripts/dsde116_live_sampler.py` R7 注记 ③`config/neodata_connector.json` 状态标注 ④systemctl status 输出留痕 ⑤DS-DE-206/DS-DE-208 相关引用同步（hexin 缺口、gateway 断链）
- **B 分支**：①修复后 --once 实测贴结果（成功样本+时间戳）②`dsde116_live_sampler.py` 改进留痕 ③config/neodata_connector.json 状态标注 ④gateway_discover 断链四层修复记录
- 两分支**都不得影响 rt_realtime_poll**（主实时链，当前 13630 行 99.6% 覆盖）

---

## §三 任务 B：de152 timer/service 禁用原因与处置

### PM 已核现状
- 系统级 `/etc/systemd/system/fusiontrader-de152-monitor.timer/service`：**disabled**（PM-587 期间手动 disable，因当时系统级跑失败）
- 用户级 `~/.config/systemd/user/fusiontrader-de152-monitor.timer/service`：**enabled/active**，每 5 分钟正常轮询（PM-601/609 记录）
- timer 下一触发：13:48:48（正常周期）
- **冲突**：两处同名 unit 并存，系统级 disabled、用户级 active

### 处置二选一
| 分支 | 动作 | 风险 |
|---|---|---|
| **保留用户级（推荐）** | ①确认用户级运行状态正常（journalctl 抽查）②系统级 unit 文件删除或移至备份目录（`/etc/systemd/system/` 移至 `/etc/systemd/system/.disabled/` 或直接 `rm`）③`systemctl daemon-reload` ④验证仅剩用户级 | 用户环境已就绪；系统级残留会干扰 systemd 状态 |
| **恢复系统级** | ①删除用户级 ②`systemctl --system enable --now` ③修复 StandardOutput 权限（需 chown） | 系统级需 User=kelvin 但 systemd 不加载用户环境（PATH 无 venv），已知跑不通 |

### 交付要求
- **保留用户级**：①`journalctl --user -u fusiontrader-de152-monitor.service` 抽 ≥3 轮 PASS 证据 ②系统级 disabled 状态留痕（或清理）③用户级 timer 下一触发时间 ④不删系统级 unit 文件（避免权限问题），但 ensure `systemctl is-enabled` 返回 disabled
- **恢复系统级**：①`sudo systemctl enable --now fusiontrader-de152-monitor.timer` ②修复日志目录权限 ③journalctl PASS 证据
- 两分支**都不得影响今晚 20:00 dsde155 首跑**（dsde155 是系统级，与本 timer 无关；但确认 dsde155 timer 仍 enabled/active）

---

## §四 交付物与落点

| # | 落点 | 内容 |
|---|------|------|
| 1 | `虚拟团队/流转/交付-DS-DE-209-dsde116处置与de152禁用原因核查-数据工程.md` | §二 判定与处置 + §三 禁用原因核查 + 影响面（20:00 首跑）确认 |
| 2 | 交接卡补终态 | tdx-connector 判 A → dsde116 处置 → de152 处置 → 20:00 首跑确认 |

**回报要素**：①dsde116 修复/下线结论 + 依据 ②de152 禁用原因 + 处置 ③20:00 首跑未受影响确认

## §五 硬边界

- ❌ 不得影响今晚 20:00 dsde155 首跑及现有主链路（rt-poll 实时链 13630 行 99.6% 覆盖）
- ❌ 不得改动数据库与回滚基线库（mode=ro、不碰 `data/fusiontrader.db.污染版-20261126`）
- ❌ 不得启动 dsde116 采样器（判 A=下线，禁止修复网关）
- ❌ 不得启用无人值守推送（含 git hook、timer、MCP 定时）
- ❌ 不动角色定义（改者须 sync_agents，本单不涉及）；不判 gate、不触 OOS、不起子代理

## §六 后续流程

数据工程交付 → PM 亲验（journalctl / systemctl / 库面）→ 免 R11（工具链配置类，沿 PM-598 先例）→ 结案。

---

*PM 派单 · 2026-11-26 · DS-DE-209*