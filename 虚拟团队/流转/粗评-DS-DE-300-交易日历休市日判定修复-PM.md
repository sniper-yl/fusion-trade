# 粗评：DS-DE-300 · 交易日历休市日判定修复（PM 自查，非独立复核）

> **单号**：DS-DE-300（#781）｜**派单回合**：PM-1806｜**粗评回合**：PM-1807（2027-01-01）
> **交付件**：`虚拟团队/流转/交付-DS-DE-300-交易日历休市日判定修复-数据工程.md`（mtime 11:30；原件 MD5 `c0bb801011440029e285ca49b4829b6f`，受理补正后 `1090f84c4c2b08f104e9b8adbf571a54`）
> **outbox**：`虚拟团队/流转/_queue/outbox/DS-DE-300.1/`（11:37 seal）｜**patch**：`DS-DE-300.patch`（12,167 B / `ac053876932a3bd0f8d4e60d41d96253`）
> **结论**：**FAIL（打回 dev 返工，仅证据事实更正；代码实现经 PM 亲跑通过）**

## A. 流量 / 交付面

| 检查 | 结果 | 证据 |
|---|---|---|
| 交付件首行 / 三必答 | 原地通过（三必答三字段在位） | `form_precheck.py` 3/5 PASS |
| 受理补正项（05 §十二） | **有**：`解释器` 行缺失，`form_precheck.py` 自动补写一行（版本 3.14.10，命令列 `.venv/bin/python -c "import sys;print(sys.version)"`）；交付件 MD5 `c0bb8010…`→`1090f84c…`；outbox 封章原件未改（`c0bb8010…`），证据数字与实质内容未改；`interpreter_version_check.py` 复检 PASS（rc=0） | 工具输出 + md5sum |
| 证据机检 | `evidence_precheck.py --outbox-dir … --tid DS-DE-300 --role de` rc=0（2 项提示：E4/E6 摘要含 rc=3，属预期 fail-closed，已核） | 命令输出 |
| 范围 | patch `git apply --check` + `apply` 于 clean `2513f8b1` 通过；仅 `scripts/live_sampler_sina.py`（改）+ `tests/test_live_sampler_calendar.py`（新增）2 文件；无越界 | PM 自建临时 worktree 实测 |
| 生产库零写入 | 自测前后 `trade_calendar` 9,040 行 / `is_open=0` 行 0 / `db_size=9380708352` / mtime `1798725917` 未变；PM 复算一致 | 只读 URI immutable=1 |

## B. PM 亲跑（非采信交付自述）

在临时 worktree `/tmp/pmde300ck`（基线 `2513f8b1`）apply patch 后亲跑：

| 项 | 命令 | 实跑结果 | 判定 |
|---|---|---|---|
| A1 | `.venv/bin/python scripts/live_sampler_sina.py --once --db data/fusiontrader.db` | `NOT_TRADING_DAY: 2027-01-01 不在 trade_calendar 交易日集合（覆盖内休市日）`，rc=0 | PASS |
| A2 | `--date 2027-01-04 --db data/fusiontrader.db` | `CALENDAR_STATE: 2027-01-04 open`，rc=0 | PASS |
| A3 | `--date 2028-01-01 --db …` | `beyond` + `CALENDAR_BEYOND`，rc=3 | PASS |
| A4 | `--date 2027-01-02` / `2027-01-03` | `closed`，rc=0 | PASS |
| A5 | `--date 1989-01-01`（<min）与 `--db /nonexistent/x.db` | `missing` + `CALENDAR_MISSING`，rc=3 | PASS |
| A6 | 只读对拍 2027 243 日 / 首尾 `2027-01-04`/`2027-12-31` / 全量 9,040 与 `data/de030/trade_calendar_hist.json` | 一致（243、首尾一致、len 9040） | PASS |
| 单测 | `.venv/bin/python tests/test_live_sampler_calendar.py` | `ALL OK`，rc=0（10 例） | PASS |
| R1 | `data/dsde116` 查无 `samples_2027-01-01*` | 无 2027-01-01 样本 | PASS |
| R2 | 直接调 `trading_calendar_state`：01-01/01-02/01-03 closed、01-04 open；`is_open=0` 行 0 | 不依赖 `is_open=0` 行 | PASS |
| R5 | 补丁无 `weekday` 判定、trade_calendar 单一入口 | 仅注释出现；函数唯一入口 | PASS |

## C. 产品面（02-产品定义 / 派单验收口径）

- 功能完整性：覆盖内休市日 → closed/exit 0/不产样本；交易日 open；覆盖外/库缺失/早于覆盖 fail-closed exit 3——实跑与设计一致。**功能达标**。
- 易用性/可诊断性：新增 `--date` 只读诊断入口（不采样不落盘，默认行为不变），`NOT_TRADING_DAY` 措辞与表口径一致。达标。
- 产品价值：静态评估「只存交易日」表口径与采样器判定对齐，消除休市日误报（2027-01-01 09:30 实发故障），未引入写库/第三套口径。达标。

