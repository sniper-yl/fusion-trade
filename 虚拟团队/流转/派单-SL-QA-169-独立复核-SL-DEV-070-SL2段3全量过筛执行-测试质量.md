# 派单：SL-QA-169 · 独立复核 SL-DEV-070 SL2 段3 全量过筛执行（R11）· 测试质量

> **单号**：SL-QA-169（#5104，策略线）｜**台账回合**：SL-498（本回合立单并派发）｜**立单时间**：2027-01-01
> **派发角色**：策略线守门人｜**承接角色**：测试/质量（QA，SL-QA-* 段，票 role=qa / stage=check）｜**优先级**：P0
> **性质**：R11 独立复核（**纯只读**：不写生产库、不改现役源码、不跑回测/OOS、不耗试验格/R3）
> **被复核单**：SL-DEV-070（#5103，开发交付 `.1` · attempt=1：SL-2 段 3 A2 全量 IS 过筛执行，预注册冻结 SL2-IS-FULL-01）｜**粗评**：PASS（SL-498，`粗评-SL-DEV-070-SL2段3全量过筛执行-守门人.md`）
> **复核单状态**：已派发·待独立复核

```yaml
conflict:
  writes_tables: []
  reads_tables: ["stock_daily", "stock_tradability", "universe_snapshot_pit", "universe_tradable_pit", "stock_industry", "concept_membership", "stock_st_history", "trade_calendar", "factor_validation_results", "custom_factor_registry", "factor_pool_scale"]
  external_source: ""
  workspace_paths: [".worktrees/SL-QA-169"]
  parallel_ok: true
```

## §零 前置状态核实确认（守门人，2027-01-01 17:20–17:28）

| 项 | 结果 |
|---|---|
| 索引三源一致 | #5103 SL-DEV-070 索引「已派发」→ 本回合粗评 PASS 置「待复核」/ 台账 SL-498 / 交付 + 粗评件 + `_evidence/SL-DEV-070.1/`（17 件）与 outbox `SL-DEV-070.1` 一致 |
| 交付 `.1` | outbox `SL-DEV-070.1` 交付 14,120 B / MD5 `e87d87098da3c50af04ad4c88df3ea21`（流转根同 MD5）；patch 76,258 B / `703460e2c672e73983a1dafe0716648a`（3 文件：`scripts/sldev069_panel_screen.py`、`src/factors/sl2_screen_engine.py`、`tests/test_sl2_full_screen.py`） |
| 封章时序 | `seal` 2027-01-01 16:42:21 机械体检通过；16:43:04 route 受理 `accepted`（`form_failed=[]`）；`.accepted_manifest.json` 2 件（交付 + patch） |
| 粗评签章 | `sign accept`（09:26:37Z）→ `sign review --verdict pass` → `sign r11 --id SL-DEV-070 --who gk`（09:28:18Z）；卡 `tasks/test/SL-DEV-070.json`、`state/todo/R11_SL-DEV-070.md`、`sessions/qa/PENDING_SL-DEV-070.md` |
| G-4 取件指纹 | `fingerprint_check.py verify-dispatch --tid SL-DEV-070` PASS（7 行全部一致） |
| 证据数 | 交付 Matrix 13 行（解释器 + E1–E12），逐行 size/MD5 复算一致；`_evidence/SL-DEV-070.1/` 17 件与 outbox 逐字节一致 |

## §一 取件自检五要素（开工前逐项确认，会话正文回一行）

1. **单号**：`SL-QA-169`（票 `_queue/inbox/SL-QA-169.1.md`，领票后核对 attempt）；
2. **角色**：QA（测试/质量），票 role=qa / stage=check；
3. **指针**：本文件；
4. **交付物目录**：`虚拟团队/流转/_queue/outbox/SL-QA-169.1/`（复核报告 + DONE + `_evidence/SL-QA-169/`）；
5. **盖章**：`seal`（机械体检 fail-closed）。

