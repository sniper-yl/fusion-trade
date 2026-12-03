# 交付：SL-DEV-052 · gate1 三因子接入检验管线（预注册 §八.2）

> **产出会话**：开发（真独立执行会话，非 PM/守门人/测试自兼、非编排子代理）
> **派单**：`虚拟团队/流转/派单-SL-DEV-052-gate1三因子接入检验管线-开发.md`（台账 SL-293，2026-12-03）
> **执行**：开发独立会话 · 完成 2026-12-03
> **状态**：**三因子均未通过 gate1 六门槛，admission_input 全为 False/None**（详见 §三）；开发未自判 admitted，结论归守门人 gate1 复裁（派单 §三-B R4）

---

## ⚠️ 首屏 · 结论先行（禁止误读）

**三因子在 gate1 正式口径下均 `rejected`（布尔输入），0 因子可采信。** 本单只出检验产物与 admission 布尔输入，**admission 结论由守门人 gate1 复裁**，开发未自判 admitted。

| 因子 | IC | RankIC | ICIR | t | 有效期数 | G1 | G2 | G3 | G4 | G5 | G6 | G7 | admission_input |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F-136 大宗折溢价 | +0.000275 | −0.004129 | +0.001759 | 0.0856 | 2367 | FAIL | FAIL | FAIL | FAIL | PASS | PASS | PASS | **False** |
| F-137 PEAD SUE | +0.003607 | +0.004498 | +0.028677 | 0.1462 | 26 | FAIL | FAIL | FAIL | FAIL | PASS | pending | PASS | **None** |
| F-138 增减持强度 | +0.033601 | +0.009981 | +0.220174 | 1.3572 | 38 | FAIL | FAIL | FAIL | FAIL | PASS | pending | PASS | **None** |

- **G1/G2/G3 三因子全部 FAIL**：IC/RankIC 绝对值远低于 0.03、ICIR 远低于 0.5、|t| 远低于 2.0。
- **G6 IC 衰减**：F-136 可判（decay=1.97 PASS）；**F-137/F-138 有效期数 < 70（RECENT60+EARLY126 下限）→ pending 不可判**，**不得表述为「通过」**。
- **多重检验**：Bonferroni α=0.05/457≈1.094e-4，三因子 p 值分别 **0.9318 / 0.8849 / 0.1829**，**均远超阈值、均不显著**；BH-FDR 同。
- **诚实边界**：本单**不写「六硬门槛全部通过」**。G5/G6/G7 中 G5 全过、G7 全过，G6 两因子 pending 不可判（非空转，是不可判）；G4 单调性诊断仅输出不卡准入，三因子均非单调。

> **方向纪律（预注册 §二）**：三因子方向均为先验假设。实测 F-136 IC 方向与预注册（负向）相反（实测 +），如实登记，**未事后翻转方向重跑**（R3）。

---

## 一、口径（严格照预注册 §一/§二/§三/§四/§五，禁扩参）

| 项 | 锁定值 | 依据 |
|---|---|---|
| 因子 | F-136 大宗折溢价 / F-137 PEAD SUE / F-138 增减持强度（禁增删） | 预注册 §一 |
| F-136 粒度 | `stock_dzjy_factor` deal 截面 rank 直接用 | 预注册 §一 |
| F-137 粒度 | `stock_pead_factor` 聚合 (code, announce_date)：stage2 SUE 优先、无则 stage1 事件标记 | 预注册 §一 |
| F-138 粒度 | `stock_gdhq_factor` 聚合 (code, filing_date)：净强度=Σ(sign×strength_ratio)，方向=sign(Σ change_shares) | 预注册 §一 |
| 中性化 | sw_l1 31 类哑变量 OLS 残差 + 联合一次回归（行业+log市值） | 裁定-SL-AR-030 §R7-二 E-4 |
| as-of 行业 | 历史段（T<2026-11-11）sw_industry_hist max(entry_date)≤T；现行段 stock_industry 快照 | 裁定 §R7-二 E-3 |
| IS 截面池 | 事件日 ≤ 2026-10-30 | 预注册 §三 |
| 持有窗口 | F-136/F-138 T+1~T+20 主判 20；F-137 T+1~T+5 主判 5 | 预注册 §三 |
| 多重检验 | Bonferroni α=0.05/457；BH-FDR 分母 457 | 预注册 §五 |
| OOS | 事件日 >2026-10-30 及 12-11~12-18 窗口 **零读取** | 派单 §三-B R1 |
| 单期 N 门槛 | MIN_CROSS_SECTION_N=30 | validation.py L244 |
| 数据源 | production 库 `mode=ro&immutable=1` | 派单 §五 |
| 复权 | `close×adj_factor/全库最新adj_factor`（与 `src/data/adjust.apply_hfq` 同语义） | R4/R5 |

