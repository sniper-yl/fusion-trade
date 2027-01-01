```yaml
conflict:
  writes_tables: []
  reads_tables: ["trade_calendar"]
  external_source: ""
  workspace_paths: ["虚拟团队/流转/_queue/outbox/DS-DE-300.2", ".worktrees/DS-DE-300-R11", "虚拟团队/流转/"]
  parallel_ok: true
```

# 派单：DS-QA-386 · R11 独立复核 DS-DE-300（#781）交易日历休市日判定修复 · 测试质量

> **单号** DS-QA-386｜**索引** #782｜**派单回合** PM-1808（2027-01-01）
> **承接角色**：测试质量（R11 独立复核，只读）｜**优先级** P1｜**model_tier**：`standard`
> **被复核单**：DS-DE-300（#781，系统线）· 返工 `.2` 交付（outbox `DS-DE-300.2`；PM 受理+粗评 PASS PM-1808，`粗评-DS-DE-300-交易日历休市日判定修复-PM.md`；原 `.1` A7 三行与源码不符已打回更正，原 FAIL 记录保留）
> **来源**：派单 `派单-DS-DE-300-交易日历休市日判定修复-数据工程.md` §三 A1–A8 / R1–R6 + §十六 返工指令；顾问规格 `顾问规格-交易日历休市日判定修复-MUSE.md`
> **复核基线**：`master@40fb0a11` + patch `DS-DE-300.patch`；独立 worktree `.worktrees/DS-DE-300-R11`（已应用 patch）

## §零 前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 被复核单状态 | 索引 #781 + board | 受理通过 + 粗评 PASS（PM-1808）→ r11 派发 → test（等 QA 报告） | PM 2027-01-01 |
| 独立 worktree | `git -C .worktrees/DS-DE-300-R11 status --short` | patch 已应用（`scripts/live_sampler_sina.py` M、新增 `tests/test_live_sampler_calendar.py`） | PM 2027-01-01 |
| 解释器 | `.venv/bin/python -c 'import sys;print(sys.version.split()[0])'` | 3.14.10 | PM 2027-01-01 |

## §一 复核范围

对 outbox `DS-DE-300.2`（交付件/patch/evidence 19 件）与 worktree `.worktrees/DS-DE-300-R11`（基线 `40fb0a11` + patch）**独立重跑**，不采信开发/PM 自述。

**必核判据（对照派单 A1–A8 / R1–R6 / §十六）**：

| 编号 | 判据 | 复核要求 |
|---|---|---|
| C1 | 取件指纹与改动面 | patch 逐件实算 MD5；仅 `scripts/live_sampler_sina.py`（改）+ `tests/test_live_sampler_calendar.py`（新增）2 文件；patch 对 clean `2513f8b1`/`40fb0a11` `git apply --check` rc=0；禁改清单（`src/`、`config/`、`scripts/run_daily_chain.py`、`monitor_tasks.py`、`freshness_update.py`、`dsde213/refresh_calendar.py`、`rt_realtime_poll.py`、策略线文件）零改动 |
| C2 | 方案 A 判定逻辑（复读 `trading_calendar_state`） | 覆盖内 `is_open=1`→open；表内 `is_open=0`→closed；**覆盖内无行（休市日/周末）→closed**；`> max`→beyond；`< min`/库缺失/不可读/空表→missing；未引入 `weekday` 判定或第三套口径 |
| C3 | A1 覆盖内休市日实跑 | `--once`（2027-01-01）→ `NOT_TRADING_DAY`、rc=0、不产样本（独立复跑 + 查无 `samples_2027-01-01*`） |
| C4 | A2–A5 判定与退出码 | `--date 2027-01-04`→open rc=0；`2028-01-01`→beyond rc=3；`2027-01-02/03`→closed rc=0；`1989-01-01`/库不存在→missing rc=3；不可读库→missing rc=3 |
| C5 | A6 对拍 | 只读 URI 复算 2027 年 243 交易日、首尾 `2027-01-04`/`2027-12-31`、全量 9,040 与 `data/de030/trade_calendar_hist.json` 一致 |
| C6 | A7 消费侧清单更正复核（**返工重点**） | 逐行读源码核 A7 行 2–6 描述与行号：`run_daily_chain.py` 存在性判定；`freshness_update.py`；`monitor_tasks.py:185-212` 覆盖内无行→`closed` 且 L700 每轮调用；`rt_realtime_poll.py:217-218,222-231` 读 `is_open`、休市 `skip_non_trading_day`/0 写入；`refresh_calendar.py:46,48,138-155` `TARGET_MAX=2027-12-31`、`(240,250)` + 结构/空档/跨年校验。另核 A7 已如实声明「2–6 行为代码核查未逐条运行」 |
| C7 | 单测与边界 | `tests/test_live_sampler_calendar.py` 独立重跑（10 例 ALL OK rc=0）；核断言是否覆盖 open/closed(覆盖内休市)/closed(周末)/is_open=0 兼容/beyond/`<min`/库缺失/不可读/空表/main 退出码；R1–R6 逐条独立复核 |
| C8 | 零写库与生产库未变 | 只读 URI immutable=1 复核 `trade_calendar` 9,040 行 / `is_open=0` 行 0 / `db_size=9380708352` / mtime 未变；全流程无写库语句 |
| C9 | 形式件与证据 | 交付件 `## Evidence Matrix`（含 `解释器` 行 3.14.10）与 outbox 19 件逐项 MD5 复算；E8/A7 新 MD5 `eb8d1696…`（9,995 B）；三必答在位；`evidence_precheck` rc=0 记录核对 |
| C10 | 独立性与结论 | 报告首屏「产出会话：测试/质量」+ 复核对象 + 对应复核单；mtime 晚于本派单；结论 PASS / PASS_WITH_CAVEAT / FAIL 可识别；无阻断则 PASS/PASS_WITH_CAVEAT |

