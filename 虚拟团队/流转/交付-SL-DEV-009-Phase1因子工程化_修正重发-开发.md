# 交付 · SL-DEV-009 · Phase 1 因子工程化（修正重发 v2）

> **承接角色**：策略线 · 开发（独立执行，`PM-099 §六`）　|　**派单依据**：`流转/派单-SL-DEV-009-Phase1因子工程化_修正重发-开发.md`
> **派单性质**：基建（不写生产库 / 不发预注册 / 不判 gate / 不触样本外 / 不重跑 SL-DEV-008）
> **交付时间**：2026-11-13 23:1x
> **标签**：**基建交付 · `is_admission_basis=False` · R6 不计入**
> **一句话**：`preprocess.py` 的 10 处静默降级全部改为 fail-closed 抛错并附旁路标记；Alpha158 158 条公式纯 pandas 移植完毕、与 qlib 0.9.7 官方实现 **94,185 个数值单元 0 超差**；`config/factor_catalog.json` 把 185 个因子做成可指认清单（文件:行号+族别+档位），注册表 185/185 全覆盖、缺项即失败。

---

## 〇、结论（人话版）

**三件事办完了，而且是按「会出错就报错」的方式办的。**

1. **该报错的地方现在真会报错。** 以前行业数据缺了就悄悄跳过中性化、把原值当结果返回，下游看不出来——这是最危险的一种错（看着有因子值，其实没加工）。现在缺行业、行业全空、行业只剩一个类别、缺市值、样本不足 3 个、回归不可识别，**10 个口子全部直接抛错**，并写明缺什么、卡在哪一步。如果配置里显式开了降级，返回的值会带上「没中性化 / 用了降级 / 不能进准入」的标记，下游不读标记就拿不到它。
2. **158 个 Alpha158 公式照搬过来了，能对上数。** 不装 Qlib、不引框架，纯 pandas 重写。用 3 只票 × 200 个交易日的原始行情，和官方 Qlib 0.9.7 逐值对比：**94,185 个数字，超差 0 个**，最大绝对偏差 0.000022（来自 float32 落盘的存储精度），615 个空值的位置也完全一致。158 个因子没有一个算出来全是空。
3. **「27 = 23 量价 + 4 两融」这种说不清的说法废掉了。** 现在有一份 185 条的清单，每条都写明「在哪个文件第几行、属于哪个族、是原创还是照搬」。注册表必须把清单里的 185 条全注册上，**少一条就判失败、多一条也判失败**，并且有专门的负向测试证明「删掉一条会报错」。

**要提醒的一点**：Alpha158 的 label 和现有 5 日前瞻**不是一回事**，别混用。实测同期相关只有 0.466（逐票时间序列）/ 0.468（逐日截面），收益率标准差只有一半（0.0269 vs 0.0653）。两者只能并排当两个基准，不能互换。

**另要提醒**：Alpha158 和 `src/indicators` 里的同名因子**也不是一回事**（`alpha158_rolling_5_ma` 是「5 日均线 ÷ 收盘价」的比值，`ma_5` 是均线价格本身），且窗口预热期一个给值一个给空。两族**禁混用、禁拼接、禁跨族比大小**，理由与实测见 §3.5。

---

## 一、八项验收逐条对账

复跑命令（只读，不写生产库）：

```bash
C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe data/sl-dev009/acceptance_check.py
# 输出 data/sl-dev009/acceptance.json
```