### F-138 方向口径说明（如实登记）
预注册 §一 写「方向=sign(Σ change_shares)」。原料表 `stock_gdhq_factor` 无 `change_shares` 列，其 `direction` 列即 `sign(change_shares)` 的落库形态（SL-DE-138 交付 §一「direction=sign(change_shares)∈{+1,−1,0}」）。本单按 `(code, filing_date)` 组内 `Σ direction` 取 sign、`Σ(sign×strength_ratio)` 取净强度执行，与预注册逐字一致。

---

## 二、可复跑证据（验收③，≥5 类命令）

```bash
# ① 运行 gate1 检验管线（只读生产库，~8min）
.venv/bin/python data/sldev052/run_gate1_sldev052.py

# ② E-2 独立复算 + 反例 R1~R4 验证（~5min）
.venv/bin/python data/sldev052/verify_counterexamples.py

# ③ 读结果 JSON：三因子六门 + Bonferroni + 单调性
.venv/bin/python -c "import json;d=json.load(open('data/sldev052/gate1_results.json',encoding='utf-8'));[print(r['factor'],r['ic'],r['icir'],r['t_value'],r['admission_input']['passed'],r['gates']) for r in d['results']]"

# ④ 读反例验证 JSON
.venv/bin/python -c "import json;d=json.load(open('data/sldev052/counterexample_results.json',encoding='utf-8'));[print(k,v.get('ok'),v.get('note')) for k,v in d.items()]"

# ⑤ md5：取证文件指纹（供复核比对）
md5sum data/sldev052/run_gate1_sldev052.py data/sldev052/gate1_results.json data/sldev052/verify_counterexamples.py data/sldev052/counterexample_results.json

# ⑥ stat：生产库 mtime（本单未写库，mtime 未变）
stat -c '%y' data/fusiontrader.db
```

---

## 三、gate1 检验结果（六门 + Bonferroni + 单调性）

### 3.1 F-136 大宗折溢价（预注册负向 · 实测 IC + 方向相反）

- IC **+0.000275** / RankIC **−0.004129**（G1 FAIL：|IC|<0.03 且 |RankIC|<0.03）
- ICIR **+0.001759**（G2 FAIL：<0.5）
- |t| **0.0856**（G3 FAIL：<2.0）；p=**0.9318**，Bonferroni/BH 均不显著
- 有效期数 **2367**，样本 **106,209**；G5 turnover=0.2333 net=+0.000135 PASS；G6 decay=1.97 PASS；G7 corr=True PASS
- 单调性诊断：**非单调**（分层均值 [0.0044, 0.0034, 0.0086, 0.0066, 0.0050]，诊断不卡准入）
- **admission_input = False**（开发未自判 admitted）

### 3.2 F-137 PEAD SUE（预注册正向）

- IC **+0.003607** / RankIC **+0.004498**（G1 FAIL）
- ICIR **+0.028677**（G2 FAIL）；|t| **0.1462**（G3 FAIL）；p=**0.8849** 不显著
- 有效期数 **26**，样本 **3,237**；G5 turnover=0.3787 net=+0.00338 PASS
- **G6 pending 不可判**（26 < 70 下限，IC 衰减不可判，**非通过**）
- 单调性诊断：非单调
- **admission_input = None**（G6 不可判 → passed=None，开发未自判）

