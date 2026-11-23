# 派单 · SL-DEV-009 · Phase 1 因子工程化（修正重发 v2）· 策略线 · 开发 · 基建

> **承接角色**：策略线 · 开发（SL-DEV 段，沿用 009 编号，本单为**修正重发**）
> **派单角色**：策略线守门人　|　**派单依据**：外部监督者三份结论（轮次01 开源平台替代方案评估 / 轮次02 Phase1 方案评审 / 轮次03 Phase1 批准生效与开工边界）+ 轮次05（Alpha158 收敛 20 个落地规格）+ 用户 2026-11-13 20:0x「终止原 SL-DEV-009 执行」+ 20:1x「根据现在的情况重新派发」+ **23:14 裁定「只留约 20 个做 DSL 验证」（轮次04 §F 选项①，轮次05 落地规格）**
> **派单性质**：基础设施建设（不写生产库、不改 src 正式逻辑（新文件除外）、不发预注册、不判 gate、不触样本外）
> **数据源**：复用现有 `stock_daily` / `daily_market_cap` / `universe_snapshot` / 两融快照 / `tdxhy.cfg` + Qlib Alpha158 公式定义（MIT 许可证）
> **派单时间**：2026-11-13 22:3x（**23:1x 依轮次05 用户裁定追加 §5.6「20 个收敛」条款，见下文**）

---

## 〇、人话版任务（先看这里）

**核心目标**：把已被用户终止的原 SL-DEV-009，按外部监督者三份结论**重做一遍**。只做三件事——

1. **借别人的因子公式**：把 Qlib Alpha158 的 158 个价量因子公式（MIT 可商用）移植进我们的 pipeline 作**参考资产**，**不搬框架、不装 Qlib 运行时**；但按用户 23:14 裁定，仅约 20 个进入注册表与研究流程，其余 138 标 `deprecated` 禁入检验（详见 §5.6）。
2. **修一个致命 bug**：已落盘的 `preprocess.py` 在「没有行业分类数据」时会**悄悄跳过行业中性化、把没处理的值当结果交出去**（只在后台日志记一笔）。这跟同一天交付的 `load_guard.py`「缺数据就拒绝」的规矩**完全相反**。必须改成「缺就拒绝」（fail-closed）。
3. **把含糊说法改清楚**：原来写「27 个因子（23 量价 + 4 两融）无缝注册」——但项目里根本没有这份清单文件，无法指认、无法验收。必须改成**能逐个数出来的真实清单**。

**不做**：整体迁移 Qlib、不引入 qrun/MLflow、不写生产库、不判 gate、不触样本外、不重跑 SL-DEV-008（那份 17:47 已交付，重跑会覆盖交付件、违反 R11 时序）。

---

## 一、背景（外部监督者三份结论为唯一依据）

| 来源 | 核心结论 | 对本单的约束 |
|---|---|---|
| **轮次01 · 开源平台替代方案评估** | 拒绝整体迁移 Qlib；采纳「借因子、不借框架」三样：① Alpha158 label 定义【照搬】；② 因子表达式化 DSL【适配】；③ 实验记账 Recorder↔R6【适配】 | 只移植公式 + 建 DSL + 对齐记账，不引入 Qlib 运行时 |
| **轮次02 · Phase1 方案评审** | 原方案 5 处事实失真 + 3 处设计缺陷 + 1 处授权放大。三处**设计缺陷必须改**：① `fallback` 静默跳过行业中性化；② 把「因子好坏」做成「自动化测试」= 每跑一轮多试 27 次（与 R6 矛盾）；③ 拥挤度无定义却入门槛 | 删 silent fallback、测试只测对错、删拥挤度门槛 |
| **轮次03 · Phase1 批准生效与开工边界** | 用户 20:14 已批准；但已落盘 `preprocess.py` 与 20:14 同时交付的 `load_guard.py` 对「数据缺失」处置**相反**（一个拒绝、一个静默降级）——必须统一为 fail-closed；且派单文本 `pipeline.py` 路径与实际落点（`preprocess.py`）冲突 | 修 preprocess、改派单路径表述、不重跑 SL-DEV-008 |
| **轮次05 · Alpha158 收敛 20 个落地规格** | 用户 23:14 裁定采纳「只留约 20 个做 DSL 验证」（轮次04 §F 选项①）：158 中仅约 20 个注册并允许进研究流程，其余 138 不得注册/检验；**五硬约束**：① 事前锁定挑选规则（mtime 早于 IC）② 与业绩无关（禁 IC/ICIR/t/p）③ 分层覆盖 5 窗口+kbar+price ④ 138 deprecated 软删+注册白名单门禁 ⑤ 锁后不换 | 派单追加「20 个收敛」条款（§5.6）；158 公式代码保留作资产、注册限 20；增 `config/alpha158_subset_20.json` 事前锁定清单 |

