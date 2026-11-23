# 交付 · DS-DE-128 · 底座台账 tiering/dual_source 订正（承接 AR-054 Q1+Q2）· 数据工程

> **署名**：数据工程 **真独立会话**（非 PM / 架构 / 测试自兼、非子代理）
> **任务性质**：实施单（承接架构裁定 DS-AR-054 Q1+Q2，**纯改台账 JSON，不写业务库**）
> **承接角色**：数据工程
> **派单回合**：PM-431（台账）
> **交付时点**：2026-11-22 09:0x
> **台账**：数据工程段自取 **DE-154**（落盘前 `grep -c '^## 回合 DE-154'`=0 自检未撞号；**注**：派单 §四 写「前最大 DE-148 → 149」系派单时点口径——DE-149/150/151/152/153 已被 SL-DE-119/SL-DE-118 R7/DS-DE-125/DS-DE-126/DS-DE-127 占用，按"只增不复用"顺延至 DE-154）
> **取证/留痕目录**：`data/dsde128/`

---

## 〇、一句话说清做了什么

按 AR-054 Q1 把 `DA-CMN-02/06/STR-18` 三族的 `tiering`/`dual_source` 改写成「入库前 A 类独立互验=真正独立外部源；iFinD 仅作事后 P2/P3 抽查、**不作入库前互验**」；按 Q2 把 `DA-CMN-12` 改判「加工型·主观派生」、三字段（classification/tiering/dual_source）改写并在 dual_source 保留原 14 项统计键的基础上追加语义张力注记。**全程只改 `data/底座-数据资产台账.json` 四条目的指定字段，零写业务库、不改脚本、不改裁定/复核报告原文（R7）。逐字自证 16/16 PASS。**

---

## 一、块 A（Q1）：DA-CMN-02/06/STR-18 tiering + dual_source 订正（6 处）

**改前→改后逐字对比**（三族同口径，`classification` 保持不变）：

| 字段 | 原文（违背，含「入库前 iFinD」） | 改后（AR-054 Q1 目标文本） |
|---|---|---|
| `tiering` | `P1自建管道为主源+入库前iFinD(A类独立)抽样互验+事后P2/P3抽查` | `P1自建管道为主源+入库前A类独立互验(真正独立外部源:交易所官网/CNINFO原文/付费独立源)+事后P2/P3抽查(iFinD/NeoData/通达信MCP)` |
| `dual_source` | `第二源iFinD(A类独立·同花顺自有源·受并发限仅抽样,§22.6)；NeoData(B类疑同源)/通达信MCP(B类待判)仅事后P2/P3抽查不作入库前互验；非双网络源全量互验` | `iFinD(A类独立·仅抽样)仅作事后P2/P3抽查，不作入库前互验；入库前A类独立互验由P1自建+真正独立外部源(交易所官网/CNINFO原文/付费独立源)承担；NeoData(B类疑同源)/通达信MCP(B类待判)仅事后P2/P3抽查` |

- `DA-CMN-02`（复权因子）/`DA-CMN-06`（流通市值）/`DA-STR-18`（涨跌停板池）三条目各改 2 字段，共 6 处。
- `classification="加工型·可本地派生"` 三条目**保持不变**（AR-054 Q1 明确无需订正，已断言校验未动）。

---

## 二、块 B（Q2）：DA-CMN-12 概念板块改判「加工型·主观派生」

**改前→改后逐字对比**：

| 字段 | 原文 | 改后（AR-054 Q2 目标文本） |
|---|---|---|
| `classification` | `事实型(概念板块(客观分类标签))` | `加工型·主观派生（概念板块成员算法依赖数据源）` |
| `tiering` | `免双源(PM-015)·内部对拍·§22.5不适用网络第二源` | `P2/P3 抽样校验(iFinD/东财/tdx)·免入库前 A 类互验` |
| `dual_source` | 原统计对象（`primary=eastmoney/531 块`、`supplement=tdx_local/268 块`、`matched=193`、`only_local=75`、`only_em=334`、`measured_at=2026-11-11` 等 14 键） | **保留原 14 键不动** + 新增 `annotation_q2` 键：`【注记】历史双源对拍产物（东财 vs tdx，2026-11-11，匹配率 36%）→ 不等于 本次校验阶梯（免入库前 A 类互验，P2/P3 抽样校验）；概念板块成员高度依赖数据源算法，匹配率低属口径差异非数据错误` |

