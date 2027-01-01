```yaml
conflict:
  writes_tables: []
  reads_tables: ["trade_calendar"]
  external_source: ""
  workspace_paths: ["scripts/live_sampler_sina.py", "tests/test_live_sampler_calendar.py"]
  parallel_ok: true
```

# 派单：DS-DE-300 · 交易日历休市日判定修复（采样器把覆盖内休市日误判 CALENDAR_MISSING）

> **单号** DS-DE-300｜**索引** #781（系统线任务表；#782 预留给 R11 预取号）｜**派单回合** PM-1806（2027-01-01）
> **派发角色** PM｜**承接角色** 数据工程｜**优先级** P1｜**R11 适用**（代码改动 + 判据判定 → 预取 `DS-QA-386`）
> **施工基线** `master@2513f8b1`（派单时 HEAD）｜**施工 worktree** `.worktrees/DS-DE-300`
> **model_tier**：`standard`
> **来源**：准星顾问规格 `虚拟团队/流转/顾问规格-交易日历休市日判定修复-MUSE.md`（2027-01-01 落盘，用户已批准现在派 de 单）
> **线别**：系统线（de 交付、PM 粗评/结案、qa R11）；**不碰策略线**（尤其不要动 `SL-DEV-069.4` 及其工作区文件）。

## §零 前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 白名单 | `grep -n 'DS-DE-300' 虚拟团队/白名单.md` | 不在白名单 | PM / 2027-01-01 |
| 索引实行 | 系统线表无 `DS-DE-300` 行、无同主题在办单；`DS-DE` 号实至 299 → 取 **300**；系统线表最大行号 780 → 取 **#781** | 未占用 | PM / 2027-01-01 |
| 台账水位 | 台账末回合 `PM-1805` → 本回合 `PM-1806` | — | PM / 2027-01-01 |
| 三源一致性 | 索引 #5099/#5101 与台账 SL-493 一致；系统线 8 张暂缓单按用户指令维持现状，与本单无冲突 | 一致 | PM / 2027-01-01 |
| 事实实测 ①（库） | `.venv/bin/python` 只读 `file:data/fusiontrader.db?mode=ro`：`trade_calendar` 9,040 行、`1990-12-19 ~ 2027-12-31`；2027 年 243 行、首日 `2027-01-04`、末日 `2027-12-31`；`is_open` 全为 1（无一行为 0）；`2027-01-01` 0 行 | 与顾问规格一致（日历已覆盖 2027，不需续期） | PM / 2027-01-01 |
| 事实实测 ②（代码） | `scripts/live_sampler_sina.py:117-136` `trading_calendar_state`：有行 `is_open=1`→open、有行 `is_open=0`→closed、无行且 `today <= max(rows)`→**missing**（→ main L442-445 exit 3）、`> max`→beyond；`L441` 日志写死「is_open=0」 | **根因属实**：表口径是「只存交易日、日期存在=开市」，采样器却要求 is_open=0 行才判休市 → 覆盖内休市日（如 2027-01-01）误判 missing | PM / 2027-01-01 |
| 事实实测 ③（消费侧口径） | `scripts/run_daily_chain.py:12,600-604` 以「日期是否存在于 `trade_calendar`」判交易日；`scripts/monitor_tasks.py:186-206` 已按区间覆盖判 closed（DS-DEV-023 先例）；`scripts/rt_realtime_poll.py:211-228` 查 `is_open=1` | 存在口径不一致，影响面须本单逐项核查（见 A7） | PM / 2027-01-01 |

> **派单人确认**：以上核查全部完成，三源一致，同意派单。
> **派单人/时间**：PM / 2027-01-01

## §一 任务目标（方案 A：修判定逻辑，默认不写生产库）

**根因一行**：不是日历缺数据（已覆盖 2027 全年 243 个交易日），是 `live_sampler_sina.py` 把「只存交易日（存在=开市）」的表口径误读为「必须有 `is_open=0` 行才判休市」，导致覆盖范围内的休市日被误判 `CALENDAR_MISSING` 并 fail-closed exit 3（今晨 2027-01-01 09:30 已实际触发）。

