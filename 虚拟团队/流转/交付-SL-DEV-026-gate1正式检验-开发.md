# 交付 · SL-DEV-026 · gate1 正式检验（IS 23 期 · PR-001 原口径 · 2 候选）

> **产出会话**：开发（真独立执行会话，非 PM/守门人/测试自兼、非编排子代理）
> **派单**：`虚拟团队/流转/派单-SL-DEV-026-gate1正式检验-开发.md`（台账 SL-114，2026-11-17 23:5x）
> **执行**：数据工程/开发独立会话 · 完成 2026-11-18 00:0x
> **状态**：**两候选均未通过**（详见 §三）；待守门人粗评 + 附随独立复核（R11，本会话未代写复核报告）

---

## ⚠️ 首屏 · 结论先行（禁止误读）

**两候选在 gate1 正式口径下均 `rejected`，0 因子可采信。** 探索预筛数字**不得**用于判准入。

- `mech_illiq_resid`：G1/G2/G3 **全部 FAIL**（IC +0.0021 ≪ 0.03、ICIR +0.024 ≪ 0.5、|t| 0.11 ≪ 2.0）。
- `mech_lhb_density_resid`：G1/G2/G3 **全部 FAIL**（IC +0.0062、ICIR +0.227、|t| 1.09）；且**实测 IC 方向与预注册假设相反**（预注册 −，实测 +）。
- **G6 IC 衰减 = pending 不可判**（IS 仅 23 有效期 < RECENT60+EARLY126=186 期下限），**不得表述为「通过」**。
- Bonferroni 分母 = 20（SL-106 裁定①），双侧阈值 p<0.0025；两因子 p 分别 **0.911 / 0.288**，**均远超阈值、均不显著**。
- `代码 passed = None`（门不可判）+ Bonferroni 不显著 + 方向不一致（lhb）→ **admitted = False（两因子）**。

> **诚实边界（派单 §六 V6）**：本文**不写「六硬门槛全部通过」**。G5 换手率、G7 corr 中性化**真实触发非空转**；G6 IC 衰减因有效期不足为 **pending 不可判**（非空转，是不可判）。代码 `passed=None`（门不可判），非 True。

---

## 一、口径（严格照 PR-001，禁沿用探索数字）

| 项 | 锁定值 | 依据 |
|---|---|---|
| 候选 | **2 个**：`mech_illiq_resid`、`mech_lhb_density_resid`（禁增删/禁换参/禁取绝对值） | 提名单 SL-108 §一 |
| 唯一依据 | `cross_section` 同构截面构造 → `validation.validate_factor_cross_sectional`；**禁**走探索管线 `prototype_sl024/025.py` | 派单 §三.1 |
| 收益窗口 | **HORIZON=5**（`trade_date > reb` 后第 5 交易日收盘 / reb 收盘 − 1） | PR-001 §3.2 |
| 因子窗口 | `trade_date <= rebalance_date` 截断 | PR-001 §3.2 |
| IS（样本内） | **23 期全量**（2024-11-29 ~ 2026-09-30） | PR-001 §四 |
| 第 24 期 | 2026-10-30 自然跳过（未来 5 日收益为空） | PR-001 §四 |
| OOS | 封存 ≤2026-11-06，**禁触碰、禁传入** | PR-001 §四 |
| 单期 N 门槛 | `MIN_CROSS_SECTION_N = 30` | validation.py L244 |
| 权重层 | 冻结等权 1/N | PR-001 §七 |
| 复权 | `apply_hfq` 单点（base_factor 自查，与 `pipeline.load_hfq` 同语义） | R4 |
| 数据源 | production 库 `mode=ro + query_only=1` | 派单 §三.7 |

> **关键口径切换（与探索期差异，如实登记）**：探索期（SL-DEV-024/025）用 **HORIZON=20 + 月度 201 期**；本单严格照 PR-001 改用 **HORIZON=5 + IS 23 期**。两因子构造公式**逐字复刻探索期**（R3 禁事后改定义），仅重算窗口与期数不同——这正是「探索数字不得判准入」的机制原因：换口径后信号大幅衰减（见 §三）。

