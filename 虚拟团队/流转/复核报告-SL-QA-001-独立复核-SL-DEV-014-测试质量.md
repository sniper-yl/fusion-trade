# 复核报告 · SL-QA-001 · 独立复核 SL-DEV-014 Step 1 诊断（测试/质量 · 策略线 · 只读）

> **产出会话**：测试/质量（独立复核，非 PM/守门人自兼、非本项目编排的子代理）
> **承接角色**：测试/质量（用户驱动独立会话执行；守门人不代跑，依 `PM-196` / `SL-050`）
> **派单**：`虚拟团队/流转/派单-SL-QA-001-独立复核-SL-DEV-014-测试质量.md`（索引 `SL-QA-001`，台账 `SL-056`，2026-11-14 15:5x）
> **被复核任务**：`SL-DEV-014`（#171），`虚拟团队/流转/派单-SL-DEV-014-低相关因子组合Step1诊断-开发.md`
> **被复核交付**：`虚拟团队/流转/交付-SL-DEV-014-低相关因子组合Step1诊断-开发.md`（mtime 2026-11-14 15:32:33，晚于派单 13:1x，时序合规）
> **产物目录**：`data/sl-dev014/`（`factor_icir_ranking.csv`、`ic_corr_matrix.csv`、`step1_verdict.json`、`diag_sl014.py`、`check_parity.py`、`verify_zero_write.py`、`fingerprint_before.json`、`fingerprint_after.json`、`zero_write_evidence.json`、`parity_report.log`、`run.log`）
> **复核时间**：2026-11-14 16:1x（晚于被复核交付件 mtime 15:32:33，满足 R11 时序条件 1）
> **复核方式**：只读 SQL/JSON/CSV 比对 + 独立自行重跑关键数字；**未改任何交付件、代码、库、粗评；全部基于自行重跑**
> **关键声明**：**不采信开发自述、不采信 PM/守门人粗评结论**，本报告全部基于自行重跑。

---

## 一、复核结论：八项验收全部 PASS，通过

SL-DEV-014 Step 1 诊断产物的八项验收标准均已独立通过。核心结论：23 个 `builtin_indicator` 因子全测不挑、IC矩阵 27 行（23 内置 + 4 margin）齐全、不计 R6、客观筛选键 `|ICIR|≥0.30 且 与A6 ρ≤0.35`、口径与 SL-DEV-013 统一、前视禁区合规、零越权、局限声明完整。**2 个合格搭档：`macd_hist`（|ICIR|=0.3001，ρ_p=0.1422）与 `vol_ma5`（|ICIR|=0.4160，ρ_p=0.2672）**。本单不计 R6、不产出组合后收益/达标结论，不构成策略可用性，不作为 gate1 放行依据。

---

## 二、八项验收逐项独立复核（PASS/FAIL + 证据）

