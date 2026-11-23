# 交付 · DS-DE-132 · QA-061 W-1 交叉匹配修正 + DE-127 mapping_note 勘误（清尾单）· 数据工程

> **单号**：DS-DE-132（系统线·数据工程段）· **台账**：**DE-160**（DE 段前最大 DE-159，落盘前 `grep -c '^## 回合 DE-160'`=0 自检未撞号）· **承接**：PM-440
> **依据**：`复核报告-DS-QA-061` W-1（gbbq 双源交叉覆盖率虚高）；`复核报告-DS-QA-057` C-1（mapping_note.json 留痕与源码不一致）；`01-红线与约束.md` R7/R11
> **性质**：清尾单——修 `crosscheck_gbbq` 匹配缺陷（前导零 + 时滞分类）+ R7 勘误 `DE-127 mapping_note.json` 留痕

---

## 〇、一句话说清做了什么

QA-061 W-1 指出 gbbq「双源交叉」有效覆盖仅 29/76，但交付未披露覆盖率（表述虚高）；QA-057 C-1 指出 `mapping_note.json` 的 `blockA_column_fix.after` 声称 `WHERE ts=?` 但实际源码无过滤。本单修两处：**①修 `crosscheck_gbbq` 匹配逻辑（`dtype=str` + 前导零补齐 + 时滞分类）+ 重跑 76 事件分类；②R7 追加勘误注记到 `交付-DS-DE-127` §1.2 后 + 新增 `blockA_column_fix_correction.json`**，原文一字未动。

---

## 一、块 A：修 crosscheck_gbbq 匹配 + 刷新 gbbq 导出 + 重跑

### 1.1 问题诊断（QA-061 W-1）

| 问题 | 根因 | 影响 |
|---|---|---|
| 前导零匹配缺陷 | `pd.read_csv` 默认 int 化 code 列（`000001` → `1`），`str.zfill(6)` 后仍 `1 ≠ 000001` | 47 条 miss 虚高 |
| 文件时滞 36 条 | gbbq.csv 止于 `2026-11-13`，11-14~11-20 事件物理不可交叉 | 36 条应标 `EX_NO_GBBQ_FILE`，非 `TRUE_MISS` |
| 真 miss 11 条 | 窗口内（`ex_date ≤ 11-13`）gbbq ±3 日 `category=1` 无记录 | 成因待 DE 澄清（记录日偏移 / 事件类型标记差异） |

### 1.2 修复方案（`data/dsde132/crosscheck_gbbq_fixed.py`）

| 修复项 | 改前 | 改后 |
|---|---|---|
| gbbq.csv 读取 | `pd.read_csv(GBBQ_CSV)` 默认 int 化 | `pd.read_csv(GBBQ_CSV, dtype={"code": str, "datetime": int})` |
| 前导零补齐 | `df["code"].astype(str)`（int 1 → `'1'`） | `df["code"].str.zfill(6)`（→ `'000001'`） |
| 时滞分类 | 无（全部计入 `misses`） | `ex_date > gbbq_last_date` → `EX_NO_GBBQ_FILE` |
| 真 miss 定义 | 无 | 仅 `ex_date ≤ gbbq_last_date` 且 ±3 日无 `category=1` hit → `TRUE_MISS` |

### 1.3 重跑结果（76 事件分类）

| 分类 | 数量 | 说明 |
|---|---|---|
| **OK**（gbbq ±3d hit） | **29/76（38.2%）** | 有效覆盖率 |
| **EX_NO_GBBQ_FILE**（时滞） | **36/76** | 11-16~11-20 事件，gbbq 文件止于 11-13，物理不可交叉 |
| **TRUE_MISS**（窗口内无 hit） | **11/76** | 11-12/11-13 的 11 条，gbbq ±3d category=1 零记录 |

**TRUE_MISS 11 条明细**：

| code | ex_date | 备注 |
|---|---|---|
| sh.603998 | 11-12 | gbbq ±3d category=1 无记录 |
| sh.688777 | 11-12 | 同上 |
| sz.301282 | 11-12 | 同上 |
| sz.301559 | 11-12 | 同上 |
| sz.301608 | 11-12 | 同上 |
| sh.600392 | 11-13 | 同上 |
| sh.601128 | 11-13 | 同上 |
| sh.603444 | 11-13 | 同上 |
| sz.000426 | 11-13 | 同上 |
| sz.002091 | 11-13 | 同上 |
| sz.300972 | 11-13 | 同上 |

**gbbq.csv 文件现状**：止于 `2026-11-13`，**本单未刷新 gbbq 导出**（TDX 本地文件无更新信号，标注时滞，不造数 R1）。

### 1.4 与 QA-061 W-1 独立重算比对

| 指标 | QA-061 独立重算 | 本单修复后 | 一致性 |
|---|---|---|---|
| OK | 29/76 | 29/76 | ✅ 一致 |
| EX_NO_GBBQ_FILE | 36 | 36 | ✅ 一致 |
| TRUE_MISS | 11 | 11 | ✅ 一致 |

---

## 二、块 B：勘误 DE-127 mapping_note.json

### 2.1 问题（QA-057 C-1）

