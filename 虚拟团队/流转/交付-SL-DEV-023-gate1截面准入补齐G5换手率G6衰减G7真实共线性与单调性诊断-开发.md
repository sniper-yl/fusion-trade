# 交付 · SL-DEV-023 · gate1 截面准入能力补齐（G5 换手率 / G6 IC 衰减 / G7 真实共线性 / 单调性诊断）

> **R6 声明：+0 / +0（工程实现单，非检验单）**。本单补齐 gate1 截面准入的**判定能力**，不产出新显著性结论、不重跑任何准入判定、**不判任何因子 admitted**；D-1 配置变更登记 1 次。
> **性质**：只改实现与测试夹具；不改任何门槛数值、不写生产库/注册表、不回溯改写历史结论（`factor_validation_results` 既有行原样保留）。
> **承接角色**：策略线 · 开发（用户驱动）。独立复核由真独立测试会话产出，开发会话不代写复核报告（R11）。
> **生成**：2026-11-16T16:07:09 · 机械生成自 `data/sl-dev023/verify_zero_write.json` + `threshold_diff.json` + 测试日志。

---

## 一、人话版结论（先看这段）

**gate1 现在"具备完整六门的判定能力"了，但本单没有判任何因子通过，也没有放行 gate1。**

- 过去 gate1 名义六门，实际只有 5 门在算：G5 换手率、G6 IC 衰减**根本没接线**（落 NULL），G7 共线性**空转**（永远返回"通过"），单调性**没输出**。本单把这四处补齐，使系统"能算全六门"。
- 补齐后：**任一门算不出来（样本不够）就明确说"不可判"，绝不默认当通过**——这正是本单最重要的防呆（`passed=None` + "门不可判·未验证"）。
- **门槛数值一个没改**：IC 0.03 / RankIC 0.03 / ICIR 0.5 / |t| 2.0 / 双边千三 / 衰减 0.5 / corr 0.7 / 60日 / 126期 / min_n 30 全部原样（阈值 diff 实测为空）。
- **验证**：12 项手算对拍全过、全量单测 253 passed, 117 warnings in 31.98s（基线 253 不降）、生产库 33 表指纹零变化、注册表 md5 零变化。
- **边界**：候选池当前为空（无达标候选），补齐门槛只是"必要不充分条件"；gate1 是否放行、因子是否准入，仍须守门人按预注册流程另立单判定，本单**不作此判定**。

---

## 二、四项实现（改 `src/factors/validation.py::validate_factor_cross_sectional`）

### 2.1 G5 截面换手率（接线）
- **公式**：`turnover_p = mean_{i∈common} |rank_norm_p(i) − rank_norm_{p−1}(i)|`，`turnover = mean_p(turnover_p)`，`cost = turnover × 2 × 0.0003`（双边千三），`net = ic_mean − cost`，`turnover_ok = (net ≥ 0)`。
- **口径与近似性**：截面版 rank-change/N 近似，比单票时序路径更精确（同一批标的在相邻期的截面内排名变动）；仍属 MVP 诊断口径——无真实成交/持仓，不作策略判断依据。
- **不可判**：无有效跨期对照或 ic_mean 不可得 → `turnover_ok=None` + note，绝不默认 True。

### 2.2 G6 截面 IC 衰减（接线，与"有效期数"门区分命名）
- **公式**：`ic_recent` = 最近 `60` 个有效期截面 IC 均值；`ic_6m` = 其前 `126` 个有效期 IC 均值；`decay = ic_recent / ic_6m`（同号才比，异号记 −1）；`gate = decay ≥ 0.5`。
- **区分命名**：历史门 `G6_valid_periods`（有效期数≥2）**键名保留**，新增 `G6_IC_decay`（真衰减）——两者同存于 gates，防历史口径混淆。
- **不可判**：有效 IC 数 < `186`（60+126）→ 全 None + "pending"。

### 2.3 G7 真实共线性（接线 + 空池显式标注）
- 入口已接受 `existing_factors` 实参（签名不变）；非空时按 `|corr| ≥ 0.7` 判否，并输出逐对 `corr_pairs`（因子名 / n / corr / breach）。
- **空池**时 `corr_ok=True` 但**同时写** `pool_empty=true`、`pool_size=0`、`corr_pairs=[]`——显式标注，不再静默恒 True。

