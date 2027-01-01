# 交付：SL-DEV-069 · SL-2 panel 检验管线组装（开发 · 第 4 次 / R11 打回返工）

> 单号 SL-DEV-069（策略线 #5099）｜承接角色：开发（dev）｜票 `SL-DEV-069.4`（第 4 次）
> 返工依据：R11 独立复核 `SL-QA-167`（#5101）结论 **FAIL**（SL-493 打回），必改 B1/B2/B3 + 清理 N2/N3
> 派单件：`虚拟团队/流转/派单-SL-DEV-069-SL2-panel检验管线组装-开发.md` §十六
> 施工基线：HEAD `2513f8b1`（patch 在干净 HEAD 归档上 `git apply --check` 通过，见 E10）
> 交付件落点：`虚拟团队/流转/_queue/outbox/SL-DEV-069.4/` + `虚拟团队/流转/` 根（双落点）
> 解释器：`.venv/bin/python`（3.14.10）

## 三必答

- **数据口径声明**：`writes_tables: []`——本单零写生产库、零建表、零建快照、零写准入/登记表。所有生产库访问仅只读 URI `file:data/fusiontrader.db?mode=ro&immutable=1`（E4 反例 R4 对 **10 个改动文件**逐个静态扫描：写语句命中 0、`sqlite3.connect` 调用 3 处全部只读 URI，`total_write_sql_hits=0`）。`data/store_str_minute_history.db` 本单零触碰。
- **指标来源声明**：A1 回归用 SL-1 锁定算例原件 `data/sldev061/is_matrix_20261224_085521.json`（`per_period`）+ 库内 `factor_validation_results`（`is_latest=1` CROSS_SECTION 行）；多重检验分母 `m_cum=170` 只从 `data/trials_ledger.json` 的 `r6_ledger.trial_cells` 读，`m_batch` 未冻结即 fail-closed；成本参数按 SL-1 裁定（滑点 10bp/边、往返 30.2bp；最低佣金 5 元 @ notional=20,000 元）；**PIT 候选池唯一源 = `universe_snapshot_pit(included=1)` ∩ `universe_tradable_pit(tradable=1)`**，行业唯一源 `stock_industry` 经 `src/data/pit_snapshot.py::select_stock_industry` step-function 时点选择；复权唯一入口 `src/data/adjust.py::apply_hfq`（`price*adj_factor/base_factor`）。
- **未成交·未执行记录声明**：本单零交易、零下单、零成交、零信号方向产出；未写任何交易/信号/成交表；未跑正式 gate1、未判 `admitted`、未触 OOS；段3 全量过筛未起跑（`m_batch` 未冻结，fail-closed rc=2，E9）。

## §一 本轮返工逐项闭环（SL-QA-167 B1–B3 / N2–N3 → 处置）

| SL-QA-167 意见 | 本轮处置 | 证据 |
|---|---|---|
| **B1** PIT 候选池未落地：`pit_universe` 仍查 `stock_tradability` ∩ `stock_st_history`、无管线调用点；`load_universe` 查非 PIT `universe_snapshot`；零成交过滤未落码；`sz.000078` caveat 只在 docstring；行业取数 `stock_industry` 全表无时点过滤 | `pit_filters` 重写为 PIT 双表取交 + 日频可交易性（含零成交）+ ST 兜底 + 北交所排除 + `CAVEAT_CODES` 代码级留痕 + `industry_asof()` 时点选择器；`panel_engine.load_universe / load_rebalance_dates / _load_mv_industry` 全部切 PIT 表与 as-of 行业 | E1 / E2 / E4 R1 |
| **B2** `_apply_adj` 用 `cumprod(adj)/last`（比值语义缺失、长窗口数值衰减 ~1e-25），与 `apply_hfq` 不一致，构成第二套复权口径 | `_apply_adj(df, base_factor)` 改为 `close * adj_factor / base_factor`；`base_factor` 由 `_latest_adj_map` 从**全库最新** adj_factor 取（R5 禁窗口切片），逐票传入；缺基准回退原始价不臆造 | E3 / E4 R5 |
| **B3** `compute_exec_returns` 统计标签锚在 `close(sig)→close(stat.exit)`（实为 t 收盘→t+H 收盘），违反 SL-1 §5.1 | 统计标签改为 `open(t+1)→open(t+1+H)`（`stat.entry/exit` 由 `align_entry_exit` 给出）；`close_price` 参数保留但不再参与任何计算；`align_a4` 增加锚点独立复算对拍 | E1 / E5 |
| **N2** E9 证据命令含 `...` 省略、缺分支输出；R1 只验 `pit_snapshot` 未验新管线接线；R4 只扫脚本自身；R5 用 `hasattr` 而非真实行为 | 新增子命令 `pit-probe / adj-probe / m-correction`（命令完整可复跑）；R1 增「load_universe ≡ pit_universe 且 ≠ 旧非 PIT 口径 + as-of 未来行计数」；R4 扫 10 个改动文件；R5 改真实样本驱动 + 22 日 adj 对拍 | E2 / E3 / E4 / E8 |
| **N3** 既有 23 项单测未覆盖双表取交、零成交剔除、adj 比值口径 | 新增/重写 6 项（见 §五），SL-2 相关测试 23 → 29 项全绿 | E1 |

