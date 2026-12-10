# 复核报告 · SL-QA-120 · SL-DEV-053 参数漂移检测 → 再校准闭环独立复核

【复核报告】
产出会话：测试/质量（独立会话，接续） · 2026-12-10 18:04 +0800
复核对象：SL-DEV-053（索引 #5018）交付件 + 取证 `data/sldev053/` + 代码三件 + 库内只读实测
对应复核单：复核单-SL-QA-120-SL-DEV-053-参数漂移检测再校准闭环独立复核-测试质量.md（mtime 2026-12-10 17:36:37 +0800）
本报告 mtime：写入时刻 2026-12-10 18:04 +0800（晚于复核单，满足 R11.1 时序）
独立复跑取证：`data/dsqa120/`（QA 独立目录，未覆盖开发取证）

> **独立性声明（R11）**：本报告由测试/质量会话独立产出，不采信守门人粗评（11 项自查）与开发自述；`counterexample_checks.json` / `no_auto_write_scan.json` / `reproducibility_check.json` 的自报结论仅作对照，所有结论均由 QA 自跑或自构探针得到。

---

## 三层结论

**事实（独立实测可证）**
1. **29 项单测独立复跑**：`.venv/bin/python -m pytest tests/test_sldev053_drift_recalibration.py -q` → `29 passed in 0.12s`。
2. **全量检测管线独立复跑**（全新 QA 目录，未覆盖开发取证）：`.venv/bin/python scripts/sldev053/run_drift_recalibration.py --workers 8 --out-dir data/dsqa120` → `PIPELINE_EXIT=0`，日志 `[18:01:59] 漂移扫描：ok=454 触发=54 提示合格=8 错误=0`、`提示产物 9 条（其中合成夹具 1 条）`、`无自动写参扫描：PASS`、`可复现性：PASS`、`完成 elapsed=200.3s`。
3. **QA 与开发取证逐项比对**：`SUMMARY_KEYS_MATCH=True`（454/454/0/54/8、as_of_max=2026-11-06、两枚指纹全同）；`TRIGGER_LIST_EQUAL=True`（54 个触发因子逐字一致）；`REAL_HINTS_EQUAL=True`（8 个真实提示因子逐字一致：alpha101_015/036/085、gtja191_022/032/103/115/180）；QA 目录 73 文件、零空件。
4. **两枚口径指纹独立重算**（直接由代码常量 `config_fingerprint` 计算，不读自报 JSON）：drift=`218bcb8f9ee2b10155bc4efa5733eeb600ed59fb32f7897b1bc01097ffea43e8`、oos=`96a0ba7bb33f9d9c50f1344af5db5261468c3788f533c408a47d5f4b94d92df6`，与复核单期望及 `drift_config_locked.json` 三者逐字一致（`drift_match/oos_match/evidence_json_match` 全 True）。
5. **R3 口径锁独立反例**（自构篡改输入，非读自报）：缺键 / 未知键 / 改值三类 `ensure_config_locked` 全部 raise `DriftConfigDriftError`；带篡改配置调 `detect_drift` 亦 raise（`R3_config_lock` 四项全 True）。
6. **R1 无自动写参独立反例**（自构调用）：`apply_parameter_update` / `set_parameter` / `write_parameter` 三入口全 raise `AutoApplyForbiddenError`；`emit_recalibration_hint(apply=True)` 与 `{auto_apply:True}` 也 raise；禁用调用名集合实测 **24 个**。
7. **R2 样本外前置独立反例**（自构输入）：无 oos_result / `passed=False` 均 raise `OosValidationNotPassedError`；`passed=True` 时产出提示且 `applied=false / auto_apply=false`（`R2_oos_gate` 三项全 True）。
8. **walk-forward 折划分确定性**：QA 独立构建 `make_walk_forward_folds(200, n_folds=3, is_window=60, oos_window=20, embargo=5)` → 3 折、两次调用完全一致、边界 `IS[0,60)/embargo[60,65)/OOS[65,85)`、`IS[58,118)/embargo[118,123)/OOS[123,143)`、`IS[115,175)/embargo[175,180)/OOS[180,200)`；`walk_forward_oos(holding_period_days=5)` 返回 `embargo_periods=5`（**由 H 推导、非手填**）。正 ICIR 序列 `passed=True`（3 有效折），零均值序列 `passed=False`（有效折 0 < 2）。
9. **QA 自写 AST/SQL 禁写扫描**（未调用开发的 `scan_source_for_auto_write` 作判定）：对模块与 runner 两文件按 24 禁用名 + 7 类写 SQL 字面量扫描 → `violations=[] clean=True`；模块内 `grep sqlite3/open/.write` 零命中；runner 连接串 `sqlite3.connect(f"file:{DB}?mode=ro&query_only=1", uri=True)`。PROD md5 复核前后均 `2bfe5705c132037b8e90a7044e86991a`（未写）。
10. **8 vs 1 / 8 vs 46 计数**：QA 独立读取自跑产出的 `hint_products.jsonl` 9 行 → 8 真实 + 1 合成夹具，全部 `applied=false / auto_apply=false`，`eligible_equals_real=True`；`oos_validation_results.jsonl` 54 行按嵌套 `oos_validation.passed` 复算 → `passed=True 8 / False 46`，与顶层 `hint_eligible` 逐行一致；54 中 46 被样本外拦截，**无任何路径将 54 表述为通过**。
11. **OOS 边界**：`ASOF_MAX=ricp.ASOF_MAX` → 2026-11-06 < #409 OOS 窗口 12-11~12-18；本复核未触碰一次性判定权。
12. **源码快照一致**：`data/sldev053/source_snapshot/` 中 `drift_recalibration.py`、`run_drift_recalibration.py` 与当前源码 sha256 逐字一致（MATCH True）。