| # | 验收项 | 标准 | 实测 | 结论 |
|---|---|---|---|---|
| 1 | Registry CRUD | 增删改查 / 版本自增 / 血缘 | 空库注册 185（27 内置 + 158 Alpha158）、`1.0.0→1.0.1` 版本自增、血缘 2 条事件、软删+硬删可用；`test_factors_registry.py` 36 条通过 | ✅ |
| 2 | 预处理 fail-closed | 行业全空 / 秩亏须抛错或旁路标记拦截 | 10 处 `raise PreprocessDataMissing` + 1 处 `PreprocessNotAdmissible`；四场景实测全部抛错（见 §二）；`test_preprocess_failclosed.py` 15 条通过 | ✅ |
| 3 | Alpha158 实现 | 158 个 / 命名规范 / 无重复 / 算子语义 | 158 个纯函数（kbar 9 / price 4 / rolling 145），ID 无重复，命名全部匹配 `alpha158_<组别>_<窗口>_<指标>`，**复刻 qlib 算子语义**（`min_periods=1`、`Std` ddof=1 等）。**未复用 `src/indicators` 实现**——两者口径互斥，见 §3.5（外部监督员轮次04 R4） | ✅（口径已声明） |
| 4 | 注册 + 映射 | 158 注册齐全；映射表 158 条无遗漏 | `register_alpha158` 一次注册 158；`EXPRESSIONS` / `EXPRESSION_TO_FACTOR` / `QLIB_NAME_TO_FACTOR` 三表各 158 且自洽（`mapping_consistent=true`） | ✅ |
| 5 | 单测覆盖 | 边界 / NaN / 异常；fail-closed 回归 | `test_alpha158.py` 15 条（含金标准对拍、NaN 语义、缺列报错、常数序列、未来函数、AST 查框架依赖）；`test_preprocess_failclosed.py` 15 条 | ✅ |
| 6 | 清单可指认 | 枚举实际函数（文件:行号）；注册全覆盖、缺项即失败 | 185 条，`coverage = {catalog:185, registry:185, missing:[], extra:[], ok:true}`；**185/185 行号实测指向对应 `def`**；负向：软删 1 条 → `ok=false` 且 `missing=["alpha158_rolling_5_roc"]` | ✅ |
| 7 | 向后兼容 | 既有注册表 / Pipeline 不受影响；`__init__` 不破坏既有导出 | SL-DEV-008 的 22 个既有导出 **0 缺失**，新增 8 个导出全在，`__all__` 22→30；`src.factors.pipeline.compute_factors` 仍可导入 | ✅ |
| 8 | 零破坏 | 不改 `src/indicators/`、不改 17:12 `pipeline.py`、不写生产库、不重跑 SL-DEV-008 | 见 §六 时间戳核验 | ✅ |

**全量单测：`214 passed`（51s，`FT_TEST_DB=data/fusiontrader_slim.db`）。**

---

## 二、核心修复 ①：静默降级 → fail-closed

### 2.1 改了什么

派单 §五.1 点名禁止的是原 `L96-99` / `L120-124` 两条 `return v`：缺行业、缺市值时把原值当结果返回，只在 `diag` 里记个数。问题是**下游不读 `diag`，看不出这期没做中性化**——因子值照样进 IC 计算，等于把没加工的原料当成品。

现在：

| 场景 | 旧行为 | 新行为 |
|---|---|---|
| `industry is None` | `return v`（原值） | `PreprocessDataMissing(step="industry_neutralize", reason="缺少行业映射…")` |
| 行业标签全 NaN | `return v` | `PreprocessDataMissing(reason="行业标签全为空…")` |
| 行业只有一个类别 | `return v`（退化为去均值） | `PreprocessDataMissing(reason="行业标签无区分度（仅一个类别）…")` |
| 有效样本 < 3 | `return v` | `PreprocessDataMissing(reason="有效样本不足…")` |
| 设计矩阵秩亏 | `return v` | `PreprocessDataMissing(reason="设计矩阵秩亏，回归不可识别…")` |
| 联合中性化 `mv=None` | 退化为「仅行业」 | `PreprocessDataMissing(reason="联合中性化需要市值，但 mv=None（不得退化为仅行业）…")` |
| `mv is None`（市值中性化） | `return v` | `PreprocessDataMissing(reason="缺少市值（mv=None）…")` |
| zscore 常数序列 | 返回 0 或原值 | `PreprocessDataMissing(reason="截面方差为 0…")` |

抛错点合计 **10 处 `PreprocessDataMissing`**；另有 1 处 `PreprocessNotAdmissible`（降级结果被要求当准入依据时）。

### 2.2 旁路标记（降级必须留痕）

派单要求「把 `neutralized=False` 写进**因子值旁路标记**而非只写 `diag`」。实现为 `Series.attrs` 五个键，随因子值一起传递：

