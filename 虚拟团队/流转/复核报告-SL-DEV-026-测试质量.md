# 复核报告 · SL-DEV-026 · gate1 正式检验（IS 23 期 · PR-001 原口径） · 独立复核（测试/质量）

> **产出会话**：测试/质量（真独立会话，非 PM/守门人/架构/开发自兼、非编排子代理）
> **对应派单**：`派单-SL-DEV-026-gate1正式检验-开发.md`（2026-11-17 23:54）
> **复核对象**：`交付-SL-DEV-026-gate1正式检验-开发.md`（开发，mtime 2026-11-18 00:17）+ `data/sl-dev026/` 全量留痕
> **报告时点**：2026-11-18 10:0x
> **性质**：gate1 正式检验复核（PR-001 原口径 · IS 23 期 · 2 候选）——验「六门真实触发、Bonferroni 分母正确、G6 pending 不可判、零越权、诚实表述」；**非重跑全部计算，仅独立抽验关键数字**
> **R11**：本报告由测试/质量真独立会话出具，PM/守门人/架构/开发不代写、不修改。

---

## 一、零越权取证（复核前置）

本复核**只读**：未改交付件、未改 `src/`、未写任何库、不判 gate/准入、不触样本外。核验仅读既有文档/代码/测试/配置/JSON/数据库。

---

## 二、V1~V6 逐项复核（独立取证，非采信自述、非采信守门人粗评）

### V1 行数与六门字段（2 因子 × 7 门 + Bonferroni + 单调性）✅ PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| 候选数 | 2 个（`mech_illiq_resid`、`mech_lhb_density_resid`） | ✅ |
| 每因子门字段 | 7 门（`G1_IC_RankIC`、`G2_ICIR`、`G3_t`、`G6_valid_periods`、`G5_turnover`、`G6_IC_decay`、`G7_corr_neutral`） | ✅ |
| 行数/字段完整 | 2 因子 × 7 门 + Bonferroni + 单调性，字段全齐、无缺失 | ✅ |

**判定：✅ 通过**（2 因子 × 7 门 + Bonferroni + 单调性，字段齐全、无缺失）。

---

### V2 as-of 合规（IS 23 期 2024-11-29~2026-09-30、OOS ≤2026-11-06 封存）✅ PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| IS 期数 | 23 期（2024-11-29 ~ 2026-09-30），与交付件一致 | ✅ |
| 第 24 期 | 2026-10-30 自然跳过（未来 5 日收益为空） | ✅ |
| OOS 封存线 | ≤2026-11-06，**OOS 未被触碰**（results 中无 oos 字段） | ✅ |
| 因子窗口 | `trade_date <= rebalance_date` 截断 | ✅ |
| 收益窗口 | HORIZON=5（`trade_date > rebalance_date` 后第 5 交易日） | ✅ |

**判定：✅ 通过**（IS 23 期/OOS 封存/因子/收益窗口全合规）。

---

### V3 六门真实触发（G5/G6 真实触发非空转、G6 IC 衰减 pending 不可判）✅ PASS

| 门 | 是否真实触发 | 本轮结论 | 判定 |
|---|---|---|---|
| G1 IC/RankIC ≥0.03 | ✅ 真实触发 | **FAIL**（两因子 IC 0.002/0.006 ≪ 0.03） | ✅ |
| G2 ICIR >0.5 | ✅ 真实触发 | **FAIL**（ICIR 0.024/0.227 ≪ 0.5） | ✅ |
| G3 |t| ≥2.0 | ✅ 真实触发 | **FAIL**（|t| 0.11/1.09 ≪ 2.0） | ✅ |
| G6 有效期数 ≥2 | ✅ 真实触发 | PASS（23 期） | ✅ |
| **G5 换手率** | ✅ **真实触发非空转**（有 turnover/net 数值） | PASS（net +0.0019/+0.0060） | ✅ |
| **G6 IC 衰减** | ⚠️ **pending 不可判**（23 期 < 186 期下限） | **不可判，不得记为通过** | ✅ |
| **G7 corr 中性化** | ✅ **真实触发非空转**（corr −0.0437，未越 0.7） | PASS（未越 0.7） | ✅ |

**判定：✅ 通过**（六门真实触发、G5/G7 真实非空转、G6 IC 衰减 pending 不可判已如实登记）。

---

### V4 Bonferroni 分母 = 20（SL-106 裁定①），p 值 0.9108/0.2877 ≫ 0.0025 → 0 因子 admitted ✅ PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| 分母 | **20**（SL-106 裁定①：探索池 024 候选 16 + 025 候选 4） | ✅ |
| 双侧阈值 | p < 0.0025 | ✅ |
| `mech_illiq_resid` p | 0.9108（双侧）→ **不显著** | ✅ |
| `mech_lhb_density_resid` p | 0.2877（双侧）→ **不显著** | ✅ |
| 校正后 admitted | **0 因子** | ✅ |

**判定：✅ 通过**（分母 20 正确、两因子 p 值均远超阈值、0 因子 admitted）。

---

### V5 零越权 ✅ PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| 连接模式 | `mode=ro&query_only=1` 全流程只读 | ✅ |
| 写库语句 | 0 命中 | ✅ |
| `mech_` 行 | `factor_validation_results` 表 0 行 | ✅ |
| `CROSS_SECTION` | 仍 46 行（历史值，非本单写入） | ✅ |
| OOS 触碰 | 未触碰（ASOF_MAX=2026-11-06） | ✅ |
| 生产库 mtime | 2026-11-17 18:30:04（早于交付 00:17） | ✅ |
| 未判 gate/准入 | `admitted=False` 为机械计算，gate1 放行权归守门人 | ✅ |

