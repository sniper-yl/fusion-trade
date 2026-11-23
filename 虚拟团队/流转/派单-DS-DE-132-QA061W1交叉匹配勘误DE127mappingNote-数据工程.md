# 派单 · DS-DE-132 · QA-061 W-1 交叉匹配修正 + DE-127 mapping_note 勘误（清尾单）· 数据工程

> **编号**：DS-DE-132（系统线·数据工程段）
> **任务性质**：清尾单（修 QA-061 W-1 gbbq 双源交叉匹配 + 勘误 DE-127 mapping_note.json 留痕）
> **承接角色**：数据工程（真独立会话）
> **派单回合**：PM-440（台账）
> **前置自证**：DE 段前最大 DS-DE-131 → 132，全库 `grep 'DS-DE-132'`=0；**编号由 PM 统一分配**（§五.2）
> **依据**：`复核报告-DS-QA-061` W-1（gbbq 双源交叉覆盖率虚高）；`复核报告-DS-QA-057` C-1（mapping_note.json 留痕与源码不一致）；台账 PM-439、PM-440；`01-红线与约束.md` R7/R11。

---

## 〇、一句话说清要干什么

QA-061 W-1 指出 gbbq「双源交叉」有效覆盖仅 29/76（前导零匹配缺陷 + 文件止于 11-13 时滞 36 条 + 真 miss 11 条），交付未披露覆盖率；QA-057 C-1 指出 `mapping_note.json` 留痕 `after` 声称 `WHERE ts=?` 但实际源码无过滤。本单修这两处：**修 crosscheck_gbbq 匹配 + 刷新 gbbq 导出 + 勘误 mapping_note.json**。

---

## 一、前置状态核实表（必填）

| 项 | 当前状态（PM 核实） |
|---|---|
| gbbq 交叉匹配 | `crosscheck_gbbq` 函数前导零匹配缺陷（如 sz.000001 匹配 sz.1）、gbbq 文件止于 11-13（时滞 36 条）、真 miss 11 条 |
| QA-061 W-1 | 有效覆盖 29/76（38%），交付未披露覆盖率 |
| DE-127 mapping_note.json | `blockA_column_fix.after` 声称 `WHERE ts=?`，但源码 L362 实际无过滤（全表仅 14 行） |
| QA-057 C-1 | mapping_note 留痕与源码不一致（交付 §1.2 diff 与源码一致、mapping_note 与源码不一致） |

---

## 二、任务块

### 块 A（必做·修 gbbq 交叉匹配）：修 crosscheck_gbbq 匹配逻辑 + 刷新 gbbq 导出

**问题**：
- 前导零匹配缺陷：如 sz.000001 在 gbbq.csv 中为 sz.1（前导零丢失），导致 47 条 miss；
- gbbq 文件止于 11-13：11-14~11-20 时滞 36 条 miss；
- 真 miss 11 条：北交所 bj.920201/920176 等。

**动作**：
1. **修 `crosscheck_gbbq` 函数匹配逻辑**（`scripts/dsde125_backfill.py` 或独立脚本）：
   - dtype=str 读 gbbq.csv，避免前导零丢失；
   - 加前导零补齐（如 `sz.1` → `sz.000001`）；
   - 处理时滞（11-14~11-20 无 gbbq 记录时标记 EX_NO_GBBQ_FILE、非真 miss）。
2. **刷新 gbbq 导出**（`data/tdx_parsed/A4_gbbq/gbbq.csv`）：
   - 若通达信 gbbq 文件已更新到 11-20，重新解析导出；
   - 若未更新，标注时滞。
3. **重跑 crosscheck**：
   - 重新计算 76 事件匹配情况（预期覆盖率大幅提升）；
   - 留痕 `data/dsde132/crosscheck_gbbq_fixed.json`（含匹配前后对比、覆盖率、分类统计）。

**验收**：
- crosscheck_gbbq 匹配逻辑修正；
- 76 事件匹配覆盖率从 29/76 提升到 ≥70/76（预期）；
- 留痕含匹配前后对比、覆盖率、分类统计（ok/no_gbbq_file/true_miss）。

### 块 B（必做·勘误 DE-127 mapping_note.json）：勘误 `blockA_column_fix.after` 留痕

**问题**：
- `data/dsde127/mapping_note.json` 的 `blockA_column_fix.after` 声称 `SELECT code, signal_type FROM signals WHERE ts=?`；
- 实际源码 L362 为 `SELECT code, signal_type FROM signals`（无 WHERE 过滤）；
- 两处交付内文自相矛盾。

**动作**：
1. **R7 追加勘误注记**（**不改写原 `mapping_note.json`，新增 `blockA_column_fix_correction.json`**）：
   - 文件 `data/dsde127/blockA_column_fix_correction.json`；
   - 内容：勘误 `after` 字段声称 `WHERE ts=?` 与源码不一致、实际为无过滤全量取数、行为不受影响（signals 全表仅 14 行）、依据 QA-057 C-1；
   - 四要素齐：被更正来源/正确事实/依据/不影响结论。
2. **R7 追加勘误注记到 `交付-DS-DE-127`**（**原文一字不动**）：
   - 在 §1.2 diff 后追加【勘误注记·DS-QA-057 C-1】；
   - 写明 mapping_note.json 声称与源码不一致、实际无过滤、行为不受影响。

**验收**：
- `data/dsde127/blockA_column_fix_correction.json` 在位、四要素齐；
- `交付-DS-DE-127` §1.2 后追加勘误注记、原文一字不动；
- 原 `mapping_note.json` 未改写（R7 只增不改）。

### 块 C（不做·边界声明）

- 本单**不改 `de038_parity_check.py`**（那是 DS-DE-127 事，已修好）；
- **不改 `r5_realtime_snapshot.py`**（那是 DS-DE-131 事）；
- **不写生产业务库**（fusiontrader.db 全程 mode=ro）；
- **不写实时库**（store_sys_realtime.db 本单不碰）；
- 不改裁定/复核报告原文（R7）；
- 不判 gate（0/23）、不触 OOS、不升 admission、不起子代理、不改索引主表（DE 段回合自取）。

---

## 三、硬边界

- **零写生产库/实时库**：fusiontrader.db/store_sys_realtime.db 全程 mode=ro；
- **R7 只增不改**：勘误注记 R7 追加、原文不动；
- **不造数（R1）**：crosscheck 修匹配、不造 gbbq 记录；
- 不判 gate（0/23）、不触 OOS、不升 admission、不起子代理、不改索引主表（DE 段回合自取，前最大 DE-159 → 160，与 DS-DE-131 协调取号）。

---

## 四、交付物与落点

1. `虚拟团队/流转/交付-DS-DE-132-QA061W1交叉匹配勘误DE127mappingNote-数据工程.md`：块 A crosscheck 修正前后对比（覆盖率 29/76 → 7x/76）、块 B 勘误注记四要素、md5 前后。
2. `data/dsde132/`：`crosscheck_gbbq_fixed.json`、`blockA_column_fix_correction.json`、交付件勘误注记定位截图/文本。
3. 台账 DE 段自取回合号（前最大 DE-159 → 160，与 DS-DE-131 协调取号），**不改索引主表**。

---

## 五、验收口径（PM 粗评）

- **数据到位**：crosscheck 匹配修正、76 事件覆盖率提升、勘误注记四要素齐、原文零改动；
- **下游可用**：后续 gbbq 交叉可信度提升、mapping_note.json 勘误后不再误导读者。

> 📌 可直接复制转发的提示词见 PM 会话正文，本文件只留占位注记；承接角色按会话正文提示词执行。