**目标**：
1. 修 `scripts/live_sampler_sina.py::trading_calendar_state`（及 `main()` 对应日志/退出码、文件头口径注释），采用**方案 A**：
   - 日期在 `trade_calendar` **[min,max] 覆盖区间内**且**不在交易日集合内** → 判 `closed`（覆盖内休市日）；`is_open=0` 行若存在也仍判 `closed`（兼容旧口径）；
   - 日期 **> max** → 保持 `beyond`，fail-closed exit 3；库缺失/不可读 → 保持 `missing`，exit 3；**< min** 同样保持 fail-closed（不得判 closed）；
   - `closed` 时记 `NOT_TRADING_DAY` 日志、**exit 0、不产样本**，日志措辞须与现口径一致（不得写成「is_open=0」）。
2. 补单测（`tests/test_live_sampler_calendar.py`），覆盖 open/closed(覆盖内休市日)/beyond/missing/库不可读/`<min`，且每个用例断言明确。
3. 逐个核查仓库内读 `trade_calendar` 的**定时任务/运行链路**（至少：`run_daily_chain`、`freshness_update`、`monitor_tasks`、`dsde213/refresh_calendar.py`(calendar-retry)、`rt_realtime_poll`、`live_sampler_sina`），输出「休市日行为清单」（谁在休市日会怎么做：静默退出 / 告警 / 误报 / 正常），发现其他误判只登记、**不在本单顺手改**（另报 PM 决定是否立单）。
4. **默认不写生产库**：本单 `writes_tables: []`。若执行方主张必须写库（如方案 B），**停手报 PM**，按写库单规矩（表级快照、幂等、只增不改历史行、禁整库复制）另议；本单严禁编造休市日、严禁手改 `is_open`。

**不要做的事**：
- 不采用方案 B（给 `trade_calendar` 补 `is_open=0` 行）—— 会破坏 `run_daily_chain` 等「存在性判定」消费侧；
- 不改 `src/` 下任何文件、不改 `run_daily_chain.py` / `monitor_tasks.py` / `refresh_calendar.py`（本单只登记其行为）；
- 不动 `SL-DEV-069.4` 及其工作区改动、不动系统线暂缓单；
- 不把「补数据」当修复（日历已全，修的是判定逻辑）。

## §二 取件指纹（施工件，实算）与允许改动边界

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `scripts/live_sampler_sina.py` | 22723 | 1796444268 | `fc961db5f37c5f90e2d6539eef1c801f` |

**允许改动（仅此两路径）**：
- `scripts/live_sampler_sina.py`（修改）
- `tests/test_live_sampler_calendar.py`（新增，基线无此文件；新增单测文件）

**只读参考（不得修改）**：`scripts/run_daily_chain.py`、`scripts/monitor_tasks.py`、`scripts/freshness_update.py`、`scripts/rt_realtime_poll.py`、`scripts/dsde213/refresh_calendar.py`、`data/de030/trade_calendar_hist.json`、`data/fusiontrader.db`（只读 URI，不得写）。

**验收复现入口**：为对任意日期跑出「实跑输出 + rc」（A1/A2/A3/A4），若默认 `today = datetime.now()` 无法指定日期，允许新增只读诊断/验收入口（如 `--date YYYY-MM-DD` 或等价参数），**默认行为不变**（不带参数仍取本机当前日期）；不得因此改变计划任务调度行为。

## §二-B 备份范围（写库/快照单必填；非写库单填「不适用」）

**不适用**：本单默认零写库（`writes_tables: []`），只改脚本与单测。证据须含生产库只读前后校验（大小/MD5 或 `stat`）以自证零写入。

## §三 验收门槛

