# 派单 · DS-AR-058 · A 侧 signal_direction 映射口径裁定（承接 DS-AR-057 裁定项 2）· 架构

> **编号**：DS-AR-058（系统线·架构段）
> **任务性质**：新派单（口径裁定，承接 DS-AR-057 裁定项 2 A 侧修复路径）
> **承接角色**：架构（真独立会话，非 PM/测试/数据工程自兼、非子代理）
> **派单回合**：PM-438（台账）
> **前置自证**：AR 段前最大 DS-AR-057 → 058，全库 `grep 'DS-AR-058'`=0；**编号由 PM 统一分配**（§五.2）
> **依据**：`裁定-DS-AR-057-de038第4项NOT_SAME_SEMANTIC口径裁定-架构.md`（裁定项 2 A 侧修复路径建议）；DS-DE-127（DE-153）`data/dsde127/mapping_note.json`；`交付-DS-DE-130-修复A侧signal_direction-数据工程.md`（映射裁定请求四问）；`scripts/r5_realtime_snapshot.py` L217 硬编码 None；台账 PM-437、AR-060（预计）；`01-红线与约束.md` R7/R11。

---

## 〇、一句话说清要干什么

A 侧 `realtime_daily_snapshot.signal_direction` 当前 2728 行全 NULL（L217 硬编码 None），B 侧 `signals.signal_type` 仅 11-02 的 14 行、值域 `{'hold'}`。**你要裁定 A 侧 `signal_direction` 的映射口径（四个待裁定项）**，让数据工程后续可落地 L217 代码修复、使 de038 第 4 项能真实跑信号对拍。**只出裁定、不写库、不改代码。**

---

## 一、前置状态核实表（必填）

| 核查项 | 当前状态（PM 核实） |
|---|---|
| A 侧 | `store_sys_realtime.db.realtime_daily_snapshot.signal_direction`：2728 行全 NULL（L217 硬编码 None） |
| B 侧 | `fusiontrader.db.signals.signal_type`：14 行全 11-02、值域 `{'hold'}`、覆盖 sz.000001/sh.600000 |
| de038 第 4 项 | NOT_RUN 合规（DS-AR-057 裁定项 1），A 侧修复后再跑 |
| 映射裁定请求 | `data/dsde130/mapping_note.json` 已输出四个待裁定项（DS-DE-130 交付件） |

---

## 二、任务块

### 块 A（必做·口径裁定）：A 侧 signal_direction 映射口径裁定

**四个待裁定项**（来自 `data/dsde130/mapping_note.json`）：

| # | 待裁定项 | 当前状况 | 要求 |
|---|---|---|---|
| 1 | **A 侧 `signal_direction` 取值域** | 未定义（注释仅提示「收盘价相对昨收涨跌」） | 裁定枚举值，如 `up/down/flat`、`buy/sell/hold`、`long/short/neutral` 等 |
| 2 | **取值来源** | 未定义 | 三选一：①从 `signals.signal_type` 按 code+trade_date 读；②基于 close vs 前一日 close 涨跌判定；③从因子推导 |
| 3 | **B→A 映射规则** | 未定义 | 如 `hold` 对应 A 侧 `flat/neutral/hold`？`buy/sell` 对应 A 侧何值？须定义完整映射表 |
| 4 | **无信号时 NULL 语义** | 未定义 | 当日 `signals` 无该 code 行 → A 侧保持 NULL（禁造数 R1）还是填默认值？须明确 |

**动作**：
- 四项逐项裁定，给出明确取值域、来源、映射规则、NULL 语义
- 裁定原则：与 B 侧 `signals.signal_type` 值域对齐（当前仅 `{'hold'}`），但应兼顾未来 B 侧信号覆盖扩大后的通用性
- **禁造数**：无信号时保持 NULL，不得填默认值伪造信号

**验收**：四项裁定均明确、无歧义、数据工程可据此落地 L217 代码修复。

### 块 B（必做·口径裁定留痕）

- 裁定文件本身即留痕，R7 只增不改，不改 `de038_parity_check.py`（那是 DS-DE-127 事）、不改 `r5_realtime_snapshot.py`（那是 DS-DE-130 落地单的事）
- 裁定后 **不派单落地代码**（数据工程另立单 DS-DE-13x 落地 L217 + dry-run 验证）

### 块 C（不做·边界声明）

- 本单**不改任何代码**（L217 由数据工程另立单落地）；**不写库**；**不派单落地代码**（数据工程自行派）
- 不改抽查源四常量/PM-088/计划任务；不判 gate（0/23）、不触 OOS、不升 admission、不起子代理、不改索引主表（PM 更新）

---

## 三、硬边界

- **只出裁定**：不写库、不改代码、不派单落地代码（数据工程另立单）
- **R7 只增不改**：不改裁定/复核报告原文、不改交付件原文
- **不造数**：无信号时保持 NULL，不得填默认值
- **不擅自映射**：映射规则由架构裁定，数据工程据此落实，不得自行定口径
- 不判 gate（0/23）、不触 OOS、不升 admission、不起子代理、不改索引主表（PM 更新）
- **裁定 ≠ 可改表 ≠ 放行 ≠ R5 闭环 ≠ de038 出实测 ≠ DS-DE-108 结案 ≠ 升 admission**

---

## 四、交付物与落点

1. `虚拟团队/流转/裁定-DS-AR-058-A侧signal_direction映射口径-架构.md`：四项裁定逐项给出（取值域、来源、映射规则、NULL 语义）、依据、边界
2. 台账 AR 段自取回合号（前最大 AR-059 → 060，预计），**不改索引主表**（PM 更新）

---

## 五、验收口径（PM 粗评）

- **裁定到位**：四项均明确给出、无歧义、数据工程可据此落地 L217 代码修复
- **禁造数**：无信号时保持 NULL，不得填默认值
- **边界**：只出裁定、不写库、不改代码

> 📌 可直接复制转发的提示词见 PM 会话正文，本文件只留占位注记；承接角色按会话正文提示词执行。