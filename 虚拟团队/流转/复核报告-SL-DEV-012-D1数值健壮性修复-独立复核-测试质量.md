# 复核报告 · SL-DEV-012 · D1 数值健壮性修复（独立复核 · 测试/质量）

> **产出会话：测试/质量（真独立会话，非 PM/开发/守门人代写、非本项目编排的子代理）**
> **复核对象**：`虚拟团队/流转/交付-SL-DEV-012-D1数值健壮性修复-开发.md`（开发 08:3x 交付）
> **依据派单**：`虚拟团队/流转/派单-SL-DEV-012-D1数值健壮性修复-开发.md`（索引 #164，08:2x）
> **复核时间**：2026-11-14 10:1x（本报告文件新建，晚于派单 08:2x 与交付 08:3x）
> **复核方式**：只读源码核查 + 独立构造验证脚本（残差不变性 + 不掩盖真秩亏）+ 单测重跑 + mtime 核验；**未采信开发/PM/守门人自述**，全部自行重跑。
> **解释器**：`C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe`（禁止裸 `python`）
> **关键声明**：**不采信 08:3x 自审报告、不采信开发自述、不采信 PM 粗评结论**，本报告全部基于自行重跑。

---

## 一、复核结论：**通过**

独立重跑全部核查项，SL-DEV-012 的 D1 数值健壮性修复**达成派单 §三 全部 7 项验收标准**，零回归、零越权、未掩盖真·秩亏。发现 3 项**非阻断**改进建议（见 §六），均不影响本次验收通过。

核心结论一句话：`_ols_residual` 在判秩前丢弃"真零方差"列（`var>0` 判据、截距列显式保护），恢复被误判秩亏的期次，残差数学等价；对结构性共线（各列方差均>0）**仍判秩亏抛错**，未误放行。

---

## 二、验收 7 项逐项判据表

| # | 验收项 | 达成判据（派单 §三） | 独立核查证据 | 结论 |
|---|---|---|---|---|
| 1 | 零方差列修复生效 | 构造"单行业单票被剔"场景，修复后不再抛"秩亏"、正常出残差 | 源码 `preprocess.py:186-193` 判秩前丢列；单测 `test_zero_var_dummy_col_no_longer_rank_deficient`/`_joint_mode` 通过；开发诊断 10 场景 recovery_rate=1.0 | ✅ 达成 |
| 2 | 残差数学不变 | 无零方差列正常输入，修复前后残差逐值一致（0/浮点级容差） | 独立脚本 8 seeds 联合口径 `max|new-old| = 0.000e+00`（精确一致，非仅容差内）；恢复期 `max|new − 手动剔零方差列 lstsq| = 0.000e+00` | ✅ 达成（精确逐值一致） |
| 3 | 截距列保护 | 截距列永不被丢 | 源码 `preprocess.py:189` `keep[0] = True` 显式保护；单测 `test_intercept_col_never_dropped`/`test_intercept_survives_when_all_dummies_zero` 通过 | ✅ 达成 |
| 4 | 不静默 | 丢零方差列时 diag 留痕 `dropped_zero_var_cols` | 源码 `preprocess.py:192` `diag["dropped_zero_var_cols"] += n_drop`，秩亏 detail 亦带（L198）；单测多处断言 diag 计数 | ✅ 达成 |
| 5 | 口径零改动 | MAD/行业中性/市值中性/Z-score 四步口径与顺序不变；其他 fail-closed 分支全保留 | 四步实现（`step_winsorize`/`step_industry_neutralize`/`step_mktcap_neutralize`/`step_zscore`）、`MIN_FIT_N`、`DEFAULT_CONFIG`/`JOINT_NEUTRALIZE_CONFIG` 均未触碰；单测 `test_no_industry`/`test_no_mktcap`/`test_insufficient_sample`/`test_industry_single_category`/`test_genuine_rank_deficiency` 全过（仍抛） | ✅ 达成 |
| 6 | 零回归 | 既有相关单测全过，无 pass→fail | 独立跑指定 5 文件：**95 passed**（新增 11 + 既有 84），与 PM 机械校验一致；单跑新增 **11 passed** | ✅ 达成 |
| 7 | 零越权 | 只改 `preprocess.py`+测试；不写库/注册表、不判 gate、不进阶段 3、不触样本外、不碰 alpha158 收敛逻辑 | mtime 核验（见 §五）：仅 `preprocess.py`(08:28)、新增测试(08:28)、`data/sl-dev012/`(08:31) 晚于派单；`alpha158.py`(11-13)、`registry.py`(11-13)、`pipeline.py`(11-13)、红线文档(00:56)、生产库(≤02:27) 均早于本次；诊断脚本纯计算不连库 | ✅ 达成 |

---

## 三、修复段源码五要点确认（核查1）

读 `src/factors/preprocess.py` `_ols_residual`（L138-204）修复段 L182-199：

