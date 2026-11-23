# 复核报告 · DS-QA-055 · 独立复核 DS-DE-124（因子表 ALTER + de038 双条件过滤改造）

> **署名**：测试 / 质量 **真独立会话**（非子代理、非 PM / 架构 / 数据工程代笔）
> **复核对象**：`交付-DS-DE-124-AR053澄清落地ALTER与de038改造-数据工程.md`（DE-148，交付 mtime 2026-11-21 23:53:12）
> **任务性质**：R11 独立复核 · **生产库与实时库全程 `mode=ro`、未二次写库、未跑 de038 全量**
> **复核时点**：2026-11-22 00:1x · **取证**：`data/dsqa055/`（`qa_verify.py` / `qa_evidence.json`（61 结论字段）/ `c2_replica.db`）

---

## 〇、总评：**达标档 · PASS_WITH_CAVEAT**

**一句话**：块 A 表结构 ALTER（10 列 / 2728 行 cv 全 1 / 唯一索引 / 备份可回滚）、写入管道列名连带同步（副本实跑双路径无 `no such column`）、块 B de038 判定口径（双条件 + 阈值 0.001 + 分母 1e-12 逐字未改 + 未引入 1e-6）、9/9 单测——**全部独立复跑坐实**，上轮两处坑（列名连带、分母算法）均正确处理，零越权成立。CAVEAT 仅一项：de038 全量跑在第 4 项既有缺陷 `signals.direction`（实列 `signal_type`）处会停——该缺陷与本单第 2 项改造无关、交付方"不擅修、如实上报"符合硬边界；本复核给出另立单修建议（见 C-5），不影响本单放行。

**三档逐项定级**：

| 关注点 | 定级 | 一句话结论 |
|---|---|---|
| C-1 表结构 ALTER + 可回滚 | ✅ **达标** | 10 列精确匹配、旧列名 gone、2728 行 cv 全 1、唯一索引三列正确、备份旧 9 列可回滚 |
| C-2 写入管道列名同步 + dry-run | ✅ **达标** | 两脚本列名/VALUES/excluded 全同步，副本实跑 INSERT+UPSERT 无 `no such column` |
| C-3 de038 判定口径未放宽 | ✅ **达标** | 双条件 SQL + 阈值 0.001 + 分母 1e-12 逐字未改、无 1e-6、无绝对差 0.02 |
| C-4 单测 9/9 可复跑 | ✅ **达标** | 独立复跑 9/9 PASS，与 PM 复跑一致 |
| C-5 signals.direction 缺陷 | ⚠️ **既有缺陷·如实上报合规**（另立单建议） | 缺陷坐实、与本单无关、交付方不擅修符合边界；建议 PM 另立单修第 4 项 |
| C-6 硬边界 + R11 三机械 | ✅ **达标**（附时点注记） | 三机械校验全过、零越权；生产库 00:11 mtime 系并发在途写入非本单 |

---

## 一、R11 三机械校验（全过）

1. **mtime 正序** ✅：派单 DS-DE-124 `22:11:27` < dsde115 脚本 `23:50:36` < de038 脚本 `23:51:27` < 单测 `23:51:46` < 交付 `23:53:12` < QA 派单 `00:03:16` < 本报告。逐文件见 `qa_evidence.json:checks.mtimes`（`mtime_order_ok=true`）。备份库 `backup_dsde124_20261121_234918.db` 的 mtime=`11-20 17:28:19` 系 `copy2` 继承源库（与 QA-051 S-6 / QA-052 S-4 同类表象），真实备份时点看文件名 ts `23:49:18` / audit ts `23:49:43`，不参与正序判定。
2. **真独立会话署名** ✅：本报告首屏署名测试/质量真独立会话；复核全程只读、未起子代理、未代写任何角色产出。
3. **证据可复跑** ✅：`data/dsqa055/qa_verify.py` 一键复跑 EXIT=0、产出 61 结论字段；副本 `c2_replica.db` 每次由源库 `mode=ro` backup 覆盖重建（幂等，跑完回 2728 行、TEST001 测试行消失），不污染被复核库。

**复跑纪律（R7）**：本次复核**不重写任何被复核方证据 JSON**（只读 `data/dsde124/`、生产库/实时库 mode=ro）；被复核方单测 `test_blockB_double_filter.py` 为纯内存 + 读源码断言，复跑不写文件。故无需备份恢复、被复核证据零污染。取证目录 `data/dsqa055/` 由本会话独占。

---

## 二、六关注点逐项裁定

