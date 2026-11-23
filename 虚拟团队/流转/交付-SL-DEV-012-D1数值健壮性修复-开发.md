# 交付 · SL-DEV-012 · D1 数值健壮性修复（开发）

> **产出会话：开发**（策略线 · 开发，独立执行；PM/守门人不代跑）
> 派单：`派单-SL-DEV-012-D1数值健壮性修复-开发.md`（索引 #164）
> 结论标签：**D1 数值健壮性修复，不改口径**
> 交付时间：2026-11-14

---

## 一、结论（一句话）

`src/factors/preprocess.py` 的 `_ols_residual` 已在 `matrix_rank` 判秩**之前**丢弃 `X[ok]` 的零方差列（截距列除外），并在 `diag` 记 `dropped_zero_var_cols` 不静默；四步预处理口径与顺序、`MIN_FIT_N` 及其他 fail-closed 分支**零改动**。新增 11 项单测全过，既有相关单测 120 项全过（零回归）。

---

## 二、修复内容（`_ols_residual` 判秩前丢零方差列）

### 修复前（问题代码）

```python
n_ok = int(ok.sum())
if n_ok < MIN_FIT_N:
    raise PreprocessDataMissing(step, "有效样本不足，无法回归", ...)
rank = int(np.linalg.matrix_rank(X[ok]))          # 在未剔零方差列的矩阵上算秩
if rank < X.shape[1]:
    raise PreprocessDataMissing(step, "设计矩阵秩亏，回归不可识别", ...)  # 整期失败丢弃
beta, *_ = np.linalg.lstsq(X[ok], v.to_numpy(float)[ok], rcond=None)
out.iloc[np.where(ok)[0]] = v.to_numpy(float)[ok] - X[ok] @ beta
```

### 修复后

```python
n_ok = int(ok.sum())
if n_ok < MIN_FIT_N:
    raise PreprocessDataMissing(step, "有效样本不足，无法回归", ...)
# 判秩前丢弃零方差列（业界标准：零方差列不携带任何信息，对残差无贡献）。
# 截距列（第 0 列，全 1）是回归必须项，永不丢弃。被剔行的行业哑变量可能整列变 0，
# 若不先丢弃会在 matrix_rank 上被误判为秩亏 → 整期失败；丢掉零信息列即可恢复满秩。
# 这是"丢零信息列后可算"，不是降级，故在 diag 留痕（不静默）而非抛错。
Xok = X[ok]
var = Xok.var(axis=0)
keep = (var > 0)
keep[0] = True  # 截距列保护
n_drop = int((~keep).sum())
if n_drop > 0:
    diag["dropped_zero_var_cols"] = diag.get("dropped_zero_var_cols", 0) + n_drop
    Xok = Xok[:, keep]
rank = int(np.linalg.matrix_rank(Xok))
if rank < Xok.shape[1]:
    raise PreprocessDataMissing(step, "设计矩阵秩亏，回归不可识别",
        detail={"rank": rank, "n_cols": int(Xok.shape[1]),
                "valid": n_ok, "dropped_zero_var_cols": n_drop})
beta, *_ = np.linalg.lstsq(Xok, v.to_numpy(float)[ok], rcond=None)
out = v.copy()
out.iloc[np.where(ok)[0]] = v.to_numpy(float)[ok] - Xok @ beta
```

### 设计要点

| 要求 | 实现 |
|---|---|
| 截距列永不丢 | `keep[0] = True` 强制保留第 0 列（全 1，方差恒>0，本不会被 `var>0` 过滤，显式保护） |
| 仅丢 ok 子集零方差列 | `Xok = X[ok]` 后 `var = Xok.var(axis=0)`，`keep = var > 0`；只丢在 ok 子集上方差为 0 的列（含全 0 哑变量、退化 log(mv) 列） |
| 残差数学不变 | 零方差列乘任何系数都是常数（0 或与截距共线），对拟合值/残差无贡献；剔列后 `lstsq` 在满秩矩阵上解，与旧逻辑对**原本能通过**的期逐值一致；对**原本秩亏被抛**的期恢复可算 |
| 不静默 | 丢弃时 `diag["dropped_zero_var_cols"] += n_drop`；秩亏 detail 也带 `dropped_zero_var_cols`。沿用 fail-closed 不静默纪律，只是从"抛错弃期"改为"丢零信息列后可算" |
| 口径零改动 | 未触碰 MAD→行业中性化→市值中性化→Z-score 四步的口径与顺序；未改 `MIN_FIT_N`；未改其他 `PreprocessDataMissing` 抛错分支（无行业/无市值/样本不足/行业无区分度） |

