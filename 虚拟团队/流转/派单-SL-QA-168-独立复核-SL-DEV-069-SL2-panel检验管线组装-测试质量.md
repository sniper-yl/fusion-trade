# 派单：SL-QA-168 · 独立复核 SL-DEV-069 SL-2 panel 检验管线组装（R11 复测轮 · 返工 .4：B1–B3 闭合）· 测试质量

> **单号**：SL-QA-168（#5102，策略线）｜**台账回合**：SL-494（本回合立单并派发）｜**立单时间**：2027-01-01
> **派发角色**：策略线守门人｜**承接角色**：测试/质量（QA，SL-QA-* 段，票 role=qa / stage=check）｜**优先级**：P0
> **性质**：R11 独立复核（**纯只读**：不写生产库、不改现役源码、不跑回测/OOS、不耗试验格/R3）
> **被复核单**：SL-DEV-069（#5099，开发交付 `.4` · 返工 attempt=4：R11 `SL-QA-167` FAIL 三项阻塞 B1–B3 闭合）｜**守门人粗评**：PASS（`粗评-SL-DEV-069-SL2-panel检验管线组装-守门人.md`，SL-494）
> **R11 依据**：SL-DEV-069 派单 §八「粗评 PASS 后另取 `SL-QA-*` 派 R11 独立复核」；前轮 `SL-QA-167`（#5101）FAIL 打回（SL-493），本轮为复测轮（新取号）。

```yaml
conflict:
  writes_tables: []
  reads_tables: ["stock_daily", "stock_tradability", "universe_snapshot", "universe_snapshot_pit", "universe_tradable_pit", "stock_industry", "concept_membership", "stock_st_history", "trade_calendar", "factor_validation_results", "custom_factor_registry", "factor_pool_scale"]
  external_source: ""
  workspace_paths: [".worktrees/SL-QA-168"]
  parallel_ok: true
```

## §零 前置状态核实确认（守门人，2027-01-01 10:05 起）

| 项 | 结果 |
|---|---|
| 索引三源一致 | #5099 SL-DEV-069 索引「执行中」→ 本回合粗评 PASS 置「待复核」/ 台账 SL-494 / 交付 `.4` + 粗评件 + `_evidence/SL-DEV-069/`（10 件，已更新为 .4）在流转根与 outbox `SL-DEV-069.4` |
| 交付 `.4` | outbox `SL-DEV-069.4` 交付 18,079 B / MD5 `420a319cc426fea15af58e4682afc381`（流转根同 MD5）；patch 105,439 B / `728ba03e7407e0945380eeba24636433`（12 文件，流转根与 outbox 同 MD5）；DONE 511 B / `ec84fa1cdb029a5d573bda83d2e42c69`；seal 22:15:05 accepted，`seal_fail` 一次（22:14:58）后通过 |
| 粗评 | PASS（SL-494；B1/B2/B3 闭合；`pytest` 29 passed；8 子命令亲跑全过；`screen` rc=2 fail-closed 预期；patch 对 clean HEAD `2513f8b1` apply --check rc=0） |
| 封章时序登记 | `.accepted_manifest.json`（22:15:05）记交付 18,203 B / `47d009cf…`；并行会话写入后现物为 18,079 B / `420a319c…`（outbox 与流转根一致，证据 10 件逐字节一致）→ **以现物为准，不手改 manifest**；本单须独立核此差异并给意见 |
| 卡与票 | 卡 `tasks/pm-review/SL-DEV-069.json`；本复核单另票 `SL-QA-168.1`（qa/check/P0/attempt=1） |
| 派单件前置机检 | `pre_dispatch_check.sh SL-QA-168` rc=0；`fingerprint_check.py verify-dispatch --tid SL-QA-168` G-4 6/6 |
| 台账水位 | 末回合 SL-493（策略线）/ PM-1805（系统线）；本回合 SL-494 |

## §一 取件自检五要素（开工前逐项确认，会话正文回一行）