### C-1（核心）块 A 表结构 ALTER 真落地、零数据丢失、可回滚 —— ✅ 达标

**实时库 `data/store_sys_realtime.db` 只读实测**：

- `post_close_daily_factors` 表 **10 列**，与 AR-053 Q1-3 定稿字段表精确一致：`code / trade_date / factor_json / price_caliber / factor_source / hist_rows / as_of / ingested_at / audit_note / caliber_version`（`C1_cols_10_exact=true`）。旧列名 `source_tag` / `note` **已不存在**（`C1_old_cols_gone=true`）。
- **2728 行、`caliber_version` 分布 [(1,2728)] 全为 1**（`C1_cv_all_1=true`）；`factor_source` distinct 全 `post_close_pipeline_raw`（RENAME 值保留）；`price_caliber` 全 `raw`。
- **唯一索引** `ux_post_close_daily_factors_pk` 在位，列序精确 `(code, trade_date, caliber_version)`（`C1_ux_ok=true`）；原 `idx_pcdf_trade_date` 与 `sqlite_autoindex_..._1`（原 PK 支撑 `ON CONFLICT`）保留。
- **备份可回滚**：`backup_dsde124_20261121_234918.db` 只读实测为**旧 9 列**（含 `source_tag`/`note`、无 `caliber_version`）、**2728 行**（`C1_backup_rollback_ok=true`），与 ALTER 前基线一致，回滚路径成立。
- **六步留痕**：`blockA_audit.json` pre `8a6813c2…` → post `fb7dcad8…`（结构变）、行数恒 2728、post 列清单在位；`blockA_fp.json` 记 pre 指纹与备份路径。
- **R1 禁造假**：本单硬边界只动实时库；生产库 `fusiontrader.db` 全程 mode=ro 未写（见 C-6 时点注记）。

### C-2（核心）写入管道列名连带同步 + dry-run —— ✅ 达标

- `scripts/dsde115_post_close_factors.py` md5=`7910ee0cac3b66b2c9349d718292abd5`（`7910ee0c…`，与交付一致，`C2_md5_ok=true`）。
- **DDL（L41~55）**：`factor_source TEXT` / `audit_note TEXT` / `caliber_version INTEGER NOT NULL DEFAULT 1` 全在、旧列 `source_tag TEXT`/`note TEXT` 不在（`C2_ddl_new_cols`、`C2_no_old_col_in_ddl`）。
- **INSERT/UPSERT（L148~170）**：两处列名清单全为 10 列新名、`VALUES` 10 占位符、`excluded.*` 引用（`factor_source=excluded.factor_source`、`caliber_version=excluded.caliber_version` 等）同步（`C2_insert_upsert_cols`、`C2_excluded_sync`）。buf 构造（L135~138）已加 `CALIBER_VERSION` 第 10 元素。
- **写入断言（L140）**：`assert "raw" == "raw" and CALIBER_VERSION == 1` 在位（`C2_assert_inplace=true`）、`CALIBER_VERSION=1` 常量在位。**非阻断提示**：该断言前半 `"raw"=="raw"` 恒真，实质只校验常量 `CALIBER_VERSION==1`；真正防 hfq/版本漂移依赖 `price_caliber` 硬编码 `"raw"` + de038 双条件过滤（AR-053 §二 Q1-3 的三道防线中 DB CHECK 本轮暂缓、脚本断言为简化形式）。不影响本单验收（派单要求即此字面），建议后续 schema rebuild 时补真断言/CHECK。
- **run log 键（L188）**：选"同步改名"——`"factor_source": SOURCE_TAG` + `"caliber_version": CALIBER_VERSION` + `"price_caliber": "raw"`（`C2_runlog_keys`），理由（与表列名一致、避免语义歧义）已在交付说明。
- **dry-run 实跑（决定性）**：本会话以源库 `mode=ro` backup 出隔离副本，按改写后 10 列 SQL 实跑——**新行 INSERT OK + 同键 UPSERT OK（rowcount=1）、均无 `no such column`**（`C2_insert_ok`、`C2_upsert_ok`）；`ON CONFLICT(code,trade_date)` 有原 PK autoindex `(code,trade_date)` 支撑；原实时库行数恒 2728、mtime 未变（零污染）。`blockA_dryrun.json` 记录的 insert=1/upsert=1/after=2728 与本会话实证一致。**"只改表不改写入方一跑就报 no such column"的坑已拦住。**

### C-3（核心）de038 判定口径未放宽 —— ✅ 达标

