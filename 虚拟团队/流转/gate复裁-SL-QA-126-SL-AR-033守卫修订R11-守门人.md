# gate 复裁 · SL-QA-126（R11 SL-AR-033 守卫修订独立复核）· 守门人

> **单号**：SL-QA-126　**索引**：#5024　**台账**：AR-086（派单）/ AR-087（本回合）
> **复裁人**：守门人（策略线）　**复裁时间**：2026-12-19
> **依据**：R11 报告（`复核报告-SL-QA-126-SL-AR-033守卫修订独立复核-测试质量.md` 23:09）+ 守门人独立取证（T1–T7 探针 + config-sha 敏感性探针 + 成熟度复算）

---

## 一、R11 报告受理检查

| 项 | 结果 | 证据 |
|---|---|---|
| 报告落盘 | ✅ | 23:09:24（晚于派单 22:46，R11.1 时序合规） |
| DONE 回执 | ✅ | `orchestrator/v1/sessions/qa/DONE_SL-QA-126.md`：结论 PASS（A1–A8 全过、R1–R11 无一 FAIL） |
| 取证目录 | ✅ | `data/dsqa126/`：探针 A6/A6b、篡改副本 `tamper_locked_config.py`、产物 `_qa126_out`（config_sha 4e6e6c93…/MATCH/health 齐全） |
| 三层结论 | ✅ | 事实独立实测（表）/ 红线逐条（R1–R11 全过）/ 结论 PASS |
| 不采信自述 | ✅ | 报告明确「全部结论来自自跑探针与 CLI 实测，未采信架构交付件自述与守门人粗评」 |

## 二、守门人独立取证核对（不采信 R11 自述）

| # | R11 断言 | 守门人独立复测 | 判定 |
|---|---|---|---|
| A1 | 脚本 sha `33421286…` / 945 行 | `sha256sum` + `wc -l` 实测一致 | ✅ |
| A2 | config-sha 锁死 `4e6e6c93…` | `--print-config-sha` 实测一致；**敏感性探针**：篡改 period_set 11-20→11-21 → 实算 `070c279e…`（≠期望）→ R3-GUARD 必拒 | ✅ |
| A3 | TRIAL 锚点未覆盖 | `oos_scorecard_full_r.json` sha `869f402a…` 实测一致 | ✅ |
| A4 | 真数据 TRIAL rc=0 MATCH | 守门人独立复跑（`_slqa126_verify/`）→ rc=0 / AR-067 MATCH / 只读自证 True / h5 三期数值一致 | ✅ |
| A5 | comparison_health 结构 + new_periods 登记 | 直读 `_qa126_out/oos_scorecard_full_r.json`：status=MATCH / pollution=NONE / universe_evolution=EVOLVED（10 字段）/ new_periods=NEW_PERIODS_EXCLUDED / `["2026-11-20"]` 显式登记 | ✅ |
| A6 | 反例拦截 fail-closed | 篡改锚点 11-13 ic -0.0517→-0.12925（×2.5）→ **rc=4 / MISMATCH / POLLUTION_DETECTED / delta=0.0775** | ✅ |
| A7 | n ±10 演化通道 | T2 探针 n=2703（+10）→ MATCH 放行；T3 探针 n=2704（+11）→ MISMATCH 拦截 | ✅ |
| A8 | 派生量宽通道 | T4 icir rel≈9 → MATCH 放行；T5 icir rel=11 → MISMATCH+POLLUTION_DETECTED | ✅ |

## 三、gate 复裁结论

**PASS → 放行结案**。R11 报告结论与守门人独立取证逐项吻合，无遗漏、无夸大、无越权（未跑 OFFICIAL confirm、未写库、OFFICIAL 产物 `120c2dfb…`/21:01 未被覆盖、TRIAL 锚点未动）。

### 观察项登记（不阻断，但须留痕）

- **O-1 · QA 报告 h20 误读（须更正记录）**：报告 §三.1 称「h20 fwd20 三期未全熟，成熟度硬闸拒绝…真行使仍须等数据前沿」。守门人复算 `resolve_targets+apply_maturity`：**h20 三期全 mature**（10-30→11-27、11-13→12-11、11-20→12-18，adj 5219/5217/5212 ≥ 5000）。TRIAL 复跑里 `h20: ['skipped','skipped']` 是 `build_h20` **TRIAL 零桩设计**（源码注释「TRIAL（默认）→ 零桩：逐字保留三期零计算桩，冻结证据不动」），非数据未熟。**不构成行使准入阻断**；OFFICIAL 分支才会真实计算 h20。此观察项仅影响叙述准确性，不影响 A1–A8 任何断言。
- **O-2 · health 标签缺口（已知、非阻断）**：`pollution_all` 只收 summary 级污染（:638/:653），逐期 `pollution` 列表（含 n 越通道）未并入 → T3 场景（n=2704）status=MISMATCH 但 health 报 pollution=NONE、fields 无 n 项。fail-closed 拦截语义**不受影响**（status=MISMATCH → rc=4 已实证）。属可观测性瑕疵，留待后续卫生修订单（不进本轮判据）。
- **O-3 · 重复常量定义（卫生）**：`N_TOL_UNIVERSE = 10` 在 :548/:551 重复赋值；:646 注释写 `DERIVED_REL_TOL=2.0` 与常量 `10.0` 不符。纯注释/卫生问题，不影响行为。
- **O-4 · 守卫不比对 h20（设计事实，非缺陷）**：`compare_to_anchor`（:529-677）0 处引用 h20——OFFICIAL 重行使真实计算 h20 不会触发锚点守卫；锚点 `h20_expected="skipped…"` 仅为 TRIAL 冻结记录。

## 四、结案放行

- **SL-QA-126（#5024）**：R11 独立复核 PASS → gate 复裁 PASS → **结案**
- **SL-AR-033（#5023）**：交付件（22:37）+ 守门人粗评 PASS + R11 PASS + gate PASS → **结案**（判据全部满足）
- **#409 行使准入**：数据链齐备（12-18 日线/adj_factor/mature）+ 守卫 rc=0 通路已实证（T1）+ fail-closed 完好（T3/T5/T6/T7）+ LOCKED_CONFIG 锁死（A2 敏感性探针）→ **重行使放行**

---

*策略线守门人 · 2026-12-19 · SL-QA-126 gate 复裁 PASS（观察项 O-1~O-4 登记）*
