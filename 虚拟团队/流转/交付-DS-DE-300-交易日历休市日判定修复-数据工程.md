# 交付：DS-DE-300 · 交易日历休市日判定修复

> **单号** DS-DE-300 ｜ **承接** 数据工程 ｜ **基线** `master@2513f8b1` ｜ **worktree** `.worktrees/DS-DE-300` ｜ **日期** 2027-01-01
> **改动边界**：`scripts/live_sampler_sina.py`（修改）+ `tests/test_live_sampler_calendar.py`（新增），仅此两路径；未触碰 §七 禁改清单与任何策略线文件。
> **受理人形式代改（PM-1815，纲领 05 §十五.2）**：解释器行产物路径/mtime/size/MD5 列原「（待受理人补）」由 PM 按 outbox `evidence/00_interpreter.txt` 实物补齐（39 B / mtime 1798773871 / MD5 `c13dd6f32c464e4c6c88ee958bf20a02`）；未改解释器版本/命令/结论与任何证据数字。

> **本次返工 .4**：仅更正 `evidence/A7_holiday_day_behavior_checklist.md` 与交付件 §三/E8 对应文字（按 R11 DS-QA-386 C6 / PM-1809 §十七逐行核源码）；**代码实现与 patch 不变**（`patch-DS-DE-300-code.patch` MD5 `ac053876932a3bd0f8d4e60d41d96253`）。

## 一、范围（做了什么）

按派单 §二 目标 1/2/3，方案 A 零写库落地：

1. **修 `trading_calendar_state`（`scripts/live_sampler_sina.py` L122–156）**：判定改为一次 `SELECT trade_date, is_open FROM trade_calendar` 全表取数（9,040 行内存判定，无索引回查）：
   - 日期在表内 `is_open=1` → `open`；表内 `is_open=0` 行 → `closed`（兼容旧口径）；
   - **日期落在 `[min,max]` 覆盖区间内但不在交易日集合 → `closed`（覆盖内休市日/周末）**——本单核心修复；
   - `> max` → `beyond`；`< min` / 库缺失 / 库不可读 / 空表 → `missing`，均 fail-closed；
   - 全库口径注释同步（文件头 L25–34、函数 docstring L125–133），删除「必须有 is_open=0 行才判休市」的旧口径表述。
2. **修 `main()`（L480–490）**：`closed` 时记 `NOT_TRADING_DAY` 日志（措辞与现口径一致：「不在 trade_calendar 交易日集合（覆盖内休市日）」，不写「is_open=0」）、**exit 0、不产样本**；`missing/beyond` 仍 exit 3。
3. **新增单测 `tests/test_live_sampler_calendar.py`（10 例，离线临时库）**：open / closed(覆盖内休市日) / closed(周末) / is_open=0 行兼容 / beyond / `<min` missing / 库文件缺失 / 库不可读 / 空表 / main 退出码诊断，每例断言明确。

## 二、影响面

- 直接受益：`live_sampler_sina` 定时器（09:30/13:00）在覆盖内休市日从「误判 CALENDAR_MISSING → fail-closed exit 3」变为「NOT_TRADING_DAY → exit 0 静默」，消除 2027-01-01 09:30 已实际触发的误报。
- 不改变 `open` / `beyond` / `missing` 既有语义：交易日仍照采；覆盖外仍 fail-closed exit 3；库读不到仍 exit 3。
- `--date` 诊断口行为对齐：开市日/休市日 → rc 0，beyond/missing → rc 3（原仅 beyond/missing 有 3，开市日 0；休市日由 3 改 0）。

## 三、未覆盖声明（只登记，不在本单顺手改）

- 本次**未改** `scripts/dsde213/refresh_calendar.py`、`scripts/monitor_tasks.py`、`scripts/freshness_update.py`、`scripts/run_daily_chain.py`、`src/`、`config/` 等 §七 禁改清单；A7 核查中若发现其它消费侧休市日误判**只登记、另报 PM**（见 Evidence E8：本单链路 A1–A6 为行为实测，其余 5 链路为**消费方代码核查、未逐条运行**；A7 行 2/3/4/6 已按 R11 DS-QA-386 C6 与 PM-1809 §十七逐行核源码更正；结论：无误判）。
- 本单**不写生产库、不补休市行、不改 trade_calendar 表结构**——日历已覆盖 2027 全年 243 交易日，无需续期写库。
- 未处理「新浪字段布局变更」的同步责任（文件头 L12–14 声明的两处同步）——属独立单范畴。

## Evidence Matrix

