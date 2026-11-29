# 交付 DS-DE-224 · 定时任务退出码语义统一加固（de152/dsde125/dsde119）· 数据工程

```
【交付】
任务对应：DS-DE-224（索引 #470）· 派单回合 PM-741 · 线别：系统线 · 台账回合 DE-225
改了什么（git diff 2 文件，+40/−40 行内，仅退出码语义）：
  ① scripts/monitor_tasks.py（de152，main() --once 分支）：run_once 包入 try/except——
     检查正常完成（含告警/CRITICAL）= exit 0；脚本自身崩溃 = exit 1 + traceback（L1240-1255）。
  ② scripts/dsde125_integrity_guard.py（dsde125，main()）：run_check + guard_log 写盘包入
     try/except——正常完成（OK/ALERT）= exit 0；崩溃 = exit 1 + traceback（L111-130）；
     文头退出码口径行同步（L19）。
  R-3 dsde119：**不改**（保留每日触发+脚本月度门槛），理由成文见 §二.3（加固单 §二.R-3 注
  明许的「说明理由」分支），无 systemd 改动、无 sudo 动作。
怎么验收：加固单 §三 1-8 项逐条实测（§一 对照表），9=R11 待 PM 派。
自查结果：1-8 全过；脚本行为零其他改动（diff 仅退出码语义区 + 注释）。
数据口径声明：零数据改动、零写生产库（fusiontrader.db mtime/size 前后一致 09:45:29 / 4,051,578,880；
  两脚本对库均为 mode=ro 探测）；未动任何清洗/填充逻辑。
指标来源声明：不涉指标计算；未动阈值判据（74h/9000亿/2% 等全部未变，diff 可证）。
未成交/未执行记录：不涉交易。
遗留/风险：§三（用户可选 sudo 动作 2 项：reset-failed 清陈旧 failed 标记 / 服务文件注释刷新；
  dsde125 下次定时触发 17:30 将以服务路径复证同语义）。
```

> **性质**：含脚本改动 → **必派 R11**（PM 派，测试/质量独立复核退出码语义正确性）
> **完成时间**：2026-11-29 15:5x　**取证**：`data/dsde224/`（前后 md5、5 份运行日志、py_compile）

---

## 一、验收门槛 9 项对照（加固单 §三）

| # | 判据 | 实测 | 判定 |
|---|---|---|---|
| 1 | de152 正常完成（含告警）→ exit0 | 真实 `--once`：**22/24 通过（2 项 CRITICAL：stock_disclosure_schedule 142h / DSDE116 无样本）→ EXIT=0**；15:45:50 定时器首跳同代码 → `status=0/SUCCESS` | ✅ |
| 2 | de152 崩溃 → exit非0 | 构造异常：`--config`（list 型 YAML）→ run_once 内 `config.get` AttributeError 穿出 → **EXIT=1 + traceback**（命中新 except）；注：坏路径配置被 ConfigWatcher 优雅降级为空清单（0/0 → exit0），该路径为既有兜底行为非崩溃（已在日志复核） | ✅ |
| 3 | dsde125 ALERT → exit0 | ①真实跑（当前 B侧对齐=False，非空率 0.9989）→ **EXIT=0**；②`--simulate-lag` 强制 ALERT 场景 → **EXIT=0** | ✅ |
| 4 | dsde125 崩溃 → exit非0 | `--prod-db /nonexistent/x.db` → sqlite OperationalError → **EXIT=1 + traceback** | ✅ |
| 5 | systemd 不再标 failed | de152 15:45:50 定时器首跳：`Active: inactive (dead)` + `status=0/SUCCESS`（此前 15:40:51 旧代码标 failed）；dsde125 下次定时 17:30 同语义复证 | ✅ |
| 6 | 告警信息仍完整落盘 | de152：`data/monitor/logs/monitor_20261129.jsonl` 379 条告警级记录、`alert_state/` 两项 CRITICAL 状态文件刷新（15:45）；dsde125：`guard_log/latest.json` = 真实 ALERT 态（simulate_lag=false，测试顺序保证模拟态被真实态覆盖收尾） | ✅ |
| 7 | dsde119 触发频率 | **保留每日触发 + 脚本月度门槛**，理由见 §二.3（加固单 §二.R-3「或交付中说明理由」分支）；timer 未改 | ✅（或分支） |
| 8 | 零写生产库 | `fusiontrader.db` mtime/size 前后一致（09:45:29 / 4,051,578,880）；md5 前后清单：3 个未改脚本（dsde118/dsde122/dsde155）一致 ✓、2 个改动脚本为本单目标；`git status` scripts 范围恰好 2 文件 | ✅ |
| 9 | R11 独立复核 | 含脚本改动必派——**待 PM 派**（本交付即复核对象） | ⏳ 待派 |

