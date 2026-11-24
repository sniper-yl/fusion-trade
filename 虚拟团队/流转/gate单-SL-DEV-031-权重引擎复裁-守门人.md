# gate 单 · SL-DEV-031 · 因子权重自适应引擎 · 守门人闭环

> **gate 单号**：gate单-SL-DEV-031（守门人产出）
> **判定依据**：
>   - 交付件 `交付-SL-DEV-031-因子权重自适应引擎-开发.md`（10:35:00）
>   - 独立复核报告 `复核报告-SL-QA-057-独立复核-SL-DEV-031-因子权重自适应引擎-测试质量.md`（PASS_WITH_CAVEAT，14:5x）
>   - 守门人粗评（会话内完成，非独立复核）
>   - 主产物 `src/indicators/factor_weight_engine.py`（10:31:50）+ `config/factor_weight_config.json`（10:32:16）+ `tests/test_factor_weight_engine.py`（10:33:29）
>   - QA 取证 `data/slqa031/`（qa057_pytest.txt + qa057_behavior_probe.txt + qa057_logic_gate_probe.txt）
> **判定人**：策略线守门人（唯一 gate 放行权）
> **判定时点**：2026-11-23 15:2x

---

## 阶段 1 准出 checklist 阻塞项 B-3 · 因子权重自适应引擎

> 阶段 1 准出 checklist 要求"因子权重由引擎按 ICIR 自适应调整（后台·可读可见·配置保留·默认不配）"

### 四项达成逐项核验

| 项 | 要求 | 实现 | 判定 |
|---|---|---|---|
| **后台·可读可见** | 提供可读接口/API 查询当前权重配置 | `get_current_weights()` 可读接口在位 | ✅ |
| **配置保留** | 用户可覆盖默认算法（不硬编码） | `config/factor_weight_config.json` 用户可覆盖 `default_mode`/`icir_weighting.enabled`/`min_icir` | ✅ |
| **默认不配** | 默认等权 1/N（未启用 ICIR 加权） | 默认 `mode='equal'`、`enabled=false` → 恒等"默认不配" | ✅ |
| **ICIR 动态调整** | 引擎读 ICIR 值 → 按预设算法计算因子权重 | `compute_weights(mode='icir')` 按 ICIR/ΣICIR 加权（正值归一化） | ✅ |

---

## Gate 判定结论

### ✅ 工程交付质量通过

| 项 | 结果 |
|---|---|
| R11 三机械校验 | ✅ 全过（mtime 正序、真独立署名、证据可复跑） |
| 12 例单测独立复跑 | ✅ 全过（2.73s） |
| 与 selection `_factor_weights` 口径不冲突 | ✅ 等权逐位一致（A-1 实测） |
| "默认不配=等权"核心保障成立 | ✅（A-2 实测） |
| 引擎不 import src/factors（R4 边界隔离） | ✅（A-3 AST 扫描坐实） |
| 零越权 | ✅（V5：生产库 md5 未变、src/factors/ 未改、不判 gate/admission、不触 OOS） |
| 三必答声明实质在位 | ✅（V7） |

**阻塞项 B-3 解除。**

### ⚠️ C-1 启用路径缺陷（不阻断、转后续单）

| 项 | 内容 |
|---|---|
| 缺陷 | `enabled=true` 单一开关在 `default_mode=equal` 下不生效（须同时改 `default_mode=icir`） |
| 影响 | 交付文档声称"改 enabled=true 自动加权"与实现不符 |
| 方向 | 保守方向（少改不生效、不过放权） |
| 定级 | Caveat 级（不翻转结论） |
| 处置 | 转 SL-DEV-033（后续开发单） |

---

## 边界声明（零越权）

- **未写生产库**：全程 mode=ro，生产库 md5 未动
- **未改 src/factors/**：mtime 11-04 未变
- **未触 OOS**：不连库、不读行情
- **未判 admitted/gate**：引擎只做"ICIR→权重"映射、无门判定
- **未起子代理**：全程单会话
- **未创建复核报告**：R11 复核由测试/质量真独立会话产出
- **禁写「双源交叉验证通过」**：全文无该表述（PM-088）
- **gate2~6 冻结**：本 gate 单不触 gate2~6

---

## 下一动作

| 下一动作 | 归属 | 说明 |
|---|---|---|
| C-1 启用路径缺陷修正 | 开发（SL-DEV-033） | 改 L149 门逻辑 or 更正文档声称 + 补 enabled=true 单测 |
| 将权重接入选股/组合 | 后续单 | 须先满足 D-1 配置变更受控 + ICIR 加权经守门人批准启用 |
| 启用 ICIR 加权裁定 | 守门人 + 用户 | D-1 受控，须用户拍板 |

---

**判定人**：策略线守门人（唯一 gate 放行权）
**判定时点**：2026-11-23 15:2x
**依据**：交付件（10:35:00）+ 独立复核报告 SL-QA-057（PASS_WITH_CAVEAT，14:5x）+ `data/slqa031/` 取证 + `01-红线与约束.md` R1/R4/R7/R11 + PM-088 + PM-174

*gate 单 SL-DEV-031 · 守门人 · 2026-11-23 15:2x · 因子权重自适应引擎四项达成 · 阻塞项 B-3 解除 · C-1 启用路径缺陷转 SL-DEV-033 · 零越权*