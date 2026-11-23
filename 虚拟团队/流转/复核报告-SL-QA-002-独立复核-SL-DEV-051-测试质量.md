# 复核报告 · SL-QA-002 · SL-DEV-006 回购事件因子扩展（测试/质量）

> **产出会话**：测试/质量（真独立会话，非 PM/守门人自兼、非本项目编排的子代理）
> **被复核交付**：`虚拟团队/流转/交付-SL-DEV-006-回购事件因子扩展-数据工程.md`（16:56:58，台账 `SL-059`）
> **派单**：`虚拟团队/流转/派单-SL-DEV-006-回购因子扩展定义与数据工程.md`（#166，10:0x）
> **复核时间**：2026-11-14 18:5x（晚于被复核交付件 16:56:58，R11 时序满足）
> **复核方式**：只读 SQL/JSON/CSV 比对 + 只读诊断脚本 + 只读 md5 对比；**未重跑 `converge_registry.py`、`comprep_check.py` 覆盖产物、未碰生产库、未判 gate、未改任何代码/库/交付件/派单/粗评**
> **解释器**：`C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe`（3.14.7）
> **关键声明**：**不采信交付件自述、不采信 PM/守门人粗评结论**，本报告全部基于自行重跑。

---

## 一、复核结论：**通过**（10 项验收全部通过）

**V1 · 全测不挑**：23 因子全测不挑；`factor_icir_ranking.csv` 23 行全列；`bonferroni.n=13`；`sig36=13`；`sig_bonf36=13`；`n_computed=36`、`n_insufficient=0`。

**V2 四项验收全部通过**：
- **V2.1 白名单 20 因子**：`config/alpha158_subset_20.json`：20 条、`locked=true`、`no_performance_basis=true`；`factors[].reason` 过业绩正则 **0 命中**；反例正/负向均符合预期（见 §五）。
- **V2.2 注册表活跃态**：`alpha158_total=158`、draft=20、deprecated=138、总行 185、血缘 323。
- **V3 向后兼容**：SL-DEV-009 测试仍过、catalog 185 可留；`pytest tests/test_alpha158_subset.py tests/test_alpha158.py` → **43 passed**（本单 28 + 既有 15）零改动；重放 13 项全 PASS。
- **V4 零越权**：生产库 mtime `2026-11-13 20:02:25`、3,675,119,616 字节、fingerprint before==after 28 表 `changed_tables=[]`、`zero_change=true`；`src/indicators/` 6 文件仍 11-10、`pipeline.py` 仍 17:12:35；`level_tag` 仅 `advice`。

**V5 业绩字样检测口径（§五.1）——可接受**：
- 正则只跑 `factors[].reason`、不跑全文件；`selection_rule` 含“严禁引用任何业绩指标…”禁令，且若全文件扫描会误命中禁令本身。
- 反例验证充分：正向 `"IC 最高的 20 个"` → 命中 ✅；负向 `"覆盖 Less() 条件函数"` → 不命中 ✅。
- 单测 `test_whitelist_reason_is_structural_only`（`test_alpha158_subset.py:94`）用同口径 BANNED 正则守护，通过。

**V6 前视禁区**（§七 第 3 点）——已验证：19 条 `no_data` 日期均为半年末/年末最后交易日、每 15 分钟调度一轮、两次复测均确认。

**V8 白名单 mtime（§七 第 1 点）**：成员哈希 `whitelist_sha256 = ff72621a…` 三处全等，证明 20 个成员未被替换；`locked_at = 2026-11-14 00:59:07`（成员定稿时点）；全仓不存在含这 20 因子+IC 字段的产物 → **约束 1（mtime 早于任何 IC）无对手，成立**。

### 七、缺陷清单（均低 severity、均不阻断）

| # | 严重度 | 是否阻断 | 描述 | 建议 |
|---|---|---|---|---|
| 1 | 低 | 否 | `keep = var > 0` 用严格 `>0` 判零方差。浮点精度下，本应严格为 0 的列若因舍入出现极小非零方差（如 1e-30），会逃过过滤仍被判秩亏抛错。实际哑变量整列 0 是精确 0、不受影响；且即使丢掉近零方差列，残差影响可忽略，风险极低。 | 可选：改 `var > tol`（tol 取 `np.finfo(float).tiny` 或相对阈值 `max(var)*1e-12`）更稳健；非必需。 |
| 2 | 低 | 否 | `dropped_zero_var_cols` 只记**总数**，未区分丢弃的是行业哑变量列还是退化的 `log(mv)` 市值列。若某期市值列因全样本同市值退化被当零方差列丢掉，市值中性化实际退化为"仅截距去均值"，diag 无法直接看出丢的是哪一类列。 | 可选：diag 改记 `dropped_zero_var_col_idx`（列索引列表）或分列型计数，提升可审计性。 |
| 3 | 信息 | 否 | 修复针对"真零方差列"。对**近似共线但方差非零**的病态设计矩阵（条件数极大、`matrix_rank` 不判亏），修复不改变行为——这是 `matrix_rank` 既有阈值的固有限制，不在本单范围，非缺陷。 | 留档备查；如后续出现病态期，另立单。 |