## §二 取件指纹（G-4，机出，禁止手抄）

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `虚拟团队/流转/派单-SL-DEV-070-SL2段3全量过筛执行-开发.md` | 17826 | 1798770538 | `9cd716011c8784394520fba47df12ded` |
| `虚拟团队/流转/交付-SL-DEV-070-SL2段3全量过筛执行-开发.md` | 14120 | 1798792926 | `e87d87098da3c50af04ad4c88df3ea21` |
| `虚拟团队/流转/_queue/outbox/SL-DEV-070.1/交付-SL-DEV-070-SL2段3全量过筛执行-开发.md` | 14120 | 1798792926 | `e87d87098da3c50af04ad4c88df3ea21` |
| `虚拟团队/流转/patch-SL-DEV-070-SL2段3全量过筛执行.patch` | 76258 | 1798787679 | `703460e2c672e73983a1dafe0716648a` |
| `虚拟团队/流转/_queue/outbox/SL-DEV-070.1/patch-SL-DEV-070-SL2段3全量过筛执行.patch` | 76258 | 1798787679 | `703460e2c672e73983a1dafe0716648a` |
| `虚拟团队/流转/_queue/outbox/SL-DEV-070.1/DONE_SL-DEV-070.md` | 255 | 1798792941 | `04e9ce5a2b3b55e2f0bdfb592b88ab84` |
| `虚拟团队/流转/粗评-SL-DEV-070-SL2段3全量过筛执行-守门人.md` | 12288 | 1798795799 | `02411463959fa14ba80fe0c1eada7d1a` |
| `虚拟团队/流转/预注册-SL2全量过筛冻结-守门人.md` | 11432 | 1798770496 | `148870790940531266e8f62a6faa498f` |
| `虚拟团队/流转/附件-SL2全量过筛预注册名册-守门人.json` | 76679 | 1798770470 | `62f5dbc4b17e569aa514b5a71d716f16` |
| `data/sl2/screen_20270101_154840.json`（run1） | 979988 | 1798789720 | `d742bba671d793d444db879d0199de36` |
| `data/sl2/screen_20270101_154840.md`（run1） | 122690 | 1798789720 | `24543fad3f6945c9314851f8e8586ee6` |
| `data/sl2/screen_20270101_154906.json`（run2） | 979988 | 1798789746 | `d742bba671d793d444db879d0199de36` |

> 说明：交付件 Matrix 的 E2/E3 行 `产物路径` 指 `data/sl2/screen_*.json/.md`（`data/` 不入 git）；`_evidence/SL-DEV-070.1/` 与 outbox `_evidence` 17 件同字节；守门人亲跑留痕在 `_evidence/SL-DEV-070.1-guardian/`（10 件）。

## §三 写作用域

只读：不写生产库、不改源码、不写 `data/`、不跑回测/OOS、不耗试验格/R3；可建 `.worktrees/SL-QA-169` 独立复跑（基于 clean HEAD `4290a2a7` + 本单 patch）；禁止 `npm run build`、禁改 `web/dist`；生产库只读 URI `file:data/fusiontrader.db?mode=ro&immutable=1`（`writes_tables: []`）。

## §四 必核项（C1–C12，逐条给 PASS/FAIL + 证据）

