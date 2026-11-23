# 退回补充（二次）· DS-DE-037 · 崩溃循环与交付缺失（数据工程）

- **编号**：沿用 `DS-DE-037`（索引 `#147`），不另立新号
- **发起**：PM-176（2026-11-13 23:5x）
- **触发**：用户 23:52「两份退回补充任务执行完成，请确认结果」→ PM 现场核验
- **性质**：**修对了一半，但任务已死、且无交付件**。取数逻辑（T1/T2）与归档（T3）经 PM 实测**确实修对了**，真实数据也落地了；问题在 T4「重启 + 观察窗」的收尾：进程在 23:27 被非正常中断，留下损坏文件尾部，导致此后每 15 分钟启动即崩溃、**零产出**。
- **止损（PM 侧已做）**：23:5x 已 `Disable-ScheduledTask -TaskName 'FusionTrader-DE037-SeatFetch'`（可逆）。**修正后由数据工程自行 `Enable`。**

---

## 一、PM 实测结果（先给结论）

| 项 | 判据 | 实测 | 判定 |
|---|---|---|---|
| T1 symbol 剥前缀 | 调用处已剥 | `scripts/de037_fetch_seats.py` L107 `symbol = code.split('.')[-1]` | ✅ |
| T2 `no_data` 语义 | 不再 `TypeError→no_data` | L109 仅 `df is None or len(df)==0` 置 `no_data`；L133~140 异常一律重试后 `raise RuntimeError` | ✅ |
| T3 归档不删除 | 归档件存在、重建 done | `done_invalid_symbol_20261113.jsonl` 98,391 行 / 9.0MB（22:50）；`err_invalid_symbol_20261113.jsonl` 11,060 行（19:55）；`done.jsonl` 重建后 6,655 有效行（首条 23:02:24） | ✅ |
| T4 重启 + 观察窗 | 30 分钟内 `rows>0` | 23:01:56~23:26:22 观察窗内**正常产出**：`done=6,605` 个 key 有真实行、`seat_records.jsonl` **71,323 行**、`rows=69,380`（做 `rows0` 列实为「rows>0 的 key 数」） | ⚠️ **部分达成** |
| V4 真实产出（脚本判据） | `seat_batch_*.jsonl` 总行数 > 0 | `seat_batch_p0~p5` **仍为 0 字节**（15:57 遗留物，脚本早已不写这些文件） | ⚠️ 判据措辞错（见 §三） |
| V5 边界 | WORKERS=5 / SLEEP=0.3 未动 | L33/L34 实测 5 / 0.3；未灌库 | ✅ |

**真实数据质量（PM 独立校验）**：`seat_records.jsonl` 71,323 行**逐行 `json.loads` 全部成功，坏行 0**；样例行含 `code/trade_date/direction/reason/seat_name/seat_type/buy_amt/buy_ratio/sell_amt/sell_ratio/net_amt/as_of/source/source_tag/rank`，`as_of = trade_date + 1` 前视锁生效。

---

## 二、本次暴露的新缺陷（E1~E3）

### E1（P1·阻断）`done.jsonl` 尾部损坏 → 每次启动崩溃，任务已停滞

- **事实**：`data/de037/done.jsonl` 第 6,656 行起为 **128 字节 `\x00` 空洞**（`od -c` 实测），文件 mtime `23:27:31`，之后无任何写入。
- **后果**：`load_done_keys()`（L206~216）与 `aggregate()`（L181~203）**逐行 `json.loads` 无 try/except**，读到坏行直接抛 `json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)`，进程在 `main()` L222 崩溃，**一条数据都抓不到**。
- **实测证据**：`fetch_seats.log` 尾部两次完整 traceback（mtime 23:47:24）；计划任务 `LastRunTime=23:47:18 / LastTaskResult=1`；23:32、23:47 两次触发均失败。
- **当前进度冻结在**：`done=6,483 / 220,549 = 2.94%`（`progress_seat.json` as_of 23:25:54，`rows=69,380`）。**自 23:27 起零产出，已停滞 30 分钟。**
- **根因**：进程在写 `done.jsonl` 过程中被强杀（非正常退出），Windows 层留下 NUL 填充的残尾；脚本对「自己的文件可能被写坏」**没有任何自愈能力**。

### E2（P2）`seat_records.jsonl` 尾部同样有 NUL 残尾

- 文件 34,513,359 B / 71,323 行，最后一行正常结束于换行，之后为 NUL 填充。
- **71,323 行全部可解析（PM 已验）**，故**截断到最后一个 `\n` 是安全的**；但若直接交 `de037_ingest_seats.py` 灌库，解析器可能报错或吞掉尾部。

### E3（P2）无交付件

`虚拟团队/流转/` 下**只有** `派单-DS-DE-037-…`（13:53）与 `退回补充-DS-DE-037-…`（22:51），**没有 `交付-DS-DE-037-…md`**。按流程无交付件即无法验收，也无法留痕（R11）。

