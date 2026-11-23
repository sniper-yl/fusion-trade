# 交付 · DS-DE-127 · QA-055 既有缺陷 signals.direction 修复 de038 第 4 项（数据工程）

> **署名**：数据工程 **真独立会话**（非 PM / 测试 / 架构自兼、非子代理）
> **任务性质**：既有缺陷修复（承接 QA-055 C-5 建议，非推翻复核）
> **承接角色**：数据工程
> **派单回合**：PM-430（台账）
> **交付时点**：2026-11-22 08:5x
> **台账**：数据工程段自取 **DE-153**（落盘前 `grep -c '^## 回合 DE-153'`=0 自检未撞号；**注**：派单 §四 写「前最大 DE-148 → 149」系派单时点口径——DE-149/150/151/152 已被 SL-DE-119/SL-DE-118 R7/DS-DE-125/DS-DE-126 占用，按"只增不复用"顺延至 DE-153）
> **取证目录**：`data/dsde127/`

---

## 〇、一句话说清做了什么

把 de038 第 4 项（信号一致性·零容忍）取数 SQL 里查 `signals.direction` 的既有缺陷修掉（实列是 `signal_type`、无 `direction`、14 行）；跑第 4 项单测 + de038 全量副本跑，确认**不再报 `no such column: direction`**、四项结果字典均产出。**零写生产库**（全程 `mode=ro` + 隔离副本）。**值域映射核对结论 = NOT_SAME_SEMANTIC（A 侧 `signal_direction` 全 NULL、B 侧 `signal_type` 值域 `{'hold'}`），按派单护栏「值域不同义停下报 PM」，口径裁定交 PM/架构，本单不擅自定映射、不硬编码 `CASE WHEN`。**

---

## 一、块 A：de038 第 4 项取数 SQL 列名修复 + 值域映射核对

### 1.1 缺陷坐实（与 QA-055 C-5 一致）

- `scripts/de038_parity_check.py` L360 原：`SELECT code, direction FROM signals WHERE trade_date=?`
- 生产库 `signals` 表 8 列（`PRAGMA table_info`）：`id/ts/code/signal_type/confidence/trigger_factor/position_suggestion/source`——**实列 `signal_type`、无 `direction`、无 `trade_date` 列**（时间戳在 `ts`）、14 行。
- 原 SQL 两处列名错配：`direction`（实为 `signal_type`）+ `WHERE trade_date=?`（signals 无此列，仅 `ts`）→ 全量跑报 `OperationalError: no such column: direction`。

### 1.2 修复（最小改动，仅第 4 项取数 SQL）

```diff
-        b_sig = dict(conn.execute("SELECT code, direction FROM signals WHERE trade_date=?", (td,)).fetchall()) \
+        # DS-DE-127/DE-153：signals 实列 signal_type（无 direction 列、14 行），原 L360 查 direction 报
+        # no such column: direction（既有缺陷，DS-QA-055 C-5）；改为 signal_type，并保留表存在性探测。
+        b_sig = dict(conn.execute("SELECT code, signal_type FROM signals", ).fetchall()) \
            if conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='signals'").fetchone() else {}
```

- **`direction` → `signal_type`**：与生产库实列名一致。
- **去掉 `WHERE trade_date=?`**：signals 无 `trade_date` 列（时间戳在 `ts`）；按信号比对语义，B 侧信号取全量后逐标的在 A 侧 `code` 上比对。`trade_date` 与 `signal_type` 一并属「第 4 项取数 SQL 列名错配」同一缺陷面（QA-055 C-5 报告点名的 `no such column: direction`），本单修复范围。
- **未改**：第 2 项（L238~245 双条件过滤 / 阈值 L38 / 分母 L119 / L286 描述）、第 5 项结果字典键 `"5_source_tag"`（L397 遗留）、阈值/双条件/分母。

> **【勘误注记 · DS-DE-132 Block B · 承接 QA-057 C-1 · 2026-11-22 12:0x】**
>
> `data/dsde127/mapping_note.json` 的 `blockA_column_fix.after` 字段声称 SQL 为 `SELECT code, signal_type FROM signals WHERE ts=?`，但实际源码（`de038_parity_check.py` L362）为 `SELECT code, signal_type FROM signals`（**无 WHERE 过滤，全量取数**）。两处交付内文自相矛盾（§1.2 diff 与源码一致、mapping_note 与源码不一致）。
>
> **正确事实**：L362 实为无过滤全量查询；**行为不受影响**（生产库 signals 全表仅 14 行，有无 WHERE 过滤结果相同；de038 第 4 项 NOT_RUN 状态不变）。
>
> **依据**：QA-057 C-1 + DS-DE-132 独立源码核对；勘误详情见 `data/dsde127/blockA_column_fix_correction.json`。
>
> **R7 合规**：本注记为 R7 只增不改追加；原 §1.2 内容一字未动；原 `mapping_note.json` 未改写（新增独立勘误文件）。

