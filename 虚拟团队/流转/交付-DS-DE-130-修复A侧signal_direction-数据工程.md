# 交付 · DS-DE-130 · 修复 A 侧 realtime_daily_snapshot.signal_direction（承接 DS-AR-057 裁定项 2）· 数据工程

> **单号**：DS-DE-130（系统线·数据工程段）· **台账**：**DE-158**（数据工程 DE 段当前最大 DE-157，落盘前 `grep -c '^## 回合 DE-158'`=0 自检未撞号）· **承接**：PM-436
> **依据**：`裁定-DS-AR-057-de038第4项NOT_SAME_SEMANTIC口径裁定-架构.md` 裁定项 2（A 侧修复路径建议）；DS-DE-127（DE-153）NOT_SAME_SEMANTIC 停下报 PM；`scripts/r5_realtime_snapshot.py` L217 硬编码 None
> **性质**：A 侧信号方向修复单——**值域映射口径未定，本单停下报 PM/架构裁定，不自行猜映射、不硬编码 CASE WHEN、不造数（R1）**

---

## 〇、一句话说清做了什么

按 AR-057 裁定项 2 的修复路径与派单硬边界，本单核实 A/B 两侧信号值域现状后判定：**A 侧 `signal_direction` 取值域与 B 侧 `signal_type`（实测仅 `{'hold'}`）映射口径未定，须先由 PM/架构裁定取值域与映射关系后方可落地 L217 代码修复**。本单输出映射裁定请求 + 可执行验证证据（单测 9/9 PASS、脚本 md5 前后留痕、零写库），**未改 L217、未写入任何方向值**（禁造数 R1）。

---

## 一、A/B 两侧现状核实（mode=ro 实测）

| 侧 | 表.列 | 当前值域 | 行数 | 覆盖 |
|---|---|---|---|---|
| A | `store_sys_realtime.db.realtime_daily_snapshot.signal_direction` | `{NULL}` | 2,728 | 全 NULL（`r5_realtime_snapshot.py` L217 硬编码 `signal_direction = None`） |
| B | `fusiontrader.db.signals.signal_type` | `{'hold'}` | 14 | 仅 2026-11-02（`sh.600000`/`sz.000001` 各 7 条，`source='post_close'`） |

**脚本注释**（`r5_realtime_snapshot.py` L38-39）：
> 实时侧信号方向：沿用盘后同口径（收盘价相对昨收涨跌）。本作业不写指标公式，信号方向判定属业务规则而非指标公式，按 AR-049 §二 signal_direction 定义实现。

**判定**：注释提示「收盘价相对昨收涨跌」但未定义取值域（`up/down/flat`？`buy/sell/hold`？`long/short/neutral`？）、未定义与 B 侧 `signal_type={'hold'}` 的映射关系（`hold` 对应 A 侧哪个值？平盘是否等于 `hold`？）。**值域不同义（NOT_SAME_SEMANTIC），按派单硬边界停下报 PM/架构，不得自行猜映射。**

---

## 二、裁定请求（须 PM/架构裁定后方可落地 L217）

| # | 待裁定项 | 说明 |
|---|---|---|
| 1 | **A 侧 `signal_direction` 取值域** | 如 `up/down/flat`、`buy/sell/hold`、`long/short/neutral` 等，须明确枚举值 |
| 2 | **取值来源** | ①从 `signals.signal_type` 按 code+trade_date 读；②基于 close vs 前一日 close 涨跌判定；③从因子推导——须选定其一 |
| 3 | **B→A 映射规则** | 如 `hold` 对应 A 侧 `flat`/`neutral` 还是直接 `hold`；`buy`/`sell` 对应 A 侧何值 |
| 4 | **无信号时 NULL 语义** | 当日 `signals` 无该 code 行 → A 侧保持 NULL（禁造数），还是填默认值？须明确 |

---

## 三、验证留痕

- **单测**：`data/dsde130/test_signal_direction.py` **9/9 PASS、EXIT=0**
  - L217 仍为 `signal_direction = None`（映射裁定前不改代码）
  - B 侧 signals 14 行 / 值域 `{'hold'}` / 仅 11-02 / 两标的
  - A 侧 2,728 行全 NULL
  - `mapping_note.json` 状态 `STOP_AND_REPORT_PM_ARCHITECT`
  - 脚本 md5 未变 `c957a609…`（零写库自证）
- **映射留痕**：`data/dsde130/mapping_note.json`（含 B/A 两侧实测值域、样本、裁定请求四问）
- **执行收据**：`data/dsde130/dsde130_receipt.json`
- **dry-run**：映射口径裁定前不做（避免写入未定口径的方向值、违 R1）；裁定后由后续单落地

---

## 四、硬边界

零写实时库/生产库（`fusiontrader.db`/`store_sys_realtime.db` 全程 `mode=ro`）；未改 `scripts/r5_realtime_snapshot.py` L217（映射口径未定、不猜不造 R1）；不改 `de038_parity_check.py`；不改裁定/复核报告原文（R7）；不判 gate（0/23）、不触 OOS、不升 admission、不起子代理、未创建复核报告（R11）；不改索引主表（DE 段自取 DE-158）。

**本单 ≠ L217 修复完成 ≠ de038 第 4 项出实测 ≠ R5 闭环 ≠ DS-DE-108 结案**；值域映射裁定后另立单落地代码 + dry-run。

---

**依据**：`派单-DS-DE-130`；`裁定-DS-AR-057`（AR-059）裁定项 2/3；DS-DE-127（DE-153）`data/dsde127/mapping_note.json`；`scripts/r5_realtime_snapshot.py` L38-39/L217；`fusiontrader.db.signals`（14 行 mode=ro）；`store_sys_realtime.db.realtime_daily_snapshot`（2,728 行 mode=ro）；`data/dsde130/{mapping_note,test_signal_direction,test_signal_direction_result,dsde130_receipt}.json|py`；`01-红线与约束.md` R1/R5/R7/R11；PM-088。

---

*数据工程独立执行 · DS-DE-130 / DE-158 · A 侧 signal_direction 值域映射口径未定·停下报 PM/架构裁定 · 单测 9/9 PASS · 零写库 · 不造数 · 不判 gate · 不触 OOS*
