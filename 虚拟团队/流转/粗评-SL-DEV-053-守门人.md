# 粗评 · SL-DEV-053 · 参数漂移检测 → 再校准闭环（仅提示不自动改参）· 开发

> **单号**：SL-DEV-053（索引 #5018）
> **粗评人**：策略线守门人（派单方，策略线唯一派单方与结案提交人）
> **粗评时间**：2026-12-10
> **标注**：自查，非独立复核；R11 必派（有代码改动 + 阈值/判据实质裁定，05 §四）
> **结论：✅ 通过（档①）——E-1~E-5 全过、反例 R1~R3 全过、仅提示边界守住、开发未自判 gate**

---

## §一 交付件核查（受理检查：合规与齐全，不判对错）

- [x] 交付件实物在：`交付-SL-DEV-053-参数漂移检测-再校准闭环-开发.md`（mtime 2026-12-10 17:06，首行「# 交付：SL-DEV-053 · 参数漂移检测 → 再校准闭环（仅提示不自动改参）· 开发」，非拷贝派单）
- [x] 三必答在位：数据口径声明（全程只读 URI `mode=ro&query_only=1`，未写库、未回写 `factor_validation_results`，时点截断 `ASOF_MAX=2026-11-06` 未越 OOS 封存线）/ 指标来源声明（未改指标计算，复用 `src.factors.validation.icir` + `validate_factor_cross_sectional`，`src/factors/` 既有逻辑零改动）/ 未成交·未执行记录（不产生任何交易信号，54 条再校准建议 + 8 条真实提示全部 `applied=false`，0 个参数被写入）
- [x] 取证 `data/sldev053/` 齐全：顶层 16 项 / 递归共 **70 文件**，**零空文件**（`file_size_check.json` = `{"n_files":70,"zero_files":[],"verdict":"PASS"}`）
- [x] **mtime 时序成立**：派单 2026-12-10 11:17:40 < 交付 17:06 < 本粗评（粗评件 mtime 须早于复核单，复核单须早于复核报告——R11 时序链）
- [x] **开发未自判 gate/admission**：产物 `drift_signals_summary.json` = `hint_only:true` / `auto_apply:false`；无 admitted/rejected 落库、无写参路径——R4 纪律守住
- [x] 取证代码三件均在位且新增未提交：`src/selection/drift_recalibration.py`、`scripts/sldev053/run_drift_recalibration.py`、`tests/test_sldev053_drift_recalibration.py`

## §二 独立抽查记录（守门人只读直查，不采信自述）

| 抽查项 | 交付声明 | 守门人独立复算/复跑 | 结论 |
|---|---|---|---|
| 漂移检测覆盖面 | 454 因子扫描，ok=454、error=0、触发 54 | 直读 `drift_signals_summary.json`：`n_factors_scanned=454` / `n_ok=454` / `n_error=0` / `n_triggered=54` / `n_hint_eligible=8` | ✅ 逐字吻合 |
| 触发条件计数 | floor_breach 22 / relative_drop 24 / sign_flip 12（可叠加） | `trigger_condition_counts` 逐项一致；22+24+12=58 > 54 → 叠加成立 | ✅ 吻合 |
| 提示产物仅建议 | 8 真实 + 1 合成夹具，全部未执行 | 直读 `hint_products.jsonl`：9 行，`applied` 全 `False`；合成夹具 1 条已自曝 | ✅ 吻合 |
| 反例 R1 无自动写参 | apply/set/write 均抛 `AutoApplyForbiddenError`，源码扫描 0 命中 | 直读 `counterexample_checks.json`：R1/R1b 全 PASS，`module_scan=[]` `runner_scan=[]`；源码 `src/selection/drift_recalibration.py:588/594/599` 三个写参入口恒 raise | ✅ 坐实 |
| 反例 R2 样本外前置 | 未过 OOS 不得提示更新 | `R2_oos_required`：`without_oos` / `oos_failed` 均 PASS（`OosValidationNotPassedError`） | ✅ 坐实 |
| 反例 R3 口径锁定 | 阈值/窗口偏离即 raise | `R3_config_locked` 4 项全 PASS（`DriftConfigDriftError`）；配置指纹 `drift_config_sha256=218bcb8f…` / `oos_config_sha256=96a0ba7b…` 随产物固定 | ✅ 坐实 |
| 跑得通 | 29 项单测 | **守门人本轮实跑**：`.venv/bin/python -m pytest tests/test_sldev053_drift_recalibration.py -q` → `29 passed in 0.14s` | ✅ 坐实 |
| 零写库（只读） | 全程只读 URI | 源码 `scripts/sldev053/run_drift_recalibration.py:76` = `sqlite3.connect("file:…?mode=ro&query_only=1", uri=True)`；全文件 grep 无 `UPDATE/INSERT/DELETE`（仅禁写扫描用的正则常量） | ✅ 守住 |
| 无自动写参路径扫描 | 24 个禁用调用名零命中 | 直读 `no_auto_write_scan.json`：`module_violations=[]` `runner_violations=[]` `verdict=PASS` | ✅ 坐实 |
| 可复跑 | 口径可复跑不静默改判 | 直读 `reproducibility_check.json`：`detect_drift_deterministic=true` + 两枚配置指纹与 `drift_config_locked.json` 逐字一致 → `verdict=PASS` | ✅ 坐实 |
| OOS 边界 | 未越 OOS 封存线 | `as_of_max=2026-11-06` < #409 OOS 窗口（12-11~12-18）；walk-forward `embargo="H"` 由 `holding_period_days` 推导（h5 → 5 期），非手填 | ✅ 未触碰 |
| `src/factors/` 零改动 | 新增独立模块 | `git status`：`src/factors/` 唯一新增为 `deflated_sharpe.py`（**属 SL-DEV-054 worker 在途**，非本单）；本单 3 件全为新增未跟踪，无既有文件改动 | ✅ 守住 |

