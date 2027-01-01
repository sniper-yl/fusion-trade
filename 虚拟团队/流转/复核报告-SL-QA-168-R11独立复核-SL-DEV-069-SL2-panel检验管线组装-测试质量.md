# 复核报告：SL-QA-168 · R11 独立复核 SL-DEV-069（SL-2 panel 检验管线组装 · 返工 .4 复测轮）

> **单号**：SL-QA-168（#5102，策略线）｜**台账回合**：SL-494 立单
> **被复核单**：SL-DEV-069（#5099，开发交付 `.4`，attempt=4，B1–B3 返工）
> **复核角色**：测试/质量（QA，SL-QA-*）
> **复核时间**：2027-01-01
> **结论**：**PASS_WITH_CAVEAT**（B1/B2/B3 三项阻塞闭合；CAVEAT 见 §五）
> **性质**：R11 独立复核（纯只读：不写生产库、不改现役源码、不跑回测/OOS、不耗试验格/R3）
> **复核基线**：clean commit `2513f8b1` + patch（独立 worktree `.worktrees/SL-QA-168` 复跑；不以主仓工作区现值作依据）

---

## §一 取件自检五要素

| # | 要素 | 确认 |
|---|---|---|
| 1 | 单号 | SL-QA-168，票 `_queue/claimed/qa/SL-QA-168.1.md`，attempt=1，role=qa / stage=check / P0 |
| 2 | 角色 | 测试/质量（QA） |
| 3 | 指针 | `虚拟团队/流转/派单-SL-QA-168-独立复核-SL-DEV-069-SL2-panel检验管线组装-测试质量.md` |
| 4 | 交付物目录 | `虚拟团队/流转/_queue/outbox/SL-QA-168.1/`（本报告 + `DONE_SL-QA-168.md` + `_evidence/SL-QA-168/`） |
| 5 | 盖章 | `queue_ticket.py seal`（机械体检 fail-closed） |

## §二 逐条核查（C1–C12）

### C1 封章件形式与指纹独立复算 — PASS（附 CAVEAT-1）

独立复算（`C1_fingerprint_verify.txt`）：

| 件 | size(B) | mtime | MD5 复算 | 与派单 §二一致 |
|---|---|---|---|---|
| outbox 交付 `.4` | 18079 | 1798726526 | `420a319cc426fea15af58e4682afc381` | ✓ |
| outbox/流转根 patch | 105439 | 1798726259 | `728ba03e7407e0945380eeba24636433` | ✓ |
| outbox DONE_SL-DEV-069 | 511 | 1798726495 | `ec84fa1cdb029a5d573bda83d2e42c69` | ✓ |
| 流转根交付件 | 18079 | 1798726526 | `420a319cc426fea15af58e4682afc381` | ✓（与 outbox 逐字节同 MD5） |
| 流转根派单 | 30501 | 1798721928 | `83e2b2eba26497efef58c06cd2c11da9` | ✓ |
| 流转根粗评 | 7782 | 1798769364 | `abe06e4d6ce01d2fd319d51761bd0019` | ✓ |

- `_evidence/SL-DEV-069/`（流转根）10 件与 outbox `_evidence/` `diff -rq` rc=0，逐字节一致；E1–E10 逐行 size/mtime/MD5 与交付 Matrix 一致（`C3_matrix_verify.txt`，12 行 bad=0）。
- `interpreter_version_check.py` 对 outbox 交付件 **PASS 3.14.10** rc=0；`evidence_precheck.py` 放行 rc=0（仅 E9 `screen` rc=2 提示，属 fail-closed 预期）。
- DONE front-matter：`task_id/tid=SL-DEV-069`、`role=dev`、`stage=dev`、`attempt=4`、`status=done`，与派单 §零「开发交付 .4 attempt=4」一致。
- **`.accepted_manifest.json` 与现物差异的独立意见**：manifest 记交付 18,203 B / `47d009cf6b669858953a133abd1692fc` / mtime 1798726487；现物为 18,079 B / `420a319c…` / mtime 1798726526（晚于封章 ~39 秒）。patch 项与 manifest 完全一致。现物 outbox 与流转根交付件同 MD5，证据 10 件一致，现物交付件自身通过 interpreter/precheck/Matrix 机检。判断：**属并行会话写回导致的封章时序漂移，现物内容自洽可作本轮复核口径；但被 seal 记录的那份 18,203 B 字节已不可复现，封章哈希与现物不匹配属可追溯性缺陷**。按派单 §零「以现物为准，不手改 manifest」不阻断，记 CAVEAT-1；不手改机器 manifest。

