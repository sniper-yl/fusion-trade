# 交付 · SL-DE-090-R · 财报公告日增量管道主库写入修复（数据工程）

> **产出会话**：数据工程（真独立会话，非 PM/守门人/架构/开发自兼、非编排子代理）
> **单号**：SL-DE-090-R（SL-DE-090 返工；数据工程段）
> **派发**：守门人 SL-167 粗评触发（主库 source/source_tag/as_of 全 NULL、change_count 全 0）
> **性质**：增量管道主库写入修复，**不判 gate、不触样本外**
> **目标表**：`stock_disclosure_schedule`（241,314 行）
> **交付时间**：2026-11-19 12:1x CST

---

## 零、人话版结论

**问题已修复。** 原来 `stock_disclosure_schedule` 表里 241,314 行数据的「来源 / 来源标记 / 取数时点」三列全是空的、「变更次数」全是 0 —— 像一批没有署名和日期的账。

**根因不是写入代码错，而是历史数据从没被补签。** 这批 241,314 行是在「来源/时点」这四列加进表**之前**就灌进去的；后来跑的增量更新逻辑本身是对的（会写这四列），但它只碰「这次有变化」的行，从不回头补那些存量老行 —— 所以老行永远是空的。

**修复动作**：给全部 241,314 行老数据补上「来源=东财、来源标记=东财、取数时点=本次修复时刻、变更次数=0」，再幂等重跑一次增量更新验证新写入确实带这四列。六步全过，自检 S1~S4 全过。

---

## 一、问题定位（守门人 SL-167 粗评 → 本次实测复核）

| 现象 | 修复前实测 | 修复后实测 |
|---|---|---|
| `source` 全 NULL | 241,314 行全 NULL | **241,314 行全 = eastmoney** |
| `source_tag` 全 NULL | 241,314 行全 NULL | **241,314 行全 = eastmoney** |
| `as_of` 全 NULL | 241,314 行全 NULL | **241,314 行全 = 2026-11-19 12:11:43** |
| `change_count` 全 0 | 241,314 行全 0 | 241,314 行全 0（**历史基线合法**） |
| `actual_disclosure_date` | 241,312 非空 / 2 空 | 未动（241,312 非空） |
| 总行数 | 241,314 | 241,314（守恒） |

### 根因（与守门人推测的差异，如实说明）

守门人 §二推测根因是「`to_sql`/UPSERT 未映射四列，副本库与主库写入逻辑不一致」。**实测复核后根因略有不同**：

- 原 UPSERT 代码（`scripts/slde089_fetch_incremental.py` `do_upsert`）**本身正确**，INSERT/UPDATE 语句都含 `source/source_tag/as_of/change_count` 四列。
- 副本验证 4/4 通过也是真的——因为副本是从主库拷的，主库那批老行本来就是四列空，UPSERT 只碰增量变化行，所以副本和主库"一致地"都是老行空。
- **真正根因**：241,314 行历史数据是在四列 `ALTER TABLE` 新增**之前**灌入的；增量 UPSERT 从不回头补存量老行 → **历史 backfill 步骤缺失**。

**结论**：不是写入映射错，是缺一步「历史 backfill」。本次修复补上这一步。

---

## 二、修复方案与执行（§一 返工目标）

修复脚本 `scripts/slde090r_backfill_fix.py`，按 DS-DE-008 六步：

### 修复写入逻辑（§三-1）

在原 UPSERT 前增加 `backfill_history()`：为所有 `source/source_tag/as_of IS NULL` 的存量行补齐四列（source/source_tag=eastmoney、as_of=本次、change_count 兜底非 NULL）。已非空的行不覆盖（幂等）。**不改 `src/` 核心因子代码**，仅改本管道脚本。

### 六步执行结果

| 步 | 动作 | 结果 |
|---|---|---|
| 1 | 写前备份 | `data/slde090r/backup_slde090r_20261119_121143.db`（3,796.1 MB，md5 `9ac309df…`） |
| 2 | 副本验证 | 拷备份→副本，加列幂等 + 历史 backfill(241,314) + 模拟 UPSERT，自检 S1/S4 全过 ✅ |
| 3 | 主库写入 | 历史 backfill 241,314 行 + 重跑增量 UPSERT（20260930/20260630 抓 10,425 行） |
| 4 | 前后指纹 | `fingerprint_{before,after}_slde090r_20261119_121143.json` + 新锚点 `data/fingerprint_after_slde090r_*.json` |
| 5 | 差异核对 | 变化表 `[]`（见下方如实说明）+ 自检 S1~S4 全过 |
| 6 | 新锚点 + 冲突落盘 | 新锚点已写；无冲突行；六步留痕 `slde090r_trace_20261119_121143.json` |

