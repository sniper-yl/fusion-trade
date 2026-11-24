# 派单 · SL-DEV-033 · 权重引擎启用路径缺陷修正（开发）

> **单号**：SL-DEV-033（策略线·开发段，前最大 SL-DEV-032 已占用；033 空闲已核实，全库 grep=0 自证）
> **派发角色**：守门人（策略线）
> **承接角色**：开发（独立执行会话，非子代理）
> **线别**：策略线
> **优先级**：P2
> **性质**：**SL-QA-057 Caveat C-1 落地**——权重引擎启用路径实现缺陷修正 + 文档更正 + 单测补强

---

## 一、背景

SL-QA-057 独立复核（PASS_WITH_CAVEAT）发现：

| 项 | 内容 |
|---|---|
| **缺陷** | `enabled=true` 单一开关在 `default_mode=equal` 下不生效 |
| **根因** | 逻辑门 L149：`eff_mode=='icir' and (mode=='icir' or enabled)` —— `eff_mode=equal` 时第一条件即 False |
| **文档声称** | "改 `enabled=true` 之后 `get(icir)` 自动走 ICIR 加权" —— 与实现不符 |
| **单测盲区** | 12 例未覆盖 `enabled=true` 场景（test_09/09b 只测默认配置） |
| **方向** | 保守方向（少改不生效、不过放权）——不翻转结论 |

---

## 二、任务内容（二选一 + 补单测 + 补文档）

### 方案 A：修 L149 门逻辑（推荐）

| 子任务 | 说明 |
|--------|------|
| A1 | 改 `factor_weight_engine.py` L149 门逻辑：`eff_mode == 'icir' or (enabled and mode != 'equal')` 或等效改法 |
| A2 | 确保 `enabled=true + default_mode=equal` 场景下 `get_current_weights(icir)` 走 ICIR 加权 |

### 方案 B：更正文档声称（备选）

| 子任务 | 说明 |
|--------|------|
| B1 | 交付件 §1.2/§七.4 改为"须同时设 `default_mode=icir` + `enabled=true` 才加权" |
| B2 | R7 追加更正注记（不删原文） |

### 必做（无论 A/B）

| 子任务 | 说明 |
|--------|------|
| C1 | 补 2 例单测：`enabled=true × default_mode=equal` → 走 ICIR 加权；`enabled=true × default_mode=icir` → 走 ICIR 加权 |
| C2 | 交付件 §八 补登第 5 项偏差（C-1 启用路径缺陷） |

---

## 三、验收口径

| 项 | 标准 |
|----|------|
| V1 | L149 门逻辑修正 or 文档更正（二选一，方案 A 推荐） |
| V2 | 补 2 例单测（enabled=true × default_mode=equal → 走 ICIR 加权） |
| V3 | 全量单测 ≥14 passed / 0 failed（原 12 + 补 2） |
| V4 | 交付件 §八 补登第 5 项偏差（R7） |
| V5 | 零越权：生产库 md5 未变、src/factors/ 未改、不判 gate/admission |
| V6 | R11 时序（交付 mtime > 派单 mtime） |

---

## 四、边界与禁令

- ❌ 不写生产库
- ❌ 不改 src/factors/
- ❌ 不判 gate/admission
- ❌ 不触 OOS
- ❌ 不起子代理
- ❌ 不创建复核报告（R11）
- ❌ 禁造数（R1）
- ❌ 禁写"双源交叉验证通过"（PM-088）
- ✅ 仅改 `factor_weight_engine.py` L149 门逻辑 or 交付件文档 + 补 2 例单测 + 补交付件偏差

---

## 五、三必答声明

1. **数据口径**：不连库、ICIR 值由调用方传入、不自行计算
2. **指标来源**：equal=1/N、icir=ICIR/ΣICIR（正值归一化）、enabled=true 路径修正
3. **未成交/未执行记录**：无信号、无回测、无写库

---

## 六、编号核实

- SL-DEV 段前最大 SL-DEV-032 → 本单 SL-DEV-033（grep=0 自证）

---

## 七、依据

- `SL-QA-057` Caveat C-1（启用路径缺陷 + 文档不符 + 单测盲区）
- `SL-QA-057` §三 A-2（逻辑门穷举 S2~S4 实测）
- `01-红线与约束.md` R1/R7/R11、PM-088

---

## 八、提示词

> 📌 提示词见会话正文，本文件只留占位注记；承接角色按会话正文提示词执行（附二：提示词只在会话正文给、不写进任务单文件）