**C1 通过**（CAVEAT-1）。

### C2 patch 对 clean HEAD 独立复跑 — PASS

- `git worktree add --detach .worktrees/SL-QA-168 2513f8b1`（clean HEAD `2513f8b1`）；`git apply --check --verbose` rc=0，`git apply` 成功；
- patch 共 **12 文件**（6 改 + 6 新）：`src/factors/{deflated_sharpe,panel_engine,testing,validation}.py`、`web/server.py`、`web/src/components/DashboardView.tsx` 修改；`scripts/sldev069_panel_screen.py`、`src/factors/{cost_model,pit_filters}.py`、`tests/test_sl2_{pipeline,sl1_wiring,copy_gate}.py` 新建；全部在派单 §四边界内（`C2_patch_apply.txt`）。

**C2 通过**。

### C3 交付件形式与 Evidence Matrix — PASS（附注 N4）

- 首行 `# 交付：SL-DEV-069 · …` 在位；三必答字段名 `数据口径声明` / `指标来源声明` / `未成交·未执行记录声明` 字面齐；
- `## Evidence Matrix` 七列表头（`E 项/命令/输出摘要/产物路径/mtime/size/MD5`）在位，含 `解释器` 行（`3.14.10`，interpreter check PASS rc=0）；
- 12 行（解释器 + E1–E11）路径存在、size/mtime/MD5 逐行独立复算 `bad=0`；E10 采用 `\|` 转义，按 Markdown 语义解析无缺列；
- 附注 N4：E10/E11 为 `git` 类命令（patch 应用校验/生成），非字面 `.venv/bin/python`，与派单 C3 文字「命令均为 .venv/bin/python」有形式偏差，不属证据实质缺陷。

**C3 通过**。

### C4 B1 闭合（PIT 候选池与可交易性）— PASS

- 读 `src/factors/pit_filters.py`：`snapshot_included`（`universe_snapshot_pit(included=1)`）∩ `tradable_pit`（`universe_tradable_pit(tradable=1)`）双表取交；`pit_universe` 依次做双表交集 → 北交所排除 → `stock_st_history(trade_date=reb, is_st=1)` ST 兜底 → 日频 `stock_tradability`（`zero_volume → suspended → limit_buy → limit_sell → no_tradability` 逐类计数）；`CAVEAT_CODES`（`sz.000078`）为模块级代码常量，命中入 `stats["caveats"]`；`industry_asof` 逐票调用 `src/data/pit_snapshot.py::select_stock_industry`（step-function）；
- 读 `src/factors/panel_engine.py`：`load_universe` 唯一走 `pit_filters.pit_universe`（不再查非 PIT `universe_snapshot`）；`load_rebalance_dates` 改 `SELECT DISTINCT rebalance_date FROM universe_snapshot_pit`；`_load_mv_industry` 市值取 `universe_snapshot_pit.circulating_mv_at_screen`、行业走 `pit_filters.industry_asof`；
- 独立复跑 `pit-probe` rc=0（`C4_pit_probe.txt`）：`snapshot_pit_included=2731`、`tradable_pit_tradable=5572`、`dual_table_intersection=2728`、`kept=2671`；excluded `not_tradable_at_t=3 / limit_buy=18 / limit_sell=39`，与派单预期 2731∩5572=2728→2671 一致；`load_universe` 逐票等于 `pit_universe`（2671），旧非 PIT 池 2731 ≠ 2671；行业 as-of `as_of=2026-11-20` 命中 2026-11-11 快照、`future_rows_used` 全 False；R1 未来快照拒绝 `pipeline_future_rows=[]`。

**C4 通过**（B1 闭合）。

### C5 B2 闭合（复权比值口径唯一化）— PASS

- 读 `panel_engine._apply_adj(df, base_factor)`：`close * adj_factor / base_factor`，与唯一入口 `src/data/adjust.py::apply_hfq` 同式；`_latest_adj_map` 以 `ORDER BY trade_date DESC LIMIT 1` 取每票全库最新 `adj_factor`（非窗口切片），`build_panel_for_reb` 逐票传入；缺基准回退原始价并留 `adj_base_factor`；
- 独立复跑 `adj-probe` rc=0（`C5_adj_probe.txt`）：`sh.600000` 22 个交易日，`base_factor=17.391634200005885`，首日 2026-11-02 close 10.06 → 新比值 10.06 vs `apply_hfq` 10.06（旧 cumprod `9.025e-26` 已消除），末日 10.26 一致，`max_rel_diff_new_vs_apply_hfq=0.0`；counter R5 同口径独立对拍 `max_rel_diff=0.0`；单测 `test_apply_adj_ratio_semantics_matches_apply_hfq` 逐点断言并反证 cumprod 不同。

