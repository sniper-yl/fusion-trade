# 复核报告 · SL-QA-125 · SL-AR-031 六门聚合补正复测（第三轮）· 独立复核

**产出会话**：测试/质量（独立会话，不判 gate / 不结案 / 不改索引·台账·复核单·粗评 / 不写库）
**复核对象**：SL-AR-031（索引 #5021）补完交付件（16:14 版）+ 脚本 `data/sl-ar006/run_sl_ar006_oos_full_r.py`（834 行 / sha `7219cba885b51551822c372e8a679d17c1732dc8b7c2322dca3706fba1b489d3` / mtime 16:06:33）
**对应 R11 前案**：SL-QA-124（FAIL：六门聚合引用锁死 gates 不存在键 → KeyError）→ 架构 AR-081（续）补完 → 守门人 SL-327 亲核 PASS
**复核单**：`虚拟团队/流转/复核单-SL-QA-125-...md`（mtime 16:28:28）
**报告 mtime**：2026-12-18 17:05（晚于复核单，满足 R11.1）
**取证目录**：`data/dsqa125/`

## 一、三层结论

### 第一层 · 事实独立实测

| # | 重点核 | 实测结果 |
|---|---|---|
| 1 | 六门聚合补正（核心） | **PASS** — 禁键清零、build_h20 与 build_h5 逐字对称、探针 E 真库走通无 KeyError |
| 2 | TRIAL 零桩逐字保留 | **PASS** — 四判据字段与锚点一致；TRIAL 重跑 rc=4 属数据演化（DS-DE-200 复权回补同前案 D-5），非脚本漂移 |
| 3 | 锁死判据零改动 | **PASS** — config-sha `4e6e6c93…95a7` 不变；R3-GUARD 在真行使链上（run() :582） |
| 4 | fail-closed 不回退 | **PASS** — F1–F5 全 rc=6，含成熟度自检拒绝 |
| 5 | diff 边界 | **PASS** — +225/−18（净 +207），627+207=834；删除行仅 TRIAL 参数化 |
| 6 | D-1/D-2/D-3 补正核 | **PASS**（含 2 登记项）— 数字全同步；sessions/ar/ 仍空；:173 旧口径残留 |

### 第二层 · 判断

**结论：PASS_WITH_CAVEAT（有条件通过）**

1. **SL-QA-124 FAIL 阻断项已闭环**：六门聚合引用锁死 gates 不存在键（`G1_abs_rankic_min` / `G3_ic_win_ratio_min` / `G6_rankic_t_min` / `min_gates_pass`）已清零——现脚本 grep 零匹配；build_h20 六门聚合块与 build_h5 逐字对称（同 `turnover_gate` / `bh_fdr` 签名、同门键名、同锁死键引用）。
2. **真库实证走通**（探针 E，真库 3 成熟期替换内存 period_set，池取锁死首期 2026-10-30 快照）：
   - E-1 单期真算：`cross_section_h5` 产出真实 fwd20 IC（alpha101_040 两期 ic 0.0230/0.0900、gtja191_144 ic -0.0140）
   - E-2 OFFICIAL build_h20：**无异常返回**（对比前案 :509 KeyError 崩溃）——alpha101_040 两期 computed，`ic_mean=0.0566, rankic_mean=0.0469, icir=1.191, t_value=1.685`，六门按锁死键评估：`G1=true / G2=true / G3_t=false（t 1.685<2.0 锁死阈值，机械如实报）/ G4=true / G5=true`，turnover 门 `net=0.0564`（双边千三扣减），BH-FDR(0.05) `all_rejected=false`
3. **锁死判据零改动**：config-sha = `4e6e6c93…95a7`（与 SL-QA-123/124 一致）；LOCKED_CONFIG 逐字段一致；R3-GUARD 在真行使链上——official_entry 真行使分支调 `run()`（:779-782），run() :582-585 校验篡改 → rc=3（篡改副本实测 `[R3-GUARD] 判据配置被篡改：期望 4e6e6c93…，实算 8741d7f3…`）
4. **fail-closed 不回退**：F1（裸跑）/F2（早日期）/F3（坏格式）/F4（缺 confirm）/F5（三齐 confirm-execute）全 rc=6；F5 今日仍被成熟度硬闸拒绝（数据前沿 2026-12-17，h20 P3 skipped → §三.1 禁未熟期充数，R3 未消耗、无产物落盘）
5. **锚点未覆盖**：scorecard sha `869f402a…`、manifest sha `f1588d15…` 与前案一致；`--verify-manifest` rc=0（`[R4-GUARD] 清单校验通过：1 个产物 sha256 全一致`）
6. **与 R11 前案对照**：SL-QA-124 FAIL 的六门聚合 KeyError 阻断项已闭环；D-1 交付件数字已同步（834 行 / sha `7219cba8`）；D-3 banner TASK 常量已更新为 `SL-AR-031`