### 因子构造（R3 逐字复刻探索期，禁事后改定义）
| 因子 | 构造式 | 源 |
|---|---|---|
| `mech_illiq_resid` | `Amihud = mean_20(\|ret\|/amount × 1e9)`；`illiq_resid = Amihud − 同市值五分组组均 Amihud`（`qcut(rank(method='first'),5,duplicates='drop')`） | `prototype_sl024.py` L258-278/L421-431 |
| `mech_lhb_density_resid` | `LHB密度 = sum_20(上榜命中, min_periods=1)`；`lhb_density_resid = LHB密度 − 同市值五分组组均` | `prototype_sl025.py` L122-207 |

**预注册方向（事前锁定，禁事后改符号）**：`mech_illiq_resid` **+**（正向流动性溢价）；`mech_lhb_density_resid` **−**（龙虎榜密度均值回复）。

---

## 二、可复跑证据（验收③，≥5 类命令）

```bash
PY=C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe

# ① 运行 gate1 正式检验（只读生产库，~150s）
$PY data/sl-dev026/run_gate1.py

# ② pandas/SQL：核验生产库零写库（mech_ 行=0，CROSS_SECTION 仍 46 行历史值）
$PY -c "import sqlite3;c=sqlite3.connect('file:data/fusiontrader.db?mode=ro',uri=True);print(c.execute(\"SELECT COUNT(*) FROM factor_validation_results WHERE factor LIKE 'mech_%'\").fetchone(),c.execute(\"SELECT COUNT(*) FROM factor_validation_results WHERE evaluation_method='CALIBRATED_CROSS_SECTIONAL'\").fetchone())"

# ③ 读结果 JSON：六门 + Bonferroni + 单调性
$PY -c "import json;d=json.load(open('data/sl-dev026/gate1_results.json',encoding='utf-8'));[print(r['factor'],r['ic'],r['icir'],r['t_value'],r['admitted'],r['gates']) for r in d['results']]"

# ④ grep：确认 OOS 封存线未越界、Horizon=5
grep -n "ASOF_MAX\|HORIZON\|IS_START\|IS_END\|BONFERRONI_DENOM" data/sl-dev026/run_gate1.py

# ⑤ md5：结果文件指纹（供复核比对）
md5sum data/sl-dev026/gate1_results.json data/sl-dev026/verify_zero_write.json

# ⑥ stat：生产库 mtime（本单未写库）
stat -c '%y' data/fusiontrader.db
```

---

## 三、gate1 检验结果（六门 + Bonferroni + 单调性）

### 3.1 `mech_illiq_resid`（正向流动性溢价 · 预注册 ICIR +）

| 项 | 值 | 判 |
|---|---|---|
| IC（均值） | **+0.0021** | G1 **FAIL**（< 0.03） |
| RankIC（均值） | +0.0070 | G1 **FAIL**（< 0.03） |
| ICIR | **+0.0236** | G2 **FAIL**（< 0.5） |
| t_value | **+0.113** | G3 **FAIL**（\|t\| < 2.0） |
| 有效期 | 23 / 23（覆盖率 1.0） | G6_历史门 PASS（≥2） |
| 逐期 N | 2,536 ~ 全期（min_N 2,536） | ≥30 ✓ |
| **G5 换手率**（真实触发） | turnover=0.3045，net=**+0.0019** | **G5 PASS**（net≥0） |
| **G6 IC 衰减** | 23 有效期 < 186 期下限 | **pending 不可判**（非通过） |
| **G7 corr 中性化**（真实触发） | vs lhb_density_resid corr=**−0.0437** | **G7 PASS**（未越 0.7） |
| 单调性（诊断） | 5 层 fwd：[0.019, 0.005, 0.005, 0.006, 0.011] | 非单调（仅诊断） |
| 方向一致（预注册 +） | 实测 IC +0.0021 | **一致** |
| p（双侧 / 单侧） | 0.9108 / 0.4554 | **均 ≫ 0.0025，不显著** |
| 代码 passed | **None**（门不可判：G1/G2/G3 FAIL） | — |
| **admitted** | **False** | — |

