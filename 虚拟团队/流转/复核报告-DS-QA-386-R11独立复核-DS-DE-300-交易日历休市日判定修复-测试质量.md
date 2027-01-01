# 复核报告：DS-QA-386 · R11 独立复核 DS-DE-300（#781）交易日历休市日判定修复 · 测试质量

> **单号** DS-QA-386（#782，系统线）｜**被复核** DS-DE-300（#781，attempt 2，返工 `.2`）｜**基线** `master@40fb0a11` + patch `DS-DE-300.patch`｜**复核 worktree** `.worktrees/DS-DE-300-R11`
> **产出会话**：测试/质量（R11 独立复核，只读）｜**复核对象**：outbox `DS-DE-300.2` + worktree `.worktrees/DS-DE-300-R11`｜**对应复核单**：DS-QA-386（派单 `派单-DS-QA-386-R11独立复核-DS-DE-300-交易日历休市日判定修复-测试质量.md`）
> **本回合**：首次独立复核｜claim attempt 1｜证据目录 `虚拟团队/流转/_queue/outbox/DS-QA-386.1/evidence/`

## §一 复核结论

**结论：FAIL**

> 结论摘要：代码实现（方案 A 判定逻辑）与 A1–A6、R1–R6、单测 10 例、A7 行 4/5 更正、生产库零写入均经本会话独立复跑/复核通过；但 **C6（返工重点：A7 消费侧清单逐行读源码核对）不通过**——`evidence/A7_holiday_day_behavior_checklist.md` 行 2（`run_daily_chain.py`）与行 3（`freshness_update.py`）的描述与源码仍有多处不符（行号、函数行为、数据来源均与实物对不上），行 6 判据行号范围（写 L138-149，实际 gate 至 L155）、行 4 info 心跳 `calendar=closed` 字段描述亦有不精确处。返工指令 §十六 要求「逐行读源码核 A7 行 2–6 描述与行号」，行 2/3 属未闭合的同类事实错误（A7 证据与源码不符），按 `纲领/05` §四 真实性硬规则判 FAIL，退回执行中（数据工程）。

- **数据口径声明**：R11 只读复核，未改任何数据口径；`trade_calendar` 仅在只读 URI（`mode=ro&immutable=1`）下核验，未写生产库、未改被复核代码/交付件/证据。
- **指标来源声明**：本报告全部数字（patch/交付件/证据指纹、9,040 行、2027 年 243 交易日、db_size 9,380,708,352、单测 10 例、退出码）均为本会话独立实跑或只读复算，产物见 `evidence/`。
- **未成交·未执行记录声明**：本单无交易动作、无成交记录；R11 不产交付代码、不改现役源码与工作区；除本报告与 outbox 证据外未执行其他写操作。

## §二 取件指纹（G-4，实算）

| 件 | size(B) | mtime | MD5 | 结论 |
|---|---|---|---|---|
| `虚拟团队/流转/交付-DS-DE-300-交易日历休市日判定修复-数据工程.md` | 10685 | 1798783281 | `d519762856a70b8c87cc8ea9517f8257` | 一致 |
| `.worktrees/DS-DE-300-R11/scripts/live_sampler_sina.py` | 25164 | 1798784505 | `693f8bfecfe6dc210c54f8a02f513fd6` | 一致 |
| `.worktrees/DS-DE-300-R11/tests/test_live_sampler_calendar.py` | 5112 | 1798784505 | `db69ae050a17e161dd9fc4f185e8e3b0` | 一致 |
| `虚拟团队/流转/DS-DE-300.patch` | 12167 | 1798773566 | `ac053876932a3bd0f8d4e60d41d96253` | 一致 |
| `虚拟团队/流转/_queue/outbox/DS-DE-300.2/evidence/A7_holiday_day_behavior_checklist.md` | 9995 | 1798783256 | `eb8d1696b8ecf15659f636681ee99103` | 一致 |

- outbox `DS-DE-300.2` 共 19 件（含 `.accepted_manifest.json`、`DONE_DS-DE-300.md`、交付件、patch、15 件 evidence），逐件 MD5/size/mtime 实算与 `accepted_manifest.json` 及交付件 Evidence Matrix 一致（E6）。
- patch 与 outbox `patch-DS-DE-300-code.patch` `cmp` 一致；worktree 反打 `apply --check -R` rc=0；基线 `40fb0a11` 干净 worktree 正打 `apply --check` rc=0。

## §三 C1–C10 逐项复核

