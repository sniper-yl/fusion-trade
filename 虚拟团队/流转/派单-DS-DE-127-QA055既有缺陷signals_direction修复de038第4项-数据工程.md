# 派单 DS-DE-127 · DS-QA-055 既有缺陷 signals.direction 修复 de038 第 4 项（信号一致性）

> **编号**：DS-DE-127（系统线·数据工程段）
> **任务性质**：新派单（既有缺陷修复，承接 QA-055 C-5 建议，非推翻复核）
> **承接角色**：数据工程（真独立会话）
> **派单回合**：PM-430（台账）
> **前置自证**：DE 段前最大 DS-DE-126 → 127，全库 `grep 'DS-DE-127'`=0、`pre_dispatch_check.sh DS-DE-127` EXIT=0（三源均无此单=一致）；**编号由 PM 统一分配**（§五.2）
> **依据**：复核报告-DS-QA-055（PASS_WITH_CAVEAT，2026-11-22 00:14:41）§二 C-5；交付-DS-DE-124（DE-148）；裁定-DS-AR-053 §二/§三；`scripts/de038_parity_check.py`（md5 `6df45d69…`、L360/L397）；台账 PM-430、AR-054；`01-红线与约束.md` R7/R11。

---

## 〇、一句话说清要干什么

de038 第 4 项（信号一致性）在生产库 `signals` 表上查 `direction`，但该表实列是 `signal_type`（无 `direction`、14 行），导致全量跑报错停住。QA-055 已坐实这是既有缺陷、与本单第 2 项改造无关、交付方"不擅修"合规。你只要把第 4 项取数 SQL 里的 `direction` 改为 `signal_type`，并核对与 A 侧 `realtime_daily_snapshot.signal_direction` 的语义映射（若值域不同义先定口径），修完跑第 4 项单测 + de038 全量跑复验。**不改第 2 项、不改因子表、不改阈值/分母/双条件、不写生产库。**

---

## 一、前置状态核实表（必填）

| 项 | 当前状态（PM 核实） |
|---|---|
| 索引行 | #332（新增本单）、#330 QA-055/ #327 DE-124 已结案 |
| 台账最新回合 | PM-430、AR-058 |
| 生产库 | `data/fusiontrader.db`：`signals` 表 8 列（`id/ts/code/signal_type/confidence/trigger_factor/position_suggestion/source`，**无 `direction`**）、14 行；`realtime_daily_snapshot` 有 `signal_direction` 列 |
| 实时库 | `data/store_sys_realtime.db`：`post_close_daily_factors` 已按 DS-DE-124 改为 10 列、2728 行 cv 全 1、唯一索引 (code,trade_date,caliber_version) |
| 复核结论 | QA-055 = PASS_WITH_CAVEAT，C-5 明确建议另立单修第 4 项，本单接住 |

---

## 二、任务块

### 块 A（必做·仅改脚本）：de038 第 4 项取数引用修正 + 语义映射核对

1. **定位**：`scripts/de038_parity_check.py` 第 4 项 `c_signals()`，L360 处 `SELECT code, direction FROM signals`，及 L397 结果字典键 `"5_source_tag"`（属第 5 项遗留、本单不改）。
2. **修正**：把 L360 的 `direction` 改为 `signal_type`（与生产库 `signals` 实列名一致）。
3. **语义映射核对**（必做，不写库）：
   - 读取生产库 `realtime_daily_snapshot` 的 `signal_direction` 列取值域；
   - 读取 `signals.signal_type` 取值域；
   - **若两者取值集合完全一致** → 直接映射、修改通过；
   - **若取值集合不同**（如 A 侧用 `buy/sell`，B 侧用 `1/-1` 或 `long/short`）→ **停下报 PM**，由 PM/架构定口径，本单不自行猜映射、不硬编码 `CASE WHEN`。
   - 核对结果（映射表或"一致"结论）写入 `data/dsde127/mapping_note.json`，供后续 de038 全量跑复验时参考。
4. **验收**：
   - 修改后 `scripts/de038_parity_check.py` 仅 L360 列名变更 + 映射核对留痕；
   - md5 变更、旧 md5 留痕；
   - 不改第 2 项（L238~245 双条件过滤、阈值、分母、L286 描述）。

### 块 B（必做·验证）：第 4 项单测 + de038 全量跑复验

1. **第 4 项单测**：在 `data/dsde127/` 新增 `test_de038_c_signals.py`，覆盖：
   - A 侧 B 侧都有同一 code、同一 `signal_type`/`signal_direction` 值 → 判定一致；
   - 取值映射一致/不一致的边界用例；
   - 缺失行、空值的优雅处理；
   - **独立复跑 EXIT=0、全 PASS**。
2. **de038 全量跑（只读模式/副本）**：
   - 用生产库 `mode=ro` 备份出隔离副本，跑完整 `de038_parity_check.py`（含第 4 项），确认**不再报 `no such column: direction`**，四项（因子一致性/收益一致性/风格一致性/信号一致性）均能产出结果字典。
   - 结果字典键 `"5_source_tag"`（第 5 项遗留）保持不变、不改。
   - 跑完副本丢弃、原生产库零写入。
   - 留痕：`data/dsde127/full_run_receipt.json`（四项各自是否通过、耗时、结果摘要）。

### 块 C（不做·边界声明）

- **不写生产业务库**（本单仅改脚本 + 跑副本验证）。
- **不改** `de038_parity_check.py` 第 2 项（双条件/阈值/分母/描述）以及 11-20 旧报告原文（R7）。
- **不改** AR-052/053 裁定原文、不改抽查源四常量/PM-088/计划任务、不判 gate（0/23）、不触 OOS、不升 admission、不起子代理、不改索引主表（DE 段回合自取）。
- 第 4 项修复后的 de038 全量跑**不等于 R5 闭环**——R5 仍需：adj_factor 口径（另链）→ 第 1/2/3/4 项全通过 → 另立 R11 → PM 粗评。gate1 仍 0/23。

---

## 三、硬边界

- **零写生产库**：仅 `mode=ro` 读 + 副本验证，禁任何 UPDATE/INSERT/DDL。
- **R7 只增不改**：de038 11-20 三份旧报告原文不动；AR-052/053 裁定原文不动。
- 仅修 `scripts/de038_parity_check.py` 第 4 项取数 SQL + 映射核对留痕，**不改第 2 项/阈值/分母/双条件/第 5 项键名**。
- 不判 gate（0/23）、不触 OOS、不升 admission、不起子代理、不改索引主表。

---

## 四、交付物与落点

1. `虚拟团队/流转/交付-DS-DE-127-QA055既有缺陷signals_direction修复de038第4项-数据工程.md`：修改差异（L360 前后对比）、映射核对结论（含 `data/dsde127/mapping_note.json`）、单测/全量跑复验留痕、md5 前后。
2. `data/dsde127/`：`mapping_note.json` / `test_de038_c_signals.py` + 结果 / `full_run_receipt.json` / 修改后脚本副本。
3. 台账 DE 段自取回合号（前最大 DE-148 → 149），**不改索引主表**。

---

## 五、验收口径（PM 粗评，两段分开验）

- **数据到位**：L360 `direction`→`signal_type` 精准修改、映射核对留痕齐、单测/全量跑副本 EXIT=0 无报错、四项结果字典均产出、原脚本 md5 留痕、生产库未动。
- **下游可用**：de038 第 4 项不再阻断全量跑、与 A 侧语义映射已定（或已停下报 PM 定口径）、阈值/双条件/分母零回归。

> 📌 可直接复制转发的提示词见 PM 会话正文，本文件只留占位注记；承接角色按会话正文提示词执行。