---

## 二、承接与边界

- **承接**：策略线 · 开发（独立执行，`PM-099 §六`；交付后交守门人 R11 独立重跑复核）。
- **性质**：基础设施建设。
- **硬边界**：
  - 不写生产库（只读 `data/fusiontrader.db`，新持久化落 `data/factor_registry/`）
  - 不改 `src/indicators/` 口径、不改 17:12 的 `src/factors/pipeline.py`（S2 流水线）
  - 不发预注册、不判 gate、不触样本外（只用 as_of ≤ 2026-11-06 样本内）
  - **R6 不计入**（基建类，在 `is_admission_basis=False` 前提下可接受）
  - 迭代轮数不耗 ≤5 额度
  - **禁止重跑 `SL-DEV-008`**（17:47 已交付 0/4；重跑将覆盖交付件、逆反 R11「报告 mtime 晚于派单」时序）

---

## 三、已落地资产处置（继承，不重做）

原 SL-DEV-009 执行被用户终止，但其间落盘的 4 个模块**逐件处置**如下（依据轮次03 代码复核）：

| 模块 | 落盘状态 | 处置 | 理由 |
|---|---|---|---|
| `src/factors/registry.py` | 已落盘 | **保留** | 轮次03 未指缺陷 |
| `src/factors/lifecycle.py` | 已落盘 | **保留** | 轮次03 未指缺陷 |
| `src/factors/testing.py` | 已落盘 | **保留 + 复核合规** | 轮次03 已判 `IS_ADMISSION_BASIS=False` 自证「非准入依据」＝「已闭合」 |
| `src/factors/preprocess.py` | 已落盘 | **必须修** | 轮次03 点名「静默降级」致命问题（见 §五.1） |
| `tests/test_factors_*.py` / `docs/factor_engineering.md` | 部分/待补 | **补齐** | 随修正一并交付 |

> ⚠️ **继承前提**：`registry.py`/`lifecycle.py`/`testing.py` 若经本单复核发现新缺陷，须一并修正并登记，不得因「已落盘」而豁免。

---

## 四、交付物清单（硬性）

| # | 交付物 | 说明 |
|---|---|---|
| 1 | `src/factors/preprocess.py`（**修订**） | 四步标准化 Pipeline，`industry is None`/秩亏 → **fail-closed 抛错**，禁止静默 `return v` |
| 2 | `src/factors/alpha158.py`（**新增**） | Alpha158 158 个价量因子公式的 Python 实现（纯函数；**对齐 Qlib 的独立口径域**，与 `src/indicators/` 显式区分、禁混用，详见 §5.5）。**158 实现保留作参考资产**，但注册限白名单 20（§5.6） |
| 3 | `src/factors/alpha158_expressions.py`（**新增**） | Qlib 表达式 → 我方 DSL 映射表（完整 158 条） |
| 4 | `src/factors/alpha158_registry.py`（**新增**） | `register_alpha158()` **默认只注册白名单 20 个**（读 `config/alpha158_subset_20.json`）；注册其余须显式 `force=True` + 血缘理由；138 个置 `deprecated`（软删，保留血缘） |
| 4b | `config/alpha158_subset_20.json`（**新增 · 事前锁定**） | 20 个因子挑选规则（算法/分层配额/随机种子）+ 20 条精确 `alpha158_xxx` 全名 + 生成时间；生成脚本**禁止 import 任何 IC/回测模块**；文件 mtime 必须早于任何 IC 产出 |
| 5 | `src/factors/__init__.py`（**修订**） | 追加 alpha158 导出（不破坏既有导出） |
| 6 | `config/factor_catalog.json`（**新增**） | **可指认的因子清单**：枚举 `src/factors/*.py` 中实际存在的因子函数（文件:行号 + 族别 + 来源档位【照搬/适配/原创】） |
| 7 | `tests/test_alpha158.py`（**新增**） | **20 个注册因子**的计算正确性、NaN 处理、边界条件单测全覆盖；138 参考实现做抽样 parity 校验（不强制全量单测） |
| 8 | `tests/test_preprocess_failclosed.py`（**新增**） | **静默降级回归测试**：构造「行业全空」「秩亏」用例，必须抛错/标记，**不得**静默输出正常因子值 |
| 9 | `docs/alpha158_migration.md`（**新增**） | 迁移文档：表达式映射表、字段对照、Alpha158 label【照搬】与现有 5 日前瞻口径对照 + **R4 双口径域差异对照表** + 「DSL 正确性 vs 因子有效性」显式分界声明（轮次05 §三） |
| 10 | `data/factor_registry/factor_registry.sqlite`（**沿用/补全**） | 注册表持久化（第二套元数据存储须与 `custom_factor_registry` 明确「谁是单一真相源」，见 §五.4） |

