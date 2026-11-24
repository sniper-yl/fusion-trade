# 复核报告 · DS-QA-085 · 独立复核 DS-DE-149（DSDE116 采样器开盘两场零样本根治：探测有限重试）· 测试/质量

**产出会话：测试/质量（真独立会话，非 PM/守门人/架构/开发/数据工程自兼、非编排子代理）**

- 单号：DS-QA-085（系统线·测试/质量段）
- 复核对象：`交付-DS-DE-149-DSDE116采样器开盘零样本根治探测重试策略-数据工程.md`（mtime 15:05:56）+ `scripts/dsde116_live_sampler.py`（14:35:06）+ `tests/test_dsde149_probe_retry.py`（14:40:37）+ `data/dsde149/`（4 文件）
- 对应复核单：`复核单-DS-QA-085-独立复核-DS-DE-149-采样器探测重试根治-测试质量.md`（19:53:18）
- 本报告 mtime：2026-11-23 20:2x CST
- 取证目录：`data/dsqa085/`（pytest_rerun.txt / verify_stdout.txt / delivery_pytest_original.txt）
- **独立重算原则**：以 `scripts/dsde116_live_sampler.py` 源码为真值独立读核 + 本会话独立复跑 10 用例，**不采信**交付件自述结论与守门人粗评。

---

## 总评：**PASS_WITH_CAVEAT**

**一句话结论（人话版）**：这个根治是**真材实料的**——采样器把"开盘那一下探测失败就立刻退出"的毛病，改成了"失败后隔 25 秒重试、最多 4 次、总共不超过 2 分钟"，三条退出路径（探测到交易中就放行、确认非交易就正常退出、全异常就报错退出）都写对了；我独立重跑 10 条单测全过，还逐条看了断言，不是假绿。**三件事要登记**：①真正的"开盘滞后→重试→恢复"这条路径，**今天的真实盘中没有抓到**（14:42 触发时平台一上来就报"交易中"，没用到重试），这条只能等 **11 月 24 日 09:30 计划任务实跑**才算数——这是硬性验收项，**本复核不替你豁免**；②caveat 里的关键词写法有半字之差（见下）；③平台"打点状态"与交易所真实状态的口径裁定，我**不越权判**，归架构/守门人。

---

## §一 执行摘要

| 项 | 结果 | 关键证据 |
|---|---|---|
| C-1 有限重试参数与抽函数 | ✅ PASS | `PROBE_RETRIES=4`（3~5）、`PROBE_INTERVAL_S=25`（20~30）、总窗口 4×25=100s≤120s；`probe_trading_session()` 独立抽函数；逐次留痕 `PROBE_RETRY: 第 N/4 次`；仅非末次退避 |
| C-2 三退出语义 | ✅ PASS | ①`trading`→放行 ②`confirmed_non_trading`→main `return`(0) ③`exhausted_error`→`sys.exit(3)`；main() 三态分支逐行读核 |
| C-3 10 用例独立复跑 | ✅ PASS（附 C-3b） | 本会话独立复跑 **10 passed / 0 failed / 0 error**（0.13s）；参数锁定×4 + 情形①×2 + ②×2 + ③×2 逐用例读断言 |
| C-4 盘中证据可读 | ✅ PASS | 11 tick、`mkt=交易中→收盘竞价→盘后准备中`、`done. ticks=11`、首行`第 1/4 次探测即交易中` |
| C-5 R-3 硬判据不豁免 | ✅ PASS（强制登记） | 交付件 §七.1/§5.2 如实标注；**11-24 09:30 计划任务实跑产出待复核，本复核不豁免**（见 §六 CAVEAT 强制登记） |
| C-6 边界与红线 | ✅ PASS | `gateway_discover.py` mtime 12:18:48 未变、`service.py` 13:41:29 未变；任务设置仅备份未改（`task_backup_before_dsde149_Sampler.xml` 14:43）；生产库 md5 前后一致 |
| C-7 平台口径提请如实 | ✅ PASS | 交付件 §四如实标注平台打点状态、滞后事实、提请架构/守门人；**本复核不越权判口径** |

---

## §二 C-1~C-7 逐项（独立核对，不复用交付方数字）

### C-1 · 有限重试参数与抽函数 —— ✅ PASS

独立读核 `scripts/dsde116_live_sampler.py`：
- L63 `PROBE_RETRIES = 4`（区间 3~5 ✅）、L64 `PROBE_INTERVAL_S = 25`（区间 20~30 ✅）、**总窗口 = 4×25 = 100s ≤ 120s（2 分钟）** ✅；
- L151 `def probe_trading_session(url, hdr, logp)` 独立函数抽出 ✅；
- 逐次留痕：L176-178 `PROBE_RETRY: 第 {attempt}/{PROBE_RETRIES} 次探测 market_status=...` ✅；
- 仅非末次退避：L179-180 / L185-186 `if attempt < PROBE_RETRIES: time.sleep(PROBE_INTERVAL_S)` ✅（末次不 sleep）。

