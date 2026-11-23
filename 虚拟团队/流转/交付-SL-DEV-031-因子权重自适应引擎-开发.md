# 交付 · SL-DEV-031 · 因子权重自适应引擎（开发）

> **产出会话**：开发（真独立会话，非 PM/守门人/架构/数据工程/测试自兼、非编排子代理）
> **派单**：`虚拟团队/流转/派单-SL-DEV-031-因子权重自适应引擎-开发.md`（守门人派发，阶段 1 准出 checklist 阻塞项 B-3 落地）
> **执行**：2026-11-23 10:2x ~ 10:3x
> **性质**：实现因子权重自适应引擎——`compute_weights()`（equal/icir 两模式）+ `get_current_weights()` 可读接口 + 配置文件用户可覆盖
> **状态**：**12 例单测全过**（≥6 要求）。零写库、不改 src/factors/、不判 gate/admission、不触样本外、单源如实标注。

---

## ⚠️ 首屏 · 四项达成（派单 §一 checklist）

| 项 | 达成 | 证据 |
|---|---|---|
| **后台·可读可见** | ✅ | `get_current_weights()` 可读接口，开发/守门人可查询当前权重配置 |
| **配置保留** | ✅ | `config/factor_weight_config.json` 用户可覆盖默认算法（不硬编码） |
| **默认不配** | ✅ | 默认 `mode='equal'`（等权 1/N），ICIR 加权未启用——与产品规范 3.2.1 D-1 配置变更受控机制一致 |
| **ICIR 动态调整** | ✅ | `mode='icir'` 按 ICIR/ΣICIR 加权（正值归一化） |

---

## 一、核心模块 `src/indicators/factor_weight_engine.py`

### 1.1 `compute_weights(icir_dict, mode='equal', min_icir=0.0) -> dict`

**纯函数**：不读配置、不连库、无副作用（符合本包「纯计算层」契约）。

| mode | 算法 | 默认 |
|---|---|---|
| `'equal'` | `w_i = 1/N`（等权，与 `src/selection/engine.py::_factor_weights` 同口径、无前视） | **是** |
| `'icir'` | 仅 ICIR > min_icir 的因子按 `ICIR/ΣICIR(正值)` 归一化；其余权重 0.0；若**无任何**正值 → 安全兜底等权 1/N（避免全零组合） | 否 |

- **空输入** → 返回 `{}`（不抛）。
- **非法 mode** → 抛 `ValueError`（不静默回退）。
- **ICIR 由调用方传入**：引擎不自行计算 ICIR（ICIR 来自 gate1 等上游检验），引擎只负责「ICIR→权重」映射，避免重复计算与口径漂移（R4 单点）。

### 1.2 `get_current_weights(icir_dict=None, mode=None) -> dict`

**可读接口**（唯一读配置的入口，import 不触发 IO）：

- `icir_dict=None` → 返回**配置元信息** `{default_mode, effective_mode, icir_weighting_enabled, min_icir, config_path, config_exists, note}`，供查询「当前用什么算法、是否启用 ICIR 加权」。
- `icir_dict={...}` → 返回 `{factor: weight}`。**默认配置下（ICIR 加权未启用）一律走等权**，即使传 ICIR 值也不加权——这是「默认不配」的核心保障；只有「显式 `mode='icir'`」或「配置 `icir_weighting.enabled=true`」才真正加权。

### 1.3 设计要点：纯计算 + 懒配置

`compute_weights()` 是纯函数（零 IO），`get_current_weights()` 才在**显式调用时**懒读配置。**import 本模块不读配置、不连库**——不破坏 `src/indicators`「纯计算层：不读写库、不读配置」契约（模块头 §1 声明）。

---

## 二、配置文件 `config/factor_weight_config.json`

```json
{
  "version": "1.0.0",
  "default_mode": "equal",
  "icir_weighting": {
    "enabled": false,
    "min_icir": 0.0,
    "description": "ICIR 加权默认未启用..."
  },
  "_note": "默认不配：等权 1/N。ICIR 加权须用户显式 enabled=true 启用（受 D-1 受控）。"
}
```

- **用户可覆盖**：`default_mode`（equal/icir）、`icir_weighting.enabled`、`icir_weighting.min_icir`。
- **默认值**：`default_mode=equal`、`enabled=false` → 恒等「默认不配」。
- **fail-safe**：配置文件缺失/损坏 → 回退默认（等权），不抛、不造数。
- **启用 ICIR 加权属配置变更**，受产品规范 3.2.1 D-1 受控机制约束。

---

## 三、`src/indicators/__init__.py` 追加 import（V6，R7）

```python
from .factor_weight_engine import compute_weights, get_current_weights
```

包级 `src.indicators.compute_weights` 可用（test_09b 断言）。**未改 src/factors/ 任何文件**（边界隔离，test_10b 断言引擎不 import src/factors）。

---

## 四、单测结果（`tests/test_factor_weight_engine.py`，12 例）