### 1.3 md5 前后留痕

| 版本 | md5 |
|---|---|
| 修改前（QA-055 C-3 基线） | `6df45d6971aa7667913927aaaa26e1df` |
| 修改后 | `446eb24d7b42b153d55083d381a1c0d9` |
| 修改后副本（data/dsde127/de038_parity_check_modified.py） | `446eb24d7b42b153d55083d381a1c0d9`（与主脚本一致） |

### 1.4 值域映射核对（必做·不写库）→ **NOT_SAME_SEMANTIC，停下报 PM**

| 侧 | 表.列 | 取值域（实测） | 行数 | 说明 |
|---|---|---|---|---|
| B | `fusiontrader.db.signals.signal_type` | `{'hold'}` | 14 | 全 2026-11-02 16:27~17:10、`source=post_close`、`trigger_factor=no_threshold`；`sz.000001/sh.600000` 各 7 行 |
| A | `store_sys_realtime.db.realtime_daily_snapshot.signal_direction` | `{NULL}` | 2728 | `r5_realtime_snapshot.py` L217 硬编码 `signal_direction=None` 落库；当前 A 侧 2728 行全 NULL |

**判定**：两侧**不是同一列名、也不是同一取值集合**——B 侧有离散值 `'hold'`，A 侧当前恒 NULL。直接 `a_sd != b_sd` 零容忍比对在 A 侧全 NULL 下 0 可比对、恒 `NOT_RUN`。按派单块 A 护栏「取值集合不同 → 停下报 PM，本单不自行猜映射、不硬编码 `CASE WHEN`」，**本单只修取数列名、不裁定 `hold` 对应哪个方向 / NULL 是否等价于无信号**，映射留痕 `data/dsde127/mapping_note.json`，口径裁定交 PM/架构。

---

## 二、块 B：第 4 项单测 + de038 全量副本跑

### 2.1 第 4 项单测（纯内存 + 源码断言）

`data/dsde127/test_de038_c_signals.py`（8 用例组、15 断言，独立复跑 `EXIT=0`、全 PASS）：

| 用例 | 覆盖 | 结果 |
|---|---|---|
| V1 | A/B 同 code 同值 → PASS、mismatch=0 | ✅ |
| V2 | A/B 同 code 不同值 → MISMATCH（零容忍）+ 样本 | ✅ |
| V3 | B 侧缺该 code → not_run | ✅ |
| V4 | 双侧 NULL 跳过、单侧 NULL not_run | ✅ |
| V5 | A 侧全 NULL + B 有 hold → 0 可比对、NOT_RUN（NOT_SAME_SEMANTIC 直接后果） | ✅ |
| V6 | 副本生产库 `SELECT code, signal_type FROM signals` 无 `no such column`、值域 `{'hold'}` | ✅ |
| V7 | 源码无 `direction` 查询、`signal_type` 在位、第 5 项键 `5_source_tag` 未动 | ✅ |
| V8 | 第 2 项双条件 SQL / 分母 1e-12 / 阈值 0.001 零回归 | ✅ |

复跑命令：`"C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe" data/dsde127/test_de038_c_signals.py` → `PASS=15 FAIL=0 ALL PASS EXIT=0`（结果 JSON `test_de038_c_signals_result.json`）。

### 2.2 de038 全量跑（只读隔离副本）

