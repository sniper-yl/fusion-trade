# 交付：DS-DE-071 · `quality_ledger` 旧口径止血（540 行 trade_date 置 NULL）+ 唯一索引（数据工程）

> **单号**：**DS-DE-071**（系统线数据工程段）
> **承接角色**：数据工程（独立执行）
> **交付时间**：2026-11-17 18:4x
> **授权依据**：`架构授权-quality_ledger旧口径止血与唯一索引-架构.md`（架构，mtime 2026-11-17 17:14）§〇~§三——两事项均批准，**先①后②**。
> **派单**：`派单-DS-DE-071-quality_ledger止血与唯一索引-数据工程.md`（PM-275 / 索引 #211 / 台账回合 DE-076）
> **状态**：📦 **已交付·待独立复核**（R11：附随独立复核待测试/质量真独立会话，报告未到账前不结案，PM 禁代写）
> **产出会话**：数据工程（承接角色独立执行，非 PM 代跑；未创建/修改任何 `复核报告-*.md`，R11）
> **📌 提示词**：见派单会话正文；本交付件只留占位注记。

---

## 一、执行摘要（DS-DE-008 六步，全程留痕 `data/ql_backstop/`）

| 步 | 要求 | 实测事实 | 留痕 |
|---|---|---|---|
| ① 备份+副本验证 | 备份→`data/backup_de070/`，记 md5；副本 integrity+逐表行数 | 生产库 `data/fusiontrader.db`（3,770,490,880 B，journal_mode=delete，无 WAL 残留，integrity=ok）→ `data/backup_de070/fusiontrader.db`，**md5 双方一致 `e478ad3ee928d4069f124bbd6f8adf9a`**；副本 `PRAGMA integrity_check=ok`、**33 表逐表行数与生产库全一致**（含 quality_ledger 629） | `data/backup_de070/`、`data/ql_backstop/步01_副本验证.json` |
| ② 副本预演 | 在副本跑①+②，验 540/索引/冲突 0 | 独立预演副本 `data/ql_backstop/preview_de071.db`（保留 `backup_de070/` 纯净作回滚基准）：① `UPDATE` affected=**540**、② `CREATE UNIQUE INDEX` 成功冲突 0、①后 NO_GBBQ 域 trade_date 非空=**0**、总行数 629 不变 | `data/ql_backstop/步02_副本预演.json` |
| ③ 生产库执行 | 同一事务①→校验→② | `BEGIN IMMEDIATE`：① `UPDATE` affected=**540**（=预期，未触发 ≠540 即停回滚）→ ② `CREATE UNIQUE INDEX IF NOT EXISTS` 成功冲突 0 → `COMMIT`；`PRAGMA index_list` 空→`['ux_quality_ledger_natural_key']` | `data/ql_backstop/步03_生产执行.json` |
| ④ 前后指纹 | 629 不变/分布不变/其余表 md5 全不变/新锚点 | `指纹_before.json`→`指纹_after.json`：**629 行不变**、issue_type 分布不变（48/11/285/285）、`detail='NO_GBBQ_RECORD'` 仍 **540** 行、`trade_date` 非空 **581→41**、索引 空→`ux_quality_ledger_natural_key`、**其余 32 表 md5 全不变（`md5_changed_tables=[]`）**、其余 32 表行数全不变 | `data/ql_backstop/指纹_before.json`、`指纹_after.json`、`步04_前后对比.json` |
| ⑤ 三处回写 | SL-009/registry/台账 DE-076 + de040 note | SL-009 §十四 注记 / registry `tdx_local.notes` 追加（业务字段不变）/ 台账 DE-076 / de040 note R7 追加 + 前后对比（见 §三） | 见 §三/§四 |
| ⑥ 可回滚 | `rollback.sql` | `data/backup_de070/rollback.sql`：按备份原值回填 540 行 trade_date（rowid 定位，非造数）+ `DROP INDEX IF EXISTS ux_quality_ledger_natural_key`；540 行回填值已从备份逐一导出 | `data/backup_de070/rollback.sql` |

**可复跑证据（R11 ③）**：
- 动作① SQL：`UPDATE quality_ledger SET trade_date=NULL WHERE detail='NO_GBBQ_RECORD' AND trade_date IS NOT NULL;`
- 动作② SQL：`CREATE UNIQUE INDEX IF NOT EXISTS ux_quality_ledger_natural_key ON quality_ledger(code,issue_type,COALESCE(trade_date,''),COALESCE(detail,''));`
- 回滚：`sqlite3 data/fusiontrader.db < data/backup_de070/rollback.sql`（先备份再跑）
- de040 前后对比驱动：`data/ql_backstop/de071_de040_compare.py`（重放 de040 L229~L247/L266~L275 同口径 SQL，before=备份库/after=生产库，零副作用）