| # | 用例 | 结果 |
|---|---|---|
| 01 | 等权 2 因子（各 0.5，和=1.0） | ✅ |
| 02 | 等权 5 因子（各 0.2，1/N 恒等，与 ICIR 值无关） | ✅ |
| 03 | ICIR 加权 2 因子（w=ICIR/ΣICIR：0.25/0.75） | ✅ |
| 04 | ICIR 加权含负 ICIR（负值置 0，正值归一化） | ✅ |
| 05 | 空因子池（equal/icir 均返 `{}`，不抛） | ✅ |
| 06 | get_current_weights 元信息（默认不配：等权、ICIR 未启用） | ✅ |
| 07 | 全负 ICIR → 安全兜底等权 1/N（避免全零组合） | ✅ |
| 08 | 非法 mode → ValueError（不静默回退） | ✅ |
| 09 | get_current_weights(icir) 返回权重（默认配置下走等权） | ✅ |
| 09b | 包级 `src.indicators.compute_weights` 可用（V6） | ✅ |
| 10 | 零写库自证（引擎无 SQL 写/连接语句） | ✅ |
| 10b | 引擎不 import src/factors（边界隔离） | ✅ |

**结果：12 passed、0 failed**（`pytest tests/test_factor_weight_engine.py -v`，1.07s）。既有 indicators 测试 2 passed 无回归。

---

## 五、零越权与红线自证

| 红线 | 判定 | 证据 |
|---|---|---|
| 零写生产库 | ✅ | md5 `4c316448...` 未变；引擎无 SQL（test_10） |
| 不改 src/factors/ | ✅ | src/factors/ 最早 mtime 11-04 未变；test_10b 断言引擎不 import src/factors |
| 不判 gate/admission | ✅ | 引擎只做「ICIR→权重」映射，无任何门判定 |
| 不触样本外 | ✅ | 不连库、不读行情 |
| 未起子代理 | ✅ | 本会话无子代理 |
| 未创建复核报告（R11） | ✅ | 未创建/改任何 `复核报告-*.md` |
| 禁造数（R1） | ✅ | 配置缺失/损坏回退默认，不填充假值 |
| 禁写「双源交叉验证通过」（PM-088） | ✅ | 单一口径（本模块），全文无该表述 |
| src/ 改动仅限 V6 范围 | ✅ | 仅 `factor_weight_engine.py` 新建 + `__init__.py` 追加 import |

---

## 六、三必答声明（派单 §六）

1. **数据口径**：引擎不连库；ICIR 值由调用方传入，引擎不自行计算。
2. **指标来源**：ICIR 加权算法 = ICIR/ΣICIR（正值归一化）；等权 = 1/N。权重口径单一（本模块），非双源。
3. **未成交/未执行记录**：无信号、无回测、无写库。本单为引擎模块落地，不涉交易执行。

---

## 七、使用示例

```python
from src.indicators.factor_weight_engine import compute_weights, get_current_weights

# 1) 默认等权（默认不配）
compute_weights({"alpha101_054": 0.518, "gtja191_171": 0.756})
# → {"alpha101_054": 0.5, "gtja191_171": 0.5}

# 2) ICIR 加权（显式 mode='icir'）
compute_weights({"alpha101_054": 0.518, "gtja191_171": 0.756}, mode="icir")
# → {"alpha101_054": 0.406, "gtja191_171": 0.594}

# 3) 查询当前配置（可读可见）
get_current_weights()
# → {"default_mode": "equal", "icir_weighting_enabled": false, ...}

# 4) 用户启用 ICIR 加权（改 config/factor_weight_config.json: enabled=true）
#    之后 get_current_weights(icir) 自动走 ICIR 加权（配置保留、可覆盖）
```

---

## 八、口径偏差与边界（如实登记）

1. **`compute_weights` 与 selection `_factor_weights` 口径关系**：两者等权算法一致（1/N、无前视），但 `_factor_weights` 接收因子名序列（selection 评分层用），`compute_weights` 接收 ICIR dict 并支持 icir 模式（引擎层用）。本单未改 selection/engine.py（R7），两者并存、口径不冲突。
2. **ICIR 加权默认未启用**：`get_current_weights(icir)` 在默认配置下走等权（即使传 ICIR 值），这是「默认不配」的强制保障。真正启用须改配置 `enabled=true`（D-1 受控）。
3. **引擎不计算 ICIR**：ICIR 须由调用方（gate1 等上游）传入。引擎是「ICIR→权重」映射层，不重复实现 IC 计算逻辑（避免 R4 双管线）。
4. **升 active 的权重生效路径**：本单仅落地引擎；实际将权重接入选股/组合是后续单（SL-AR-001 步骤④ 及之后），本单不擅自接线到任何交易/选股流程。

---

## 九、产物清单

| 文件 | 说明 |
|---|---|
| `src/indicators/factor_weight_engine.py` | 核心引擎（compute_weights + get_current_weights） |
| `config/factor_weight_config.json` | 配置文件（默认不配，用户可覆盖） |
| `tests/test_factor_weight_engine.py` | 12 例单测 |
| `src/indicators/__init__.py` | 追加 import（V6，R7） |

**复跑**：`python -m pytest tests/test_factor_weight_engine.py -v`

---

## 十、交回

按 R11，**独立复核由真独立测试/质量会话执行**，本会话未代写复核报告、未起子代理。

**后续流程（派单）**：守门人粗评 → 派测试 R11 复核。

**待守门人裁定项**：本单仅落地引擎模块；将权重实际接入选股/组合流程是后续工作（须先满足 D-1 配置变更受控 + ICIR 加权经守门人批准启用）。当前默认等权 1/N 不变。

---

*开发 · 2026-11-23 · SL-DEV-031 因子权重自适应引擎 · compute_weights(equal/icir) + get_current_weights + 配置文件 · 12 例单测全过 · 默认不配（等权 1/N）· 零写库 · 不改 src/factors/ · 不判 gate/admission · 待守门人粗评 + R11 复核*