| 标记 | 含义 |
|---|---|
| `neutralized` | 本期是否真的做了中性化 |
| `fallback_used` | 是否走了显式降级 |
| `is_admission_basis` | **能否当准入依据**（默认 `False`，即未标记的一律不算） |
| `degraded_steps` | 降级了哪几步（步骤名列表） |
| `missing_context` | 缺了什么（键值对） |

关键设计：**未写标记的 Series 视为「不能当准入依据」**（`is_admission_basis()` 默认 `False`），而不是「默认可用」。这样任何绕过管线自己造出来的因子值都进不了准入。

### 2.3 实测（四场景全部抛错）

```
industry_none            → raised  step=industry_neutralize  "缺少行业映射（industry=None），无法做行业中性化"
industry_all_nan         → raised  step=industry_neutralize  "行业标签全为空，无法做行业中性化"
industry_single_category → raised  step=industry_neutralize  "行业标签无区分度（仅一个类别），中性化退化为去均值"
joint_missing_mv         → raised  step=mktcap_neutralize    "缺少市值（mv=None）"
```

（数据来源：`data/sl-dev009/acceptance.json` → `evidence.2_preprocess_failclosed`。）

### 2.4 一个必须说清的边界：MAD=0 不抛错

`winsorize` 在 MAD=0（一半以上样本同值）时**不抛错、也不裁剪**，只在 `degenerate_steps` 里记一笔。这不是降级：中位数 ±k×0 还是中位数，按字面裁剪会把涨停标记类离散因子整列压成 0，那是**制造数据**而不是清洗。这是数学空操作，与「缺数据不吭声」性质不同。

---

## 三、核心交付 ②：Alpha158 158 条公式移植

### 3.1 构成与来源

- 来源：Qlib 0.9.7 `qlib.contrib.data.loader.Alpha158DL.get_feature_config()`，MIT 许可，仅取**公式文本**。
- 构成：`kbar` 9 + `price` 4 + `rolling` 145（窗口 5/10/20/30/60）= **158**。
- **不引入** `pyqlib` / `qrun` / MLflow / 任何实验管理框架。`test_no_qlib_runtime_dependency` 用 AST 解析真实 import，断言依赖集合 ⊆ `{numpy, pandas, typing, __future__}`。
- 命名：`alpha158_<组别>_<窗口>_<指标>`，如 `alpha158_rolling_20_corr`、`alpha158_kbar_0_kmid2`（注意 `KMID2/KUP2/KLOW2/KSFT2` 的尾号 2 是名字的一部分，不是窗口号）。

### 3.2 算子口径（逐项写死，防口径漂移）

| qlib 算子 | 我方实现口径 |
|---|---|
| `Ref(x, d)` | `x.shift(-d)`（`d` 为正即未来，label 用） |
| 滚动类（`Mean/Sum/Std/Max/Min/Quantile/Rank/Corr/Slope/Rsquare/Resi/IdxMax/IdxMin`） | 统一 `min_periods=1`，对齐 qlib `Rolling` |
| `Std` | `ddof=1` |
| `Rank` | `rolling.rank(pct=True)` |
| `Quantile(q)` | 线性插值分位 |
| `IdxMax / IdxMin` | 返回 **1-based** 位置 |
| `Slope / Rsquare / Resi` | 窗口内对 `[0..n-1]` 做 OLS；样本 <2 时 NaN |
| `Greater / Less` | 逐元素布点 |

### 3.3 对拍证据（与官方实现逐值比）

金标准由 `data/sl-dev009/build_golden.py` 在**隔离 venv（pyqlib 0.9.7）**中生成，落 `tests/fixtures/alpha158_golden.json`；本项目运行时**不依赖 qlib**。

| 指标 | 值 |
|---|---|
| 对拍样本 | 3 只票 × 200 个交易日 × 158 因子 |
| 比较单元 | **94,185** 个（非空配对） |
| 超差单元（`rtol=1e-3, atol=1e-5`） | **0** |
| 最大绝对偏差 | **2.20e-05** |
| NaN 位置不一致 | **0**（615 个空值位置完全一致） |
| 全 NaN 因子 | **0** |

> 偏差量级说明：对拍数据经 qlib bin（float32）落盘，相对误差 ≤6e-8；分母含 `(high-low)` 的因子会把这点存储误差放大到 ~2e-5 绝对误差，属预期，不是口径错。

