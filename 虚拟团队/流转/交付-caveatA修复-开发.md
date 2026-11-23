# 交付 · caveat A 权重层前视修复（开发 → 测试/质量）

> 开发 → 测试/质量　日期：2026-11-04
> 承接：`派单-caveatA修复-开发.md`（策略线阶段 1 gate 前置 P1-0，阻断准入）
> 依据：`监督结论-S7-外部监督者.md` G.2、`gate单-阶段1-前置项登记.md` P1-0、`01-红线与约束.md` R2
> 修复方案：**选项 A —— 全因子等权（1/N）**
> 性质：策略线阶段 1 准入前置修复（非系统线 Sprint 本体）

---

## ⚠️ 修复声明（派单必办 5 要求，写在本单显著位置）

> **已切换至等权权重、零前视路径，无全样本 ICIR 加权残留。**

- `_factor_weights` 现返回恒等 `1/N`，**完全不读** `factor_validation_results` 的收益统计列；
- 原全样本 IC 统计量加权路径（含其调用点、`mode` 参数、`weight_mode` 参数）**已彻底删除**；
- `grep shift(-5) src/selection/` → **零命中**；`grep -i icir src/selection/` → **零命中**；
- `caveat_A` 字段**继续保留**（未删除），标注文字已更新为「已修复为等权」。

---

## 一、三个必答字段

### 数据口径声明
**本轮未动任何数据清洗 / 填充 / 插值 / 倒推逻辑，未动 `src/data/`。**
- 改动仅限：`src/selection/engine.py`（权重函数 + 调用点 + `run` 签名）、`src/backtest/engine.py`（仅 `caveat_A` 标注文字）、`tests/test_s3_selection.py`（新增 4 条用例）。
- 生产库写操作仅来自**探针 3/4 的独立验证导入**（见第四节计数表），非测试污染。

### 指标来源声明
- **因子权重 = 恒等 1/N**，N = 截面面板中实际有值（非全 NaN）的因子列数。
  - 为什么按「有值列」而非「全部列」等权：NaN 列不参与评分，若计入 N 会稀释有效因子权重（`z[c].fillna(0)` 使 NaN 列贡献恒为 0，但权重被摊薄）。故 N 取有值列数，使权重和恒为 1。
- **不读任何 IC / ICIR 统计量**：原加权依赖的 `AVG(ABS(icir))` 已随函数重写消失，`factor_validation_results` 在权重链中不再出现（仅 `_factor_library_status` 的 `COUNT(*)` 查询保留，用于 D-9 降级标注，与权重无关）。
- **前复权仍经 `adjust.py` 单点**（R4）：本轮未改复权路径。

### 未成交 / 未执行记录（R9/R10 必答）
- 本轮**未新增**任何成交 / 未成交路径，`s3_threshold` 的未成交归因（`backtest_unfilled` 四类原因）与未平仓切分（`position_snapshot`）逻辑未改。
- 探针 4 重跑 run 9（s3_threshold）：`n_unfilled=0`、`n_open_positions=0`、`n_trades=2`，无未成交 / 未平仓记录产生。

---

## 二、必办 1｜`_factor_weights` 全因子等权 ✅

**改动前**（原实现，已删除）：
```python
def _factor_weights(db_path, mode="icir"):
    conn = get_conn(db_path)
    rows = conn.execute(
        "SELECT factor, AVG(ABS(icir)) AS w FROM factor_validation_results "
        "WHERE is_latest=1 AND icir IS NOT NULL GROUP BY factor"
    ).fetchall()
    ...
    if mode == "icir" and weights:
        total = sum(weights.values())
        return {k: v / total for k, v in weights.items()}
    return None   # 等权 fallback（需上层再算一遍）
```

**改动后**：
```python
def _factor_weights(factor_names):
    """因子权重: 全因子等权 (1/N)。

    P1-0 caveat A 修复: 原实现取全样本 IC 统计量作权重, 该统计量由未来收益算出,
    权重掺入未来信息 (权重层前视)。现改为恒等等权, 完全不读校验表的收益统计列,
    无前视、无新增时序依赖。
    """
    n = len(list(factor_names))
    if n <= 0:
        return {}
    w = 1.0 / n
    return {f: w for f in factor_names}
```

**调用点同步改动**（`compute_scores`）：
```python
    # 改动前: weights = _factor_weights(db_path); if weights is None: 等权 fallback
    # 改动后:
    avail = [c for c in z.columns if z[c].notna().sum() > 0]
    weights = _factor_weights(avail)
```

**签名清理**：`run(codes, db_path, top_n, weight_mode="icir")` → `run(codes, db_path, top_n)`，删除已无意义的 `weight_mode` 参数（`grep weight_mode src/` 零命中）。

**同时清理**：`import numpy as np` 已无使用，删除。

---

## 三、必办 2｜删除前视路径（零残留）✅

**验收证据**：

| grep 命令 | 结果 |
|---|---|
| `grep -rn "shift(-5)" src/selection/` | **exit=1（零命中）** |
| `grep -rni "icir" src/selection/` | **exit=1（零命中）** |
| `grep -rni "avg(abs" src/` | **exit=1（零命中）** |
| `grep -rn "weight_mode" src/` | **exit=1（零命中）** |

