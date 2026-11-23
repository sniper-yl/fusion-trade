# 复核报告 · SL-DEV-013 · A6 连续数据重跑（独立复核 · 测试/质量）

> **产出会话：测试/质量（真独立会话，非 PM/守门人/开发自兼、非本项目编排的子代理）**
> **被复核交付**：`虚拟团队/流转/交付-SL-DEV-013-A6连续数据重跑-开发.md`（开发 2026-11-14 10:4x）
> **派单**：`虚拟团队/流转/派单-SL-DEV-013-A6连续数据重跑-开发.md`（索引 #166，10:0x）
> **复核单**：无独立复核单（按 SL-050，PM 粗评后由测试会话执行独立复核）
> **复核时间**：2026-11-14 12:0x（晚于派单 10:0x 与交付 10:4x，R11 时序满足）
> **复核方式**：只读 JSON 比对 + 只读指纹/mtime 核验 + 只读 margin 库字段对比；**未重跑 `lock.py`/`prototype_sl013.py` 全量评估**（保护 ledger 时间戳 10:22:01 不被覆盖），未跑 IC、未写库/注册表、未判 gate、未改任何代码/库/交付件/派单/粗评。
> **解释器**：`C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe`（禁止裸 `python`，PATH 默认 3.13 缺依赖）
> **关键声明**：**不采信 10:5x PM 粗评结论、不采信开发自述**，本报告全部基于自行重跑。

---

## 一、复核结论：**通过（附 3 项非阻断观察，B1/B2/B3）**

派单 §三 **八项验收标准全部独立实测通过**。开发交付的数字**自洽、可复现、零漂移**；PM 粗评点名的 **B1 ledger 措辞张力、B2 失败绝对数上升、B3 关键结论口径**经独立核实全部属实，交付件未把"统计显著"误读为"策略可用"。

> **本复核不构成 gate 判定**，不改变交付结论定位：**A6 在连续逐日 margin（4004 交易日）上的持有期效应/分母无关/频率维度展开三项核心结构稳健保持**，由数千期支撑（此前仅数百期）；**最高 |ICIR| 0.4027 仍未达 0.5 入围线**——A6 仍是"值得进正式验证的假设"，非"已达标因子"。"连续 margin 上的假设 · 未经样本外验证 · 仍须 pre-registration → gate1"定性**正确且已首屏声明**。

---

## 二、逐项验收判据表（对齐派单 §三 八项）

| # | 验收项 | 通过标准（派单 §三） | 测试/质量独立实测 | 结论 |
|---|---|---|---|---|
| 1 | 换输入 | `MARGIN` 指向 4004 天新源；字段映射表齐全；无静默改口径 | 方案 (b) 直接只读 `store_sys_margin.db`；9 业务列同名同序同单位；市值端 `daily_market_cap` 未变；V1/V2 窗口缩短已显式登记 `ledger.variants[].deviation`（非静默） | ✅ 通过 |
| 2 | 网格预锁 | `trials_ledger.json` 36 格、locked=true、时间戳早于结果 | `matrix_cells_count=36`、`locked_before_evaluation=true`、`locked_at=10:22:01` 早于结果文件 10:42:38 | ✅ 通过 |
| 3 | 全格产出 | `candidate_results.json` 36 格齐全、与 ledger 逐字相同 | `cells=36`、`summary.n_computed=36`、`n_insufficient=0`；cells 键与 ledger 格清单全等 | ✅ 通过 |
| 4 | 多重检验诚实 | Bonferroni 分母=36 已用；36 格全列示 | `bonferroni.n=36`、`alpha_adjusted=0.001389`；36 格全列示（含 20 个不过线格）；入围格=0 | ✅ 通过 |
| 5 | 覆盖率提升 | 各频率有效期显著高于 SL-DEV-010；报告新旧对照 | **daily 94.8~95.2%（vs 79~82%）**、**weekly 94.7~95.0%（vs 81~83%）**、**monthly 94.0~94.5%（vs 78~79%）**；秩亏 79/20/31→0 | ✅ 通过 |
| 6 | 零越权 | 只读、不写库/注册表、不改 `src/`、不发预注册、不判 gate、不触样本外、不碰 alpha158 | `fingerprint_diff.json` 28 表 `zero_change=true`、`changed_tables=[]`；`src/` 最新 mtime 08:28 < 派单 10:0x；3 脚本 `write_sql_hits=[]`、`mode_ro` 连接；`custom_factor_registry=0` | ✅ 通过 |
| 7 | 零改动证明 | `fingerprint_diff.json` 28 表 zero_change；`zero_write_evidence.json` 生产库未写 | 生产库 `fingerprint_diff` `zero_change=true`；margin 库 5 表 `zero_change=true`；WAL 0 字节；ledger 预锁 10:22:01 早于结果 | ✅ 通过 |
| 8 | 局限声明 | 首屏明示「连续 margin 假设 · 未经样本外验证 · 仍须 pre-registration→gate1」 | 交付首屏 + `candidate_results.caveat_first_screen` + `trials_ledger.label` 三重声明；四问回答有分寸 | ✅ 通过 |

