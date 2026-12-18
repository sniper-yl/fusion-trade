# 复核报告 · SL-QA-126 · SL-AR-033 守卫修订（compare_to_anchor 期集演化分支）· 独立复核

**产出会话**：测试/质量（独立会话，不判 gate / 不结案 / 不改索引·台账·派单·粗评 / 不写库）
**复核对象**：SL-AR-033（索引 #5023）交付件 `虚拟团队/流转/交付-SL-AR-033-409行使锚点守卫修订架构.md`（4261B/22:37）+ 脚本 `data/sl-ar006/run_sl_ar006_oos_full_r.py`（945 行 / sha `3342128676a9516e6d692817bcbaf06cc82432bcff9d2fc3bad0419ce159a881` / mtime 2026-12-18 22:36:46）
**对应 R11 前案**：SL-QA-125（SL-AR-031 六门聚合补正复测 PASS_WITH_CAVEAT）→ SL-AR-032 守卫 rc=4 定性结案（C 主 + A 次）→ SL-AR-033 守卫修订单 → 守门人粗评 PASS → 本单 R11
**复核单**：`虚拟团队/流转/派单-SL-QA-126-SL-AR-033守卫修订独立复核-测试质量.md`（mtime 22:46）
**报告 mtime**：2026-12-18 23:2x（晚于复核单，满足 R11.1）
**取证目录**：`data/dsqa126/`（探针 2 件 + 篡改副本 2 件 + 产物 out-dir 2 个，独立于 `data/sl-ar006/` 原件）

## 一、三层结论

### 第一层 · 事实独立实测

| # | 重点核 | 实测结果 | 证据 |
|---|---|---|---|
| A1 | 脚本 sha / 行数 | **PASS** — sha `3342128676a9516e6d692817bcbaf06cc82432bcff9d2fc3bad0419ce159a881` / 945 行 / mtime 22:36:46，与派单 §三 A1 逐字一致；py_compile 通过 | `sha256sum` + `wc -l` + `stat` 亲测 |
| A2 | config-sha 锁死 | **PASS** — `--print-config-sha` 实算 `4e6e6c936e210795d716bf704b33fb0efdd56fee593f3e5c3d3e603a831095a7` = `LOCKED_CONFIG_SHA256` 常量；`run()` 入口 :692-694 运行时重算校验一致；篡改副本实测被拒（A6b-2） | CLI 实跑 + 副本反例 rc=3 |
| A3 | TRIAL 锚点未覆盖 | **PASS** — `data/sl-ar006/oos_scorecard_full_r.json` sha `869f402af02801f199441c41e863e1733c8dc3a9f177ac79b25cb1ff46c537e1`、mtime 2026-11-28 未动；本单复跑产物全部落独立 out-dir | sha256sum 前后一致 |
| A4 | TRIAL 复跑 + AR-067 比对 | **PASS** — 独立 out-dir `data/sl-ar006/_qa126_out` 复跑 rc=0；`comparison_to_AR067.status=MATCH`；h5 三期全算（2026-10-30 n=2700 ic=0.063874/rankic=0.200386/p=8.974e-4；2026-11-13 n=2699 ic=-0.051712/rankic=-0.1090；2026-11-20 n=2708 ic=0.0862 新增期）；h5 汇总 ic_mean=0.032802 icir=0.443025 t=0.767342；只读自证 db size/mtime 不变 | `trial_rerun.txt` + scorecard JSON |
| A5 | comparison_health 结构 + new_periods 登记 | **PASS** — health 嵌套于 `comparison_to_AR067` 返回（:676-677），keys = pollution / pollution_fields / universe_evolution / new_periods / `_new_periods_excluded_from_anchor_check`；实测 `new_periods=NEW_PERIODS_EXCLUDED（1 期不在锚点集）`、`["2026-11-20"]` 显式登记，不进逐期分母、不静默 | scorecard JSON 字段直读 |
| A6 | 反例拦截 fail-closed | **PASS** — ①内存篡改锚点 ic×2.5 → MISMATCH + `POLLUTION_DETECTED`；②翻号 → MISMATCH + `POLLUTION_DETECTED`；③篡改副本走 `run()` 全路径 → rc=4（EXIT_ANCHOR），产物落独立目录、只读自证 db 不变 | 探针 A6 + A6b-1（rc=4 实测） |
| A7 | n 演化通道（±10） | **PASS** — rebuilt n=2700（delta=7≤10）→ `EVOLUTION` 放行；n=2708（delta=15>10）→ `exceeds_channel` MISMATCH 拦截；锚点 n=None（2026-11-13）→ 跳过不硬判 | 探针 A7 两组断言 |
| A8 | 派生量宽通道 + summary 语义 | **PASS** — summary ic_mean/rankic_mean 按锚点已列期子集均值外推（实测 rebuilt 0.006081/0.045644 ≠ 全三期均值 0.032802，③ 设计成立）；icir×3（rel≈0.51 < `DERIVED_REL_TOL=10`）→ 放行；ic_mean×3.3（rel=0.696 > `POLLUTION_REL_TOL=0.5`）→ 污染拦截；summary 符号翻转 → 拦截 | 探针 A8 三组断言 |
| A6b-2 | LOCKED_CONFIG 篡改 R3-GUARD | **PASS** — period_set 首期改 2026-11-06 的副本走 `run()` → rc=3（EXIT_CONFIG），`[R3-GUARD] 判据配置被篡改：期望 4e6e6c93… 实算 b4d4ae98… 拒绝运行` | 探针 A6b-2（rc=3 实测） |