## §二 B1 实现（PIT 候选池与可交易性口径）

### 2.1 `src/factors/pit_filters.py`（重写）

模块级**代码常量**（不再只写 docstring）：

```python
NORTH_PREFIXES = ("83", "87", "92"); NORTH_EXCHANGES = ("bj",)
PIT_RULE_VERSION = "research_universe_v1_pit"
CAVEAT_CODES = {"sz.000078": "来源与价格行为差异 caveat 原样保留（SL-DE-152）：…"}
```

函数（全部只读）：

| 函数 | 职责 |
|---|---|
| `snapshot_included(con, reb)` | 第一表：`universe_snapshot_pit(included=1)` → `{code: exclude_reason}` |
| `tradable_pit(con, reb)` | 第二表：`universe_tradable_pit(tradable=1)` → `{code: exchange}` |
| `st_segments(con, reb)` | `stock_st_history` **日频**行 `trade_date=reb AND is_st=1`（独立兜底） |
| `daily_tradability(con, reb)` | `stock_tradability` 当日截面（`is_suspended / suspend_basis / tradable_buy / tradable_sell`） |
| `caveats_for(codes)` | 命中 `CAVEAT_CODES` 的票 → `[{code, caveat}]` 进 `stats["caveats"]` |
| `pit_universe(reb, db_path, *, codes=None, exclude_north=True, conn=None)` | 主入口：双表取交 → 北交所 → ST → 日频可交易性（`zero_volume → suspended → limit_buy → limit_sell → no_tradability`，逐类计数） |
| `industry_asof(con, codes, as_of)` | 逐票走 `pit_snapshot.select_stock_industry`（step-function），无可用快照置 `None` |

`stats` 键：`reb, total, snapshot_included, not_in_snapshot, not_tradable_at_t, north, st, zero_volume, suspended, limit_buy, limit_sell, no_tradability, kept, source, caveats`；`source` 恒为 `universe_snapshot_pit∩universe_tradable_pit`。

### 2.2 `src/factors/panel_engine.py`（接线）

| 位置 | 改法 |
|---|---|
| `load_universe(con, reb, db_path=None)` | 唯一权威 = `pit_filters.pit_universe(reb, db_path or DB, conn=con)`；**不再** `SELECT ... FROM universe_snapshot` |
| `load_rebalance_dates(con)` | `SELECT DISTINCT rebalance_date FROM universe_snapshot_pit`（与候选池同源），保留「丢弃末段未收盘日」原语义 |
| `_load_mv_industry(reb, codes, asof_max)` | 市值源改 `universe_snapshot_pit.circulating_mv_at_screen`；行业改 `pit_filters.industry_asof(con, codes, reb)`；返回 `(mv, industry, ind_stats)` 供日志留痕 |
| `build_panel_for_reb(...)` | 先 `_latest_adj_map(conn, codes)` 取每票全库最新 adj_factor，再逐票 `_apply_adj(df, base_map[code])` |

### 2.3 实测（E2 `pit-probe`，rc=0）

reb = `2026-11-20`：

```
snapshot_pit_included   = 2731
tradable_pit_tradable   = 5572
dual_table_intersection = 2728        ← 双表取交（第一表独有 3 票被第二表剔除）
kept                    = 2671
excluded = {not_in_snapshot:0, not_tradable_at_t:3, north:0, st:0,
            zero_volume:0, suspended:0, limit_buy:18, limit_sell:39, no_tradability:0}
```