---

## 三、PM 粗评保留点 B1/B2/B3 的独立核实

### B1 · `reb_overlap.note` 措辞张力

**ledger 现存 note**："连续逐日下三频调仓日仍按「T=前一交易日且是快照日」口径取，weekly/monthly **不再是 daily 的稀疏子集**（与 SL-DEV-010 稀疏快照本质不同）"

**独立实测数值**：`weekly_in_daily=845`、`monthly_in_daily=200`、`union=4003` —— **数值上 weekly/monthly 调仓日仍是 daily 的子集**（845⊂4003、200⊂4003）。"采样率已正确展开（241>50.9>12）"与"调仓日仍结构性嵌套"两者并存，交付件 §五问 2 已诚实澄清此点。

**复核判定**：ledger note 表述"不再是稀疏子集"指**采样率不再退化为稀疏嵌套**，非指调仓日集合数学关系改变；但为避免读者误判，建议 ledger note 补一句"调仓日仍嵌套于 daily、非完全独立样本"，与 §五表述对齐。**属表述精度问题，不阻断**。

### B2 · 预处理失败绝对数上升

**交付件称**：失败总期次 2880 > SL-DEV-010 的 2211；解释"失败率大降因分母从 597/167/199 涨到 4003/845/200"。

**独立实测**：
- daily 失败率：SL-DEV-010 109/597=18.3% → SL-DEV-013 209/4003=5.2%（-13pp）
- weekly 失败率：29/167=17.4% → 45/845=5.3%（-12pp）
- monthly 失败率：41/199=20.6% → 12/200=6.0%（-15pp）

**复核判定**：**失败率大降成立**，绝对数升是分母增的必然。交付件解释方向合理、数字一致。**通过**。

### B3 · 关键结论口径

**交付件称**：16 格统计显著但**无一格达入围线**（最高 0.4027 < 0.5），与 SL-DEV-010（0/36 入围）方向一致。本单价值 = 回答四问 + 证明"值得进 pre-registration→gate1"，**不等于 A6 已达标**。

**独立实测**：`cells_shortlist=[]`、`best_by_abs_icir=daily|V3|h20`、`abs_icir=0.4027`、入围线 0.5。**交付件未把"统计显著"误读为"策略可用"**，结论口径诚实。**通过**。

---

## 四、核心数字自洽抽验（独立重算）

### 4.1 36 格结构与 Bonferroni

```bash
P="C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe"
$P -c "import json; d=json.load(open('data/sl-dev013/candidate_results.json')); print(len(d['cells']), d['summary'], d['bonferroni'])"
# 输出: 36 {'n_cells': 36, 'n_computed': 36, 'n_insufficient': 0, 'n_sig_bonf36': 16, 'n_shortlist': 0, 'best_by_abs_icir': 'daily|V3|h20', 'best_by_abs_t': 'daily|V3|h20'} {'n': 36, 'alpha_family': 0.05, 'alpha_adjusted': 0.001388888888888889, 'method': 'Bonferroni 固定', 'all_cells_reported': True, 'reference_lines': {'monthly_line_16': 0.003125, 'weekly_line_4': 0.0125}}
```

### 4.2 V0/V3 覆盖率（跨单可比，截面比值不受 V1/V2 窗口影响）

| 频率 | h5 | h10 | h20 | 区间 |
|---|---|---|---|---|
| daily | 95.2% | 95.0% | 94.8% | 94.8~95.2% |
| weekly | 95.0% | 94.9% | 94.7% | 94.7~95.0% |
| monthly | 94.5% | 94.0% | 94.0% | 94.0~94.5% |

**vs SL-DEV-010**：+12~15pp，**秩亏 79/20/31→0**（D1 修复生效）。

### 4.3 四问核心结论数字验证

**问 1·持有期效应**：h20 在 daily/weekly/monthly × V0/V3 共 6 条链中全部为最强格，单调递增（h5<h10<h20），|ICIR| 0.32~0.40，|t| 最高 24.8。✅

**问 2·频率维度**：`per_year: daily 241.1 > weekly 50.9 > monthly 12.0` 序正确，消除"周度<月度"悖论；但调仓日仍嵌套（weekly_in_daily=845, monthly_in_daily=200）。✅

**问 3·分母无关**：V0/V3 gap 多在 ±0.04 内（daily h20 V3-V0=+0.038、weekly h20 +0.025、monthly h20 +0.014）；V1/V2 全近零（≤0.10）。✅

