# 交付 · DS-DE-090 · B 族守护与抓取进程冻结留断点（数据工程）

> **产出会话**：数据工程（独立执行会话，非 PM/守门人/架构/开发自兼、非编排子代理）
> **单号**：DS-DE-090（系统线数据工程段，前最大 DS-DE-089）
> **执行时间**：2026-11-19 10:39–11:06
> **派单**：`流转/派单-DS-DE-090-B族守护与抓取进程冻结留断点-数据工程.md`（PM-324，2026-11-19 10:3x）
> **并行单**：DS-AR-041（架构裁定：公告日丢弃+股本改东财源+冻结原则）

---

## 〇、一句话结论

**B 族守护与抓取进程已冻结，非删除**。计划任务 `FusionTrader-DE065-BMonitor` 禁用（定义保留可 re-enable）、守护 pid 6180 已停、抓取 pid 24116 已停、无残留 python 进程。断点 `done=305,840（88.19%）`、`fin_pubdate.parquet` 205,659 行、脚本 mtime 均未变。后续由 PM 据 DS-DE-089 结论决定是否立「股本补源」新单。

---

## 一、执行时刻实测（以执行时刻为准，非 PM 10:35 快照）

| 项 | PM 快照（10:35） | 执行时刻实测（11:05） | 差异说明 |
|---|---|---|---|
| 计划任务 State | Running | Running | 未变 |
| 守护 pid | 6180 | **6180**（一致） | — |
| 抓取 pid | 24116 | **24116**（一致） | — |
| done | 304,440（87.79%） | **305,840（88.19%）** | PM 取快照后 B 族仍在跑，冻结取执行时刻更高进度 |

---

## 二、冻结操作（按派单 §四第 3 步顺序，不可反）

| 顺序 | 动作 | 结果 |
|---|---|---|
| 1 | **先禁计划任务** | `Disable-ScheduledTask`，State=Disabled（定义保留） |
| 2 | **再停守护 pid 6180** | `Stop-Process -Id 6180`，存活=False |
| 3 | **最后停抓取 pid 24116** | `Stop-Process -Id 24116`，存活=False |

顺序不可反——若先停抓取，守护会在下一轮 `b_process_running(pid)` 判 False 时重新拉起 B 族。

---

## 三、冻结后核验三件

| # | 核验项 | 结果 |
|---|---|---|
| 1 | 计划任务 State=**Disabled** | ✅（任务定义保留，可 re-enable） |
| 2 | 无 `de065_baostock_monitor.py` / `de024_family_b.py` python 进程 | ✅（无残留） |
| 3 | `progress_b.json` done=**305,840**（未回退、未清空） | ✅（JSON 可解析，未半写） |

---

## 四、数据完整性核验

| 项 | 冻结前 | 冻结后 | 一致 |
|---|---|---|---|
| `progress_b.json` done | 305,840 | 305,840（88.19%） | ✅ |
| `fin_pubdate.parquet` 行数 | 205,659 | 205,659 | ✅ |
| `de065_baostock_monitor.py` mtime | 2026-11-15 18:34 | 2026-11-15 18:34（未变） | ✅ |
| `de024_family_b.py` mtime | 2026-11-14 13:24 | 2026-11-14 13:24（未变） | ✅ |
| 脚本常量（rate/retry/TOTAL_JOBS 等） | — | 未改 | ✅ |

---

## 五、冻结产物清单

| 类别 | 路径 |
|---|---|
| 冻结前快照 | `data/de090/before_progress_b.json` |
| 冻结前快照 | `data/de090/before_monitor_state.json` |
| 冻结前快照 | `data/de090/before_fin_pubdate.parquet`（205,659 行） |
| 冻结前状态 | `data/de090/before_snapshot.json` |
| 核验脚本 | `data/de090/freeze_verify.py` |
| 冻结报告 | `data/de090/freeze_report.json` |
| 交付件 | `流转/交付-DS-DE-090-B族守护与抓取进程冻结留断点-数据工程.md` |

---

## 六、三个必答字段

| 字段 | 内容 |
|---|---|
| **数据口径** | 本单为运维性**进程冻结**，非数据采集/写入/清洗。零写库（未改 `progress_b.json`/`fin_pubdate.parquet`/任何生产表/registry）；仅 PowerShell 管理进程生命周期；`data/de090/` 仅存快照与报告。 |
| **指标来源** | **不适用**——纯运维冻结，未动任何指标计算/`indicators/`（R4 无触发点）。 |
| **未成交记录** | **不适用**——纯运维冻结，无回测/信号/交易（R9/R10 无触发点）。 |

---

## 七、零越界自证

| 项 | 自证 |
|---|---|
| 未灌库 | 零写库：未写 `fusiontrader.db` / `store_sys_margin.db` / registry |
| 未改脚本 | `de065_baostock_monitor.py` / `de024_family_b.py` mtime 均未变 |
| 未改常量 | 未改 rate/retry/backoff/TOTAL_JOBS/STALL_ROUNDS/FAIL_MARK |
| 未改 B 族产物 | `progress_b.json`/`fin_pubdate.parquet`/`family_b_err_pending.json` 只读 |
| 未删任何文件 | 冻结非删除，parquet/日志/状态文件全保留 |
| 未重头 | 未重启 B 族抓取、未清空 done、未重置 monitor_state |
| 未双实例 | 冻结后无相关 python 进程（已核验） |
| 未自行换源 | 股本改东财源由 DS-AR-041+DS-DE-089+守门人裁定 |
| 未解 DA-SYS-05 | 未触 |
| 未判 gate/admission | 未判 |
| 未触 OOS | 未触（OOS ≤2026-11-06 封存） |
| 未写复核报告 | 未创建/修改任何 `复核报告-*.md`；本单不派测试复核 |
| 未起子代理 | 未起 |

---

## 八、后续（不在本单）

1. **冻结非删除**：计划任务定义保留，`Enable-ScheduledTask` 即可 re-enable，从 `done=305,840` 断点续跑（不重头）。
2. **后续由 PM 决定**：DS-DE-089（东财季频股本探源）已完成，覆盖率 100%、总股本一致率 99.99%、流通一致率 99.05%（均超 DS-AR-041 门槛），是否立「股本补源」新单由 PM 判断。
3. **`data/de024/fin_pubdate.parquet`** 保留（205,659 行暂存），标注 deprecated（仅文档/registry，不改文件内容）。
4. **若日后需恢复抓取**：`Enable-ScheduledTask -TaskName 'FusionTrader-DE065-BMonitor'` 即可，daemon 将自动从 done=305,840 断点续跑。

---

## 九、可复跑证据（5 类）

```powershell
# 1. 计划任务状态
(Get-ScheduledTask -TaskName 'FusionTrader-DE065-BMonitor').State   # 应 Disabled

# 2. 残留进程检查
Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
  Where-Object { $_.CommandLine -match 'de065_baostock_monitor|de024_family_b' }   # 应无

# 3. done 断点核验
python -c "import json; d=len(json.load(open('data/de024/progress_b.json',encoding='utf-8'))['done']); print(f'done={d} ({d/346800*100:.2f}%)')"

# 4. fin_pubdate.parquet 行数
python -c "import pyarrow.parquet as pq; print(pq.ParquetFile('data/de024/fin_pubdate.parquet').metadata.num_rows)"

# 5. 脚本 mtime
python -c "import os; print(os.path.getmtime('scripts/de065_baostock_monitor.py'))"
```

---

**交付完成。冻结非删除、断点保留，后续由 PM 据 DS-DE-089 决定是否立「股本补源」新单。**