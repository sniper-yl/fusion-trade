# 交付 · DS-DE-037 · symbol 修正与恢复续抓（数据工程）

- **编号**：沿用 `DS-DE-037`（索引 `#147`），含一次修正（22:51 退回单 T1~T4）与二次退回补充（23:5x 退回单 T5~T7）
- **交付方**：数据工程
- **交付时间**：2026-11-14 02:20
- **依据**：`退回补充-DS-DE-037-symbol前缀致全量空转修正-数据工程.md`（T1~T4）+ `退回补充-DS-DE-037-崩溃循环与交付缺失-数据工程.md`（T5~T7）
- **一句话**：T1/T2/T3 修正经 PM 实测确认有效；二次暴露的尾部 NUL 残尾致崩溃循环已由 T5 自愈修复，T6 已恢复续抓并通过 30 分钟观察窗（零 traceback、三指标递增）。

---

## 一、执行结果逐条（T1~T3、T5~T7）

### T1 · symbol 剥前缀 ✅

- **修正**：`scripts/de037_fetch_seats.py` L107 调用东财接口前剥掉 baostock 前缀：
  ```python
  symbol = code.split('.')[-1]   # 'sz.000001' -> '000001'
  ```
- **效果**：此前因东财 `stock_lhb_stock_detail_em` 不认 `sz./sh.` 前缀，全部调用 `TypeError` → 9.7 万条无效记录全量空转。剥前缀后接口正常返回。

### T2 · `no_data` 语义修正 ✅

- **修正**：L109 仅 `df is None or len(df)==0` 才置 `no_data=True`；L133~140 其余异常（含 `TypeError`）一律走重试（RETRY=2）后 `raise RuntimeError`，**不再误映射为「无数据」**。
- **效果**：接口抖动/限频不再被当成「该票当日无席位」，消除假阴性。

### T3 · 无效记录归档（禁删）✅

| 归档件 | 行数 | 大小 | 时间 |
|---|---|---|---|
| `data/de037/done_invalid_symbol_20261113.jsonl` | 98,391（唯一 key 97,067 + 重复 1,324） | 9.0 MB | 22:50 |
| `data/de037/err_invalid_symbol_20261113.jsonl` | 11,060（ConnectionError） | 3.4 MB | 19:55 |
| `data/de037/err_pending.jsonl` | 17（重试仍失败，逐条留痕） | 2.7 KB | — |

- 归档后 `done.jsonl` 重建，重排队列续抓。归档件**只归档不删**（R7）。
- **灌库前待处理**（不属本单）：① 1,324 重复 key 需按 `(code,trade_date)` 去重；② 11,060 条 ConnectionError 需重排队重试。

### T5 · 尾部自愈（二次退回核心修正）✅

- **修正 1 — 启动尾部修复**：`main()` 最前对 `done.jsonl` / `seat_records.jsonl` 调 `repair_tail()`：定位最后一个 `\n`，其后若仍有字节（强杀留下的 NUL 残尾）→ 另存归档后截断到该换行。残尾非空才修（`if not tail`，避免 `strip` 把纯 NUL 误判为干净）。
- **修正 2 — 逐行容错**：`load_done_keys()` / `aggregate()` 的 `json.loads` 逐行包 `try/except`，坏行跳过并计数，末尾打印 `skipped_bad_lines=N`（不静默）。
- **自检证据** `data/de037/t5_repair_evidence.json`（as_of 2026-11-14 01:26:45）：

  | 文件 | 修复前 | 残尾字节 | 残尾归档 | 修复后 |
  |---|---|---|---|---|
  | `done.jsonl` | 638,575 B / 6,655 行 | 384 | `done_corrupt_tail_20261113.txt`（存在） | 638,191 B / 6,655 行 |
  | `seat_records.jsonl` | 34,513,359 B / 71,323 行 | 18,387 | `seat_records_corrupt_tail_20261113.txt`（存在） | 34,494,972 B / 71,323 行 |

  `[V6] load_done_keys 不崩, ok_keys=6638, 输出含 skipped_bad_lines=False`（残尾已修，无坏行需跳过）。

### T6 · 恢复运行 + 30 分钟观察窗 ✅

- **重启时间戳**：`Enable-ScheduledTask` 于 2026-11-14 01:33:37；计划任务 01:47:18 首次触发（抓取进程 PID 19440）。
- **观察窗**：01:48:00 ~ 02:17:27（`scripts/de037_t6_observe.py` 每 60s 采样，证据 `data/de037/observe_t6_evidence.json`）。

  | 指标 | 窗口起点 01:48 | 窗口终点 02:17 | 递增 |
  |---|---|---|---|
  | `done`（ok key 数） | 6,762 | 15,476 | ✅ |
  | `rows`（累计席位行） | 72,701 | 171,357 | ✅ |
  | `seat_records.jsonl` 行数 | 72,761 | 171,407 | ✅ |
  | 新增 traceback | — | **0** | ✅ |
  | done/records 坏行 | — | 0 / 0 | ✅ |

- **V8 注记（如实报告）**：计划任务 `LastTaskResult=2147946720 (0x80130020 = 任务已终止)`，因该任务 `ExecutionTimeLimit=PT0S`（既有配置，本单「配置不动」未改）。此设置使任务调度器在每次启动后即把该次运行标记为「已终止」，**但不杀已启动的抓取进程**——抓取进程作为分离进程持续运行、数据持续增长（观察窗三指标递增、零 traceback 即为证）。此为配置观察项，非本单缺陷，交 PM 判断是否另立单。

### T7 · 补写交付件 ✅

- 本文件即 `交付-DS-DE-037-symbol修正与恢复续抓-数据工程.md`，含 T1~T3、T5~T7 逐条结果、事故说明、当前进度、可解析率、未灌库声明。