### 第二层 · 红线 R1–R11 逐条裁定

| 红线 | 裁定 | 依据 |
|---|---|---|
| R1 数据不得造数 | **过** | 本单零写库（全程 `mode=ro` 只读 URI）、零造数；篡改仅在内存或 `data/dsqa126/` 独立副本，原件与库均未触碰；A4 只读自证 db size/mtime 不变 |
| R2 滑点显式建模 | **不适用** | 本单为守卫比对逻辑复核，不涉及滑点建模 |
| R3 不得跳步 / 不得重复使用样本外数据 | **过** | 流程按链走（派单→独立复核→报告）；TRIAL 重建不消耗 R3——OFFICIAL 入口未行使（`--official` 未传），A6b-2 证明 LOCKED_CONFIG 任何改动在 run() 入口即被拒（rc=3），R3 消耗路径 fail-closed 完好 |
| R4 指标计算不得双管线各写一份 | **过** | 本单只读脚本既有指标代码（ic/rankic/p 计算未改动），未新增任何指标实现；compare_to_anchor 只消费 build_h5 既有产物 |
| R5 口径对齐校验接入前完成 | **过** | 本单比对即口径对拍：ic/rankic/p 严格容差 + n 通道声明 + summary 子集外推，全部在 TRIAL 复跑产物上执行，未接入任何执行通道 |
| R6 预注册与试验次数 | **过** | 本单为守卫逻辑复核，不新增试验；SL-AR-033 系 SL-AR-032 裁定后的守卫修订单，未引入新因子/新参数/新期集（LOCKED_CONFIG 一字未动，A2 实证） |
| R7 未提交=未交付；无实测证据不采信自述 | **过** | 本报告全部结论来自自跑探针与 CLI 实测（rc/status/字段值/sha），未采信架构交付件自述与守门人粗评；报告落盘即交付证据 |
| R8 计划字段必须开仓前写入 | **不适用** | 本单无开仓动作（TRIAL 重建 + 守卫比对，不涉交易计划字段写入） |
| R9 IS 分解不得排除未成交部分 | **不适用** | 本单不涉 IS 分解 |
| R10 模拟盘核心数据生产层 | **不适用** | 本单不涉模拟盘链路 |
| R11 角色不得越权代写复核报告 | **过** | 本报告由测试/质量角色按派单 §二三必答独立产出；未代写 gate 结论、未改索引/台账/派单/粗评 |
| R11.1 批量更新索引逐行确认 | **过** | 本单未批量更新索引（QA 动作仅限报告落盘 + 自落 DONE，不动索引任务表） |

