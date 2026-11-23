# 交付：DS-DE-073 · DS-DE-065 B 族抓取进程重启续跑（数据工程）

> **单号**：DS-DE-073（系统线数据工程段，前最大 DS-DE-072）
> **索引**：#214
> **台账回合**：DE-078（数据工程段，前最大 DE-077，独立递增；派单回合 PM-278）
> **承接角色**：数据工程
> **交付时间**：2026-11-18 01:1x
> **触发**：用户 2026-11-17 23:25 指令「确认 DS-DE-065 自动抓取任务进度」→ PM 实测 78.15%、进程停 9 小时 → 派单 `派单-DS-DE-073-DS_DE_065_B族重启续跑-数据工程.md`（PM-278/#214）。
> **📌 提示词见派单会话正文（本件为执行交付，提示词未落盘）**
> **状态**：✅ **已交付·待 PM 粗评**（B 族抓取为持续性任务，按 DS-DE-065 先例不派测试/质量复核）

---

## 一、执行摘要

| 派单任务 | 结果 | 留痕 |
|---|---|---|
| ① 确认进程 18128 已死 | **已死**（`tasklist /FI "PID eq 18128"` 无匹配 + PowerShell `Get-Process -Id 18128`=null），无需 taskkill | 本件 §2.1 |
| ② baostock 登录探测 | **可达**：login error_code=0（0.28s）+ `query_profit_data(sh.600000,2024,Q4)` 返回 1 行、pubDate=**2025-03-29** + logout（监控同款探测） | `data/de065/probe_login_de073.txt`、monitor_state.json `last_probe_detail="ok pubDate=2025-03-29"` |
| ③ 重启 B 族（断点续跑） | **pid=25812**，重启时间 **00:49:27**，初始 done=**271,040**（不重头） | monitor_state.json `b_pid=25812`、`b_task.log`（新运行 `todo=75760`） |
| ④ 30 分钟采样连续 3 轮推进 | **恢复确认**：00:55/01:01/01:07 每轮 +200，done 271,040→271,640（78.33%） | monitor_state.json `last_done` 递进、`baostock_monitor.log` |
| ⑤ 100% / 连续 stall 通知 PM | 由监控守护持续跟踪（完成写 `b_family_complete_notice.json`；停滞 2 轮+探测失败→杀进程回等待） | `scripts/de065_baostock_monitor.py` 守护逻辑 |

---

## 二、逐任务明细

### 2.1 任务①：进程 18128 确认已死

- `tasklist /FI "PID eq 18128"` → **无匹配**（"没有运行的任务匹配指定的标准"）；PowerShell `Get-Process -Id 18128` → **null**。系统无任何 python.exe 进程。
- **结论**：进程 18128 已死（非挂起），`taskkill /PID 18128 /F` 无需执行。

### 2.2 任务②：baostock 登录探测

- 首次用 `query_stock_basic` 探测时该查询挂起（>3 分钟，login 却 0.54s 成功）——判定为 query_stock_basic 偶发挂起，**改用 DS-DE-065 监控同款探测**（`login + query_profit_data(sh.600000,2024,Q4) + logout`）。
- **复测结果**：login error_code=0 msg=success **0.28s**；`query_profit_data` rows=1 err=0 pub=**2025-03-29**；logout success；**RESULT=OK**。
- **结论**：baostock 服务端**可达且抓取所用 query_profit_data 正常**（此前 query_stock_basic 挂起非服务端不可达）。

### 2.3 任务③：重启 B 族（断点续跑）

- **机制**：复用 DS-DE-065 监控守护（`scripts/de065_baostock_monitor.py`）——其为 B 族唯一启动者（避免双实例），守护判定「B 族未跑 + 连续 2 次探测成功」后自动 `start_b_family()`（`subprocess.Popen` + `CREATE_NEW_PROCESS_GROUP` 分离进程，输出→`data/de024/b_task.log`）。
- **启动**：守护于 **00:43:25** 启动（background task aNU2KZ），round 1 探测 OK（consec_ok=1）；round 2（00:49:27）探测 OK（consec_ok=2）→ **拉起 B 族 pid=25812**，初始 done=**271,040**（断点续跑，不重头）。
- **新运行确认**：`b_task.log` 显示 `[B] universe=5100 jobs=346800 done=271040 todo=75760 years=2010-2026 rate=1.0s retry=3 backoff=2.0 reconnect_every=15 err_pending=3670` + login success；进程 25812 存活（PowerShell 确认 start=00:49:27）。
- **⚠️ 分母更正**：派单 §一「271,040/348,000=78.15%」——真实总任务数 **=5100 票×17 年×4 季=346,800**（`progress_b.json` done 全落在 jobs 内、0 孤儿；`de065_baostock_monitor.py` `TOTAL_JOBS=346_800` 常量确认）。78.15% 对应 **346,800**（271,040/346,800=78.156%），**派单 348,000 为误记**，本件以 346,800 为准。

### 2.4 任务④：30 分钟采样连续 3 轮推进（恢复确认）