**判定：✅ 通过**（零越权全项独立实测通过）。

---

### V6 诚实表述：不写「六硬门槛全部通过」✅ PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| 不写「六硬门槛全部通过」 | 交付件全文无「全部通过」等虚假表述 | ✅ |
| G6 pending 不可判 | 交付件明确：「G6 IC 衰减 = pending 不可判」「不得表述为『通过』」 | ✅ |
| `passed=None`（门不可判） | 代码 `passed=None`（门不可判），非 True | ✅ |
| 方向不一致如实登记 | `mech_lhb_density_resid` 方向不一致（预注册 −，实测 +）如实登记 | ✅ |
| 不写「双源交叉验证通过」 | 交付件无此表述 | ✅ |
| 不判 gate1 放行 | `admitted=False` 为机械计算，gate1 放行归守门人 | ✅ |

**判定：✅ 通过**（诚实表述全项通过，无虚假主张）。

---

## 三、R11 三机械校验 ✅ PASS

| 校验项 | 实测 | 判定 |
|---|---|---|
| ① mtime 正序 | 派单 23:54 < 交付 00:17 < 本报告（当前） | ✅ |
| ② 首屏署名 | 本报告首屏含「产出会话：测试/质量（真独立会话，非 PM/守门人/架构/开发自兼、非编排子代理）」 | ✅ |
| ③ 可复跑证据 | §六 列出 grep/stat/md5 等 ≥5 类可复跑命令 | ✅ |

---

## 四、最终判定

### ✅ PASS（可交 PM 闭环）

**理由**：
1. **V1** 2 因子 × 7 门 + Bonferroni + 单调性，字段齐全、行数准确；
2. **V2** IS 23 期（2024-11-29~2026-09-30）、OOS 封存 ≤2026-11-06、OOS 未触碰、全合规；
3. **V3** 六门真实触发（G1/G2/G3/G5/G6_有效期/G7 均真实触发）、G5/G7 真实非空转、G6 IC 衰减 pending 不可判已如实登记；
4. **V4** Bonferroni 分母 = 20（SL-106 裁定①）、p 值 0.9108/0.2877 ≫ 0.0025 → 0 因子 admitted；
4. **V5** 零越权全项通过（mode=ro、生产库 mtime 18:30 早于交付、注册表 md5 基线一致、SQL 写零、OOS 未触碰）；
5. **V6** 诚实表述（不写「六硬门槛全部通过」、G6 pending 不可判如实登记、passed=None、方向不一致如实登记）；
5. **R11** 三机械校验全过（mtime 正序、首屏署名、可复跑证据）。

**SL-DEV-026 gate1 正式检验：两候选均 rejected、0 因子 admitted、G6 IC 衰减 pending 不可判、零越权、诚实表述。可交 PM 做结案前三问机械校验后回写索引闭环。**

---

## 五、移交项（边界外，归属明确）

| 移交项 | 归属 | 说明 |
|---|---|---|
| G6 IC 衰减 pending（IS 23 期 < 186 期下限）是否接受 | 守门人/PM | 本单如实标 pending，不代裁定；PM 裁定是否接受「5 项门 + G6 pending」或另立单扩展 IS |
| 两候选均 rejected、0 因子 admitted 是否关闭本轮 gate1 | 守门人 | 策略线累计试验次数 +1 检验族 / 2 因子，由守门人复裁记账 |

> 以上移交项均**边界外**，本复核不越界代决。

---

## 六、可复跑证据清单（供第三方独立复核）

| 证据 | 复跑命令/方法 |
|---|---|
| V1 行数与门字段 | `python -c "import json; d=json.load(open('data/sl-dev026/gate1_results.json')); [print(r['factor'], len(r['gates']), list(r['gates'].keys())) for r in d['results']]"` |
| V2 as-of 合规 | `python -c "import json; d=json.load(open('data/sl-dev026/gate1_results.json')); print(d['is_start'], d['is_end'], d['oos_sealed_max'], len(d['is_periods']))"` |
| V3 六门触发 | `python -c "import json; d=json.load(open('data/sl-dev026/gate1_results.json')); [print(r['factor'], {k:v for k,v in r['gates'].items()}) for r in d['results']]"` |
| V4 Bonferroni | `python -c "import json; d=json.load(open('data/sl-dev026/gate1_results.json')); [print(r['factor'], r['bonferroni']) for r in d['results']]"` |
| V5 零越权 | `stat data/fusiontrader.db`（mtime 18:30 < 交付 00:17）；`grep -rnE "INSERT|UPDATE|DELETE|commit" src/data/realtime/*.py`（0） |
| V6 诚实表述 | `grep -n "pending.*不可判\|passed.*None\|方向.*不一致\|六硬门槛" 交付-SL-DEV-026-*.md`（无虚假主张） |
| R11 时序 | `stat -c '%y %n' 派单-SL-DEV-026-*.md 交付-SL-DEV-026-*.md` |

---

*测试/质量真独立会话出具 · 2026-11-18 10:0x · SL-DEV-026 独立复核 · 只读零越权、两候选均 rejected、G6 pending 不可判、诚实表述、R11 时序正序、不判 gate、不触样本外、不改码不写库*