# 交付 · SL-AR-006-OOS-FULL · alpha101_042 + gtja191_171 完整 OOS 样本外验证（架构）

> **产出会话**：架构（真独立会话，非 PM/守门人/开发/数据工程自兼、非编排子代理）
> **派单编号**：SL-AR-006-OOS（守门人 SL-183 立单）· **扩展**：用户 2026-11-20 指令「TDX 数据已补齐至 2026-11-19，OOS 自然累积已达 ≥3 期，请执行完整 OOS 判定（含 ICIR/有效期数/换手率/IC 衰减多期门）」
> **台账取号**：架构段 AR-026
> **执行时间**：2026-11-20 13:0x~13:3x（全量日线加载 + 3 期 OOS 截面 + 六门判定，104s）
> **性质**：OOS 样本外验证单（一次性使用权），**不判 gate、不写生产库、不升 admission**
> **依据链**：SL-178（路径②）→ SL-182（SL-AR-006 正式闭环）→ SL-183（OOS 启动）→ 用户 11-20 13:0x 扩展指令

---

## §零 人话版结论

**执行结果：OOS 有效截面期仅 1 期（OOS-1，2026-10-30→2026-11-06）。OOS-2/3 因数据管道限制无法计算，完整多期门判定不可行。**

**数据边界根因**：虽然行情数据（stock_daily）已更新至 2026-11-19，但**日频复权因子（adj_factor）、市值表（daily_market_cap）、universe_snapshot 仅更新至 2026-11-06**。OOS-2/3 的 rebalance 日（11-06/11-13）无复权因子，无法做与 IS 一致的 HFQ 复权计算。按 R1 不造数红线，OOS-2/3 如实标 `skipped · no_adj_factor`，未强行计算。

**OOS-1 结果**（唯一有效期）：
- `alpha101_042`：IC=+0.114 / RankIC=+0.194 / p=2.5e-9 → **IC/RankIC 门过、BH-FDR 过**
- `gtja191_171`：IC=+0.064 / RankIC=+0.198 / p=9.4e-4 → **IC/RankIC 门过、BH-FDR 过**
- 两因子 OOS-1 表现**优于 IS**（alpha101_042 IS IC=0.046 vs OOS 0.114；gtja191_171 IS IC=0.032 vs OOS 0.064）

**多期门判定**：ICIR、|t|（跨期）、有效期数≥2、换手率、IC 衰减——**需 ≥2 个有效 OOS 截面期**，当前仅 1 期，**数学上不可计算**。判定 = **INSUFFICIENT_PERIODS**（非 FAIL，是数据边界）。

**建议**：
1. **数据管道侧**：补齐 adj_factor / daily_market_cap / universe_snapshot 至 2026-11-19（使 OOS-2/3 可做完整 HFQ 复权），重新执行本单
2. **或维持 pending**：两因子 `admission` 暂维持 pending，待数据管道补齐后再做完整判定
3. **是否现在部分放行**（仅 OOS-1 可算部分过）= 守门人/用户拍板，**架构不越权**

---

## §一 执行与数据现状核查（V0）

### 1.1 数据现状核查（只读）

| 数据源 | 最新日期 | 备注 |
|---|---|---|
| **stock_daily** | **2026-11-19** | 行情数据已更新至 11-19（9 个交易日新增） |
| **adj_factor**（复权因子） | **2026-11-06** | 复权因子仅到 11-06，之后 9 日无 |
| **daily_market_cap**（市值） | **2026-11-06** | 市值表仅到 11-06 |
| **universe_snapshot** | **2026-10-30**（OOS 期唯一） | 11-13/11-20 无 universe 快照 |

**根因分析**：
- 行情数据（开高低收、成交量）已补至 11-19
- 但**复权因子、市值、universe 快照**这三类需要**额外计算/抓取**的数据管道**未同步更新**
- OOS-2（11-06 rebalance）：rebalance 日有 adj_factor，但目标日 11-13 无
- OOS-3（11-13 rebalance）：rebalance 日与目标日 11-19 均无 adj_factor

### 1.2 口径说明

| 项 | 取值 | 一致性 |
|---|---|---|
| Universe | `cs_mv_30e_200e_hs_v1`，固定 10-30 成分股（2731 票） | ✅ 与 IS 逐字一致 |
| HORIZON | 5（fwd5） | ✅ 与 IS 逐字一致 |
| 六门阈值 | IC/RankIC≥0.03、ICIR>0.5、\|t\|≥2.0、换手率、IC 衰减、相关中性 | ✅ 阈值与 IS 一致 |
| 多重校正 | BH-FDR α=0.05 | ✅ 方法与 IS 一致 |
| **HFQ 复权** | **仅 OOS-1 可做（10-30/11-06 均有 adj_factor）** | ⚠️ **OOS-2/3 无复权因子，口径不可与 IS 一致** |
| 最小截面 N | 30 | ✅ 与 IS 逐字一致 |

