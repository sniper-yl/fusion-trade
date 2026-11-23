# 复核单 · DS-DE-072 · DS-DE-037 龙虎榜席位明细清理与续跑恢复 · 附随独立复核（测试/质量）

> **承接角色**：测试/质量（真独立会话，非 PM/守门人/架构/开发自兼、非编排子代理）
> **对应派单**：`流转/派单-DS-DE-072-DS_DE_037清理与续跑恢复-数据工程.md`（mtime 2026-11-17 23:29:52）
> **复核对象**：`流转/交付-DS-DE-072-DS_DE_037清理与续跑恢复-数据工程.md`（数据工程，mtime 2026-11-18 00:12:37）
> **索引**：#213 ｜ **台账粗评回合**：PM-285
> **📌 提示词见会话正文，本文件只留占位注记；承接角色按会话正文提示词执行**
> **性质**：清理+续跑执行单复核（不灌库）——验「六项验收真实、0 成功根因、148 缺口全量探测、零越界」；**不裁定移交项、不判 gate**
> **R11**：本报告须由测试/质量真独立会话出具；报告未到账前不结案，PM 禁代写。

---

## 一、零越权前置

只读复核：不改交付件、不改 `src/`、不写任何库、不判 gate/准入、不触样本外。允许读 `data/de037/` 全部留痕、跑只读统计脚本。本单**不灌库**（灌库归 DS-DE-035 后续批次）。

---

## 二、V1~V6 逐项复核（独立取证，非采信自述）

### V1 635 pending 重试真实性（验收①）
| 核查项 | 独立取证 | 判定标准 |
|---|---|---|
| 输入/归档行数 | `wc -l data/de037/pending_783_final.jsonl`（预期 635）、`pending_final_remaining.jsonl`（预期 635） | 输入=归档，0 成功成立 |
| retry 脚本 | 读 `scripts/de072_retry_seats.py`：`WORKERS=5`/`SLEEP=0.3` 是否照原脚本、分批 ≤50 | 未提高限频、未改并发模型 |
| 0 成功根因 | 读 `err_final_remaining.jsonl` 首行 + akshare 源码 `stock_lhb_stock_detail_em` 的 `result=None` TypeError 路径 | 失败为结构性源缺失、非脚本/网络 bug |

### V2 14 err_pending 处置（验收②）
| 核查项 | 独立取证 | 判定标准 |
|---|---|---|
| 归档行数 | `wc -l data/de037/err_pending.jsonl`、`err_final_remaining.jsonl`（均预期 14） | 全归档、无静默丢弃 |
| 新增记录 | `wc -l data/de037/retry_new_records.jsonl`（预期 0） | 0 成功 → 0 追加，无副作用 |

### V3 done.jsonl 去重（验收③）
| 核查项 | 独立取证 | 判定标准 |
|---|---|---|
| 前后行数 | `wc -l done.jsonl`（预期 607,441）、`done_dedup.jsonl`（预期 220,549） | 与交付 §二.2 一致 |
| 统计 JSON | 读 `de072_finalize_stats.json`：raw_lines/unique_keys/ok_keys/gap_keys | 607,441/220,549/220,401/148 |
| 去重方法 | 读 `scripts/de072_finalize.py`：按 key 取末次状态（非 `sort -u`） | 语义正确、非整行去重；Windows GBK 字节问题已规避 |

### V4 seat_records_dedup 行数与移交自证（验收④）
| 核查项 | 独立取证 | 判定标准 |
|---|---|---|
| 行数 | `wc -l data/de037/seat_records_dedup.jsonl`（预期 219,766） | 交付自陈"不变、0 追加"属实 |
| 权威源说明 | 读 `scripts/de070_lhb_seat.py` 首屏注记（dedup 丢 sell 侧不可用、原始件 `seat_raw/seat_records.jsonl` 权威） | 交付未往残缺 dedup 追加、无副作用 |

