# 交付：DS-DE-072 · DS-DE-037 龙虎榜席位明细数据清理与续跑恢复（数据工程）

> **单号**：DS-DE-072（系统线数据工程段，前最大 DS-DE-071）
> **索引**：#213
> **台账回合**：DE-077（数据工程段，前最大 DE-076，独立递增；派单回合 PM-278）
> **承接角色**：数据工程
> **交付时间**：2026-11-18 00:1x
> **触发**：用户 2026-11-17 23:25 指令「DS-DE-037 清理单立即派」→ 派单 `派单-DS-DE-072-DS_DE_037清理与续跑恢复-数据工程.md`（PM-278）。
> **📌 提示词见派单会话正文（本件为执行交付，提示词未落盘）**
> **状态**：✅ **已交付·待粗评+附随独立复核**（报告未到账前不结案，PM 禁代写，R11）

---

## 一、执行摘要

按派单 §二 四任务执行，结果如下（**除 148 真缺口全量探测为本次补做外，重试动作已于派单当日 23:3x 完成**）：

| 派单任务 | 结果 | 留痕 |
|---|---|---|
| ① 635 pending 重试（≤50/批） | **0 成功 / 635 全失败归档**（`pending_final_remaining.jsonl`=635）；根因见 §三 | `scripts/de072_retry_seats.py`、`pending_final_remaining.jsonl` |
| ② 14 err_pending 重试 | **0 成功 / 14 全失败归档**（`err_final_remaining.jsonl`=14） | `err_final_remaining.jsonl` |
| ③ done.jsonl 去重 | **607,441 行 → 220,549 唯一 key → 220,401 有 ok**（done_final）；148 从未有 ok（真缺口） | `done_dedup.jsonl`（220,549 行）、`de072_finalize_stats.json` |
| ④ 计划任务启用 | **无法执行**：`FusionTrader-DE037-SeatFetch` **不存在**（TASK NOT FOUND） | PowerShell `Get-ScheduledTask` 实测 |

**重试成功率 0%**（649 输入全部失败），**0 行新增**（`retry_new_records.jsonl`=0 行）。**关键澄清**：重试失败 ≠ 缺数据——635 pending 全部**已有 ok 记录**（曾成功，数据已在原始件 `seat_raw/seat_records.jsonl`）；**真缺口 = 从未有 ok 的 key = 148 个**。

---

## 二、逐任务明细

### 2.1 任务①②：635 pending + 14 err_pending 重试

- **输入**：`pending_783_final.jsonl`=**635** 行 + `err_pending.jsonl`=**14** 行 = 649 个 (code,trade_date) 键。
- **执行**：`scripts/de072_retry_seats.py`，复用 `de037_fetch_seats.py` 的 `fetch_records/init_worker`，**WORKERS=5 / SLEEP=0.3 照原脚本**（未提高限频）、分批 ≤50/批。
- **结果**：**0 成功 / 649 全失败**。失败全部为 `err=flag=卖出 TypeError("'NoneType' object is not subscriptable")`（649 中 648 卖出失败 + 1 买入失败，见 `err_final_remaining.jsonl` 首行 `sh.601216 2017-10-26` 等）。归档：`pending_final_remaining.jsonl`=635、`err_final_remaining.jsonl`=14、`retry_new_records.jsonl`=0 行。
- **⚠️ 派单假设修正（如实登记）**：派单任务①要求「成功行写入 `seat_records_dedup.jsonl`（追加）」，**基于 dedup 件可用假设**；但实测 `seat_records_dedup.jsonl` 219,766 行**全部 direction=buy（0 条 sell）**，SL-DE-070 已判定「丢 sell 侧不可用、以原始件为准」（`de070_lhb_seat.py` 首屏注记）。故重试脚本改为：成功行追加**原始件 `seat_raw/seat_records.jsonl`（权威双侧源）**、**不往残缺 dedup 件追加**（延续缺陷，移交 PM/架构）。因本轮 **0 成功**，实际未向任何文件追加（无副作用）。

### 2.2 任务③：done.jsonl 去重

- **输出**：`done_dedup.jsonl`=**220,549 行**（每唯一 key 一行，末次状态）。
- **前后对比**：raw_lines **607,441**（done.jsonl 文本行数，含历史多次重试追加）→ unique_keys **220,549**（去重后）→ ok_keys **220,401**（有 ok，=done_final）。
- **统计**：`data/de037/de072_finalize_stats.json`。
- **⚠️ 去重方法说明**：派单要求 `sort -u`，但 `sort` 对含非 ASCII 的 JSON 行在 Windows 管道下触发 `UnicodeDecodeError: 'utf-8' codec can't decode byte 0xca`（GBK 字节），且 `sort -u` 按整行去重、因 `ts` 各异不达 key 级去重目的。改用 Python 内存读 JSON 逐行、**按 key 去重取末次状态**（语义更准确），不依赖 `sort` 命令。
- **进度口径修正**：派单 §一「done=219,766/220,549=99.645%」实为**残缺 dedup 文件行数**（全 buy）；`done.jsonl` 真值 = **220,401 ok key / 220,549 = 99.933%**（148 从未成功）。

