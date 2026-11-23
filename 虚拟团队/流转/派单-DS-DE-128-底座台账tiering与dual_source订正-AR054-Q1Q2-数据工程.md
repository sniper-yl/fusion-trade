# 派单 DS-DE-128 · 底座台账 tiering/dual_source 订正（承接 DS-AR-054 Q1+Q2）

> **编号**：DS-DE-128（系统线·数据工程段）
> **任务性质**：实施单（承接架构裁定 DS-AR-054 Q1+Q2，纯改台账 JSON，不写业务库）
> **承接角色**：数据工程（真独立会话）
> **派单回合**：PM-431（台账）
> **前置自证**：DE 段前最大 DS-DE-127 → 128，全库 `grep 'DS-DE-128'`=0、`pre_dispatch_check.sh DS-DE-128` EXIT=0；**编号由 PM 统一分配**（§五.2）
> **依据**：`裁定-DS-AR-054-DSQA050051遗留口径裁定-架构.md`（Q1、Q2 逐字目标文本）；台账 AR-056；`data/底座-数据资产台账.json`（DA-CMN-02/06/STR-18 tiering、DA-CMN-12 三字段）；`01-红线与约束.md` R7/R11。

---

## 〇、一句话说清要干什么

架构 DS-AR-054 已裁定：Q1 把 iFinD 从「入库前 A 类互验」移出，改为「入库前真正独立外部源互验 + 事后抽查 iFinD」；Q2 把 DA-CMN-12 概念板块从「事实型免双源」改判「加工型·主观派生」，改为 P2/P3 抽样校验。你只负责把这两份裁定的**逐字目标文本**写进 `data/底座-数据资产台账.json` 的对应字段，**不改任何业务库表、不改脚本**。

---

## 一、前置状态核实表（必填）

| 项 | 当前状态（PM 核实） |
|---|---|
| 底座台账文件 | `data/底座-数据资产台账.json`（顶层键 `meta` + `assets`），DA-CMN-02/06/STR-18 tiering 仍为旧文本「入库前iFinD(A类独立)抽样互验」；DA-CMN-12 仍为「免双源(PM-015)·内部对拍… / 事实型(概念板块(客观分类标签))」 |
| Q1 裁定目标文本 | 见 AR-054 §一 Q1「逐字目标文本」表（3 data_id × tiering + dual_source） |
| Q2 裁定目标文本 | 见 AR-054 §一 Q2「目标文本」表（classification / tiering / dual_source） + 语义张力注记 |
| PM 独立复跑 | 我已实测底座台账当前值与 Q1/Q2 旧文本一致，订正后需与目标文本逐字吻合 |

---

## 二、任务块

### 块 A（必做·Q1）：DA-CMN-02/06/STR-18 tiering + dual_source 订正

**订正范围**：3 个 data_id × 2 字段（tiering / dual_source），共 6 处修改。

**动作**：按 AR-054 Q1「逐字目标文本」逐字替换：
- `tiering`：把「入库前iFinD(A类独立)抽样互验」改为「入库前A类独立互验(真正独立外部源:交易所官网/CNINFO原文/付费独立源)」，其余保留。
- `dual_source`：把 iFinD 从「入库前」位移出，改为「iFinD(A类独立·仅抽样)仅作事后P2/P3抽查，**不作入库前互验**」；入库前 A 类独立互验由 P1 自建 + 真正独立外部源 承担。

**验收**：3 个 data_id 的 tiering/dual_source 与 AR-054 Q1 目标文本逐字一致（可用 Python 加载 JSON 后按 data_id 逐字比对）。

### 块 B（必做·Q2）：DA-CMN-12 classification / tiering / dual_source 订正 + 追加语义张力注记

**动作**：按 AR-054 Q2「目标文本」表替换 DA-CMN-12 的三字段：
- `classification` → 「加工型·主观派生（概念板块成员算法依赖数据源）」
- `tiering` → 「P2/P3 抽样校验(iFinD/东财/tdx)·免入库前 A 类互验」
- `dual_source` → 在原统计产物（东财 531/tdx 268/matched 193/only_local 75/only_em 334）基础上追加注记：「历史双源对拍产物（东财 vs tdx，2026-11-11，匹配率 36%）→ 不等于本次校验阶梯（免入库前 A 类 互验，P2/P3 抽样校验）；概念板块成员高度依赖数据源算法，匹配率低属口径差异非数据错误」

**验收**：三字段与 AR-054 Q2 目标文本逐字一致，语义张力注记原文保留。

### 块 C（不做·边界声明）

- 本单**不改** `scripts/` 任何脚本、**不写**任何业务库表（包括 `stock_daily`/`adj_factor` 等）、**不改** `scripts/dsde118_disclosure_scheduler.py`（那是 Q3+Q4 的 DS-DE-129 事）、不改裁定/复核报告原文（R7）。
- Q1/Q2 的 accessment 复签权归守门人，本单不代签；Q3/Q4/Q5 的实施归 DS-DE-129/触发式任务，本单不涉。

---

## 三、硬边界

- **零写业务库**：仅改 `data/底座-数据资产台账.json` 中 DA-CMN-02/06/STR-18/DA-CMN-12 四条目的 tiering/classification/dual_source 字段。
- **R7 只增不改**：台账 JSON 中未订正的其余字段原值不动；不改裁定文件、复核报告、规范、清单原文。
- 不改脚本，不改计划任务，不判 gate（0/23），不触 OOS，不升 admission，不起子代理，不改索引主表（DE 段回合自取）。

---

## 四、交付物与落点

1. `虚拟团队/流转/交付-DS-DE-128-底座台账tiering与dual_source订正-AR054-Q1Q2-数据工程.md`：订正前后逐字对比 + 自证脚本（加载 JSON、按 data_id 字段逐字比对、输出 PASS/FAIL）。
2. `data/底座-数据资产台账.json`：四条目的 tiering/classification/dual_source 已改写（保留原文件备份可回滚，如 `底座-数据资产台账.json.bak-20261122-PM431`）。
3. 台账 DE 段自取回合号（前最大 DE-148 → 149），**不改索引主表**。

---

## 五、验收口径（PM 粗评）

- **数据到位**：DA-CMN-02/06/STR-18 tiering/dual_source 与 AR-054 Q1 逐字目标文本一致；DA-CMN-12 三字段与 Q2 逐字一致且语义张力注记原文保留；自证脚本 PASS。
- **下游可用**：台账订正后守门人可据此口径复签 admission、抽查/对拍按新口径执行（下游实施归各自单）。

> 📌 可直接复制转发的提示词见 PM 会话正文，本文件只留占位注记；承接角色按会话正文提示词执行。