- 第二表真实生效：3 票只在 `universe_snapshot_pit` 内、`universe_tradable_pit` 无 `tradable=1` 行 → `not_tradable_at_t=3`；
- 日频方向过滤真实生效：涨停不可买 18 票、跌停不可卖 39 票被剔除（`18+39=57`，`2731-3-57=2671`）；
- **旧口径对照**：非 PIT `universe_snapshot` 同日 2731 票 ≠ 新池 2671 票（E4 R1 `nonpit_differs_from_pit=true`），证明已切换；
- **零成交分支数据事实**：`stock_tradability` 的 `suspend_basis='zero_volume'` 共 1571 行（日频），204 个 rebalance 日上 76 行，但均不在 `universe_snapshot_pit` 候选内 → 真实库该分支不触发；由单测 `test_pit_universe_zero_volume_excluded` 以**真实行值**（`sz.000805 @ 2013-02-28`：`is_suspended=1, suspend_basis='zero_volume'`）覆盖该路径（E1）；
- **行业 as-of**（as_of=`2026-11-20`）：3 票样本中 2 票命中 `2026-11-11` 快照并取到 `sw_l1`，1 票 `bj.874774` 只有 `2026-12-28/29` 两个**未来**快照 → 判 `missing`（`available=2/missing=1`，`snapshot_dates={2026-11-11:2}`，`future_rows_used` 全 `False`）；as_of 早于首个快照（`2000-01-01`）时 `select_stock_industry` 返回 `available=False`（E4 R1 `selector_future_rejected=true`）。

### 2.4 单测（E1）

`test_pit_universe_dual_table_intersection`（含 only-snapshot / only-tradable / 停牌 / 零成交 / 北交所 / ST / 无日频行 7 类）、`test_pit_universe_zero_volume_excluded`、`test_pit_universe_sz_000078_caveat_recorded`（断言 `CAVEAT_CODES` 存在且 `stats["caveats"]` 命中）、`test_load_universe_uses_pit_dual_table`（内存库对拍接线）、`test_industry_asof_never_uses_future_snapshot`。

## §三 B2 实现（复权比值口径唯一化）

```python
def _latest_adj_map(con, codes):   # 全库最新 adj_factor：PK (code, trade_date) 倒序 LIMIT 1
def _apply_adj(df, base_factor=None):
    """hfq = close * adj_factor / base_factor（唯一入口 src/data/adjust.py::apply_hfq）"""
```

- 基准取**全库最新**（非窗口切片），逐票 `_latest_adj_map` 批量取一次；`base_factor` 缺失/adj 全空时回退原始价并记 `df.attrs["adj_base_factor"]`，不臆造；
- 未引入第三套口径：单测 `test_apply_adj_ratio_semantics_matches_apply_hfq` 断言 `_apply_adj` 与 `apply_hfq(..., base_factor=base)` **逐点相等**，并断言与 `cumprod` 口径数值不同。

实测（E3 `adj-probe`，rc=0，`sh.600000` 2026-11-02~2026-12-01 共 22 个交易日，`base_factor=17.391634200005885`）：

| 首日 2026-11-02 | close | 旧 cumprod | 新比值 | apply_hfq |
|---|---|---|---|---|
| 值 | 10.06 | **9.025052623274582e-26** | **10.06** | 10.06 |

| 末日 2026-12-01 | close | 旧 cumprod | 新比值 | apply_hfq |
|---|---|---|---|---|
| 值 | 10.26 | 10.260000000000002 | 10.26 | 10.26 |

`max_rel_diff_new_vs_apply_hfq = 0.0`（逐点完全一致）；`max_rel_diff_old_vs_apply_hfq = 1.0`（旧口径首日完全失真）。E4 R5 用同一真实窗口独立复核，`pass=true`。

## §四 B3 实现（A4 统计标签锚点）

`src/factors/validation.py::compute_exec_returns`：

```python
out["stat_anchor"] = "open(t+1)→open(t+1+H)"
o0, o1 = open_price(stat["entry_date"]), open_price(stat["exit_date"])
out["stat_label_return"] = float(o1)/float(o0) - 1.0      # stat.entry=t+1, stat.exit=t+1+H
```

- `stat` 锚点仍由 `align_entry_exit` 给出（entry=t+1、exit=t+1+H），本函数只改价格锚（收盘→开盘）；
- `close_price` 参数保留（旧调用方兼容）但**不再参与**任何收益计算；
- 价格缺失 → `None` + `note` 留痕，不伪造；
- `align_a4` 新增 `stat_label_return_recomputed`（脚本内独立复算）与 `stat_t_plus_1_anchor_ok` 对拍，`stat_vs_exec` 文案改为「stat=统计标签窗口（t+1 开盘→t+1+H 开盘，SL-1 §5.1）」。

