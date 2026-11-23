# 派单：DS-DE-088 · B 族守护重拉 + baostock 封禁诊断（数据工程）

> **单号**：DS-DE-088（系统线数据工程段，前最大 DS-DE-087；落盘前全目录 `grep -rl "DS-DE-088"`=0 未占用）
> **索引**：#248（前最大 #247）
> **台账回合**：PM-318（前最大 PM-317）
> **承接角色**：数据工程（PM 只派单+审核，不自行抓取/写库）
> **派发时间**：2026-11-19 09:5x
> **触发**：用户 2026-11-19 09:4x 报「B族数据后台抓取任务中断，请重新安排恢复」。PM 09:46~09:48 只读取证 + 用户拍板「拉守护+查封禁」（三选一）。
> **📌 提示词见派单会话正文，本文件只留占位注记；承接角色按会话正文提示词执行**
> **状态**：🆕 **已派发生效·在途**
> **复核安排**：按 DS-DE-065/074 先例，B 族持续性运维任务**不派测试/质量复核**，以 PM 粗评 + 守护跨会话监控为准（R11 不越界）。

---

## 一、现状实测（PM 2026-11-19 09:46~09:48 只读取证，不采信猜测）

| 项 | 实测值 | 依据 |
|---|---|---|
| B 族进度 | done=**303,840** / 346,800 = **87.61%**；stats.rows=204,582、err=21,065、missing=0 | `data/de024/progress_b.json`（mtime 09:10:49） |
| 断点状态 | 未回退、完整，剩余 todo≈**42,960** | 同上 |
| **中断根因** | **baostock 上游黑名单封禁**：`login_error_code=10001011 msg=黑名单用户，请与管理员联系` | `data/de065/monitor_state.json`（consec_fail=7、abnormal_marked=true、abnormal_since=11-18 21:20:38、b_pid=null）、`baostock_monitor.log` 末条 21:20:40「杀进程 pid=21956，回等待恢复」 |
| **PM 独立实测复现** | 09:48:35 `bs.login()` → **error_code=10001011 msg=黑名单用户**，logout failed → `RESULT=BLOCKED/FAIL` | PM 本会话实跑 `login+query_profit_data(sh.600000,2024,Q4)+logout`（禁 query_stock_basic） |
| 守护进程 | **不在运行**：计划任务 `FusionTrader-DE065-BMonitor` State=**Ready**（非 Running）、LastRunTime=11-18 09:42:10、LastTaskResult=**3221225786（0xC000013A = CTRL_C_EXIT）**；系统无 python 守护进程 | `Get-ScheduledTask` / `Get-ScheduledTaskInfo` / CIM `Win32_Process` |
| 计划任务定义 | 触发器仅 `LogonTrigger`；`MultipleInstances=IgnoreNew`、`ExecutionTimeLimit=PT0S`、`RunLevel=HighestAvailable`、动作指向 `python.exe -u scripts/de065_baostock_monitor.py` | `Export-ScheduledTask` 原文 |
| 完成通知 | `data/de065/b_family_complete_notice.json` 不存在 | 文件系统核查 |

**根因判定（PM 分析，本单须复核确认）**：**不是会话回收**（DS-DE-074 已用计划任务把守护脱离会话），而是**上游数据源主动封禁**。守护按设计在连续 3 次探测失败后于 11-18 21:20:40 杀 B 族进程回等待（**这是正确的保护动作，非缺陷**）。遗留弱点在 DS-DE-074 的计划任务只配 `LogonTrigger`：守护进程异常退出（0xC000013A）后无自动重拉机制，导致封禁期间守护彻底消失，封禁解除也无人续跑。

---

## 二、任务范围（用户裁定方向：拉守护 + 查封禁）

1. **确认停摆与根因**：核实 pid 21956 已死、`progress_b.json` done=303,840 为断点；确认根因是 baostock 黑名单而非会话回收；记录封禁起止（abnormal_since=11-18 21:20:38 至本单执行时）。
2. **守护重拉**：重新启动 `de065_baostock_monitor.py`（计划任务托管方式，沿用 DS-DE-074 方案 A），确认 monitor 父进程仍为 `svchost.exe -s Schedule`（脱离会话）。**当前封禁未解除时，守护只会停在 probe 等待态——这是预期行为，不得为"看起来在跑"而硬拉 B 族。**
3. **堵遗留弱点（本单关键增强）**：给计划任务补「守护异常退出自动重拉」机制，使封禁解除后无需登录事件即可恢复监控。可选路径（数据工程选可落地者并记录取舍）：
   - A：计划任务增加重复触发器（如每 30 分钟 `\FusionTrader-DE065-BMonitor` 检活，配合 `MultipleInstances=IgnoreNew`）；
   - B：`Register-ScheduledTask` 设置失败重启（`RestartCount`/`RestartInterval`）；
   - C：等效系统级看门狗（须自证脱离会话）。
   - **硬指标**：PM 在下一回合独立复查——人为/自然地让守护进程退出后，能在不重新登录的前提下被自动拉起；且任何时刻 B 族唯一实例（不双实例）。