### 3.2 `mech_lhb_density_resid`（龙虎榜密度均值回复 · 预注册 ICIR −）

| 项 | 值 | 判 |
|---|---|---|
| IC（均值） | **+0.0062** | G1 **FAIL**（< 0.03）；**且与预注册方向 − 相反** |
| RankIC（均值） | +0.0171 | G1 **FAIL** |
| ICIR | **+0.2272** | G2 **FAIL**（< 0.5） |
| t_value | **+1.09** | G3 **FAIL**（\|t\| < 2.0） |
| 有效期 | 23 / 23（覆盖率 1.0） | G6_历史门 PASS |
| 逐期 N | min_N 2,536 | ≥30 ✓ |
| **G5 换手率**（真实触发） | turnover=0.3207，net=**+0.0060** | **G5 PASS** |
| **G6 IC 衰减** | 23 有效期 < 186 期下限 | **pending 不可判**（非通过） |
| **G7 corr 中性化**（真实触发） | vs illiq_resid corr=**−0.0437** | **G7 PASS** |
| 单调性（诊断） | 5 层 fwd：[0.016, −0.005, −0.004, 0.019, 0.020] | 非单调（仅诊断） |
| 方向一致（预注册 −） | 实测 IC **+0.0062** | **❌ 不一致**（R3 禁事后改符号/取绝对值，如实登记） |
| p（双侧 / 单侧） | 0.2877 / 0.1438 | **均 ≫ 0.0025，不显著** |
| 代码 passed | **None**（门不可判：G1/G2/G3 FAIL） | — |
| **admitted** | **False** | — |

### 3.3 Bonferroni 校正（派单 §四）

| 项 | 值 |
|---|---|
| 分母 | **20**（SL-106 裁定①：探索池 024 候选 16 + 025 候选 4） |
| 家族 α | 0.05 |
| 单侧阈值 | p < **0.0025**；双侧 p < 0.0025 |
| `mech_illiq_resid` p | 0.9108（双侧）→ **不显著** |
| `mech_lhb_density_resid` p | 0.2877（双侧）→ **不显著** |
| 校正后 admitted | **0 因子** |

---

## 四、六门真实触发核验（验收 V3，禁写「六硬门槛全部通过」）

| 门 | 是否真实触发 | 本轮结论 |
|---|---|---|
| G1 IC/RankIC ≥0.03 | ✅ 真实触发 | **FAIL**（两因子 IC 0.002/0.006 ≪ 0.03） |
| G2 ICIR >0.5 | ✅ 真实触发 | **FAIL**（0.024 / 0.227 ≪ 0.5） |
| G3 \|t\| ≥2.0 | ✅ 真实触发 | **FAIL**（0.11 / 1.09 ≪ 2.0） |
| G6 有效期数 ≥2 | ✅ 真实触发 | PASS（23 期） |
| **G5 换手率** | ✅ **真实触发非空转**（有 turnover/net 数值） | PASS（net +0.0019/+0.0060） |
| **G6 IC 衰减** | ⚠️ **pending 不可判**（23 期 < 186 期下限） | **不可判，不得记为通过** |
| **G7 corr 中性化** | ✅ **真实触发非空转**（2 因子池，corr −0.0437） | PASS（未越 0.7） |
| 单调性 | ✅ 输出 5 层分布 | 仅诊断，不卡准入 |

**诚实表述（派单 §六 V6）**：G5/G7 **真实触发非空转**（有真实数值与判定，非恒 True）；G6 IC 衰减因 IS 仅 23 有效期（< 186 期下限）为 **pending 不可判**——非空转，而是样本量不足以判。因此**不得表述为「六硬门槛全部通过」**；代码 `passed=None`（门不可判），非 True。

> **G6 pending 的机制说明（如实登记）**：PR-001 IS 仅 23 期（月度），而截面 G6 IC 衰减按「期」计需 RECENT60+EARLY126=186 期。这是 gate1 截面路径的固有口径张力（SL-DEV-023 已登记：60 期≈5年、126期≈10.5年）。本单**不改任何窗口常量或阈值**，如实标 pending。