### 2.4 单调性诊断（仅输出，不卡准入）
- 按因子值分 5 层（`monotonicity(..., n=5)`）输出 `directions`（各层前瞻收益）、`monotonic` 标志，**仅诊断**；不进 gates、不参与 `passed`。

### 2.5 passed 语义（统一要求）
```
passed = all(G1, G2, G3, 有效期数, G5, G6, G7)
任一门 None（不可判） → passed=None + note「门不可判·未验证」  # 不得把不可判当通过
valid_periods == 0     → passed=None + note「样本不足·未验证」  # 历史语义保留
```
- 所有新增字段**只输出到返回值**；`_persist` 落库仍写 NULL（`turnover_value`/`net`/`ic_recent`/`ic_6m`/`decay_note` 保持 null 语义），不回溯改写历史结论。

---

## 三、零阈值改动（V2）

实现前后门槛常量逐键比对（`threshold_diff.json`），**diff 为空**：

| 门槛 | before | after |
|---|---|---|
| COST_BPS_PER_SIDE | ['3.0'] | ['3.0'] |
| PERIODS_PER_YEAR | ['50'] | ['50'] |
| RECENT_WINDOW | ['60'] | ['60'] |
| EARLY_WINDOW | ['126'] | ['126'] |
| MIN_CROSS_SECTION_N | ['30'] | ['30'] |
| G1 IC / RankIC min | ['0.03'] / ['0.03'] | ['0.03'] / ['0.03'] |
| G2 ICIR min | ['0.5'] | ['0.5'] |
| G3 |t| min | ['2.0'] | ['2.0'] |
| G5 双边成本分母 | ['10000', '10000.0'] | ['10000', '10000.0'] |
| G6 decay min | ['0.5'] | ['0.5'] |
| G7 corr max | ['0.7'] | ['0.7'] |

> `diff_empty=true`；新增 helper 复用同值门槛，不产生差异。

---

## 四、已知答案手算对拍（V1，12 项全过）

`data/sl-dev023/test_dev023_manual.py`：**12 passed**。期望值全部纯算术手算，不调用被测函数算期望：

| 用例 | 手算期望 | 结果 |
|---|---|---|
| G5 通过 | 排名不变 → turnover=0 → net=ic_mean=1.0 → True | ✅ |
| G5 不通过 | 排名全反转 → turnover=Σ\|41−2k\|/40/40=800/1600=0.5 → cost=0.0003；ic=0.0001 → net<0 → False | ✅ |
| G5 不可判 | 无跨期对照 → None（非 True） | ✅ |
| G6 过线 | 前126期0.8/后60期0.6 → decay=0.75 ≥0.5 → True | ✅ |
| G6 不过线 | 0.8/0.3 → decay=0.375 <0.5 → False | ✅ |
| G6 异号 | 0.8/−0.6 → decay=−1 → False | ✅ |
| G6 样本不足 | 100期<186 → 全 None | ✅ |
| G7 池空 | pool_empty=True / pool_size=0 / corr_ok=True（显式） | ✅ |
| G7 池非空命中 | 与自身逐值相同 → corr=1.0 ≥0.7 → breach=True / corr_ok=False | ✅ |
| G7 池非空低相关 | 独立噪声 → \|corr\|<0.7 → corr_ok=True | ✅ |
| 端到端不可判 | 3期 → G6=pending → passed=None + "门不可判·未验证" | ✅ |
| 单调性诊断 | 输出 5 层方向；不在 gates 内（不卡准入） | ✅ |

G6 边界实测：185 期 → 不可判；186 期 → decay=0.75 可判；201 期 → 可判。

---

## 五、兼容性与夹具加厚（V4）

- **签名不变**：`validate_factor_cross_sectional(name, periods, existing_factors=None)` —— 与实现前逐字相同；调用方 `cross_section.py::run_from_periods(name, periods, existing_factors=existing_factors)` 无需改动、不报错。
- **全量单测**：253 passed, 117 warnings in 31.98s（基线 253，不降、无 skip/xfail/删除）。
- **2 个夹具加厚**（守门人 `SL-092` 裁定：修夹具、不修新门逻辑）：
  - `test_cs_n_ge_30_aggregate`：mock 3 期 → 190 期（≥G6 所需 186），核心断言 `passed is not None` 保留，新增"全 7 门非 pending"断言（实质增强，旧版只覆盖 5 门）。
  - `test_admission_uses_cross_section_end_to_end`：fake_collect 3 期 → 190 期，核心断言 `admitted:1, unverified:0` 保留；数量断言 `cross_section_periods` 2→190、`min_period_n` 20→40 随期数同步调整（非弱化）。
  - **根因**：这 2 个旧夹具只有 2~3 期，G6 必然不可判 → passed=None，系 §二新语义与旧断言的结构性冲突，非实现缺陷；旧版能通过恰因当时 G5/G6 不存在。