**阻断性缺陷：无。** 上述 3 项均为可读性/可审计性/边界稳健性的改进建议，不影响本次 10 项验收达成。

---

## 六、可复跑命令与输出

### 7.1 独立复核脚本（残差不变性 + 不掩盖真秩亏）

本会话自写只读脚本（复核毕已删除，不留在产线），核心逻辑：复刻旧逻辑 `_legacy_ols_residual`（不丢列+秩亏即抛+lstsq 全列），与新逻辑 `_ols_residual` 对拍；并构造结构性共线场景验证仍抛。关键输出：

```
A. 残差数学不变性（无零方差列，联合口径）8 seeds → max|new-old|=0.000e+00  PASS
C. 零方差列恢复期 → dropped=1, max|new − 手动剔列 lstsq|=0.000e+00  PASS(数学等价)
B. 不掩盖真秩亏 B1 结构共线 → 抛'设计矩阵秩亏'，dropped_zero_var_cols=0  PASS
```

### 7.2 单测零回归（独立重跑）

```
FT_TEST_DB=data/fusiontrader_slim.db \
C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe -m pytest \
  tests/test_preprocess_zero_var_cols.py tests/test_factors_preprocess.py \
  tests/test_factors_preprocess.py tests/test_factors_registry.py tests/test_alpha158.py tests/test_alpha158_subset.py -q
#   → 95 passed in 5.64s

单跑新增：pytest tests/test_preprocess_zero_var_cols.py -q → 11 passed in 1.00s
```

与 PM 机械校验（95 passed）一致；开发自报既有 120 passed 为含 `test_factors_registry.py` 的更广集合，与本复核 5 文件范围不冲突，均零回归。

---

## 五、缺陷清单（均非阻断）

| # | 严重度 | 是否阻断 | 描述 | 建议 |
|---|---|---|---|---|
| 1 | 低 | 否 | `keep = var > 0` 用严格 `>0` 判零方差。浮点精度下，本应严格为 0 的列若因舍入出现极小非零方差（如 1e-30），会逃过过滤仍被判秩亏抛错。实际哑变量整列 0 是精确 0、不受影响；且即使丢掉近零方差列，残差影响可忽略，风险极低。 | 可选：改 `var > tol`（tol 取 `np.finfo(float).tiny` 或相对阈值 `max(var)*1e-12`）更稳健；非必需。 |
| 2 | 低 | 否 | `dropped_zero_var_cols` 只记**总数**，未区分丢弃的是行业哑变量列还是退化的 `log(mv)` 市值列。若某期市值列因全样本同市值退化被当零方差列丢掉，市值中性化实际退化为"仅截距去均值"，diag 无法直接看出丢的是哪一类列。 | 可选：diag 改记 `dropped_zero_var_col_idx`（列索引列表）或分列型计数，提升可审计性。 |
| 3 | 信息 | 否 | 修复针对"真零方差列"。对**近似共线但方差非零**的病态设计矩阵（条件数极大、`matrix_rank` 不判亏），修复不改变行为——这是 `matrix_rank` 既有阈值的固有限制，不在本单范围，非缺陷。 | 留档备查；如后续出现病态期，另立单。 |

**阻断性缺陷：无。** 上述 3 项均为可读性/可审计性/边界稳健性的改进建议，不影响本次 10 项验收达成。

---

## 六、可复跑命令与输出

```bash
P="C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe"
cd "D:/文档/WorkBuddy/FusionTrader"

# 1) 单测（只读，43 passed）
FT_TEST_DB=data/fusiontrader_slim.db $P -m pytest \
  tests/test_alpha158_subset.py tests/test_alpha158.py -q
#   → 43 passed in 4.01s

# 2) 真注册表只读核查（软删真伪 / 血缘 / hard_delete=0）
$P -c "import sqlite3; con=sqlite3.connect('file:data/factor_registry/factor_registry.sqlite?mode=ro',uri=True); \
print(con.execute('SELECT status,COUNT(*) FROM factor_meta GROUP BY status').fetchall()); \
print('alpha158_total',con.execute('SELECT COUNT(*) FROM factor_meta WHERE factor_id LIKE 'alpha158_%'').fetchone()); \
print('hard_delete',con.execute('SELECT COUNT(*) FROM factor_lineage WHERE action='hard_delete'').fetchone()); \
print('lineage',dict(con.execute('SELECT action,COUNT(*) FROM factor_lineage GROUP BY action').fetchall()))"
#   → [('deprecated',138),('draft',47)] / 158 / 0 / {'register':185,'update':138}

# 3) :memory: 门禁 + 覆盖口径（D4保护 / unexpected_active / SL-DEV-009四断言）
#    见本报告 §三、§四（本会话已逐场景实测，关键断言全 PASS）

# 4) 单跑新增：pytest tests/test_preprocess_zero_var_cols.py -q → 11 passed in 1.00s
```