> **不掩盖真·秩亏**：`var > 0` 只丢"真零方差"列。像"市值与行业完全共线"（每行业固定市值，各列方差均>0、但结构性共线）的期，**仍会判秩亏并抛错**——零方差列修复不掩盖结构性共线（见单测 `test_genuine_rank_deficiency_still_raises`）。

---

## 三、修复前后对比（秩亏期恢复数）

### 3.1 生产口径影响（引自 SL-DEV-010 实测，非本单重跑）

SL-DEV-010 的 A6 36 格评估实测：daily 剔 109 期（**其中 79 期秩亏**）、weekly 20 期、monthly 31 期；合计约 13% 覆盖率损失，集中在早期（两融票池小、单行业票少更易触发）。测试独立复核确证 `rankdef_all_recoverable=true`——每秩亏期 `zero_dummy_cols≥1` 恒成立，丢零方差列即恢复满秩。

> **本单不重跑 36 格**（A6 重跑属另一单，红线禁止跑长任务）。上表为 SL-DEV-010 已有实测，本单修复即针对这批秩亏期。

### 3.2 小样本只读诊断佐证（本单产出，落 `data/sl-dev012/`）

脚本 `data/sl-dev012/diag_rankdef_recovery.py`（纯计算、只读语义、不写库/不产 IC）：构造 10 个代表性截面（代码池 sh/sz 合成、真实行业映射逻辑），每场景含若干"单行业仅 1 票且被 ok 剔除"→ 哑变量整列变 0；对每个截面同时跑【旧逻辑】与【新逻辑】`_ols_residual`。

结果 `data/sl-dev012/rankdef_recovery.json`：

```json
{
  "scenarios": 10,
  "rankdef_old": 10,
  "recovered_new": 10,
  "recovery_rate": 1.0,
  "other_failclosed_still_raise": 0,
  "dropped_zero_var_cols_total": 30
}
```

- **rankdef_old=10 / recovered_new=10 / recovery_rate=1.0**：10 个秩亏场景 100% 恢复可算；
- **other_failclosed_still_raise=0**：无任何"非零方差导致的 fail-closed"被误放行；
- **dropped_zero_var_cols_total=30**：共丢 30 个零信息列（每场景 3 个单票行业 → 各丢 1 哑变量列）。

---

## 四、单测 passed 数

### 4.1 新增单测（`tests/test_preprocess_zero_var_cols.py`）：**11 passed**

| # | 用例 | 覆盖点 |
|---|---|---|
| 1 | `test_zero_var_dummy_col_no_longer_rank_deficient` | 单行业单票被剔→不再秩亏、正常出残差、diag 记 dropped |
| 2 | `test_zero_var_dummy_col_joint_mode` | 联合口径（行业+市值）同样不再秩亏 |
| 3 | `test_residual_unchanged_when_no_zero_var_cols` | 无零方差列正常输入，残差与旧逻辑逐值一致（atol=1e-10）、dropped=0 |
| 4 | `test_residual_unchanged_recovered_period_matches_drop_col_solution` | 恢复期残差 = "手动剔零方差列后再 lstsq"的数学等价解 |
| 5 | `test_intercept_col_never_dropped` | 截距列（全1）永不进丢弃集合 |
| 6 | `test_intercept_survives_when_all_dummies_zero` | 唯一哑变量也全0被丢时，截距仍在、回归仍可识别 |
| 7 | `test_no_industry_still_raises` | 无行业映射仍抛 |
| 8 | `test_no_mktcap_still_raises` | 无市值仍抛 |
| 9 | `test_insufficient_sample_still_raises` | 样本不足仍抛 |
| 10 | `test_industry_single_category_still_raises` | 行业无区分度仍抛 |
| 11 | `test_genuine_rank_deficiency_still_raises` | 真·秩亏（结构性共线、无零方差列）仍抛，不被掩盖 |