| 要点 | 源码位置 | 确认 |
|---|---|---|
| ① 判秩前丢零方差列 | L186-188 `Xok=X[ok]; var=Xok.var(axis=0); keep=(var>0)`，L193 `Xok=Xok[:,keep]`，先于 L194 `matrix_rank(Xok)` | ✅ 丢列在判秩**之前** |
| ② 截距列 `keep[0]` 保护 | L189 `keep[0] = True` | ✅ 显式强制保留第 0 列 |
| ③ diag 留痕不静默 | L191-192 `if n_drop>0: diag["dropped_zero_var_cols"]+=n_drop`；秩亏 detail L198 带 `dropped_zero_var_cols` | ✅ 丢弃必留痕，秩亏 detail 亦携带 |
| ④ 四步口径与顺序零改动 | `step_winsorize`/`step_industry_neutralize`/`step_mktcap_neutralize`/`step_zscore`、`STEPS`、两套 CONFIG、`MIN_FIT_N=3` 全未改；仅改 `_ols_residual` 判秩段 | ✅ 零改动 |
| ⑤ 其他 fail-closed 分支保留 | `use_mv` 且 `mv is None`(L149)、`use_ind` 且 `industry is None`(L156)、行业全空(L161)、行业无区分度(L166)、样本不足(L179)、**秩亏(L195，丢列后仍判)** —— 全部保留且抛 `PreprocessDataMissing` | ✅ 全保留 |

> 说明：截距列全 1，`var>0` 本不会过滤它，`keep[0]=True` 是**显式冗余保护**（防浮点边界 + 表达代码意图），合理。

---

## 四、关键证据：残差不变性 + 不掩盖真秩亏（核查2/3）

### 4.1 残差数学不变性（独立构造，非采信单测）

自写只读脚本（已跑毕删除，命令与输出见 §七），构造**无零方差列**的联合口径输入（`use_mv+use_ind`，行业均匀分布、市值随机），8 seeds 对照新逻辑 `_ols_residual` 与旧逻辑（复刻：不丢列 + 秩亏即抛 + lstsq 于全列）：

```
seed=0..7  dropped=0  max|new-old|=0.000e+00
>> 8 seeds 全部零丢列，残差最大逐值差 = 0.000e+00  PASS(浮点级)
```

**精确逐值一致（差=0，非仅 1e-10 容差内）**，确证对原本能通过的期，修复零影响。

### 4.2 恢复期数学等价

构造"行业 G 仅 1 票且被剔→G 哑变量整列 0"场景：

```
dropped_zero_var_cols = 1
max|new − manual_dropcol_lstsq| = 0.000e+00  PASS(数学等价)
```

新逻辑残差 = "手动剔零方差列后再 lstsq"的参照解，逐值相等。数学上：零方差列 `c` 满足 `X[:,c]=0`，其法方程 `(XᵀX)β=Xᵀy` 中该列对应行/列全 0，任何解下 `X[:,c]·β_c=0`，对拟合值/残差无贡献——剔列后 `lstsq` 于满秩矩阵的解即原满秩解，**数学等价成立**。

### 4.3 不掩盖真·秩亏（本次复核重点）

独立构造**结构性共线**（每行业固定市值 → `log(mv)` 是行业哑变量的线性组合，各列方差均>0、无零方差列）：

```
B1 结构共线(每行业固定市值): 新逻辑 抛错='设计矩阵秩亏，回归不可识别'  dropped_zero_var_cols=0  PASS(仍判秩亏)
```

**关键**：`dropped_zero_var_cols=0` —— 新逻辑**未丢任何列**，因各列 `var>0` 均通过 `keep` 过滤，`matrix_rank` 照旧识别出结构性秩亏并抛错。确证 `var>0` 判据**只丢"真零方差"列，结构性共线不被错误放行**。

辅证 B2（`log(mv)` 三分位分箱做行业，与市值强共线但未达秩亏）：新逻辑不抛——说明它**只丢零方差列、不乱抛**，介于"零方差可恢复"与"结构共线须抛"之间的边界处理正确。

既有 `tests/test_preprocess_failclosed.py::test_rank_deficient_raises`（市值与行业完全共线）修复后**仍正确抛秩亏**，与本独立构造 B1 相互印证。

---

## 五、零越权核验（核查5）

### 5.1 改动文件 mtime（晚于派单 08:2x = 本次改动）

| 文件 | mtime | 性质 |
|---|---|---|
| `src/factors/preprocess.py` | 2026-11-14 08:28 | 生产代码（派单授权） |
| `tests/test_preprocess_zero_var_cols.py` | 2026-11-14 08:28 | 新增测试（派单授权） |
| `data/sl-dev012/diag_rankdef_recovery.py` | 2026-11-14 08:31 | 诊断脚本（派单 §五.4 授权） |
| `data/sl-dev012/rankdef_recovery.json` | 2026-11-14 08:31 | 诊断输出 |

### 5.2 未触碰边界（mtime 均早于本次 08:2x）