`scripts/de038_parity_check.py` md5=`6df45d6971aa7667913927aaaa26e1df`（`6df45d69…`，与交付一致，`C3_md5_ok=true`）：

- **双条件过滤（L238~239）**：`WHERE trade_date=? AND price_caliber='raw' AND caliber_version=1`（`C3_double_filter_sql=true`）；防御逻辑 `if cal != "raw" or cv != 1: continue` 保留（`C3_defense_inplace`）——仅收紧、未放松。
- **阈值逐字未改（L38）**：`"indicator_rel_parity": 0.001`（`C3_thresh_0001=true`）；**未引入 A2 绝对差 0.02**（全文件无 `0.02`，`C3_no_abs002`）；macd 三项与其余 20 因子统一走 `compare_factor_maps` 相对差判据，不分层不豁免。
- **分母算法逐字未改（L119）**：`den = abs(avf) if abs(avf) > 1e-12 else (abs(bvf) if abs(bvf) > 1e-12 else 0.0)`（`C3_den_1e12=true`）——1e-12 下限 + 双侧回退 + 双侧零视为一致，原样保留。
- **未引入架构 Q2-3 的 1e-6 单边下限**（`C3_no_1e6=true`）：PM 已核实 Q2-3「改 1e-6 零成本撤回」表述不实，本单正确未采纳。
- **B 侧描述同步（L286）**：`factor_source=post_close_pipeline_raw`（`C3_factor_source_desc=true`）。
- **非阻断提示**：L397 结果字典键仍为 `"5_source_tag"`（`C3_legacy_key_5_source_tag=true`）——系第 5 项结果键名、非表列名，派单未要求改、不改不影响判定口径，属可接受遗留；如追求全表命名一致性可后续统一，不阻断本单。

### C-4 单测 9/9 与数据路径 —— ✅ 达标

- 独立复跑 `data/dsde124/test_blockB_double_filter.py`：**9/9 PASS、EXIT=0、ALL PASS**（`C4_all_pass`、`C4_pass_count=9`），与 PM 复跑一致。覆盖 V1 cv=2 排除 / V1b cv=1 保留 / V2 hfq 排除 / V3 raw v1 进对拍 / V4a-d（阈值 0.001、分母 1e-12 逐字、未引入 1e-6、双条件 SQL）/ V5 无 cv 列优雅降级 `{}`。
- **双条件 SQL 数据路径**：单测与 C-2 副本实证均确认第 2 项 SQL 可执行、factor_json 可解析；交付称双条件在 2026-11-19 命中 2728 行（全 raw/v1，双条件等效单条件），与实时库 2728 行全 raw/v1 分布一致。

### C-5 新上报既有缺陷 signals.direction —— ⚠️ 既有缺陷·如实上报合规（另立单建议）

**独立核实（生产库 mode=ro）**：

- 生产库 `signals` 表 8 列：`id / ts / code / signal_type / confidence / trigger_factor / position_suggestion / source`——**实列 `signal_type`、无 `direction`**、14 行（`C5_has_signal_type=true`、`C5_has_direction=false`、`C5_signals_rows=14`）。实测 `SELECT code, direction FROM signals` 报 `OperationalError: no such column: direction`（`C5_select_direction`）。A 侧快照表 `realtime_daily_snapshot` 有 `signal_direction` 列（与 de038 L360 注释一致）。

**三点判断**：

1. **是否既有缺陷、与本单第 2 项无关** —— **是**。de038 L360 `SELECT code, direction FROM signals` 属第 4 项（信号一致性）逻辑，本单只改造第 2 项 `b_factors()` 与 L286 描述，未触碰第 4 项；该列名错配在改造前即存在（生产库 signals 表结构非本单所改）。**确属既有缺陷、与本单无关**。
2. **交付方"不擅修、如实上报"是否符合硬边界** —— **符合**。派单/AR-053 明确"只改第 2 项 + L281，不擅修第 4 项"，交付 §四/§五如实上报、未越权改信号列引用，符合 R7/硬边界，应予肯定。
3. **是否建议 PM 另立单修第 4 项** —— **建议另立单**，理由与影响面：第 4 项因该缺陷无法在全量跑中通过，是 R5 闭环的实质阻断点之一。修法建议二选一（归架构/PM 定夺，本复核不代裁）：①把 de038 L360 的 `direction` 改为 `signal_type` 并核对取值域与 A 侧 `signal_direction` 的语义映射（若 `signal_type` 值与 `signal_direction` 不同义，需先定映射口径）；②若信号比对口径另有定义，则按定义修正 B 侧取数。影响面：仅第 4 项取数 SQL，不涉第 2 项/因子表/阈值；修复后须在第 4 项单测 + de038 全量跑中复验。**本单不修、本复核不裁定修法**。