实测（E5 `align-a4`，rc=0，样本 `sh.600363`，日历窗 2026-09-28~2026-12-25）：

| 信号日 | stat 窗口 | 统计标签收益 | 脚本复算 | 顺延 | 逾期弃单 |
|---|---|---|---|---|---|
| 2026-12-10 | 12-11 → 12-18（t+1→t+1+H） | -0.015647 | -0.015647（一致） | 1 日 → 12-14 入场，exec 可用 | 是（顺延 2 日仍不可买） |
| 2026-12-15 | 12-16 → 12-23（t+1→t+1+H） | -0.092827 | -0.092827（一致） | 1 日 → 12-17 入场，exec 可用 | 是（顺延 2 日仍不可买） |

单测：`test_a4_stat_vs_exec_returns_separated` 已按新口径修正（刻意让 t 收盘/stat 收盘路径给出 0.05 的**不同**数值，断言不复现该旧值）+ 新增 `test_a4_stat_label_is_t_plus_1_anchor_not_close_of_signal_day`（信号日收盘改成 100.0，断言结果不变；价格缺失留空）。

## §五 N2 / N3 清理与补测

| N2 项 | 处置 | 证据 |
|---|---|---|
| E9 证据命令含 `...` / 缺分支输出 | 新增 `m-correction` 子命令，完整输出 4 个分支（未预注册 / 缺台账 / 超冻结 / 正常 m_batch=6）；命令全文见矩阵 E8 行 | E8 |
| R1 只验 `pit_snapshot` | R1 扩为三段：选择器拒绝未来快照 + `industry_asof` 命中快照日均 ≤ as_of（`pipeline_future_rows=[]`）+ `load_universe ≡ pit_universe`（`true`）且 ≠ 非 PIT 口径（`true`） | E4 |
| R4 只扫脚本自身 | 扫 **10 个新增/改动文件**（`pit_filters/panel_engine/preprocess/validation/testing/deflated_sharpe/cost_model/sldev069_panel_screen/pit_snapshot/adjust`）：写语句 0 命中、连接 3 处全只读 | E4 |
| R5 用 `hasattr` | 改为真实库行为：真实停牌样本（`stock_tradability is_suspended=1`）驱动 `align_entry_exit`；合成顺延耗尽 → 弃单；22 日 adj 对拍 `apply_hfq`（`max_rel_diff=0.0`） | E4 |

N3 补测（`tests/test_sl2_pipeline.py`，SL-2 相关 23 → 29 项全绿）：双表取交、零成交剔除、`sz.000078` caveat 代码级、`load_universe` 接线、行业 as-of 不取未来快照、`_apply_adj` 比值口径、A4 t+1 锚点（含「信号日收盘无关」反证）。

## §六 交付范围与边界（自证）