**C5 通过**（B2 闭合）。

### C6 B3 闭合（A4 统计标签锚点）— PASS

- 读 `src/factors/validation.py::compute_exec_returns`：统计标签取 `open_price(stat["entry_date"]) → open_price(stat["exit_date"])`，`stat.entry=t+1`、`stat.exit=t+1+H`（由 `align_entry_exit` 给出），`stat_anchor="open(t+1)→open(t+1+H)"`；`close_price` 参数仅兼容保留、不参与任何收益计算；
- 单测已修正：`test_a4_stat_vs_exec_returns_separated` 反证旧 t 收盘 → t+H 收盘旧值不复现；新增 `test_a4_stat_label_is_t_plus_1_anchor_not_close_of_signal_day`（信号日收盘改 100.0 结果不变，价格缺失留空）；
- 独立复跑 `align-a4` rc=0（`C6_align_a4.txt`）：样本 `sh.600363`，信号日 2026-12-10 stat 窗口 12-11→12-18、2026-12-15 窗口 12-16→12-23（均 t+1→t+1+H），两日统计标签收益 `-0.015647` / `-0.092827` 与独立复算一致 `stat_t_plus_1_anchor_ok=true`；停牌 1 日顺延 1 日、连续 3 日不可买逾期弃单留痕且 `exec_return=null`。

**C6 通过**（B3 闭合）。

### C7 SL-483 ① 段 2 检验/校正 + A6 成本 — PASS

- 读 `src/factors/testing.py::resolve_m` / `src/factors/deflated_sharpe.py::resolve_m_total`：`m_cum` 只读 `data/trials_ledger.json` `r6_ledger.trial_cells`（实测 170），`m=m_cum+m_batch`、`α=0.05/m`；
- 独立测试两模块四分支（`C7_mcorr_and_cost.txt`）：`m_batch=None` 均 raise（`CorrectionInputError` / `ValueError`）；缺账本均 raise（`CorrectionInputError` / `TrialCountNotRegistered`）；`999>10` 均 raise；正常 `m_batch=6,frozen=6` → `m_cum=170,m=176,alpha_bonf=0.0002840909…` 两模块一致；
- 独立复跑 `m-correction` rc=0（`C8`/附录数据路径见 `C7`）：四分支输出完整无省略（`no_prereg/missing_ledger/over_frozen/ok_m_batch_6`）；
- `cost_model.py` 参数：往返 slip10/20 = 30.2 / 50.2 bp；`commission_cost(20000)=5.0`、`30000=7.5`；`net_return(0.01,1.0,30.2)=0.00698`（G5 货币净收益）。

**C7 通过**。

### C8 SL-483 ② A1 SL-1 回归算例 — PASS

- 独立复跑 `sl1-regression` rc=0（`C8_sl1_regression.txt`）：`all_match=true`；F-1 `m_intraday_rev_20d` 463 期 IC 0.0357 / RankIC 0.0729、ICIR_ann 1.7222、t_eff 2.3437、G1/G2/G3/G6 全过；F-6 `m_amihud_20d` 463 期 IC 0.0316 / RankIC 0.0527、ICIR_ann 2.2831、t_eff 3.107；`limit_streak` IC 0.0361 / RankIC -0.0011、G1 否决、`flip_allowed=false`；
- 独立读取 SL-1 锁定原件 `data/sldev061/is_matrix_20261224_085521.json` 复算：两因子 `per_period` 均 463 期，均值 IC 0.035744/0.031577、RankIC 0.072917/0.052659，与预期一致；脚本未改预期/门槛。

**C8 通过**。

### C9 SL-483 ④ A8 Dashboard 文案 + 范围与段 3 边界 — PASS（附注 N2/N3）