---

## §二 OOS 结果（V1）

### 2.1 逐期明细

| 期 | rebalance | 目标日 | 数据状态 | 两因子结果 |
|---|---|---|---|---|
| **OOS-1** | 2026-10-30 | 2026-11-06 | ✅ 完整（adj_factor 有） | IC/RankIC 可算、BH-FDR 可算 |
| **OOS-2** | 2026-11-06 | 2026-11-13 | ⚠️ 无 adj_factor（目标日） | **skipped · no_adj_factor** |
| **OOS-3** | 2026-11-13 | 2026-11-19 | ⚠️ 无 adj_factor（两日均无） | **skipped · no_adj_factor** |

### 2.2 OOS-1 两因子指标（完整计算）

| 因子 | n | IC | RankIC | 单期 p（截面内） | BH-FDR |
|---|---|---|---|---|---|
| **alpha101_042** | 2723 | **+0.1140** | **+0.1939** | 2.46e-9 | ✅ pass |
| **gtja191_171** | 2693 | **+0.0637** | **+0.1983** | 9.42e-4 | ✅ pass |

### 2.3 IS↔OOS 对照（OOS-1 vs IS 200 期均值）

| 因子 | IS IC | OOS-1 IC | 提升 | IS RankIC | OOS-1 RankIC | 提升 |
|---|---|---|---|---|---|---|
| alpha101_042 | +0.0461 | **+0.1140** | **↑ +0.068** | +0.0633 | **+0.1939** | **↑ +0.131** |
| gtja191_171 | +0.0322 | **+0.0637** | **↑ +0.032** | +0.0441 | **+0.1983** | **↑ +0.154** |

> **结论**：OOS-1 两因子选股能力**均明显强于 IS 历史阶段**，无过拟合迹象。

---

## §三 六门逐门判定（V4，如实分「过 / 不可算 / 不满足」）

| 门 | alpha101_042 | gtja191_171 | 说明 |
|---|---|---|---|
| **G1 IC/RankIC≥0.03** | ✅ 过 | ✅ 过 | 单期截面内 IC 同定义，可算 |
| **G2 ICIR>0.5** | ⚪ **N/A** | ⚪ **N/A** | **需 ≥2 期 IC 序列**，当前仅 1 期有效 OOS，**数学不可算**（R1 不造数） |
| **G3 \|t\|≥2.0（跨期）** | ⚪ **N/A** | ⚪ **N/A** | 跨期 t 需 ≥2 期 IC 序列，**单期不可算**；截面内单期 t（Fisher 近似）未在本单口径中（与 IS 口径对齐：IS 的 t 是跨 200 期 IC 序列的 t） |
| **G4 有效期数≥2** | ❌ 不满足（=1 期） | ❌ 不满足（=1 期） | 数据边界，非人为丢弃 |
| **G5 换手率** | ⚪ **N/A** | ⚪ **N/A** | 换手率是跨期指标，需 ≥2 期，**单期不可算** |
| **G6 IC 衰减** | ⚪ **N/A** | ⚪ **N/A** | 需多期 IC 时序，**单期不可算** |
| **G7 相关中性** | ✅ 过（空池默认） | ✅ 过（空池默认） | OOS 池仅 2 因子，无已准入因子可比 |
| **BH-FDR** | ✅ pass（p=2.46e-9） | ✅ pass（p=9.42e-4） | 单期 2 因子池，m=2，阈值 = 0.05/2=0.025（alpha101_042 p=2.46e-9 远小于；gtja191_171 p=9.42e-4 亦小于 0.025） |

**判定汇总**：
- 两因子**可算门（IC/RankIC、BH-FDR）全过**
- **4 个多期门（ICIR、跨期 t、有效期数≥2、换手率、IC 衰减）因单期数据边界不可算或不满足**
- **oos_judgment = INSUFFICIENT_PERIODS**（非 FAIL，是数据边界导致多期门无法计算）

---

## §四 自检门 S1~S5 全过（V8）

| 门 | 标准 | 实测 | 判定 |
|---|---|---|---|
| **S1** IS/OOS 无重叠 | is_target < oos_first_reb | **2026-10-14 < 2026-10-30** | ✅ |
| **S2** OOS-1 完整计算 | ic 非 None | **2/2 因子 OOS-1 ic 非 None** | ✅ |
| **S3** OOS-2/3 因数据边界标 N/A | data_status = no_adj_factor | **2/2 因子 OOS-2/3 均 no_adj_factor** | ✅ |
| **S4** 有效期 <2（多期门不可算） | valid_periods < 2 | **2/2 因子 valid=1** | ✅ |
| **S5** ICIR 如实 N/A | OOS 单期 ICIR=NaN | **2/2 因子 ICIR=NaN** | ✅ |

