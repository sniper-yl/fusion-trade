# 复核单 · DS-DE-042 附随独立复核（测试/质量）

> **承接角色**：测试/质量（独立会话角色，`01-红线与约束.md` L115/L118——**独立产出、PM/开发/守门人/数据工程不得代写**）
> **发单**：PM（`PM-165`；触发＝用户 17:13「DS-DE-042 席位取数常驻化续抓 — 已结案，请粗评」）
> **性质**：**附随独立复核**，**不占 `QA-0XX` 号**（附随已编号 DS 单的复核不占 QA 号，见 `PM-099`/`QA-004` 先例）
> **复核对象**：`DS-DE-042`（DE-037 席位明细常驻化续抓，索引 #154，台账待落）
> **交付件**：`交付-DS-DE-042-DE037常驻化续抓-数据工程.md`（mtime 16:3x）
> **派单件**：`派单-DS-DE-042-DE037席位明细常驻化续抓-数据工程.md`（mtime 16:10）
> **边界**：只读；不改交付、不改码、不写库、不 ALTER、不判 gate、不恢复策略线

## 〇、交付自述摘要（供参照，**不采信**）

- 计划任务 `FusionTrader-DE037-SeatFetch` 已注册：单实例 `IgnoreNew`、不限执行时长 `ExecutionTimeLimit=0`、15 分钟触发、错过补跑 `StartWhenAvailable`；
- 实测在跑：PID 17756 → 手动杀进程 → 16:32:17 下次触发自动续跑，`progress_seat.json` 的 `done` 从 4,006 → 5,506 单调递增、未回退；
- `ignores_new` 生效：运行中手动触发报 `0x80070420`（已有实例在运行）被拒；
- 两次进度采样（间隔 5 分 52 秒，略短于派单要求 ≥10 分钟）：`done` 2,177 → 4,006，单调递增；
- `err_pending.jsonl` 不存在，失败率 0%（7,210 条二元组零失败）；
- **脚本零改动**、`WORKERS`/`SLEEP` 维持 5/0.3s、产物格式未变；
- **不灌库、不写生产库、不判数据可用性**，灌库属 `DS-DE-037` T2 另起。

## 一、复核依据

- `01-红线与约束.md`：**R1（禁造数）**、**R7（禁删数据、禁以自述代替实测）**、**R11（禁越权代写、mtime 时序）**——逐条打勾。
- 约束 **C1（技术栈固定）**、**C2（存储口径统一/库分离）**、**C4（可见性分层+分期轴）**、**C7（批次与口径标签不可省）**、**C8（不得引入规范外依赖）**——逐条核对。
- 基线锚点：派单验收口径（§四验收 6 条）、交付件证据清单、脚本 `scripts/de037_fetch_seats.py`、进度文件 `data/de037/progress_seat.json`、`done.jsonl`、`seat_raw/seat_records.jsonl`。

## 二、复核任务（逐项，**独立验证、不采信交付自述**）

| # | 复核点 | 判据 | 独立验证方法 |
|---|---|---|---|
| **C1** | 计划任务存在且配置正确 | 任务名 `FusionTrader-DE037-SeatFetch`、`MultipleInstances=IgnoreNew`、`ExecutionTimeLimit=0`、触发间隔 15 分钟、`StartWhenAvailable=True` | `Get-ScheduledTask` / `Get-ScheduledTaskInfo` 实测输出 |
| **C2** | 任务实测在跑（进程存活） | 有 python 进程跑 `scripts/de037_fetch_seats.py`，CPU 有增长 | 进程列表采样（间隔 ≥10 秒）CPU 变化 |
| **C3** | **单实例保护生效（核心）** | 运行中手动触发 `Start-ScheduledTask` 必须被拒（返回 `0x80070420` 或同义错误），进程列表仍仅 1 个 de037 进程 | 运行中手动触发一次，截证据；进程列表确认无双实例 |
| **C4** | 崩溃自动续跑且 `done` 不回退 | 手动杀进程 → 下次触发自动启新进程 → `progress_seat.json` 的 `done` 单调递增（> 杀前值） | 杀进程 → 等待/触发下一次 → 读 `done` 对比 |
| **C5** | 进度单调递增（两次采样间隔 ≥10 分钟） | `progress_seat.json` 的 `done` 两次采样（间隔 ≥10 分钟）单调递增、涨量 >0 | 两次读取 `progress_seat.json`，记录时间戳与 `done` |
| **C6** | `seat_records.jsonl` 与 `done.jsonl` 行数同步 | 每成功二元组追加行，`seat_records.jsonl` 行数 = `done.jsonl` 行数 - `err_pending` 行数（或同步关系合理） | 两文件 `wc -l` 对比 |
| **C7** | 失败率 ≤5% | `err_pending.jsonl` 行数 / `done.jsonl` 总行数 ≤ 0.05 | 两文件行数计算 |
| **C8** | **脚本零改动**（R11） | `scripts/de037_fetch_seats.py` mtime ≤ 派单 mtime（16:10），或 diff 显示仅允许的微改（如 `--once` 空转参数） | `stat` mtime 对比 + `git diff` / `diff -u` 对比基线 |
| **C9** | `WORKERS`/`SLEEP` 未擅自提速 | 脚本内常量 `WORKERS=5`、`SLEEP=0.3` 未变 | grep 脚本常量 |
| **C10** | 产物格式未变 | `done.jsonl` / `seat_records.jsonl` / `err_pending.jsonl` / `progress_seat.json` 结构与派单一致 | 读取样例行对比 Schema |
| **C11** | 不灌库、不写生产库、不判可用性 | 交付件声明 + `data/fusiontrader.db` mtime 未变 + `store_sys_margin.db` 无新表 + 无灌库脚本跑过 | mtime 对比 + 表清单对比 |
| **C12** | R11 时序 | 交付 mtime 16:3x > 派单 16:10；本复核报告 mtime 须晚于本复核单 | `stat` 对比 |

## 三、纪律

- **独立产出** `复核报告-DS-DE-042附随独立复核-DS-DE-042-测试质量.md`；R1/R7/R11 逐条打勾 + C1~C8 逐条核对 + 数据抽查结论。
- 报告**分列「功能缺陷」与「红线触碰」**两类结论，不得合并叙述。
- 交付自述**仅作线索**；C3/C4/C5 三项关键项**必须自行实测**，不得引用交付件数字/截图。
- **C3 与 C4 为否决项**：若单实例保护失效或崩溃续跑导致 `done` 回退/丢失，直接判不通过并登记证据。
- 不写库、不 ALTER、不改交付原文、不判 gate、不恢复策略线、不代数据工程做任何动作。

## 四、交付

`虚拟团队/流转/复核报告-DS-DE-042附随独立复核-DS-DE-042-测试质量.md`

> 📌 提示词见会话正文，本文件只留占位注记；承接角色按会话正文提示词执行。