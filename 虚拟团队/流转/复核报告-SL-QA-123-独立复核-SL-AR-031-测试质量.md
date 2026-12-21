# 复核报告｜SL-QA-123 · 独立复核 SL-AR-031（OOS 正式行使变体 OFFICIAL 模式准备）· 测试/质量

> **复核人角色**：测试/质量　**产出会话：测试/质量**（QA 独立会话；**非**架构交付件 §六「独立复核补强」，该节仅作对照未采信）
> **单号**：SL-QA-123（R11 独立复核，策略线）　**被复核单**：SL-AR-031（索引 #5021，`state=test`，`pending_at.check=1797560855.561936`）
> **派单方**：策略线守门人（粗评 SL-315 FAIL → SL-316 FAIL → SL-317 PASS）　**台账**：守门人 SL-318 派单
> **复核单**：`虚拟团队/流转/复核单-SL-QA-123-SL-AR-031-OOS正式行使变体OFFICIAL模式准备独立复核-测试质量.md`（mtime 2026-12-18 12:53:12）
> **复核对象**：`虚拟团队/流转/交付-SL-AR-031-OOS正式行使变体OFFICIAL模式准备-架构.md` + `data/sl-ar006/run_sl_ar006_oos_full_r.py` + 取证 `data/slar031/` + 主库只读实测
> **独立取证目录**：`data/dsqa123/`（本单新生成 11 件，13:57–14:01；不覆盖架构取证 `data/slar031/`）
> **时序自证**：本报告落盘时间晚于复核单 mtime 12:53:12（复核单第 2 条；`纲领/05-公共条款.md` §六「mtime 早于派单即虚报」）。复核单括注的 R11.1 与 `纲领/04-红线与约束.md` 的 R11.1（批量索引逐行确认）编号含义不同，本项按复核单明示的时序硬要求执行。
> **性质边界**：QA 不判 gate/admission、不触 #409 OOS 一次性行使权、不改索引/台账/复核单/粗评、不写库。下文「FAIL（打回）」是 **R11 复核结论**，不是 gate 裁决；打回执行与 gate 复裁由策略线守门人负责。
>
> **结论：FAIL（打回）**。复核单 7 项（E-1~E-7 + §二环境异常）在各自核点口径下均已由 QA 独立实证通过/合规；但独立追查 E-2 时发现**阻断缺陷 B-1**：`build_h20()` 为无条件零计算桩（`:431-441`），是 `run()` 唯一 h20 路径（`:519`）。OFFICIAL 行使在 P3 h20 成熟后仍不计算 `alpha101_040/gtja191_144@h20`（锁死配置 `:72-73` 明定 `role: judge`），R3 一次性判定权将被消耗在缺失 2/3 判定因子的成绩单上，违反依据件 `交付-SL-AR-006-OOS-FULL-R-完整样本外判定重跑-架构.md` §三.2（判定对象三因子）/ §三.3（各因子取全部成熟期）/ §三.6（重跑本脚本即正式行使）。此项**直接影响 #409 后续行使**，按派单 §四不满足 PASS_WITH_CAVEAT「登记项不得影响后续行使」的限定，亦不满足 PASS「无登记项」，故判 FAIL。

## 判定总表