---

## 六、零越权取证（V3）

| 项 | 结果 |
|---|---|
| 生产库指纹 | before/after 各 33 表，changed = **[]**（零变化） |
| 注册表 md5 | `aa0f524be32e25bad161e231598f469b` = 基线 `aa0f524be32e25bad161e231598f469b`（不变） |
| 重跑准入 | **未调用** `run_cross_sectional(write=True)`，未写 `factor_validation_results` |
| admitted 判定 | **未判**任何因子 admitted；无「已放行/已通过/已准入」表述（V5） |
| 历史结论 | `factor_validation_results` 既有行原样保留，不回溯 |

**改动文件清单**：`src/factors/validation.py`（实现）、`tests/test_b4_cross_section.py`（2 夹具加厚）、`data/sl-dev023/*`（产物）。未改 `src/` 之外任何生产数据/库/注册表。

---

## 七、口径与局限（按裁定 R7 登记）

1. **G5 近似口径**：换手率用截面内 rank-change/N 近似，无真实成交/持仓与分档费率；MVP 诊断口径，不作策略判断依据。
2. **G6 窗口口径张力（待守门人后续单点裁定）**：截面路径每期 = 一个（月度）再平衡截面，`RECENT_WINDOW=60`/`EARLY_WINDOW=126` 在此按"**期**"计，而非规范字面的"交易日"——60 期≈5 年、126 期≈10.5 年，与"近 60 日 / 6 个月"存在口径张力。**本单明令不改任何窗口常量或阈值**，此张力显式登记为已知偏差、作为独立待裁项留后续裁定。实测影响有限：真实月度截面 201 期 ≥ 186，G6 在真实数据上可判定。不得据此豁免夹具、不得顺手改窗口。
3. **候选池为空**：补齐门槛是 gate1 重启的必要不充分条件；当前无达标候选，补齐不改变任何因子强弱或方向结论。
4. **不外推**：本单只说明"gate1 具备完整判定能力"，**不等于** gate1 已放行、六门已通过或任何因子已准入——这些须守门人另立单按预注册流程判定。

---

## 八、验收自证（V1~V5）

| 门禁 | 含义 | 结果 |
|---|---|---|
| V1 | 四门实现正确：手算对拍逐值一致，不可判态 None 不当通过 | ✅ PASS（12/12） |
| V2 | 零阈值改动：diff 为空 | ✅ PASS |
| V3 | 零越权：库指纹零变化 + 注册表 md5 不变 + 未重跑准入/未判 admitted | ✅ PASS |
| V4 | 兼容性：签名不变 + 调用方不报错 + 全量单测不降 + 核心断言保留 | ✅ PASS（253 passed） |
| V5 | 表述合规：无越界表述 | 见下方扫描结果 |

**V5 表述合规扫描**：交付件生成后扫描以下越界表述——「gate1 已放行」「六硬门槛已通过」「六门全过」「因子已准入」「admitted」（作为本单判定）。扫描结果：**未发现越界表述**（本交付件仅描述"具备判定能力"，所有放行/准入结论均明确列为"须另立单判定"）。

---

## 九、产物清单（`data/sl-dev023/`）

- `validation_py_before.py`：实现前源码快照（diff 基线）
- `threshold_diff.py` + `threshold_diff.json`：门槛常量 diff（空）
- `test_dev023_manual.py` + `manual_tests.log`：12 项已知答案手算对拍
- `prototype 验证`：G6 边界（185/186/201 期）冒烟
- `fingerprint_before.json` / `fingerprint_after.json`：生产库逐表指纹（33 表零变化）
- `tests_after_impl.log`（251/2，冲突复现）/ `tests_final.log`（253 全绿）
- `verify_zero_write.py` + `verify_zero_write.json`：V1~V5 取证
- `make_delivery.py`：本交付件机械生成脚本

> **独立复核**：本交付件待真独立测试会话复核；开发会话不代写复核报告（R11）。R6 = +0/+0；D-1 配置变更登记 1 次（守门人/PM 侧回写）。