### 2.3 任务④：计划任务启用

- **实测**：PowerShell `Get-ScheduledTask -TaskName 'FusionTrader-DE037-SeatFetch'` → **TASK NOT FOUND**（非 Disable，是**未注册/已删除**）。
- **结论**：**`Enable-ScheduledTask` 无从执行**——任务不存在。派单 §2.3「重新 Enable…恢复每 15 分钟轮询」**无法落实**，须 PM/架构裁定是否**重建**计划任务（`Register-ScheduledTask`），非本单授权范围。

---

## 三、根因结论（148 真缺口全量探测）

### 3.1 根因

`scripts/de037_fetch_seats.py` 调 `ak.stock_lhb_stock_detail_em(symbol,date,flag)`：akshare 源码 `data_json["result"]["data"]` 在 `result=None` 时抛 `TypeError("'NoneType' object is not subscriptable")`。**东财 datacenter 对该票该日单侧榜返回 `result=null`**（源侧无该侧榜数据），另一侧正常。→ **结构性源数据缺失**，重试不可能成功，**非脚本/网络/限频问题**。

### 3.2 探测证据（akshare 权威路径，148 全量）

- **探测方法**：`scripts/de072_gap_probe_ak.py`，用 **akshare 实际抓取通道**（`ak.stock_lhb_stock_detail_em`）对 148 真缺口逐 key 探测买入/卖出两侧（顺序、DELAY=1.5s 限速）。
- **为何不用 requests 直探测**：requests 直连 datacenter 在本会话**不可靠**——`de072_probe_source.py`（WORKERS=5 并发 649）全 null（限流）；顺序 DELAY=1.2s 仍对已实测「买入有数据」的 key（如 `sh.600269|2019-11-20`，8 样本曾实测 buy=5）报「双无」假象。故作废 requests 结果（`de072_probe_results.jsonl`），以 akshare 探测为权威。
- **结果**（`de072_gap_probe_ak.jsonl`=148 行 + `de072_gap_probe_ak_stats.json`）：

| 分类 | 数量 | 说明 |
|---|---|---|
| **buy有 / sell无(TypeError)** | **142** | 买入侧 akshare 正常拿到数据，卖出侧 `result=None`（源侧无卖出榜）→ 结构性缺失 |
| **buy无(TypeError) / sell有** | **6** | 买入侧 `result=None`（源侧无买入榜），卖出侧有数据 |
| 双无 | 0 | — |
| **合计** | **148** | 全部为**单侧榜结构性缺失**（0 双侧都缺） |

- **6 个反向缺口（卖出有、买入缺）**：`sh.601990|2020-10-15`、`sh.600109|2022-04-15`、`sh.601198|2022-09-02`、`sh.600929|2023-06-26`（sell=4）、`sh.688173|2023-07-06`、`sh.688192|2023-08-11`（sell=1）。

### 3.3 对进度的影响与裁定请求

- **148 真缺口 = 从未有 ok 的 key**（`de072_gap_keys.jsonl`），**全部为源侧单侧榜缺失**（142 缺卖出 + 6 缺买入）。
- **数据是否可用**：这 148 个 key 的**另一侧数据已在原始件**（买入侧 142 个、卖出侧 6 个，akshare 实际已抓到，只是另一侧抛 TypeError 导致该 key 未记 ok）。→ **建议**：原始件 `seat_raw/seat_records.jsonl` 已含这 148 个 key 的单侧真实数据，**不因对侧缺失而丢弃**；是否按「单侧存在即录入、对侧标注缺失」处理，**须 PM/架构裁定**（涉及 LHB 席位数据完整性口径与准入 8 问，非本单授权）。
- **重试可行性**：结构性源缺失，**重试不可能成功**，本单不再重试。

---

## 四、验收六项自检

| # | 验收项 | 结果 | 依据 |
|---|---|---|---|
| 1 | 635 pending 重试成功率与剩余数 | 成功率 **0%**；剩余（未成功）**635** 全归档 `pending_final_remaining.jsonl` | `de072_retry_seats.py`、归档文件（wc -l=635） |
| 2 | 14 err_pending 处置 | **0 成功 / 14 归档** `err_final_remaining.jsonl` | wc -l=14、首行 `sh.601216` |
| 3 | done.jsonl 去重前后行数 | **607,441 → 220,549 唯一 key**（→220,401 有 ok / 148 真缺口） | `done_dedup.jsonl`、`de072_finalize_stats.json` |
| 4 | seat_records_dedup.jsonl 最终行数 | **219,766 行不变**（全 buy/0 sell，SL-DE-070 判不可用）；0 成功 → 未追加。实际数据在原始件 `seat_raw/seat_records.jsonl`（2.41GB） | wc -l=219,766、`de070_lhb_seat.py` 注记 |
| 5 | 计划任务启用证据 | **无法提供**：任务**不存在**（TASK NOT FOUND），Enable 无从执行；须 PM/架构裁定重建 | PowerShell `Get-ScheduledTask` |
| 6 | 零越界自证 | **未灌库**（生产库 mtime 18:30，本单未写）、**未改 DDL**、**未改 WORKERS/SLEEP**（de037 脚本 mtime 11-14，WORKERS=5/SLEEP=0.3 原样）、**未双实例**（单进程 5 线程=原并发模型）、**未创建/修改任何 `复核报告-*.md`**（R11） | §五 边界自证 |