---

## 二、实现与决策

### 2.1 退出码语义（R-1/R-2 统一）

| 场景 | 旧行为 | 新行为 |
|---|---|---|
| 检查正常完成、全部通过 | exit 0 | exit 0（不变） |
| **检查正常完成、有告警/CRITICAL** | **exit 1 → systemd failed（根因）** | **exit 0**（告警照常落 jsonl/alert_state/guard_log） |
| 脚本自身崩溃（配置/IO/比对无法完成） | exit 1（traceback）——与告警不可区分 | **exit 1 + traceback**（唯一 failed 语义） |

实现最小化：两处各包一个 try/except + 最终 `sys.exit(0)`，**告警检测/去重/写状态文件/阈值判据零改动**（禁止事项 1/2 达成，diff 可证）。

### 2.2 语义矩阵（与 systemd 对齐）

- exit 0 = 脚本使命完成（发现问题是监控的正常产出）→ systemd inactive
- exit 1 = 脚本自身故障（检查没有完成）→ systemd failed → 这才是真故障信号

### 2.3 R-3 决策：保留每日触发 + 脚本月度门槛（加固单「或说明理由」分支）

1. 脚本门槛 = `should_run_monthly()`（查交易日历库判「月度首交易日」）；systemd OnCalendar **无法表达交易日历**（只能表达日历日）。
2. 若改 `OnCalendar=*-*-01 18:30`：当 1 日为非交易日（如 2026-02-01 周日、2027-01-01 元旦），spotcheck 当日 SKIP → **该月整月漏检**——用「29 天无效触发」换「偶发整月漏检」是更严重回归。
3. 无效触发的实际代价：一条 `[SKIP]` 日志 + systemd inactive（exit0），**非故障信号**，与 PM-740 要治理的 failed 噪声性质不同。
4. `Persistent=false` 已确认（无积压补跑风险）。**timer 文件未改、零 sudo 动作。**
5. （可选，归 PM 裁决）若未来要压无效触发：`OnCalendar=*-*-01..07 18:30` 可把无效触发 29→约 5 次/月，但春节类长假首交易日可能落在第 8 日后仍会漏检——需脚本侧「月内首个触发日执行」语义配合，属判据变更，本单禁改。

---

## 三、用户侧可选举措（需 sudo，本单未执行、不强制）

1. **清陈旧 failed 标记**（美化 status 视图；不清也不影响正确性，下次触发已不再产生 failed）：
   `sudo systemctl reset-failed fusiontrader-de152-monitor.service fusiontrader-dsde125-guard.service`
2. **服务文件注释刷新**（可选）：`fusiontrader-de152-monitor.service` 内注释「退出码非 0 仅表示有告警项」已过时，可改为「exit0=正常完成（含告警）/ exit非0=脚本崩溃（DS-DE-224）」+ `sudo systemctl daemon-reload`（纯注释，不影响行为）。

## 四、边界自查

- 仅改 2 个脚本的退出码语义区；dsde155/dsde118/dsde122 零触碰（md5 一致实测）；告警逻辑/阈值/去重/状态文件路径零改动（diff 40 行内、全部位于退出码区+注释）；
- 零写生产库；未动 systemd 任何单元（无 sudo 需求）；未 `git add/commit`（结案由 PM 提交，归属按 ⑥-A 规则库）；
- 测试产物：`data/dsde224/`（t1-t5 日志 + md5 前后清单）；/tmp 测试配置已用即弃；
- R3/R6 未消耗、不判 gate/OOS。

**依据**：`加固单-DS-DE-224-…`（PM-741）§一~§四；`scripts/monitor_tasks.py` L1145-1180（run_once 内部兜底=告警语义）/L1237-1255（改造点）；`scripts/dsde125_integrity_guard.py` L36-41（mode=ro）/L102-133（改造点）；`scripts/dsde119_monthly_spotcheck.py` L375-392（门槛=交易日历判定 + 崩溃路径已 exit1）；`/etc/systemd/system/fusiontrader-{de152-monitor,dsde125-guard,dsde119-spotcheck}.{service,timer}`；PM-740 模拟测试结论；`data/dsde224/` 全部实测日志。

*数据工程 · 2026-11-29 15:5x · DS-DE-224 · 退出码语义统一加固完成：告警 exit0 / 崩溃 exit1 · de152 定时器首跳已证 systemd 不再标 failed · R-3 保留每日触发+门槛（理由成文）· 零写生产库 · 验收 1-8 过 · R11 待 PM 派*