`data/dsde127/mapping_note.json` 的 `blockA_column_fix.after` 字段：
- **声称**：`SELECT code, signal_type FROM signals WHERE ts=?`
- **实际源码 L362**：`SELECT code, signal_type FROM signals`（**无 WHERE 过滤**，全量取数）

两处交付内文自相矛盾（§1.2 diff 与源码一致、`mapping_note.json` 与源码不一致）。

### 2.2 勘误动作

| 动作 | 落点 | R7 合规 |
|---|---|---|
| 新增独立勘误文件 | `data/dsde127/blockA_column_fix_correction.json` + `data/dsde132/blockA_column_fix_correction.json` | ✅ 新增（不改原文） |
| R7 追加勘误注记 | `交付-DS-DE-127` §1.2 后追加【勘误注记·DS-DE-132 Block B】 | ✅ 追加（原文一字不动） |
| 原 `mapping_note.json` | **未改写** | ✅ md5 前后一致 `f4e9b573…` |

### 2.3 勘误四要素

| 要素 | 内容 |
|---|---|
| **被更正来源** | `data/dsde127/mapping_note.json` → `blockA_column_fix.after` 字段 |
| **正确事实** | `de038_parity_check.py` L362 实际 SQL 为 `SELECT code, signal_type FROM signals`（无 `WHERE ts=?` 过滤，全量取数） |
| **依据** | QA-057 C-1 + DS-DE-132 独立源码核对（L362 实读） |
| **不影响结论** | signals 全表仅 14 行（2026-11-02，sz.000001/sh.600000 各 7 条），有无 WHERE 过滤结果相同；de038 第 4 项 NOT_RUN 状态不变；不影响任何数值 |

---

## 三、硬边界合规

| 红线 | 合规状态 |
|---|---|
| 零写生产库（`fusiontrader.db` mode=ro） | ✅ 全程只读，`crosscheck_gbbq_fixed.py` 仅查 `stock_xdxr_event`（mode=ro） |
| 零写实时库（`store_sys_realtime.db`） | ✅ 本单不碰 |
| R7 只增不改 | ✅ 原 `mapping_note.json` 未改写（md5 一致）；`交付-DS-DE-127` 仅末尾追加勘误注记、原文一字未动 |
| R1 不造数 | ✅ 未刷新 gbbq 导出（TDX 文件无更新）、未造 gbbq 记录 |
| 不判 gate（0/23） | ✅ 未判 |
| 不触 OOS | ✅ 未触 |
| 不升 admission | ✅ 未升 |
| 不起子代理 | ✅ 独立执行 |
| 不改索引主表 | ✅ 未改（DE 段自取 DE-160） |

---

## 四、交付物清单

| 文件 | 路径 | 说明 |
|---|---|---|
| 本交付件 | `虚拟团队/流转/交付-DS-DE-132-QA061W1交叉匹配勘误DE127mappingNote-数据工程.md` | 块 A/B 全文 + 硬边界合规 |
| crosscheck 修复脚本 | `data/dsde132/crosscheck_gbbq_fixed.py` | 修复匹配逻辑 + 76 事件分类 |
| crosscheck 结果 | `data/dsde132/crosscheck_gbbq_fixed.json` | 覆盖率 29/76、EX_NO_GBBQ_FILE=36、TRUE_MISS=11 |
| 勘误文件（DE-127 侧） | `data/dsde127/blockA_column_fix_correction.json` | 四要素齐，新增（不改原文） |
| 勘误文件（DE-132 侧） | `data/dsde132/blockA_column_fix_correction.json` | 同上，交付件要求 |
| R7 勘误注记 | `交付-DS-DE-127` §1.2 后追加【勘误注记·DS-DE-132 Block B】 | 原文一字未动 |

---

## 五、本单 ≠ 以下

- **本单 ≠ gbbq 文件刷新完成**（TDX 本地 gbbq 文件止于 11-13，本单未刷新；时滞标注合规，不造数）
- **本单 ≠ 11 条 TRUE_MISS 成因已查清**（gbbq 记录日偏移 vs 事件类型标记差异，待后续单澄清）
- **本单 ≠ de038 第 4 项出实测**（归 PM 调度）
- **本单 ≠ R5 闭环 / DS-DE-108 结案 / gate 判定 / OOS / admission**

---

**依据**：`派单-DS-DE-132`（PM-440）；`复核报告-DS-QA-061` W-1；`复核报告-DS-QA-057` C-1；`data/dsde127/mapping_note.json`（md5 `f4e9b573…`，未改写）；`scripts/de038_parity_check.py` L362（实读核对）；`data/tdx_parsed/A4_gbbq/gbbq.csv`（止于 11-13）；`data/dsde132/{crosscheck_gbbq_fixed.py, crosscheck_gbbq_fixed.json, blockA_column_fix_correction.json}`；`data/dsde127/blockA_column_fix_correction.json`；`虚拟团队/流转/交付-DS-DE-127`（R7 勘误注记追加）；`01-红线与约束.md` R1/R7/R11。

---

*数据工程独立执行 · DS-DE-132 / DE-160 · 块 A crosscheck 修复（29/76 有效覆盖率 + 36 EX_NO_GBBQ_FILE + 11 TRUE_MISS）· 块 B R7 勘误注记（mapping_note 未改写、交付 §1.2 后追加）· 零写库 · R7 合规 · R1 不造数*