### 第三层 · 建议

1. **D-2a 归档**：`orchestrator/v1/sessions/ar/` 仍为空目录（DONE 回执无副本），建议归档着账
2. **:173 旧口径残留**：交付件 :173 写「+224−17（净 +207）」，实测 diff 为 +225−18（净数同）——建议同步
3. **D-2b 台账登记**：receipts/DONE_SL-AR-031.md stage=dev 字段不规范（缺 role/session），建议规范化

## 二、逐项证据

### 重点核 #1 · 六门聚合补正

- **禁键清零**：`grep 'G1_abs_rankic_min\|G3_ic_win_ratio_min\|G6_rankic_t_min\|min_gates_pass'` → 零匹配
- **build_h20 六门块现文**（:500-516）只引用锁死键：`g["G1_abs_ic_min"]` / `g["G2_icir_min"]` / `g["G3_abs_t_min"]` / `g["G4_min_valid_periods"]` / `g["G5_cost_bps_per_side"]` / `g["fdr_alpha"]`
- **与 build_h5 对称**：同 `turnover_gate(periods, ic_mean)` / `bh_fdr(ps, alpha)` 签名、同门键名（G1_IC_RankIC/G2_ICIR/G3_t/G4_periods/G5_turnover）、同 `gate_IC_RankIC` 聚合输出
- **探针 E**（`data/dsqa125/probe_E_output.txt`，真库 3 成熟期）：OFFICIAL 无异常返回，六门按锁死键评估（G3_t=false 因 t_value 1.685 < 2.0 锁死阈值——机械执行如实报，符合 §三.6 防污染）
- py_compile OK；脚本 mtime 16:06:33 早于复核单 16:28:28（时序正）

### 重点核 #2 · TRIAL 零桩逐字保留

- TRIAL 块（:448-461）行为与 SL-QA-123 所测一致：`valid_periods=0, status="skipped", reason="fwd20_not_mature", gate_eval_scope="TRIAL_ONLY"`，注释「TRIAL 零桩冻结（证据锚点，一字未改）」在位
- 探针 E TRIAL 段（真库）：`build_h20(df, targets, "TRIAL")` 三因子全 skip 零计算
- TRIAL 重跑（`data/dsqa125/trial_rerun.txt`）：rc=4（EXIT_ANCHOR）——h5 锚点比对 MISMATCH（n 2693→2700，DS-DE-200 复权回补所致数据演化，与 SL-QA-123 D-5 同因）；build_h20 TRIAL 块未被本轮改动触及，非脚本漂移
- 锚点未覆盖（sha 869f402a 不变）

### 重点核 #3 · 锁死判据零改动

- config-sha 重算 = `4e6e6c93…95a7`（与 SL-QA-123/124 一致）
- LOCKED_CONFIG 逐字段：期集/因子/六门（G1_abs_ic_min:0.03 / G2_icir_min:0.5 / G3_abs_t_min:2.0 / G4_min_valid_periods:2 / G5_cost_bps_per_side:3.0 / fdr_alpha:0.05）/ hfq / R3-GUARD — 全一致
- R3-GUARD 在真行使链上：official_entry 真行使分支调 `run()`（:779-782），run() :582-585 校验 `calc != LOCKED_CONFIG_SHA256 → return EXIT_CONFIG(=3)`；篡改判据副本走 run() 实测 rc=3（`data/dsqa124/tamper_output.txt`）
- `--print-config-sha` 直打 rc=0 属设计行为（纯打印工具不经 run()，非行使路径）

### 重点核 #4 · fail-closed 不回退