| 编号 | 复核结果 | 独立结论与证据 |
|---|---|---|
| C1 | PASS | patch 仅 `scripts/live_sampler_sina.py`（改）+ `tests/test_live_sampler_calendar.py`（新增）2 路径；指纹逐件一致；反打/干净正打 `apply --check` rc=0；禁改清单（`src/`、`config/`、`run_daily_chain.py`、`monitor_tasks.py`、`freshness_update.py`、`refresh_calendar.py`、`rt_realtime_poll.py`、策略线）本 patch/worktree 零改动（E1） |
| C2 | PASS | 复读 `trading_calendar_state`：覆盖内 `is_open=1`→open；表内 `is_open=0`→closed；覆盖内无行（休市日/周末）→closed；`>max`→beyond；`<min`/库缺失/不可读/空表→missing；无 `weekday` 判定、无第三套口径（E2） |
| C3 | PASS | 独立复跑 `--once --db data/fusiontrader.db` → `NOT_TRADING_DAY`、rc=0、无 `samples_2027-01-01*`、`data/dsde116` 未创建（E3） |
| C4 | PASS | 独立复跑：`2027-01-04`→open rc=0；`2028-01-01`→beyond rc=3；`2027-01-02/03`→closed rc=0；`1989-01-01`→missing rc=3；库不存在/不可读/空表→missing rc=3（E3） |
| C5 | PASS | 只读 URI immutable=1 复算：2027 年 243 日、首 `2027-01-04` 尾 `2027-12-31`、全量 9,040 行与 `data/de030/trade_calendar_hist.json` 集合相等（E4） |
| **C6** | **FAIL** | **A7 行 2/3 与源码不符（返工重点未闭合）；行 4/5 与改正后描述一致，行 6 判据行号范围偏窄；详见 §四** |
| C7 | PASS | `tests/test_live_sampler_calendar.py` 重跑 `ALL OK` rc=0（10 例）；断言覆盖 open / closed(覆盖内休市) / closed(周末) / is_open=0 兼容 / beyond / `<min` / 库缺失 / 不可读 / 空表 / main 退出码（E2）；R1–R6 见 §五 |
| C8 | PASS | `trade_calendar` 9,040 行、`is_open=0` 行 0、`min=1990-12-19`、`max=2027-12-31`、`db_size=9380708352`、`mtime=1798725917.9825919` 未变；全流程只用只读连接，无写库语句（E4） |
| C9 | PASS | 交付件 `## Evidence Matrix` 七列在位、`解释器` 行版本 3.14.10（`interpreter_version_check.py` PASS rc=0）、三必答三字段齐；E8/A7 新 MD5 `eb8d1696…`（9,995 B）与实物一致；`evidence_precheck --role de` rc=0（2 提示为 E4/E6 rc=3 预期）；outbox 19 件逐件复算一致（E6） |
| C10 | PASS | 报告首屏含「产出会话：测试/质量」+ 复核对象 + 对应复核单；本报告 mtime 晚于派单 mtime（派单 1798784531，本报告创建于其本会话之后）；结论 FAIL 可识别 |

## §四 C6 返工重点核对（A7 逐行读源码 vs 实物）

被复核文件：`虚拟团队/流转/_queue/outbox/DS-DE-300.2/evidence/A7_holiday_day_behavior_checklist.md`（MD5 `eb8d1696b8ecf15659f636681ee99103`，9,995 B）。本会话在 HEAD `40fb0a11` 上逐文件 `grep -n` / `nl -ba sed` 实测（E5）：