### §三-A 正向门槛（必填）
- [ ] **A1** 覆盖内休市日 `2027-01-01` 判定 `closed`、实跑 **exit 0**、`NOT_TRADING_DAY` 日志在场、**不产样本**（命令 + 输出 + rc；今日即 2027-01-01，可直接实跑 `--once`）。
- [ ] **A2** 覆盖内交易日 `2027-01-04` 判定 `open`（`trading_calendar_state` 返回 `open`；用 `--date` 等验收入口实跑或单测断言附真实输出 + rc）。
- [ ] **A3** 覆盖外日期 `2028-01-01` 仍 fail-closed **exit 3**（`CALENDAR_BEYOND` 日志）。
- [ ] **A4** 周末日（如 `2027-01-02` 周六、`2027-01-03` 周日，均落在覆盖内且无行）判定 `closed`（覆盖内休市日，exit 0）。
- [ ] **A5** 库缺失/不可读（指向不存在的 db 路径或不可读副本）仍 **exit 3**（`CALENDAR_MISSING`）；`< min`（如 `1989-01-01`）同样 fail-closed。
- [ ] **A6** 2027 全年 243 个交易日、首尾 `2027-01-04` / `2027-12-31`，与源 JSON `data/de030/trade_calendar_hist.json` 对拍一致（给出对拍命令与真实输出）。
- [ ] **A7** 逐个核查读 `trade_calendar` 的运行链路（至少 6 个：`run_daily_chain`、`freshness_update`、`monitor_tasks`、`dsde213/refresh_calendar.py`、`rt_realtime_poll`、`live_sampler_sina`）→ 交付「休市日行为清单」表（脚本/读取 SQL/休市日结果/是否误判/建议），其他误判只登记不改。
- [ ] **A8** 交付件齐：首行 `# 交付：DS-DE-300 · <任务名>`、三必答齐全、`## Evidence Matrix` 含 `解释器` 行（`.venv/bin/python -c 'import sys;print(sys.version.split()[0])'` → `3.14.10`）且 E 项产物路径/size/MD5 可复算；每条证据含实际命令输出 + rc（`rc=0` 才算过，rc≠0 须说明并复跑）；交付前跑 `.venv/bin/python scripts/evidence_precheck.py --outbox-dir 虚拟团队/流转/_queue/outbox/DS-DE-300.1 --tid DS-DE-300 --role de` rc=0 再 seal。

### §三-B 反例门槛（必填，不得少于 3 条）

| # | 反例输入（怎么造） | 期望行为（必须拒绝/告警/不落盘） |
|---|---|---|
| R1 | 休市日（2027-01-01）实跑 `--once` 后检查 `data/dsde116/samples_2027-01-01_*.jsonl` 与 selftest 产物 | **不得产任何样本文件/行**（目录无新增；不能把休市日样本落盘） |
| R2 | 覆盖内休市日构造：调用 `trading_calendar_state('2027-01-01')` / 周末日 | 返回 `closed`，**不得返回 open、不得返回 missing**（且不得依赖 `is_open=0` 行存在） |
| R3 | 覆盖外日期 `2028-01-01`（> max）与 `< min` 日期 | 分别返回 `beyond` / fail-closed 且 `main` 实跑 **exit 3**；**不得**静默 exit 0 当 `closed` |
| R4 | 生产库不可读/缺失（复制 db 到临时路径后 `chmod 000` 或删除该副本，指给采样器） | 仍 fail-closed **exit 3**（`CALENDAR_MISSING`），不得静默当 closed、不得写任何文件 |
| R5 | 判定实现核查：grep `weekday`/`is_open=0` 之类硬编码或两套数据源 | 不得用 `weekday<5` 替代查库（调休会误判）；只读 `trade_calendar` 一处数据源 |
| R6 | 写库零污染：跑全部验收前后 `data/fusiontrader.db` 与 `trade_calendar` 行数/MD5 | 生产库无任何写入（`writes_tables: []`）；`trade_calendar` 行数仍 9,040、`is_open=0` 行数仍 0 |

**判定**：正向 8 条 + 反例 6 条全过才算交付；任一未验 = 交付不完整，PM 不予入库。

## §四 结论分档

同既有口径：PASS / PASS_WITH_CAVEAT / FAIL。CAVEAT 须逐条列明且非阻塞；证据与数字不符、rc≠0 无说明按 FAIL 打回。

## §五 执行约束

- 🐍 **Python 解释器硬约束**：一切 Python 调用必须写 `.venv/bin/python`，禁裸 `python3` / `python`；禁升系统 Python。Evidence Matrix 须含 `解释器` 行（`.venv/bin/python -c 'import sys;print(sys.version.split()[0])'` → `3.14.10`）。
- 只准只读访问生产库：`file:data/fusiontrader.db?mode=ro`（禁写、禁 `cp` 整库；只读探针如需副本放 `/tmp` 并结案前删除）。
- 证据文件须含实际运行输出（命令 + 真实 stdout/stderr + rc）；rc≠0 的证据无效（须说明并复跑）。
- 禁 `git add .` / `git add -A`；交付走 worktree `.worktrees/DS-DE-300`（先跑 `.venv/bin/python scripts/worktree_policy.py plan --tid DS-DE-300`）；交付件 + patch 导出到 PM 主仓 `虚拟团队/流转/`（见 §六）。
- 不得顺手修 A7 清单里发现的其它消费侧代码（只登记，另报 PM）。
- 不碰策略线票/卡/文件（尤其 `SL-DEV-069.4`、`src/factors/`、`web/`）。

