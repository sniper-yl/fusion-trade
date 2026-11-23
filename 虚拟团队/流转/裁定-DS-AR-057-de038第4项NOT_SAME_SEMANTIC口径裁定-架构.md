# 裁定 · DS-AR-057 · de038 第 4 项 NOT_SAME_SEMANTIC 口径裁定（NOT_RUN 合规 + A 侧待修复）· 架构

> **裁定编号**：DS-AR-057（系统线·架构段）
> **承接角色**：架构（真独立会话，非 PM/测试/数据工程自兼、非子代理）
> **派单回合**：PM-436（台账）
> **裁定时点**：2026-11-22 09:3x
> **台账**：架构段自取 **AR-059**（前最大 AR-058；自检 `grep '^## 回合 AR-059'`=0 未撞号）
> **性质**：口径裁定（**不写库、不改代码、不派单**；NOT_RUN 合规裁定 + A 侧修复路径建议）
> **承接**：PM-436 §二（用户 09:29 指令「NOT_SAME_SEMANTIC 口径裁定----推进问题解决」，选项 A + 另立单修复 A 侧）
> **关联**：DS-DE-127（DE-153，de038 第 4 项取数修复）、DS-QA-055（C-5 建议）、DS-DE-130（A 侧修复派单，本裁定后另出）

---

## 〇、一句话说清裁定了什么

de038 第 4 项（信号一致性）当前 **NOT_RUN 合规**——A 侧 `realtime_daily_snapshot.signal_direction` 2728 行全 NULL（`r5_realtime_snapshot.py` L217 硬编码 None、未实现方向判定），B 侧 `signals.signal_type` 仅 11-02 的 14 行且值域 `{'hold'}`，两侧取值域不同义（`NOT_SAME_SEMANTIC`）。**不造数（R1）、不硬编码映射、不强行对拍**；NOT_RUN 是**如实状态**，不阻断 R5 闭环（其他项可先闭环、第 4 项等 A 侧修复后再跑）。**A 侧修复路径另立单**（DS-DE-130，本裁定后另出）。

---

## 一、事实核实（PM 亲核 + DS-DE-127 独立复跑）

| 侧 | 表.列 | 当前值域 | 行数 | 数据范围 |
|---|---|---|---|---|
| A | `store_sys_realtime.db.realtime_daily_snapshot.signal_direction` | `{NULL}` | 2728 | 全 NULL（`r5_realtime_snapshot.py` L217 硬编码 None） |
| B | `fusiontrader.db.signals.signal_type` | `{'hold'}` | 14 | 仅 11-02（16:27~17:10，sz.000001/sh.600000 各 7） |

**NOT_SAME_SEMANTIC**：两侧不是同一列名、不是同一取值集合（A 侧全 NULL、B 侧有离散值 `'hold'`）。

---

## 二、裁定内容

### 裁定项 1：de038 第 4 项当前 **NOT_RUN 合规**

**结论**：de038 第 4 项（信号一致性）在当前数据状态下 **NOT_RUN 合规**，如实标记、不造数（R1）。

**依据**：
- R1 禁造数：A 侧 `signal_direction` 全 NULL 是 `r5_realtime_snapshot.py` L217 硬编码 None 的结果，**不是"无信号"而是"未实现方向判定"**；在 A 侧未修复前强行对拍会因 A 侧全 NULL 而恒 0 可比对、无实质结论；
- NOT_RUN 是如实状态，不等于"该项达标"，也不阻断 R5 闭环（其他 6 项可先跑通、第 4 项等 A 侧修复后再跑）；
- DS-DE-127 已修复取数 SQL 列名（direction→signal_type），第 4 项逻辑可执行（不再崩 no such column）、四项均能产出，但跨源对拍在 A 侧全 NULL 下实际无实质结论。

**边界**：
- **NOT_RUN 合规 ≠ 第 4 项达标**：R5 闭环仍需 adj_factor 口径另链 + 第 1~4 项全 PASS + 另立 R11 + PM 粗评；
- **不造数**：不得在 A 侧全 NULL 下硬编码信号值、不得用 CASE WHEN 强行映射；
- **不阻断 R5**：第 4 项 NOT_RUN 不等于 R5 不可闭环，只是这单项不达标、等 A 侧修复后再跑。

### 裁定项 2：A 侧修复路径建议（归 DS-DE-130 实施）