| A7 行 | A7 .2 写法 | 源码实况（实测算） | 判定 |
|---|---|---|---|
| 行 1 `live_sampler_sina.py` | L122-156 覆盖内缺失→closed；main L482-486 NOT_TRADING_DAY exit 0 | 与 worktree 源码一致（`trading_calendar_state` L122-156；main closed 分支 L482-486，注意实际 `state == "closed"` 判断在 L483-486 附近，结论一致） | PASS |
| **行 2 `run_daily_chain.py`** | 「L64-70 `load_trade_calendar`→`set(查询结果)`；L602 `if today not in ts: sleep`；L13 读 `data/de030/trade_calendar_hist.json`」；休市日「sleep 轮询」 | 实际：`load_trade_calendar` 定义在 **L64-73**，返回 **`list[str]`**（`return [r[0] for r in rows]`，无 `set(`）；`if today not in cal:` 在 **L603**，命中则打印并 **`return 0` 静默退出**（非 L602、非 sleep 轮询）；`scripts/run_daily_chain.py` **全文件无** `trade_calendar_hist`/`de030` 引用（数据源为 `cfg["runtime"]["trade_calendar_db"]`）；**L13 是 docstring**（「非交易日 → 静默退出」），不读 JSON | **FAIL** |
| **行 3 `freshness_update.py`** | 「L46-59 周一兜底用 `d-3`（跳周末）；L116 `if not _in_session(now): return`；L151 前置 30 分钟检查；无交易日集合判定」；「不参与休市日判定；窗口外直接 return」 | 实际：**L46-59 是 `JUSTIFIED_EXCEPTIONS_FILE`/`PHASE1_TABLES`/`TABLE_THRESHOLDS` 等常量**，无周一兜底/d-3；全文件**无** `_in_session`/`weekday`/`monday`/`d-3`（`_in_session` 在 `monitor_tasks.py:180`）；**L116 是 `min_value` 函数体**；全文件**无** 30 分钟前置检查（`30` 仅为 sqlite timeout=30/retry_backoff=300）；**确有交易日集合判定**：**L182** `cal = load_trade_calendar(cfg)`，**L186** `expected_trading_day(local_now()[:10], cal)`，并把 `cal` 传入 `read_table_freshness`（L150-153, L189） | **FAIL** |
| 行 4 `monitor_tasks.py` | L185-212、L700 每轮调用、覆盖内无行→closed、closed→is_td=False 不报断链 critical、info 心跳照常上报（`calendar=closed`） | L185-212 函数体与描述一致；L700-702 每轮调用一致；覆盖内无行返回 `closed`、out-of-coverage/不可读/空表→`unknown` 与源码一致（L199-212）；`is_td=False` 跳过 L703-710 critical 分支与源码一致；**瑕疵**：L721-726 的 info 结果 payload 不含 `calendar` 字段，A7 括号内「（calendar=closed）」表述不精确（`calendar` 仅出现在 L708-709 critical 结果字典） | 基本 PASS（描述瑕疵非事实主干错误） |
| 行 5 `rt_realtime_poll.py` | L217-218 读 `is_open`、L222-231 无行或 `!=1` → `skip_non_trading_day` 返回 `written=0` | 与源码一致（L217-218 查询；L222-232 告警+返回 `written=0`；实际返回字典闭合到 L232，行号区间 222-231 少 1 行但内容完全对应） | PASS |
| 行 6 `dsde213/refresh_calendar.py` | L46 `TARGET_MAX`、L48 `TARGET_COUNT_RANGE=(240,250)`、L138-149 否决/完整判据、维护 JSON 后回写主库 | 三常量与校验内容（结构 ok/`ds[-1]==TARGET_MAX`/条目数∈(240,250)/无大空档/跨年连续）均与源码一致，数据源 `CAL_JSON` 与回写 DB（L232）亦一致；**但** gate 判据实际覆盖 **L138-155**（`complete` 在 L147-149，`reasons` 追加在 L150-155），A7 正文写「L138-149」未覆盖 L150-155（附录 C-3 的 sed 138-155 正确） | 基本 PASS（行号范围偏窄） |

**独立结论（C6）**：A7 .2 对行 4/5 的更正已与源码一致；但行 2、行 3 两行仍存在多处**可核查的源码事实错误**（行号、返回类型、行为描述、数据源/是否使用交易日历均错），且行 3 的「无交易日集合判定」与源码 L182/L186 实际调用相反。这与原粗评 FAIL 属同一类问题（A7 证据与源码不符），按 `纲领/05` §四 真实性硬规则**实质不合格**，C6 判 FAIL。

**对行 2/3 的客观事实（供返工直接引用）**：
- `scripts/run_daily_chain.py`：`load_trade_calendar` L64-73 返回 `list[str]`；`cmd_run` L600 调用、L603 `if today not in cal:` → 打印「不在 trade_calendar（非交易日），静默退出」并 `return 0`；数据源为配置 `runtime.trade_calendar_db`（主库 `trade_calendar` 表），全文件不读 `trade_calendar_hist.json`。
- `scripts/freshness_update.py`：L33-39 从 `run_daily_chain` 引入 `load_trade_calendar`/`expected_trading_day`；`detect_stale` L182 `cal = load_trade_calendar(cfg)`，L183-186 `expected = target_trade_date(prod_db)` 否则 `expected_trading_day(local_now()[:10], cal)`；L150-153/L189 将 `cal` 传入 `read_table_freshness`/`detect_phase1`。无 `_in_session`/周一 d-3/30 分钟前置检查。

## §五 R1–R6 反例复核

| 编号 | 反例场景 | 复核结果 |
|---|---|---|
| R1 | 覆盖内休市日 2027-01-01 `--once` 不产样本 | PASS：独立复跑 `NOT_TRADING_DAY` rc=0，无 `samples_2027-01-01*`，`data/dsde116` 未创建（E3） |
| R2 | 覆盖内休市日返回 closed 且不依赖 `is_open=0` 行 | PASS：实跑 closed；库内 `is_open=0` 行=0；单测 `closed_is_open_zero_row_compat` 另覆盖兼容分支（E2/E3/E4） |
| R3 | 覆盖外/`<min` 不得静默当 closed | PASS：`2028-01-01`→beyond rc=3；`1989-01-01`→missing rc=3（E3） |
| R4 | 库缺失/不可读仍 exit 3 | PASS：不存在库/非 sqlite 文件/空表均 missing rc=3（E3） |
| R5 | 无 `weekday<5` 替代查库、单数据源 | PASS：源码无 `weekday` 判定（仅注释/docstring 提及口径），`trade_calendar` 仅 `trading_calendar_state` 一处查询入口（E2） |
| R6 | 生产库零写入 | PASS：9,040 行 / is_open=0 行 0 / size 9,380,708,352 / mtime 1798725917.9825919 与交付前一致；复核全过程只读连接（E4） |

