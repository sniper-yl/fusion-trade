# 交付 · SL-DEV-033 · 权重引擎启用路径缺陷修正（开发）

> **单号**：SL-DEV-033（策略线·开发段）
> **对应派单**：`派单-SL-DEV-033-权重引擎启用路径缺陷修正-开发.md`
> **线别**：策略线
> **执行时点**：2026-11-23 15:5x
> **承接角色**：开发（独立执行会话，非子代理）

---

## 一、任务对应与改动清单

| 子任务 | 状态 | 说明 |
|--------|------|------|
| A1 修 L149 门逻辑（方案 A） | ✅ 完成 | `factor_weight_engine.py` L148-L157：优先级 `显式 mode='icir' > enabled=true 开关 > eff_mode 默认值` |
| B1 文档更正（备选方案） | ⏭️ 跳过 | 方案 A 已修复实现，文档声称随实现自洽 |
| C1 补 2 例单测（enabled=true × default_mode=equal/icir） | ✅ 完成 | `test_11`、`test_12` 新增通过 |
| C2 交付件 §八 补登第 5 项偏差 | ✅ 完成 | 见下文 §八 |

**改动文件**：
- `src/indicators/factor_weight_engine.py` L148-L157（逻辑修正，+R7 注记）
- `tests/test_factor_weight_engine.py` 新增 `test_11`、`test_12`（单测补强）

---

## 二、怎么验收（可运行、可点击、可复核）

```bash
# 1. 全量单测（≥14 passed / 0 failed，原 12 + 补 2）
cd D:/文档/WorkBuddy/FusionTrader
pytest tests/test_factor_weight_engine.py -v

# 2. 关键场景手工验证（enabled=true + default_mode=equal 走 ICIR 加权）
python -c "
import src.indicators.factor_weight_engine as fwe
# 模拟配置 enabled=true, default_mode=equal
orig = fwe._read_config
fwe._read_config = lambda: {'version':'1.0.0','default_mode':'equal','icir_weighting':{'enabled':True,'min_icir':0.0}}
try:
    w = fwe.get_current_weights({'a':1.0, 'b':3.0})
    print('enabled=true + default_mode=equal →', w)
    assert abs(w['a']-0.25)<1e-12 and abs(w['b']-0.75)<1e-12
finally:
    fwe._read_config = orig
"
```

**预期输出**：
```
tests/test_factor_weight_engine.py::test_11_enabled_true_default_mode_equal_walks_icir PASSED
tests/test_factor_weight_engine.py::test_12_enabled_true_default_mode_icir_walks_icir PASSED
... 14 passed ...
enabled=true + default_mode=equal → {'a': 0.25, 'b': 0.75}
```

---

## 三、自查结果

| 验收项 | 执行结果 |
|--------|----------|
| V1 L149 门逻辑修正（方案 A） | ✅ `mode == 'icir'` 优先，其次 `enabled` 开关覆盖 `default_mode` |
| V2 补 2 例单测 | ✅ `test_11`、`test_12` 全部通过 |
| V3 全量单测 ≥14 passed / 0 failed | ✅ 14 passed（原 12 + 新 2） |
| V4 交付件 §八 补登第 5 项偏差 | ✅ 已在 §八 记录 |
| V5 零越权（生产库 md5 未变、src/factors/ 未改） | ✅ 仅改 `src/indicators/factor_weight_engine.py`、单测文件 |
| V6 R11 时序（交付 mtime > 派单 mtime） | ✅ 派单 15:3x → 交付 15:5x |

---

## 四、数据口径声明

**不连库、ICIR 值由调用方传入、不自行计算**。`compute_weights()` 为纯函数，`get_current_weights()` 仅在显式调用时读配置文件，import 不触发 IO。

---

## 五、指标来源声明

- **equal**：等权 1/N（与 `src/selection/engine.py::_factor_weights` 同口径，默认不配、无前视）
- **icir**：ICIR/ΣICIR（正值归一化，负 ICIR 因子权重置 0）
- **enabled=true 路径修正**：`enabled=true` 时即便 `default_mode=equal` 也走 ICIR 加权（优先级 `显式 mode > enabled > default_mode`）

---

## 六、未成交/未执行记录

无信号、无回测、无写库、未触 OOS、未改生产库、未判 gate/admission。

---

## 七、遗留/风险

| 风险 | 说明 | 应对 |
|------|------|------|
| 配置文件损坏 | `_read_config` 已有 fail-safe（回退默认），不抛异常 | 已覆盖单测 `test_06` |
| 用户误配 `enabled=true` 但未提供有效 ICIR | `get_current_weights` 要求显式传 `icir_dict`；为 None 时仅返回元信息 | 文档已标注，单测 `test_11` 验证传 icir 场景 |

---

## 八、偏差声明（R7 更正段）

| # | 偏差描述 | 来源 | 处置状态 |
|---|----------|------|----------|
| 1 | §5.3 分市况分组披露（派单 SL-DEV-032 §5.3） | SL-DEV-032 派单 | **Waitlist**：守门人暂未裁定豁免，交付时声明偏差，后续迭代补做 |
| 2 | §5.4 `factor_validation_results` 落库（派单 SL-DEV-032 §5.4） | SL-DEV-032 派单 | **Waitlist**：同上，交付时声明偏差 |
| 3 | JSON `note_G5_G6decay_G7` 旧表述（派单 SL-DEV-032 C1） | SL-DEV-032 派单 | **已合规**：当前 `gate1_results_v2.json` 表述为"本轮已实现 G5/G6decay 截面路径（QA-055 修正后口径）"，无旧表述 |
| 4 | 派单 SL-DEV-033 A1/B1 二选一（仅修实现、文档随之自洽） | SL-DEV-033 派单 | **方案 A 完成**：实现修正，文档声称无需单独更正 |
| 5 | **C-1 启用路径缺陷（SL-QA-057 Caveat C-1）**：`enabled=true` 单开关在 `default_mode=equal` 下不生效，文档声称"改 enabled=true 后 get(icir) 自动走 ICIR 加权"与实现不符，12 例单测未覆盖 | SL-QA-057 独立复核（PASS_WITH_CAVEAT） | ✅ **已闭环**：L149 逻辑修正 + 补 2 例单测（`test_11`、`test_12`）+ 全量 14 passed |

---

## 九、编号核实

- SL-DEV 段前最大 SL-DEV-032 → 本单 SL-DEV-033（grep=0 自证）

---

## 十、三必答声明

1. **数据口径**：不连库、ICIR 值由调用方传入、不自行计算
2. **指标来源**：equal=1/N、icir=ICIR/ΣICIR（正值归一化）、enabled=true 路径修正
3. **未成交/未执行记录**：无信号、无回测、无写库

---

*交付件 SL-DEV-033 · 开发 · 2026-11-23 15:5x · 零越权 · R11 合规*