---

## 二、验收七项自检（实测，非自述）

1. **受影响行 = 540** ✅——步③ `UPDATE` 后 `cur.rowcount=540`，与预期、步②预演、步①基线（540）三方一致。
2. **只 `trade_date` 1 列变** ✅——`指纹_before/after`：行数 629→629、`issue_type` 分布 48/11/285/285→不变、`detail` 分布 `NO_GBBQ_RECORD` 540→540（其余 COMPUTABILITY 各值不变）；`trade_date` 非空 581→41（41=629−48 新枚举本就 NULL−540 置 NULL）。
3. **索引建成且可见、冲突 0** ✅——`PRAGMA index_list(quality_ledger)` 执行前空 → 执行后 `['ux_quality_ledger_natural_key']`；步②预演与步③生产库**两次** `CREATE UNIQUE INDEX` 均成功（无 UNIQUE 冲突，冲突组 0）。
4. **其余表 md5 全不变** ✅——步④ `指纹_before/after` 逐表内容 md5 对比：除 `quality_ledger` 外 **32 表全部一致**（`md5_changed_tables=[]`、`rows_changed_tables=[]`）。注：此验证以**步③数据操作前后**为准；步⑤ `data_source_registry.notes` 追加 DS-DE-071 注记系**派单指定登记动作**（非数据变更，业务字段 name/kind/cover/frequency/quality_status 全不变，与 DS-DE-069 先例一致），不改变「步③未波及其他表」的结论。
5. **六步留痕齐备、回滚脚本可读** ✅——`data/ql_backstop/`：步01~步04 JSON ×4 + `指纹_before/after.json` + `preview_de071.db` + `de040_前后对比.json` + `de040_rerun_after/`；`data/backup_de070/`：备份库 + `rollback.sql`（540 行 rowid→原值 + DROP INDEX，已生成、可读、可直接 `sqlite3 <` 执行）。
6. **de040 note 更正（R7 追加）+ 前后对比** ✅——`scripts/de040_quality_ledger.py` L266~L275 note **追加一句**（原文零删改，见 §三）；重跑 de040（完整 `--stage t2` 于生产库，23/23 检查通过，note 新文案格式化正确）；前后对比 JSON：**`ql_pairs` 334→286、`ql_pairs_in_sd` 271→1、`real_rate` 0.99998091→0.99999993（diff 仅 ql_pairs 类）**；`ql_total` 629 / `ql_codes` 286 / `issue_type` 分布（48/11/285/285）/ `ql_pairs_pre2010` 11 / `sd_rows` 14,196,628 全不变。
7. **零越界自证** ✅——未做「48 票三行并存收敛」（用户已明确挂账，授权 §〇 写死不授权）；未改 `src/`（含 `src/data/storage.py` 建表 DDL，授权 §2.3 明确本单不要求改，仅登记为后续项）；未改 de040 分母 `sd_rows`/CHECKS/阈值（0.1%/0.5%/0.7/Bonferroni α 原样）；未删任何行；未改 `issue_type`/`detail`/`resolved`/`level_tag`/`id`/`ts`；未判准入/gate；未触样本外；未创建/修改任何 `复核报告-*.md`（R11）。

---

## 三、动作③：de040 note 更正（R7 追加）+ 前后对比明细

**note 变更（原文零删改，仅追加）**：`scripts/de040_quality_ledger.py` L266~L275 `real_rate` 第一条 `note` 字符串末尾追加：

> `【DS-DE-071·2026-11-17 R7 追加】detail='NO_GBBQ_RECORD'（旧口径 540 行）trade_date 已置 NULL，不计入可算性缺口分子（gbbq 全历史零记录、无事件日可锚）；可算性缺口分子现仅含 detail='COMPUTABILITY:P_prev_missing@…' 类可计算行。`

未改分母 `sd_rows`、未改 CHECKS 项、未改阈值。

**前后对比（`data/ql_backstop/de040_前后对比.json`，before=备份库[置 NULL 前] / after=生产库[置 NULL 后]，口径逐行对齐 de040 L229~L247/L266~L275）**：