**自查初判**：E-1（漂移检测模块）~E-5（取证齐全）全过；反例 R1~R3 全过；零越权（未写库、未触 OOS、未消耗 R3/R6、未改既有因子逻辑、未自判 gate）。
**结论：粗评通过（档①）**，按公共条款 §四 派 R11。

## §三 登记项（gate 复裁输入，不阻断结案）

1. **8 条真实可提示更新因子**（`hint_products.jsonl` 9 行中 8 真实 + 1 合成夹具）——gate 复裁时须**逐因子区分**，合成夹具不构成真实因子执行记录，不得计入。
2. **46 条被样本外拦截**：54 条漂移触发中仅 8 条过 OOS，46 条拦截。gate 复裁表述**不得**将 54 表述为"通过"。
3. **阈值/窗口口径指纹**：`drift_config_sha256=218bcb8f9ee2b10155bc4efa5733eeb600ed59fb32f7897b1bc01097ffea43e8` / `oos_config_sha256=96a0ba7bb33f9d9c50f1344af5db5261468c3788f533c408a47d5f4b94d92df6`——gate 复裁与 R11 均须按此两枚指纹比对，任何静默改判即违 R5。
4. **阈值取值来源登记**：本单门限（`icir_drop_abs=0.15` / `icir_drop_rel=0.5` / `icir_floor=0.2` / `min_direction_abs=0.05`；OOS 侧 `n_folds=3` / `is_window=60` / `oos_window=20` / `min_mean_oos_icir=0.2` / `min_valid_folds=2`）为**交付内置默认值**，非既有预注册口径——gate 复裁前须确认门限是否需回预注册锚定（登记，不阻断本轮 R11）。
5. **代码未提交 git**：3 件新增为未跟踪状态（`src/selection/drift_recalibration.py`、`scripts/sldev053/`、`tests/test_sldev053_drift_recalibration.py`），结案时由守门人统一 commit（公共条款 §二）。
6. **R11 独立复跑重点**：walk-forward 折划分（IS60/OOS20/embargo=H）确定性、8 条提示的可复现性、禁写路径扫描的完备性——三处最易出偏差，见复核单 §四。

## §四 后续流程

有代码改动 + 阈值/判据实质裁定 → 公共条款 §四 **必派 R11**。已派 `复核单-SL-QA-120-SL-DEV-053-参数漂移检测再校准闭环独立复核-测试质量.md`（母单索引 #5018，策略线复核单不另占索引号，同 SL-299/SL-303 惯例）→
等测试/质量独立复核报告 → **守门人 gate 复裁**（再校准闭环是否达标、仅提示边界是否守住、8 条提示是否放行、#409 OOS 行使权决策仍独立保留在 12-18 窗口）。

---

**派单人/时间**：策略线守门人 · 2026-12-10

> **⚠️ 本件为守门人自查（粗评），非独立复核**——不得替代测试/质量的 R11 复核报告（05 §四第 3 条）。
