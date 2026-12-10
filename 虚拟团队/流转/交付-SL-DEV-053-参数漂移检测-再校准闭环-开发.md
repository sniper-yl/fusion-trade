# 交付：SL-DEV-053 · 参数漂移检测 → 再校准闭环（仅提示不自动改参）· 开发

> **产出会话**：开发（真独立执行会话，非 PM/守门人/架构/数据工程/测试自兼、非编排子代理）
> **派单**：`虚拟团队/流转/派单-SL-DEV-053-参数漂移检测-再校准闭环-开发.md`（守门人派发，索引 #5018，台账 SL-305/306）
> **执行**：2026-12-10 · 开发会话
> **状态**：**E-1~E-5 全过、反例 R1~R3 全过、取证齐全、零越权**（自检；gate/admission/R11 归守门人，本单不判）
> **首屏结论**：在已有《`scripts/dsde159/rolling_icir_pipeline.py` 滚动 ICIR 重算》之上，交付「漂移检测 → 触发再校准 → 样本外验证 → 仅提示更新」闭环；真实全 `factor_cube` 454 因子扫出 **54 个漂移信号**、**8 个过样本外可提示**；代码层无自动写参路径，**0 个参数被自动改写**。

---

## 一、交付对照（派单 §三-A / §三-B）

| 门槛 | 结论 | 实现 / 证据 |
|---|---|---|
| **E-1 漂移检测模块** | ✅ | `src/selection/drift_recalibration.py::detect_drift`：锁定「基线窗口 60 + 近期窗口 20、最小样本 30/10、绝对降幅 0.15、相对降幅 50%、ICIR 地板 0.2、符号翻转」；输出因子/参数维度漂移信号（含阈值、窗口、触发条件、样本数、口径 sha256）。真实 454 因子扫描：54 触发（floor_breach 22 / sign_flip 12 / relative_drop 24），其余 400 为 no_drift 或 insufficient_data（宁缺不造）。 |
| **E-2 再校准触发器** | ✅ | `trigger_recalibration`：仅 `signal.triggered=True` 才调用重跑器；真实重跑器调用验证引擎 `src.factors.validation.validate_factor_cross_sectional` 对受影响因子重算 IC/ICIR/t/G1~G7，产出 54 条再校准建议（`data/sldev053/recalibration_suggestions.jsonl`）。 |
| **E-3 样本外验证接线** | ✅ | `walk_forward_oos`：3 折 walk-forward（IS 60 / OOS 20 / embargo=H=5 交易日），OOS 通过需同时满足「有效折≥2、平均 OOS IC>0、平均 OOS ICIR≥0.2、OOS IC>0 折占比≥0.5、OOS ICIR>0 折占比≥0.5」；未过 → `hint_eligible=False` 且建议动作 `SUGGESTION_WITHHELD_OOS_NOT_PASSED`，提示入口直接 raise。真实 54 触发中 **46 个未过样本外被拦截、8 个通过**。 |
| **E-4 仅提示不自动改参** | ✅ | `emit_recalibration_hint` 只产提示（`applied=False / auto_apply=False / hint_only=True / requires_human_approval=True`）；`apply_parameter_update` / `set_parameter` / `write_parameter` 恒 raise `AutoApplyForbiddenError`；模块无 `sqlite3`、无写 SQL、无文件写；AST+SQL 扫描 `data/sldev053/no_auto_write_scan.json` = PASS。 |
| **E-5 取证齐全** | ✅ | `data/sldev053/` **70 个文件全部非零（2.9MB）**：漂移信号、触发记录、再校准建议、OOS 结论、提示产物、检测脚本源码快照、复跑命令、运行日志；`file_size_check.json` verdict=PASS。 |
| **R1 直接写参（自动改参）** | ✅ 拒绝 | `apply_parameter_update` 等入口抛错；`emit_recalibration_hint(apply=True/auto_apply=True)` 抛错；源码扫描无写参/写库路径。 |
| **R2 未过样本外即提示更新** | ✅ 拒绝 | 无 OOS 结果或 OOS `passed=False` → `emit_recalibration_hint` 抛 `OosValidationNotPassedError`；真实链路 46 个未过因子不产提示。 |
| **R3 阈值/窗口静默改判** | ✅ 拒绝 | `ensure_config_locked` 对缺键/未知键/任一值偏离均 raise `DriftConfigDriftError`；口径指纹 drift=`218bcb8f…43e8`、OOS=`96a0ba7b…2df6`。 |

反例自检汇总：`data/sldev053/counterexample_checks.json` → `all_counterexamples_verdict = PASS`。

---

## 二、口径与安全边界（R4 / R5）

