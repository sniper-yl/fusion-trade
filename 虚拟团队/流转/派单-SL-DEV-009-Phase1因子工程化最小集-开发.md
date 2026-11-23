# 派单 · SL-DEV-009 · Phase 1 因子工程化最小集（策略线 · 开发）

> **承接角色**：策略线 · 开发（`SL-DEV` 段派单号，实扫最大 `008` +1）
> **派单角色**：策略线守门人　|　**派单依据**：外部监督者建议 + 用户 2026-11-13 17:5x「Phase 1 因子工程化最小集不做了吗」→ 重新评估后决定**立即启动**，不等 Qlib spike 结果
> **派单性质**：基础设施建设（不写生产库、不改 src 正式逻辑、不发预注册、不判 gate、不触样本外）
> **数据源**：复用现有 `stock_daily` / `daily_market_cap` / `universe_snapshot` / 两融快照 / `tdxhy.cfg`
> **派单时间**：2026-11-13 20:0x

---

## 〇、人话版任务（先看这里）

**核心目标**：在现有代码库上补齐「因子工程化最小可用集」，让后续所有因子研究有标准化管线可用。

**不是造新轮子，是把现有零散能力（23 量价因子 + 4 两融因子、四步预处理、单测片段）打包成「可复用、可测试、可版本化」的标准管线。**

---

## 一、背景与必要性

### 1.1 现状痛点（外部监督者 §六 B 确认）

| 缺口 | 现状 | 影响 |
|---|---|---|
| **因子注册表** | 无。因子散落在 `src/factors/*.py`，无元数据、无版本、无血缘 | 无法追踪、无法复用、无法审计 |
| **标准化 Pipeline** | 分散在 `SL-DEV-007` 脚本中，硬编码、不可配置、不可复用 | 每新因子都要重写预处理逻辑 |
| **自动化测试** | 无。每次加因子都要手写验证脚本 | 验证成本高、易漏项、不可复现 |
| **版本管理** | 无。因子改动无痕迹、无回滚 | 无法追溯、无法灰度 |

### 1.2 本单解决目标

| 目标 | 验收标准 |
|---|---|
| **因子注册表** | 元数据 schema 定义、版本管理、血缘追踪、CRUD API |
| **四步标准化 Pipeline** | 去极值→行业中性化→市值中性化→标准化，可配置、可插拔、可单测 |
| **因子单测框架** | IC/IR/换手/衰减/相关性自动算，门槛自动卡，一键跑全套 |
| **验证可用性** | 能跑通 SL-DEV-008 周度调仓验证（V3/V4 对照） |

---

## 二、交付物清单（硬性交付）

| # | 交付物 | 说明 |
|---|---|---|
| 1 | `src/factors/registry.py` | 因子注册表核心模块（CRUD、元数据校验、版本管理） |
| 2 | `src/factors/pipeline.py` | 四步标准化 Pipeline（可配置、可插拔、可单测） |
| 3 | `src/factors/lifecycle.py` | 生命周期管理（版本、血缘、状态流转） |
| 4 | `src/factors/testing.py` | 自动化测试框架（IC/IR/换手/衰减/相关性/拥挤度） |
| 5 | `src/factors/__init__.py` | 统一导出、向后兼容 |
| 6 | `tests/test_factors_*.py` | 单测/集成测试（覆盖率 ≥80%） |
| 7 | `docs/factor_engineering.md` | 架构文档 + 使用指南 |
| 8 | `data/factor_registry/` | 注册表持久化存储（JSON/SQLite） |

---

## 三、核心设计要求（硬性约束）

### 3.1 因子注册表 Schema（最小字段集）

```python
# 最小元数据字段
FactorMeta = {
    "factor_id": str,           # 唯一标识
    "name": str,                # 显示名称
    "category": str,            # 分类：price/volume/fundamental/technical/margin/alternative
    "formula": str,             # 表达式/逻辑描述
    "params": dict,             # 参数字典（可为空）
    "dependencies": list,       # 依赖因子/数据源
    "version": str,             # 语义化版本
    "status": str,              # draft/verified/production/deprecated
    "author": str,
    "created_at": datetime,
    "updated_at": datetime,
    "lineage": dict,            # 血缘：父因子、变更记录
    "metrics": dict,            # 关键指标：IC/IR/换手/衰减/相关性
    "gate_status": str,         # gate 状态
}
```