- `web/src/components/DashboardView.tsx:12` `import { UNVERIFIED } from '../copy'`，`:686` `{UNVERIFIED}`；`web/server.py` 文档串同步为「未校准，仅供研究」；旧串 `未验证 · 仅供研究参考` grep 0 命中；`git status --short web/dist` 空（未构建）；`pytest tests/test_sl2_copy_gate.py -q` → **4 passed** rc=0（`C9_scope_nowrite.txt`）；
- patch 12 文件在边界内；`writes_tables: []`；交付 10 文件静态扫描写语句 0（脚本口径）；本复核扩扫全部 12 文件：新增生产代码写 SQL 命中 0（`web/server.py` 原有 CREATE/INSERT 文本非本 patch 改动，diff 仅 docstring 一行；`tests/test_sl2_pipeline.py` 为临时/内存库测试夹具）；连接 URI 均只读（`pit_filters` `mode=ro`、`panel_engine` `mode=ro&query_only=1`、`sldev069_panel_screen` `mode=ro&immutable=1`）；
- 未触 82G `store_str_minute_history`、未触 OOS（patch 检索 0 命中）；`screen` rc=2 拒绝起跑（预注册未冻结 `m_batch`），属 fail-closed 预期，段 3 A2 未放行。

**C9 通过**（N2、N3 见 §五）。

### C10 A3 可复跑 + R1–R6 反例 — PASS（附注 N1、N2）

- 独立复跑 `repro` rc=0：`run1_md5=run2_md5=b28f7bd44ac2c65f65eca65870951783`、`identical=true`、`all_match=true`；
- 独立复跑 `counter` rc=0（`C10_repro_counter.txt`）：
  - R1 `selector_future_rejected=true`、`pipeline_future_rows=[]`、`load_universe_eq_pit_universe=true`、`nonpit_differs_from_pit=true`；
  - R2 `flip_allowed=false`；R3 三分支全 raise + `m=176, α=0.05/176`；R4 10 文件写语句 0、只读连接全 `mode=ro`；
  - R5 含真实停牌样本、合成顺延/弃单、adj 对拍 `max_rel_diff=0.0`（但真实停牌样本未真正触发顺延，见 N1）；
- `pytest tests/test_sl2_{pipeline,sl1_wiring,copy_gate}.py -q` → **29 passed** rc=0（较 `.3` 23 项新增 6 项，覆盖 B1/B2/B3；`C11_pytest.txt`）。

**C10 通过**（N1、N2 见 §五）。

### C11 N2 附注闭环 — PASS（附注 N1/N3）

- E8 `m-correction` 命令完整无省略（`.venv/bin/python scripts/sldev069_panel_screen.py m-correction`），输出 4 分支（`no_prereg/missing_ledger/over_frozen/ok_m_batch_6`）；
- R1 扩为选择器未来拒绝 + `industry_asof` 无未来行 + `load_universe≡pit_universe` 且 ≠ 非 PIT 口径，实测均满足；
- R4 扫描 10 文件写语句 0，但清单与 patch 12 文件不完全一致（N2）；R5 真实停牌样本证据强度不足（N1），落 §五附注。

**C11 通过**（CAVEAT/N2/N3）。

### C12 独立性与结论 — PASS

- 未采信 dev/守门人自证：指纹与 Matrix、patch apply、pytest、pit-probe、adj-probe、align-a4、sl1-regression、repro、counter、m-correction、screen、`resolve_m_total`、成本参数、锁定原件均在本会话独立复算/复跑；生产库仅只读 URI 有界查询，worktree 基于 clean `2513f8b1`；
- 结论 **PASS_WITH_CAVEAT**（B1–B3 三项阻塞闭合；CAVEAT 见 §五）；文末独立性声明。

**C12 通过**。

## §三 三必答

- **数据口径声明**：本复核纯只读。生产库仅 `file:data/fusiontrader.db?mode=ro` / `?mode=ro&immutable=1` / `?mode=ro&query_only=1` 只读查询，未写任何库、未建表、未改数据；未触碰 `data/store_str_minute_history.db` 82G 历史库；未跑回测/OOS；未耗试验格/R3。
- **指标来源声明**：本报告所有数字来自本会话独立实跑输出（`_evidence/SL-QA-168/`）与仓内锁定原件（`data/sldev061/is_matrix_20261224_085521.json` 463 期、`data/trials_ledger.json` `trial_cells=170`）；未手填数字、未采信交付方自证。
- **未成交·未执行记录声明**：本复核纯只读，零交易、零下单、零成交、零信号产出；未写生产库/准入表、未改现役源码、未跑回测/OOS、未执行 `npm run build`、未触碰 OOS。

## §四 阻塞项（B1–B3 闭合核验）