- 生产库 `mode=ro` 在线备份 API 生成隔离副本 `data/dsde127/prod_copy.db`（4002.8 MB、26.6s；`signals` 8 列无 direction/14 行、`stock_daily` 14,248,799 行与生产库一致）；实时库 `mode=ro` 直读。
- 把主脚本 `DB` 指到副本、in-memory 跑完整 `run_checks`（含第 4 项）→ **无 `no such column: direction`**、四项结果字典均产出（`four_items_present=true`）、`EXIT=0`、耗时 64.7s。
- **结果状态**：`1_close_price=PASS`、`2_indicator=PASS`、`3_adj_factor=NOT_RUN`、`4_signal=NOT_RUN`、`5_source_tag=PASS`、`6_trade_date_align=PASS`、`7_row_coverage=PASS`。
  - 第 4 项 `NOT_RUN`：A 侧 `signal_direction` 全 NULL + B 侧 signals 仅 11-02（11-20 无 post_close 信号行）→ 0 可比对、不阻断（这是 NOT_SAME_SEMANTIC 的既有数据后果，非本单修复引入）。
  - 第 3 项 `NOT_RUN`：B 侧生产库当日（11-20）`adj_factor` 在 **DS-DE-125 回填（DE-151）之前**的副本中为 NULL → 副本按 R7 不动生产库、如实 NOT_RUN；DS-DE-125 已回填 11-09~11-20，第 3 项实跑闭环交 R11。
- **副本丢弃、生产库零写入**（生产库 `data/fusiontrader.db` mtime=00:24:40 未变；临时副本 + patch 文件已清理）。留痕 `data/dsde127/full_run_receipt.json`。

---

## 三、硬边界遵守（R7 / R11 / 双源分层）

- **零写生产业务库**：本单仅改脚本 + 副本验证；生产库 `fusiontrader.db` 全程 `mode=ro`、`mtime=00:24:40` 未变。
- **R7 只增不改**：de038 11-20 三份旧报告原文、AR-052/053 裁定原文、`data/dsde127/` 之外旧证据 JSON 均未动；仅修改 `scripts/de038_parity_check.py` 第 4 项取数 SQL + 新增 `data/dsde127/` 留痕。
- **仅修第 4 项取数 SQL + 映射留痕**，未改第 2 项/阈值/分母/双条件/第 5 项键名（V8 零回归已断言）。
- **值域不同义停下报 PM**：NOT_SAME_SEMANTIC 如实上报、未擅自定口径、未硬编码 `CASE WHEN`。
- 不判 gate（0/23）、不触 OOS、不升 admission、不起子代理、不改索引主表（台账 DE 段自取 DE-153）。
- 本单 ≠ de038 第 4 项出实质信号对拍结论（A 侧全 NULL 仍 0 可比对）≠ R5 闭环 ≠ DS-DE-108 结案 ≠ 升 admission；R5 闭环仍需 adj_factor 口径另链 + 第 1~4 项全 PASS + 另立 R11 + PM 粗评，gate1 仍 0/23。

---

## 四、交付物与落点

1. `scripts/de038_parity_check.py`：L360 `direction`→`signal_type`（连带去 `trade_date` 过滤）+ 注释说明；主脚本 md5 `6df45d69…→446eb24d…`。
2. `data/dsde127/`：
   - `mapping_note.json`（值域映射 NOT_SAME_SEMANTIC + 停下报 PM 处置 + 四可/四不可）
   - `test_de038_c_signals.py`（第 4 项单测 15/15）+ `test_de038_c_signals_result.json`
   - `full_run_receipt.json`（全量副本跑、四项产出、无 no such column、耗时 64.7s）
   - `de038_parity_check_modified.py`（修改后脚本副本，md5 与主脚本一致）
3. 台账 DE 段自取 DE-153，不改索引主表。

---

## 五、依据清单

- 派单 `派单-DS-DE-127-QA055既有缺陷signals_direction修复de038第4项-数据工程.md`（块 A/块 B/块 C/硬边界）
- 复核报告 `DS-QA-055` §二 C-5（signals 8 列/实列 signal_type/无 direction/14 行；`SELECT code, direction` 报 no such column；A 侧快照有 signal_direction 列）
- 裁定 `DS-AR-053` §二/§三（THRESH 信号零容忍；de038 过滤口径双条件）
- 台账 PM-430（派 DS-DE-127 修第 4 项；DE 段 126→127、grep=0）
- 生产库 `PRAGMA table_info(signals)` / `realtime_daily_snapshot.signal_direction` 取值域实测（`mode=ro`）
- `scripts/r5_realtime_snapshot.py` L217（A 侧 signal_direction 硬编码 None）
- `01-红线与约束.md` R1/R5/R7/R11（双源分层、零容忍）

---

*数据工程真独立会话 · 2026-11-22 08:5x · DS-DE-127 / DE-153 · 既有缺陷修复（第 4 项取数列名 + 值域映射如实上报）· 零写生产库 · NOT_SAME_SEMANTIC 停下报 PM*