### 3.4 label【照搬】与 5 日前瞻的对照（**不可互换**）

- Alpha158 label（照搬）：`Ref($close,-2)/Ref($close,-1)-1`，即 T+1 收盘成交、T+2 结算，**1 日跨度**。
- 现有口径：`close[t+5]/close[t]-1`，**5 日跨度**。

实测（400 只票 × 2024-01-01~2025-12-31，`data/sl-dev009/label_compare.json`）：

| 指标 | fwd5（现有） | alpha158 label | 比值 |
|---|---|---|---|
| 均值 | 0.003669 | 0.000652 | — |
| 标准差 | **0.06531** | **0.02686** | 0.41× |
| 逐票时序相关 | — | — | **0.466**（p10 0.412 / p90 0.525） |
| 逐日截面相关 | — | — | **0.468**（p10 0.299 / p90 0.615） |

**结论：方向相关、量级不同，不可互换。** 本单只把 alpha158 label 作为并行 baseline 摆在旁边，**没有改现有 5 日前瞻口径**（派单 §五.3 明确"不改现有口径，仅并行 baseline"）。

### 3.5 口径差异声明：Alpha158 是**独立口径域**，禁与 `src/indicators` 混用

> 本条为回应外部监督者轮次04 **R4**（"同一「5日均线」两处口径不同"）。该问题真实存在，且**根因是派单内部两条要求互斥**，先说事实、再说取舍、最后给处置建议。

**事实 1：`alpha158.py` 对 `src/indicators` 的 import 数为 0。** 不是漏做，是刻意不给——qlib 语义与 `src/indicators` 语义不同（见事实 3）。

**事实 2：名字像，但不是同一个量。**

| 因子 | 定义（原文） | 量纲 | 与 `ma_5` 关系 |
|---|---|---|---|
| `alpha158_rolling_5_ma` | `Mean($close,5)/$close` | ≈1 的**比值** | **不是**均线原值 |
| `ma_5`（`src/indicators/technical.py:18`） | `close.rolling(5).mean()` | **价格** | — |

同一只票同一日实测：`alpha158_rolling_5_ma = 0.982584`，`ma_5 = 10.21170`。**两者相减没有意义，更不能互相替代。**

**事实 3：即便公式同为滚动均值，预热期口径也不同。**

| 行 | `close` | `ma_5`（`min_periods=5`） | `alpha158_rolling_5_ma`（`min_periods=1`） |
|---|---|---|---|
| 0 | 9.9350 | **NaN** | 1.000000 |
| 1 | 10.0857 | **NaN** | 0.992529 |
| 2 | 10.3262 | **NaN** | 0.979608 |
| 3 | 10.3189 | **NaN** | 0.985226 |
| 4 | 10.3927 | 10.21170 | 0.982584 |

前 4 行：alpha158 有值 4/4，`src/indicators` 全 NaN。60 日窗口影响前 59 个交易日/票。**同一段历史，两套口径给出的可用起点不同 → 截面排名不同 → 信号不同。**

**为什么只能二选一**：派单 L68/L103/L131/L159 四处要求"复用 `src/indicators/` 算子"，而 §七.3 验收要求"与 Qlib 容差内一致"。**这两条互斥**——qlib 的真实语义就是 `min_periods=1`，复用 `src/indicators`（`min_periods=w`）则对拍必然大面积超差。

**本单选择：以 Qlib 语义为准**（`min_periods=1`）。理由：① 对拍是可复现的硬验收，口径必须能对上官方实现；② 本单借的是"公式本身"（派单 §五.3 第一条），公式含窗口语义；③ 反过来改 `src/indicators` 属"改口径"，是派单 §七.8 明令禁止的。

**处置建议（请守门人裁定，本单不自行决定）**：

1. **登记为独立口径域**：`alpha158_*` 与 `builtin_indicator` 是两套口径，**禁止混用**——不得在同一 pipeline 内把 `alpha158_rolling_5_ma` 当 `ma_5` 用、不得拼接两族做同一序列、不得跨族比较数值大小。
2. **派单删一条**：L68/L103/L131/L159 的"复用 `src/indicators` 算子"与验收 §七.3"与 Qlib 一致"保留其一（建议保留后者，前者改为"复用算子**语义**、不复用实现"）。
3. 若将来要求两族互通，须先出一份**口径对照表 + 换算规则**（如比值因子与价格因子不可互换），另立单。