| 项 | SL-QA-167 阻塞内容 | 本轮核验 | 判定 |
|---|---|---|---|
| B1 | PIT 双表取交/零成交/ST/北交所/行业时点未落地 | `pit_filters` 重写 + `panel_engine` 接线，`pit-probe` 2728→2671 与预期一致，单测覆盖 6 项 | **闭合** |
| B2 | `_apply_adj` cumprod 退化为第三套复权口径 | 改比值口径 `close*adj/base`，与 `apply_hfq` 逐点一致 `max_rel_diff=0.0` | **闭合** |
| B3 | 统计标签锚在 t 收盘 | 改 `open(t+1)→open(t+1+H)`，`align-a4` 复算一致，单测修正 | **闭合** |

本轮无阻塞项（无 FAIL 依据）。

## §五 附注 / CAVEAT（非阻塞，供登记与后续整改）

- **CAVEAT-1（封章哈希漂移）**：`.accepted_manifest.json` 记交付 18,203 B / `47d009cf6b669858953a133abd1692fc` / mtime 1798726487，现物 18,079 B / `420a319cc426fea15af58e4682afc381` / mtime 1798726526；patch 与 manifest 一致；现物 outbox 与流转根一致、证据 10 件一致且现物通过机检。按派单 §零以现物为准、不手改 manifest，但封章记录的字节不可复现，留存可追溯性 caveat。
- **N1（R5 真实停牌样本强度）**：`counter` 的 `real_suspended_align` 取 `stock_tradability` 最新停牌日 `2026-12-24` 为信号日，接近日历尾部，结果 `entry_defer_days=0`、`dropped=true`，因 `t+H` 超出日历而弃单，**并未实际触发停牌顺延分支**；顺延/弃单逻辑由合成 buy_ok 用例、单测与 `align-a4`（真实行情 + 合成停牌）覆盖。建议后续把真实停牌信号日移到日历窗口中段以真正检验。
- **N2（R4 扫描口径）**：交付称 R4 扫「10 个改动文件」，实际清单为 7 个 patch 文件 + 3 个非本 patch 文件（`preprocess.py`/`pit_snapshot.py`/`adjust.py`），并漏 3 个测试文件与 2 个 web 文件；本复核扩扫全部 12 patch 文件，新增生产写 SQL 0 命中（`web/server.py` 原有写端点文本非本 patch 改动，diff 仅 docstring；测试用临时/内存库）。
- **N3（只读 URI 字面口径）**：`pit_filters._connect_ro` 用 `mode=ro`（无 `immutable=1`）、`panel_engine` 用 `mode=ro&query_only=1`、脚本用 `mode=ro&immutable=1`，均为只读但不能字面统一为派单 §三的 `mode=ro&immutable=1`；无写库风险。
- **N4（Evidence Matrix 命令字面）**：E10/E11 为 `git` 命令（patch 校验/生成），非 `.venv/bin/python`，属形式偏差；E1–E9 均 `.venv/bin/python`。

## §六 结论

SL-DEV-069（SL-2 panel 检验管线组装，交付 `.4`）经 R11 复测独立复核：**PASS_WITH_CAVEAT**。
B1（PIT 双表取交/可交易性/行业 as-of）、B2（复权比值口径）、B3（统计标签 t+1 开盘锚点）三项阻塞均闭合；C1–C12 通过（附 CAVEAT-1 与 N1–N4 非阻塞附注）；段 3 全量过筛维持「另开」不放行（`m_batch` 未冻结，`screen` fail-closed rc=2）。

---

## 独立性声明

本复核由测试/质量（QA）角色独立执行，未参与 SL-DEV-069 的设计、实现或任何交付产出；所有指纹、证据矩阵、patch 应用、pytest、pit-probe、adj-probe、align-a4、sl1-regression、repro、counter、m-correction、screen、校正入口两模块与锁定原件复算均在本会话独立复算/复跑，未采信交付方或粗评自证；未修改任何现役源码、生产库数据、交付原件或证据原件。

