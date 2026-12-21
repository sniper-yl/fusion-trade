# 粗评 · SL-AR-031 · OOS 正式行使变体（OFFICIAL 模式）准备 · 守门人

> **单号**：SL-AR-031　**索引**：#5021　**台账**：SL-315（首次粗评）/ SL-316（第一次补完亲核 FAIL）/ SL-317（第二次补完亲核 PASS）
> **派发角色**：守门人　**承接角色**：架构
> **粗评性质**：派单方自验（**非独立复核**；R11 仍须派 SL-QA-123 由测试/质量产出）
> **粗评时间**：2026-12-18
> **依据**：派单 §三 E-1~E-7、§四 结论分档

---

## 一、受理检查（流程合规 / 交付件齐全 / 三必答）

| 项 | 结果 | 证据 |
|---|---|---|
| 交付件落盘 | ✅ | `交付-SL-AR-031-OOS正式行使变体OFFICIAL模式准备-架构.md` 11565B / 10:57 |
| 三必答在位 | ✅ | ①我改了什么 / ②证据在哪 / ③风险与边界 齐全 |
| 台账 AR-081 | ✅ | `## 回合 AR-081` 已落（交付级） |
| 取证齐全 | ✅ | `data/slar031/` prove_1~7 + `review/` |
| 首行格式 | ⚠️ | 实为 `# 交付 · SL-AR-031`，派单 §六要求 `# 交付：SL-AR-031` |
| DONE 回执 | ❌ | `orchestrator/v1/sessions/ar/DONE_SL-AR-031.md` 缺失；骨架 `last_check=False`、state=`check` |
| §六 定性 | ⚠️ | 架构自己另起上下文（sess_b78d7ac2）的"复核补强"——**不是 R11**，不能替代测试/质量独立复核 |

## 二、粗评 E 项（亲跑证据，不采信自述）

| E 项 | 要求 | 守门人亲跑 | 结论 |
|---|---|---|---|
| E-1 | fail-closed | `--official` rc=6；`--official --exercise-date 2026-12-18` rc=6；`2026-12-17` rc=6；`2026/12/18` rc=6 | ✅ |
| E-2 | run_nature=OFFICIAL + 行使声明 + **日期** | run_nature ✅；行使声明 ✅；**日期 ❌（B-1）** | ❌ 未全过 |
| E-3 | 锁死判据零改动 | `--print-config-sha` = `4e6e6c93…95a7`（==锁死常量） | ✅ |
| E-4 | TRIAL 不覆盖 | 无 OFFICIAL 产物落盘；TRIAL 锚点 sha `869f402a…` 未变 | ✅ |
| E-5 | 不消耗/不写库/不判 | STANDBY 不读库、不写产物、R3 未消耗 | ✅ |
| E-6 | 期集/未熟期沿用 | 期集锁死 `{10-30,11-13,11-20}`；窗口地板 2026-12-18 硬闸 | ✅ |
| E-7 | diff 边界 | 仅改 `data/sl-ar006/run_sl_ar006_oos_full_r.py` + `data/slar031/` 取证 | ✅ |

## 三、结论：FAIL（打回）

- **核心目标已达成**：fail-closed 入口真实、不消耗 R3、不覆盖 TRIAL、判据零改动、OFFICIAL 入口就绪。
- **唯一实质缺口**：E-2 日期子项未满足（偏差 B-1，交付件 §6.4 自认）——`exercise_date` 仅作闸门参数，未注入 scorecard/manifest。
- 按派单 §四：PASS_WITH_CAVEAT 要求"登记项**不得影响后续行使**"；B-1 影响真行使产物（缺行使日期字段）→ **不符合，判 FAIL**。

## 四、打回要求（最小修正，补完重走受理→粗评→R11）

1. **B-1 修正**：`exercise_date` 注入 scorecard/manifest（`run()` 增参 `exercise_date` 并在 OFFICIAL 分支写入；或 `OFFICIAL_EXERCISE_CLAIM` 加 `exercise_date` 占位、真行使前注入实际值）。
2. **补 DONE 回执**：落 `orchestrator/v1/sessions/ar/DONE_SL-AR-031.md`（front-matter 含 `task_id` / `role: ar`），使骨架 check 可推进。
3. **首行格式**：`# 交付 · SL-AR-031` → `# 交付：SL-AR-031`。
4. **§六 定性澄清**：§六 是架构自查/补强，**不是 R11**；R11 仍须派 SL-QA-123。

## 五、边界

- 本粗评为派单方自验，**非独立复核**；不判 gate、不派 R11、不改脚本、不写复核报告。
- #409 状态仍暂缓；R3 判定权未消耗；样本外使用计数仍 0。

---

**粗评人/时间**：守门人 · 2026-12-18 · SL-315

---

## 六、第一次补完复核（2026-12-18 · 台账 SL-316 · 仍 FAIL）