**推断（基于事实的分析，非实测结论）**
1. 工作区 `src/factors/deflated_sharpe.py` 为未跟踪文件（属 SL-DEV-054 worker 在途），非本单三件之一；本单三件均为新增未跟踪、无既有文件改动，`src/factors/` 既有逻辑零改动。
2. 禁写扫描规则集为 24 个调用名 + 7 类 SQL 字面量，理论上未穷尽 `CREATE INDEX` / `VACUUM` 等全部 DDL 形态；但本单两文件实测无任何 sqlite3 写调用、ANY AST 违规零命中，**实际不存在绕过扫描的写法**。该完备性观察供 gate 参考，不判 FAIL。
3. 阈值取值（`icir_drop_abs=0.15` / `icir_drop_rel=0.5` / `icir_floor=0.2` / `min_direction_abs=0.05`；OOS 侧 n_folds=3 / is_window=60 / oos_window=20 / min_mean_oos_icir=0.2 / min_valid_folds=2）为交付内置默认值、非既有预注册口径——按复核单 §三-5 属**登记项，不阻断**，单列供守门人 gate 复裁。

**未知（未实测/不在本单范围）**
1. #409 OOS 一次性行使权（窗口 12-11~12-18）属守门人，本复核不触碰、不预判。
2. 本复核不判 gate / admission、不判因子准入；8 条真实提示是否放行归守门人 gate 复裁 + 人工审批。
3. h20 口径未覆盖（本单仅 h5 454 因子）；提示中的「建议参数」为 ICIR 建议值而非最终权重，权重映射归既有链路——均属交付遗留，非本单缺陷。

---

## 一、判据逐条（E1~E5 + 反例 R1~R3）

| 判据 | 结论 | 关键独立实证 |
|---|---|---|
| E1 漂移检测模块 | PASS | 独立全量复跑 ok=454/触发 54/错误 0；触发列表与开发取证逐字一致；R1~R3 夹具通过 |
| E2 再校准触发器 | PASS | 54 条 `recalibration_suggestions.jsonl`；QA 自跑生成同量、因子列表一致 |
| E3 样本外验证接线 | PASS | 3 折 walk-forward IS60/OOS20/embargo=H(5 由 H 推导)；54 中 8 过、46 拦截；无 OOS 即提示被 raise |
| E4 仅提示不自动改参 | PASS | 三写参入口 + apply/auto_apply 全 raise；QA 自写 AST/SQL 扫描零违规；9 行提示 applied/auto_apply 全 false |
| E5 取证齐全 | PASS | 开发 70 文件零空；QA 独立 73 文件零空；源码快照 hash 一致 |
| R1 直接写参 | PASS（拒） | 自构三入口调用全抛 `AutoApplyForbiddenError` |
| R2 未过 OOS 即提示 | PASS（拒） | 自构缺 oos / passed=False 全抛 `OosValidationNotPassedError` |
| R3 阈值/窗口静默改判 | PASS（拒） | 自构缺键/未知键/改值/带篡改配置全抛 `DriftConfigDriftError` |

**功能缺陷**：无阻断级缺陷。

---

## 二、红线与约束（独立复核）

**复核单 ①~⑤ 重点核**
- ① R4 仅提示不自动改参：通过（三入口恒 raise + 24 禁用名 + QA 自写 AST/SQL 零命中，模块无 sqlite3）。
- ② R2 样本外前置不可绕过：通过（自构反例 raise；真实 46/54 被拦截）。
- ③ R5 口径不漂移：通过（两枚指纹三重一致；篡改即 raise；源码快照 hash 一致）。
- ④ 零写库 + OOS 边界：通过（readonly URI；PROD md5 未变；ASOF_MAX=2026-11-06 < OOS 窗口）。
- ⑤ 反例 R1~R3 独立重跑：通过（全部自构重跑，未读自报结论当结论）。