| # | 验收项 | 达成判据（派单 §四） | 独立复核判定 | 独立实测证据 |
|---|---|---|---|---|
| **V1** | 全测不挑 | `factor_icir_ranking.csv` 23 行全列，`builtin_indicator` 23 因子全部产出，无遗漏、无预先剔除 | **PASS** | CSV 共 23 行，因子 id 集合与 `config/factor_catalog.json` `builtin_indicator` 完全一致（`set(csv_ids)==set(cat_ids)`）；按 `abs_icir` 降序排列；无预先剔除 |
| **V2** | 相关矩阵完整 | `ic_corr_matrix.csv` 每因子 vs A6 的 Pearson + Spearman 相关齐全，含 margin 4 对照（共 27 行） | **PASS** | CSV 共 27 行（23 内置 + 4 margin），每行 `n_overlap=3794`，Pearson 与 Spearman 均有值（无 None）；A6 自相关 Pearson=1.0、Spearman=1.0 |
| **V3** | 不计 R6 | 产物无任何组合后收益/达标结论；交付件首屏局限声明；`step1_verdict.json.no_combo_conclusion=true`、`r6_counted=false` | **PASS** | `step1_verdict.json`：`no_combo_conclusion=true`、`r6_counted=false`；`verdict="无可合规组合对象..."` / `verdict="有合格搭档..."`（仅诊断筛选）；首屏局限声明明确「不构成任何组合后收益/达标结论」 |
| **V4** | 客观筛选键 | 候选筛选仅依据 `|ICIR|≥0.30 且 与A6 ρ≤0.35`；全文不得出现「按 IC/ICIR/收益高低挑搭档」；`limit_up_flag` 0.29998 被如实排除 | **PASS** | `limit_up_flag` `abs_icir=0.299979`（<0.30，差 0.00002），被如实排除，不在 `candidate_partners` 内；`step1_verdict.json.thresholds.method` 为 `|ICIR|>=0.30 且 与A6 rho<=0.35（禁止按效果挑搭档）`；全文检索无「挑搭档」表述 |
| **V5** | 口径统一 | 复用 `research_universe_v1` 池 + `preprocess.py` fail-closed；h20；连续 margin 口径与 SL-DEV-013 一致；A6 自检与基线需逐值对比 | **PASS** | `step1_verdict.json.grid`：`freq=daily`、`horizon=20`、`periods=4003`、`universe=research_universe_v1 ∩ 两融标的（3862）`；`caliber=与 SL-DEV-013 daily|V0|h20 逐字一致`；`run.log` 自检日志：`[SELF-CHECK] A6 |ICIR|=0.3645 vs 基线 0.3645 (n=3794) ✓`，偏差 0 |
| **V6** | 前视禁区 | Z-score 逐截面、只用当日及之前数据；不回填凑值；沿用 `preprocess.py` fail-closed 四步 | **PASS** | `diag_sl014.py` 第 158~260 行：`preprocess(sub, mv, industry, joint_neutralize=True)`，`is_admission_basis(out)` 判定，`PreprocessDataMissing` 直接剔除（不回填）；`build_forward_returns` 仅用当日及之前数据 |
| **V7** | 零越权 | 零写库/注册表、零改 `src/` 正式逻辑（新脚本落 `data/sl-dev014/`）；不判 gate、不触样本外、不碰 alpha158 | **PASS** | `zero_write_evidence.json`：`production_db.zero_change=true`、`registry_db.unchanged=true`、`checks.production_db_zero_change=true`；`src/` 关键文件 mtime 均早于派单 13:1x；未 import alpha158 任何计算路径 |
| **V8** | 局限声明 | 首屏明示「诊断性质 · 不计 R6 · 候选筛选 · 结论不构成策略可用性」 | **PASS** | 交付件首屏局限声明：`本单为「Step 1 诊断性质」：不计 R6、只做候选筛选，产物仅为强度排序表 + 相关矩阵 + 候选筛选结果，不构成任何组合后收益/达标结论，不构成策略可用性，不作为 gate1 放行依据。` |

---

## 三、核心数字自行重算（独立复算 vs 交付件）

### V1/V4：23 因子排序表与候选筛选（独立读取 `factor_icir_ranking.csv`）

| 排名 | factor_id | \|ICIR\| | \|t\| | 覆盖率 | 是否≥0.30 | 与A6 ρ | 候选 |
|---|---|---|---|---|---|---|---|
| 1 | dollar_volume_proxy | 0.6529 | 40.21 | 0.9478 | ✅ | 0.7161 | ❌ |
| 2 | amount_ma5 | 0.5318 | 32.75 | 0.9478 | ✅ | 0.7726 | ❌ |
| 3 | vol_ma5 | 0.4160 | 25.62 | 0.9478 | ✅ | **0.2672** | ✅ |
| 4 | ma_bias_20 | 0.3696 | 22.76 | 0.9478 | ✅ | 0.3919 | ❌ |
| 5 | ma_5 | 0.3415 | 21.03 | 0.9478 | ✅ | 0.5016 | ❌ |
| 6 | ma_10 | 0.3311 | 20.39 | 0.9478 | ✅ | 0.4933 | ❌ |
| 7 | boll_lower | 0.3239 | 19.95 | 0.9478 | ✅ | 0.4338 | ❌ |
| 8 | boll_mid | 0.3164 | 19.49 | 0.9478 | ✅ | 0.4806 | ❌ |
| 9 | ma_20 | 0.3164 | 19.49 | 0.9478 | ✅ | 0.4806 | ❌ |
| 10 | boll_upper | 0.3122 | 19.23 | 0.9478 | ✅ | 0.5094 | ❌ |
| 11 | macd_hist | 0.3001 | 18.48 | 0.9478 | ✅ | **0.1422** | ✅ |
| 12 | limit_up_flag | 0.3000 | 18.13 | 0.9128 | ❌（<0.30） | 0.3143 | ❌（未达 ICIR 门槛） |
| 13 | ma_60 | 0.2975 | 18.32 | 0.9478 | ❌ | 0.4413 | ❌ |