---

## 五、核心设计要求（硬化监督者要求）

### 5.1 预处理 fail-closed（轮次03 关键修复）

**禁止**以下行为（即当前 `preprocess.py` L96-99 / L120-124 的 `return v` 静默路径）：

- `industry is None` 或设计矩阵秩亏时，**不得返回原值**。二选一：
  - **(a) fail-closed（默认，与 `load_guard` 一致）**：`raise PreprocessDataMissing(...)`，写明缺什么、影响哪些期；
  - **(b) 显式降级（仅当配置非空 fallback 时允许）**：允许返回，但**必须**把 `neutralized=False` 写进**因子值旁路标记**（而非只写 `diag`），调用方不读标记就拿不到该因子，且该因子**不得进入准入流程**（与 `is_admission_basis` 同构）。
- `fallback` 机制可保留，但：默认空＝不降级；**凡配置非空 fallback，输出必须带 `fallback_used=True` 标记，且该因子不得进入准入流程**。
- 只写 `diag` 不算数：`diag` 是诊断字典，下游不读它就看不出这期没做中性化。

**验收（§七.2）**：构造「行业全空」「秩亏」用例，须抛错或被旁路标记拦截，**不得**静默输出正常因子值。

### 5.2 测试只测对错、不判好坏（轮次02 §2.2）

- `testing.py` 保持 `IS_ADMISSION_BASIS = False`；门槛常量仅作文档/监控用途，**严禁在选股/回测路径 `import` 用于筛选**。
- 因子**有效性评估**（IC/ICIR/p/t/Bonferroni）只在研究脚本内做，每次评估**必须进 `trials_ledger` 记账**，不得藏在「单测框架」里（否则每跑一轮＝多试 N 次，正是 R6 要防的）。
- **移除「拥挤度」作为验收门槛项**（轮次02 §2.3）：拥挤度无定义、无出处、无门槛，属诊断类，不阻塞 Phase 1；`testing.py` 中保持「仅监控、不作门槛」（已标注，保留）。

### 5.3 Alpha158 公式移植（轮次01）

- 只移植**公式**（MIT 许可证，可商用可魔改），**不引入 `pyqlib` / `qrun` / MLflow**。
- **来源档位标注（轮次04 C-2 要求 · 正文同步标注，不只靠 `factor_catalog.json`）**：
  - Alpha158 158 个因子公式（逐条 Qlib 原文）＝**【照搬】**（MIT 许可证）
  - 因子表达式化 DSL（Qlib→我方映射表）＝**【适配】**
  - 实验记账 Recorder↔R6 记账对齐＝**【适配】**
  - `preprocess` 四步（MAD 去极值 / 行业哑变量 OLS 残差 / 市值残差 / Z-score）＝**【照搬】**（业界标准做法）
- **alpha158 为对齐 Qlib 的独立口径域**（`min_periods=1` / `ddof=1` / 窗口不足期行为按 Qlib 语义），与 `src/indicators/`（`min_periods=w`，pandas 默认）**显式区分、禁止同一截面混用**；不自建第二套指标定义（C3 单点仍在 `indicators`，`alpha158` 仅因子公式层、口径域独立）。详见 §5.5。
- 命名规范：`alpha158_<分类>_<窗口>_<指标>`。
- **同时移植 Alpha158 label 定义** `Ref($close,-2)/Ref($close,-1)-1`（T+1 收盘成交、T+2 结算）作为【照搬】基准，做与现有 5 日前瞻口径的**对照**（不改现有口径，仅并行 baseline，验证两者是否兼容）。
- 表达式映射表（Qlib → 我方 DSL）完整 158 条，无遗漏。
- **收敛至 20（轮次05 裁定选项①）**：`alpha158.py` 保留 158 公式实现作参考资产；但 `register_alpha158()` 仅注册白名单 20 个进研究流程，其余 138 标 `deprecated`。20 个挑选须满足 §5.6 五约束，且**与业绩无关、事前锁定**。