## §六 交付物与取证

- 交付件：`虚拟团队/流转/交付-DS-DE-300-交易日历休市日判定修复-数据工程.md`（首行 `# 交付：DS-DE-300 · 交易日历休市日判定修复`）；三必答（范围/影响面/未覆盖声明）；Evidence Matrix（E1–E8 对应 A1–A8 + R1–R6 反例证据 + 解释器行）。
- patch：`虚拟团队/流转/DS-DE-300.patch`（仅 `scripts/live_sampler_sina.py` + `tests/test_live_sampler_calendar.py`；`git diff --stat` 附件）。
- 证据目录：`data/dsde300/`（命令输出、库只读校验、A6 对拍、A7 清单），非零字节。
- 回执：`orchestrator/v1/sessions/de/DONE_DS-DE-300.md`（front-matter `stage: dev` 按票面实值，禁写 done）。
- 票/outbox：`虚拟团队/流转/_queue/outbox/DS-DE-300.1/`（交付件 + patch + 证据副本 + DONE），交付前自跑 `evidence_precheck.py` rc=0 再 `seal`，**不得手写 DONE 预写**（防 monitor 抢跑）。
- 台账回合：数据工程在 `虚拟团队/05-台账.md` 文末追加自己回合（按取号规则，不占 PM 号）。

## §七 零越权边界

- 仅改 §二 列明的两个路径；其它文件只读。
- 不写生产库、不改 `trade_calendar`、不造休市行。
- 不改 `src/`、`config/`、`scripts/run_daily_chain.py`、`scripts/monitor_tasks.py`、`scripts/freshness_update.py`、`scripts/dsde213/refresh_calendar.py`。
- 不动策略线任何文件/票/卡/工作区（`SL-DEV-069.4` 正在 dev 返工，禁碰）。
- 遇越界/事实矛盾/需要写库 → 停手报 PM。

## §八 后续流程

派单（PM）→ 执行（de 交付）→ 受理检查（PM）→ 粗评（PM，亲跑）→ 独立复核（qa R11，预取 `DS-QA-386`，索引 #782）→ 复核结果审核（PM）→ 结案评审（PM）→ 结案/提交（PM 点名 add + `safe_commit.sh --push`）。五步不跳。

## §九 依据

- 顾问规格：`虚拟团队/流转/顾问规格-交易日历休市日判定修复-MUSE.md`（2027-01-01）
- 历史先例：`DS-DE-213`（交易日历续期/`scripts/dsde213/refresh_calendar.py`）、`DS-DE-211`（sina 采样器）
- 代码事实：`scripts/live_sampler_sina.py:117-136,439-445`；`scripts/monitor_tasks.py:186-206`（DS-DEV-023 正确口径参照）；`scripts/run_daily_chain.py:12,600-604`
- 纲领：`纲领/01-状态与流程定义.md` §三；`纲领/05-公共条款.md` §四（R11 适用范围：有代码改动 → 必派）、§十；`scripts/dispatch_template.md`

## §十 Git 结案提交锁定（派单时预填，结案人不再改）

### ① 归属线
| 项 | 内容 |
|---|---|
| 线别 | ☑ 协调线（结案人=PM） |
| 判定依据 | 单号前缀 `DS-`（系统线），交付物为系统线采样脚本 + 单测，不触策略线 gate |

### ② 预取编号
| 项 | 内容 |
|---|---|
| 本线当前最大号 | PM-1806（本回合） |
| 预取结案编号 | PM-1807（如结案时号段已漂移，按当时最大 +1 重算并说明） |
| 锁定时点 | 2027-01-01 |

### ③ 结案判据
- [ ] 判据 1：A1–A8 全过且证据含真实命令输出 + rc（对应 §三-A）
- [ ] 判据 2：R1–R6 反例全过（对应 §三-B）
- [ ] 判据 3：生产库零写入自证（`trade_calendar` 9,040 行 / `is_open=0` 为 0 / 库指纹前后一致）
- [ ] 独立复核（R11 DS-QA-386）结论 PASS / PASS_WITH_CAVEAT　状态：☐ 通过 / ☐ 不适用
- **结案判定**：☐ 全部通过 → 结案放行提交　☐ 未通过 → 不结案，退回/返工

