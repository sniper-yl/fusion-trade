# 复核单 · SL-QA-057 · 独立复核 · SL-DEV-031 · 因子权重自适应引擎

> **复核对象**：`src/indicators/factor_weight_engine.py`（mtime 2026-11-23 10:31:50）+ `config/factor_weight_config.json`（10:32:16）+ `tests/test_factor_weight_engine.py`（10:33:29）+ 交付件 `交付-SL-DEV-031-因子权重自适应引擎-开发.md`（10:35:00）
> **粗评**：守门人 `粗评-SL-DEV-031-...md`（通过·工程交付质量，非独立复核）
> **复核性质**：R11 独立复核（红线 R1–R11 + 约束 C1–C8 + 三个必答声明 逐条细核）
> **复核角色**：测试/质量（真独立会话，非 PM/守门人/开发/数据工程自兼、非编排子代理）
> **状态**：🆕 **已立单·待独立复核**
> **验收**：R11 三机械校验 + 事实重核 + 零越权 + 关注点独立裁定

---

## 一、复核范围

| 红线/约束 | 复核重点 |
|-----------|----------|
| **R1 禁造数** | 配置文件缺失/损坏回退默认等权、不填充假值；ICIR 加权无正值兜底等权 |
| **R4 单点** | 引擎不自行计算 ICIR（由调用方传入）、不重复实现 IC 计算逻辑；不 import src/factors |
| **R7 口径漂移** | 等权算法与 selection `_factor_weights` 同口径（1/N、无前视）；本单不改 selection/engine.py |
| **R11 独立复核** | 本复核真独立会话、mtime 晚于复核单、首屏真独立署名、证据可复跑 |

---

## 二、复核验收清单

| 项 | 验收内容 |
|----|----------|
| **V1** | `compute_weights()` 函数在、签名 `compute_weights(icir_dict, mode='equal', min_icir=0.0) -> dict`、支持 equal/icir 两模式 |
| **V2** | 单测独立复跑 ≥6 passed / 0 failed（交付件声称 12 例） |
| **V3** | `config/factor_weight_config.json` 在位、默认 `default_mode=equal`、`icir_weighting.enabled=false`（默认不配） |
| **V4** | `get_current_weights()` 可读接口在、`icir_dict=None` 返回配置元信息、`icir_dict={...}` 默认走等权 |
| **V5** | 零越权：生产库 md5 前后一致、src/factors/ 未改、未判 admitted/gate、未触 OOS |
| **V6** | src/ 改动仅限 `factor_weight_engine.py` 新建 + `__init__.py` 追加 import（R7）；不 import src/factors |
| **V7** | 三个必答声明实质在位、可复跑命令齐 |

---

## 三、关注点（需独立裁定）

| 关注点 | 裁定要求 |
|--------|----------|
| **A-1** | `compute_weights` 与 selection `_factor_weights` 口径是否真不冲突（等权 1/N 同口径、无前视、不混用） |
| **A-2** | ICIR 加权"默认未启用"是否真强制保障（`get_current_weights(icir)` 默认配置下走等权、须显式 enabled=true 才加权） |
| **A-3** | 引擎是否真不 import src/factors（R4 边界隔离） |
| **A-4** | 交付件 §八 口径偏差与边界是否诚实登记（未接线选股/组合、ICIR 加权默认未启用、引擎不计算 ICIR、升 active 权重生效路径） |

---

## 四、R11 三机械校验（复核报告首屏必填）

| 校验项 | 通过标准 |
|--------|----------|
| 1. mtime 正序 | 报告 mtime > 复核单 mtime > 交付件 mtime > 派单 mtime |
| 2. 首屏真独立签名 | 「产出会话：测试/质量（真独立会话，非 PM/守门人/开发/数据工程自兼、非编排子代理）」 |
| 3. 证据可复跑 | 附 `qa_verify.py`、`qa_evidence.json`，独立复跑 12 例单测、grep 引擎无 SQL 写语句、grep 引擎不 import src/factors，任何人可重跑 |

---

## 五、复核报告产出要求

| 项 | 要求 |
|----|------|
| 报告文件名 | `复核报告-SL-DEV-031-测试质量.md` |
| 首屏必填 | 产出会话、复核对象、R11 三机械校验自证表、三个必答声明 |
| 结构 | §一 执行摘要 / §二 V1–V7 逐项 / §三 关注点 A-1~A-4 独立裁定 / §四 R11 三机械 / §五 可复跑命令 / §六 结论（PASS/PASS_WITH_CAVEAT/FAIL） |
| 证据目录 | `data/slqa031/` |

---

## 六、边界（复核会话严禁）

- ❌ 创建/修改 `交付-*.md`、`派单-*.md`、`gate单-*.md`
- ❌ 写生产库、改 src/、改注册表、触 OOS
- ❌ 代判 admitted/gate、代守门人裁定
- ❌ 采信开发/守门人自述（R11 必须独立重跑）

---

*复核单 SL-DEV-031 · 守门人 · 2026-11-23 10:4x · 已立单·待独立复核 · 12 例单测守门人独立复跑全过 · 工程交付质量粗评通过 · 阻塞项 B-3 解除*