### 5.4 因子清单可指认（轮次02 事实偏差#4）

- **禁止**「27 = 23 量价 + 4 两融」这类不可指认表述（项目无因子清单文件，无法验收）。
- 验收第 6 项改为：对 `src/factors/*.py` 中**实际存在的因子函数**做枚举清单（附 `文件:行号`），批量注册必须覆盖该清单**全部**项，缺项即失败。
- 由本单产出 `config/factor_catalog.json` 作为注册表种子（枚举 + 族别 + 来源档位）。
  - **第二套元数据存储**：`data/factor_registry/factor_registry.sqlite` 与既有 `custom_factor_registry`（生产库内）并存，须由架构判定「谁是单一真相源」（见 §五末 + 轮次02 C2）；本单落地时**默认以新建 sqlite 为 Phase 1 基建载体、生产库 `custom_factor_registry` 暂不写入**，待架构判定后统一。

---

### 5.5 算子口径双域隔离（轮次04 R4 · 显式处置）

外部监督者轮次04 实测指出 `alpha158.py` 与 `src/indicators/` 对「5 日均线」等存在口径差异（`alpha158` 用 `min_periods=1`，`indicators` 用 `min_periods=w`＝窗口值），二者在同一截面混用会污染因子排名。处置采用监督者建议「**都不改、显式双口径域 + 禁混用**」：

1. **登记为独立口径域**：`alpha158` 算子库＝「对齐 Qlib 的独立口径域」，与 `src/indicators/`（项目既有口径）并列，互不覆盖、互不改写。
2. **差异对照表**：在 `docs/alpha158_migration.md` 列出至少 `min_periods` / `ddof` / 窗口不足期行为 三类差异，及「哪些因子在窗口不足期有数值差异、差多少」。
3. **禁止混用**：`alpha158` 口径因子与 `indicators` 口径因子**不得在同一截面混合计算/排名**；因子配方与注册须显式标注所属口径域。
4. **差异声明落码**：`alpha158.py` docstring 与 `docs/alpha158_migration.md` 写明与 `indicators` 的不一致处及影响范围（承接轮次04 P2-7）。
5. **前置依赖**：在 架构出具 R4 归类判定（口径域登记 + 差异对照）前，本单 `alpha158` 因子一律 `status=draft`，不得进入任何 IC 检验。

---

### 5.6 20 个收敛条款（轮次05 · 用户 2026-11-13 23:14 裁定选项①）

用户 23:14 裁定「只留约 20 个做 DSL 验证」（轮次04 §F 选项①）已生效：Alpha158 158 个因子中**仅约 20 个进入注册表并允许进研究流程**，其余 138 **不得注册、不得进入任何检验**。五条硬约束（轮次05 §二，缺一即判「未采纳」）：

1. **事前锁定（§二①）**：挑选规则须在**任何 IC/收益/换手计算之前**以 `config/alpha158_subset_20.json` 登记，含①挑选算法（分层依据+每层取几个+层内排序键）②随机种子（保证可复现同一份 20 清单）③20 条精确 `alpha158_xxx` 全名。**文件 mtime 必须早于任何 IC 产出**，否则判「事后挑选」、本裁定不成立。
2. **与业绩无关（§二②）**：挑选过程**禁止** `IC`/`ICIR`/`t`/`p`/收益/换手/拥挤度等结果字段参与筛选或排序；允许依据仅限 Qlib 族别（kbar/price/rolling/volume）、窗口（5/10/20/30/60）、算子类别、公式复杂度。**验收**：生成脚本 `grep -ci 'ic\|icir\|sharpe\|return'` = 0（除注释）。
3. **分层覆盖（§二③）**：20 分配须覆盖全部 5 窗口且 kbar/price/rolling 均有代表——kbar 2~3、price 1~2、rolling @5/10/20/30/60 各 3~4，**禁止**全落 1~2 窗口或全同算子。配额表由 架构判定出具（轮次05 P0-1(b)）。
4. **138 降级 + 硬门禁（§二④）**：138 个一律 `status=deprecated`（`registry.delete(factor_id, hard=False)` 软删、保留血缘、可回退，符合 R7）；`alpha158.py` 代码实现可保留作资产，但 `register_alpha158()` 默认只注册白名单 20，注册其余须 `force=True` + 血缘理由；禁止 `hard=True` 物理删。**验收**：`select count(*) from factor_meta where factor_id like 'alpha158%' and status!='deprecated'` = 20（±1）。
5. **锁后不换（§二⑤）**：20 清单锁定后 gate1 放行前不得更换；更换须整批重按新分母校正。

