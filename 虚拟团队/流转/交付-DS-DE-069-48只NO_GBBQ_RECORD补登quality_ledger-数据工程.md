# 交付：DS-DE-069 · 48 只 NO_GBBQ_RECORD 补登 `quality_ledger`（数据工程）

> **单号**：DS-DE-069（系统线数据工程段）
> **索引**：#204 · **台账回合**：DE-075（数据工程段，前最大 DE-074）
> **承接角色**：数据工程（本会话）
> **交付时间**：2026-11-17 14:2x
> **授权/派单**：`架构授权-48只NO_GBBQ_RECORD补登quality_ledger-架构.md`（2026-11-17 11:4x，架构）§四；`派单-DS-DE-069-48只NO_GBBQ_RECORD补登quality_ledger-数据工程.md`（PM-261，2026-11-17 13:3x）
> **提示词**：见派单会话正文，本文件只留执行事实与留痕清单。

---

## 一、执行结论（一句话）

**已按架构授权 §二 字段口径 + DS-DE-008 六步，向 `quality_ledger` 补登 48 行 `issue_type='NO_GBBQ_RECORD'`（`trade_date=NULL`、`detail='COMPUTABILITY:NO_GBBQ_RECORD@gbbq_full_history_zero'`、`resolved=0`、`level_tag='advice'`），行数 581→629，仅本表变化（33 表逐表对比、其余 32 表 md5 全一致），既有 581 行零变化。**验收六项全 PASS**。**另发现并登记 2 项瑕疵（F-1 既有行口径冲突 / F-2 幂等实现偏差，均移交 PM/架构裁定，本单未自行处置）**。**

---

## 二、执行事实（DS-DE-008 六步，全程留痕 `data/de069/`，可复跑）

| 步 | 事实 | 关键证据 |
|---|---|---|
| ① 写库前备份 | `cp data/fusiontrader.db data/backup_de069/fusiontrader_before_de069_20261117_141336.db`（3,770,490,880 字节，与生产库写前**字节一致**，文件 md5 均 `0290b0dea7a125aec36607bd3ab1d254`） | `data/de069/file_md5_before.txt` |
| ② 副本验证 | 副本 `data/de069/de069_workcopy.db` 先跑 INSERT → 逐表指纹对比：**33 表中仅 `quality_ledger` 581→629 变化，其余 32 表 md5 全一致** | `data/de069/fingerprint_workcopy_after_insert.json` |
| ③ 幂等写入 | 生产库执行 INSERT 48 行（`code` 逐票取自清单，其余列同值），581→629；**二次执行验证幂等**：删 48 再插 48，总数仍 629、既有 581 未动 | `data/de069/de069_execute.log` |
| ④ 前后指纹 | 写前基线 `data/de069/fingerprint_before_de069.json`（as_of 2026-11-17T14:14:15+08:00，取字节备份）→ 写后 `data/de069/fingerprint_after_de069.json`（as_of 2026-11-17T14:20:18+08:00）；**新锚点** `data/fingerprint_after_de069.json` | `data/fingerprint_after_de069.json` |
| ⑤ 三处回写 | SL-009 §十三 注记（追加写）/ `data_source_registry` `tdx_local.notes` 追加注记（19 行不变、仅 notes 列变，其余 18 行零变化）/ 台账 `DE-075`（追加写） | `data/de069/sl009_note.txt`、`registry_before/after_de069.json` |
| ⑥ 可回滚 | 保留备份 + `data/backup_de069/rollback.sql`（仅删本单 48 行回 581；或整库 cp 备份回滚） | `data/backup_de069/rollback.sql` |

**写库脚本**：`scripts/de069_write_quality_ledger_48.py`（`fingerprint` / `insert` / `verify` 三个子命令，可复跑）；`scripts/de069_registry_write.py`（registry 注记，幂等）。

**写入批次 ts**：`2026-11-17T14:20:09.530567`（生产库）；副本 `2026-11-17T14:16:39.425484`。

---

## 三、字段口径核对（照架构授权 §二 裁定，逐列）

