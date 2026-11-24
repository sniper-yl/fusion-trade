# 交付 DS-DE-149 · DSDE116 采样器开盘两场零样本根治（探测重试策略）· 数据工程

- 交付人：数据工程（真独立会话）
- 日期：2026-11-23 15:0x
- 性质：**新派单交付**（根治 PM-502 §五遗留项 + PM-503 实查坐实的「单次探测即退」脆弱行为）
- 派单依据：派单-DS-DE-149（PM-502、PM-503）
- 台账号：DE-177（数据工程 DE 段自取号，只增不复用）

---

## 一、交付结论（一句话）

采样器 market_status 探测已从「单次即退」改造为**有限退避重试 + 三退出语义**（R-1/R-2 达成），并附 10 项单测全绿、盘中实测 11 tick 证据、计划任务改设置前 XML 备份。**11-24 09:30 硬判据（R-3）尚未到期，本单交付「代码+单测+当日等效盘中证据」，R-3 留待 11-24 开盘场实跑复核。**

---

## 二、根因与改造（R-1 / R-2）

### 2.1 根因（PM-502 §五 + PM-503 坐实）

`scripts/dsde116_live_sampler.py` 原 `main()` 对 market_status **单次探测、≠交易中即退**：

| 时刻 | 原日志结果 | 问题 |
|---|---|---|
| 09:30:02 | `PROBE_FAIL: URLError WinError 10061` → 保守退出 | 探测失败**单次即退、无重试** |
| 13:00:01 | `NOT_TRADING_DAY: market_status=午间休市` | 平台打点滞后（13:00:01 仍标午休），单次探测即退 → 当日 PM 场零样本，NextRun 拖到次日 09:30 |

### 2.2 改造（R-1：有限重试）

抽出独立探测函数 `probe_trading_session(url, hdr, logp)`，替换原单次探测段：

- 参数写进脚本常量：`PROBE_RETRIES = 4`（3~5 含首次）、`PROBE_INTERVAL_S = 25`（20~30s），**总窗口 = 4×25 = 100s ≤ 2 分钟**；
- **逐次留痕**：每次非交易中/异常均记 `PROBE_RETRY: 第 N/4 次探测 …`（R-1）；
- 仅在非末次重试后退避 `time.sleep(PROBE_INTERVAL_S)`。

### 2.3 三退出语义（R-2）

| 情形 | 返回值 / 行为 | 退出码 | 日志标记 |
|---|---|---|---|
| ① 重试后=交易中 | `trading` → 放行采集 | 正常继续 | `交易日确认 market_status=交易中（第 N/4 次探测）` |
| ② 重试后仍非交易中（拿到读数） | `confirmed_non_trading` → return(0) | 0 | `NOT_TRADING_DAY_CONFIRMED` + **平台口径 caveat** |
| ③ 重试耗尽全异常 | `exhausted_error` → `sys.exit(3)` | 3 | `PROBE_FAIL_EXHAUSTED` |

**避免"平台打点滞后"被误记为"非交易日"**：情形②日志显式带 caveat，点明 `平台打点≠交易所状态时刻`（见 §四口径提请），不自行改判。

---

## 三、改动文件与红线核对

| 文件 | 改动 | 红线 |
|---|---|---|
| `scripts/dsde116_live_sampler.py` | 新增常量 + 抽出 `probe_trading_session()` + `main()` 改用三态 | 仅采样器脚本，R7 增量 ✅ |
| `tests/test_dsde149_probe_retry.py` | 新增 10 项单测 | 新增文件 ✅ |
| `src/data/realtime/gateway_discover.py` | **未碰**（DE-145 域） | mtime 12:18 未变 ✅ |
| `src/data/realtime/service.py` | **未碰**（DE-148 域） | md5 `7e91e560…`、mtime 13:41 未变 ✅ |
| 生产库 `data/fusiontrader.db` | **零写库** | md5 `4c3164482ca10697ed6edaf883afd650` 不变 ✅ |

R-4（RealtimePoll 可见控制台窗口点击挂起）：**归属 DE-142 任务设置改造域**，本单不改任务设置、不越权；建议随 DE-142 一并评估 Hidden/输出重定向。计划任务 XML 已按红线**先备份**（未改设置）。

---

## 四、平台口径提请（R-5，不自行改判）