### ④ 交付物文件边界（结案 commit 时只 add 这些）
| # | 文件/路径 | 性质（新增/修改/删除） | 归属确认 |
|---|---|---|---|
| 1 | `scripts/live_sampler_sina.py` | 修改 | ☐ 属本单 |
| 2 | `tests/test_live_sampler_calendar.py` | 新增 | ☐ 属本单 |
| 3 | `虚拟团队/流转/交付-DS-DE-300-交易日历休市日判定修复-数据工程.md` | 新增 | ☐ 属本单 |
| 4 | `虚拟团队/流转/DS-DE-300.patch` | 新增 | ☐ 属本单 |
| 5 | `虚拟团队/流转/派单-DS-DE-300-交易日历休市日判定修复-数据工程.md` | 新增 | ☐ 属本单 |
| 6 | 索引/流水/台账 + 关联复核报告与证据（结案批随附） | 修改/新增 | ☐ 属本单 |

> **边界声明**：结案提交仅覆盖上表文件；工作区其他未结案改动（含策略线 069/155、系统线暂缓单）一律不纳入本次 commit。

---

*PM 派单 · 2027-01-01 · DS-DE-300*

---

## §十六 返工指令（PM-1807 · 2027-01-01 · 粗评 FAIL 打回，仅更正证据）

**粗评结论**：FAIL（`虚拟团队/流转/粗评-DS-DE-300-交易日历休市日判定修复-PM.md`）。代码实现经 PM 在 clean `2513f8b1` 上 apply patch 亲跑 **全部通过**（A1–A6、R1–R6、单测 10 例）；**唯一不通过项 = 派单 §三-A A7「消费侧休市行为清单」有 3 行与源码不符**：

| 行 | 交付件/A7 原写法（错） | 源码实况（以 `scripts/` 齐头核为准） | 必须改成 |
|---|---|---|---|
| 行 4 `monitor_tasks.py` | 「缺行且 date<=max→missing（仅 `--date` 覆盖时告警）」「计划任务不带 `--date` → 不进该分支」 | `scripts/monitor_tasks.py:185-212` `_trading_calendar_state`：覆盖内无行 → **`closed`**（docstring 与 L209 `return 'closed' if lo<=d<=hi else 'unknown'`）；且 L700 在采样心跳检查中**每次运行都调用**（非仅 `--date`） | 按实测写：覆盖内无行→closed；L700 常驻调用；休市日 is_td=False→不报断链（结果正确） |
| 行 5 `rt_realtime_poll.py` | 「不读 `trade_calendar`（0 引用）」 | `scripts/rt_realtime_poll.py:211-228` 实际 `SELECT is_open FROM trade_calendar WHERE trade_date=?`；无行或 !=1 → `log.warning("[DS-DE-228] … skip_non_trading_day，本轮 0 写入")` 返回 `written=0` | 按实测写：**有引用**，休市日 skip_non_trading_day / 0 写入 |
| 行 6 `dsde213/refresh_calendar.py` | 闸门「count>=4 且覆盖到当年 12-31」 | `scripts/dsde213/refresh_calendar.py:45-50,153-156`：`TARGET_MAX="2027-12-31"`、`TARGET_YEAR="2027"`、`TARGET_COUNT_RANGE=(240,250)` + 结构/空档/跨年校验 | 按实测写三常量 + 校验项 |

**返工范围（最小）**：仅更正 A7 证据文件（`evidence/A7_holiday_day_behavior_checklist.md`）与交付件 E8/§三 对应文字，附源码行号与实测输出（命令 + 输出 + rc）；**代码实现无需改动**（如仍改代码，须重新证明无回归）。
**要求**：返工交付（outbox `DS-DE-300.2`，新 ticket `DS-DE-300.2`、attempt=2、P0）须更新 Evidence Matrix 对应行 size/MD5，仍按 §五/§六 全部例规（解释器行、三必答、seal 前 `evidence_precheck` rc=0、禁预写 DONE）。
**边界不变**：writes_tables=[] 零写库；仅 `scripts/live_sampler_sina.py` + `tests/test_live_sampler_calendar.py` 两路径；不碰策略线。

*PM 返工指令 · PM-1807 · 2027-01-01*

---

## §十七 返工指令（PM-1809 · 2027-01-01 · R11 DS-QA-386 结论 FAIL 打回，仅更正 A7 证据）