| 文件 | mtime | 判定 |
|---|---|---|
| `src/factors/alpha158.py` | 2026-11-13 23:10 | ✅ 未碰 |
| `src/factors/registry.py` | 2026-11-13 23:00 | ✅ 未碰 |
| `src/factors/pipeline.py` | 2026-11-13 17:12 | ✅ 未碰 |
| `虚拟团队/01-红线与约束.md` | 2026-11-14 00:56 | ✅ 未碰 |
| `data/fusiontrader.db`（生产库） | 2026-11-14 02:27 | ✅ 未写（早于 08:2x） |
| `data/fusiontrader_slim.db` | 2026-11-13 20:09 | ✅ 未写（pytest 仅读，mtime 未变） |
| `data/store_sys_margin.db` | 2026-11-14 00:38 | ✅ 未写 |
| `src/factors/indicators/`、`alpha158_subset.py`、`factor_registry.py` | — | ✅ 不存在/未变更 |

诊断脚本 `diag_rankdef_recovery.py` 经通读确认**纯计算**：仅 `json.dump` 写自己的 `rankdef_recovery.json`，无 DB 连接/读写、不产 IC、不判 gate、不触样本外。**零越权成立**。

---

## 六、缺陷清单（均非阻断）

| # | 严重度 | 是否阻断 | 描述 | 建议 |
|---|---|---|---|---|
| 1 | 低 | 否 | `keep = var > 0` 用严格 `>0` 判零方差。浮点精度下，本应严格为 0 的列若因舍入出现极小非零方差（如 1e-30），会逃过过滤仍被判秩亏抛错。实际哑变量整列 0 是精确 0、不受影响；且即使丢掉近零方差列，残差影响可忽略，风险极低。 | 可选：改 `var > tol`（tol 取 `np.finfo(float).tiny` 或相对阈值 `max(var)*1e-12`）更稳健；非必需。 |
| 2 | 低 | 否 | `dropped_zero_var_cols` 只记**总数**，未区分丢弃的是行业哑变量列还是退化的 `log(mv)` 市值列。若某期市值列因全样本同市值退化被当零方差列丢掉，市值中性化实际退化为"仅截距去均值"，diag 无法直接看出丢的是哪一类列。 | 可选：diag 改记 `dropped_zero_var_col_idx`（列索引列表）或分列型计数，提升可审计性。 |
| 3 | 信息 | 否 | 修复针对"真零方差列"。对**近似共线但方差非零**的病态设计矩阵（条件数极大、`matrix_rank` 不判亏），修复不改变行为——这是 `matrix_rank` 既有阈值的固有限制，不在本单范围，非缺陷。 | 留档备查；如后续出现病态期可另立单。 |

**阻断性缺陷：无。** 上述 3 项均为可读性/可审计性/边界稳健性的改进建议，不影响本次 7 项验收达成。

---

## 七、可复跑命令与输出

### 7.1 独立复核脚本（残差不变性 + 不掩盖真秩亏）

本会话自写只读脚本（复核毕已删除，不留在产线），核心逻辑：复刻旧逻辑 `_legacy_ols_residual`（不丢列+秩亏即抛+lstsq 全列），与新逻辑 `_ols_residual` 对拍；并构造结构性共线场景验证仍抛。关键输出：

```
A. 残差数学不变性（无零方差列，联合口径）8 seeds → max|new-old|=0.000e+00  PASS
C. 零方差列恢复期 → dropped=1, max|new − 手动剔列 lstsq|=0.000e+00  PASS(数学等价)
B. 不掩盖真秩亏 B1 结构共线 → 抛'设计矩阵秩亏'，dropped_zero_var_cols=0  PASS
```

### 7.2 单测零回归（独立重跑）

```
FT_TEST_DB=data/fusiontrader_slim.db \
C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe -m pytest \
  tests/test_preprocess_zero_var_cols.py tests/test_factors_preprocess.py \
  tests/test_preprocess_failclosed.py tests/test_alpha158.py tests/test_alpha158_subset.py -q
→ 95 passed in 5.64s

单跑新增：pytest tests/test_preprocess_zero_var_cols.py -q → 11 passed in 1.00s
```

与 PM 机械校验（95 passed）一致；开发自报既有 120 passed 为含 `test_factors_registry.py` 的更广集合，与本复核 5 文件范围不冲突，均零回归。

---

## 八、不含项声明

本复核报告**不含** gate 判定、**不含**因子有效性结论（IC/IR/胜率等）、**不含**阶段 3 决策、**不含**预注册、**不含** A6 36 格重跑（属另一单）——这些属守门人/PM/评估会话职责。本会话仅做只读复核 + 单测重跑 + 轻量独立验证，未改任何源码/测试/库/gate。

---

**复核人**：测试/质量（真独立复核会话）
**结论**：**通过**
**落盘**：`虚拟团队/流转/复核报告-SL-DEV-012-D1数值健壮性修复-独立复核-测试质量.md`