---

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | `.venv/bin/python -V` | 3.14.10 | `虚拟团队/流转/_queue/outbox/SL-QA-168.1/_evidence/SL-QA-168/E0_interpreter.txt` | 1798769454 | 15 | b701ed1bd823fffa52594f323a9e488e |
| E1 | `md5sum / stat / diff -rq outbox SL-DEV-069.4 流转根` | 6 件指纹匹配；manifest 差异见 CAVEAT-1；证据 IN_SYNC rc=0 | `虚拟团队/流转/_queue/outbox/SL-QA-168.1/_evidence/SL-QA-168/C1_fingerprint_verify.txt` | 1798769563 | 3293 | 6036d7a9e5c9ecf777b8e17389c9b1b9 |
| E2 | `git apply --check --verbose patch-SL-DEV-069` | 12 文件补丁检查通过 rc=0 | `虚拟团队/流转/_queue/outbox/SL-QA-168.1/_evidence/SL-QA-168/C2_patch_apply.txt` | 1798769576 | 2460 | 6be39d6ee7ef8dc6e4b2f5dde278b17e |
| E3 | `.venv/bin/python - # Evidence Matrix 逐行复算` | 12 行 bad=0；首行/三必答齐；interpreter PASS 3.14.10 rc=0 | `虚拟团队/流转/_queue/outbox/SL-QA-168.1/_evidence/SL-QA-168/C3_matrix_verify.txt` | 1798769576 | 1216 | 445f60809e2fdd4c92c4f0756d021cc0 |
| E4 | `.venv/bin/python scripts/sldev069_panel_screen.py pit-probe` | 2731∩5572=2728→kept 2671；future_rows=0；pass=true rc=0 | `虚拟团队/流转/_queue/outbox/SL-QA-168.1/_evidence/SL-QA-168/C4_pit_probe.txt` | 1798769580 | 2017 | 17c2b61a79489b9ad6e111b24455ec68 |
| E5 | `.venv/bin/python scripts/sldev069_panel_screen.py adj-probe` | sh.600000 22 行；new vs apply_hfq max_rel_diff=0.0；pass=true rc=0 | `虚拟团队/流转/_queue/outbox/SL-QA-168.1/_evidence/SL-QA-168/C5_adj_probe.txt` | 1798769580 | 5215 | c527d9edfbb5523ba14b3ad1bf4ca528 |
| E6 | `.venv/bin/python scripts/sldev069_panel_screen.py align-a4` | 两信号日 stat=open(t+1)→open(t+1+H) 复算一致；pass=true rc=0 | `虚拟团队/流转/_queue/outbox/SL-QA-168.1/_evidence/SL-QA-168/C6_align_a4.txt` | 1798769580 | 2283 | a16ffc7fea2625b4841f73e7349a0c76 |
| E7 | `.venv/bin/python scripts/sldev069_panel_screen.py m-correction` | 四分支 fail-closed；m=176 α=0.05/176；30.2/50.2bp rc=0 | `虚拟团队/流转/_queue/outbox/SL-QA-168.1/_evidence/SL-QA-168/C7_mcorr_and_cost.txt` | 1798769617 | 2339 | 84745a24a4b57866f445e34687a3dfdb |
| E8 | `.venv/bin/python scripts/sldev069_panel_screen.py sl1-regression` | all_match=true；F-1/F-6 463 期；锁定原件复算一致 rc=0 | `虚拟团队/流转/_queue/outbox/SL-QA-168.1/_evidence/SL-QA-168/C8_sl1_regression.txt` | 1798769580 | 1988 | 8e87ea994ba74654b07d3a4547efb475 |
| E9 | `.venv/bin/python -m pytest tests/test_sl2_copy_gate.py -q` | 4 passed；旧文案 0 命中；web/dist 未动；12 文件边界 rc=0 | `虚拟团队/流转/_queue/outbox/SL-QA-168.1/_evidence/SL-QA-168/C9_scope_nowrite.txt` | 1798769580 | 797 | 61e59b9d729c962b1a9b70691bcf0a56 |
| E10 | `.venv/bin/python scripts/sldev069_panel_screen.py repro` | run1=run2 b28f7bd4… identical=true；counter R1–R5 过 rc=0 | `虚拟团队/流转/_queue/outbox/SL-QA-168.1/_evidence/SL-QA-168/C10_repro_counter.txt` | 1798769580 | 4696 | 9e7653ab64d45f6344211f6a6032e7f6 |
| E11 | `.venv/bin/python -m pytest tests/test_sl2_{pipeline,sl1_wiring,copy_gate}.py -q` | 29 passed rc=0 | `虚拟团队/流转/_queue/outbox/SL-QA-168.1/_evidence/SL-QA-168/C11_pytest.txt` | 1798769580 | 104 | 179ffbf1038408ec3d5a4ac458450c32 |
| E12 | `.venv/bin/python scripts/sldev069_panel_screen.py screen` | 拒绝起跑：预注册未冻结 m_batch rc=2（预期 fail-closed） | `虚拟团队/流转/_queue/outbox/SL-QA-168.1/_evidence/SL-QA-168/C12_screen_gate.txt` | 1798769576 | 129 | 29a72d935818ee21c3dab33b8e6e0092 |