**红线逐条（R1–R12 + R11.1）**：R1 通过（无造数，合成夹具单列）/ R2 通过（OOS 前置守住）/ R3 通过（N/A，本单未消耗 OOS 与迭代轮次）/ R4 通过（仅提示不自动改参，语义死线守住）/ R5 通过（口径指纹锁定、无第三套复权/口径）/ R6 通过（N/A）/ R7 通过（取证齐全、可复跑）/ R8 通过（N/A）/ R9 通过（N/A）/ R10 通过（N/A）/ R11 通过（本报告独立产出，mtime 18:04 > 复核单 17:36:37）/ R11.1 通过（首屏三要素齐 + 时序成立）/ R12 通过（策略线 SL 前缀正确，无 DS 污染）。**红线触碰：0 条。**
**约束逐条 C1–C8**：全部符合（未改指标/因子既有逻辑、未引入规范外依赖、未写库）。**约束违反：0 条。**

**数据抽查**：QA 独立复跑全量 454 因子 + 54 OOS 行 + 9 提示行 + 两枚指纹 + 源码快照（6+ 项），未发现造数/填充/静默改判。
**指标抽查**：ICIR 复用 `src.factors.validation.icir` 既有口径，`src/factors/` 既有逻辑零改动（新增未跟踪 deflated_sharpe.py 属 SL-DEV-054，非本单）。
**口径校验抽查**：QA 自跑与开发取证的 454/54/8、触发列表、8 真实提示列表、两枚指纹逐项一致，口径零漂移。

**产品视角评审**：是否符合产品定义：是（漂移→再校准→样本外→仅提示闭环按派单 E-1~E-5 实现）；业界最佳实现对照：【适配】walk-forward + embargo=H 防前视泄漏、只读 URI、语义死线异常类；易用性/可用性：达标（明确区分 8 真实提示与 1 合成夹具、46 拦截不误述为通过）。

---

## 结论

**PASS（放行，供守门人 gate 复裁）** —— E1~E5 全过、反例 R1~R3 全拒、红线 0 触碰、约束 0 违反；QA 全量独立复跑与开发取证逐项一致，两枚口径指纹三重吻合，8 真实提示与 1 合成夹具区分清晰，46 条 OOS 拦截如实。

**登记项（不阻断，供 gate 复裁）**
1. 阈值取值与 OOS 侧门限为交付内置默认值，非既有预注册口径——须确认是否回预注册锚定。
2. 禁写扫描规则集理论上未穷尽全部 DDL 形态，但本单两文件实际零写调用、零 AST 违规。
3. `src/factors/deflated_sharpe.py` 未跟踪属 SL-DEV-054 在途，非本单改动。
4. 3 件代码未提交 git，由守门人结案时统一 commit。

本复核**不判 gate / admission**、**不触 #409 OOS 一次性判定权**、不改索引/台账/复核单；仅出本报告与 QA DONE 回执。

---

## 附录：命令与输出（独立实测原文摘录）

```
$ .venv/bin/python -m pytest tests/test_sldev053_drift_recalibration.py -q
.............................  [100%]
29 passed in 0.12s

$ .venv/bin/python scripts/sldev053/run_drift_recalibration.py --workers 8 --out-dir data/dsqa120
PIPELINE_EXIT=0
[18:01:59] 漂移扫描：ok=454 触发=54 提示合格=8 错误=0
[18:01:59] 提示产物 9 条（其中合成夹具 1 条）
[18:02:00] 无自动写参扫描：PASS
[18:02:00] 可复现性：PASS
[18:02:00] 完成 elapsed=200.3s 取证目录=data/dsqa120

$ .venv/bin/python data/dsqa120/qa_probe.py   # QA 自写探针，不读自报结论
fingerprints: drift_match=true oos_match=true evidence_json_match=true
R3_config_lock: missing/unknown/changed/detect_drift_tampered raises 全 true
R1_no_write: 三入口 + apply + auto_apply 全 true; forbidden_name_count=24
R2_oos_gate: missing/failed raises true; passed_emits_hint_only true
folds: n_folds=3 deterministic=true embargo [60,65)/[118,123)/[175,180)
oos_probe: embargo_periods_h5=5 positive_passed=true zero_passed=false
own_ast_scan: violations=[] clean=true
counts: hint_rows=9 real=8 synthetic=1 all_applied_false=true eligible_equals_real=true
        n_scanned=454 n_ok=454 n_error=0 n_triggered=54 n_hint_eligible=8 blocked_by_oos=46 as_of_max=2026-11-06
readonly_uri=true

$ QA vs 开发取证比对
SUMMARY_KEYS_MATCH True  TRIGGER_LIST_EQUAL True  REAL_HINTS_EQUAL True N=8
QA_FILES 73 QA_ZERO 0
oos nested passed True=8 False=46  hint_eligible True=8 False=46  all_passed_match_eligible True
source_snapshot drift/run sha256 MATCH True
$ md5sum data/fusiontrader.db → 2bfe5705c132037b8e90a7044e86991a（复核前后未变）
```

**QA 改动文件清单**：新增本报告；`orchestrator/v1/sessions/qa/DONE_SL-DEV-053.md`；台账 SL-QA-120 回合；`data/dsqa120/`（独立取证 + qa_probe.py）。未改代码/交付件/复核单/索引/流水；未判 gate；未 commit/push。