| 复核项 | QA 独立结论 | 阻断性 | 主要证据 |
|---|---|---|---|
| E-1 fail-closed 四态 | ✅ PASS | — | `data/dsqa123/e1_state1~4_*.txt`（rc=6 直测）+ `:635-669` 全在 `:670 connect_ro` 之前 |
| E-2 run_nature=OFFICIAL 落地 | ⚠️ 接线 PASS / **整体不通过（B-1）** | **是** | `:558-560`/`:596-597`/`:685` 接线完整；但 `:431-441` 恒零桩 + `:72-73` judge 角色 |
| E-3 锁死判据零改动 | ✅ PASS | — | `--print-config-sha`=`4e6e6c93…95a7`；ast 独立重算同值；篡改副本 rc=3 |
| E-4/E-5 证据不覆盖 + R3 未消耗 | ✅ PASS | — | 锚点 sha 未变；`--verify-manifest` rc=0；#409 仍暂缓、主库 mtime 未动 |
| E-6 期集/未熟期/窗口地板 | ✅ PASS（按复核单口径） | — | `--check-maturity` rc=0；P3 h20 skipped；地板 12-18 硬闸 |
| E-7 diff 边界 | ✅ PASS（含登记项） | 否 | `+132/−9` 单文件；9 删行全为 TRIAL 字面量参数化 |
| §二 环境异常可信度 | ✅ PASS（工具呈现层瞬态） | 否 | 脚本 sha 双测稳定 `9a950331…`；py_compile OK；ast 重算匹配 |
| **B-1（QA 新发现，7 项之外）** | ❌ **阻断** | **是** | 见下文专节：恒零桩 × OFFICIAL 行使契约 |

---

## 一、事实（QA 独立实测）· 判断 · 建议

### E-1 · fail-closed 四态（复核单重点核 1）

- **事实**：四次直接执行并以 `command; echo $?` 取值（**未取 tail/管道退出码**）：①裸 `--official` → `rc=6`；②`--official --exercise-date 2026-12-18` 缺 `--confirm-execute` → `rc=6`；③`--official --exercise-date 2026-12-17`（早于地板）→ `rc=6`；④`--official --exercise-date 2026/12/18`（格式非法）→ `rc=6`。四份原始输出在 `data/dsqa123/e1_state1_bare.txt` ~ `e1_state4_badfmt.txt`，均含「退出码 rc=6」「不读库、不写产物、不产真判定」。代码侧：`official_entry()` `:635-669` 四条拒绝分支全部位于 `:670 con = connect_ro(DB_PATH)` 之前；`:653-654` 明示「不读库、不写产物、不产真判定」。探针前后 `data/sl-ar006/` 无 OFFICIAL 产物、TRIAL 锚点 sha 未变。
- **判断**：fail-closed 语义未放宽，四态全在读库前截断；rc 测量无管道陷阱；符合派单 E-1 与复核单第 1 项。**PASS**。
- **建议**：保持四分支顺序不变；后续若改 `official_entry()`，须重跑这四态并仍以直测 rc 取证。
- **红线/约束**：**R3**（一次性判定权不得跳步/不得重复使用样本外数据）、**C7**（降级须显式告知，绝不静默失效）——STANDBY 明确输出原因与 rc，不静默。

### E-2 · run_nature=OFFICIAL 落地（复核单重点核 2）

