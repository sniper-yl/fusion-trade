# 派单：DS-DE-072 · DS-DE-037 龙虎榜席位明细数据清理与续跑恢复（数据工程）

> **单号**：DS-DE-072（系统线数据工程段，前最大 DS-DE-071，落盘前全目录 `grep -rl "DS-DE-072"`=0 未占用）
> **索引**：#213
> **台账回合**：PM-278
> **承接角色**：数据工程
> **派发时间**：2026-11-17 23:2x
> **触发**：用户 2026-11-17 23:25 指令「DS-DE-037 清理单立即派」。
> **📌 提示词见会话正文，本文件只留占位注记；承接角色按会话正文提示词执行**
> **状态**：🆕 **已派发生效·在途**

---

## 一、现状实测（PM 2026-11-17 23:2x 只读核查）

| 文件 | 实测值 | 说明 |
|---|---|---|
| `data/de037/progress_seat.json` | done=**219,766**/220,549=**99.645%**、rows=**2,534,076** | 进度已到 99.6% |
| `data/de037/done.jsonl` | **607,041 行**（全部 unique） | 含历史多次重试追加 |
| `data/de037/seat_records_dedup.jsonl` | **219,766 行**（mtime 11-14 23:39） | 已去重记录文件 |
| `data/de037/err_pending.jsonl` | **14 行** | 当前残留错误（此前 PM-168 记 11,060 → 现已清理至 14，数据工程已自行部分处理） |
| `data/de037/pending_783_final.jsonl` | **635 行**（mtime 11-15 14:56） | 783 条 pending 中仍有 635 未处理 |
| 计划任务 `FusionTrader-DE037-SeatFetch` | 状态待确认 | 可能已被 Disable |

---

## 二、任务范围（止血 + 续跑）

### 2.1 数据清理
1. **`pending_783_final.jsonl` 635 条重试**：按批次（每批 ≤50）分批调用东财接口重试，成功行写入 `seat_records_dedup.jsonl`（追加）、失败行归档 `pending_final_remaining.jsonl`；记录重试成功率；
2. **`err_pending.jsonl` 14 条重试**：同上，成功归档、失败标最终失败；
3. **`done.jsonl` 607,041 行去重**：`sort -u > done_dedup.jsonl` 并对比去重前后行数（若去重后 > 220,549 说明有过重试记录、记录差值）；去重后行数作为 `done_final`。

### 2.2 灌库前置核查
1. `seat_records_dedup.jsonl` 最终行数（含本轮重试新增）——预期 ≥ 219,766 + 本次新增；
2. 按 `(code|trade_date)` 唯一键去重复核（PM-168 移交项 O-1），去重后行数写入交付件；
3. 灌库 SQL 草稿：`INSERT INTO stock_lhb_seat (code, trade_date, direction, rank, seat_name, seat_type, buy_amount, sell_amount, net_amount, as_of, source_tag) VALUES ...`（照 `DS-AR-025` DDL）。

### 2.3 续跑触发
完成清理后：**重新 `Enable-ScheduledTask FusionTrader-DE037-SeatFetch`**（DS-DE-042 成果），恢复每 15 分钟轮询，直至 `done_final` = 220,549（100%）。

---

## 三、边界（红线）

- **不灌库**：本单只清理与恢复续跑、不写生产库（灌库归 DS-DE-035 已结案后续批次）；
- **不改 `DS-DE-037` 验收口径**（DS-DE-042 §一 明确不改原单验收）；
- **不擅自提高 `WORKERS` / 降低 `SLEEP`**（akshare 限频）；
- 不双实例并发（`MultipleInstances=IgnoreNew` 已设）、不判 gate、不触样本外、不创建/修改任何 `复核报告-*.md`（R11）。

---

## 四、交付与验收

交付件 `交付-DS-DE-072-DS_DE_037清理与续跑恢复-数据工程.md`。验收六项：
1. 635 pending 重试成功率与剩余数；
2. 14 err_pending 处置结果；
3. done.jsonl 去重前后行数对比；
4. `seat_records_dedup.jsonl` 最终行数；
5. 计划任务启用证据（`Get-ScheduledTask` 状态 Running / Ready）；
6. 零越界自证（未灌库、未改 DDL、未代写复核报告）。

交付后 PM 粗评 + 派测试/质量附随独立复核，报告未到账不结案。

**依据链**：`PM-168` 移交 O-1；`DS-DE-042` 复核结论（放行）；`data/de037/` 全部文件（PM 23:2x 只读核查）；`派单-DS-DE-042-DE-037席位明细常驻化续抓-数据工程.md`；`01-红线与约束.md` R1/R7/R11；`流转/台账回合编号规则.md`（唯一权威）。