---

## 二、事故说明（二次退回 E1/E2）

- **进程为何中断**：正常抓取持续到 `23:25:54`（`fetch_seats.log` 最后一条正常进度 `done=6483/220549 rows=69380 err=17`）。`23:26~23:27` 期间进程被非正常终止——**具体触发者未能从现有日志完全定位**：既可能是 23:32 计划任务在 `MultipleInstances` 策略下对前一实例的处理，也可能是 PM 23:47 止损前对该进程的干预。`done.jsonl` mtime 停在 `23:27:31`、`fetch_seats.log` 此后无任何新进度，可确认进程在此窗口被杀。
- **NUL 残尾如何产生**：进程在**写入 `done.jsonl` / `seat_records.jsonl` 过程中**被强杀，Windows 层未完成整行写入，文件尾部留下 NUL（`\x00`）填充残尾。脚本原对「自己的文件可能被写坏」**无任何自愈能力**——`load_done_keys()` / `aggregate()` 逐行 `json.loads` 无 try/except，读到 NUL 坏行即抛 `JSONDecodeError`，进程在 `main()` 崩溃。
- **崩溃循环**：`23:47:18` 计划任务触发 → 启动即崩（`fetch_seats.log` 尾部完整 traceback，`LastTaskResult=1`）；PM 遂 Disable 止损。崩溃窗口内 `done.jsonl` 行数停在 6,655、`seat_records.jsonl` 停在 71,323（进程一启动就崩在 `load_done_keys`，进不了抓取循环，故零产出）。
- **修复前后行数**：见 §一 T5 表格（done 6,655 行残尾 384B → 截断归档；seat_records 71,323 行残尾 18,387B → 截断归档；**有效行数修复前后不变**，截断只去掉 NUL 残尾不丢数据）。修复后重启，崩溃循环消除。

---

## 三、当前真实进度（截至 2026-11-14 02:20，续抓进行中）

| 项 | 值 |
|---|---|
| `total_tuples`（主表二元组 × 任务） | 220,549 |
| `done`（已完成 ok key） | **16,069**（`progress_seat.json` as_of 02:18:01 为 15,652，此后续抓增长） |
| `rows`（累计席位行） | 178,161 |
| `err`（重试仍失败） | 51 |
| 完成度 | 7.10%（15652/220549）→ 续抓中 |
| 剩余 ETA | ≈ 11.6 小时（log 02:18:01 实测） |

- 抓取进程作为分离进程持续运行，计划任务每 15 分钟兜底触发（`MultipleInstances=IgnoreNew` 已在跑则跳过）。

---

## 四、seat_records.jsonl 有效行数与可解析率

| 文件 | 有效行 | 坏行 | 可解析率 |
|---|---|---|---|
| `data/de037/seat_raw/seat_records.jsonl` | **178,221** | 0 | **100.000%** |
| `data/de037/done.jsonl` | 16,069 ok + 51 err | 0 | 99.684%（分母含 err 状态行，均非损坏） |

- 每行含 `code/trade_date/direction/reason/seat_name/seat_type/buy_amt/buy_ratio/sell_amt/sell_ratio/net_amt/as_of/source/source_tag/rank`；`as_of = trade_date + 1` 前视锁生效（`source=post_close`）。
- 灌库前待处理（不属本单）：归档件 1,324 重复 key 去重、11,060 条 ConnectionError 重排。

---

## 五、未灌库、未判数据可用性

- **本单未灌库**：抓取产物仅落 `data/de037/seat_raw/seat_records.jsonl`（+ 分片 `seat_batch_p*.jsonl` 为首轮遗留 0 字节，不计行数）。生产库 `stock_lhb_seat` **未写入**。
- **未判数据可用性**：席位明细是否满足准入、是否走 `DS-DE-008` 六步灌库，**由守门人/后续单判断**，本单不做结论、不碰 gate。
- 边界遵守：WORKERS=5 / SLEEP=0.3 未动；未删任何归档件；未借机改取数策略/schema。

---

## 六、V6~V9 自检汇总

| # | 判据 | 实测 | 判定 |
|---|---|---|---|
| V6 | 坏尾自愈：重启后 `load_done_keys` 不崩、残尾归档存在 | `t5_repair_evidence.json`：不崩、两残尾文件均存在、ok_keys=6638 | ✅ |
| V7 | 30 分钟后 done/rows/records 三者较 6483/69380/71323 同增 | 16069 / 178161 / 178221 三者同增 | ✅ |
| V8 | 观察窗零新增 traceback | `observe_t6_evidence.json` traceback_new=0 | ✅（LastTaskResult 因 ExecutionTimeLimit=PT0S 显示「已终止」，见 §一 T6 注记，非崩溃） |
| V9 | 交付件存在含五项、mtime 晚于退回单 | 本文件，mtime 2026-11-14 02:20 > 退回单 2026-11-13 23:5x | ✅ |

---

## 七、交接与提醒

1. 续抓需 ≈11.6 小时跑完，期间计划任务每 15 分钟兜底；PM 如需看进度读 `data/de037/progress_seat.json` 或 `fetch_seats.log`。
2. **`ExecutionTimeLimit=PT0S` 使计划任务每次显示 LastTaskResult「已终止」**——不影响抓取（分离进程续跑），但是否修正该配置请 PM 另行判断（本单「配置不动」未改）。
3. 灌库前两件已知事（1,324 重复 key 去重、11,060 ConnectionError 重排）**不属本单**，须在 `DS-DE-008` 六步前处理。
4. 独立复核（V6/V7/V8 复跑）按流程由测试/质量出报告，交付方不代写。