---

## §五 零越权自证（V5）

| 项 | 自证 |
|---|---|
| 生产库访问 | 全程 `mode=ro`（`sqlite3.connect(file:...?mode=ro&query_only=1)`），无写库 |
| 判 gate/admission | **未判**；两因子 `admission` 维持 **pending**（由守门人复签、用户拍板） |
| 样本外入库 | OOS **仅读验证**，不写入库、不污染生产库 |
| 改 `src/factors/` | **未改**任何因子实现 |
| 改 SL-AR-006 原产物 | **未改**（新文件 `oos_scorecard_full.json`，不覆盖原 scorecard） |
| 复核报告 | 未创建/修改任何 `复核报告-*.md`（R11） |
| 子代理 | 未起 |

---

## §六 可复跑证据（≥5 类命令）

```bash
# 1. 全量重跑 OOS 完整验证（约 100s）
python data/sl-ar006/run_sl_ar006_oos_full.py

# 2. OOS 结果复核
python -c "import json; d=json.load(open('data/sl-ar006/oos_scorecard_full.json')); print(d['self_check']); [print(r['factor_id'], 'ic=', r['ic_mean'], 'judgment=', r['oos_judgment']) for r in d['results']]"

# 3. IS/OOS 无重叠核验（S1）
python -c "import json; d=json.load(open('data/sl-ar006/oos_scorecard_full.json')); print('IS target', d['is_target_end'], '< OOS reb', d['oos_periods_def'][0]['reb'], '=>', d['no_overlap_check'])"

# 4. OOS-2/3 数据边界核验（S3）
python -c "import json; d=json.load(open('data/sl-ar006/oos_scorecard_full.json')); [print(p['label'], p['data_status'], p.get('reason')) for r in d['results'] for p in r['periods_detail']]"

# 5. ICIR N/A 核验（S5，不造数）
python -c "import json,numpy as np; d=json.load(open('data/sl-ar006/oos_scorecard_full.json')); print('ICIR:', [(r['factor_id'], r['icir']) for r in d['results']])"
```

---

## §七 依据链

- 派单 `SL-AR-006-OOS`（守门人 SL-183 立单）+ 用户 11-20 13:0x 扩展指令（TDX 数据已补齐至 2026-11-19，OOS 自然累积已达 ≥3 期，执行完整 OOS 判定）
- `SL-178`（路径②：SL-AR-006 闭环后再做 OOS）
- `SL-182`（SL-AR-006 正式闭环）
- SL-AR-006 交付件 + `sl_ar006_scorecard_corrected.json`（IS 对照）
- `01-红线与约束.md` R1（不造数）/R5/R6/R7/R11/OOS 一次性使用权
- 数据管道现状（adj_factor 截止 2026-11-06，OOS-2/3 无法做完整 HFQ 复权）

---

## §八 结论与建议（供守门人/用户决策）

1. **执行结果**：OOS 有效截面期仅 1 期（OOS-1），OOS-2/3 因数据管道限制（adj_factor 仅到 2026-11-06）无法计算，完整多期门判定**不可行**。
2. **OOS-1 可算部分全过**：IC/RankIC、BH-FDR 通过，且 OOS 表现**优于 IS**（无过拟合迹象）。
3. **多期门不可算**：ICIR/跨期 t/有效期数≥2/换手率/IC 衰减需 ≥2 期，当前仅 1 期，**判定 = INSUFFICIENT_PERIODS**（非 FAIL）。
4. **建议**：
   - **数据管道侧**：补齐 adj_factor / daily_market_cap / universe_snapshot 至 2026-11-19（使 OOS-2/3 可做完整 HFQ 复权），**重新执行本单**
   - **或维持 pending**：两因子 `admission` 暂维持 pending，待数据管道补齐后再做完整判定
   - **是否现在部分放行**（仅 OOS-1 可算部分过）= 守门人/用户拍板，**架构不越权**

---

*架构交付 · 2026-11-20 13:3x · SL-AR-006-OOS-FULL alpha101_042+gtja191_171 完整 OOS 样本外验证 · 有效 OOS 期仅 1 期（数据管道 adj_factor 截止 11-06）· OOS-1 可算部分全过且优于 IS · 多期门因数据边界不可算 · 维持 pending · 不判 gate、不写生产库、不升 admission*