**如实标注**：neodata 平台 `market_status` 为**平台打点状态**，与交易所真实状态时刻存在滞后（13:00:01 仍标"午间休市"即证）。本单重试策略是对该滞后的**工程兜底**，不改变"平台打点时间≠交易所状态时间"这一事实。若需正式口径裁定（如延迟测量口径、"交易中"判定权威源），**提请架构/守门人裁定，本单不自行改判**。

---

## 五、证据清单（`data/dsde149/`，脚本原产物）

| 文件 | 内容 | 判读 |
|---|---|---|
| `pytest_dsde149.txt` | 10 项单测 `10 passed` | 退出码 0，全绿 ✅ |
| `sampler_intraday_1442_evidence.log` | 14:42 手动触发盘中实测 | 11 tick，`mkt=交易中→收盘竞价→盘后准备中`，`done. ticks=11` ✅ |
| `manual_run_1425_stdout.log` | 同上 stdout | EXIT=0 ✅ |
| `task_backup_before_dsde149_Sampler.xml` | 计划任务改设置前 XML 备份 | 红线要求，未改设置 ✅ |

### 5.1 单测覆盖（10 项全绿）

- 参数锁定 ×4：`PROBE_RETRIES∈[3,5]`、`PROBE_INTERVAL_S∈[20,30]`、总窗口≤120s、`TRADING_STATUS=="交易中"`；
- 情形①（开盘滞后→恢复）×2：前 2 次午休、第 3 次交易中 → `trading`，逐次 `PROBE_RETRY` 留痕；首次即交易中 → 不重试不退避；
- 情形②（确认非交易）×2：全重试≠交易中 → `confirmed_non_trading`，日志含 `NOT_TRADING_DAY_CONFIRMED` + `口径 caveat`；全程午休 → 点明"打点≠交易所"；
- 情形③（耗尽异常）×2：全异常 → `exhausted_error`，日志含 `PROBE_FAIL_EXHAUSTED`；先异常后非交易读数 → 优先 confirmed。

### 5.2 盘中实测（14:42 手动触发，等效 R-3 前置验证）

改造后 trading 路径全链路健康：**第 1 次探测即确认交易中**（当时确在交易中，无需重试），随后连续采 11 tick（14:42→15:02，覆盖交易中→收盘竞价→盘后准备中），每 tick `session_files_append` 产出 3 文件，`done. ticks=11`、EXIT=0。此为本单**当日等效盘中证据**；正式 R-3 硬判据（11-24 09:30 场、`mkt=交易中` 且 ≥1 样本）留待 11-24 开盘实跑复核。

---

## 六、必答声明（启动提示词硬规矩：三必答缺一即不合格）

- **数据口径声明**：本轮**未动任何数据清洗/填充逻辑**。改动仅限 `scripts/dsde116_live_sampler.py` 的 market_status 探测流程（单次即退→有限退避重试）与退出语义，属采样触发控制层，不触碰 tick 数据的采集字段、不触碰落库字段、无任何 fill/插值/倒推。生产库零写（md5 `4c316448…` 不变）。R1 无涉。
- **指标来源声明**：本轮**未动任何指标计算**。`market_status` 为 neodata 平台返回的盘面状态字段，仅用作"是否开市"的探测判据，不参与任何因子/指标计算，故无盘后 vs 实时同步问题。
- **未成交/未执行记录**：本轮为采样器探测链路改造 + 单测，**非回测/信号任务，无信号触发、无成交/未成交概念**，该字段不适用（N/A）。

---

## 七、未竟事项（如实标注）

1. **R-3 硬判据未到期**：11-24 09:30 计划任务实跑产出待复核，本单交付代码+单测+当日等效盘中证据；
2. **滞后→重试→恢复路径未在真实盘中捕获**（14:42 触发时平台已正常报交易中），该路径由单测情形①锁定，真实开盘滞后场景待 11-24 验证；
3. **R-4 归属 DE-142**：任务可见窗口改造不在本单范围，仅备份未改设置；
4. **平台口径**：见 §四，提请架构/守门人，不自行改判。

---

## 八、给守门人/测试的复核指引

- 单测：`FT_TEST_DB=data/fusiontrader_slim.db <项目解释器> -m pytest tests/test_dsde149_probe_retry.py -v`（预期 10 passed）；
- 盘中证据：读 `data/dsde149/sampler_intraday_1442_evidence.log`，核对 11 tick + 三段 market_status 演进 + done；
- 红线：核 `data/fusiontrader.db` md5 `4c316448…` 不变、`service.py`/`gateway_discover.py` mtime 未变；
- 定级：PM 独立复跑 + 抽查日志后定级，必要时 R11（R-3 到期后一并判）。