## §六 观察项（非阻塞，供返工/受理关注）

1. **A7 行 2/3 事实错误为阻塞项**（见 §四），须按源码实况更正描述与行号（返工范围仍限 A7 与交付件 E8/§三 对应文字，无需重改代码）。
2. **行 4 info payload 无 `calendar` 字段**、**行 6 行号范围应为 L138-155**：建议一并更正，避免再次被逐行核出。
3. **交付件 `解释器` 行路径/mtime/size/MD5 列为「（待受理人补）」**：`interpreter_version_check.py` 仍 PASS、`evidence_precheck` rc=0（纯形式项按 05 §十二 处理），建议返工时顺手补实值以免留痕不整。
4. **复核过程副作用**：在 R11 worktree 运行采样器产生 `data/dsde211/logs`（gitignore 内），本会话复核结束已清理该 worktree 新建的 `data/` 目录；未改任何被跟踪文件。

## §七 独立性与复核口径

- 产出会话：测试/质量（本会话独立执行）；未采信开发/PM 自述，A1–A6、单测、对拍、零写库、A7 源码核对均在本会话独立重跑/复读。
- 只读边界：未改被复核代码/交付件/证据，未写生产库，未动策略线，未改系统线其它票。
- 复核对象与基线：outbox `DS-DE-300.2` + `.worktrees/DS-DE-300-R11`（`master@40fb0a11` + `DS-DE-300.patch`）。
- 结论分档：FAIL（触发 01 §三 R11 FAIL 回边，打回执行中，退回原交付方数据工程更正 A7 行 2/3 后重走）。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | `.venv/bin/python -V` | 3.14.10 | evidence/00_interpreter.txt | 1798784835 | 185 | 6713706ec013ed387bf090bc0944a234 |
| E1 | `git -C .worktrees/DS-DE-300-R11 status --porcelain && .venv/bin/python <hash script>` | 仅 1 改 1 新增，指纹逐件一致，反打/正打 apply --check rc=0，rc=0 | evidence/E1_scope_and_apply.txt | 1798784835 | 1608 | f39ade9d9a8bca9f72d06cc6be661041 |
| E2 | `.venv/bin/python tests/test_live_sampler_calendar.py` | ALL OK（10 用例），rc=0；源码判定逻辑摘录 | evidence/E2_logic_and_tests.txt | 1798784835 | 2412 | 8e73e0e2943dd5ae0532ce137f13781c |
| E3 | `.venv/bin/python scripts/live_sampler_sina.py --once/--date ... --db data/fusiontrader.db` | 2027-01-01 NOT_TRADING_DAY rc=0 无样本；open rc=0；beyond rc=3；closed rc=0；missing rc=3；不可读/空表 rc=3 | evidence/E3_reruns_exit_codes.txt | 1798784837 | 2826 | aab65b7f17d22c4b767f8c3b75048282 |
| E4 | `.venv/bin/python <parity/db readonly script>` | 9040 行/243 交易日/首尾一致/全量 sets equal True；db_size=9380708352 mtime 未变，rc=0 | evidence/E4_parity_and_db.txt | 1798784850 | 303 | 4ff318799b91a30e52a2b3cdda0939a2 |
| E5 | `grep -n ... ; nl -ba scripts/{run_daily_chain,freshness_update,monitor_tasks,rt_realtime_poll}.py scripts/dsde213/refresh_calendar.py` | A7 行 2/3 与源码不符（行号/行为/数据源），行 4/5/6 核对与瑕疵，rc=0 | evidence/E5_a7_source_check.txt | 1798784850 | 7302 | 4c1e0b809b415781d5812b9d22900d80 |
| E6 | `.venv/bin/python scripts/evidence_precheck.py --outbox-dir 虚拟团队/流转/_queue/outbox/DS-DE-300.2 --tid DS-DE-300 --role de` | outbox 19 件指纹一致；evidence_precheck 放行 rc=0（2 提示）；interpreter_version_check PASS rc=0 | evidence/E6_outbox_fingerprints.txt | 1798784851 | 3321 | fddbb0ce6910ede2ffc988cd3f1a79ab |

*测试质量 R11 独立复核 · 2027-01-01 · DS-QA-386*