### C-6 硬边界与 R11 三机械校验 —— ✅ 达标（附时点注记）

- **零越权**：生产业务库 `fusiontrader.db` 未写（本单全程 mode=ro）；未跑 de038 真实补跑；`data/de038/` 三份旧报告（11-13 / 11-20×2）mtime 均未变（R7）；裁定 AR-052（20:36）/AR-053（21:14）原文未改；抽查源四常量 / PM-088 / gate（仍 0/23）/ 计划任务 / admission / OOS 均未动；未判 gate、未触 OOS、未升 admission、未起子代理、未改索引主表。
- **时点注记**：生产库 `data/fusiontrader.db` mtime=`2026-11-22 00:11:18`（复核时点仍在刷新）——晚于本交付 23:53:12，系**并发在途会话写入**，不归本单（与 QA-051 S-6 / QA-054 C-7 同类 mtime 归属问题）。索引 `00-任务闭环索引.md` mtime=00:05:04 系 PM 更新状态行，非本复核改动。
- **三机械校验**：见第一节，全过。

---

## 三、结论边界（硬边界遵守）

- **复核放行 ≠ 数据实质达标 ≠ R5 闭环 ≠ de038 出实测 ≠ DS-DE-108 结案 ≠ 升 admission**。本单放行仅限「块 A 表结构 ALTER + 写入管道 + dry-run」「块 B de038 判定口径未放宽 + 9/9 单测」「零越权」。
- 真正闭环仍须：T+1 因子作业落当日因子行 → adj_factor 口径（另链）→ de038 四项重跑（含第 4 项缺陷修复）→ 另立 R11 → PM 粗评。gate1 仍 0/23，不触策略线。
- C-5 第 4 项缺陷的修法与另立单归 PM / 架构；admission 复签归守门人；本复核只裁定事实与影响范围，不代裁口径、不擅修、不写库。

---

## 四、证据路径与复跑命令

**取证目录**：`data/dsqa055/`
- `qa_verify.py`：只读复核脚本（生产库/实时库 mode=ro、副本隔离 dry-run、仅写自身 `qa_evidence.json`）
- `qa_evidence.json`：61 结论字段（C1 表结构/索引/备份、C2 dry-run 双路径、C3 源码逐字、C4 单测计数、C5 signals 列、C6 零越权 mtime）
- `c2_replica.db`：源库 mode=ro backup 的隔离副本（每次重跑覆盖重建、幂等）

**复跑命令**（工程解释器全路径）：
```bash
cd D:/文档/WorkBuddy/FusionTrader
PY="C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe"
"$PY" data/dsqa055/qa_verify.py                    # 全量只读复核，EXIT=0
"$PY" data/dsde124/test_blockB_double_filter.py    # 9/9（纯内存+源码断言）
```

**关键只读 SQL**（已含于 qa_verify.py）：
```sql
PRAGMA table_info(post_close_daily_factors);        -- 10 列、旧列名 gone
SELECT caliber_version, COUNT(*) FROM post_close_daily_factors GROUP BY caliber_version;  -- [(1,2728)]
PRAGMA index_info(ux_post_close_daily_factors_pk);  -- code,trade_date,caliber_version
PRAGMA table_info(signals);                         -- 8 列、有 signal_type 无 direction
```

---

## 五、依据清单

派单-DS-QA-055 全文；交付-DS-DE-124（DE-148）；派单-DS-DE-124；裁定-DS-AR-053（§一/§二 Q1-2/Q1-5/Q2-3、§三）；台账 PM-424/PM-428、AR-054；`scripts/dsde115_post_close_factors.py`（md5 7910ee0c、L41~55/135~170/188）、`scripts/de038_parity_check.py`（md5 6df45d69、L38/L119/L238~245/L286/L360/L397）；`data/dsde124/`（backup/blockA_fp/blockA_audit/blockA_dryrun/test）；`data/store_sys_realtime.db`、`data/fusiontrader.db`（mode=ro）；`01-红线与约束.md` R1/R5/R7/R11；`系统线任务派单编号规则.md` §五.2。

---

*测试 / 质量真独立会话 · 2026-11-22 · DS-QA-055 · R11 独立复核 · PASS_WITH_CAVEAT（达标档）*