> 解释器：`.venv/bin/python -c 'import sys;print(sys.version.split()[0])'` → **3.14.10**（E_interp 行）。
> 七列表头：E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5；产物路径相对 outbox `虚拟团队/流转/_queue/outbox/DS-DE-300.4/`。本表产物均为实跑产物或只读核查记录；E8（A7）第 1 行为本单链路行为实测，2–6 行为消费方代码核查（未逐条运行），更正处实测命令与输出见产物附录 C-1–C-7。

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | .venv/bin/python -c "import sys;print(sys.version)" | `3.14.10` | evidence/00_interpreter.txt | 1798773871 | 39 | `c13dd6f32c464e4c6c88ee958bf20a02` |
| E1 | .venv/bin/python scripts/live_sampler_sina.py --once --db data/fusiontrader.db | NOT_TRADING_DAY 日志在场、不产样本，rc=0 | evidence/A1_holiday_once.txt | 1798773871 | 509 | e6f1b9f1f54f38917e215ec1b27b6778 |
| E2 | .venv/bin/python scripts/live_sampler_sina.py --once --db data/fusiontrader.db && find . -name 'samples_2027-01-01*' ; ls data/dsde116 | 休市日实跑后无样本文件（data/dsde116 未创建，零落盘），rc=0 | evidence/A1_holiday_once.txt | 1798773871 | 509 | e6f1b9f1f54f38917e215ec1b27b6778 |
| E3 | .venv/bin/python scripts/live_sampler_sina.py --date 2027-01-04 --db data/fusiontrader.db | CALENDAR_STATE: 2027-01-04 open，rc=0 | evidence/A2_trading_date.txt | 1798773871 | 221 | 36626ad1018cd34cf7721716909010f5 |
| E4 | .venv/bin/python scripts/live_sampler_sina.py --date 2028-01-01 --db data/fusiontrader.db | CALENDAR_STATE: 2028-01-01 beyond + CALENDAR_BEYOND fail-closed，rc=3（预期） | evidence/A3_beyond.txt | 1798773871 | 407 | 99b9aac0a0d24bb1cbb28cb22333227f |
| E5 | .venv/bin/python scripts/live_sampler_sina.py --date 2027-01-02 --db data/fusiontrader.db | CALENDAR_STATE: 2027-01-02 closed（周六，覆盖内无行），rc=0 | evidence/A4_weekend.txt | 1798773871 | 207 | 1d3448cf0d238c95b70e67906f4e76f2 |
| E5b | .venv/bin/python scripts/live_sampler_sina.py --date 2027-01-03 --db data/fusiontrader.db | CALENDAR_STATE: 2027-01-03 closed（周日，覆盖内无行），rc=0 | evidence/A4_weekend.txt | 1798773871 | 207 | 1d3448cf0d238c95b70e67906f4e76f2 |
| E6 | .venv/bin/python scripts/live_sampler_sina.py --date 1989-01-01 --db data/fusiontrader.db | CALENDAR_STATE: 1989-01-01 missing（< min 1990-12-19）fail-closed，rc=3（预期） | evidence/A5_missing_before_min.txt | 1798773871 | 587 | 4771785cca0d8dd0a5b23beaaca1934a |
| E6b | .venv/bin/python scripts/live_sampler_sina.py --date 2027-01-04 --db /nonexistent/x.db | 库缺失 CALENDAR_STATE: missing fail-closed，rc=3（预期） | evidence/A5_missing_before_min.txt | 1798773871 | 587 | 4771785cca0d8dd0a5b23beaaca1934a |
| E7 | .venv/bin/python -c 'import json,sqlite3;...'（只读 URI mode=ro&immutable=1 对拍） | 2027 年 243 日 sets equal True；全量 9040 行 FULL sets equal True；SUM(is_open)=9040，rc=0 | evidence/A6_parity_2027.txt | 1798773871 | 396 | 2bfabf05b5c7d38a3c2f9cc64378e0a2 |
| E8 | grep -n "load_trade_calendar" scripts/run_daily_chain.py; grep -n -e expected_trading_day -e load_trade_calendar scripts/freshness_update.py; grep -n "trade_calendar" scripts/monitor_tasks.py scripts/rt_realtime_poll.py; grep -n "TARGET_MAX" scripts/dsde213/refresh_calendar.py | 六链路休市日行为核查（A1–A6 行为实测 + 5 条消费方代码核查，未逐条运行）：除 live_sampler_sina 已修外其余 5 链路无误判、无第三套口径；行 2/3/4/6 已按源码逐行更正（行号、返回类型、函数行为、数据源），行号与实测输出见产物附录 C-1–C-7，rc=0 | evidence/A7_holiday_day_behavior_checklist.md | 1798787662 | 22124 | 45c9996c3ef5152364da47aabc2846a8 |
| R1 | find . -name 'samples_2027-01-01*' ; ls data/dsde116 | 实跑 --once 后无新增样本文件（目录未创建），rc=0 | evidence/R1_no_sample.txt | 1798773871 | 639 | c35996568db68eb69a8fc4b5211f10d8 |
| R2 | .venv/bin/python -c 'import importlib.util,pathlib,sqlite3; m=load(); print(m.trading_calendar_state("2027-01-01", db_path=pathlib.Path("data/fusiontrader.db")))' | 返回 closed；2027-01 区间 is_open=0 行数=0（不依赖 is_open=0 行），rc=0 | evidence/R2_no_is_open0.txt | 1798773871 | 286 | 7d13eac2f96045d6380acc0e87e0f8d8 |
| R3 | .venv/bin/python scripts/live_sampler_sina.py --date 2028-01-01 --db data/fusiontrader.db | beyond → exit 3；1989-01-01 <min → missing exit 3，未误判 closed，rc=3（预期） | evidence/R3_beyond_before_min.txt | 1798773871 | 549 | 7830ef3948bd38cd6c5262e4456d129e |
| R4 | .venv/bin/python scripts/live_sampler_sina.py --date 2027-01-04 --db /nonexistent/x.db | 库缺失/不可读 → missing fail-closed exit 3（保持），rc=3（预期） | evidence/R4_db_unreadable.txt | 1798773871 | 631 | 70916a18eba3ee0e439583744145362b |
| R5 | grep -n weekday scripts/live_sampler_sina.py ; grep -nE 'is_open=0|is_open = 0' scripts/live_sampler_sina.py ; grep -n trade_calendar scripts/live_sampler_sina.py | 无 weekday 引用；is_open=0 仅注释/兼容分支；trade_calendar 单一数据源入口，rc=0 | evidence/R5_grep_implementation.txt | 1798773871 | 1345 | 437830176dfba6a5f7e070c9e6946ad0 |
| R6 | .venv/bin/python -c 'import sqlite3,os; ... immutable=1 快照 ...' | rows=9040 / is_open=0 行 0 / size=9380708352 / mtime 前后一致，零写入成立，rc=0 | evidence/R6_lib_zero_write.txt | 1798773994 | 472 | e3da6daa6385d4bf0505ccea313ef5bc |
| E_tests | .venv/bin/python tests/test_live_sampler_calendar.py | ALL OK（10 用例，离线临时库），rc=0 | evidence/E_tests.txt | 1798773871 | 690 | 5c7647a402e54cc177e67239966c1d0e |
| E_interp | .venv/bin/python -c 'import sys;print(sys.version.split()[0])' | 3.14.10，rc=0 | evidence/00_interpreter.txt | 1798773871 | 39 | c13dd6f32c464e4c6c88ee958bf20a02 |