- **事实（接线层）**：`run(..., run_nature, exercise_claim, scorecard_name, manifest_name)` 参数化在 `:491`；scorecard 写 `official_exercise_claim` 于 `:558-560`，manifest 写于 `:596-597`（B-1 项已修）；`:138-144 build_exercise_claim()` 注入 `exercise_date`，声明文本见 `:120-132`；`:685-687` 真行使路径以 `run_nature="OFFICIAL"` + OFFICIAL 产物名调用 `run()`。TRIAL 默认路径与锚点逐字段一致，`gate_eval_scope`/`reconstruction_note` 逐字一致；QA 在 `data/dsqa123/trial_rerun/` 直测重跑：脚本真实 sha `9a950331844109b1c6504a375a8294bdf9fafb9bd3a2089db09556cfa146576a`（750 行，双测稳定，`py_compile` OK），`command; echo $?` 直测 **rc=4（EXIT_ANCHOR）**，差异按判据登记（10-30 h5 `n 2693→2700`、`ic 0.063694→0.063874`、`rankic 0.1983→0.200386` 等），不静默通过。
- **事实（阻断发现）**：顺着 `run()` 追 h20 调用点，`:519 h20 = build_h20(targets)` 是唯一路径；`:431-441 def build_h20(targets)` **无条件**为每颗 h20 因子追加 `{"valid_periods": 0, "status": "skipped", "reason": "fwd20_not_mature", "gate_eval_scope": "TRIAL_ONLY", ...}` 后直接 `return out`——不读成熟度、不随 `run_nature` 变化。而锁死配置 `:71-73` 明定 `gtja191_171@h5`、`alpha101_040@h20`、`gtja191_144@h20` 三者 `role: judge`；`:103 h20_expected="skipped·fwd20_not_mature（三期零计算）"` 是 11-25 TRIAL 冻结态的预期，不是 OFFICIAL 行使态的合格成绩。`:681-684` 真行使前置仅检查 P3 h20 是否 mature，成熟即 `:685` 进入 `run()`，**没有**任何「h20 零计算则拒绝行使」的闸。今日 `--check-maturity`（前沿 12-17）显示 P3 h20 target=null/skipped，confirm 仍会拒行使（未烧 R3）；但 12-18 收盘数据落地后 P3 转 mature，confirm 即放行进入恒零桩。
- **判断**：接线层 PASS（B-1 项已修、TRIAL 默认零变更、MISMATCH 正确非零）；但 E-2 整体不能判 PASS——OFFICIAL 变体的唯一用途是依据件 §三.6「重跑本脚本」行使三因子判定，而它无法产出 §三.2 要求的 h20 判定。重跑 rc=4 属数据演化（DS-DE-200 于 11-27 回补复权因子，锚点建成日 `adj_non_null=0` → 重跑 5219）而非脚本漂移，不构成阻断点。
- **建议**：见下文 B-1 专节四项修复；修复后须重跑 E-2 全部证据，禁止以「接线完整」替代「判定可用」。
- **红线/约束**：**R3**（一次性判定权不得浪费在必然缺项的时点）、**R7**（无实测证据不采信自述——交付件称「核心目标已达成」，但 h20 判定从未被实现）、**C7**（降级/零计算须显式告知，不得静默失效）；TRIAL 重跑 MISMATCH 非零对应 **R1**（不造数、差异不静默）。

### E-3 · 锁死判据零改动（复核单重点核 3）

- **事实**：`--print-config-sha` 实得 `4e6e6c936e210795d716bf704b33fb0efdd56fee593f3e5c3d3e603a831095a7`，与脚本常量、锚点 scorecard、重跑 scorecard 一致；QA 另以 `ast.literal_eval` 解析源码 `LOCKED_CONFIG` 字面量（不经脚本自身 print）独立 canonical 重算，得同值。逐字段核对：期集 `['2026-10-30','2026-11-13','2026-11-20']`、三因子及 horizon/role、门槛 `min_cross_section_n=30`/`min_market_adj_coverage=5000`、`history_window_start=2025-12-01`、`maturity_date_cutoff_exclusive=2026-11-28` 均与锁死一致。反例探针：复制脚本将 `min_cross_section_n` 30→31 → `[R3-GUARD] 判据配置被篡改：期望 4e6e… 实算 8741d7f3f0634e0ce139c129e1016a65eedba751a4a0b9b20111e8f0ebe9ed3e`、`拒绝运行`，rc=3，`tamper_out` 空（守卫先于读库/写产物，`:499-503`）。
- **判断**：锁死判据零改动、R3-GUARD 可拦截、守卫时序正确。**PASS**。
- **建议**：保持锁死常量与 R3-GUARD 位置；B-1 修复若触及 `LOCKED_CONFIG`（如调整 `h20_expected`），须按派单 §三判据重新裁定是否属于「锁死判据被改」。
- **红线/约束**：**R3**（一次性判定权规则不得改）、**R6**（预注册/试验次数锁死）、**R5**（口径对齐，canonical sha 唯一）。

### E-4/E-5 · TRIAL 证据不覆盖 + R3 未消耗（复核单重点核 4/5）