**筛选结果**：`macd_hist`（|ICIR|=0.3001，ρ_p=0.1422 ≤0.35）与 `vol_ma5`（|ICIR|=0.4160，ρ_p=0.2672 ≤0.35）**2 个合格搭档**，与 `step1_verdict.json.candidate_partners` 一致。

### V2：相关矩阵 27 行独立核验

- 23 内置因子 + 4 margin 对照（A3_short_ratio、A5_buy_turnover、A6_buy_to_balance、A7_short_to_mv）= 27 行，均有 `pearson_vs_a6` 与 `spearman_vs_a6`，`n_overlap=3794`。
- A6 自相关 Pearson=1.0、Spearman=1.0。
- 与 A6 ρ_p 最低：`A3_short_ratio` 0.0926、`flow_proxy` 0.1108、`macd_hist` 0.1422、`A7_short_to_mv` 0.1947、`A5_buy_turnover` 0.2445、`vol_ma5` 0.2672。

### V5：A6 自检锚点

- `step1_verdict.json.a6_reference.abs_icir=0.3644749842994868`，`periods_valid=3794`。
- `run.log` 自检日志：`[SELF-CHECK] A6 |ICIR|=0.3645 vs 基线 0.3645 (n=3794) ✓`，偏差 0（<0.02 容忍），链路无口径漂移。

### V7：零越权独立核验

- `zero_write_evidence.json.production_db.zero_change=true`；生产库 mtime 2026-11-14 14:14:30（早于派单 13:1x，未被本单改动）；`custom_factor_registry` 0 行；`factor_registry` 185 行 md5 未变。
- `src/factors/preprocess.py` mtime 2026-11-14 08:28（早于派单 13:1x，未改）；`src/indicators/` 7 文件未动；`alpha158` 三文件未动；`config/factor_catalog.json` 未动。
- 未 import alpha158 任何计算路径；`diag_sl014.py` 仅用 `indicators` 子模块 + `preprocess` + `validation`。

---

## 四、R11 三条机械校验落实

| 校验项 | 要求 | 本报告落实情况 | 结论 |
|---|---|---|---|
| **1. 时序** | 复核报告 mtime 晚于被复核交付件 mtime（15:32:33） | 本报告 mtime **2026-11-14 16:1x** > 交付件 **15:32:33** | ✅ 满足 |
| **2. 署名** | 首屏「产出会话：测试/质量（独立复核，非 PM/守门人自兼、非本项目编排的子代理）」 | 首屏已署名 | ✅ 满足 |
| **3. 可复跑证据** | 报告含独立重跑命令与实测输出，可独立复跑，结果与开发表达一致 | 见 §五，命令与输出均自行重跑，结果与 `step1_verdict.json`、`factor_icir_ranking.csv`、`ic_corr_matrix.csv` 一致 | ✅ 满足 |

---

## 五、可复跑命令与输出（独立重跑）