**R11 结论**：FAIL（复核报告 `虚拟团队/流转/复核报告-DS-QA-386-R11独立复核-DS-DE-300-交易日历休市日判定修复-测试质量.md`，15,550 B / MD5 `cf17d7f41901245946f6b68b88299426`）。代码实现（方案 A 判定逻辑）、A1–A6、R1–R6、单测 10 例、A7 行 1/4/5、生产库零写入均经 QA 独立复跑/复核 **PASS**；**唯一不通过项 = C6**：`evidence/A7_holiday_day_behavior_checklist.md` **行 2、行 3 仍与源码多处不符**（行号、返回类型、函数行为、数据源），行 4 与行 6 有描述不精确/行号范围偏窄。§十六 已要求「逐行读源码核 A7 行 2–6 描述与行号」，行 2/3 属未闭合同类事实错。

| 行 | A7 `.2` 原写法（错/不精确） | 源码实况（QA E5 实测，PM 复核以源码为准） | 必须改成 |
|---|---|---|---|
| 行 2 `run_daily_chain.py` | 「L64-70 `load_trade_calendar`→`set(查询结果)`；L602 `if today not in ts: sleep`；L13 读 `data/de030/trade_calendar_hist.json`」；休市日「sleep 轮询」 | `load_trade_calendar` 在 **L64-73**、返回 **`list[str]`**（`return [r[0] for r in rows]`，无 `set(`）；`if today not in cal:` 在 **L603**，命中打印「不在 trade_calendar（非交易日），静默退出」并 **`return 0`**（无 sleep 轮询）；全文件**无** `trade_calendar_hist`/`de030` 引用，数据源 `cfg["runtime"]["trade_calendar_db"]`；L12-13 为 docstring | 按实测逐项改写：L64-73 `list[str]`、L600 调用、L603 打印+`return 0` 静默退出、数据源主库 `trade_calendar`、无 JSON 读取 |
| 行 3 `freshness_update.py` | 「L46-59 周一兜底 `d-3`；L116 `if not _in_session(now): return`；L151 前置 30 分钟检查；无交易日集合判定」；「不参与休市日判定；窗口外直接 return」 | **L46-59 是 `JUSTIFIED_EXCEPTIONS_FILE`/`PHASE1_TABLES`/`TABLE_THRESHOLDS` 等常量**（无周一兜底/d-3）；全文件**无** `_in_session`（在 `monitor_tasks.py:180`）/`weekday`/`monday`/`d-3`；**L116 是 `min_value` 函数体**；**无** 30 分钟前置检查（`30` 仅 sqlite timeout=30/retry_backoff=300）；**确有交易日集合判定**：L182 `cal = load_trade_calendar(cfg)`、L186 `expected_trading_day(local_now()[:10], cal)`，并把 `cal` 传入 `read_table_freshness`（L150-153, L189） | 按实测逐项改写：L33-39 引入 `load_trade_calendar`/`expected_trading_day`；L182/L186 确有交易日判定；删掉不存在的周一兜底/_in_session/30 分钟前置 |
| 行 4 `monitor_tasks.py` | 「…info 心跳照常上报（`calendar=closed`）」 | `is_td=False` 跳过 critical 分支一致；但 **L721-726 的 info 结果 payload 不含 `calendar` 字段**（`calendar` 仅出现在 L708-709 critical 结果字典） | 删去括号内 `（calendar=closed）` 或改写为「info 心跳照常上报（payload 不含 calendar 字段）」 |
| 行 6 `dsde213/refresh_calendar.py` | 「L138-149 否决/完整判据」 | gate 判据实际覆盖 **L138-155**（`complete` 在 L147-149，`reasons` 追加在 L150-155） | 行号改为 `L138-155` |

**返工范围（最小）**：仅更正 `evidence/A7_holiday_day_behavior_checklist.md` 及交付件 §三/E8 对应文字（更新 E8 行 size/MD5），逐行附源码行号与实测命令输出（`grep -n`/`nl -ba sed`）；**代码实现无需改动**（patch MD5 `ac053876932a3bd0f8d4e60d41d96253` 不变，若仍改代码须重新证明无回归）。
**要求**：返工交付 `outbox/DS-DE-300.4`（现行票 `DS-DE-300.4`、attempt=4、P0；`.3` 因 drift hold 被自动作废）按 §五/§六全部例规（解释器行、三必答、seal 前 `evidence_precheck` rc=0、禁预写 DONE；交付件 MD5 更新）。**边界不变**：writes_tables=[] 零写库；仅 `scripts/live_sampler_sina.py` + `tests/test_live_sampler_calendar.py` 两路径；不碰策略线。

*PM 返工指令 · PM-1809 · 2027-01-01*