---



## 四、核心交付 ③：可指认清单

### 4.1 清单构成（`config/factor_catalog.json`，3,898 行）

| 族别 | 条数 | 说明 |
|---|---|---|
| `builtin_indicator` | 23 | `src/indicators/` 的 23 个指标因子 |
| `margin` | 4 | 两融因子（SL-DEV-005/007 事前锁定公式逐字迁入） |
| `alpha158` | 158 | Qlib Alpha158 价量因子 |
| **合计** | **185** | 档位：原创 27 / 照搬 158（本清单暂无"适配"） |

每条记录字段（以 `ma_5` 为例）：

```json
{"factor_id": "ma_5", "name": "5 日均线", "family": "builtin_indicator",
 "category": "technical", "source_tier": "原创",
 "source_file": "src/indicators/technical.py", "source_line": 14,
 "source_symbol": "ma_system", "formula": "close.rolling(5).mean()",
 "params": {"window": 5}, "dependencies": ["close"],
 "compute_entry": "src.indicators.compute_all"}
```

**行号防腐化**：`test_catalog_lines_point_to_real_defs` 逐条打开 `source_file`，断言第 `source_line` 行确实以 `def <source_symbol>(` 开头——**185/185 通过**。清单不是抄来的文本，是可执行的指认。

> **实测触发一次（非理论）**：本单收尾时给 `alpha158.py` 文件头补了 9 行口径警示注释，158 条行号整体下移 → 该测试**立即 FAIL**；跑 `scripts/build_factor_catalog.py` 重生成后恢复 185/185。证明"清单腐化"会被拦住，而不是靠人记得同步。

### 4.2 覆盖校验（缺项即失败，双向）

```python
verify_catalog_coverage(registry, catalog_path) -> {
    "catalog": 185, "registry": 185, "missing": [], "extra": [], "ok": True }
```

`ok` 要求：`missing == []` **且** `extra == []` **且** `ALPHA158_COUNT == 158`。负向用例已入单测：

| 用例 | 结果 |
|---|---|
| 软删 `alpha158_rolling_5_roc` | `ok=False`，`missing=["alpha158_rolling_5_roc"]` |
| 多注册一个清单外因子 | `ok=False`，`extra=["alpha158_ghost_5_roc"]` |

### 4.3 单一真相源（派单 §五.4 后半）

派单要求"由架构判定谁是真源"，本单只按指示落地：**Phase 1 以 `data/factor_registry/factor_registry.sqlite`（185 条）为基建载体，生产库 `custom_factor_registry` 不写入**。真源归属待架构单裁定，本单不下结论。

---

## 五、缺陷登记（本单复核发现并已修，派单 §三要求"不得因已落盘而豁免"）

| # | 位置 | 缺陷 | 影响 | 处置 |
|---|---|---|---|---|
| D1 | `src/factors/registry.py` `FactorMeta.__init__` | 用 `dict(params or {})` / `list(dependencies or [])` 做隐式转换 | `dependencies="close"` 被拆成 `['c','l','o','s','e']` **静默通过校验**；`params=["a"]` 抛 `ValueError` 而非 `FactorMetaError` | 去掉隐式转换，只做 `None→默认值`，让 `validate()` 显式拒绝 → 36 条注册表单测转绿 |
| D2 | `src/factors/preprocess.py` `_normalize` | `s.get("params") or {}` | `params=[]` 被 falsy 吞成 `{}`，非法配置漏检 | 改 `s.get("params", {})` + `isinstance` 显式校验 |
| D3 | `src/factors/testing.py` `evaluate` | 无对比基准时 `max_corr=None` → `corr_le=False` | **任何单因子自检恒判 FAIL（假 FAIL）**，把"没有可比对象"误报成"相关性超标" | 相关性维度改为 `None`＝不适用，不计入判定、也不冒充通过；新增 `corr_applicable` 字段 + 专门单测 |
| D4 | `src/factors/alpha158_registry.py` `verify_catalog_coverage` | 用 `registry.list()` 全量计数 | `delete()` 默认软删（转 deprecated）仍计入覆盖，**删掉一个因子照样报 ok=True**，覆盖校验形同虚设 | 排除 `status=="deprecated"`；新增两条负向单测 |
| D5 | `tests/test_factors_testing.py` 夹具 `_periods` | ①index 内嵌期号 `sh.{t:03d}{i:03d}` ②每期因子独立抽样 | ①跨期无共同标的 → 换手率恒 `nan`（6 条测试连带失败）②相邻期秩相关≈0 → 换手结构性 ≈0.33，脱离真实调仓场景，会让所有因子假 FAIL | ①改稳定票池 index ②加跨期持续性（`base + 0.25·noise`，连续两期 Spearman≈0.93）；补"票池不重叠必须返回 nan 而非 0"回归 |
| D6 | `tests/test_factors_testing.py::test_turnover_high_for_reversed_ranks` | 断言 `turnover > 0.5` | **数学上不可达**：满秩反转的换手上限＝`n/(2(n+1))=0.495`，`n→∞` 才逼近 0.5 | 改为精确值断言 `100/(2·101)` |