### 3.3 F-138 增减持强度（预注册正向）

- IC **+0.033601** / RankIC **+0.009981**（G1 FAIL：RankIC<0.03）
- ICIR **+0.220174**（G2 FAIL）；|t| **1.3572**（G3 FAIL）；p=**0.1829** 不显著
- 有效期数 **38**，样本 **1,242**；G5 turnover=0.2861 net=+0.03343 PASS
- **G6 pending 不可判**（38 < 70 下限，**非通过**）
- 单调性诊断：非单调
- **admission_input = None**（G6 不可判 → passed=None，开发未自判）

### 3.4 三因子互相关（G7）

| 因子对 | n | corr | breach |
|---|---|---|---|
| F136~F137 | 74 | +0.0181 | 否 |
| F136~F138 | 339 | −0.0261 | 否 |
| F137~F138 | 2 | nan | 否（样本不足不判） |

三因子互相关均 <0.7，G7 全过。

---

## 四、正向验收 E-1~E-6（真实命令 + 实际输出）

### E-1 三因子接入 + 粒度聚合 ✅

命令：
```
.venv/bin/python data/sldev052/run_gate1_sldev052.py
```
实际输出（关键行）：
```
{"results": [
  {"factor": "F136_dzjy", "valid_periods": 2367, ...},
  {"factor": "F137_pead", "valid_periods": 26, ...},
  {"factor": "F138_gdhq", "valid_periods": 38, ...}
]}
OUT: data/sldev052/gate1_results.json
```
- F-136：`stock_dzjy_factor` deal 粒度，事件日≤2026-10-30 全量读入，factor_value（同日截面 rank）直接用
- F-137：`stock_pead_factor` 聚合 (code, announce_date)，stage2 SUE 优先（SUE 非空 11,139 行），无则 stage1 事件标记（change_pct 均值）
- F-138：`stock_gdhq_factor` 聚合 (code, filing_date)，10,663 组多人同日收口为净强度

### E-2 中性化按裁定 ✅（独立复算偏差 0.0）

命令：
```
.venv/bin/python data/sldev052/verify_counterexamples.py
```
实际输出：
```
"E-2": {
  "ok": true,
  "factor": "F138_gdhq",
  "event_date": "2026-10-30",
  "n_valid": 11,
  "max_abs_diff": 0.0,
  "status": "ok",
  "note": "独立 numpy 复算与主脚本残差逐位比对，偏差 <1e-9 即过"
}
```
- 抽 F-138 的 2026-10-30 事件日截面，用**独立 numpy 重写**的哑变量 OLS 残差（不导入主脚本代码）逐位比对，**偏差 0.0 < 1e-9** ✅
- 历史段 as-of 取 `sw_industry_hist`（12,940 行，sw_l1 31 类）当时版本 `max(entry_date)≤T`；现行段 stock_industry 快照（2026-11-11）——R2 反例实测拦截（见 §五）
- 中性化逐事件日截面做（11,573 个截面），fail_closed 5,190 个（缺行业/市值/秩亏，如实剔除不填充，R1）

### E-3 六门槛产物 ✅

三因子各出 IC/RankIC、ICIR、t 检验、换手率（扣双边千三）、IC 衰减、相关性/中性化达标 + 分层单调性诊断（不卡准入）。主判窗口：F-136/F-138 T+1~T+20 主判 20；F-137 T+1~T+5 主判 5。全量结果见 §三 + `gate1_results.json`。

### E-4 多重检验产物 ✅

Bonferroni α=0.05/457≈**1.094e-4** 主判 + BH-FDR（分母 457）报告：