**反例门槛（逐条独立复核）**：R1 休市日不产样本；R2 覆盖内休市日返回 closed 且不依赖 `is_open=0` 行；R3 覆盖外/`<min` 不得静默当 closed（exit 3）；R4 库缺失/不可读仍 exit 3；R5 无 `weekday<5` 替代查库、单数据源；R6 生产库零写入。

## §二 取件指纹（G-4，实算）

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `虚拟团队/流转/交付-DS-DE-300-交易日历休市日判定修复-数据工程.md` | 10685 | 1798783281 | `d519762856a70b8c87cc8ea9517f8257` |
| `.worktrees/DS-DE-300-R11/scripts/live_sampler_sina.py` | 25164 | 1798784505 | `693f8bfecfe6dc210c54f8a02f513fd6` |
| `.worktrees/DS-DE-300-R11/tests/test_live_sampler_calendar.py` | 5112 | 1798784505 | `db69ae050a17e161dd9fc4f185e8e3b0` |
| `虚拟团队/流转/DS-DE-300.patch` | 12167 | 1798773566 | `ac053876932a3bd0f8d4e60d41d96253` |
| `虚拟团队/流转/_queue/outbox/DS-DE-300.2/evidence/A7_holiday_day_behavior_checklist.md` | 9995 | 1798783256 | `eb8d1696b8ecf15659f636681ee99103` |

## §三 交付与结论口径

- 复核报告：`虚拟团队/流转/复核报告-DS-QA-386-R11独立复核-DS-DE-300-交易日历休市日判定修复-测试质量.md`（首行 `# 复核报告：DS-QA-386`；`## Evidence Matrix` 七列；三必答；结论段可识别 PASS/FAIL/BLOCK）。
- 结论必须含：C1–C10 逐条结果、R1–R6 逐条结果、独立复跑证据（E 项：命令 + 真实输出 + rc）、独立性声明；R11 遗留项（如有）逐条列明非阻塞/阻塞。纯只读：不写生产库、不改现役源码/工作区；结论按 `纲领/05 §四` 真实性硬规则。

## §四 结论分档

PASS / PASS_WITH_CAVEAT / FAIL；FAIL 触发 01 §三 R11 FAIL 回边（打回执行中，退回原交付方）。

## §五 执行约束

- 一切 Python 写 `.venv/bin/python`；只读访问 `data/fusiontrader.db`（`mode=ro` / `immutable=1`）。
- 证据文件含实际命令输出 + rc；禁只写结论；`seal` 前自跑 `scripts/evidence_precheck.py --outbox-dir 虚拟团队/流转/_queue/outbox/DS-QA-386.1 --tid DS-QA-386 --role qa` rc=0；DONE 落 `orchestrator/v1/sessions/qa/DONE_DS-QA-386.md`（`stage: check` 按票面实值，禁写 done）；禁预写 DONE。
- 不改策略线任何票/卡/文件。

## §六 零越权边界

- 只读复核；不改被复核代码/交付件/证据；不写生产库；不动系统线 8 张暂缓单、不动策略线。

## §七 后续流程

独立复核 → 报告到账 → PM 复核结果审核（索引 `待复核→复核通过`）→ 结案评审 → 结案/提交（PM 点名 add + `safe_commit.sh --push`）。

## §八 依据

- 派单 `派单-DS-DE-300-交易日历休市日判定修复-数据工程.md`（A1–A8 / R1–R6 / §十六）
- 粗评 `粗评-DS-DE-300-交易日历休市日判定修复-PM.md`（§D FAIL 保留 + §F 返工复评 PASS）
- 纲领 `01-状态与流程定义.md` §三；`05-公共条款.md` §四（R11）

*PM 派单 · 2027-01-01 · DS-QA-386*