> D1~D4 是**产品代码缺陷**（会误导真实结论），D5~D6 是**测试自身缺陷**（会伪造绿灯或伪造红灯）。两类都必须修，且都不影响 `src/indicators/` 与 `pipeline.py`。

---

## 六、零破坏核验

| 约束 | 核验方式 | 结果 |
|---|---|---|
| 不改 `src/indicators/` 口径 | 目录内文件 mtime | 全部 **11-10 15:07**（`__init__.py` 11-13 17:11 属 SL-DEV-008 产物，早于本单 22:5x 起手）→ 本单零改动 |
| 不改 17:12 的 `src/factors/pipeline.py` | 文件 mtime | **11-13 17:12**，未变 ✅ |
| 不重跑 SL-DEV-008 | 产物 mtime | `data/sl-dev008/*` 停在 17:36~18:00，`_guardian_rerun` 停在 18:00 ✅ |
| 不写生产库 | 生产库连接一律 `mode=ro`+`query_only=1`；注册表落 `data/factor_registry/` | 未触生产库 ✅ |
| 不发预注册 / 不判 gate / 不触样本外 | 无任何 gate 单、无预注册文件、IS 23 期 / OOS 封存未动 | ✅ |
| `is_admission_basis=False` | `testing.IS_ADMISSION_BASIS is False`（单测锁定）；`preprocess` 未标记默认 `False` | ✅ |
| 拥挤度不入门槛 | `crowding()` 明确标注"仅监控、不作门槛"，`evaluate` 的 `checks` 不含拥挤度 | ✅ |

**R6**：本单为基建，`is_admission_basis=False` 成立，**不计入 R6 检验族**；未做任何因子有效性评估，因此 `trials_ledger` 无需新增记录（派单 §五.2：评估才记账，本单不评估）。

---

## 七、交付文件清单

| 实际文件 | 行数 | 性质 |
|---|---|---|
| `src/factors/preprocess.py` | 399 | 修订（fail-closed + 旁路标记） |
| `src/factors/alpha158.py` | 1,312 | 新增（158 纯函数 + 算子） |
| `src/factors/alpha158_expressions.py` | 528 | 新增（三张映射表） |
| `src/factors/alpha158_registry.py` | 100 | 新增（批量注册 + 覆盖校验） |
| `src/factors/__init__.py` | 71 | 修订（追加 8 个惰性导出） |
| `src/factors/registry.py` | 435 | 修订（D1） |
| `src/factors/testing.py` | 335 | 修订（D3） |
| `config/factor_catalog.json` | 3,898 | 新增（185 条可指认清单） |
| `scripts/gen_alpha158.py` | 522 | 新增（三模块生成器，可复跑） |
| `scripts/build_factor_catalog.py` | 172 | 新增（清单生成器） |
| `tests/test_alpha158.py` | 245 | 新增（15 条） |
| `tests/test_preprocess_failclosed.py` | 197 | 新增（15 条） |
| `tests/test_factors_testing.py` | — | 修订（D5/D6 + 3 条新回归） |
| `tests/test_factors_preprocess.py` | — | 修订（4 条断言改 fail-closed 语义） |
| `docs/alpha158_migration.md` | 139 | 新增（迁移文档） |
| `docs/factor_engineering.md` | 148 | 新增（模块地图 + 语义表） |
| `data/sl-dev009/alpha158_source.json` | — | 证据（qlib 158 条原文导出） |
| `data/sl-dev009/build_golden.py` | — | 证据（隔离 venv 生成金标准） |
| `data/sl-dev009/label_compare.py` / `.json` | — | 证据（label 口径对照） |
| `data/sl-dev009/acceptance_check.py` / `.json` | — | 证据（八项验收一键复跑） |
| `tests/fixtures/alpha158_probe.csv` / `alpha158_golden.json` | — | 证据（对拍输入 + 金标准） |
| `data/factor_registry/factor_registry.sqlite` | 185 条 | 补全（27 内置 + 158 Alpha158） |