### V5 计划任务 TASK NOT FOUND（验收⑤，重点）
| 核查项 | 独立取证 | 判定标准 |
|---|---|---|
| 任务确实不存在 | 独立跑 `powershell -NoProfile -Command "Get-ScheduledTask -TaskName 'FusionTrader-DE037-SeatFetch' 2>&1"` 或等效只读查询 | 实测 TASK NOT FOUND（非 Disable） |
| 未越权 | 交付是否擅自 `Register-ScheduledTask`（应未做，移交 PM/架构） | 未擅自重建、如实移交 |

### V6 零越界（验收⑥）
| 核查项 | 独立取证 | 判定标准 |
|---|---|---|
| 零灌库 | `stat data/fusiontrader.db`（预期 mtime 11-17 18:30 早于派单 23:29）、`data/fusiontrader_slim.db`（11-13 20:09） | 生产库未被写 |
| WORKERS/SLEEP 未改 | `grep -nE 'WORKERS\|SLEEP' scripts/de037_fetch_seats.py`（预期 5/0.3、mtime 11-14 13:23） | 未提高限频 |
| 复核报告 | 交付件未创建/修改任何 `复核报告-*.md` | R11 遵守 |
| 双实例 | retry 脚本单进程 `ThreadPoolExecutor(max_workers=5)` | 未并行第二抓取进程 |

---

## 三、148 缺口全量探测复核（本次核心结论，重点）

| 核查项 | 独立取证 | 判定标准 |
|---|---|---|
| 缺口数 | `wc -l data/de037/de072_gap_keys.jsonl`（预期 148） | 与 ok_keys 220,401 互补 |
| 分类独立重算 | 读 `de072_gap_probe_ak.jsonl` 每行 `category`/`buy_rows`/`sell_rows`，按 `buy有/sell无(TypeError)`、`buy无(TypeError)/sell有` 计数 | 142 + 6 = 148、双无=0 |
| 统计 JSON | 读 `de072_gap_probe_ak_stats.json` buy_has_data/sell_has_data/sell_typeerror/buy_typeerror | 142/6/142/6 与逐行重算一致 |
| 根因可信 | 抽 2~3 个 key 用 akshare `stock_lhb_stock_detail_em` 复探（DELAY≥1.5s），看单侧 `result=None` | 结构性源缺失属实、重试不可能成功 |
| 移交项自证 | 交付 §七 是否将「单侧存在即录入」口径、dedup 重建、计划任务重建、冗余清理、retry_stats 缺失 五项如实移交而非擅自决定 | 五项移交登记齐全、未越权改口径 |

---

## 四、观察项（如实登记，非本单阻塞项）

| 项 | 说明 | 复核处置 |
|---|---|---|
| 重试成功率 0% | 649 输入全失败——但 635 pending 全部已曾 ok（数据已在原始件），真缺口仅 148；0 成功系源侧结构性缺失 | 请核 §三 探测证据；若成立，不以 0% 判交付失败 |
| 计划任务不存在 | 派单 §2.3 要求 Enable，实测 TASK NOT FOUND、无从执行 | 请核 V5 独立取证；移交 PM/架构裁定，不判本单 FAIL |
| 去重方法偏离派单 `sort -u` | 改用 Python 按 key 取末次状态，理由（GBK 字节 + 整行去重不达 key 级）充分 | 请核方法语义更优、非偷工 |

---

## 五、判定与产出

V1~V6 + §三 逐项全 PASS → 建议 PM 结案；核心数字不符或根因不成立 → 退回数据工程。产出 `复核报告-DS-DE-072-测试质量.md`（首屏署名真独立会话 + §可复跑证据清单）。**三项移交（单侧录入口径/dedup 重建/计划任务重建）属 PM/架构裁定，本报告只核「如实移交、未越权」，不裁定。本单不判 gate、不触样本外、不改码、不写库。**