> rc=3 的 E4/E6/E6b/R3/R4 为**预期 fail-closed 行为**（派单 §三-A 明确要求这些场景 exit 3），非复跑项。

## 五、单测

`tests/test_live_sampler_calendar.py`：`.venv/bin/python tests/test_live_sampler_calendar.py` → `ALL OK`（rc=0，E_tests 行）。
用例：open_in_table / closed_in_coverage_holiday / closed_weekend_in_coverage / closed_is_open_zero_row_compat / beyond_after_max / missing_before_min / missing_db_file / unreadable_db / empty_table_missing / main_date_diagnostic_exit_codes。

## 六、patch 与交付物

- 代码改动 patch：`虚拟团队/流转/DS-DE-300.patch`（`scripts/live_sampler_sina.py` + `tests/test_live_sampler_calendar.py`，173 insertions / 9 deletions，`git apply --check` 在 worktree 基线 `2513f8b1` 上通过）
- 改动文件：`scripts/live_sampler_sina.py`（修）、`tests/test_live_sampler_calendar.py`（增）

## 七、三必答 + 数据口径声明 + 指标来源声明 + 未成交·未执行记录声明

- **数据口径声明**：`trade_calendar` 口径为「只存交易日、日期存在=开市（现行全表 is_open=1）」；本单判定逻辑按方案 A 对齐该口径，未引入第三套复权/开市口径。
- **指标来源声明**：所有数字（9040 行 / 243 个 2027 交易日 / 9380708352 字节 / mtime）均取自 `data/fusiontrader.db` 只读 URI（`mode=ro&immutable=1`）实测与 `data/de030/trade_calendar_hist.json` 对拍，可复算。
- **未成交·未执行记录声明**：本单为判定逻辑修复，无交易动作、无成交记录；休市日不产样本为设计预期（R1 已验），非未成交。

## 八、自查

- **范围**：仅 §二 两个路径，无越权改动。
- **影响面**：休市日从 exit 3 误报 → exit 0 静默；open/beyond/missing 语义不变。
- **R1–R6 全过；判据 1/2/3 自证齐**（库 9040 行、is_open=0 为 0、指纹前后一致）。