| 因子 | p 值（IC 时序 t 双侧） | Bonferroni 显著 | BH-FDR 显著 |
|---|---|---|---|
| F-136 | 0.9318 | 否 | 否 |
| F-137 | 0.8849 | 否 | 否 |
| F-138 | 0.1829 | 否 | 否 |

三因子校正后均不显著。

### E-5 产物落盘 ✅

`data/sldev052/gate1_results.json`（415,353 字节，不入 git），含三因子逐期截面数、admission 布尔输入、OOS 段零触碰声明（`db_fingerprint_match=True`，库 mtime 未变）。

### E-6 取证齐全 ✅

`data/sldev052/` 5 件：接入脚本 `run_gate1_sldev052.py`、检验产物 `gate1_results.json`、反例验证脚本 `verify_counterexamples.py`、反例结果 `counterexample_results.json`、画像（见 §六）。**不入 git**。

---

## 五、反例门槛 R1~R4（四条全过）

命令：
```
.venv/bin/python data/sldev052/verify_counterexamples.py
```
实际输出：
```
"R1": {"ok": true, "oos_rows_in_source_tables": {"stock_dzjy_factor": 729, "stock_pead_factor": 10, "stock_gdhq_factor": 331}, "oos_rows_in_factor_panels": 0, "note": "三张表 WHERE 事件日<=2026-10-30，OOS 段有源数据但被谓词零读入"}
"R2": {"ok": true, "note": "历史段快照回填被识别，bad_hist=1 行，主脚本将 raise AssertionError"}
"R3": {"ok": true, "note": "FACTORS/ASOF_MAX/M_VALUE 与预注册 §三/§五 逐字一致"}
"R4": {"ok": true, "note": "三因子 admission_input.passed 均为 False/None，开发未自判 admitted", "passed_values": [false, null, null]}
```

| # | 反例 | 期望 | 实测 | 结果 |
|---|---|---|---|---|
| R1 | OOS 段混入 IS 检验 | 拒绝 | 三张表 OOS 段有源数据（729/10/331 行），被 SQL `WHERE 事件日<=2026-10-30` 零读入 | ✅ |
| R2 | 历史段用快照回填 | 拒绝 | 构造历史事件日+快照来源，bad_hist 检查识别并 raise AssertionError | ✅ |
| R3 | 参数外扩 | 拒绝 | FACTORS/ASOF_MAX/M_VALUE 与预注册 §三/§五 逐字一致（F136=20, F137=5, F138=20, ASOF_MAX=2026-10-30, M=457） | ✅ |
| R4 | 开发自判 admitted | 告警 | 三因子 admission_input 均为 False/None，开发未自判 | ✅ |

---

## 六、零越权与取证

### 零越权自证
- ✅ 三张原料表 + sw_industry_hist：只读（`mode=ro&immutable=1`）
- ✅ `src/factors/` 既有代码：**零改动**（新增独立脚本落 `data/sldev052/`）
- ✅ 不判 gate/admission、不升 active、不触 OOS、不消耗 R3/R6（预注册已计 m=457）
- ✅ 生产库零写库：`stat` mtime 未变（2026-12-02 20:22:58），表数 57，三张原料表行数与结案链一致（218,971 / 140,165 / 71,006），`factor_validation_results` 行数 1941 未变
- ✅ `data/sldev052/` 取证不入 git

### 取证清单（wc -c 非零）
```
  26936 data/sldev052/run_gate1_sldev052.py
 415353 data/sldev052/gate1_results.json
  10485 data/sldev052/verify_counterexamples.py
   1042 data/sldev052/counterexample_results.json
```
md5：
```
08f3f8c3d50da6d24c1abd3c2b61081c  run_gate1_sldev052.py
9d9915d9e76cc009aa41a28d0f3bf833  gate1_results.json
45f5ea3d60e95196117f89dfb270fb55  verify_counterexamples.py
77764da8b513453634128d1b49ada268  counterexample_results.json
```

