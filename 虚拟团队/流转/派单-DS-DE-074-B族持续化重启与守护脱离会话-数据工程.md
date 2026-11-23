# 派单：DS-DE-074 · B 族抓取持续化重启（守护脱离会话，解决二次停摆）（数据工程）

> **单号**：DS-DE-074（系统线数据工程段，前最大 DS-DE-073，落盘前全目录 `grep -rl "DS-DE-074"`=0 未占用）
> **索引**：#215
> **台账回合**：PM-286
> **承接角色**：数据工程
> **派发时间**：2026-11-18 09:3x
> **触发**：用户 2026-11-18 09:3x 两问拍板「立即派重启单 / 按先例不派测试复核」。DS-DE-073 交付后 B 族与守护于 07:13 二次静默停摆（PM 09:31 复核发现，停摆 138 分钟），根因＝守护靠会话 background task 拉起、随回合结束被回收。
> **📌 提示词见会话正文，本文件只留占位注记；承接角色按会话正文提示词执行**
> **状态**：🆕 **已派发生效·在途**

---

## 一、现状实测（PM 2026-11-18 09:31~09:32 只读核查）

| 项 | 实测值 | 说明 |
|---|---|---|
| `data/de024/progress_b.json` | done=**278,240**、stats.rows=188,862、err=18,499 | mtime **07:13:40**（距复核 138 分钟无更新） |
| 进度 | 278,240 / **346,800** = **80.24%** | 分母 346,800（5100×17×4），非派单旧记 348,000 |
| B 族 pid 25812 | **NOT RUNNING**（PowerShell `Get-Process -Id 25812`=null） | 无任何 python 进程 |
| `data/de065/monitor_state.json` | consec_ok=64、stall_rounds=0、completed=false、last_done=278,040 | mtime **07:08:34** |
| `baostock_monitor.log` 末条 | `[07:08:34] B 族运行中：done=278040 (80.17%) pid=25812` | 正常态，**无异常/完成标记**即静默停止 |
| 生产库 | fusiontrader.db mtime 11-17 18:30、store_sys_margin.db 11-15 15:48 | 均未写 |

**根因判定（PM 分析，本单须复核确认）**：守护由会话 background task 拉起，`de065_baostock_monitor.py::start_b_family()` 用 `subprocess.Popen + CREATE_NEW_PROCESS_GROUP` 启动 B 族；守护随会话回合结束被回收 → B 族作为子进程组一并停止。项目内无脱离会话常驻先例（脚本目录 `grep Register-ScheduledTask/schtasks` 零命中）。**核心目标：把守护从会话生命周期中解耦，跨会话存活。**

---

## 二、任务范围

1. **确认停摆**：pid 25812 已死（无需 taskkill）；确认 `progress_b.json` done=278,240 为断点基线；
2. **baostock 探测**：用 DS-DE-065 监控同款探测（`login + query_profit_data(sh.600000,2024,Q4) + logout`），确认服务端可达（禁 `query_stock_basic`，DS-DE-073 实测其偶发挂起）；
3. **守护脱离会话（本单关键，区别于 DS-DE-073）**：将 `de065_baostock_monitor.py` 守护改为**不依赖会话后台任务**的常驻方式落地。可选路径（由数据工程选可落地者并记录取舍）：
   - **A（推荐）**：Windows 计划任务（`Register-ScheduledTask`）注册守护为开机/登录自启 + 重复触发器，或常驻脚本由计划任务托管；任务动作指向 `python.exe -u scripts/de065_baostock_monitor.py`;
   - **B**：等效脱离会话机制（如 `pythonw` + `DETACHED_PROCESS`/独立进程组 + 系统级守护），须自证跨会话存活。
   - **验收硬指标**：重启后**跨至少一次会话回合边界**（PM 在下一回合独立复查）B 族与守护仍存活、done 继续推进——仅当次会话内存活不算通过。
4. **断点续跑**：从 done=278,240 续跑（todo≈68,560），**不重头**、0 孤儿；记录新 pid、重启时间、初始 done；
5. **持续监控**：守护每 6 分钟采样 done，连续推进即恢复；连续 stall（2 轮零增长 + 探测失败）杀进程回等待并写日志；done≥346,800 写 `data/de065/b_family_complete_notice.json` 通知 PM 派 DS-DE-046 灌库；
6. **留痕**：新 pid/重启时间/初始 done 写入 `data/de065/monitor_state.json` 与交付件；脱离会话方案与跨会话验证证据单列。

---

## 三、边界（红线）

- **不写生产库**、不改 registry、不判 gate、不触样本外；
- **不重头**（必须从 done=278,240 断点续跑）；
- **不改 DDL、不改 `DS-DE-046` 验收口径**；
- **不提高 WORKERS / 不改 rate=1.0 / retry=3 / backoff=2.0**（akshare/baostock 限频）；
- **不双实例**（守护必须是 B 族唯一启动者，启动前确认无残留 python 进程）；
- **不创建/修改任何 `复核报告-*.md`**（R11）；本单按 DS-DE-065 先例**不派测试/质量复核**，以 PM 粗评 + 守护监控为准。

---

## 四、交付与验收

交付件 `交付-DS-DE-074-B族持续化重启与守护脱离会话-数据工程.md`。验收六项：
1. 停摆确认（pid 25812 已死、断点 done=278,240）；
2. baostock 探测证据（login 0 + pubDate 实测）；
3. **守护脱离会话方案落地**（计划任务注册或等效机制，附注册证据/命令输出）；
4. 断点续跑新 pid、初始 done ≥ 278,240；
5. 采样监控证据（done 单调递增 + stall 处理逻辑在场）；
6. 零越界自证（未灌库、未改 DDL/WORKERS/rate、未双实例、未代写复核报告）。

**跨会话验证为硬指标**：交付后 PM 在下一回合独立复查进程存活与 done 推进；若再次随会话结束停摆，视为方案未达标、退回数据工程重做。

---

## 五、依据链

用户 2026-11-18 09:3x 会话两问拍板；`PM-286` 粗评（含二次停摆发现与根因判定）；`交付-DS-DE-073-DS_DE_065_B族重启续跑-数据工程.md`（01:13:39，DE-078）；`派单-DS-DE-073-DS_DE_065_B族重启续跑-数据工程.md`（PM-278/#214）；`scripts/de065_baostock_monitor.py`（start_b_family/TOTAL_JOBS=346800/STALL_ROUNDS=2）；`data/de024/progress_b.json`、`data/de065/monitor_state.json`、`baostock_monitor.log`（PM 09:31 只读核验）；`01-红线与约束.md` R1/R11；`流转/台账回合编号规则.md`（唯一权威）。