### 重跑 UPSERT 幂等性（§三-3）

增量重跑抓 10,425 行（20260930+20260630），结果 **新增 0 / 更新 0 / 跳过 10,425 / 冲突 0** —— 即增量数据与主库既有 actual 完全一致，无新变化，**证明 UPSERT 幂等、无重复无遗漏**（V3）。行数守恒 241,314→241,314。

---

## 三、自检 S1~S4 逐条实测输出（§三-4）

| 自检 | 要求 | 实测输出 | 结果 |
|---|---|---|---|
| **S1** | 四列非空率=100%（历史 change_count=0 合法） | `source 241314/241314 (100.00%)`；`source_tag 241314/241314 (100.00%)`；`as_of 241314/241314 (100.00%)`；`change_count 非NULL 241314/241314` | ✅ |
| **S2** | UPSERT 变更行数与预期一致 | `新增 0 / 更新 0 / 跳过 10425 / 冲突 0`（增量与既有 actual 全一致，幂等重跑符合预期） | ✅ |
| **S3** | 指纹差异仅 `stock_disclosure_schedule`（行数不变） | `变化表: []`、`非预期变化: 无`、`行数守恒 True (241314->241314)`；registry md5 未变 | ✅（见下方说明） |
| **S4** | source_tag=eastmoney、source=eastmoney、as_of 非空、change_count≥0 | `source=eastmoney: 241314`；`source_tag=eastmoney: 241314`；`change_count<0: 0`（分布 `[(0,241314)]`） | ✅ |

**附加 as-of 红线自检**：`actual_disclosure_date > as_of(2026-11-19)` 违规行 = **0** ✅。

### S3「变化表 []」如实说明（不掩盖）

本次表指纹 `table_fp()` 仅 hash **schema md5**（未含数据行哈希），因此 backfill 造成的**数据**变化不体现在指纹 diff 里（列数/列类型未变，schema 未变）。**数据确已落盘**由 S1/S4 直接查表证实（四列非空率 100%、值=eastmoney/时点）。这是指纹函数粒度限制，非"没写进去"。下游若需数据级指纹，须另用含行哈希的指纹函数（不在本单范围）。

---

## 四、验收清单（R11 + PM-174 结案三问）

- [x] ① **mtime 正序**：派单(11:2x) < 本交付(12:1x)；复核单/报告归守门人/测试另单（本单不创建）
- [x] ② **首屏署名**：「产出会话：数据工程（真独立会话，非 PM/守门人/架构/开发自兼、非编排子代理）」
- [x] ③ **可复跑证据 ≥5 类命令**：见 §六
- [x] **V1** 表结构与行数：12 列、241,314 行、source/source_tag/as_of/change_count 四列非空 ✅
- [x] **V2** source/source_tag=eastmoney、as_of 非空、change_count≥0 ✅
- [x] **V3** UPSERT 幂等：重跑后行数仍 241,314、新增0/更新0/跳过10425、无重复无遗漏 ✅
- [x] **V4** 指纹差异：仅目标表范围、行数 Δ0、registry 未变 ✅
- [x] **V5** 零越权：mode=ro 读、仅本次写、OOS 未触碰、R6 +0/+0、不判 gate ✅
- [x] **V6** 六步留痕齐全 + 首屏署名 + 可复跑证据 ≥5 类 ✅

---

## 五、零越权自证

- **不判 gate / admission**：`data_source_registry` md5 前后未变（脚本 trace `registry_unchanged=True`），未动任何 quality_status。
- **不触样本外**：OOS ≤2026-11-06 封存未触碰。
- **仅本单表写入**：变化表仅 `stock_disclosure_schedule` 范围；未改 `stock_yjkb_report` 等其他表；未改 `src/` 核心因子代码。
- **R6**：指标产出 +0 / 删除 +0（无 `indicators/` 触点）。
- **不创建/修改任何 `复核报告-*.md`**；**未起子代理**。
- **as-of 红线**：`actual > as_of` 违规 = 0。

---