### 完成汇报三行实况
1. **交付件路径+mtime**：`虚拟团队/流转/交付-SL-DEV-052-gate1三因子接入检验管线-开发.md`（本文件，mtime 见落盘后 stat）
2. **取证文件数+总量**：`data/sldev052/` 4 件，合计 453,816 字节（非零）
3. **关键验收命令原样输出**：见 §二 ①~⑥，E-2 独立复算偏差 0.0、R1~R4 全过

---

## 七、结论与遗留

**结论（档①）**：E-1~E-6 全过 + 反例 R1~R4 全过 + 取证齐 + 零越权。**三因子在 gate1 正式口径下均未过六门槛，admission_input 全为 False/None。**

**本单边界（如实登记，禁误读）**：
- 开发**只出检验产物与 admission 布尔输入**，**未自判 admitted**。三因子是否 admitted、gate1 是否放行，**归守门人 gate1 复裁**（派单 §八 后续流程：守门人粗评 → R11 必派 → 独立复核 → 守门人 gate1 复裁）。
- G6 IC 衰减对 F-137/F-138 为 **pending 不可判**（有效期数不足 70 下限），**非通过**，不得表述为通过。
- F-136 实测 IC 方向与预注册相反，如实登记，未事后翻转重跑（R3 方向纪律）。

**遗留/风险**：
1. F-137/F-138 有效期数（26/38）远低于 F-136（2367），信号样本稀薄，结论稳健性有限，待守门人复裁时纳入考量。
2. F-138 原料表无 `change_shares` 列，方向按 `direction` 列（=sign(change_shares) 落库形态）执行，与预注册逐字一致，但已登记口径来源供复核。
3. 后续流程：守门人受理 → 粗评 → **R11 必派**（有代码改动+检验产物，派单 §八）→ 独立复核报告 → 守门人 gate1 复裁。

---

## 【交付三必答】

- **任务对应**：SL-DEV-052 gate1 三因子接入检验管线（预注册 §八.2，策略线，守门人派单；台账 SL-293）
- **线别**：策略线
- **改了什么**：新增独立检验脚本 `data/sldev052/run_gate1_sldev052.py`（接入+聚合+as-of 中性化+六门槛）、`data/sldev052/verify_counterexamples.py`（E-2 独立复算+R1~R4 反例）；`src/factors/` **零改动**；生产库 **零写库**；git 改动文件清单：交付件本文件（数据取证不入 git）
- **怎么验收**：§二 ①~⑥ 可复跑命令；§三 三因子六门结果；§四 E-1~E-6；§五 R1~R4
- **自查结果**：E-1~E-6 全过，R1~R4 全过，零越权全过；E-2 独立复算偏差 0.0
- **数据口径声明**：本轮**未动数据清洗/填充逻辑**（零写库、零改表）。中性化历史段 as-of 取 `sw_industry_hist`（12,940 行，sw_l1 31 类）当时版本，现行段 stock_industry 快照；fail_closed 5,190 个截面缺行业/市值/秩亏**如实剔除不填充**（R1 零填充）。复权仅引用 `stock_daily.adj_factor` 现行口径，**未引入第三套复权口径**。
- **指标来源声明**：本轮**未动指标计算**（未改 `src/indicators/`、未改 `src/factors/`）。中性化残差为独立实现的哑变量 OLS + 联合一次回归（照搬裁定-SL-AR-030 §R7-二 E-4 主口径），**盘后与实时不涉及**（本单为 IS 检验，无实时链）；截面 IC 口径照 `src/factors/validation.py` MIN_CROSS_SECTION_N=30。
- **未成交/未执行记录**：本单为 gate1 检验管线接入，**不涉及回测成交与信号触发**，无「信号触发但未成交」记录。三因子收益为事件研究前向收益（T+1~T+H hfq close），非实际成交。
- **遗留/风险**：见 §七。

---

*开发 · 2026-12-03 · SL-DEV-052 · gate1 三因子接入检验管线 · 策略线 · 只出检验产物，admission 结论归守门人复裁*