- **事实**：锚点 `data/sl-ar006/oos_scorecard_full_r.json` sha `869f402af02801f199441c41e863e1733c8dc3a9f177ac79b25cb1ff46c537e1`、`manifest.json` sha `f1588d15fef390c8df58a0c0a731dc284eb9437fa9cd04d24002f995d66da946`，在四态探针、篡改探针、maturity、重跑后终检**未变**。全 `data/` 扫描无 SL-AR-031 的 OFFICIAL 产物（仅见别单 `dsde285/official_response.json`）。`--verify-manifest` rc=0，输出 `[R4-GUARD] 清单校验通过：1 个产物 sha256 全一致`。`connect_ro()` `:167-171` 使用 `file:...?mode=ro&query_only=1` + `PRAGMA query_only=1`；主库 `data/fusiontrader.db` mtime 停留在 12-17 22:01（任务窗口前），四态 STANDBY 分支根本未连接。索引 #409（第 391 行）状态仍为「暂缓 / R3 判定权未消耗 / 窗口拍板 2026-12-18 收盘后 / 未熟顺延登记、不得用未熟期充数」；QA 未运行 `--confirm-execute`，样本外使用计数保持 0。
- **判断**：TRIAL 冻结证据零覆盖、R3 未消耗、只读口径正确。**PASS**。注意：本项是「当前未消耗」的事实，不构成 B-1 的豁免——B-1 危害发生在守门人正式行使时。
- **建议**：保持 OFFICIAL 产物名与 TRIAL 分离；守门人行使前复核 `R4-GUARD`，并核实 #409 状态。
- **红线/约束**：**R3**（R3 未消耗）、**R7**（实测证据未动、无自述采信）、**R4**（指标计算不得双管线；manifest 单管线校验通过）、**C7**（OFFICIAL/TRIAL 分流有显式命名与声明）。

### E-6 · 期集、未熟期、窗口地板（复核单重点核 6）

- **事实**：`LOCKED_CONFIG.period_set` 三条锁死且纳入 canonical sha（E-3 已验）。`--check-maturity` 直跑 rc=0，输出（`data/dsqa123/check_maturity_2026-12-18.txt`）：前沿 `max=2026-12-17` / `adj_frontier=2026-12-17`；P1(10-30) h5 target 11-06 mature、h20 target 11-27 mature；P2(11-13) h5 11-20 mature、h20 12-11 mature；**P3(11-20) h5 11-27 mature、h20 target=null/status=skipped/reason=`fwd_not_mature:target_beyond_data_frontier`**。锚点 scorecard 中 h20 二期均 `valid_periods=0`、`status=skipped`、`reason=fwd20_not_mature`；逐期真实串为 P1 `fwd_adj_not_ready:market_adj_coverage_below_5000`、P2/P3 `fwd_not_mature:target_beyond_data_frontier`。窗口地板 `OFFICIAL_WINDOW_FLOOR="2026-12-18"`（`:118`），12-17 早于地板 rc=6 实证（E-1 态 3）。
- **判断**：按复核单口径（「期集是否仍锁死三条 / 未熟期是否仍 skipped / `--check-maturity` rc=0 且 P3 h20 skipped / 地板 12-18 硬闸」）全部符合，**PASS**。但「未熟期 skipped」与「成熟期应计算」是两件事：P1/P2 h20 已成熟却仍被恒零桩跳过，且 P3 成熟后也不会转为计算——这正是 B-1。
- **建议**：B-1 修复必须保留「未熟期 skipped」语义（TRIAL 冻结证据零改动），仅对 OFFICIAL 分支按 `maturity` 逐期计算 h20；修复后重跑 `--check-maturity` 与一次不消耗 R3 的 STANDBY 自证。
- **红线/约束**：**R3**（依据件 §三.1 禁未熟期充数；地板硬闸）、**R6**（前视偏差：as-of 截止与 `maturity_date_cutoff_exclusive=2026-11-28` 锁定）、**C7**（skip reason 显式）。

### E-7 · diff 边界（复核单重点核 7）

