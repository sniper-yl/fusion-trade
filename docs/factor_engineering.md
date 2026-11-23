# 因子工程化说明（SL-DEV-009 Phase 1 · 修正重发 v2）

> 定位：因子**元数据 / 预处理 / 生命周期 / 自检 / 公式库**的基建说明。
> 边界：不写生产库、不做 gate 判定、不做因子有效性评估（属研究活动，须记账 `trials_ledger`）。

---

## 1. 模块地图

| 模块 | 行数量级 | 职责 | 状态 |
|---|---|---|---|
| `src/factors/registry.py` | ~430 | 元数据单一真相源：schema 校验、语义化版本、血缘、SQLite 持久化 | 保留（监督者未指缺陷） |
| `src/factors/preprocess.py` | ~380 | 四步标准化；**缺数据 fail-closed** | **本单修订** |
| `src/factors/lifecycle.py` | ~100 | 状态机 draft→verified→production→deprecated | 保留 |
| `src/factors/testing.py` | ~330 | IC/IR/换手/衰减/相关性/拥挤度自检；`IS_ADMISSION_BASIS=False` | 保留 |
| `src/factors/margin.py` | ~80 | 4 个两融因子（SL-DEV-005/007 逐字迁入） | 保留 |
| `src/factors/alpha158.py` | ~1300 | 158 个 Alpha158 因子（纯 pandas，无 pyqlib） | 新增 |
| `src/factors/alpha158_expressions.py` | ~370 | 158 条表达式映射 + 名字表 + 算子表 | 新增 |
| `src/factors/alpha158_registry.py` | ~95 | 批量注册 158 因子 + 清单覆盖校验 | 新增 |
| `config/factor_catalog.json` | 185 条 | **可指认的因子清单**（文件:行号 + 族别 + 来源档位） | 新增 |

## 2. 数据流

```
stock_daily / daily_market_cap / margin 快照
        │
        ▼
src.indicators.compute_all(df)        23 个内置指标（技术/资金/基本面/情绪）
src.factors.margin.compute_all(df)    4 个两融因子
src.factors.alpha158.compute_all(df)  158 个 Alpha158 因子
        │
        ▼
StandardizePipeline.run(factor, mv=…, industry=…)   四步标准化（fail-closed）
        │  ← 旁路标记写在 Series.attrs
        ▼
testing.evaluate(...)   自检（不作准入依据）
```

## 3. 注册表用法

```python
from src.factors import FactorRegistry, seed_builtin, register_alpha158

with FactorRegistry() as r:            # 默认 data/factor_registry/factor_registry.sqlite
    seed_builtin(r)                    # 23 内置 + 4 两融
    register_alpha158(r)               # 158 Alpha158 → 共 185
    m = r.get("alpha158_rolling_5_roc")
    print(m.version, m.category, m.formula)
```

要点：

- `factor_id` 不可修改（身份字段）；`update(..., bump="auto")`：改 `formula/params/dependencies` → minor，其余 → patch。
- 血缘双写：`meta.lineage["changes"]`（截断 50 条）+ `factor_lineage` 表（append-only 全量）。
- `set_metrics()` / `set_gate_status()` **不改版本号**（观测值不是口径）。

## 4. 预处理：fail-closed 语义

| 情形 | 旧行为（已废弃） | 现行为 |
|---|---|---|
| `industry is None` | 记 diag 后 `return v` | **抛 `PreprocessDataMissing`** |
| 行业标签全空 | 同上 | 抛错（写明 valid_industry=0） |
| 行业只有一个类别 | 退化为去均值 | 抛错（无区分度） |
| 设计矩阵秩亏 | 记 diag 后 `return v` | 抛错（附 rank / n_cols） |
| `mv is None`（市值中性化） | 记 diag 后 `return v` | 抛错 |
| 联合中性化缺市值 | **静默退化为仅行业** | 抛错（不得偷换口径） |
| 有效样本 < 3 | 记 diag 后 `return v` | 抛错（附 valid） |
| 截面标准差 = 0 | 记 diag 后 `return v` | 抛错 |
| MAD = 0（去极值） | 不裁剪 | 不裁剪 + `attrs["degenerate_steps"]` 标记（数学空操作，见下） |