### C-2 · 三退出语义 —— ✅ PASS

| 情形 | 代码行为 | 实测读核 |
|---|---|---|
| ① 重试后=交易中 | L171-174 `return "trading"` | main() L217 收到 → 放行采集 ✅ |
| ② 重试后仍非交易中 | L188-195 `return "confirmed_non_trading"` | main() L218-219 `return`（exit 0）✅ |
| ③ 重试耗尽全异常 | L196-199 `return "exhausted_error"` | main() L220-221 `sys.exit(3)` ✅ |

三值互斥、无第四分支；`got_reading` 优先于异常（先异常后拿到非交易读数 → 走 confirmed，见 C-3 情形③ 反例）。

### C-3 · 10 用例独立复跑 + 逐用例读断言 —— ✅ PASS（附 C-3b）

**本会话独立复跑**（`FT_TEST_DB=data/fusiontrader_slim.db`，不碰生产库）：

```
10 passed in 0.13s  （returncode=0, passed=10, failed=0, errored=0）
```

逐用例断言核对（非假绿）：
- **参数锁定 ×4**：`test_retries_in_range`（3≤R≤5）、`test_interval_in_range`（20≤I≤30）、`test_total_window_le_2min`（R×I≤120）、`test_trading_status_literal`（=="交易中"）——四者均直接断言常量，**非恒真**（若常量越界即失败）✅；
- **情形① ×2**：`test_lag_recovers_to_trading`（[午休,午休,交易中]→第3次trading，断言 calls==3、sleeps==2、PROBE_RETRY+交易日确认留痕）；`test_first_probe_trading_no_retry`（首次即交易中，断言 calls==1、sleeps==[]）✅；
- **情形② ×2**：`test_persistent_non_trading`（全重试≠交易中→confirmed，断言 calls==PROBE_RETRIES、含 NOT_TRADING_DAY_CONFIRMED+口径caveat）；`test_lag_never_recovers_reports_caveat`（全程午休→点明打点≠交易所）✅；
- **情形③ ×2**：`test_all_probe_fail`（全异常→exhausted，断言 calls==PROBE_RETRIES、含 PROBE_FAIL_EXHAUSTED）；`test_mixed_error_then_non_trading_is_confirmed`（[异常,已收盘,...]→优先 confirmed，断言 confirmed_non_trading）✅。

### C-4 · 盘中实测证据可读 —— ✅ PASS

`data/dsde149/sampler_intraday_1442_evidence.log`：14 行。`tick#` 11 条、`done. ticks=11` 1 条。演进 `mkt=交易中（tick1-8）→收盘竞价（tick9-10）→盘后准备中（tick11）`。每 tick `-> 3 files`。**如实登记**：首行 L2「交易日确认 market_status=交易中（第 1/4 次探测）」——14:42 手动触发时平台已正常报交易中，**改造后的"滞后→重试→恢复"路径未在真实盘中捕获**，该路径由单测情形①（`test_lag_recovers_to_trading`）锁定，真实开盘滞后场景待 11-24 09:30 实跑验证。

### C-5 · R-3 硬判据状态如实登记 —— ✅ PASS（强制登记，不豁免）

交付件 §七.1：「11-24 09:30 计划任务实跑产出待复核，本单交付代码+单测+当日等效盘中证据」；§5.2：「正式 R-3 硬判据（11-24 09:30 场、`mkt=交易中` 且 ≥1 样本）留待 11-24 开盘实跑复核」。本会话只读确认计划任务 `FusionTrader-DSDE116-Sampler` **状态=Ready、NextRun=11/24/2026 09:30:00**（未触发、未修改）。**本复核不豁免 R-3**，已在 §六 CAVEAT 强制登记。

### C-6 · 边界与红线 —— ✅ PASS

- `src/gateway_discover.py` mtime **12:18:48**（未变，DE-145 域）；`src/data/realtime/service.py` mtime **13:41:29**（未变，DE-148 域）✅；
- 任务设置：仅备份 `data/dsde149/task_backup_before_dsde149_Sampler.xml`（14:43，2.6KB），**未改设置**；本会话未触发计划任务 ✅；
- 生产库 md5 **前后一致**（复核开始与结束均为 `7620ac73c05de56d2b960b88a63bd00b`）；采样器源码仅 `import sqlite3` 残行、**无 `connect(`/`.db` 调用** → 零写库 ✅；
- 交付件三必答：数据口径（未动清洗/填充）、指标来源（未动指标计算、market_status 仅作探测判据）、未成交/未执行（N/A，非回测/信号任务）——三项实质在位 ✅。

### C-7 · 平台口径提请如实 —— ✅ PASS（不越权裁定）

交付件 §四如实标注：neodata 平台 `market_status` 为**平台打点状态**、与交易所真实状态存在滞后（13:00:01 仍标"午间休市"即证）；重试策略为工程兜底、不改变事实；正式口径裁定（延迟测量口径、"交易中"判定权威源）**提请架构/守门人，本单不自行改判**。本复核**不越权判"平台打点≠交易所状态"口径**，该裁定归架构/守门人（与复核单 §三边界一致）。