## D. FAIL 原因（实质不合格：A7 证据清单与源码事实不符，须更正）

派单 §三-A **A7** 要求「逐个核查读 `trade_calendar` 的消费侧并输出休市日行为清单」。交付件 E8/A7 清单 6 行中 **3 行与源码不符**（PM 逐行读源码核出）：

1. **行 4 `monitor_tasks.py`**：写「缺行且 date<=max→missing（仅 `--date` 覆盖时告警）」「计划任务不带 `--date` → 不进该分支」。实为 `scripts/monitor_tasks.py:185-212` `_trading_calendar_state`：覆盖内无行 → **`closed`**（非 missing）；且 L700 在采样心跳检查中每次运行都会调用（**非仅 `--date` 时**）。行为结果（休市日不报断链）正确，但描述错误。
2. **行 5 `rt_realtime_poll.py`**：写「不读 `trade_calendar`（0 引用）」。实为 `scripts/rt_realtime_poll.py:211-228` **有引用**：`SELECT is_open FROM trade_calendar WHERE trade_date=?`，休市日（无行/!=1）**记 warning `[DS-DE-228] … skip_non_trading_day`、本轮 0 写入**（行为安全，但「0 引用」与事实不符）。
3. **行 6 `dsde213/refresh_calendar.py`**：写闸门「count>=4 且覆盖到当年 12-31」。实为 `scripts/dsde213/refresh_calendar.py:45-50,153-156`：`TARGET_MAX="2027-12-31"`、`TARGET_COUNT_RANGE=(240,250)` + 结构/空档/跨年校验。描述错误。

按真实性硬规则（`纲领/05 §四`）与 05 §十二「证据与实物不符照实质不合格」：**A7 未过**，判据 1 不成立 → 粗评 **FAIL**，打回开发（原承接角色数据工程）更正证据后重走 ④→⑤（修复建议：更正交付件/A7 证据行描述为实测口径，附对应源码行号与休市日实跑或等价核查输出；代码实现本身无需改动）。

## E. 判定

**FAIL（打回 dev 返工）**；需返工 ONLY 证据事实更正（A7 行 4/5/6），代码实现经 PM 亲跑通过可不再改；返工后重走受理（仅证据更新）+ 粗评 → 通过后派 R11 `DS-QA-386`（#782）。

*PM 自查 · 非独立复核 · PM-1807 · 2027-01-01*

---

## F. 返工 `.2` 复评（PM-1808 · 2027-01-01）→ **粗评 PASS**（supersede §D FAIL；原 FAIL 记录保留为历史事实）

- **返工交付**：`outbox/DS-DE-300.2`（14:01 封章；交付件 10,685 B / MD5 `d519762856a70b8c87cc8ea9517f8257`，流转根同 MD5；patch 未改 `ac053876…` 同 .1；证据 19 件）。
- **受理补正**：`.2` 已自带 `解释器` 行（首列「解释器」、版本 3.14.10），`interpreter_version_check.py` PASS；`form_precheck.py` 5/5 PASS（无补正）；`evidence_precheck.py --outbox-dir … --role de` rc=0（E4/E6 rc=3 预期已核）。
- **FAIL 点闭合（PM 逐行对照源码复核）**：A7 行 4 `monitor_tasks.py` 改为「覆盖内无行→closed、L185-212、L700 每轮调用」——与源码一致；行 5 `rt_realtime_poll.py` 改为「L217-218 读 `is_open`、休市日 `skip_non_trading_day`/0 写入」——与源码一致；行 6 `refresh_calendar.py` 改为「L46 `TARGET_MAX=2027-12-31`、L48 `(240,250)` + 结构/空档/跨年校验、维护 JSON 候选日历」——与源码一致（PM 实测 grep/sed 行号一致）；A7 另附 C-1–C-4 实测命令 + 输出（rc=0），并如实声明 2–6 行为**消费方代码核查、未逐条运行**（如实口径）。E8 行 MD5 已更新为 `eb8d1696b8ecf15659f636681ee99103`（9,995 B，实物一致）。
- **代码未改**：patch MD5 与 .1 相同 → 原 PM 亲跑结论（A1–A6、R1–R6、单测 10 例 ALL OK、零写库、界内 2 文件）继续成立；`git apply --check` 对 clean `2513f8b1` 仍通过。
- **产品面/流程面**：与 §B/§C 同，无回退。
- **结论**：A1–A8 全过、R1–R6 全过 → **粗评 PASS**（流程/交付面 + 产品面均达标），可进入 R11 独立复核（`DS-QA-386` / #782）。

*PM 返工复评 · PM-1808 · 2027-01-01*

---

## G. 二次返工 `.4` 复评（PM-1810 · 2027-01-01）→ **粗评 PASS**（supersede §D FAIL；§F 保留为历史事实）

> 触发：R11 DS-QA-386（#782）结论 FAIL（仅 C6 A7 行 2/3/4/6 与源码不符）；PM-1809 按 01 §三 R11 FAIL 回边打回 dev。