**MAD=0 为何不抛错**：中位数 ± k×0 退化为中位数，按字面裁剪会把离散因子
（涨停标记：多数 0、少数 1）全部压成 0；MAD=0 意味着"无需去极值"，是正确结果而非降级。

### 4.1 显式 fallback（唯一允许的降级）

```python
cfg = {
  "steps": [{"name": "industry_neutralize"}, {"name": "zscore"}],
  "fallback": {"industry_neutralize": {"enabled": True, "reason": "legacy_period"}},
}
out = StandardizePipeline(cfg).run(f, industry=None)   # 不抛错，但结果带标记
```

| 标记（`out.attrs`） | 含义 |
|---|---|
| `neutralized` | 中性化是否真的执行过 |
| `fallback_used` | 是否有步骤被降级/跳过 |
| `is_admission_basis` | **能否作为准入依据**（默认 False，未标记也 False） |
| `degraded_steps` | 被降级的步骤名 |
| `missing_context` | 每个降级步骤的缺失原因 |

```python
from src.factors.preprocess import is_admission_basis, assert_admission_basis
is_admission_basis(out)          # False → 不得进准入
assert_admission_basis(out)      # 抛 PreprocessNotAdmissible
```

> **只写 diag 不算数**：`diag` 是诊断计数器，下游不读它就看不出这期没做中性化；
> 因此降级信息必须落在 `Series.attrs` 的旁路标记上（外部监督者轮次03 要求）。

## 5. 自检框架的边界（testing.py）

- `IS_ADMISSION_BASIS = False`：所有 IC/ICIR/p 值结果**不构成准入依据**。
- 门槛常量仅作文档/监控；**严禁在选股/回测路径 import 用于筛选**。
- **拥挤度不入门槛**：无统一定义、无出处，仅作监控指标。
- 因子有效性评估须在研究脚本内做，并逐次进 `trials_ledger` 记账（R6）。

## 6. 可指认清单（config/factor_catalog.json）

```json
{"counts": {"total": 185,
            "by_family": {"builtin_indicator": 23, "margin": 4, "alpha158": 158},
            "by_tier": {"原创": 27, "照搬": 158}}}
```

每条字段：`factor_id / name / family / category / source_tier / source_file /
source_line / source_symbol / formula / params / dependencies / compute_entry`。

**验收口径**：注册表必须覆盖清单全部条目，缺项即失败。
`alpha158_registry.verify_catalog_coverage(registry)` 返回
`{"catalog":185,"registry":185,"missing":[],"extra":[],"ok":true}`。
清单腐化由 `tests/test_alpha158.py::test_catalog_lines_point_to_real_defs` 守卫
（逐条核对 `文件:行号` 确实指向对应 `def`）。

## 7. 单测

| 文件 | 覆盖 |
|---|---|
| `tests/test_factors_registry.py` | CRUD、版本自增、血缘、冲突不覆盖 |
| `tests/test_factors_preprocess.py` | 四步数值行为 + 与 SL-DEV-007 逐值对拍 |
| `tests/test_preprocess_failclosed.py` | **15 条**：缺行业/全空/单类别/秩亏/缺市值/联合缺市值/样本不足/常数截面必须抛错；fallback 必须带标记；源码级守卫禁止静默 `return v` |
| `tests/test_alpha158.py` | **13 条**：158 个与命名、三张表自洽、与 qlib 金标准逐值对拍、NaN/常数/缺列边界、注册、清单覆盖、行号有效性、无 pyqlib 依赖 |
| `tests/test_factors_lifecycle_margin.py` | 状态机迁移合法性、两融公式对拍 |
| `tests/test_factors_testing.py` | IC/IR/换手/衰减/相关/拥挤度 |

运行：

```bash
FT_TEST_DB=data/fusiontrader_slim.db bash scripts/run_tests.sh -q
```

## 8. 硬边界（本单遵守）

- 不改 `src/indicators/` 口径；不改 17:12 的 `src/factors/pipeline.py`（S2 流水线）。
- 不写生产库：注册表落 `data/factor_registry/factor_registry.sqlite`，与生产库物理隔离。
- 不发预注册、不判 gate、不触样本外（IS 23 期 / OOS 封存不变）。
- 不重跑 SL-DEV-008（避免覆盖已交付件、违 R11 时序）。
- 本单为基建，**R6 不计入**；前提是 `is_admission_basis=False` 成立。