### 3.2 四步标准化 Pipeline（配置驱动）

```python
PipelineConfig = {
    "steps": [
        {"name": "winsorize", "params": {"method": "mad", "k": 5}},
        {"name": "industry_neutralize", "params": {"industry_map": "tdxhy.cfg"}},
        {"name": "mktcap_neutralize", "params": {"log_mktcap": True}},
        {"name": "zscore", "params": {}}
    ],
    "fallback": {
        "industry_neutralize": {"enabled": False, "reason": "no_industry_map"}
    }
}
```

### 3.3 单测框架最小指标集

| 指标 | 计算 | 门槛 | 来源 |
|---|---|---|---|
| IC / RankIC | 截面横截面 | >0.03 | 阶段 1 checklist |
| ICIR | IC 均值 / 标准差 | >0.5 | 阶段 1 checklist |
| t-stat | t 检验 | >2 | 阶段 1 checklist |
| 换手率 | 换手率公式 | <0.3 | 阶段 1 checklist |
| IC 衰减 | IC 随持有期衰减 | 监控 | 阶段 1 checklist |
| 相关性/中性化 | 与已注册因子 | <0.7 | 阶段 1 checklist |
| 拥挤度 | 因子拥挤度指标 | 监控 | 新增 |

---

## 四、验收标准（硬性）

| # | 验收项 | 通过标准 |
|---|---|---|
| 1 | **注册表 CRUD** | 能增删改查因子元数据，版本自增，血缘记录 |
| 2 | **Pipeline 可配置** | 能通过配置启用/禁用任意步骤，参数可调 |
| 3 | **单测覆盖** | 核心模块覆盖率 ≥80%，CI 可跑通 |
| 4 | **自动化指标** | 一键跑完 IC/IR/换手/衰减/相关性/拥挤度 |
| 5 | **向后兼容** | 现有 27 个因子（23 量价 + 4 两融）能无缝注册、跑通 |
| 6 | **SL-DEV-008 验证** | 能跑通 SL-DEV-008 周度调仓验证（V3/V4 对照） |
| 7 | **零破坏** | 不改 `src/` 正式逻辑，不写生产库，不发预注册 |

---

## 五、实现约束（硬性）

| 约束 | 说明 |
|---|---|
| **不写生产库** | 只读 `data/fusiontrader.db`，新表落 `data/factor_registry/` |
| **不改 src/ 正式逻辑** | 新代码落 `src/factors/` 新模块，不改动现有 `src/factors/*.py` |
| **不发预注册** | 纯基建，不发因子预注册 |
| **不判 gate** | 纯基建，不触 gate |
| **不触样本外** | 只用样本内数据（as_of ≤ 2026-11-06） |
| **R6 记账** | 本单为基建，**不计入 R6 检验族实验** |
| **迭代轮数** | 不耗 ≤5 额度 |

---

## 六、验收交付物（最小集）

| 文件 | 内容 |
|---|---|
| `src/factors/registry.py` | 注册表核心 |
| `src/factors/pipeline.py` | Pipeline 核心 |
| `src/factors/lifecycle.py` | 生命周期管理 |
| `src/factors/testing.py` | 单测框架 |
| `src/factors/__init__.py` | 统一导出 |
| `tests/test_factors_registry.py` | 注册表测试 |
| `tests/test_factors_pipeline.py` | Pipeline 测试 |
| `tests/test_factors_testing.py` | 单测框架测试 |
| `docs/factor_engineering.md` | 架构文档 + 使用指南 |
| `data/factor_registry/factor_registry.sqlite` | 注册表持久化 |

---

## 六、验收流程