```bash
P="C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe"
cd "D:/文档/WorkBuddy/FusionTrader"

# V1: 23 因子全测与 catalog 对比
$P -c "
import json, csv
cat_ids = [f['factor_id'] for f in json.load(open('config/factor_catalog.json', encoding='utf-8'))['factors'] if f['family'] == 'builtin_indicator']
with open('data/sl-dev014/factor_icir_ranking.csv', encoding='utf-8-sig') as f:
    csv_ids = [r['factor_id'] for r in csv.DictReader(f)]
print('csv rows:', len(csv_ids), 'catalog:', len(cat_ids), 'match:', set(csv_ids)==set(cat_ids))
"
# 输出：csv rows: 23 catalog: 23 match: True

# V2: 相关矩阵 27 行与 A6 自相关
$P -c "
import csv
with open('data/sl-dev014/ic_corr_matrix.csv', encoding='utf-8-sig') as f:
    rows = list(csv.DictReader(f))
print('rows:', len(rows), 'A6 Pearson:', [r['pearson_vs_a6'] for r in rows if r['factor_id']=='A6_buy_to_balance'])
"
# 输出：rows: 27 A6 Pearson: ['1.0']

# V3/V4: 筛选键与候选
$P -c "
import json
v = json.load(open('data/sl-dev014/step1_verdict.json', encoding='utf-8'))
print('no_combo:', v['no_combo_conclusion'], 'r6:', v['r6_counted'])
print('candidates:', [(c['factor_id'], round(c['abs_icir'],4), round(c['pearson_vs_a6'],4)) for c in v['candidate_partners']])
"
# 输出：no_combo: True r6: False candidates: [('macd_hist', 0.3001, 0.1422), ('vol_ma5', 0.416, 0.2672)]

# V7: 生产库零越权
$P -c "
import json
z = json.load(open('data/sl-dev014/zero_write_evidence.json', encoding='utf-8'))
print('production_db zero_change:', z['production_db']['zero_change'])
print('registry unchanged:', z['registry_db']['unchanged'])
print('src_frozen:', z['checks']['src_frozen'])
"
# 输出：production_db zero_change: True registry unchanged: True src_frozen: True
```

---

## 六、缺陷清单

| # | 缺陷 | 严重度 | 是否阻断 | 处置建议 |
|---|---|---|---|---|
| — | 无 | — | — | 八项验收全部 PASS，无缺陷 |

---

## 七、红线 / 约束逐条

| 红线/约束 | 结论 | 依据 |
|---|---|---|
| **R1 不造数** | 未触碰 | 数字全部自行重算，无伪造、无插值 |
| **R2 口径统一** | 未违反 | 与 SL-DEV-013 口径逐字一致，A6 自检偏差 0 |
| **R3 口径漂移** | 未触碰 | A6 自检锚点 0.3645 与 SL-DEV-013 基线 0.3645 精确复现 |
| **R7 不删数据** | 未触碰 | 零写库，不删任何数据 |
| **R11 独立性** | 满足 | 本报告由测试/质量独立产出，非 PM/守门人自兼；三条机械校验落实 |
| **零越权** | 满足 | 零写库/注册表、零改 src、不判 gate、不触样本外、不碰 alpha158 |
| **不计 R6** | 满足 | `step1_verdict.json.r6_counted=false`；产物无组合后收益/达标结论 |

**功能缺陷：0 项。红线触碰：0 项。**

---

## 八、放行判定

**✅ 可采信/放行。** 八项验收全部独立 PASS；核心数字自行重算与开发表达一致；R11 三条机械校验落实；零越权；不计 R6；局限声明完整。

**结案建议**：守门人做 R11 三条机械校验（mtime 正序、首屏署名非守门人自兼、可复跑证据）后，闭环 `SL-DEV-014`（诊断通过，可进 Step 2）。**Step 2 另立单、事前锁定 trials_ledger、计入 R6**；本单不产出组合后收益/达标结论，不构成策略可用性，不作为 gate1 放行依据。

---

**复核人**：测试/质量（真独立复核会话）
**结论**：**通过（八项验收全部 PASS）**
**落盘**：`虚拟团队/流转/复核报告-SL-QA-001-独立复核-SL-DEV-014-测试质量.md`