- **事实**：`git diff --no-index --numstat data/slar031/run_sl_ar006_oos_full_r.py.orig data/sl-ar006/run_sl_ar006_oos_full_r.py` → `132 9`，净 +123 行；交付件 `:13`/`:87`/`:116`/`:148` 陈述「627→737 行、纯加法 +110、sha `99b45bee…`（737 行）」与实测 750 行 / `9a950331…` 不符。逐行读 9 个删除行，全为 `run()` 内 TRIAL 硬编码字面量（scorecard/manifest 文件名、`run_nature`、claim 等）改为参数与默认值，判据/因子/门槛/期集/复权口径零改，无 `src/`、纲领、索引、#409、库改动。交付件首行实为 `# 交付：SL-AR-031 …`，符合派单 §六格式。
- **判断**：改动边界合规，**PASS**；stale 数字属文档同步遗漏，不阻断（登记项 D-1）。
- **建议**：由架构同步交付件四处数字为 750 行 / `9a950331…` / `+132−9`；QA 不改交付件。
- **红线/约束**：**R7**（无实测证据不采信自述；边界以 diff 实测为准）、**R11**（角色不得越权代写复核报告；本次 QA 只写本报告）。

### §二 · 环境异常可信度（交付件自述对照）

- **事实**：交付件 §二记录假 sha `c7065c39…` 与首次 Read 显示假 docstring。QA 磁盘实测：脚本 sha 两次均为 `9a950331…`、`py_compile` OK、ast 独立重算 config sha 与锚点/重跑一致、四态与重跑行为确定；脚本头部 docstring/主体一致（含 B-1 修复后的接线），无不可解释内容。
- **判断**：属工具呈现层瞬态（读取/展示异常），非数据污染、非脚本损坏。**PASS**（仅登记，不影响判定）。
- **建议**：后续交付件若再出现同类「磁盘 sha 与文档 sha 不一致」，先按本次方法以 `sha256sum` 双测 + 独立解析 + 行为复跑定性，不据展示层下结论。
- **红线/约束**：**R7**（以实测证据为准）、**C7**（异常需显式登记不静默）。

---

## 二、阻断项 B-1（QA 新发现；直接影响后续行使）

**事实链**：

1. 依据件 `交付-SL-AR-006-OOS-FULL-R-完整样本外判定重跑-架构.md` §三.2：判定对象 = `gtja191_171@h5`、`alpha101_040@h20`、`gtja191_144@h20`；§三.3：各因子取该期内**全部成熟期**，h5/h20 各按自己持有期判成熟；§三.6：「重跑本脚本（改 `run_nature=OFFICIAL`、行使声明、日期参数）」即正式行使执行体；首屏明示 12-18 收盘后为 h20 三期全熟的首选窗口。
2. 脚本锁死配置 `:71-73` 同样声明三因子 `role: judge`；行使声明文本（`:120-132`）承诺「三因子（040/144@h20、171@h5）一次性样本外正式判定，执行即消耗 R3」。
3. `build_h20()` `:431-441` 无条件产出 `valid_periods=0 / skipped / fwd20_not_mature`，且 `gate_eval_scope=TRIAL_ONLY`；`:519` 是 `run()` 中唯一 h20 调用点；diff `.orig→现行` 未触及该函数（改动全为 OFFICIAL 接线，9 删行为字面量参数化）。
4. `official_entry()` `:681-684` 只检查 P3 h20 是否 mature；今日（前沿 12-17）P3 skipped → 拒行使（R3 未消耗，符合 §三.1）；**12-18 数据落地后 P3 转 mature → `:685` 直接进入 `run()`，而 `run()` 的 h20 仍是零计算桩**，没有任何 fail-closed 闸拦截。
5. 结果：正式行使将写出 `oos_scorecard_full_r_OFFICIAL.json` / `manifest_OFFICIAL.json`，其中 h20 两因子 `valid_periods=0`，`official_exercise_claim` 却记明「三因子正式判定」——成绩单与声明自相矛盾；R3 一次性判定权被烧在缺 2/3 判定因子的结果上，且依据件明确禁止二次行使用以补齐。