| 指标 | before | after | 变化 |
|---|---|---|---|
| `ql_total`（行数） | 629 | 629 | 不变 |
| `ql_codes`（票数） | 286 | 286 | 不变 |
| `ql_unres` | 629 | 629 | 不变 |
| `issue_type` 分布 | 48/11/285/285 | 48/11/285/285 | 不变 |
| `ql_pairs`（去重问题行） | 334 | 286 | −48（置 NULL 后 540 行并入 (code,NULL) 组，与新枚举 48 行 (code,NULL) 合并） |
| `ql_pairs_in_sd`（域内分子） | 271 | 1 | −270（NO_GBBQ 行 trade_date=NULL 不再匹配 stock_daily） |
| `ql_pairs_pre2010` | 11 | 11 | 不变 |
| `real_rate`（明细级） | 0.99998091 | 0.99999993 | 上升（NO_GBBQ 不再计入可算性缺口） |

**结论**：**diff 仅 `ql_pairs` 类**（`ql_pairs` / `ql_pairs_in_sd` / `real_rate` 三项）；行数 629、票数 286、`issue_type` 分布全不变——符合派单动作③「证 diff 仅 ql_pairs 类、行数/票数不变」。

**de040 完整重跑验证**：`python scripts/de040_quality_ledger.py --stage t2`（monkeypatch `EVID`→`data/ql_backstop/de040_rerun_after/` 防污染 `data/de040/`）——运行无报错、note 新文案 `%` 格式化正确、`check_pass_rate=23/23`、`ledger_scan.quality_ledger.rows=629`、`distinct_problem_records=286`。

---

## 四、步⑤三处回写（已完成）

| 处 | 内容 | 位置 |
|---|---|---|
| SL-009 | §十四 回写注记 · quality_ledger 旧口径止血与唯一索引（DS-DE-071，2026-11-17，追加写·正文一字未改） | `虚拟团队/流转/底座-双线数据需求总表与接入手续-守门人.md` §十四 |
| data_source_registry | `tdx_local.notes` 追加 DS-DE-071 注记（结构变更登记；业务字段 name/kind/cover/frequency/quality_status 全不变，与 DS-DE-069 先例一致） | `data_source_registry` 表 `tdx_local` 行 |
| 台账 | 回合 DE-076（数据工程段，前最大 DE-075，独立递增；索引 #211 / 派单回合 PM-275） | `虚拟团队/05-台账.md` DE-076 |

---

## 五、边界与遗留登记

- **边界全守**：仅改 `trade_date` 1 列 + 建唯一索引 + de040 note 文案；未改 `issue_type`/`detail`/`resolved`/`level_tag`/`id`/`ts`/行数；未删任何行；未做「48 票三行并存收敛」（挂账）；未改 `src/`（含 `storage.py`）；未改 de040 分母/CHECKS/阈值；未判准入/gate；未触样本外；未创建/修改任何 `复核报告-*.md`（R11）。
- **⚠️ 遗留（移交 PM/架构，本单不自行处置）**：
  1. **48 票三行并存收敛**：用户已明确挂账、授权 §〇 写死不授权本单做；仍待 PM/架构另立单处置（DS-DE-069 交付 §六 F-1/F-2 与 `复核报告-DS-DE-069-测试质量.md` §四 已登记）。
  2. **`storage.py` 建表 DDL 登记**：授权 §2.3 明确本单不要求改，仅登记为后续项（唯一索引是否固化进建表 DDL 待架构/开发另单）。
  3. **`data_source_registry.notes` 注记**：系派单指定登记动作，非数据变更；如验收方要求「业务数据表 md5 全不变」口径排除登记表注记，已在 §二第 4 项说明。
- **附随独立复核**：待测试/质量真独立会话（R11/SL-050，报告未到账前不结案；PM 禁代写、禁起子代理自兼复核）。

---

## 六、依据链

`架构授权-quality_ledger旧口径止血与唯一索引-架构.md`（§〇~§三）；`派单-DS-DE-071-quality_ledger止血与唯一索引-数据工程.md`（PM-275/DE-076）；`01-红线与约束.md` R1/R5/R7/R11；`流转/台账回合编号规则.md`（唯一权威）；`scripts/de040_quality_ledger.py` L229~L247/L266~L275；`data/ql_backstop/`（步01~步04 + 指纹×2 + preview + 前后对比 + 重跑）；`data/backup_de070/`（备份 + rollback.sql）；`复核报告-DS-DE-069-测试质量.md` §四（F-1/F-2 依据）。