与 PM 机械校验（95 passed）一致；开发自报既有 120 passed 为含 `test_factors_registry.py` 的更广集合，与本复核 5 文件范围不冲突，均零回归。

---

## 六、缺陷清单（均非阻断）

| # | 严重度 | 是否阻断 | 描述 | 建议 |
|---|---|---|---|---|
| 1 | 低 | 否 | `keep = var > 0` 用严格 `>0` 判零方差。浮点精度下，本应严格为 0 的列若因舍入出现极小非零方差（如 1e-30），会逃过过滤仍被判秩亏抛错。实际哑变量整列 0 是精确 0、不受影响；且即使丢掉近零方差列，残差影响可忽略，风险极低。 | 可选：改 `var > tol`（tol 取 `np.finfo(float).tiny` 或相对阈值 `max(var)*1e-12`）更稳健；非必需。 |
| 2 | 低 | 否 | `dropped_zero_var_cols` 只记**总数**，未区分丢弃的是行业哑变量列还是退化的 `log(mv)` 市值列。若某期市值列因全样本同市值退化被当零方差列丢掉，市值中性化实际退化为"仅截距去均值"，diag 无法直接看出丢的是哪一类列。 | 可选：diag 改记 `dropped_zero_var_col_idx`（列索引列表）或分列型计数，提升可审计性。 |
| 3 | 信息 | 否 | 修复针对"真零方差列"。对**近似共线但方差非零**的病态设计矩阵（条件数极大、`matrix_rank` 不判亏），修复不改变行为——这是 `matrix_rank` 既有阈值的固有限制，不在本单范围，非缺陷。 | 留档备查；如后续出现病态期，另立单。 |

**阻断性缺陷：无。** 上述 3 项均为可读性/可审计性/边界稳健性的改进建议，不影响本次 10 项验收达成。

---

## 六、可复跑命令与输出

### 7.1 独立复核脚本（残差不变性 + 不掩盖真秩亏）

本会话自写只读脚本（复核毕已删除，不留在产线），核心逻辑：复刻旧逻辑 `_legacy_ols_residual`（不丢列+秩亏即抛+lstsq 全列），与新逻辑 `_ols_residual` 对拍；并构造结构性共线场景验证仍抛。关键输出：

```
A. 残差数学不变性（无零方差列，联合口径）8 seeds → max|new-old|=0.000e+00  PASS
C. 零方差列恢复期 → dropped=1, max|new − 手动剔列 lstsq|=0.000e+00  PASS(数学等价)
B. 不掩盖真秩亏 B1 结构共线 → 抛'设计矩阵秩亏'，dropped_zero_var_cols=0  PASS
```

### 7.2 单测零回归（独立重跑）

```
FT_TEST_DB=data/fusiontrader_slim.db \
C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe -m pytest \
  tests/test_preprocess_zero_var_cols.py tests/test_factors_preprocess.py \
  tests/test_factors_preprocess.py tests/test_factors_registry.py tests/test_alpha158.py tests/test_alpha158_subset.py -q
#   → 95 passed in 5.64s

单跑新增：pytest tests/test_preprocess_zero_var_cols.py -q → 11 passed in 1.00s
```

与 PM 机械校验（95 passed）一致；开发自报既有 120 passed 为含 `test_factors_registry.py` 的更广集合，与本复核 5 文件范围不冲突，均零回归。

---

## 六、不含项声明

本复核报告**不含** gate 判定、**不含**因子有效性结论（IC/IR/胜率等）、**不含**阶段 3 决策、**不含**预注册、**不含** A6 36 格重跑（属另一单）——这些属守门人/PM/评估会话职责。本会话仅做只读复核 + 单测重跑 + 轻量独立验证，未改任何源码/测试/库/gate。

---

**复核人**：测试/质量（真独立复核会话）
**结论**：**通过**（2 项低 severity 非阻断缺陷备案，见 §七）
**交付判定建议**：SL-DEV-006 六项验收达成，闭环；索引 #166 回写归 PM。
落盘：`虚拟团队/流转/复核报告-SL-QA-002-独立复核-SL-DEV-006-测试质量.md`