| 项 | 锁定值 | 说明 |
|---|---|---|
| 因子范围 | `factor_cube` 全部 454 因子（`data/sl-dev029/factor_cube.dat`，只读 memmap） | 不增删、不造因子 |
| 持有期 | **统一 h5**（`fwd5_cache.npz`，SL-DEV-029） | 不混合 h20 双口径（SL-AR-009） |
| 滚动 ICIR | 复用 `dsde159.precompute_ic` + `rolling_for_D`（`T+H≤D`，无前视） | 不复制、不改 ICIR 口径 |
| 决策日 | `universe_snapshot(rule_version=cs_mv_30e_200e_hs_v1)` 调仓日（204 个） | 只读 |
| 时点上限 | `ASOF_MAX = 2026-11-06`（dsde159 OOS 封存线） | 不越过封存线，不触 OOS 一次性判定权 |
| 再校准引擎 | `src.factors.validation.validate_factor_cross_sectional`（既有，不改） | 仅取引擎输出做建议，不判 admission |
| 样本外 | walk-forward 3 折，embargo=H | 只决定「是否可提示更新」，不是 gate |
| 写参 | **无** | 提示仅供人工审批；本单 0 参数写入 |

**OOS 边界声明**：本单只做「再校准结果 → 是否允许提示更新」的本地 walk-forward 资格校验，**未消耗、未提前使用、未改写任何 OOS 一次性判定权（#409 / 2026-12-18 窗口）**；数据截止 2026-11-06 封存线。

---

## 三、真实数据实测结果（可复跑）

命令（只读 DB；产物只写 `data/sldev053/`）：

```bash
cd /home/super/workbuddy/fusion-trade
.venv/bin/python scripts/sldev053/run_drift_recalibration.py --workers 8
.venv/bin/python -m pytest tests/test_sldev053_drift_recalibration.py -q   # 29 passed
```

扫描结果（`data/sldev053/drift_signals_summary.json`）：

| 指标 | 值 |
|---|---|
| 扫描因子 | 454（h5） |
| 正常完成 / 错误 | 454 / 0 |
| 漂移触发 | **54**（icir_floor_breach 22、icir_drop_relative 24、sign_flip 12，可叠加） |
| 过样本外可提示 | **8** |
| 未过样本外被拦截 | 46 |
| 参数自动写入 | **0** |

过样本外、允许提示的真实因子（`hint_products.jsonl`，8 条 + 1 条合成夹具）：

| 因子 | 建议动作 | 平均 OOS ICIR | 平均 OOS IC | 有效折 |
|---|---|---|---|---|
| alpha101_015 | SUGGEST_REDUCE_OR_REMOVE_WEIGHT | 0.2574 | 0.0132 | 3/3 |
| alpha101_036 | SUGGEST_REDUCE_OR_REMOVE_WEIGHT | 0.2136 | 0.0088 | 3/3 |
| alpha101_085 | SUGGEST_REDUCE_OR_REMOVE_WEIGHT | 0.2260 | 0.0150 | 3/3 |
| gtja191_022 | SUGGEST_REDUCE_OR_REMOVE_WEIGHT | 0.3244 | 0.0756 | 3/3 |
| gtja191_032 | SUGGEST_REDUCE_OR_REMOVE_WEIGHT | 0.2574 | 0.0132 | 3/3 |
| gtja191_103 | SUGGEST_REDUCE_OR_REMOVE_WEIGHT | 0.2860 | 0.0268 | 3/3 |
| gtja191_115 | SUGGEST_REDUCE_OR_REMOVE_WEIGHT | 0.2218 | 0.0139 | 3/3 |
| gtja191_180 | SUGGEST_REDUCE_OR_REMOVE_WEIGHT | 0.2130 | 0.0121 | 3/3 |

> **诚实边界**：以上仅为「漂移 → 再校准 → 样本外通过 → 参数变更提示」的流程产物，**不构成 gate1 准入、不构成因子转正/剔除结论，也不代表应直接改参**；是否采纳归守门人 gate + 人工审批。dsde159 原有 3 个已绑定因子（alpha101_040@h20、gtja191_144@h20、gtja191_171@h5）在 h5 口径下均 `no_drift`，已如实记录、未强行制造触发。

---

## 四、反例与闭环夹具（R1~R3）

`data/sldev053/counterexample_checks.json`：

| 反例/夹具 | 输入 | 结果 |
|---|---|---|
| R1 自动写参 | 调 `apply_parameter_update` / `set_parameter` / `write_parameter` | 三者均抛 `AutoApplyForbiddenError`；源码 AST+SQL 扫描 0 命中 |
| R1b 提示入口强写 | `emit_recalibration_hint(apply=True)` | 抛 `AutoApplyForbiddenError` |
| R2 无样本外提示 | 无 `oos_validation` / `passed=False` | 抛 `OosValidationNotPassedError` |
| R3 改阈值窗口 | 改 `icir_drop_abs` / 窗口 / 增未知键 / 带篡改配置调 `detect_drift` | 均抛 `DriftConfigDriftError` |
| E-1 夹具 | 合成上升/下降 ICIR 序列 | 上升不触发、下降触发（绝对+相对+地板） |
| E-3 夹具 | 合成正 IC / 零均值 IC 的 per-period IC | 正 IC 过、零均值拒（附拒绝原因） |
| E-2/E-3/E-4 闭环夹具 | 合成漂移序列 → 重跑 → OOS 过 → 提示 | 触发=1、提示合格=1、`applied=False`、`auto_apply=False` |