### 第三层 · 结论

**PASS** — A1–A8 全过、R1–R11 无一 FAIL。SL-AR-033 守卫修订（compare_to_anchor 期集演化分支）独立复核通过：锚点已列期逐字段比对 + n±10 演化通道 + 新增期显式登记不进分母 + summary 锚点列期子集外推 + 派生量宽通道（icir/t rel<10）设计全部实测成立；篡改锚点（×2.5/翻号）→ MISMATCH+rc=4、篡改 LOCKED_CONFIG → rc=3 R3-GUARD 拒绝，fail-closed 完好；LOCKED_CONFIG / config-sha / 期集 / 因子 / 门槛 / 口径一字未动。

## 二、独立取证明细（不采信自述，自跑所得）

### 2.1 A4 TRIAL 复跑（独立 out-dir `data/sl-ar006/_qa126_out`）

```
SL-AR-031 重建完成  run_nature=TRIAL  用时 58.2s
数据前沿 2026-12-18 / adj 市场级前沿 2026-12-18
  h5 2026-10-30: computed  n=2700 ic=0.06387432409454022
  h5 2026-11-13: computed  n=2699 ic=-0.0517117…
  h5 2026-11-20: computed  n=2708 ic=0.0862…
  h5 汇总: ic_mean=0.03280180180922004 icir=0.44302536893478167 t=0.7673424480369885
  h20: ['skipped', 'skipped']（fwd20 未熟，成熟度硬闸拒绝）
  AR-067 比对: MATCH
  只读自证: db size/mtime 不变=True
```

比对明细（全部 match=True，rel 均 < 0.5 或走声明的宽通道）：

| 期 | 字段 | 锚点 | rebuilt | rel | 通道 |
|---|---|---|---|---|---|
| 2026-10-30 | ic | 0.063694 | 0.0638743 | 0.003 | 演化 |
| 2026-10-30 | rankic | 0.1983 | 0.200386 | 0.011 | 演化 |
| 2026-10-30 | p | 9.4e-4 | 8.974e-4 | 0.045 | 演化 |
| 2026-10-30 | n | 2693 | 2700 | delta=7 | n±10 通道内 |
| 2026-11-13 | ic | -0.0517 | -0.0517117 | 0.000 | 演化 |
| 2026-11-13 | rankic | -0.1089 | -0.1090… | 0.014 | 演化 |
| 2026-11-13 | n | None | 2699 | — | 锚点 n=None 跳过 |
| summary | ic_mean | 0.006 | 0.006081（子集均值） | 0.014 | 演化 |
| summary | rankic_mean | 0.0447 | 0.045644（子集均值） | 0.021 | 演化 |
| summary | icir | 0.073 | 0.443025 | 5.069 | DERIVED(rel<10) |
| summary | t | 0.39 | 0.767342 | ≈0.97 | DERIVED(rel<10) |

### 2.2 A5 结构实测

`comparison_to_AR067.comparison_health`（嵌套于 compare_to_anchor 返回 :676-677）：

```json
{
 "pollution": "NONE", "pollution_fields": [],
 "universe_evolution": "EVOLVED（10 字段 n±10 / 逐期演化通道内）",
 "new_periods": "NEW_PERIODS_EXCLUDED（1 期不在锚点集）",
 "_new_periods_excluded_from_anchor_check": ["2026-11-20"]
}
```

新增期 2026-11-20 未进逐期比对分母（fields 仅含锚点列两期）、未静默（显式登记于 health）。