| 探针 | 命令 | rc |
|---|---|---|
| F1 | `--official`（裸跑） | 6 |
| F2 | `--official --exercise-date 2026-12-17` | 6 |
| F3 | `--official --exercise-date not-a-date` | 6 |
| F4 | `--official --exercise-date 2026-12-18`（缺 confirm） | 6 |
| F5 | `--official --exercise-date 2026-12-18 --confirm-execute` | 6（成熟度自检拒绝：数据前沿 2026-12-17，h20 P3 skipped） |

四态全 rc=6 = `EXIT_OFFICIAL_STANDBY`。

### 重点核 #5 · diff 边界

- vs `data/slar031/run_sl_ar006_oos_full_r.py.orig`：`+225 / −18`（净 +207），`627 + 207 = 834`
- 删除行：仅 TRIAL 硬编码字面量参数化，无判据逻辑改动
- 脚本 git 未跟踪（data/ 红线正常）

### 重点核 #6 · D-1/D-2/D-3 补正核

- **D-1**：交付件 :13（627→834, +225−18 净 +207）、:87（sha `7219cba8…`，834 行）、:116（sha `7219cba8…`，含 build_h20 OFFICIAL 真实现）、:148（脚本 834 行）— 全与磁盘真值一致（:173 有 `+224−17` 旧口径残留，净数同，登记为文档瑕疵）
- **D-2**：DONE 回执仍两处落点（receipts/ + rejected/），但 `orchestrator/v1/sessions/ar/` 仍空 — 登记 D-2a
- **D-3**：banner 已更新 `TASK="SL-AR-031"`（前案残留 `SL-AR-025` 已修复）

## 三、红线与约束

| 条款 | 内容 | 适用点 |
|---|---|---|
| **R3** (§04 §一) | 策略线不得跳步，不得重复使用样本外数据 | 六门聚合补正后 OFFICIAL 入口可用，#409 OOS 判定权消耗路径就绪（今日数据未熟仍被成熟度硬闸拒绝） |
| **R4** (§04 §一) | 指标计算不得双管线各写一份 | build_h20 六门聚合与 build_h5 逐字对称，复用同一 `turnover_gate` / `bh_fdr` |
| **R7** (§04 §二) | 未提交 = 未交付；无实测证据不采信自述 | 所有结论自跑脚本/自写探针得到，不采信架构 AR-081（续）补记与守门人 SL-327 粗评 |
| **R11** (§04 §二) | 角色不得越权代写复核报告 | 测试/质量独立会话，不判 gate / 不结案 / 不改索引·台账·复核单·粗评 / 不写库 |
| **C6** (§04 §三) | R11 独立复核须角色隔离 | 本报告由测试/质量独立会话产出，与 SL-QA-123/124（同角色不同会话）隔离 |

## 四、登记项（不阻断 gate 的观察）

| # | 登记项 | 定性 |
|---|---|---|
| D-2a | `orchestrator/v1/sessions/ar/` 仍空（DONE 回执无副本） | 归档登记项，不阻断 gate |
| D-2b | receipts/DONE_SL-AR-031.md stage=dev 字段不规范（缺 role/session） | 台账登记项，不阻断 gate |
| D-4 | 交付件 :173「+224−17」旧口径残留（实测 +225−18，净数同） | 文档瑕疵，不阻断 gate |

## 五、与 R11 前案对照

| 维度 | SL-QA-124（前案） | SL-QA-125（本单） |
|---|---|---|
| 结论 | FAIL（打回） | PASS_WITH_CAVEAT（有条件通过） |
| 六门聚合 | 引用锁死 gates 不存在键 → KeyError | 禁键清零、与 build_h5 对称、真库走通 |
| D-1 | 交付件数字 stale | 已同步（834 行 / sha `7219cba8`） |
| D-3 | banner TASK 残留 SL-AR-025 | 已修复为 SL-AR-031 |
| 登记项 | D-2a/D-2b | D-2a/D-2b 持续 + D-4（:173 残留） |

## 六、下一步

1. 守门人按 PASS_WITH_CAVEAT 推进 gate（登记项 D-2a/D-2b/D-4 事后归档，不影响 #409 行使链）
2. 真行使仍须等数据前沿使 h20 三期全熟（今日 2026-12-17 未熟，成熟度硬闸拒绝）
3. 行使日（>= 2026-12-18 且 h20 P3 mature）执行 `--official --exercise-date <日> --confirm-execute`

*测试/质量 · 2026-12-18 · SL-QA-125 · SL-AR-031 六门聚合补正复测第三轮独立复核*