> 合成夹具明确标注 `synthetic_fixture=true`，仅用于证明闭环分支与边界，**不作为真实因子结论**。

---

## 五、改动文件清单（未提交，供结案人统一提交）

**新增代码/测试（进 git）**：
- `src/selection/drift_recalibration.py`（新增独立模块；不改 `src/factors/` 既有逻辑）
- `scripts/sldev053/run_drift_recalibration.py`（可复跑检测脚本）
- `tests/test_sldev053_drift_recalibration.py`（29 项单测，R1~R3 + E-1~E-4）

**新增取证（`data/` 不入 git）**：
- `data/sldev053/`（70 文件、2.9MB、逐文件非零）：`drift_config_locked.json`、`drift_signals.jsonl`、`drift_signals_summary.json`、`trigger_records.jsonl`、`recalibration_suggestions.jsonl`、`oos_validation_results.jsonl`、`hint_products.jsonl`、`hint_products_preview.md`、`drift_series/*.json`（54 个触发因子）、`counterexample_checks.json`、`no_auto_write_scan.json`、`reproducibility_check.json`、`run_log.txt`、`source_snapshot/`、`file_size_check.json`

**未改动**：`src/factors/`、`src/selection/` 既有文件、`config/`、PROD 库、台账/索引/角色文件/其他任务单。

---

## 六、怎么验收（可复跑）

1. `git status --short` 确认新增 3 个代码/测试文件，`data/sldev053/` 被 `.gitignore /data/` 忽略（`git check-ignore` 已验证）。
2. 跑单测：`.venv/bin/python -m pytest tests/test_sldev053_drift_recalibration.py -q` → 期望 **29 passed**。
3. 复跑取证：`.venv/bin/python scripts/sldev053/run_drift_recalibration.py --workers 8` → 期望 `ok=454 触发=54 提示合格=8 错误=0`、`file_size_check= PASS`、退出码 0。
4. 抽检：
   - `data/sldev053/drift_signals_summary.json`：54 触发、口径指纹；
   - `data/sldev053/no_auto_write_scan.json`：verdict=PASS；
   - `data/sldev053/hint_products.jsonl`：9 条提示，全部 `applied=false/auto_apply=false`；
   - `data/sldev053/counterexample_checks.json`：R1~R3 PASS。
5. `find data/sldev053 -type f -size 0` → 期望无输出。

---

## 七、三必答声明

**数据口径声明**：本轮**未动任何数据清洗/填充逻辑，未写库**。全部数据访问为只读 URI（`file:data/fusiontrader.db?mode=ro&query_only=1`）；仅读 `factor_cube.dat`（SL-DEV-029 只读 memmap）、`fwd5_cache.npz`、`trade_calendar`、`universe_snapshot`（`cs_mv_30e_200e_hs_v1`）。再校准引擎只调既有 `validate_factor_cross_sectional` 重算，不回写 `factor_validation_results`；时点截断 `ASOF_MAX=2026-11-06`，未越过 OOS 封存线。

**指标来源声明**：本轮**未改指标计算，未新增/复制指标口径**。滚动 ICIR 直接复用 `src.factors.validation.icir` / `cross_sectional_ic_one_period` 与 `scripts/dsde159/rolling_icir_pipeline.py`；再校准复用 `src.factors.validation.validate_factor_cross_sectional`；`src/factors/` 既有因子逻辑零改动。盘后与实时的指标双管线问题不在本单范围（本单仅盘后滚动统计，不涉及实时）。

**未成交/未执行记录**：本单**不产生任何交易信号、不执行任何成交**，因此无「信号触发但未成交」记录。参数维度：54 条再校准建议 + 8 条真实提示均**未执行、未自动改参**（`applied=false`），0 个参数被写入；需人工审批后由人工流程落地。合成夹具 1 条不构成真实因子执行记录。

---

## 八、边界、遗留与交接

- **零越权**：未判 gate/admission、未判因子准入、未触 OOS 一次性判定权、未改 `src/factors/`、未碰 PROD 写库、未写 `复核报告-*.md`、未自行 commit/push。
- **遗留（非本单缺陷）**：漂移扫描覆盖 `factor_cube` 现有 454 因子（h5），h20 口径未混入，后续若要覆盖 h20 需另立单并锁第二口径；提示中的「建议参数」为 ICIR 建议值，**不是最终权重**，权重映射仍归既有 `weight_adaptive` 人工/引擎链路。
- **交接**：请守门人受理 → 粗评 → 派 R11 独立复核（有代码改动，R11 必派）→ gate 复裁「再校准闭环是否达标、仅提示边界是否守住」。
- **交付结论（自检，不判 gate）**：档① 条件满足（E-1~E-5 全过 + R1~R3 全过 + 取证齐 + 零越权），**待独立复核与守门人 gate 复裁**。
