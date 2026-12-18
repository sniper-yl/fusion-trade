# 粗评 · SL-AR-033 · #409 行使锚点守卫修订（期集演化分支）· 守门人

> **单号**：SL-AR-033　**索引**：#5023　**台账**：AR-085
> **派发角色**：守门人　**承接角色**：架构
> **粗评性质**：派单方自验（**非独立复核**；R11 必派 SL-QA-126 由测试/质量产出）
> **粗评时间**：2026-12-18
> **依据**：派单 §一~§四、交付件 §一~§三 + 守门人独立复跑反例自证

---

## 一、受理检查

| 项 | 结果 | 证据 |
|---|---|---|
| 交付件落盘 | ✅ | `交付-SL-AR-033-409行使锚点守卫修订架构.md` 4261B / 22:37 |
| 三必答在位 | ✅ | §一修订内容 / §二取证 / §三边界 齐全 |
| 台账 AR-085 | ✅ | 已落（交付级记录） |
| 脚本 sha/行数 | ✅ | `3342128676a9…` / 945 行，与交付件声明一致 |
| TRIAL 锚点未覆盖 | ✅ | `oos_scorecard_full_r.json` sha `869f402a…` 未变 |
| config-sha 常量 | ✅ | `--print-config-sha` 实算 `4e6e6c93…` 一致 |
| 零越权声明 | ✅ | 未写库、未消耗 R3、未行使 #409、未改 LOCKED_CONFIG/期集/因子/门槛/口径 |

## 二、守门人独立亲核（非采信自述）

| 项 | 亲核方法 | 结果 |
|---|---|---|
| 真数据 TRIAL 复跑 | `python3 run_sl_ar006_oos_full_r.py --out-dir data/sl-ar006/_slqa126_verify`（独立目录，不覆盖 TRIAL 锚点） | **rc=0 / AR-067 比对 MATCH / 只读自证 True / h5 三期数值一致** ✅ |
| comparison_health 结构 | 直读复跑生成的 scorecard JSON `comparison_to_AR067` | status=MATCH / pollution=NONE / universe_evolution=EVOLVED（10 字段）/ new_periods=NEW_PERIODS_EXCLUDED / `_new_periods_excluded_from_anchor_check=["2026-11-20"]` ✅ |
| **反例拦截（fail-closed）** | 临时副本篡改锚点 11-13 ic -0.0517→-0.12925（×2.5）后复跑 | **rc=4 / AR-067 MISMATCH / note=POLLUTION_DETECTED / delta=0.0775** ✅（fail-closed 未失效） |
| 临时副本清理 | `rm` 临时脚本 + 两个临时目录 | 已清理，data/ 无残留 ✅ |

## 三、判据边界评估

- 修订四项（n ±10 通道 / 新增期显式登记 / summary 锚点期集外推 + 派生量宽通道 / comparison_health 四类）均只动 `compare_to_anchor` 比对逻辑 → 派单 §一「判据一字不动」满足。
- fail-closed 语义保留：锚点列集内污染（相对偏差 >0.5 或符号翻转）→ MISMATCH + rc=4 拦截（反例实证）。
- 期集演化通道（n ±10 / 逐期演化 / 派生量宽通道）放行留痕，不静默：新增期显式登记（2026-11-20）。
- **R11 必派**：守卫逻辑改动属「改判据相关代码」，R11 通过前 #409 重行使冻结。

## 四、粗评结论

**PASS（待 R11）**。交付件齐全、脚本 sha/config-sha/TRIAL 锚点一致、真数据 rc=0 MATCH、反例 rc=4 拦截成立。放行进入 R11 独立复核（SL-QA-126）。**不结案**——R11 PASS + gate 复裁后方可结案与重行使。

---

*策略线守门人 · 2026-12-18 · SL-AR-033 · 粗评 PASS（非独立复核，R11 SL-QA-126 待派）*