| 列 | 裁定值 | 实测（48 行全核） | 判定 |
|---|---|---|---|
| `code` | 逐票取自 `data/adjfactor_48norecord_verify.csv` | 48 行，与清单排序逐一致；无 `sh.600006` | ✅ |
| `trade_date` | `NULL` | 48 行全 `NULL` | ✅ |
| `issue_type` | `'NO_GBBQ_RECORD'`（新设枚举） | 48 行全 `NO_GBBQ_RECORD` | ✅ |
| `detail` | `'COMPUTABILITY:NO_GBBQ_RECORD@gbbq_full_history_zero'` | 48 行全一致 | ✅ |
| `resolved` | `0` | 48 行全 `0` | ✅ |
| `level_tag` | `'advice'` | 48 行全 `advice` | ✅ |

**口径声明**：`issue_type` 新设 `NO_GBBQ_RECORD`、`trade_date` 留 NULL 两项为架构授权 §二 裁定，数据工程**未自改**；未沿用既有 `adjfactor_backfill*` 可计算类枚举（语义不同、防 R5 口径漂移）；`detail` 不复用 `P_prev_missing`。

---

## 四、验收六项结果

| # | 验收项 | 结果 | 证据 |
|---|---|---|---|
| 1 | 行数 581→629，新增 48 行 `issue_type='NO_GBBQ_RECORD'`，code 与清单一致 | ✅ PASS | `verify` 输出：48 行、code 与清单排序一致 |
| 2 | 新行字段逐值符合 §二 裁定 | ✅ PASS | `verify` 字段核对异常 0 行（48 行全核） |
| 3 | 既有 581 行零变化 | ✅ PASS | 同算法内容 md5 前后一致 `b2b4e4e549f26dbb3cbbf573adcabbe3`（写前全表 vs 写后非本单，rows=581） |
| 4 | DS-DE-008 六步完整 | ✅ PASS | §二 六步表 + 留痕齐备 |
| 5 | 三处回写到位（24h 内） | ✅ PASS | SL-009 §十三 / registry / 台账 DE-075（本单交付时点内） |
| 6 | 零越界 | ✅ PASS | 33 表仅 quality_ledger 变化；registry 仅 tdx_local.notes 变；`adj_factor` 仍 NULL（48 只 IS NOT NULL=0）；未判准入/gate；未触样本外；未创建/修改任何 `复核报告-*.md`（R11） |

**验收六项全 PASS。**

---

## 五、留痕清单（`data/de069/` 等）

| 留痕项 | 路径 |
|---|---|
| 清单 CSV | `data/de069/adjfactor_48norecord_verify.csv`（源 `data/adjfactor_48norecord_verify.csv` 48 行） |
| 写库脚本 | `scripts/de069_write_quality_ledger_48.py` |
| registry 回写脚本 | `scripts/de069_registry_write.py` |
| 执行日志 | `data/de069/de069_execute.log` |
| 写前基线指纹 | `data/de069/fingerprint_before_de069.json`（as_of 14:14:15） |
| 副本写后指纹 | `data/de069/fingerprint_workcopy_after_insert.json` |
| 写后指纹（新锚点） | `data/de069/fingerprint_after_de069.json` = `data/fingerprint_after_de069.json`（as_of 14:20:18） |
| 备份库 | `data/backup_de069/fusiontrader_before_de069_20261117_141336.db`（md5 `0290b0de…`） |
| 回滚脚本 | `data/backup_de069/rollback.sql` |
| 副本库 | `data/de069/de069_workcopy.db` |
| 验收自检 | `data/de069/de069_acceptance.md` |
| SL-009 注记 | `data/de069/sl009_note.txt`（+ SL-009 §十三 正文） |
| registry 前后快照 | `data/de069/registry_before_de069.json` / `registry_after_de069.json` |
| 台账回合 | `data/de069/de069_de_ledger.md`（+ `05-台账.md` DE-075） |
| 文件 md5 证据 | `data/de069/file_md5_before.txt` |

---

## 六、瑕疵登记（移交 PM/架构裁定，本单未自行处置）

### F-1 · 既有行口径冲突（重要）