4. **封禁诊断（只诊断，不擅自切换源）**：探测判断封禁性质——临时限频封禁 / IP 级 / 账号级；核查出口 IP 与 proxy 设置，尝试判断是否存在可用出口切换路径（仅探测与事实记录）。**不得擅自更换数据源、改抓取口径或绕过封禁**；是否换源/换出口属方案变更，交用户/架构裁定。
5. **断点续跑（条件触发）**：守护探测连续成功 `RECOVER_NEED=2` 轮且封禁解除后，自动从 done=303,840 续跑（不重头、0 孤儿），记录恢复时间、新 pid、初始 done；done≥346,800 写 `data/de065/b_family_complete_notice.json` 通知 PM 派 DS-DE-046（B 族补漏+灌库）。
6. **留痕**：新守护方式、自动重拉配置、封禁诊断、恢复时点写入 `data/de065/monitor_state.json` 与交付件；取证产物隔离到 `data/de088/`。

---

## 三、边界（红线，违反即返工）

- **不写生产库**（`data/fusiontrader.db` / margin 库 / registry 一律不动）；**不灌库、不造数**；
- **不重头**（必须从 done=303,840 断点续跑）；
- **不改 DDL、不改 DS-DE-046 验收口径**；
- **不提高 WORKERS / 不改 rate=1.0 / retry=3 / backoff=2.0 / 不改 TOTAL_JOBS=346800 / STALL_ROUNDS=2 / FAIL_MARK=3**（限频与守护判定常量原样，防再次触发封禁）；
- **不双实例**（守护必须是 B 族唯一启动者，启动前确认无残留 python 进程；计划任务 `MultipleInstances=IgnoreNew`）；
- **封禁未解除前不硬拉 B 族**（否则必然失败且可能加重封禁）；
- **不擅自更换数据源 / 不改抓取口径 / 不绕过封禁**（换源属架构裁定，PM-015/088）；
- **不判 gate / 不判 admission / 不触样本外**；
- **不创建/修改任何 `复核报告-*.md`**（R11，本单不派测试复核）。

---

## 四、交付与验收

交付件 `流转/交付-DS-DE-088-B族守护重拉与封禁诊断-数据工程.md`。验收七项：

1. 停摆确认 + 根因复核（黑名单封禁，附 PM 实测一致的 login 探测输出）；
2. 守护重拉 + 脱离会话证据（monitor 父进程=svchost Schedule）；
3. **自动重拉机制落地**（配置证据 + 退出后自动恢复的自证设计，PM 下回合实测）；
4. 封禁诊断事实（临时/长期/IP 级/账号级判断依据 + 出口探测记录，明确「不擅自切换」）；
5. 断点未回退（done≥303,840）、封禁解除后连续成功才拉 B 族（时序证据）；
6. 零越界自证（未灌库、未改常量/DDL、未双实例、未换源、未代写复核报告）；
7. 三必答字段（数据口径/指标来源/未成交记录，或本单为运维性质则注明不适用并说明）。

**跨会话验证为硬指标**：交付后 PM 在下一回合独立复查守护存活、自动重拉生效、done 推进（封禁解除前提下）；若守护再次静默消失且无自动重拉，视为机制未达标、退回数据工程重做。

---

## 五、依据链

用户 2026-11-19 09:4x 指令「B族数据后台抓取任务中断，请重新安排恢复」+ 09:5x 拍板「拉守护+查封禁」；PM 09:46~09:48 只读取证（`progress_b.json`、`monitor_state.json`、`baostock_monitor.log`、CIM 进程、`Get-ScheduledTask`/`Export-ScheduledTask`、baostock login 实测 BLOCKED）；`派单-DS-DE-074`、`交付-DS-DE-074`（守护脱离会话方案 A、遗留弱点 LogonTrigger）；`scripts/de065_baostock_monitor.py`（INTERVAL=360/FAIL_MARK=3/RECOVER_NEED=2/STALL_ROUNDS=2/TOTAL_JOBS=346800）；`scripts/de024_family_b.py`（断点续跑）；`01-红线与约束.md` R1/R11；`流转/台账回合编号规则.md`（唯一权威）。
