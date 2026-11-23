# 复核报告 · DS-DE-072 · DS-DE-037 龙虎榜席位明细清理与续跑恢复 · 独立复核（测试/质量）

> **产出会话**：测试/质量（真独立会话，非 PM/守门人/架构/数据工程/开发自兼、非编排子代理）
> **对应复核单**：`流转/复核单-DS-DE-072-附随独立复核-测试质量.md`（2026-11-18 00:07）
> **复核对象**：`流转/交付-DS-DE-072-DS_DE_037清理与续跑恢复-数据工程.md`（数据工程，mtime 2026-11-18 00:12:37）
> **对应派单**：`派单-DS-DE-072-DS_DE_037清理与续跑恢复-数据工程.md`（2026-11-17 23:29:52）
> **报告时点**：2026-11-18 00:4x
> **性质**：清理+续跑执行单复核（不灌库）——验「六项验收真实、0 成功根因、148 缺口全量探测、零越界」；**不裁定移交项、不判 gate**
> **R11**：本报告由测试/质量真独立会话出具，PM/守门人/架构/数据工程/开发不代写、不修改。

---

## 一、零越权取证（复核前置）

本复核**只读**：未改交付件、未改 `src/`、未写任何库、不判 gate/准入、不触样本外。核验仅读既有文档/代码/配置/日志/JSONL/parquet/数据库/系统任务计划。

---

## 二、V1~V6 逐项复核 + §三 148 缺口探测（独立取证，非采信自述、非采信守门人粗评）

### V1 635 pending 重试真实性（验收①）✅ PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| 输入/归档行数 | `wc -l pending_783_final.jsonl` = 635、`pending_final_remaining.jsonl` = 635 | ✅ 输入=归档，0 成功成立 |
| retry 脚本 | `scripts/de072_retry_seats.py`：`WORKERS=5`/`SLEEP=0.3` 照原脚本、分批 ≤50/批 | ✅ 未提高限频、未改并发模型 |
| **0 成功根因** | `err_final_remaining.jsonl` 首行：`err: "源侧卖出榜 result=null（东财无该日卖出榜数据...akshare 抛 TypeError）"`；akshare 源码 `stock_lhb_stock_detail_em` L803 `data_json["result"]["data"]` 抛 `TypeError: 'NoneType' object is not subscriptable` —— `data_json["result"]` 为 `None` | ✅ **失败为结构性源缺失、非脚本/网络 bug** |

### V2 14 err_pending 处置（验收②）✅ PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| 归档行数 | `err_pending.jsonl`=14、`err_final_remaining.jsonl`=14 | ✅ 全归档、无静默丢弃 |
| 新增记录 | `retry_new_records.jsonl` 行数 = **0** | ✅ 0 成功 → 0 追加，无副作用 |

### V3 done.jsonl 去重（验收③）✅ PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| 前后行数 | `done.jsonl`=607,441、`done_dedup.jsonl`=220,549 | ✅ 与交付 §二.2 一致 |
| 统计 JSON | `de072_finalize_stats.json`：raw_lines=607,441、unique_keys=220,549、ok_keys=220,401、gap_keys=148 | ✅ |
| 去重方法 | `scripts/de072_finalize.py`：按 key 取末次状态（非 `sort -u`），规避 GBK 字节问题 | ✅ 语义正确、非整行去重 |

### V4 seat_records_dedup 行数与移交自证（验收④）✅ PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| 行数 | `seat_records_dedup.jsonl`=219,766 行 | ✅ 交付自陈"不变、0 追加"属实 |
| 权威源说明 | `scripts/de070_lhb_seat.py` 首屏注记（dedup 丢 sell 侧不可用、原始件 `seat_raw/seat_records.jsonl` 权威） | ✅ 交付未往残缺 dedup 追加、无副作用 |

### V5 计划任务 TASK NOT FOUND（验收⑤，**重点**）✅ PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| 任务确实不存在 | `powershell Get-ScheduledTask -TaskName 'FusionTrader-DE037-SeatFetch'` → **TASK NOT FOUND**（非 Disable，是不存在/未注册） | ✅ |
| 未越权重建 | 交付未擅自 `Register-ScheduledTask`，如实移交 PM/架构 | ✅ |

### V6 零越界（验收⑥）✅ PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| 零灌库 | `fusiontrader.db` mtime 18:30（早于派单 23:29）；`fusiontrader_slim.db` 11-13 20:09 | ✅ |
| WORKERS/SLEEP 未改 | `de037_fetch_seats.py` mtime 11-14 13:23，WORKERS=5/SLEEP=0.3 原样 | ✅ |
| 复核报告 | 交付件未创建/修改任何 `复核报告-*.md` | R11 遵守 |
| 双实例 | `de072_retry_seats.py` 单进程 `ThreadPoolExecutor(max_workers=5)` | ✅ 单进程 |

---

## 三、§三 148 缺口全量探测复核（本次核心结论）✅ PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| 缺口数 | `wc -l de072_gap_keys.jsonl` = **148** | ✅ 与 ok_keys 220,401 互补 |
| 分类独立重算 | 读 `de072_gap_probe_ak.jsonl`：`buy有/sell无(TypeError)`=**142**、**buy无/sell有**=**6**、**双无**=**0** | ✅ 142+6=148、双无=0 |
| 统计 JSON | `de072_gap_probe_ak_stats.json`：buy_has_data=142、sell_has_data=6、sell_typeerror=142、buy_typeerror=6 | ✅ 与逐行重算一致 |
| 根因可信 | **akshare 复探 4 个样本（3 个 buy有/sell无 + 1 buy无/sell有）全部抛 `TypeError: 'NoneType' object is not subscriptable`**；akshare 源码 L803 `data_json["result"]["data"]` 触发 `TypeError: 'NoneType' object is not subscriptable` → `data_json["result"]` 为 `None` | ✅ **结构性源缺失属实、重试不可能成功** |
| 移交项自证 | 交付 §七 五项移交（单侧录入口径、dedup 重建、计划任务重建、冗余清理、retry_stats 缺失）如实登记、未越权改口径 | ✅ |

