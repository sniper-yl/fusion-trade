# 派单：SL-QA-126 · #409 行使锚点守卫修订独立复核（SL-AR-033 R11）· 测试/质量

> **单号**：SL-QA-126　**索引**：#5024　**台账回合**：AR-086（本回合新立）
> **派发角色**：守门人（策略线）　**承接角色**：测试/质量（QA）
> **任务性质**：R11 独立复核（对 SL-AR-033 守卫逻辑改动做独立取证，**不采信守门人粗评与架构自述**）
> **立单时间**：2026-12-18　**优先级**：P0（#409 重行使准入硬闸）

---

## §零 前置状态核实确认

- [x] 白名单检查：SL-QA-126 不在白名单，无需三读一核
- [x] 索引已读：#5023 SL-AR-033 交付件 22:37 已落；守门人粗评 PASS（待 R11）
- [x] 台账最新回合已读：AR-085（SL-AR-033 派单）、AR-084（SL-AR-032 结案）
- [x] 交付件/脚本 mtime：`交付-SL-AR-033-409行使锚点守卫修订架构.md` 4261B/22:37；脚本 `33421286…`/945 行
- [x] 三源一致性确认：☑ 一致
- [x] pre_dispatch_check.sh SL-QA-126 已过闸
- [x] **派单人确认**：守门人粗评 PASS 后派 R11，不代复核结论。

## §一 复核对象

`data/sl-ar006/run_sl_ar006_oos_full_r.py` 的 `compare_to_anchor`（:529-677）守卫修订（SL-AR-033），交付件 `虚拟团队/流转/交付-SL-AR-033-409行使锚点守卫修订架构.md`。

## §二 必答（独立复核三必答）

1. **① 复核什么**：按 §三 A1–A8 逐项独立复跑 + 红线 R1–R11 逐条裁定，给出 PASS / PASS_WITH_CAVEAT / FAIL 结论。
2. **② 证据在哪**：每项须有执行层客观值（复跑 rc / status / 字段值 / sha），不采信架构自述或守门人粗评。
3. **③ 风险与边界**：任何判据被改动、fail-closed 失效、静默排除新增期 → FAIL 打回；R3 未消耗确认。

## §三 复核清单（A1–A8 全部必做）

| # | 项 | 判据 |
|---|---|---|
| A1 | 脚本 sha / 行数 | `3342128676a9516e6d692817bcbaf06cc82432bcff9d2fc3bad0419ce159a881` / 945 行 |
| A2 | config-sha 锁死 | `--print-config-sha` 实算 `4e6e6c936e210795d716bf704b33fb0efdd56fee593f3e5c3d3e603a831095a7`；LOCKED_CONFIG / 期集 / 因子 / 门槛 / 口径一字未动（对照 SL-AR-032 裁定与派单 §一） |
| A3 | TRIAL 锚点未覆盖 | `data/sl-ar006/oos_scorecard_full_r.json` sha `869f402a…` 未变 |
| A4 | 真数据 TRIAL 复跑 | 独立 out-dir 复跑 → rc=0 / AR-067 比对 MATCH / 只读自证 True / h5 三期数值与 12-18 实算一致 |
| A5 | comparison_health 结构 | status=MATCH / pollution=NONE / universe_evolution 标记 / new_periods 显式登记 / `_new_periods_excluded_from_anchor_check=["2026-11-20"]`（不静默、不进分母） |
| A6 | 反例拦截（fail-closed） | 篡改锚点列集内 ic（如 ×2.5 或翻号）→ MISMATCH + rc=4 + POLLUTION_DETECTED；不得放行 |
| A7 | n 演化通道边界 | 锚点 n=None 跳过；整数 n ±10 内 EVOLVED、超 ±10 fail（构造反例验证） |
| A8 | 派生量宽通道边界 | icir/t 在 2→3 期演化下 DERIVED_REL_TOL=10 内 EVOLVED；越 10× 或翻号 fail（构造反例验证） |

## §四 红线逐条裁定（R1–R11，逐条给 PASS/FAIL + 证据）

重点：R1 判据口径锁死（config-sha 一致）、R3 一次性判定权未消耗（本复核全程 TRIAL/副本、不跑 OFFICIAL confirm）、R7 复权口径无第三套、R11 独立复核本身成立。

## §五 边界（零越权）

- 全程 mode=ro 只读库；**禁止跑 `--official --confirm-execute`**（R3 消耗由守门人在 gate 通过后亲自执行）
- 不写库、不改 LOCKED_CONFIG / 期集 / 因子 / 门槛 / 口径
- 临时副本取证只放 `data/sl-ar006/_*` 或 `/tmp`，结案同批删除
- 复核报告落 `虚拟团队/流转/`，不碰 #5023/#409 索引（守门人维护）

## §六 交付物

1. 复核报告 `虚拟团队/流转/复核-SL-QA-126-SL-AR-033守卫修订独立复核-测试质量.md`（三必答 + A1–A8 逐项证据 + R1–R11 裁定 + 结论 + 交付件/报告 mtime）
2. 取证产物（如独立 out-dir 复跑 JSON）落 `data/sl-ar006/_qa126_*/`，结案同批清理
3. DONE 回执按 oneshot 通道规则落位

## §七 结论分档

- **PASS**：A1–A8 全过 + R1–R11 全过 → 守门人 gate 复裁 → 结案 → 重行使 #409
- **PASS_WITH_CAVEAT**：非阻断观察项登记，不影响结案
- **FAIL**：任一项判据不满足或红线 FAIL → 打回架构补完（退回 dev 阶段按流程走）

## §八 Git 结案提交锁定

### ① 归属线：策略线（SL-*，结案人=守门人）
### ② 预取编号：本线最大号 SL-AR-033（#5023）→ 预取 SL-QA-126（#5024，台账 AR-086）
### ③ 结案判据：复核报告落盘 + A1–A8/R1–R11 全过 + 守门人 gate 复裁
### ④ 交付物边界：同 §六；点名 add，禁 git add ./-A

---

*策略线守门人 · 2026-12-18 · SL-QA-126*