**DSL 正确性验证 vs 因子有效性检验（轮次05 §三，必须切开）**：

| | DSL 正确性验证 | 因子有效性检验 |
|---|---|---|
| 回答 | 表达式引擎算得对不对 | 因子强不强 |
| 判据 | 与 Qlib 官方逐值一致（容差 1e-6） | \|IC\|/\|ICIR\|/\|t\| 对照准入线 |
| 计入 R6 | **不计入**（工具自检） | **必须计入（20 次）** |

**要求**：`docs/alpha158_migration.md` 与派单正文各写一段显式分界声明；用不同脚本目录物理隔离——`scripts/alpha158_parity_*` 做正确性、`research/` 做有效性。一旦拿 20 因子算 IC 即滑入「有效性检验」，本单「R6 不计入」立刻失效、须按 20 次计。

---

## 六、路径冲突修正（轮次02/03）

- 原派单 §3/§五 写「`src/factors/pipeline.py` 做四步标准化 Pipeline」——该文件是 **17:12 的 S2 因子计算流水线**（`"""S2 因子计算 + 验证流水线。"""`），内容完全不同。
- **实际落点**：四步标准化已落在 `src/factors/preprocess.py`（`StandardizePipeline`）。
- **更正**：本单四步标准化＝`preprocess.py`；**不得改动 17:12 的 `pipeline.py`**；如需将两者统一，另立架构判定单，不并入本单。

---

## 七、验收标准（硬性）

| # | 验收项 | 通过标准 |
|---|---|---|
| 1 | **Registry CRUD** | 增删改查因子元数据、版本自增、血缘记录 |
| 2 | **预处理 fail-closed** | 构造「行业全空」「秩亏」用例必须抛错/被旁路标记拦截，**不得**静默输出正常因子值（回归测试 `test_preprocess_failclosed.py` 必过） |
| 3 | **Alpha158 实现** | 158 个因子全部实现、命名规范、无重复；**口径域独立、与 `src/indicators` 禁混用**（见 §5.5） |
| 4 | **Alpha158 注册 + 映射** | `register_alpha158()` 默认注册白名单 20 个（读 `config/alpha158_subset_20.json`，版本/分类/依赖齐全）；其余 138 标 `deprecated`（软删、血缘保留）；Qlib→我方 DSL 映射表完整 158 条无遗漏 |
| 5 | **单测覆盖** | Alpha158 单测覆盖边界条件/NaN/异常值；`preprocess` 回归测试覆盖 fail-closed |
| 6 | **因子清单可指认** | `config/factor_catalog.json` 枚举实际因子函数（文件:行号）；注册覆盖清单**全部**项，缺项即失败 |
| 7 | **向后兼容** | 现有因子注册表/Pipeline 不受影响；`__init__.py` 不破坏既有导出 |
| 8 | **零破坏** | 不改 `src/indicators/` 口径、不改 `src/factors/pipeline.py`（S2）、不写生产库、不发预注册、不判 gate、不触样本外、不重跑 SL-DEV-008 |
| 9 | **20 收敛合规** | ① 注册表 `factor_id LIKE 'alpha158%' AND status!='deprecated'` 计数 = 20（±1 配额微调）；② `config/alpha158_subset_20.json` mtime 早于任何 IC/回测产出；③ 20 清单在 kbar/price/5/10/20/30/60 均有分布、无窗口为 0；④ 清单生成脚本 `grep -ci 'ic\|icir\|sharpe\|return'` = 0（除注释）；⑤ DSL 正确性验证（`scripts/alpha158_parity_*`）与有效性检验（`research/`）物理隔离 |

---

## 八、R6 与边界