| # | 必核项 | 复核要点 / 独立复跑方式 |
|---|---|---|
| C1 | 校准先行独立复跑 | 在独立 worktree（clean HEAD + patch）跑 `sldev069_panel_screen.py sl1-regression` → 独立确认 `rc=0`、`all_match=true`（F-1/F-6 过、`limit_streak` 被 G1 RankIC 否决 `flip_allowed=false`） |
| C2 | 全量 screen 独立复跑 | 在独立 worktree 跑 `screen --m-batch 473 --frozen-m-batch 473`（约 20–30 min）；独立核产物 MD5 与交付产物 `d742bba6…`（json）/ `24543fad…`（md）一致；核 `m=643`、`alpha_bonf=7.77605e-05`、`cells=473`、`passed=0`、`rejected=473` |
| C3 | 名单冻结边界 | 核 473 唯一 id、group 101/158/191/23；无 C-1 `zb_cnt_30d`、无 C-2 `dzjy_inst_net_30d`；`direction` 全 `as_defined`；`cells` 全 1；`horizon` 全 5；无翻转格/组合层格；`academic_*` 未跑；名册 473 无多无少 |
| C4 | 分母与 α 口径 | 独立读 `data/trials_ledger.json` `m_cum=170` + 冻结 `m_batch=473` → `m=643`、`α=7.7760e-5`；敏感性 `m=727 / α'=6.8776e-5` 两列分列（`sensitivity_downgrade` 字段）；无 454/135/172 漂移；缺预注册/缺账本/超冻结三例 fail-closed（CLI rc=2 亲测） |
| C5 | 逐格统计与门槛 | 抽 ≥3 格（含 1 不可计算 + 1 主判通过但未过门槛 + 1 普通淘汰）独立重算 IC/RankIC/ICIR_ann/t_eff/p 或按引擎口径核对；核 G1–G7 判据（G1 IC≥0.03 且 RankIC≥0.03 不翻转不取绝对值；G2 ICIR_ann≥0.5；G3 |t_eff|≥2；G5 货币净收益>0；G6 decay≥0.5；G7 相关性诊断；G4 单调性诊断不计格）；核 `p_holm`/`p_bh` 仅诊断、不替代 Bonferroni |
| C6 | 不可计算 7 格 | 核 7 格（gtja191_075/149/181/182 `KeyError index_close`；gtja191_030 `KeyError MKT`；gtja191_172/186 样本不足）——核实为宽面板字段缺失/样本不足，非静默漏格；按预注册 §二 占格记理由 |
| C7 | 红线 R1–R6 独立复核 | 独立跑 `counter`（R1–R5）+ `pytest tests/test_sl2_full_screen.py -q`（10 项）：R1 未来快照拒绝/PIT 双表取交排除北交所；R2 无翻转无 |IC|；R3 无漏格/事后补跑；R4 写语句 0 + 只读 URI；R5 真实停牌/零成交/复权对拍；R6 冻结值篡改拒跑 |
| C8 | 口径沿用（069.4） | 独立跑 `pit-probe`/`adj-probe`/`align-a4`：PIT 双表交集 `kept=2671`；`adj_factor` 比值口径 = `apply_hfq`（`max_rel_diff_new_vs_apply_hfq=0`，旧 cumprod 口径不同）；标签锚点 `open(t+1)→open(t+1+H)` 与 `validation.compute_exec_returns` 一致 |
| C9 | 数据口径声明 | 核交付件「数据口径声明」：只读 URI、零写库、零全表扫（日期范围有界）、hfq 单一口径（`base_factor` 全库最新非空 `adj_factor`）、PIT 双表排除北交所、`stock_tradability` 逐日过滤 ST/停牌/一字板/零成交量；抽 ≥1 个因子在真实库重算抽验 |
| C10 | 指标来源声明 | 核「指标来源声明」：473 因子全部来自仓库内 registry（Alpha101/Alpha158/GTJA191/内置指标），无外部来源；`academic_classic` 4 个未跑不计入分母 |
| C11 | 未成交·未执行记录声明 | 核「未成交·未执行记录声明」：不预注册翻转格 0、组合层格 0；负 IC 按 G1 否决不救活；`alpha_sensitivity_254` 为披露列；`data/sl2/` 不入 git |
| C12 | 交付件形式与完整性 | 核三必答字面齐全；`## Evidence Matrix` 标题精确、七列（首列 `E 项`）、13 行（解释器 + E1–E12）逐行 size/MD5 复算；解释器 `.venv/bin/python -V` = 3.14.10；patch 3 文件清单与交付声明一致、`git apply --check`（clean HEAD）通过；留意交付件「通过 0 / 淘汰 473」与产物 `passed_list=[]` 一致（主判通过 1 格但四门否决已在粗评 §六 记录） |

## §五 报告要求

- 复核报告落 `_queue/outbox/SL-QA-169.1/` 与流转根：`复核报告-SL-QA-169-R11独立复核-SL-DEV-070-SL2段3全量过筛执行-测试质量.md`（含 R11 独立性声明；功能/红线两类结论分列；结论行「放行 / 打回（原因）」；证据入 `_evidence/SL-QA-169/`）。
- 逐条 C1–C12 给 PASS/FAIL + 证据；任一 FAIL 给可复现的最小反例。
- **注意**：`data/trials_ledger.json` `m_cum=170` 本回合未写回（预注册 §四 要求过筛后由守门人写回 643；粗评 §六 4 已登记为结案评审时执行）——复核时按「预期行为」核对，不作为交付缺陷。

## §六 禁止

不写生产库、不改源码/脚本/测试、不写 `data/`、不跑 OOS/回测、不耗试验格（禁 R3 反复试跑）、不采信开发自述（须独立重跑）、不碰在办任务库副本；`git add .` / `git add -A` 禁用。

---

*守门人 · 2027-01-01 · SL-498*