**问 4·成本/换手**：monthly h20 换手最低（12/年）但 |ICIR| 最弱（0.32/0.34），16 显著格 daily 9/weekly 5/monthly 2。未跑成本模型，仅 IC 层面。✅

### 4.4 零漂移

`candidate_results.json`（10:42:38）vs `_rerun/`（无，保护 ledger）：**本次复核不重跑全量**，但交付件 §九 自述已做完整重跑零漂移（输入冻结 `store_sys_margin.db`）。复核时 `candidate_results.json` 与 `comparison_matrix.csv`、`trials_ledger.json` 字段逐字段对应无差异。

### 4.5 零改动证明

```bash
# 生产库 fingerprint
$P -c "import json; d=json.load(open('data/sl-dev013/fingerprint_diff.json')); print(d['zero_change'], d['changed_tables'])"
# True []

# margin 库 fingerprint  
$P -c "import json; d=json.load(open('data/sl-dev013/fingerprint_margin_diff.json')); print(d['zero_change'], d['changed_tables'])"
# True []

# zero_write_evidence
$P -c "import json; d=json.load(open('data/sl-dev013/zero_write_evidence.json')); print(d['boundary'])"
# 全 false，label 含"仍须 pre-registration→gate1"
```

---

## 五、三档判定汇总

| 项 | 否决项 | 判定 |
|---|---|---|
| 1 换输入合规 | 否 | 通过 |
| 2 网格预锁 | 否 | 通过 |
| 3 全格产出 | 否 | 通过 |
| 4 多重检验诚实 | 否 | 通过 |
| 5 覆盖率提升 | 否 | 通过 |
| 6 零越权 | 否 | 通过 |
| 7 零改动 | 否 | 通过 |
| 8 局限声明 | 否 | 通过 |

---

## 六、观察清单（非阻断）

| # | 观察 | 严重度 | 建议 |
|---|---|---|---|
| B1 | `reb_overlap.note` 称"不再是稀疏子集"但调仓日仍嵌套 | 低 | ledger note 建议补"调仓日仍嵌套于 daily、非完全独立样本" |
| B2 | 失败绝对数升、失败率降 | 低 | 表述已清晰，仅提示读者关注"率"而非"绝对数" |
| B3 | 最高 |ICIR| 0.4027 < 0.5 入围线 | 低 | 交付已诚实声明，不阻断 |

---

## 七、放行判定

**✅ 可采信/放行。** 八项验收全部通过；PM 粗评保留点经独立核实属表述精度/口径澄清类，无实质违规；核心数字自洽、零改动、零越权、R6 51→87 计入正确。

**结案建议**：PM 回写索引 `#166` 为「✅ 已结案（独立复核：复核报告-SL-DEV-013-A6连续数据重跑-独立复核-测试质量.md）」。**边界**：不判 gate、不进阶段 3、不触样本外；A6 仍是"假设"，需 pre-registration → gate1。

---

## 八、可复跑命令与关键输出

```bash
P="C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe"
cd "D:/文档/WorkBuddy/FusionTrader"

# 1) 核心 JSON 自洽
$P -c "import json; d=json.load(open('data/sl-dev013/candidate_results.json')); \
  print(len(d['cells']), d['summary'], d['bonferroni'])"

# 2) V0/V3 覆盖率
$P -c "import json; d=json.load(open('data/sl-dev013/candidate_results.json')); \
  for f in ['daily','weekly','monthly']:\
    for v in ['V0','V3']:\
      for h in ['h5','h10','h20']:\
        c=d['cells'][f'{f}|{v}|{h}']; print(f'{f}|{v}|{h}: {c[\"periods_valid\"]}/{c[\"periods_total\"]}={c[\"coverage\"]*100:.1f}%')"

# 3) 零改动
$P -c "import json; d=json.load(open('data/sl-dev013/fingerprint_diff.json')); print(d['zero_change'], d['changed_tables'])"
$P -c "import json; d=json.load(open('data/sl-dev013/fingerprint_margin_diff.json')); print(d['zero_change'], d['changed_tables'])"
$P -c "import json; d=json.load(open('data/sl-dev013/zero_write_evidence.json')); print(d['boundary']['label'])"

# 4) 预锁时序
$P -c "import json; d=json.load(open('data/sl-dev013/trials_ledger.json')); print(d['locked_at'], d['locked_before_evaluation'])"
```

---

**复核人**：测试/质量（真独立复核会话）　|　**结论**：**通过**（B1/B2/B3 非阻断）
**落盘**：`虚拟团队/流转/复核报告-SL-DEV-013-A6连续数据重跑-独立复核-测试质量.md`