---

## §三 R11 三机械校验

| 校验项 | 结果 | 实测值 |
|---|---|---|
| ① mtime 正序 | ✅ | 派单 `13:56:58` < 脚本 `14:35:06` < 单测 `14:40:37` < 交付件 `15:05:56` < 复核单 `19:53:18` < 本报告 `20:2x`（严格正序） |
| ② 首屏真独立署名 | ✅ | 第 3 行「产出会话：测试/质量（真独立会话，非 PM/守门人/架构/开发/数据工程自兼、非编排子代理）」 |
| ③ 证据可复跑 | ✅ | `data/dsqa085/verify_stdout.txt` 全部 C-1~C-7 取证 + `pytest_rerun.txt` 独立复跑 10 用例；命令见 §五 |

**编号注记（双轨）**：任务号 DS-QA-085（守门人立单，照用）；台账回合号 **QA-095** 自取（落盘前 grep 台账 QA 段实际最大=QA-094，QA-093=DS-QA-083、QA-094=SL-QA-061 均已被并行会话占用，只增不复用），双轨注记。

---

## §四 可复跑命令（任何人可重跑）

```bash
cd D:/文档/WorkBuddy/FusionTrader

# 1. 新增单测 10 项独立复跑（预期 10 passed）
FT_TEST_DB=data/fusiontrader_slim.db "C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe" -m pytest tests/test_dsde149_probe_retry.py -v

# 2. 采样器改造代码读核
grep -n "PROBE_RETRIES\|PROBE_INTERVAL_S\|probe_trading_session\|confirmed_non_trading\|exhausted_error\|PROBE_FAIL_EXHAUSTED" scripts/dsde116_live_sampler.py

# 3. 盘中证据 log 读核
tail -30 data/dsde149/sampler_intraday_1442_evidence.log

# 4. 边界未碰（mtime 应为 12:18 / 13:41）
stat -c "%y %n" src/gateway_discover.py src/data/realtime/service.py

# 5. 生产库 md5（应=7620ac73…）
md5sum data/fusiontrader.db
```

---

## §五 结论：**PASS_WITH_CAVEAT**

**C-1~C-7 全部 PASS**。有限退避重试参数与三退出语义读核正确；10 用例独立复跑全过且逐用例读断言非假绿；盘中 11 tick 证据可读；边界 mtime/md5 未变、任务设置未改、采样器零 DB 写；三必答实质在位；平台口径如实提请、本复核不越权裁定；R11 三机械校验全过。

**三项 caveat（如实登记）**：

| # | caveat | 性质 | 处置建议 |
|---|---|---|---|
| **C-3b** | 复核单 C-3 要求 caveat 文本含「平台打点≠交易所」关键词；代码 L192 实际写「平台 **market_status** 打点≠交易所」（中间夹字段名），单测 L139 断言子串「打点≠交易所」——**语义完全到位（平台打点≠交易所），但精确关键词「平台打点≠交易所」非连续子串** | 字面不齐、语义到位，非缺陷 | 建议交付方/开发把 caveat 文本与 C-3 关键词对齐（或复核单放宽为「打点≠交易所」）；不影响实质结论 |
| **R-3 强制登记** | **11-24 09:30 计划任务实跑硬判据（`mkt=交易中` 且 ≥1 样本）尚未到期**，本单交付「代码+单测+当日等效盘中证据」，**不构成 R-3 已闭环** | 硬判据未到期，非本单可豁免 | **须 PM 在台账登记为待观察项**；11-24 09:30 实跑产出后追加复核（PM 或本单 CAVEAT 延续） |
| **C-4b** | 「滞后→重试→恢复」路径**未在真实盘中捕获**（14:42 触发时平台已正常报交易中），现由单测情形①锁定 | 真实场景未捕获，非造假 | 待 11-24 09:30 开盘场实跑捕获后追加复核 |

### 边界声明（本复核会话未做）

- 未写生产库、未连库（md5 以文件哈希核对）；未改 `scripts/`、`tests/`、`src/`、`config/`、registry；
- **未触发采样器实跑、未修改计划任务设置**（仅只读查询确认状态 Ready、NextRun=11/24 09:30）；
- 未判 gate(0/23)、未判 admission、未触 OOS、未升资产状态、未重判资产、未改索引主表、未改他人回合；
- **未越权判平台口径**（平台打点≠交易所状态归架构/守门人）；未起子代理；未采信自述（结论全部独立读核/复跑）。

**复核放行 ≠ 守门人 asset 裁定 ≠ R-3 硬判据闭环**（R-3 待 11-24 09:30 实跑后另审）。

---

**依据**：复核单-DS-QA-085、`01-红线与约束.md` R1/R5/R7/R11、`交付-DS-DE-149-…md`、`派单-DS-DE-149-…md`、`scripts/dsde116_live_sampler.py`、`tests/test_dsde149_probe_retry.py`、`data/dsde149/`（4 文件）、测试质量启动提示词。