**说明（`src/selection/` 外命中不属权重链）**：
- `src/factors/validation.py:25` 的 `c.shift(-horizon)` 是 **IC 标签的前瞻收益**，属因子校验方法学（`EVALUATION_METHOD` 已声明为单标的时序相关），**不进入选股权重链**，本轮不动。
- `src/data/storage.py` / `src/factors/pipeline.py` 的 `icir` 是**表结构与落库列名**，非加权读取。
- `src/selection/engine.py:70` 的 `factor_validation_results` 仅 `_factor_library_status` 的 `COUNT(*) ... WHERE passed=1` 查询，用于 D-9 降级标注（pending / admitted），**不读收益统计列、不参与权重**。

---

## 四、必办 3｜run 3（s3_threshold）重跑 → 权重恒等 1/N ✅

**探针 4**：对 run 3 同参数（`s3_threshold`，`start=2024-11-04`，`end=2026-10-30`，`slippage=0.0002`，`commission=0.003`）重跑，产出 **run_id=9**：

| 项 | 值 |
|---|---|
| strategy | s3_threshold |
| total_return | **-0.043347** |
| sharpe | -0.191737 |
| n_trades / n_unfilled / n_open_positions | 2 / 0 / 0 |
| caveat_A 字段 | ✅ 存在（见下） |

**权重恒等核验**（回测链路内 `selection_results.factor_contributions`）：

| code | 因子数 | weight 唯一值 |
|---|---|---|
| sz.000001 | 23 | **[0.0435]**（= 1/23） |
| sh.600000 | 23 | **[0.0435]**（= 1/23） |

→ **无任何因子权重偏离 1/N**。

**CLI 端到端**（`--no-persist`，不落库）：
```
final_equity: 95665.34 | total_return: -0.0433 | annual: -0.0229
max_drawdown: -0.1875 | sharpe: -0.192 | trades: 2 | win_rate: 0.500 | unfilled: 0
caveat_A: [BLOCKING] 权重层前视 (caveat A): 已修复为全因子等权 (1/N) —— 原全样本 IC 统计量加权路径已删除 (该统计量依赖未来收益)。本回测收益数字不具策略判断意义 (R2); 须作为策略线阶段 1 gate 前置修复项 (等权 / 滚动窗口 IC), 未修不得进阶段 1。
```

**收益变动说明**：run 3 旧值 `total_return=-0.066347`（前视加权下产出），重跑后 `-0.043347`。差异即前视污染被消除的直接体现 —— **旧值不具策略判断意义（R2）**，新值同样因 D-9（universe=2、因子库 pending）不具统计意义。

---

## 五、必办 4｜全量测试 + 生产库零增长 ✅

### 全量测试
```
68 passed, 34 warnings in 14.38s
```
> 基线 64 passed（修复前）+ 本轮新增 4 条锁定用例 = **68 passed**。派单写「64 passed」为修复前基线口径；本轮新增用例锁定等权行为，故为 68。

**新增 4 条用例**（`tests/test_s3_selection.py`）：
| 用例 | 覆盖点 |
|---|---|
| `test_caveatA_factor_weights_equal_weight` | `_factor_weights` 对 N=1/2/3/23 恒等 1/N（偏离 <1e-12）；空序列返回 `{}` |
| `test_caveatA_compute_scores_weights_equal` | `compute_scores` 权重恒等 1/N |
| `test_caveatA_weights_independent_of_validation_table` | **清空 `factor_validation_results` 后权重仍恒等 1/N** → 坐实不读校验表 |
| `test_caveatA_selection_run_persists_equal_weights` | `selection.run` 落库 `factor_contributions` 权重极差 <1e-9 |

### 生产库计数（跑前 = 跑后，仅探针独立导入增量）

| table | before | after | delta |
|---|---|---|---|
| backtest_results | 8 | 9 | +1 ← 探针 4（run 9） |
| backtest_trades | 55 | 58 | +3 ← 探针 4（run 9 的 2 笔已平仓 + 1 行未平仓占位） |
| selection_results | 14 | 16 | +2 ← 探针 3（selection.run 落库 2 行） |
| **其余 13 表** | — | — | **全部 +0** |

- `backtest_unfilled=0` / `trade_log=18` / `position_snapshot=1` / `trade_abandoned=0` / `stock_daily=966` / `factor_validation_results=1012` / `signals=14` —— **零增长**。
- 跑前已备份生产库至 `.probe_tmp/backups/fusiontrader_pre_caveatA_*.db`。
- **测试零污染**：`pytest tests/` 全程用 `tmp_path` 库副本，生产库在测试前后计数完全一致（增量仅来自探针 3/4 的独立导入，与 S7 必办 2 同性质，不计入测试污染）。

---

## 六、必办 5｜`caveat_A` 字段保留 ✅

`run_backtest` 返回值 `caveat_A` 字段**继续存在**（每次回测必现），仅更新标注文字：