### 2.3 A6/A7/A8 反例探针（`data/dsqa126/probe_A6_tamper_anchor.py`，内存篡改、每用例重置锚点）

| 用例 | 结果 | 断言 |
|---|---|---|
| A6-1 锚点 ic×2.5 | MISMATCH + `POLLUTION_DETECTED` | 通过 |
| A6-2 锚点 ic 翻号 | MISMATCH + `POLLUTION_DETECTED` | 通过 |
| A7 rebuilt n=2700（delta=7） | MATCH，EVOLUTION 放行 | 通过 |
| A7 rebuilt n=2708（delta=15） | MISMATCH，越通道拦截 | 通过 |
| A8-1 summary icir×3（rel≈0.51<10） | MATCH，放行 | 通过 |
| A8-2 summary ic_mean×3.3（rel=0.696>0.5） | MISMATCH，污染拦截 | 通过 |
| A8-3 summary ic_mean 翻号 | MISMATCH，符号翻转拦截 | 通过 |

### 2.4 A6b 篡改副本走 `run()` 全路径（`data/dsqa126/probe_A6b_full_run_tamper.py`）

| 副本 | 篡改内容 | rc | 期望 | 结果 |
|---|---|---|---|---|
| tamper_anchor_ic.py | 锚点 ic 0.063694→0.159235 | **4** | 4（EXIT_ANCHOR） | 通过：MISMATCH+POLLUTION_DETECTED，产物落 `data/dsqa126/_a6b_out1/`，只读自证 db 不变 |
| tamper_locked_config.py | period_set 首期 2026-10-30→2026-11-06 | **3** | 3（EXIT_CONFIG） | 通过：`[R3-GUARD] 判据配置被篡改：期望 4e6e6c93… 实算 b4d4ae98… 拒绝运行` |

### 2.5 只读自证（A4/A6b 全程）

`db_fingerprint` 前后比对（size_bytes + mtime）：TRIAL 复跑与篡改副本全路径均 `db size/mtime 不变=True`，零写库。

## 三、风险与边界（§二 ③）

1. **h20 仍 skipped**：数据前沿 2026-12-18，h20 fwd20 三期未全熟，成熟度硬闸拒绝——与 SL-QA-125 观察项同因，非守卫缺陷。**#409 真行使仍须等数据前沿使 h20 三期全熟**，行使日由守门人拍板。
2. **summary 派生量宽通道（DERIVED_REL_TOL=10）观察项**：icir rebuilt 0.443 vs 锚点 0.073（rel=5.07）经宽通道放行。此为 SL-AR-032 裁定认可的「重建口径与锚点登记口径的统计差异」通道，非判据削弱——污染通道（0.5）对 ic_mean/rankic_mean 仍严格（实测 ×3.3 即拦截）。是否收紧属守门人 gate 复裁项，非本单缺陷。
3. **n±10 通道观察项**：2026-10-30 期 rebuilt n=2700 vs 锚点 2693（delta=7，DS-DE-200 adj 回补改变池成员所致，SL-QA-125 同因）。通道内放行成立；越通道（delta=15）实测拦截，通道边界 fail-closed 完好。
4. **本单边界**：只复核 compare_to_anchor 守卫逻辑；不改脚本、不写库、不判 gate、不动索引/台账/派单/粗评。OFFICIAL 行使不在本单范围，R3 消耗仍归守门人 gate 后执行。

## 四、给守门人的推进建议

1. 本报告 PASS → 推进 gate 复裁（SL-AR-033 结案评审 → 结案 → git 结案提交锁定四字段）。
2. #409 重行使前置：等数据前沿使 h20 三期全熟（今日 2026-12-18 未熟）；行使日执行 `--official --exercise-date <日> --confirm-execute`，R3 消耗由守门人 gate 复裁后拍板。

*测试/质量 · 2026-12-18 · SL-QA-126 · SL-AR-033 守卫修订（compare_to_anchor 期集演化分支）独立复核*