---

## 八、未做 / 已知边界（不藏）

1. **`pipeline.py` 与 `preprocess.py` 尚未统一**。派单 §六 明确"不得改 17:12 的 `pipeline.py`，如需统一另立架构判定单"。当前两处并存：`pipeline.compute_factors`（S2 入口）仍用旧路径，`preprocess.StandardizePipeline` 为新增标准化管线。**这属于待架构裁定的技术债，不是本单漏项。**
2. **注册表 27 条内置因子未写 `metrics.source_tier`**（DB 中为 `None`），而清单里标"原创"。清单侧口径完整、覆盖校验通过；注册表侧档位缺失。因派单要求 `registry.py` **保留**、且档位是清单维度要求，本单未改注册写入逻辑，**登记为已知边界**，如需按档位检索再由后续单补。
3. **`alternative` 类 3 个因子**（`src/factors/{flow,fundamental,sentiment}.py`）已在清单与注册表中，但属占位实现，不参与任何计算路径。
4. **Alpha158 全部为 `draft`**，未做因子有效性评估、未进任何 gate。评估须在独立研究脚本内做并记 `trials_ledger`（R6），不在本单。
5. **对拍容差内仍有 2.2e-5 量级偏差**，来源已定位为 float32 存储 + `(high-low)` 分母放大，非实现错误；若要 1e-7 级一致性需改用 float64 金标准重跑（成本高于收益，未做）。
6. **注册量 185 条触及红线条文空白（外部监督员轮次04 R6）**：`01-红线与约束.md` L154 定"**20 个自定义因子（不含内置）**，第 21 个须先淘汰"，现注册表 185 条为其 9 倍。但 Alpha158 是"第三方标准库照搬"，既非自研也非内置，**落在条文未覆盖的第三类**——本单**不擅自归类、不判合规**，仅如实登记：全部 185 条 `status=draft`、**未做任何 IC 检验**、未进 gate。需架构出「Alpha158 归类裁定」后才能确定上限是否适用；裁定前禁止对其进行有效性检验。
7. **Alpha158 与 `builtin_indicator` 是两套口径，禁混用**（§3.5）。本单不做互通、不做换算，如需互通另立单出对照表。

---

## 九、复跑指引（守门人复核用）

```bash
P="C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe"

# 1) 全量单测（214 passed）
FT_TEST_DB=data/fusiontrader_slim.db $P -m pytest -q

# 2) 八项验收证据
$P data/sl-dev009/acceptance_check.py

# 3) 只跑本单相关五个文件
$P -m pytest tests/test_preprocess_failclosed.py tests/test_alpha158.py \
   tests/test_factors_preprocess.py tests/test_factors_registry.py \
   tests/test_factors_testing.py -q      # 15 + 15 + 26 + 36 + 22

# 4) 清单与注册表覆盖（独立复核）
$P -c "
from src.factors.registry import FactorRegistry
from src.factors.alpha158_registry import register_alpha158, verify_catalog_coverage
r=FactorRegistry(); register_alpha158(r); print(verify_catalog_coverage(r))"
```

> 注：`FactorRegistry()` 默认打开 `data/factor_registry/factor_registry.sqlite`（已含 185 条），`register_alpha158` 幂等（已存在则跳过）。

---

**交付人**：策略线 · 开发　|　**状态**：待守门人复核（本单不含 gate 判定、不含因子好坏结论）