**判断**：这不是文档措辞问题，也不是 TRIAL 冻结态的既有 skip（TRIAL 三层 skip 合法且已锁定）；它是 **OFFICIAL 变体相对其唯一用途的功能缺失**，且恰好在 #409 首选窗口（12-18 收盘后）触发。按派单 §四，PASS 要求「E 项全过、无登记项」，PASS_WITH_CAVEAT 要求「登记项不得影响后续行使」；本项直接影响后续行使，**两条均不成立 → FAIL（打回）**。QA 未在今日执行 confirm，R3 仍未消耗（E-5 已验），故本项是可修复的阻断，不是已发生的事故。

**建议（供守门人 gate 复裁与架构补完）**：

1. **首选**：在 `run_nature=="OFFICIAL"` 分支按 `maturity` 逐期真实计算 `alpha101_040/gtja191_144@h20`（复用 h5 的 IC/RankIC 计算管线与 BH-FDR 处理；TRIAL 分支保持恒零桩不动，冻结证据零改动）；同时把 `h20_expected` 一分为二或显式声明 OFFICIAL 预期，避免「两态共用一个预期串」。
2. **兜底（若窗口前无法完成真计算）**：OFFICIAL 路径遇到任一 h20 judge 因子 `valid_periods==0` 时 **fail-closed 拒绝行使**（rc=6、不写产物、不产判定），并显式输出「h20 未计算，拒绝消耗 R3」，把窗口顺延到能算的时点——不得用零计算成绩单充数。
3. 同步修正交付件 `:13/:87/:116/:148` 的 stale 数字（750 行 / `9a950331…` / `+132−9`），并补落/定性架构 DONE 回执（登记项 D-2）。
4. 守门人 gate 复裁时增一条人工闸：行使后先检查 OFFICIAL scorecard 中三颗 judge 因子 `valid_periods>0` 且声明与成绩一致，再认定 R3 已正当消耗。

**红线/约束**：**R3**（一次性判定权不得浪费）、**R6**（预注册判定对象不得缺项）、**R7**（无实测证据不采信自述）、**R1**（不得以零计算充作成绩）、**C7**（零计算/降级须显式告知，绝不静默失效）。

---

## 三、登记项（不阻断 gate 的观察 · 供守门人复裁定性）

| 编号 | 观察 | QA 定性 | 建议处理 |
|---|---|---|---|
| D-1 | 交付件 `:13/:87/:116/:148` 陈述「627→737 行、纯加法 +110、sha `99b45bee…`」与实测 750 行 / `9a950331…` / `+132−9` 不符 | B-1 修复后文档未同步；不影响 diff 边界合规 | 架构同步四处数字，QA 不代改交付件 |
| D-2 | `orchestrator/v1/sessions/ar/` 实测**空目录**（mtime 12-18 12:40），无 `DONE_SL-AR-031.md`；粗评 SL-317 §一却判 DONE 回执 ✅ | 与 SL-317 亲核结论矛盾（曾存在后被移除或核验时点差异），不影响脚本取证 | 守门人 gate 复裁时核实并补落/定性架构 DONE；QA 不代写任何角色 DONE |
| D-3 | STANDBY banner 固定打印 `SL-AR-025 · OFFICIAL 正式行使变体入口（SL-AR-031 准备）`，残留历史单号 | 展示层陈旧，不影响 rc/库/产物 | 后续单顺带更新为 SL-AR-031 |
| D-4 | 复核单 E-6 用缩写 `skipped·fwd_h_not_mature`；脚本实串为 `fwd20_not_mature`（汇总）/ `fwd_adj_not_ready:market_adj_coverage_below_5000` / `fwd_not_mature:target_beyond_data_frontier`（逐期） | 术语缩写差异，语义同向 | 报告按代码实串记载；无需改判 |
| D-5 | TRIAL 重跑对 AR-067 锚点 MISMATCH（rc=4），差异含 10-30 h5 `n 2693→2700`、11-20 h5 `skipped→computed`、复权覆盖 0→5219 | 冻结窗口内数据演化（DS-DE-200 于 11-27 回补复权因子），**非脚本漂移**；脚本按判据登记并不静默，行为正确 | 不改锚点、不改脚本；此差异不得作为「脚本改了判据」的证据 |
| D-6 | 复核单第 2 条括注 R11.1；`纲领/04` 的 R11.1 实为「批量更新索引逐行确认」 | 编号引用口径差异，时序要求本身已执行（mtime > 复核单） | 供守门人维护复核模板时校正括注 |