---

## 三、PM 自身判据错误（先认，不甩锅）

V4 原判据写「`seat_batch_*.jsonl` 总行数 > 0」。**该判据是错的**：`de037_fetch_seats.py` 的落盘常量 `RECORDS`（L32）指向 `data/de037/seat_raw/seat_records.jsonl`，`seat_batch_p0~p5` 是 15:57 首轮遗留的 0 字节文件，脚本早已不写它们。

**更正**：V4 判据改为「`seat_records.jsonl` 新增行数 > 0 且新写入行 100% 可解析」。按此更正，**V4 实质已达成**（71,323 行），交付方无过错。

---

## 四、修正任务（T5~T7）

### T5 · 尾部自愈（核心修正）
1. `load_done_keys()` 与 `aggregate()` 的 `json.loads` **逐行包 `try/except`，坏行跳过并计数**（不得静默：末尾打印 `skipped_bad_lines=N`）；
2. 启动时（`main()` 最前）做一次**尾部修复**：定位文件最后一个 `\n`，若其后仍有内容 → **把残尾另存为 `done_corrupt_tail_20261113.txt`（禁删）**，再把 `done.jsonl` 截断到该换行处；
3. `seat_records.jsonl` 同法处理（残尾另存 `seat_records_corrupt_tail_20261113.txt`，截断到最后一个 `\n`）；
4. 写盘加固：每写一条后 `flush()`（`open(...,'a')` 已有），可选 `os.fsync()`；**不要求改并发结构**。

### T6 · 恢复运行 + 30 分钟观察窗（重做 T4）
1. `Enable-ScheduledTask -TaskName 'FusionTrader-DE037-SeatFetch'`（配置不动）；
2. 或先行手动跑一轮验证不崩，再交给计划任务；
3. 观察 30 分钟，记录：`done` 单调递增、`rows` 递增、`seat_records.jsonl` 行数递增、**无 traceback**。

### T7 · 补写交付件
`虚拟团队/流转/交付-DS-DE-037-symbol修正与恢复续抓-数据工程.md`，必须含：
1. T1~T3、T5~T7 逐条执行结果与命令输出；
2. **事故说明**：23:27 进程为何被中断（如实写，写不出就写「原因未定位」）、NUL 残尾如何产生、修复前后行数；
3. 当前真实进度：`done / total / rows / err / 剩余 ETA`；
4. `seat_records.jsonl` 有效行数与可解析率；
5. 明确「**未灌库、未判数据可用性**」。

---

## 五、验收（V6~V9）

| # | 项 | 判据 |
|---|---|---|
| V6 | 坏尾自愈 | 重启后 `load_done_keys` 不崩；日志出现 `skipped_bad_lines` 或截断记录；`done_corrupt_tail_20261113.txt` 存在（若确有残尾） |
| V7 | 恢复产出 | 重启 30 分钟后：`done` 较 6,483 有增长、`rows` 较 69,380 有增长、`seat_records.jsonl` 行数较 71,323 有增长，三者同时成立 |
| V8 | 无崩溃 | 观察窗内 `fetch_seats.log` **零新增 traceback**；计划任务 `LastTaskResult=0` |
| V9 | 交付件 | `交付-DS-DE-037-…md` 存在，含 §四 T7 五项，mtime 晚于本单 |

---

## 六、禁止事项

1. **禁止删除** `done_invalid_symbol_20261113.jsonl` / `err_invalid_symbol_20261113.jsonl` / 任何 `*_corrupt_tail_*.txt`（只归档不删，R7）；
2. **禁止借机改取数策略、加字段、改写盘 schema**（超范围另立单）；
3. **禁止提高 WORKERS 或降 SLEEP**（akshare 限频）；
4. **禁止本单灌库**（`DS-DE-008` 六步另走）；
5. **禁止**把 `seat_batch_p0~p5` 那 6 个 0 字节文件当作产出（可保留留痕，但不得计入行数）。

---

## 七、灌库前必须处理的两件已知事（不属于本单，但别忘）

1. **1,324 条重复 key**：归档 `done_invalid_symbol_20261113.jsonl` 98,391 行 = 唯一 key **97,067** + 重复 **1,324**（对应索引 `#154` 的 O-1 记录）。灌库时按 `(code, trade_date)` 去重，否则主键冲突。
2. **11,060 条 ConnectionError**：归档在 `err_invalid_symbol_20261113.jsonl`，修正后须重新排队重试，否则席位明细有缺档。

---

## 八、完成回报

回 PM：T5~T7 结果 + V6~V9 自检输出（命令与原始输出）+ 重启时间戳 + 事故说明。PM 将独立复跑 V6/V7/V8 后回写索引 `#147`；**独立复核仍由测试/质量出报告，PM 不代写**。