1. **单号**：`SL-QA-168`（票 `_queue/inbox/SL-QA-168.1.md`，领票后核对 attempt）；
2. **角色**：QA（测试/质量），票 role=qa / stage=check；
3. **指针**：本文件；
4. **交付物目录**：`虚拟团队/流转/_queue/outbox/SL-QA-168.1/`（复核报告 + DONE + `_evidence/SL-QA-168/`）；
5. **盖章**：`seal`（机械体检 fail-closed）。

## §二 取件指纹（G-4，机出，禁止手抄）

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `虚拟团队/流转/派单-SL-DEV-069-SL2-panel检验管线组装-开发.md` | 30501 | 1798721928 | `83e2b2eba26497efef58c06cd2c11da9` |
| `虚拟团队/流转/粗评-SL-DEV-069-SL2-panel检验管线组装-守门人.md` | 7782 | 1798769364 | `abe06e4d6ce01d2fd319d51761bd0019` |
| `虚拟团队/流转/交付-SL-DEV-069-SL2-panel检验管线组装-开发.md` | 18079 | 1798726526 | `420a319cc426fea15af58e4682afc381` |
| `虚拟团队/流转/_queue/outbox/SL-DEV-069.4/交付-SL-DEV-069-SL2-panel检验管线组装-开发.md` | 18079 | 1798726526 | `420a319cc426fea15af58e4682afc381` |
| `虚拟团队/流转/_queue/outbox/SL-DEV-069.4/patch-SL-DEV-069-SL2-panel检验管线组装.patch` | 105439 | 1798726259 | `728ba03e7407e0945380eeba24636433` |
| `虚拟团队/流转/_queue/outbox/SL-DEV-069.4/DONE_SL-DEV-069.md` | 511 | 1798726495 | `ec84fa1cdb029a5d573bda83d2e42c69` |

> 说明：`.accepted_manifest.json` 与现物交付件的时序差异见 §零；outbox 与流转根交付件本轮同 MD5（无解释器行补齐差异）。

## §三 写作用域

只读：不写生产库、不改源码、不写 `data/`、不跑回测/OOS；可建 `.worktrees/SL-QA-168` 独立复跑（基于 clean HEAD `2513f8b1`）；禁止 `npm run build`、禁改 `web/dist`；生产库只读 URI `file:data/fusiontrader.db?mode=ro&immutable=1`（`writes_tables: []`）。

## §四 必核项（C1–C12，逐条给 PASS/FAIL + 证据）