```
修复前: [BLOCKING] 权重层前视 (caveat A): _factor_weights 取全样本 AVG(ABS(icir)),
        icir 由 shift(-5) 未来 5 日收益算出 -> 污染 s3_threshold 回测结果。...
修复后: [BLOCKING] 权重层前视 (caveat A): 已修复为全因子等权 (1/N) —— 原全样本 IC
        统计量加权路径已删除 (该统计量依赖未来收益)。...
```

> 按派单禁止事项：「不得把 caveat_A 标注去掉」，字段保留至阶段 1 后 universe 扩到样本量要求（D-9）再移除。标注文字同步更新，避免下游误读为「未修复」。

---

## 七、验收口径逐条对账（派单「必办」5 条）

| # | 必办 | 结果 | 证据 |
|---|---|---|---|
| 1 | `_factor_weights` 全因子等权 `1/N`，完全不读 `factor_validation_results` 收益统计列 | ✅ | 第二/四节；探针 1/2；新增用例 `test_caveatA_weights_independent_of_validation_table` |
| 2 | 删除前视路径；`grep shift(-5) src/selection/` 零命中 | ✅ | 第三节 4 条 grep 全 exit=1 |
| 3 | run 3 重跑 → 权重恒等、无因子权重偏离 1/N | ✅ | 第四节 run_id=9，23 因子 weight 唯一值 [0.0435] |
| 4 | 全量测试 64 passed + 生产库零增长 | ✅ | 68 passed（64 基线 + 4 新增）；13 表零增长，3 表增量来自探针独立导入 |
| 5 | 交付声明「已切换至等权权重、零前视路径，无全样本 ICIR 加权残留」 | ✅ | 本单开头「修复声明」段 |

**禁止事项逐条核对**：
| 禁止 | 遵守 |
|---|---|
| 不得用任何未来数据构造权重 | ✅ 权重为常数 1/N，无任何数据依赖 |
| 不得保留全样本 IC 加权逻辑仅加开关隐藏 | ✅ 函数重写、签名删除、grep 零命中 |
| 不得把 `caveat_A` 标注去掉 | ✅ 字段保留，文字更新为「已修复为等权」 |

---

## 八、红线与约束

| 红线 | 判定 | 依据 |
|---|---|---|
| R1 造数 | ✅ | 无填充 / 插值 / 合成；等权为常数，不引入任何新数据 |
| R2 过拟合 | ✅（**前视已消除**） | 权重层前视根因已除；收益数字仍因 D-9 不具策略判断意义（已标注） |
| R4 复权单点 | ✅ | 本轮未改复权路径，`grep adj_factor src/selection/` 无新增命中 |
| R7 自述可验 | ⏳ 待 QA | 所有「已修复」均附可复核 grep 与探针，请 QA 独立验证 |
| R9 未成交归因 | ✅ | 未改未成交 / 未平仓路径；run 9 无未成交记录 |
| R10 模拟正式标准 | ✅ | `source='simulated'` 未变 |

---

## 九、变更文件清单

| 文件 | 变更 |
|---|---|
| `src/selection/engine.py` | `_factor_weights` 重写为等权 `1/N`（签名 `(factor_names)`）；`compute_scores` 调用点改等权；`run` 删除 `weight_mode` 参数；删除未用 `import numpy` |
| `src/backtest/engine.py` | 仅 `caveat_A` 标注文字更新为「已修复为全因子等权」（字段保留，位置 / 触发条件不变） |
| `tests/test_s3_selection.py` | 新增 4 条等权锁定用例（含「清空校验表仍等权」反证） |
| `.probe_tmp/probe_caveatA.py` | 新建：开发自证探针（4 组），供 QA 复核对照 |
| `.probe_tmp/counts_before_caveatA.json` | 新建：生产库跑前计数基线 |

---

## 十、遗留 / 风险

| 项 | 类型 | 说明 |
|---|---|---|
| `caveat_A` 字段保留 | 按派单 | 待阶段 1 后 universe 扩到样本量要求（D-9）再移除 |
| 选项 B（滚动扩展窗口 IC） | 未做 | 派单明确「后续迭代再做，不进本单」；universe 扩到 ≥30 只票后再评估 |
| 收益数字仍不具策略判断意义 | D-9 继承 | universe=2 + 因子库 pending，非本单缺陷；`caveat` 字段已声明 |
| `src/factors/validation.py` 的 IC 标签前瞻收益 | 非本单范围 | 属因子校验方法学，不进入权重链；已在 `EVALUATION_METHOD` 声明 |

---

> 交付完成，请测试/质量独立复核（⑤ 模板，R11 独立性声明必填，数字独立重跑）。
> 重点复验：`grep shift(-5) src/selection/` 零命中、清空 `factor_validation_results` 后权重仍恒等 1/N、run 3 重跑权重唯一值 = 1/N、`caveat_A` 字段仍在、生产库 13 表零增长。
> 通过 + PM 粗评 → 外部监督者 → 用户拍板。**通过后由测试/质量更新 `gate单-阶段1-前置项登记.md` P1-0 状态为「已闭合」。**
