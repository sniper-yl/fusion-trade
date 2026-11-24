# 复核单 · DS-QA-085 · 独立复核 DS-DE-149（DSDE116 采样器开盘两场零样本根治：探测有限重试）

- **派单**：PM-513（项目经理，2026-11-23 19:5x）
- **承接**：测试/质量（真独立会话，非 PM/架构/数据工程/开发自兼、非子代理）
- **单号**：DS-QA-085（QA 段前最大 083→085 跳号避 QA-084、全库前缀查重=0、`pre_dispatch_check.sh DS-QA-085` 管道 EXIT=0）
- **复核对象**：交付件 `虚拟团队/流转/交付-DS-DE-149-DSDE116采样器开盘零样本根治探测重试策略-数据工程.md`（mtime 15:05:56，台账 DE-177）+ `scripts/dsde116_live_sampler.py`（mtime 14:35:06，改造）+ 新增 `tests/test_dsde149_probe_retry.py`（10 用例）+ `data/dsde149/`（4 文件：pytest_dsde149.txt / sampler_intraday_1442_evidence.log / manual_run_1425_stdout.log / task_backup_before_dsde149_Sampler.xml）
- **派单依据**：派单-DS-DE-149（PM-503）；来源＝PM-502 §五遗留 + PM-503 实查坐实的「单次探测即退」脆弱行为
- **复核性质**：**全量 R11**（涉及生产采样器代码改造 + 新增单测，必走 R11）

---

## 一、复核核心目标（必答项）

### C-1（核心）改造代码在位且语义正确
- **R-1 有限重试**：`scripts/dsde116_live_sampler.py` 抽出 `probe_trading_session(url, hdr, logp)`——独立读代码核：
  - `PROBE_RETRIES = 4`（3~5 含首次）参数常量；
  - `PROBE_INTERVAL_S = 25`（20~30s）；
  - 总窗口 = 4×25 = 100s ≤ 2 分钟；
  - 逐次留痕 `PROBE_RETRY: 第 N/4 次探测 …`；
  - 仅非末次重试后退避 `time.sleep(PROBE_INTERVAL_S)`。

### C-2（核心）三退出语义正确
| 情形 | 返回 / 行为 | 退出码 | 日志标记 |
|---|---|---|---|
| ① 重试后=交易中 | `trading` → 放行采集 | 正常 | `交易日确认 market_status=交易中（第 N/4 次探测）` |
| ② 重试后仍非交易中（拿到读数） | `confirmed_non_trading` → return(0) | 0 | `NOT_TRADING_DAY_CONFIRMED` + **平台口径 caveat**（点明"平台打点≠交易所状态时刻"）|
| ③ 重试耗尽全异常 | `exhausted_error` → `sys.exit(3)` | 3 | `PROBE_FAIL_EXHAUSTED` |

- 独立跑 10 用例逐项覆盖：情形① ×2（lag→trading / 首次即 trading 不重试）、情形② ×2（全重试≠交易中 / 全程午休）、情形③ ×2（全异常 / 先异常后非交易读数优先 confirmed）。

### C-3（核心）新增 10 用例真验、非假绿
- 独立跑 `pytest tests/test_dsde149_probe_retry.py -v`，10 项应**全 PASS**。
- 逐用例读断言：参数边界锁定、三种情形均真覆盖、caveat 文本含"平台打点≠交易所"关键词。

### C-4 盘中实测证据可读
- 独立读 `data/dsde149/sampler_intraday_1442_evidence.log`：11 tick、`mkt=交易中→收盘竞价→盘后准备中`、`done. ticks=11`、EXIT=0。
- **如实登记**：14:42 手动触发时平台已正常报"交易中"，**改造后的"滞后→重试→恢复"路径未在真实盘中捕获**——该路径由单测情形①锁定，真实开盘滞后场景待 11-24 09:30 计划任务实跑验证（R-3 硬判据）。

### C-5 R-3 硬判据状态如实登记
- 交付件 §七.1：11-24 09:30 计划任务实跑产出待复核，本单交付"代码+单测+当日等效盘中证据"。
- 本复核**不豁免 R-3**：本单交付≠R-3 已闭环；11-24 09:30 计划任务实跑后须追加复核（PM 或本单 CAVEAT 登记）。

### C-6 边界与红线
- **不碰 gateway_discover.py**（DE-145 域，mtime 12:18:48 未变）。
- **不碰 service.py**（DE-148 域，mtime 13:41:29 未变）。
- **不改计划任务设置**（R-4 关联登记 RealtimePoll 可见控制台风险归 DE-142 域，本单仅备份 task_backup_before_dsde149_Sampler.xml 未改设置）。
- 生产库 md5 复核前后一致（零写入）。

### C-7 平台口径提请如实
- 交付件 §四：如实标注 neodata 平台 `market_status` 是**平台打点状态**、与交易所真实状态存在滞后（13:00:01 仍标午休即证）。
- 重试策略是工程兜底、不改变事实。正式口径裁定（延迟测量口径、交易中判定权威源）**提请架构/守门人裁定**，本单不自行改判——**PM 须在台账登记待裁定项**。

---

## 二、可复跑命令

```bash
# 1. 新增单测 10 项独立跑（预期 10 passed）
FT_TEST_DB=data/fusiontrader_slim.db "C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe" -m pytest tests/test_dsde149_probe_retry.py -v

# 2. 采样器改造代码读核（probe_trading_session + 三退出语义）
grep -n "PROBE_RETRIES\|PROBE_INTERVAL_S\|probe_trading_session\|confirmed_non_trading\|exhausted_error\|PROBE_FAIL_EXHAUSTED" scripts/dsde116_live_sampler.py

# 3. 盘中证据 log 读核（11 tick + 三段 market_status 演进 + done）
tail -30 data/dsde149/sampler_intraday_1442_evidence.log

# 4. 边界未碰（gateway_discover/service.py mtime 应为 12:18/13:41）
stat -c "%y %n" src/gateway_discover.py src/data/realtime/service.py

# 5. 生产库 md5（应=7620ac73…）
md5sum data/fusiontrader.db
```

---

## 三、边界声明

- 本复核全程只读（SQL `mode=ro` + `query_only=1`；不重启计划任务、不触发采样器实跑）。
- 未改代码/单测/证据/交付件/既有报告原文（R7）；未造数（R1）；不代补 R-3 硬判据（11-24 到期后另审）。
- 未判 gate(0/23)、未判 admission、未触 OOS、未升 admission、未改 registry、未重判资产、未起子代理、未改索引主表、未改他人回合。
- **本复核不构成守门人 admitted 裁定**；复核放行/退回 ≠ 守门人资产裁定。
- **不越权判平台口径**：平台打点≠交易所状态的口径裁定归架构/守门人。

---

## 四、交付物

- 复核报告：`虚拟团队/流转/复核报告-DS-QA-085-独立复核-DS-DE-149-采样器探测重试根治-测试质量.md`（首屏「产出会话：测试/质量」+ 三档总评 PASS / PASS_WITH_CAVEAT / FAIL）
- 取证：`data/dsqa085/`（pytest 输出、代码读核 grep、log 读核、边界 mtime、md5 复算）
- 台账回合：QA 段自取号（落盘前 grep 实际最大，撞号报 PM）
- **CAVEAT 强制登记**：R-3 硬判据（11-24 09:30 计划任务实跑）须 PM 在台账登记为待观察项，本复核不豁免。