---

## 五、边界全守自证

- **未灌库**：`data/fusiontrader.db` mtime=2026-11-17T18:30（早于派单 23:2x，本单全程只读）；`data/fusiontrader_slim.db` mtime=11-13 20:09 未动。
- **未改 DDL**：未执行任何 `CREATE/ALTER/DROP`；仅本单新增脚本与 de037 留痕文件。
- **未改 WORKERS/SLEEP**：`scripts/de037_fetch_seats.py` mtime=2026-11-14T13:23 未动，`WORKERS=5`、`SLEEP=0.3` 原样（脚本 L37/L38）。
- **未双实例并发**：`de072_retry_seats.py` 单进程内 `ThreadPoolExecutor(max_workers=5)`（=原并发模型），未并行跑第二个抓取进程；探测脚本单进程顺序。
- **未判准入/gate、未触样本外**：本单只清理/探测/统计，未做任何准入或 gate 判定。
- **未创建/修改任何 `复核报告-*.md`**（R11）：本单零复核报告产出。
- **未删任何数据**：未删 done/raw/dedup 行；仅新增留痕与归档文件（失败重试登记 `pending_final_remaining`/`err_final_remaining`）。

---

## 六、依据链

`派单-DS-DE-072-DS_DE_037清理与续跑恢复-数据工程.md`（PM-278/#213）、`PM-168` 移交 O-1、`DS-DE-042` 复核结论（放行）、`派单-DS-DE-042-DE-037席位明细常驻化续抓-数据工程.md`、`SL-DE-070` 交付（dedup 丢 sell 侧不可用、原始件权威）、`scripts/de037_fetch_seats.py`（数据流 + WORKERS/SLEEP）、`scripts/de070_lhb_seat.py`、`data/de037/` 全留痕（done.jsonl / done_dedup.jsonl / pending_783_final.jsonl / err_pending.jsonl / pending_final_remaining.jsonl / err_final_remaining.jsonl / de072_gap_keys.jsonl / de072_gap_probe_ak.jsonl / de072_gap_probe_ak_stats.json / de072_finalize_stats.json / de072_retry_stats 缺失说明）、`scripts/de072_retry_seats.py` / `de072_finalize.py` / `de072_gap_probe_ak.py`、`01-红线与约束.md` R1/R5/R7/R11、`流转/台账回合编号规则.md`（唯一权威）。

---

## 七、遗留 / 待裁定（移交 PM/架构，本单不擅自决定）

1. **148 真缺口 = 源侧单侧榜结构性缺失**（142 缺卖出 + 6 缺买入）：数据已在原始件（另一侧已抓到），**是否「单侧存在即录入、对侧标注缺失」**——涉及 LHB 席位完整性口径与准入 8 问，须 PM/架构裁定；本单登记不改数据。
2. **`seat_records_dedup.jsonl` 丢 sell 侧（219,766 全 buy）**：SL-DE-070 已判不可用、以原始件为准；本单延续缺陷，重建去重件（含 sell 侧）须另立单。
3. **计划任务 `FusionTrader-DE037-SeatFetch` 不存在**：`Enable-ScheduledTask` 无从执行，须 PM/架构裁定是否 `Register-ScheduledTask` 重建（含任务动作/触发器/凭据）。
4. **`done.jsonl` 累计 607,441 行**：含历史多次重试追加，去重后 220,549 唯一 key；是否清理冗余行（保留 done_dedup 作准）须 PM/架构裁定。
5. **de072_retry_stats.json 未生成**：重试脚本被 SIGTERM 提前终止（本轮 400 批量执行后），未写统计文件；结果以归档文件为准（0 成功/649 全失败），无歧义。

---

## 附：关键命令与产出

- `python scripts/de072_finalize.py` → done_dedup.jsonl（220,549）/ de072_gap_keys.jsonl（148）/ de072_finalize_stats.json
- `python scripts/de072_gap_probe_ak.py 1.5` → de072_gap_probe_ak.jsonl（148）/ de072_gap_probe_ak_stats.json
- `Get-ScheduledTask -TaskName FusionTrader-DE037-SeatFetch` → TASK_NOT_FOUND