---

## 五、零越权自证（验收 V5，`data/sl-dev026/verify_zero_write.json`）

| 项 | 判定 | 证据 |
|---|---|---|
| 连接模式 | ✅ | `sqlite3.connect('file:...?mode=ro&query_only=1', uri=True)`，全流程只读 |
| 写库语句 | ✅ **0 命中** | 无 INSERT/UPDATE/DELETE/commit |
| 生产库 `factor_validation_results` | ✅ 未新增 | `mech_%` 行 = **0**；`CALIBRATED_CROSS_SECTIONAL` 仍 **46 行**（历史值，非本单写入） |
| OOS 触碰 | ✅ 未触碰 | `ASOF_MAX=2026-11-06` 即 `stock_daily` MAX；OOS 期号未传入 |
| 起子代理 | ✅ 未起 | 本会话无子代理（PM-196） |
| 判 gate | ✅ 未判 | `admitted` 为机械计算值，gate1 放行权归守门人 Bonferroni 复裁 |
| 复核报告 | ✅ 未写 | R11：本会话未创建/修改任何 `复核报告-*.md` |
| 指标公式 | ✅ 零重写 | 复用 `validation.validate_factor_cross_sectional`；因子构造逐字复刻探索期 |

---

## 六、口径偏差与边界（如实登记）

1. **探索口径 vs gate1 口径信号大幅衰减（核心发现）**：探索期 `mech_illiq_resid` ICIR +0.513、|t| 7.25（HORIZON=20、201 期）；gate1 口径 ICIR +0.024、|t| 0.11（HORIZON=5、23 期）。**换口径后信号近乎消失**——这正是「探索预筛数字不得判准入」的实证。`mech_lhb_density_resid` 同理（ICIR −0.504→+0.227，且方向翻转）。
2. **`mech_lhb_density_resid` 方向翻转**：实测 IC +0.0062 与预注册 − 相反。按 R3 **禁事后改符号/取绝对值/删因子**，如实登记方向不一致，该因子据此亦不满足 admitted。
3. **G6 IC 衰减 pending**：IS 23 期 < 186 期下限，不可判（非空转）。须守门人裁定：是否接受「5 项门 + G6 pending」的 gate1 结论表述，或另立单扩展 IS 有效期数。
4. **不写「六硬门槛全部通过」**：G6 pending，代码 passed=None（门不可判），非 True。
5. **不写「双源交叉验证通过」**：探索期未做双源（PM-088）；本单亦为单源计算。
6. **本单不判 gate1 放行**：`admitted=False` 为机械计算结果；gate1 是否放行归守门人 Bonferroni 复裁（§五 PR-001）。
7. **生产库 mtime**：本单全程只读（`mode=ro&query_only=1`），未 commit；`factor_validation_results` 无新增行佐证零写库。

---

## 七、产物清单（`data/sl-dev026/`）

| 文件 | 说明 |
|---|---|
| `run_gate1.py` | gate1 正式检验脚本（可复跑，~150s，只读生产库） |
| `gate1_results.json` | 六门 + Bonferroni + 单调性 + 逐期 N 全量结果 |
| `verify_zero_write.json` | 零越权自证（V1~V6） |
| `fingerprint_after.json` | 生产库只读指纹（33 表） |

---

## 八、交回

按 R11，**独立复核由真独立测试/质量会话执行**，本会话未代写任何复核报告、未起子代理。

**待守门人裁定项**：①G6 IC 衰减 pending（IS 23 期 < 186 期下限）是否接受「5 项门 + G6 pending」的 gate1 结论表述，或另立单扩展 IS 有效期；②两候选均 rejected 且 0 因子 admitted，是否据此关闭本轮 gate1（策略线累计试验次数 +1 检验族 / 2 因子，由守门人复裁记账）。

---

*开发 · 2026-11-18 00:0x · SL-DEV-026 gate1 正式检验 · 两候选均未通过、0 因子可采信 · 待守门人粗评 + 附随独立复核*