- **R6**：本单为基建，**不计入** R6 检验族实验（前提：`is_admission_basis=False` 成立；一旦门槛常量被用于筛选，每跑一轮须计 N 次检验）。
- **R6 归类空白处置（轮次04 B-R6）**：`factor_meta` 实测 185 行（158 Alpha158 + 27 原有），超出 R6「20 个自定义因子」上限；但 Alpha158 属「外部标准因子库照搬」第三类，条文未覆盖，**属法条空白，不可默认合规、亦不可直接判违规**。**在 架构出具 R6 归类判定（自定义 / 内置 / 外部标准库）前，158 因子一律 `status=draft`，不得进入任何 IC 检验、不得计入或豁免 R6**；归类落定前维持现状 draft、不试 IC、不碰准入。附加风险：一旦逐个检验，Bonferroni 分母将由现 16/23 口径扩至 185，校正门槛形同虚设——故在判定前严禁对 158 因子跑任何 IC。
- **用户 23:14 裁定「20 收敛」后 R6 口径（轮次05 §三）**：20 个注册因子一旦进入「因子有效性检验」（算 IC/ICIR/|t| 等），即**必须按 20 次计入 R6**；本单「R6 不计入」仅适用于「DSL 正确性验证」（与 Qlib 官方逐值等价、容差 1e-6，属工具自检、非研究假设）。二者须物理隔离（`scripts/alpha158_parity_*` vs `research/`），且 `docs/alpha158_migration.md` 与派单正文各写一段显式分界声明。
- **迭代轮数**：不耗 ≤5 额度。
- **样本外**：不触（IS 23 期 / OOS 封存不变）。
- **gate1**：自 2026-11-12 22:05 `gate单-阶段2` 起维持**未放行**；本单为基建，不含发新预注册、进阶段 3、放行 gate 的任何安排。

---

## 九、提示词（会话正文，不落盘文件）

> **SL-DEV-009 Phase 1 因子工程化（修正重发 v2）执行提示词**：
>
> **核心目标**：按外部监督者三份结论重做 Phase 1——借 Alpha158 公式（不搬框架）、修 preprocess 静默降级、把因子清单改可指认。
>
> **继承与处置**：`registry.py`/`lifecycle.py`/`testing.py` 已落盘、监督者判合规，**保留**；`preprocess.py` 必须修（见下）；不重跑 SL-DEV-008。
>
> **核心交付**：
> 1. 修 `src/factors/preprocess.py`：行业缺失/秩亏 → fail-closed 抛错（与 `load_guard` 一致），删静默 `return v`；fallback 非空须带 `fallback_used=True` 且不得进准入。
> 2. 新增 `alpha158.py` / `alpha158_expressions.py` / `alpha158_registry.py`：移植 Alpha158 158 个价量因子公式（MIT，代码保留作资产、**注册限白名单 20**），**实现为对齐 Qlib 的独立口径域（与 `src/indicators` 显式区分、禁混用）**，不引入 pyqlib/qrun/MLflow；命名 `alpha158_<分类>_<窗口>_<指标>`；`register_alpha158()` 默认读 `config/alpha158_subset_20.json` 注册 20、余需 `force=True`+血缘。
> 3. 移植 Alpha158 label 定义 `Ref($close,-2)/Ref($close,-1)-1` 作【照搬】基准，与现有 5 日前瞻口径对照（不改用）。
> 4. 新增 `config/factor_catalog.json`：枚举 `src/factors/*.py` 实际因子函数（文件:行号+族别+档位），作为注册表种子。
> 5. 新增 `tests/test_alpha158.py` + `tests/test_preprocess_failclosed.py`（静默降级回归必过）。
> 6. 新增 `docs/alpha158_migration.md`；`__init__.py` 追加导出且不破坏既有。
>
> **硬约束**：
> - testing.py 仅测对错、`IS_ADMISSION_BASIS=False`；**拥挤度不入门槛**；有效性评估进 `trials_ledger` 记账，不藏单测。
> - 不改 `src/indicators/` 口径、不改 17:12 `src/factors/pipeline.py`、不写生产库、不发预注册、不判 gate、不触样本外、不重跑 SL-DEV-008。
> - R6 不计入、迭代轮数不耗。
>
> **验收**：①Registry CRUD；②preprocess fail-closed 回归测试必过（行业全空/秩亏须抛错或旁路标记拦截）；③158 公式实现+白名单 20 注册+映射表完整；④`config/factor_catalog.json` 枚举的实际因子全部注册、缺项即失败；⑤`config/alpha158_subset_20.json` 事前锁定、mtime 早于 IC、分层覆盖；⑥注册表 `alpha158% NOT deprecated`=20、138 deprecated 且血缘留；⑦ DSL parity 与有效性检验物理隔离；⑧向后兼容、零破坏。
>
> **依据链**：外部监督者轮次01/02/03 三份结论；用户 2026-11-13 20:0x 终止 + 20:1x 重新派发；`SL-DEV-007/008` 粗评；`SL-030` 战略裁定；`01-红线与约束.md` R1/R3/R4/R6/R7/R11 + L23；`PM-098`/`PM-099 §六`；`流转/台账回合编号规则.md`（唯一权威）。