**注：DA-CMN-12 `dual_source` 为嵌套对象（14 键统计产物，非纯字符串）**，按 Q2「在原统计产物基础上追加注记」要求，采用「浅拷贝原对象 + 追加 `annotation_q2` 子键」方式改写，**原 14 项统计键逐值保留**（已断言校验），注记以独立子键追加、不涂改原统计值。

---

## 三、逐字自证（块 C）

`data/dsde128/verify_dsde128.py` 独立复跑 `EXIT=0`、**16/16 PASS**（结果 `verify_dsde128_result.json`）：
- Q1：3 族 ×（tiering 逐字 + dual_source 逐字 + classification 未动 + 无残留旧 iFinD 入库前措辞）= 12 PASS
- Q2：classification 逐字 + tiering 逐字 + annotation_q2 逐字 + 原 14 统计键全保留 = 4 PASS

复跑命令：`"C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe" data/dsde128/verify_dsde128.py`

**JSON md5 前后**：
| 版本 | md5 |
|---|---|
| 改前备份 `底座-数据资产台账.json.bak-20261122-PM431` | `4b66b9c6452415822e607c6b87a1a622` |
| 改后 `底座-数据资产台账.json` | `99053cb77d5c59763f914f09e3bc4cd2` |

---

## 四、硬边界遵守（R7 / 不越权）

- **零写业务库**：仅改 `data/底座-数据资产台账.json` 四条目的 tiering/classification/dual_source 字段；未写 `stock_daily`/`adj_factor` 等任何业务库表。
- **R7 只增不改**：台账 JSON 未订正的其余字段原值不动；DA-CMN-12 dual_source 原 14 统计键逐值保留、仅追加注记子键；未改裁定文件、复核报告、规范、清单原文。
- **不改脚本**：`scripts/dsde118_disclosure_scheduler.py`（Q3+Q4 归 DS-DE-129）未动、未改任何计划任务。
- **不越权复签**：Q1/Q2 的 admission 复签权归守门人，本单不代签（DA-CMN-12 现状未 admitted、不涉复签）；Q3/Q4/Q5 实施归 DS-DE-129/触发式任务，本单不涉。
- 不判 gate（0/23）、不触 OOS、不升 admission、不起子代理、不改索引主表（台账 DE 段自取 DE-154）。
- 本单 ≠ admission 复签 ≠ Q3/Q4 脚本改造达标 ≠ R5 闭环 ≠ DS-DE-108 结案；订正后守门人可据此新口径复签、抽查/对拍按新口径执行（下游实施归各自单）。

---

## 五、交付物与落点

1. `data/底座-数据资产台账.json`：四条目 tiering/classification/dual_source 已改写；原文件备份 `data/底座-数据资产台账.json.bak-20261122-PM431` 可回滚。
2. `data/dsde128/`：`verify_dsde128.py`（逐字自证脚本）+ `verify_dsde128_result.json`（16/16 PASS）。
3. 本交付件。
4. 台账 DE 段自取 DE-154，不改索引主表。

---

## 六、依据清单

- 派单 `派单-DS-DE-128-底座台账tiering与dual_source订正-AR054-Q1Q2-数据工程.md`（块 A/块 B/块 C/硬边界）
- 裁定 `裁定-DS-AR-054` §二 Q1「逐字目标文本」表（3 data_id × tiering/dual_source）+ §二 Q2「目标文本」表（classification/tiering/dual_source + 语义张力注记）
- `data/底座-数据资产台账.json`（DA-CMN-02/06/STR-18/DA-CMN-12 改前值）
- 台账 PM-431（拆 DS-DE-128/129 两单，本单承接 Q1+Q2）
- `01-红线与约束.md` R7/R11

---

*数据工程真独立会话 · 2026-11-22 09:0x · DS-DE-128 / DE-154 · 底座台账 tiering/dual_source 订正（AR-054 Q1+Q2）· 零写业务库 · 逐字自证 16/16 PASS*