| # | 判据 | 方法 |
|---|---|---|
| C1 | 封章件形式与指纹独立复算 | outbox `SL-DEV-069.4` 三件 + `_evidence/SL-DEV-069/` 10 件 MD5 复算（流转根 10 件逐字节）；核 `.accepted_manifest.json` 与现物差异（18,203/`47d009cf…` vs 18,079/`420a319c…`）并给独立意见；DONE front-matter 与票面一致 |
| C2 | patch 对 clean HEAD 独立复跑 | `git worktree add --detach .worktrees/SL-QA-168 HEAD`（`2513f8b1`）+ `git apply --check` + `git apply` + `git diff --stat`；12 文件边界（`scripts/sldev069_panel_screen.py`、`src/factors/{panel_engine,testing,validation,deflated_sharpe,cost_model,pit_filters}.py`、`tests/test_sl2_{pipeline,sl1_wiring,copy_gate}.py`、`web/server.py`、`DashboardView.tsx`） |
| C3 | 交付件形式与 Evidence Matrix | 首行 `# 交付：SL-DEV-069`、三必答声明、`## Evidence Matrix` 七列含 `解释器` 行（`interpreter_version_check` PASS 3.14.10）；E1–E11 路径/size/mtime/MD5 逐行复算；命令均为 `.venv/bin/python` |
| C4 | **B1 闭合**（SL-QA-167 阻塞项） | 读 `src/factors/pit_filters.py`：`universe_snapshot_pit(included=1)` ∩ `universe_tradable_pit(tradable=1)` 双表取交、`zero_volume` 过滤、北交所/ST、`CAVEAT_CODES`（`sz.000078`）代码级、`industry_asof` 走 `pit_snapshot.select_stock_industry`；读 `panel_engine.load_universe/load_rebalance_dates/_load_mv_industry` 接线（不得回退非 PIT `universe_snapshot`）；独立复跑 `pit-probe`（预期 2731∩5572=2728→kept 2671）与单测 |
| C5 | **B2 闭合**（SL-QA-167 阻塞项） | 读 `panel_engine._apply_adj` 是否改为 `close * adj_factor / base_factor`（唯一入口 `src/data/adjust.py::apply_hfq`）、`base_factor` 全库最新取值；独立复跑 `adj-probe`（`sh.600000` 22 日，`max_rel_diff_new_vs_apply_hfq=0.0`、旧 cumprod 9.03e-26 消除）与单测（比值 vs apply_hfq 逐点断言） |
| C6 | **B3 闭合**（SL-QA-167 阻塞项） | 读 `validation.compute_exec_returns`：stat 锚点 = `open(t+1)→open(t+1+H)`（`close_price` 不参与计算）；单测 `test_a4_stat_vs_exec_returns_separated` 已修正 + `test_a4_stat_label_is_t_plus_1_anchor_not_close_of_signal_day`；独立复跑 `align-a4`（两信号日 stat 锚点复算一致、顺延/弃单留痕） |
| C7 | SL-483 ① 段 2 检验/校正 + A6 成本 | `testing.resolve_m` / `deflated_sharpe.resolve_m_total`：`m_cum=170` 读 `data/trials_ledger.json`、`m=m_cum+m_batch`、`α=0.05/m`、缺账本/未注册/超冻结 fail-closed；独立复跑 `m-correction`（4 分支）与成本参数/最低佣金临界 |
| C8 | SL-483 ② A1 SL-1 回归算例 | 复跑 `sl1-regression`：F-1 `0.0357/0.0729` 过、F-6 `0.0316/0.0527` 过、limit_streak 被 G1 否决 `flip_allowed=false`；预期值读自 SL-1 锁定原件 `data/sldev061/is_matrix_20261224_085521.json`（463 期），未改预期/门槛 |
| C9 | SL-483 ④ A8 Dashboard 旧文案 + 范围与段 3 边界（零写库） | `UNVERIFIED` 常量引用、旧串 grep 0 命中、`web/dist` 未动、copy gate 4 passed；patch 12 文件未越 §十④ 边界；`writes_tables: []`、R4 静态扫描 10 文件写语句 0、只读 URI；`screen` rc=2 fail-closed 预期（`m_batch` 未冻结；段 3 A2 另开）；未触 82G 历史库、未触 OOS |
| C10 | A3 可复跑 + R1–R6 反例 | 复跑 `repro`（run1=run2 `b28f7bd4…` `identical=true`）；`counter` R1–R5（R1 含 `load_universe≡pit_universe` 且 ≠ 非 PIT、`pipeline_future_rows=[]`；R2 禁翻；R3 raise；R4 10 文件 0 写语句；R5 真实停牌 + 顺延弃单 + adj 对拍）；R6 copy gate；pytest 三文件 ≥29 passed |
| C11 | N2 附注闭环 | E9 证据命令完整无省略（`m-correction` 四分支）；R1/R4/R5 证据强度（落 §五附注核） |
| C12 | 独立性与结论 | 未采信 dev/守门人自证；结论口径 PASS / PASS_WITH_CAVEAT（列 CAVEAT）/ FAIL（列阻塞项）；文末独立性声明 |

## §五 交付物与验收

- `复核报告-SL-QA-168-R11独立复核-SL-DEV-069-SL2-panel检验管线组装-测试质量.md`（含 C1–C12 逐条证据 + Evidence Matrix + 结论 + 独立性声明，首屏真独立署名）；
- `DONE_SL-QA-168.md` + `_evidence/SL-QA-168/`（落 outbox `SL-QA-168.1/` 并同批导出流转根 `虚拟团队/流转/`）；
- 结论口径：PASS / PASS_WITH_CAVEAT（列 CAVEAT）/ FAIL（列阻塞项）。

*策略线守门人 派单 · 2027-01-01 · SL-494 · SL-QA-168（#5102）R11 复测轮（SL-DEV-069 .4）*