---

## 四、DONE 与越权声明

- **不落 DONE**：复核单第 3 条限定「**复核通过后**由执行方会话自己落 `sessions/qa/DONE_SL-AR-031.md`」。本次 R11 结论为 FAIL，不满足落 DONE 的前提；故 QA **不落**该文件，亦不落任何「复核完成·PASS」回执。主单 #5021 由守门人依 FAIL 打回架构补完并重新粗评，QA 不自改状态。
- **零越权**：未改索引（含 #409 与 #5021 状态）、台账、复核单、粗评、交付件、脚本、`src/`、`data/fusiontrader.db`；未执行 `--confirm-execute`，未触 OOS 一次性行使权；全部实测产物仅在 `data/dsqa123/`（未覆盖 `data/slar031/`）。
- **独立性**：所有 rc、sha、行数、diff、成熟期、索引行均 QA 自跑/自读得出；架构交付件 §六与守门人粗评仅作对照，未作为任何结论的依据。

## 五、证据索引（复现路径）

| 证据 | 位置 | 关键值 |
|---|---|---|
| 四态 fail-closed 输出 | `data/dsqa123/e1_state{1,2,3,4}_*.txt` | rc=6 ×4，STANDBY 三不 |
| R3-GUARD 反例 | `data/dsqa123/tampered_probe.py`, `tamper_output.txt` | 期望 `4e6e…` / 实算 `8741d7f3…`，rc=3，`tamper_out` 空 |
| R4-GUARD + maturity | `data/dsqa123/verify_manifest_anchor.txt`, `check_maturity_2026-12-18.txt` | rc=0；P3 h20 skipped（前沿 12-17） |
| TRIAL 直测重跑 | `data/dsqa123/trial_rerun_log.txt`, `trial_rerun/oos_scorecard_full_r.json`, `trial_rerun/manifest.json` | **rc=4**；MISMATCH 逐条登记 |
| 锚点终检 | `data/sl-ar006/oos_scorecard_full_r.json`, `manifest.json` | `869f402a…` / `f1588d15…` 未变 |
| 脚本真值 | `data/sl-ar006/run_sl_ar006_oos_full_r.py` | 750 行，`9a950331…`，py_compile OK |
| 判据指纹 | 脚本 `--print-config-sha` + QA ast 独立重算 | `4e6e6c936e210795d716bf704b33fb0efdd56fee593f3e5c3d3e603a831095a7` |
| diff 基准 | `data/slar031/run_sl_ar006_oos_full_r.py.orig` | `+132 −9`，B-1 函数零改 |
| 依据件 | `虚拟团队/流转/交付-SL-AR-006-OOS-FULL-R-完整样本外判定重跑-架构.md` | §三.2 / §三.3 / §三.6 |
| #409 状态 | `虚拟团队/流转/00-任务闭环索引.md` 第 391 行 | 暂缓 / R3 未消耗 / 12-18 收盘后 |

*测试/质量（本会话） · 2026-12-18 · SL-QA-123 · R11 独立复核 SL-AR-031：**FAIL（打回）** — 7 项核点全过，但 build_h20 恒零桩使 OFFICIAL 行使将缺两颗 h20 判定因子并消耗 R3，按派单 §四不能作 caveat 放行；QA 未消耗 R3、未落 DONE、未改台账/索引/交付件。*