> 架构报「四项全部补完」。守门人亲核（不采信自述）后：**仅 B-1 与 §六澄清 两项落地；DONE 回执与首行格式 两项仍未补**。

| 项 | 亲核证据 | 结果 |
|---|---|---|
| ① B-1 exercise_date 注入 | `build_exercise_claim()` 接线；`OFFICIAL_EXERCISE_CLAIM["exercise_date"]=None` 占位；`run()`/scorecard/manifest 注入 `official_exercise_claim` | ✅ 已补 |
| ② DONE 回执 | `orchestrator/v1/sessions/ar/DONE_SL-AR-031.md` **不存在** | ❌ 未补 |
| ③ 交付件首行 | 首行字节 = `# 交付 · SL-AR-031 · ...`（中间点 `·`，非 `# 交付：`） | ❌ 未补 |
| ④ §六 非 R11 澄清 | 已追加 6.0 澄清（非第二路并发、非 R11） | ✅ 已补 |

**结论：FAIL（继续打回）**。待补两项 → 重走受理→粗评→R11（SL-QA-123）。

---

## 七、第二次补完亲核（2026-12-18 · 台账 SL-317 · PASS → 转待复核）

> 架构报「两项补完」。守门人亲核（**独立复跑，不采信自述**）：

| 项 | 亲核证据 | 结果 |
|---|---|---|
| ① DONE 回执 | `orchestrator/v1/sessions/ar/DONE_SL-AR-031.md` 已落盘（front-matter `task_id/stage/role: ar`） | ✅ |
| ② 交付件首行 | 首行字节实测 = `# 交付：`（全角冒号 U+FF1A，单号紧跟 `# 交付：`） | ✅ |
| ③ B-1 复验 | `build_exercise_claim()` 接线 + `run()`/scorecard/manifest 注入 `official_exercise_claim` | ✅ 维持 |
| ④ config-sha 复验 | `--print-config-sha` = `4e6e6c93…95a7`（锁死常量一字未动） | ✅ |
| ⑤ fail-closed 复验（正确测 RC） | `--official` rc=6 / 缺confirm rc=6 / `--exercise-date 2026-12-17` rc=6 / `2026/12/18` rc=6 | ✅ |
| ⑥ TRIAL 完好复验 | `--verify-manifest` rc=0；TRIAL 锚点 sha `869f402a…` 未变 | ✅ |

**结论：PASS**。四项打回要求（B-1 / DONE / 首行 / §六澄清）全部补齐，E-1~E-7 全过。**转待复核**，派 R11 独立复核（预取 **SL-QA-123**）。

*守门人 · 2026-12-18 · SL-317*


---

## 八、第三次补完亲核（SL-325 · PASS → 转待复核）

> **单号**：SL-AR-031　**索引**：#5021　**台账**：SL-325
> **打回来源**：R11 SL-QA-123 FAIL（B-1 阻断 + D-1/D-2 登记）→ gate 复裁 SL-320 FAIL 退回 → 架构 AR-081 补记补完 → 本回合伙亲核

### 亲核表（守门人亲跑，不采信自述）

| # | 项 | 亲跑证据 | 结果 |
|---|---|---|---|
| 1 | 交付件落盘 | 交付-SL-AR-031-…-架构.md 15584B / 15:09 | ✅ |
| 2 | 三必答在位 | §一①②③ 齐全 | ✅ |
| 3 | 台账回合 | AR-081 补记已落（三项补完逐条） | ✅ |
| 4 | **B-1 build_h20 OFFICIAL 真实现** | `:430-530`：逐期按 `targets[reb]["h20"]["status"]=="mature"` 判定；复用 `cross_section_h5`（horizon=20）+ BH-FDR(0.05) + 六门聚合（ic_mean/rankic_mean/icir/t_value/ic_win_ratio）；因子 dispatch `alpha101_*`→ALPHA101_FUNCS、`gtja191_*`→GTJA_FUNCS；调用点 `run():603` 传 run_nature | ✅ |
| 5 | TRIAL 零桩逐字保留 | TRIAL 分支字段与冻结锚点一致（valid_periods=0/skipped/fwd20_not_mature/TRIAL_ONLY） | ✅ |
| 6 | 锁死判据零改动 | `--print-config-sha` = `4e6e6c93…` 未变；LOCKED_CONFIG h20 因子 alpha101_040/gtja191_144 原样 | ✅ |
| 7 | TRIAL 锚点未覆盖 | scorecard sha `869f402a…` 未变；`--verify-manifest` rc=0「1 个产物 sha256 全一致」 | ✅ |
| 8 | fail-closed 四态 | `--official` 裸跑 rc=6；早日期 rc=6；坏格式 rc=6；缺 confirm rc=6 | ✅ |
| 9 | OFFICIAL+confirm 数据链自检 | rc=6 拒绝行使：「h20 P3(2026-11-20) status=skipped…数据链未齐，拒绝行使、R3 未消耗、不写产物」——build_h20 真实现在位且闸门生效 | ✅ |
| 10 | diff 边界 | vs .orig 基线 +224/−17（净+207），627+207=834 行；删除仅 TRIAL 字面量参数化 | ✅ |
| 11 | D-1 数字修正 | 交付件 :13/:87/:116/:148 按真值补正（834 行/sha 3807664b） | ✅ |
| 12 | D-2 DONE 回执 | `tasks/rejected/DONE_SL-AR-031.md` 已落（内容完整）；⚠️ stage/role 字段写 ar/architect（规范应为 dev/ar），且 `sessions/ar/` 未落副本——**登记不阻断** | ⚠️ |
| 13 | 首行格式 | `# 交付：SL-AR-031` | ✅ |