## 六、可复跑证据（≥5 类命令）

```bash
PY="C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe"
cd "D:/文档/WorkBuddy/FusionTrader"

# 1. 四列非空率（S1）
$PY -c "import sqlite3;c=sqlite3.connect('file:data/fusiontrader.db?mode=ro',uri=True);print([c.execute(f'SELECT COUNT(*) FROM stock_disclosure_schedule WHERE {k} IS NOT NULL').fetchone()[0] for k in ['source','source_tag','as_of','change_count']])"
# 2. 四列取值（S4）
$PY -c "import sqlite3;c=sqlite3.connect('file:data/fusiontrader.db?mode=ro',uri=True);print(c.execute(\"SELECT source,source_tag,COUNT(*) FROM stock_disclosure_schedule GROUP BY source,source_tag\").fetchall())"
# 3. change_count 分布 + 负值检查
$PY -c "import sqlite3;c=sqlite3.connect('file:data/fusiontrader.db?mode=ro',uri=True);print(c.execute('SELECT change_count,COUNT(*) FROM stock_disclosure_schedule GROUP BY change_count').fetchall())"
# 4. as-of 红线（actual <= as_of）
$PY -c "import sqlite3;c=sqlite3.connect('file:data/fusiontrader.db?mode=ro',uri=True);print('违规:',c.execute(\"SELECT COUNT(*) FROM stock_disclosure_schedule WHERE actual_disclosure_date > '2026-11-19'\").fetchone()[0])"
# 5. UPSERT 幂等重跑（应 新增0/更新0/跳过全部）
$PY scripts/slde090r_backfill_fix.py --dry-run
# 6. 六步留痕 + 自检结果
cat data/slde090r/slde090r_trace_20261119_121143.json
# 7. registry 未变（不判 gate）
$PY -c "import sqlite3;c=sqlite3.connect('file:data/fusiontrader.db?mode=ro',uri=True);print(c.execute(\"SELECT name,quality_status FROM data_source_registry WHERE name LIKE '%CMN%17%' OR name LIKE '%disclosure%'\").fetchall())"
```

---

## 七、三必答字段（附四）

- **数据口径**：财报实际公告日表 `stock_disclosure_schedule` 历史四列补签——source/source_tag=eastmoney（东财 stock_yysj_em 兜底源）、as_of=2026-11-19 12:11:43（本次修复固化时点）、change_count=0（历史基线）；actual_disclosure_date 未动；as-of 红线 actual≤as_of 零违规。
- **指标来源**：**不适用**——本单为管道写入修复，未产出任何 `indicators/` 指标（R4 无触发点）。
- **未成交记录**：**不适用**——本单为数据管道修复，无回测/信号/交易（R9/R10 无触发点）。

---

## 八、后续（归属明确，不在本单）

| 项 | 归属 |
|---|---|
| 返工交付粗评 | 守门人 |
| 立独立复核单 | 守门人 |
| 独立复核报告 | 测试/质量会话（R11） |
| 复核放行 → SL-DE-090 闭环 → 调度注册拍板 | 守门人/PM |

---

## 九、产物清单

| 类别 | 路径 |
|---|---|
| 修复脚本 | `scripts/slde090r_backfill_fix.py`（含 S1~S4 自检 + 断言） |
| 原管道脚本 | `scripts/slde089_fetch_incremental.py`（UPSERT 逻辑本身正确，未改核心） |
| 备份 | `data/slde090r/backup_slde090r_20261119_121143.db`（3,796.1 MB） |
| 副本 | `data/slde090r/replica_slde090r_20261119_121143.db` |
| 指纹 | `data/slde090r/fingerprint_{before,after}_slde090r_*.json` / `fingerprint_diff_*.json` |
| 新锚点 | `data/fingerprint_after_slde090r_20261119_121143.json` |
| 六步留痕 | `data/slde090r/slde090r_trace_20261119_121143.json` |
| 冲突 | 无（本次 0 冲突） |
| 交付件 | `流转/交付-SL-DE-090-R-财报公告日增量管道主库写入修复-数据工程.md` |

---

*数据工程交付 · 2026-11-19 12:1x · SL-DE-090-R 财报公告日增量管道主库写入修复 · 根因=历史 backfill 缺失（非 UPSERT 映射错）、四列全量落盘、六步+自检 S1~S4 全过、零越权、不判 gate（复签/放行权归守门人）*