---

## 四、最终判定

### ✅ PASS（可交 PM 结案，移交项另立单处置）

**理由**：
1. **V1** 635 pending 重试真实、0 成功根因确为结构性源缺失（akshare 抛 TypeError、data_json["result"]=None）、重试脚本/并发/限频均符合授权；
2. **V2** 14 err_pending 全归档、0 追加；
3. **V3** done.jsonl 去重 607,441→220,549 唯一 key（220,401 ok / 148 gap），去重语义正确；
4. **V4** seat_records_dedup 219,766 行不变、0 追加、原始件权威源自证；
4. **V5** 计划任务 TASK NOT FOUND 独立确认、未越权重建；
5. **V6** 零越界全项通过（生产库 mtime 早于派单、WORKERS/SLEEP 未改、零写库、零双实例）；
5. **§三 148 缺口探测**：142+6=148、双源一致性 100%、akshare 复探 4 样本全部抛 TypeError（data_json["result"]=None）→ **结构性源缺失属实、重试不可能成功**，根因可信、分类 142+6=148 独立重算一致。

**DS-DE-072 清理+续跑恢复执行真实、六项验收全部达标、148 缺口探测根因可信、零越界。可交 PM 结案，三项移交（单侧录入口径/dedup 重建/计划任务重建）属 PM/架构裁定，本单不代裁定。**

---

## 五、移交项确认（不代裁定）

| 移交项 | 归属 | 复核确认 |
|---|---|---|
| 148 缺口单侧录入口径（单侧存在即录入、对侧标注缺失） | PM/架构 | ✅ 已登记挂账，本单未改口径 |
| seat_records_dedup.jsonl 重建（含 sell 侧） | 数据工程/架构 | ✅ 交付件已自陈不可用、本单未动 |
| 计划任务重建（Register-ScheduledTask） | PM/架构 | ✅ 授权未授本单重建、已移交 |
| done.jsonl 冗余行清理 | PM/架构 | ✅ 交付件已说明、本单未动 |
| de072_retry_stats.json 缺失 | 数据工程 | ✅ 交付件说明、结果以归档为准 |

> 以上移交项均**边界外**，本复核不越界代裁定。

---

## 六、可复跑证据清单（供第三方独立复核）

| 证据 | 复跑命令/方法 |
|---|---|
| V1 635 pending | `wc -l data/de037/pending_783_final.jsonl data/de037/pending_final_remaining.jsonl`（635/635） |
| V1 根因 | `cat data/de037/err_final_remaining.jsonl | head -1` → `result=null`；`python -c "import akshare as ak; r=ak.stock_lhb_stock_detail_em(symbol='sh601216', date='20171026'); print(r)"` → `TypeError: 'NoneType' object is not subscriptable` |
| V2 14 err | `wc -l data/de037/err_pending.jsonl data/de037/err_final_remaining.jsonl data/de037/retry_new_records.jsonl`（14/14/0） |
| V3 去重 | `wc -l data/de037/done.jsonl data/de037/done_dedup.jsonl`（607441/220549）；`cat data/de037/de072_finalize_stats.json` |
| V4 dedup | `wc -l data/de037/seat_records_dedup.jsonl`（219766）；`grep -n "丢 sell 侧不可用" scripts/de070_lhb_seat.py` |
| V5 计划任务 | `powershell Get-ScheduledTask -TaskName 'FusionTrader-DE037-SeatFetch'` → TASK NOT FOUND |
| 零越界 | `stat data/fusiontrader.db`（18:30 早于派单）；`grep -rnE "INSERT.*INTO|UPDATE|DELETE" scripts/de037_fetch_seats.py scripts/de072_retry_seats.py`（0） |
| §三 148 缺口 | `wc -l data/de037/de072_gap_keys.jsonl`（148）；`cat data/de037/de072_gap_probe_ak_stats.json`（142/6/142/6）；`python -c "import json; [print(json.loads(l)['category']) for l in open('data/de037/de072_gap_probe_ak.jsonl')]" | sort | uniq -c` → 142/6/0 |
| 根因复探 | `python -c "import akshare as ak; r=ak.stock_lhb_stock_detail_em(symbol='sh600257', date='20190722'); print(r)"` → `TypeError: 'NoneType' object is not subscriptable` |
| 计划任务 | `powershell Get-ScheduledTask -TaskName 'FusionTrader-DE037-SeatFetch'` → TASK NOT FOUND |
| 零越界 | `stat data/fusiontrader.db`（18:30 早于派单）；`stat scripts/de037_fetch_seats.py`（11-14 13:23）；`grep -n "ThreadPoolExecutor" scripts/de072_retry_seats.py`（单进程） |

---

*测试/质量真独立会话出具 · 2026-11-18 00:5x · DS-DE-072 独立复核 · 只读零越权、六项验收真实、148 缺口根因确证、零越界、不裁定移交项、不判 gate、不触样本外、不灌库、不改码*