### 4.2 既有相关单测：**120 passed（零回归）**

```
FT_TEST_DB=data/fusiontrader_slim.db pytest \
  tests/test_factors_preprocess.py tests/test_preprocess_failclosed.py \
  tests/test_factors_registry.py tests/test_alpha158.py tests/test_alpha158_subset.py
→ 120 passed in 6.52s
```

其中 `test_preprocess_failclosed.py` 含 `test_rank_deficient_raises`（市值与行业共线的结构性秩亏）——修复后**仍正确抛秩亏**，证明零方差列修复未误放行真秩亏。无一处由 pass 转 fail。

> 说明：alpha158 测试仅引用 `src.factors.alpha158*`/`registry`，不引用 `preprocess`；`src/factors/__init__.py` 仅惰性导出 `StandardizePipeline`/配置常量。本次改动不影响 alpha158 计算路径（已由上述 120 项佐证）。

---

## 五、逐项验收判据表（对齐派单 §三 7 项）

| # | 验收项 | 达成判据 | 结论 |
|---|---|---|---|
| 1 | 零方差列修复生效 | 构造"单行业单票被剔"场景：修复后不再抛"秩亏"、正常出残差 | ✅ 达成（单测 #1/#2 + 诊断 10/10 恢复） |
| 2 | 残差数学不变 | 无零方差列正常输入，修复前后残差逐值一致（容差 0/浮点级） | ✅ 达成（单测 #3 atol=1e-10、#4 数学等价） |
| 3 | 截距列保护 | 截距列永不被丢 | ✅ 达成（`keep[0]=True` 显式保护 + 单测 #5/#6） |
| 4 | 不静默 | 丢弃零方差列时 diag 留痕 `dropped_zero_var_cols` | ✅ 达成（`diag[...]+=n_drop`，秩亏 detail 也带） |
| 5 | 口径零改动 | MAD/行业中性/市值中性/Z-score 四步口径与顺序不变；其他 fail-closed 分支全保留 | ✅ 达成（四步与 `MIN_FIT_N` 未触碰；无行业/无市值/样本不足/行业无区分度仍抛，单测 #7–#11） |
| 6 | 零回归 | 既有相关单测全过（记录 passed 数），无 pass→fail | ✅ 达成（既有 120 passed，新增 11 passed） |
| 7 | 零越权 | 只改 `preprocess.py` + 测试；不写生产库/注册表、不判 gate、不进阶段 3、不触样本外、不发预注册、不碰 alpha158 收敛逻辑 | ✅ 达成（见 §六） |

---

## 六、零越权证据

### 6.1 本次改动的文件（全部）

| 文件 | 类型 | 改动 |
|---|---|---|
| `src/factors/preprocess.py` | 生产代码（派单授权） | 仅改 `_ols_residual` 判秩段：判秩前丢零方差列 + diag 留痕 |
| `tests/test_preprocess_zero_var_cols.py` | 新增测试（派单授权） | 11 项零方差列场景/回归不变/截距保护/其他分支仍抛 |
| `data/sl-dev012/diag_rankdef_recovery.py` | 诊断脚本（派单 §五.4 授权落 `data/sl-dev012/`） | 只读小样本秩亏恢复佐证，纯计算 |
| `data/sl-dev012/rankdef_recovery.json` | 诊断结果 | 上述脚本输出 |

### 6.2 未触碰的文件/边界（红线核验）

- 未改 `alpha158*.py`、`registry*.py`、`pipeline.py`、`indicators/`、`01-红线与约束.md`；
- 未写生产库/注册表/分钟库（诊断脚本纯计算、未连库读写）；
- 未判 gate、未进阶段 3、未触样本外、未发预注册；
- 未跑长任务（未重跑 A6 36 格，仅跑单测 + 轻量只读诊断）；
- 未碰 alpha158 收敛逻辑（白名单/门禁/子集）。

---

## 七、不含项声明

本交付**不含** gate 判定、**不含**因子有效性结论（IC/IR/胜率等）、**不含**阶段 3 决策、**不含**预注册——这些属守门人/PM/评估会话职责，开发会话不越权。

---

*交付 · SL-DEV-012 · D1 数值健壮性修复 · 产出会话：开发 · 2026-11-14*