**结论：PASS**。三项打回全部补齐（B-1 真实现 + D-1 补正 + D-2 回执落盘），E-1~E-7 维持全过，config-sha/TRIAL 锚点零漂移。**转待复核**，派 R11 复测（**SL-QA-124**，复核单不占索引号，只记台账+流水）。

*守门人（本会话） · 2026-12-18 · SL-325 · 粗评亲核*

---

## 九、第四次补完亲核（SL-327 · PASS → 转待复核 · R11 第三轮）

> **单号**：SL-AR-031　**索引**：#5021　**台账**：SL-327
> **打回来源**：R11 SL-QA-124 FAIL（六门聚合引用锁死区不存在键 :503/509/511）→ 架构 AR-081（续）补完 → 本回合亲核

### 亲核表（守门人亲跑，不采信自述）

| # | 项 | 亲跑证据 | 结果 |
|---|---|---|---|
| 1 | 脚本现状 | 834 行 / sha `7219cba8…` / mtime 16:06:33（QA 报告 15:59 后） | ✅ |
| 2 | **新阻断项已修** | 全文件 grep `G3_ic_win_ratio_min`/`G1_abs_rankic_min`/`G6_rankic_t_min`/`min_gates_pass` = 0 引用；六门聚合（:495-520）只引用锁死区实有键（G1_abs_ic_min/G2_icir_min/G3_abs_t_min/G4_min_valid_periods/G5_cost_bps_per_side/fdr_alpha） | ✅ |
| 3 | **E-2 复现** | QA 探针（`probe_E_real_mature.py` 原样 `/tmp` 复跑）：OFFICIAL 分支 **无异常**，六门聚合完整产出（valid_periods=2, ic_mean=0.0566, G1✓G2✓G3✗G4✓G5✓BH_FDR✗）；QA 旧崩溃（:509 KeyError）不可复现 | ✅ |
| 4 | D-3 banner | `TASK = "SL-AR-031"`（:59） | ✅ |
| 5 | 锁死判据零改动 | `--print-config-sha` = `4e6e6c93…`；canonical 重算 == `LOCKED_CONFIG_SHA256`；LOCKED_CONFIG 因子 alpha101_040/gtja191_144@h20 原样 | ✅ |
| 6 | 反例门槛 | 篡改 `G1_abs_ic_min` 0.03→0.031 后直调 `run()`：`[R3-GUARD] 判据配置被篡改` → **rc=3（EXIT_CONFIG）** | ✅ |
| 7 | TRIAL 锚点 | scorecard sha `869f402a…` 未变；`--verify-manifest` rc=0 | ✅ |
| 8 | fail-closed 五态 | `--official` 裸跑/早日期/坏格式/缺 confirm/confirm 全 rc=6；confirm 态走到成熟度自检拒绝行使（h20 P3 未熟、不写产物、R3 未消耗） | ✅ |
| 9 | diff 边界 | vs .orig +225/−18（净+207），627+207=834；删除仅 TRIAL 字面量参数化 | ✅ |
| 10 | py_compile | OK | ✅ |
| 11 | D-1 数字 | 交付件 :87/:116/:174/:175/:184 全按真值（834 行/sha 7219cba8） | ✅ |
| 12 | D-2a | ⚠️ AR-081（续）自述「补落 sessions/ar/DONE_SL-AR-031.md」，实测 sessions/ar/ **仍为空目录**（回执仅在 tasks/rejected/ 与 state/receipts/）——**自述与磁盘不符，登记不阻断** | ⚠️ |

**结论：PASS**。QA 的新阻断项已闭环（不可复现），锁死判据/锚点/反例门槛全部守住。**转待复核**，派 R11 第三轮（**SL-QA-125**）。

> 登记项：D-2a 回执副本仍缺（架构自述已补但实测未落）——不阻断 gate，结案前归位即可。

*守门人（本会话） · 2026-12-18 · SL-327 · 粗评亲核*