1. **开发自测**：跑通所有单测，覆盖率 ≥80%
2. **向后兼容**：现有 27 个因子全部注册、跑通 Pipeline、出指标
3. **SL-DEV-008 验证**：跑通 SL-DEV-008 周度调仓验证（V3/V4 对照），结果与交付一致
4. **守门人粗评**：R11 独立重跑零偏差、指纹零变化、零写库

---

## 七、R6 与边界

- **R6**：本单为基建，**不计入 R6 检验族实验**
- **迭代轮数**：不耗 ≤5 额度
- **样本外**：不触

---

## 七、依据链

`SL-DEV-007` 粗评（`SL-033`）、`SL-DEV-008` 粗评（`SL-033`）、外部监督者报告 §七「值得白拿的三样」、用户 2026-11-13 19:5x「开始」、`SL-030` 战略裁定、`01-红线与约束.md` R2/R3/R5/R6/R7/R11 + L23、`PM-098`、`PM-099 §六`、`流转/台账回合编号规则.md`（唯一权威）。

---

## 八、提示词（附会话正文，不落盘文件）

> 📌 更正（2026-11-15 · PM-225）：本段提示词全文系历史落盘，与现行口径（提示词只在会话正文、不落盘文件，见 `团队会话启动提示词.md` 附二）不符；本段仅存档留痕，承接角色以会话正文提示词为准，不依本段执行。
> **SL-DEV-009 Phase 1 因子工程化最小集执行提示词**：
> **SL-DEV-009 Phase 1 因子工程化最小集执行提示词**：
> 
> **核心目标**：在现有代码库上补齐「因子工程化最小可用集」。
> 
> **核心交付**（4 个核心模块 + 测试 + 文档）：
> 1. `src/factors/registry.py` - 因子注册表（CRUD、元数据校验、版本管理、血缘追踪、JSON/SQLite 持久化）
> 2. `src/factors/pipeline.py` - 四步标准化 Pipeline（去极值→行业中性化→市值中性化→标准化，配置驱动、可插拔、可单测）
> 3. `src/factors/lifecycle.py` - 生命周期管理（版本管理、血缘追踪、状态流转）
> 4. `src/factors/testing.py` - 自动化测试框架（IC/IR/换手/衰减/相关性/拥挤度自动算，门槛自动卡）
> 5. `tests/test_factors_*.py` - 单测/集成测试（覆盖率 ≥80%）
> 5. `docs/factor_engineering.md` - 架构文档 + 使用指南
> 
> **验收标准**：
> 1. 注册表 CRUD + 版本管理 + 血缘追踪
> 5. Pipeline 可配置、可插拔、可单测
> 5. 单测覆盖率 ≥80%，CI 跑通
> 5. 一键跑完 IC/IR/换手/衰减/相关性/拥挤度
> 5. 现有 27 个因子（23 量价 + 4 两融）无缝注册、跑通
> 5. 能跑通 SL-DEV-008 周度调仓验证（V3/V4 对照一致）
> 
> **硬约束**：
> - 不写生产库（只读 fusiontrader.db，新表落 data/factor_registry/）
> - 不改 src/ 正式逻辑（新代码落 src/factors/ 新模块）
> - 不发预注册、不判 gate、不触样本外
> - R6 不计入、迭代轮数不耗
> - 向后兼容：现有 27 因子无缝迁移
> 
> **R6**：本单为基建，**不计入 R6 检验族实验**
> 
> **产出**：`src/factors/registry.py`、`pipeline.py`、`lifecycle.py`、`testing.py`、`__init__.py`、`tests/test_factors_*.py`、`docs/factor_engineering.md`、`data/factor_registry/factor_registry.sqlite`。
> 
> **依据链**：`SL-DEV-007/008` 粗评、外部监督者 §七「值得白拿的三样」、用户 2026-11-13 17:5x「开始」、`SL-030` 战略裁定、`01-红线与约束.md` R2/R3/R5/R6/R7/R11 + L23、`PM-098`、`PM-099 §六`、`流转/台账回合编号规则.md`（唯一权威）。