- **改动文件 12 个**（patch 同批）：`src/factors/{pit_filters,panel_engine,validation,testing,deflated_sharpe,cost_model}.py`、`scripts/sldev069_panel_screen.py`、`tests/test_sl2_{pipeline,sl1_wiring,copy_gate}.py`、`web/server.py`、`web/src/components/DashboardView.tsx`——全部在派单 §十④ 边界内；patch 已对 clean HEAD `2513f8b1` 归档 `git apply --check` 通过（E10，rc=0）。
- 未改：`虚拟团队/纲领`、`05-台账.md`、`00-任务闭环索引.md`、`_queue/claimed|done`、他单交付件；未 `git add .` / `git add -A`（patch 生成用 `git add -N` 后 `git restore --staged` 还原索引）；未 `git commit` / `git push`；未 `npm run build`；未跑正式 gate1/未判 admitted/未触 OOS。
- 探索性临时产物只在 `/tmp`（patch 校验归档 `/tmp/sl2patch.*`），结案同批删除。
- **范围外观察（本单未处置）**：`tests/test_ds_dev008_l2.py`、`tests/test_ds_dev012_l2_mainboard.py`、`tests/test_sl_dev027_alpha101_academic.py` 在收集期即 `NameError: name 'Path' is not defined`（文件缺 `from pathlib import Path`），与本单改动无关、不在本单边界内，留待各自线处理。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | .venv/bin/python -c "import sys;print(sys.version.split()[0])" | 3.14.10 | _evidence/E1_pytest.txt | 1798726123 | 122 | 78a41cc58d6c4fc47ed1af87031f39f4 |
| E1 | .venv/bin/python -m pytest tests/test_sl2_pipeline.py tests/test_sl2_sl1_wiring.py tests/test_sl2_copy_gate.py -q | 29 passed in 1.84s（rc=0；含新增 6 项 B1/B2/B3 覆盖） | _evidence/E1_pytest.txt | 1798726123 | 122 | 78a41cc58d6c4fc47ed1af87031f39f4 |
| E2 | .venv/bin/python scripts/sldev069_panel_screen.py pit-probe | 双表 2731∩5572=2728 → kept 2671；not_tradable 3、limit_buy 18、limit_sell 39；行业 as-of future_rows=0；pass=true（rc=0） | _evidence/E2_pit_probe.txt | 1798726204 | 2012 | c534965e2bbacb40a471dcc0d46ebe51 |
| E3 | .venv/bin/python scripts/sldev069_panel_screen.py adj-probe | sh.600000 22 行；首日 10.06 vs 旧 cumprod 9.025e-26；new vs apply_hfq max_rel_diff=0.0；pass=true（rc=0） | _evidence/E3_adj_probe.txt | 1798726207 | 5210 | b1ec1a9b0252dc09da90929320e009f1 |
| E4 | .venv/bin/python scripts/sldev069_panel_screen.py counter | R1 接线对拍 true / R2 拒翻 / R3 三分支 fail-closed / R4 10 文件写语句 0 / R5 adj 对拍 0.0；pass=true（rc=0） | _evidence/E4_counter.txt | 1798726210 | 4499 | e4c8f614f0c9866a6fc87a1c6e03905d |
| E5 | .venv/bin/python scripts/sldev069_panel_screen.py align-a4 | stat=open(t+1)→open(t+1+H)，两信号日复算一致；顺延 1 日、逾期弃单；pass=true（rc=0） | _evidence/E5_align_a4.txt | 1798726214 | 2278 | 307b2c0184cf32084d06103e6bf06ed5 |
| E6 | .venv/bin/python scripts/sldev069_panel_screen.py sl1-regression | SL-1 锁定算例全复刻，all_match=true（rc=0） | _evidence/E6_sl1_regression.txt | 1798726216 | 1753 | 669bf2fe434758c0916bc35f94cd9ecf |
| E7 | .venv/bin/python scripts/sldev069_panel_screen.py repro | run1_md5 == run2_md5（b28f7bd44ac2c65f65eca65870951783），identical=true（rc=0） | _evidence/E7_repro.txt | 1798726245 | 159 | 75da4c502f507f2f12932bdf795f6018 |
| E8 | .venv/bin/python scripts/sldev069_panel_screen.py m-correction | 未预注册/缺台账/超冻结三例全 raise；正常例 m_cum=170 m_batch=6 m=176；pass=true（rc=0，命令完整无省略） | _evidence/E8_m_correction.txt | 1798726243 | 779 | 26a3f4f6bc853e605eb1806c9aeb9acc |
| E9 | .venv/bin/python scripts/sldev069_panel_screen.py screen | 拒绝起跑：预注册未冻结 m_batch（fail-closed，rc=2 为预期闸门口径） | _evidence/E9_screen_gate.txt | 1798726220 | 94 | c28033105b4b485fa1b62d9a306fd6c6 |
| E10 | git archive HEAD \| tar -x -C /tmp/sl2patch.\* ; git apply --check --verbose patch-SL-DEV-069-SL2-panel检验管线组装.patch | 12 个补丁逐个检查通过，rc=0（基线 2513f8b1） | _evidence/E10_patch_apply_check.txt | 1798726280 | 853 | b0d91abdd64f591b9b5bba5f4789375b |
| E11 | git add -N <12 边界文件> ; git diff HEAD -- <12 边界文件> > patch-SL-DEV-069-SL2-panel检验管线组装.patch ; git restore --staged <12 边界文件> | patch 105439 B / 12 文件（new file + modify 混合），索引已还原无残留 staged；生成命令 rc=0 | patch-SL-DEV-069-SL2-panel检验管线组装.patch | 1798726259 | 105439 | 728ba03e7407e0945380eeba24636433 |

## §七 后续（不属本单）

- 段3 全量过筛需守门人先出预注册并冻结 `m_batch`；此后 `screen --m-batch N --frozen-m-batch N` 方可起跑。
- R11 独立复核按派单 §八 由守门人另取 `SL-QA-*` 号派发，本单不预取、不自评。
- §六「范围外观察」的 3 个测试文件 `Path` 缺失属历史遗留，需各自线派单修复，本单不动。