**建议方向**（供 DS-DE-130 承接方参考，**本裁定不代答**）：

1. **signal_direction 应该是什么**：
   - 从语义看，`signal_direction` 应表示信号方向（如 `buy/sell/hold` 或 `long/short/neutral`）；
   - 从数据看，B 侧 `signal_type` 值域 `{'hold'}`（当前仅此一种）、A 侧应与之对齐或至少可比对；
   - **具体取值域和来源须由 DS-DE-130 承接方与架构确认后落地**（如从 signals 表读、或定义一套基于 close 涨跌的方向判定逻辑）。

2. **修复 r5_realtime_snapshot.py L217**：
   - 当前：`signal_direction = None`（硬编码）；
   - 修复方向：从 signals 表读当日信号、或定义方向判定逻辑、或从因子推导；
   - **禁造数**：当日无信号时保持 None（不填 `'hold'` 或其他默认值）。

3. **de038 第 4 项对拍逻辑**：
   - A 侧有值后，按 `a_sd != b_sd` 零容忍比对（不一致即 MISMATCH）；
   - NULL/NaN/空串跳过（双侧 NULL 跳过、单侧 NULL not_run）；
   - 值域映射口径（如 `hold` 对应 A 侧哪个值）须由架构/PM 明确后另立单落地（本裁定不代答）。

### 裁定项 3：B 侧信号覆盖现状（不影响本裁定）

B 侧 `signals` 表仅 11-02 的 14 行（sz.000001/sh.600000 各 7）、值域 `{'hold'}`，**信号系统当前覆盖面极小**（2 标的、1 交易日）。这不影响本裁定（第 4 项 NOT_RUN 合规），但需知悉：即使 A 侧修复后、B 侧信号覆盖面不变，第 4 项仍只能对拍 11-02 这一天的 2 标的（且 A 侧当日是否有值须先确认）。

---

## 三、影响范围

| 裁定项 | 影响范围 |
|---|---|
| 第 4 项 NOT_RUN 合规 | `de038_parity_check.py` 第 4 项 c_signals 当前如实标记 NOT_RUN、不阻断 R5 闭环 |
| A 侧修复路径建议 | 归 DS-DE-130 实施（改 `r5_realtime_snapshot.py` L217），本裁定不代答 |
| B 侧信号覆盖现状 | 当前仅 11-02 的 14 行，即使 A 侧修复后第 4 项仍只能对拍 11-02 这一天 |

---

## 四、硬边界声明

- **只出裁定**：未改 `de038_parity_check.py`、未改 `r5_realtime_snapshot.py`、不写库、不改交付件/复核报告原文（R11/R7）、不含 DS-AR-053/054/055 在途事项、不派单（DS-DE-130 由 PM 另出）
- **不判 gate1（0/23）、不触 OOS、不升 admission**（复签归守门人）、不起子代理、不改索引主表（PM 更新）
- **裁定 ≠ 可改表 ≠ 放行 ≠ R5 闭环 ≠ de038 出实测 ≠ DS-DE-108 结案 ≠ 升 admission**

---

## 五、依据链

- 用户 11-22 09:29 指令「NOT_SAME_SEMANTIC 口径裁定----推进问题解决」+ 选项 A + 另立单修复 A 侧
- DS-DE-127（DE-153）交付件 §一.4「值域映射核对（必做·不写库）→ NOT_SAME_SEMANTIC，停下报 PM」
- `data/dsde127/mapping_note.json`（NOT_SAME_SEMANTIC + STOP_AND_REPORT_PM + 四可/四不可）
- `scripts/r5_realtime_snapshot.py` L217（signal_direction 硬编码 None）
- 生产库 `signals`（8 列、14 行、值域 `{'hold'}`）+ 实时库 `realtime_daily_snapshot`（2728 行全 NULL）mode=ro 实测
- `复核报告-DS-QA-055` §二 C-5（建议另立单修第 4 项）
- 台账 PM-430/PM-433/PM-435/PM-436；`01-红线与约束.md` R1/R5/R7/R11

---

*架构独立裁定 · 2026-11-22 09:3x · DS-AR-057 / AR-059 · de038 第 4 项 NOT_RUN 合规 · A 侧修复路径另立单（DS-DE-130）· 不写库、不改代码、不派单、不判 gate、不触 OOS*