- **事实**：**48 只 code 全部已存在于既有 581 行中**（全表 `quality_ledger` 286 个 distinct code / 581 行）。每票既有 **2 行**：`issue_type='adjfactor_backfill_hist'`（48 行）+ `'adjfactor_backfill_hist2'`（48 行），`detail='NO_GBBQ_RECORD'`（**无 `COMPUTABILITY:` 前缀**），`trade_date`＝各票 `stock_daily` **最早交易日**（如 `sh.600070→2010-01-04`、`sz.300379→2014-01-28`，共 93 个不同值）＝**该票并无对应事件的虚假日期**（违 R1 造数风险）。
- **影响**：本单补登后，这 48 票在 `quality_ledger` 将有 **3 行**（2 行既有可计算类枚举 + 1 行本单新枚举），同一「gbbq 全历史零记录」事实被三种枚举/三行重复表达，且既有 2 行 `trade_date` 为虚假最早交易日。**另：全表另有 222 只票**（合计 270 只）同样带此既有 `detail='NO_GBBQ_RECORD'` 的 2 行，**未进本单 48 清单**。
- **派单前提核误**：派单/架构授权载明「48 只 code 既有 581 行不含这 48 只 code、纯追加无冲突」——**与实测不符**（48 只 code 全在既有 581 行内）。本单按授权边界仍执行追加（授权明确「只追加不覆盖既有 581 行」），未删改既有行。
- **建议（不代裁定）**：由 PM/架构另立单处置——如把既有 270 只（含本 48 只）`detail='NO_GBBQ_RECORD'` 口径行统一更正/标记为一致口径，或补登其余 222 只对齐本单；本单按边界不动既有 581 行。

### F-2 · 幂等实现偏差（已按等效方案执行，验证通过）

- **事实**：派单/架构授权称「`INSERT OR REPLACE` 幂等，因 `code` 主键唯一」——**实测 `code` 非主键**（主键为 `id`，`quality_ledger` 无任何二级索引，`PRAGMA index_list` 为空），`INSERT OR REPLACE` 实际**等效纯追加、不幂等**（重复执行会重复插入 48 行）。
- **处置**：本单改用**同一事务内「先删本单新枚举同 code 行（初次 0 行、绝不触既有 581 行——既有行 `issue_type` 为 `adjfactor_backfill*`）再 INSERT」**实现幂等。**二次执行验证**：删 48 再插 48，总数仍 629、既有 581 未动、字段逐值不变。**等效、已验证**，不构成口径变化。
- **建议**：无需另立单；如实登记即可。

---

## 七、零越界自述（红线自证）

- ✅ 仅补登 `quality_ledger` 48 行；既有 581 行零变化（同算法 md5 一致）。
- ✅ 其余 32 表写后 md5 全一致（含 `stock_daily`/`adj_factor`/`data_source_registry`/`etl_state` 等）。
- ✅ `data_source_registry`：仅 `tdx_local.notes` 追加注记（19 行不变、其余 18 行零变化、`quality_status`/`cover_*`/`frequency`/`kind` 全未动）。
- ✅ 未填 `adj_factor` 值（48 只 IS NOT NULL 行数=0，仍 NULL，AD-014 口径不变）。
- ✅ 未改 `src/`（仅新增 `scripts/de069_*`，不改既有代码）。
- ✅ 未判准入/gate、未触样本外、未改任何 gate 状态。
- ✅ 未创建/修改任何 `复核报告-*.md`（R11）。
- ✅ 未起子代理；本单全部由数据工程本会话执行。

---

## 八、交付后流程

- **状态**：🆕 **已交付·待独立复核**（附随独立复核单由 PM 派发，测试/质量真独立会话出具，不占 `DS-QA-###` 号）。
- **复核报告前提**（R11）：报告 mtime 须晚于派单/复核单；首屏「产出会话：测试/质量」且非 PM；能指到可复跑证据。报告未到账前不结案，**PM 禁代写**（R11）。
- **待 PM**：粗评（含 F-1/F-2 复核与处置建议收口）+ 派附随独立复核 + 索引/台账回写。

---

**依据链**：`架构授权-48只NO_GBBQ_RECORD补登quality_ledger-架构.md` §二/§三/§四；`派单-DS-DE-069-48只NO_GBBQ_RECORD补登quality_ledger-数据工程.md`；`01-红线与约束.md` R1/R5/R7/R11；`决策与口径台账.md` AD-014/AD-002/AD-020；`复核报告-阶段1-全量复权因子回填` L117-126/L270-271；`data/de069/` 全留痕。