- **返工交付面（实测）**：`outbox/DS-DE-300.4`（15:18 accepted）；交付件 11,354 B / MD5 `8cfcb5ffd6f80fb30aa8c5596dc87930`，流转根同 MD5（mtime 1798787806）；patch MD5 `ac053876932a3bd0f8d4e60d41d96253`（与 .1/.2 完全相同 → 代码未改）；A7 证据新件 22,124 B / MD5 `45c9996c3ef5152364da47aabc2846a8`（mtime 1798787662）。
- **受理（PM-1810，通过）**：交付件首行/三必答在位；`form_precheck.py` 5/5 PASS（无自动补正）；`interpreter_version_check.py` PASS（解释器行 3.14.10）；`evidence_precheck.py --outbox-dir …DS-DE-300.4 --tid DS-DE-300 --role de` rc=0（仅 E4/E6 摘要含 rc=3 提示，属预期 fail-closed，已核）。形式代改登记：无（解释器行产物列为既定占位，与 .2 受理口径一致）。
- **R11 FAIL 点闭合（PM 逐行对照源码复核，亲跑命令 + rc）**：
  - 行 2 `run_daily_chain.py`：`sed -n '60,76p;598,608p'` → L64-73 `load_trade_calendar` 返回 `list[str]`（`return [r[0] for r in rows]`，无 `set(`）、数据源 `cfg["runtime"]["trade_calendar_db"]`、无 `trade_calendar_hist`/JSON 读取；L600 调用、L603 `if today not in cal:`→打印「不在 trade_calendar（非交易日），静默退出」→ `return 0`（无 sleep）。A7 行 2 描述一致 ✓
  - 行 3 `freshness_update.py`：`grep -n "_in_session\|weekday\|monday\|d-3\|expected_trading_day\|load_trade_calendar"` → 全文件无 `_in_session`/`weekday`/`monday`/`d-3`（`_in_session` 在 `monitor_tasks.py:180`）；L46-59 为 `BACKUP_DIR`/`PHASE1_TABLES`/`TABLE_THRESHOLDS` 常量；L112 `min_value`、L116 函数体内 `try:`；L182 `cal = load_trade_calendar(cfg)`、L186 `expected_trading_day(...)` 确参与休市判定。A7 行 3 描述一致 ✓
  - 行 4 `monitor_tasks.py`：`grep -n "calendar"` → L185-212 `_trading_calendar_state`（覆盖内无行→`closed`）、L700 每轮调用、`calendar` 仅在 L708-709 critical 结果字典（info 心跳 payload 无 `calendar`）。A7 行 4 已更正为「info payload 不含 calendar，仅 critical 字典有」✓
  - 行 6 `dsde213/refresh_calendar.py`：`grep -n "TARGET_MAX\|TARGET_COUNT_RANGE\|reasons\|complete"` → L46 `TARGET_MAX="2027-12-31"`、L48 `(240,250)`、L138-155 结构/空档/跨年否决与 reasons 追加（完整判据至 L155）。A7 行 6 已更正为 L138-155 ✓
  - 行 5 `rt_realtime_poll.py`（原 .2 已闭合）：`grep` → L217-218 读 `is_open`、L222-231 `skip_non_trading_day`/0 写入 ✓；A7 文首已如实声明 2–6 行为**消费方代码核查、未逐条运行**，仅行 1 行为实测；附录 C-1–C-7 实测命令输出在位 ✓
- **PM 亲跑（非采信自述，worktree `.worktrees/DS-DE-300` @ `2513f8b1` + patch，dirty 仅 2 文件 `live_sampler_sina.py` 693f8bfe… / `tests/test_live_sampler_calendar.py` db69ae05…）**：
  - `.venv/bin/python tests/test_live_sampler_calendar.py` → `ALL OK`，rc=0（10 例）
  - `--date 2027-01-04 --db data/fusiontrader.db` → `CALENDAR_STATE: 2027-01-04 open`，rc=0
  - `--date 2027-01-02` → `closed`，rc=0
  - `--date 2028-01-01` → `beyond` + `CALENDAR_BEYOND`，rc=3（预期）
  - `--date 1989-01-01` → `missing` + `CALENDAR_MISSING`，rc=3（预期）
  - 代码与 patch MD5 未变 → 原 PM 亲跑 A1–A6 / R1–R6 / 单测 10 例 / 零写库 / 界内 2 文件结论继续成立；本轮重跑上述 5 项复核无回退。
- **产品面**：功能/易用性/产品价值同 §C，无回退；A7 证据现与源码一致，消费侧 5 链路结论（无误判、无第三套口径）经 PM 逐行核源码成立。
- **结论**：C6 已闭合，A1–A8 / R1–R6 全过 → **粗评 PASS**，可派新一轮 R11 独立复核（新取号 `DS-QA-387` / #783；DS-QA-386 停 test-review 待结案签字）。

*PM 二次返工复评 · PM-1810 · 2027-01-01*