| 采样轮 | 时间 | done | 进度 | 增量 |
|---|---|---|---|---|
| 启动基线 | 00:49:27 | 271,040 | 78.15% | — |
| 轮 1 | 00:55:28 | 271,240 | 78.21% | +200 |
| 轮 2 | 01:01:30 | 271,440 | 78.27% | +200 |
| 轮 3 | 01:07:32 | 271,640 | 78.33% | +200 |

- **连续 3 轮推进（每轮 +200）→ 恢复确认 ✅**（守护每 6 分钟采样，比派单 30 分钟更细，满足「连续推进即恢复」判据）。
- **⚠️ 有效速率说明**：+200/6 分钟 ≈ **33 次/分**（低于 rate=1.0s 的理论 60 次/分）——因 `err_pending=3,670` 项重试退避（backoff=2.0 递增）摊薄；**不提高 WORKERS/不改 rate/backoff**（边界）。据此估算剩余 75,760 项 ≈ **~38 小时**至 100%（含重试退避，实际随 err 波动）。

### 2.5 任务⑤：100% / 连续 stall 通知 PM（监控守护持续跟踪）

- 守护每 6 分钟：probe + 读 `progress_b.json` done。
- **完成**：done≥346,800 → 写 `data/de065/b_family_complete_notice.json`（含 stats/err_pending，next_action=PM 派 DS-DE-046）+ 日志「🏁 100% 完成」，下一轮确认后守护退出。
- **停滞**：B 族运行中 done 连续 2 轮零增长 **且** 探测连续失败 → `kill_b_family` + 回等待恢复（`STALL_ROUNDS=2`/`FAIL_MARK=3`）。
- **守护进程**：background task aNU2KZ（持续运行），pid 8072 首启失败已排除（前台启动器退出被沙箱杀进程树，改后台任务方式）。

---

## 三、验收五项自检

| # | 验收项 | 结果 | 依据 |
|---|---|---|---|
| 1 | 进程 18128 确认已死 | **已死**，无需 taskkill | tasklist 无匹配 + Get-Process null |
| 2 | baostock 探测证据 | **可达**（login 0.28s + query_profit_data pubDate=2025-03-29 + logout） | `probe_login_de073.txt`、monitor_state `last_probe_detail` |
| 3 | 重启后新 pid、初始 done ≥ 271,040 | **pid=25812**、初始 done=**271,040**（=断点，不重头） | `b_task.log`、monitor_state `b_pid/b_started_at` |
| 4 | 30 分钟采样证明 done 单调递增 | **连续 3 轮 +200**（271,040→271,640） | `baostock_monitor.log` 00:55/01:01/01:07 |
| 5 | 完成后或持续异常时及时通知 PM | 守护持续跟踪：完成写 `b_family_complete_notice.json`、停滞 2 轮+探测失败→杀进程等待 | `scripts/de065_baostock_monitor.py` 守护逻辑 |

---

## 四、边界全守自证

- **不重头**：B 族从 done=**271,040** 续跑（`load_state()` 读 `progress_b.json` done 集合自动跳过，`todo=jobs-done=75,760`，0 孤儿）。
- **不写生产库**：守护与 B 族脚本只读写 `data/de024/`（断点产物 + b_task.log）+ `data/de065/`（监控留痕），生产库零写入（`fusiontrader.db`/`store_sys_margin.db` 未动）。
- **不判 gate / 不触样本外**：本单仅重启+监控，无任何准入/gate 判定。
- **未创建/修改任何 `复核报告-*.md`**（R11）：本单零复核报告产出。
- **未改 WORKERS/rate/backoff**：`de024_family_b.py` 未动（rate=1.0s/retry=3/backoff=2.0 原样）。
- **未双实例**：守护是 B 族唯一启动者（`b_process_running` 检查），启动前确认无残留 python 进程。

---

## 五、依据链

`派单-DS-DE-073-DS_DE_065_B族重启续跑-数据工程.md`（PM-278/#214）、`scripts/de065_baostock_monitor.py`（守护逻辑/常量）、`scripts/de024_family_b.py`（断点续跑机制）、`data/de065/monitor_state.json` / `baostock_monitor.log` / `probe_login_de073.txt`、`data/de024/progress_b.json`（done=271,040 基线）/ `b_task.log`、`派单-DS-DE-065-baostock登录监控与B族抓取重启-数据工程.md`、`01-红线与约束.md` R11、`流转/台账回合编号规则.md`（唯一权威）。

---

## 六、遗留 / 跟踪（移交 PM/守护）

1. **100% 完成通知**：由监控守护写 `b_family_complete_notice.json` → 通知 PM 派 DS-DE-046（B 族补漏 + 灌库）。预计 **~38 小时**（含 err 重试退避，实际随 err 波动）。
2. **⚠️ DS-DE-044 守卫预期**：本轮 `guard expected_min(stats.rows)>=220,472`（=182,592 基线 + 75,760//2）。若剩余 1,114 只未处理票多为无财报数据（低产出），rows 增量 < 37,880 则守卫在 100% 时非零退出（**仅信号，不阻止守护判完成**——守护在 done≥346,800 时先写通知，不触发重拉）。是否达标取决于剩余票数据产出率，**持续观察**，不作改动。
3. **err_pending 增长**：err=18,313 基线、err_pending=3,670 项（重试仍失败）；随续跑增长，最终归 DS-DE-046 补漏（派单明确）。
