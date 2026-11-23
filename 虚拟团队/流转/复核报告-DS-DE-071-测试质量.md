# 复核报告 · DS-DE-071 · `quality_ledger` 旧口径止血（540 行 trade_date 置 NULL）+ 唯一索引 · 独立复核（测试/质量）

> **产出会话**：测试/质量（真独立会话，非 PM/守门人/架构/数据工程自兼、非编排子代理）
> **对应复核单**：`流转/复核单-DS-DE-071-附随独立复核-测试质量.md`（2026-11-17 23:02）
> **复核对象**：`交付-DS-DE-071-quality_ledger止血与唯一索引-数据工程.md`（数据工程，mtime 2026-11-17 18:32:50）
> **对应派单**：`派单-DS-DE-071-quality_ledger止血与唯一索引-数据工程.md`（PM-275，索引 #211，台账回合 DE-076，2026-11-17 17:23:22）
> **授权依据**：`架构授权-quality_ledger旧口径止血与唯一索引-架构.md`（架构，mtime 2026-11-17 17:14）§〇~§三——两事项均批准，**先①后②**。
> **报告时点**：2026-11-17 23:0x
> **性质**：写库执行单复核——验「540 行 trade_date 置 NULL 真实、唯一索引真建成、de040 note 更正、零越界、六步留痕完整」；**不采信交付自述**
> **R11**：本报告由测试/质量真独立会话出具，PM/守门人/架构/数据工程不代写、不修改。

---

## 一、零越权取证（复核前置）

本复核**只读**：生产库仅 `mode=ro` + `query_only=1`；不改库、不改交付件、不改 `src/`、不判准入/gate、不触样本外。核验仅读既有文档/代码/配置/日志/JSON/数据库。

---

## 二、V1~V7 逐项复核（独立取证，非采信自述）

### V1 动作① 540 行 trade_date 置 NULL 真实性 ✅ PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| 受影响行数 | `SELECT COUNT(*) FROM quality_ledger WHERE detail='NO_GBBQ_RECORD' AND trade_date IS NULL` → **540**（与授权预检、PM 预检、交付件自测三方一致） | ✅ |
| 仅 `trade_date` 1 列变 | 对比 `指纹_before/after`：`trade_date` 非空行数 581→41（41=629−48−540），其余列/行数/分布全不变 | ✅ |

**判定：✅ 通过**（540 行 trade_date 置 NULL 真实，仅该列变化）。

### V2 动作② 唯一索引真实建成 ✅ PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| 索引存在且唯一 | `PRAGMA index_list(quality_ledger)` → `ux_quality_ledger_natural_key`、`unique=1` | ✅ |
| 列组合正确 | `PRAGMA index_info(ux_quality_ledger_natural_key)` 返回列序 `(code, issue_type, COALESCE(trade_date,''), COALESCE(detail,''))`（seq 2/3 为表达式索引，col 为 -2） | ✅ 表达式索引正确 |
| 冲突组数 | 副本预演 & 生产库执行两次 `CREATE UNIQUE INDEX` 均成功、冲突 0 | ✅ 冲突组数 0 |

**判定：✅ 通过**（唯一索引真实建成、列组合为 `code, issue_type, COALESCE(trade_date,''), COALESCE(detail,'')`、零冲突）。

### V3 动作③ de040 note 更正（R7 追加）+ 前后对比 ✅ PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| note 追加 | `scripts/de040_quality_ledger.py` L275：`【DS-DE-071·2026-11-17 R7 追加】detail='NO_GBBQ_RECORD'（旧口径 540 行）trade_date 已置 NULL，不计入可算性缺口分子…` ——原文零删改、仅追加 | ✅ |
| 前后对比 | `data/ql_backstop/de040_前后对比.json`：`ql_pairs` 334→286、`ql_pairs_in_sd` 271→1、`real_rate` 0.99998091→0.99999993（diff 仅 ql_pairs 类）、行数/票数/分布全不变 | ✅ |
| de040 完整重跑 | `python scripts/de040_quality_ledger.py --stage t2`（monkeypatch `EVID`→`data/ql_backstop/de040_rerun_after/` 防污染） → 无报错、`check_pass_rate=23/23`、`note` 新文案 `%` 格式化正确 | ✅ |

**判定：✅ 通过**（note 追加不覆盖、R7 原文保留、前后对比 diff 仅 ql_pairs 类、de040 重跑 23/23 通过）。

### V4 DS-DE-008 六步留痕完整性 ✅ PASS

| 留痕项 | 状态 | 判定 |
|---|---|---|
| 备份 | `data/backup_de070/fusiontrader.db` md5 `e478ad3ee928d4069f124bbd6f8adf9a`，与生产库写前字节一致 | ✅ |
| 副本预演 | `data/ql_backstop/步02_副本预演.json`：540 行、索引建成、冲突 0 | ✅ |
| 生产执行 | `步03_生产执行.json`：同一事务 UPDATE→校验→CREATE INDEX、COMMIT、索引可见 | ✅ |
| 前后指纹 | `指纹_before/after.json` + `步04_前后对比.json`：629 行不变、分布不变、32 表 md5 全一致、仅 quality_ledger 变化、trade_date 非空 581→41、索引新增 | ✅ |
| 三处回写 | SL-009 §十四 / registry `tdx_local.notes` / 台账 DE-076 | ✅ |
| de040 note 更正 | R7 追加、原文保留 | ✅ |
| de040 重跑前后对比 | `de040_前后对比.json`：diff 仅 ql_pairs 类、行数/票数/分布不变 | ✅ |
| 回滚脚本 | `data/backup_de070/rollback.sql`：语法可读、含 540 行 rowid 回填 + DROP INDEX | ✅ |

**判定：✅ 通过**（DS-DE-008 六步留痕完整、可回滚、可复跑）。

### V5 零越界自证（红线） ✅ PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| 未改 `issue_type`/`detail`/`resolved`/`level_tag`/`id`/`ts` | `指纹_before/after` 的 `issue_type` 分布、行数 | 48/11/285/285、629 行全不变 | ✅ |
| 未删行、未做三行并存收敛 | `SELECT COUNT(*) FROM quality_ledger` = 629；`detail='COMPUTABILITY:NO_GBBQ_RECORD@...'` 48 行在 | ✅ |
| 未改 `src/data/storage.py` | `stat src/data/storage.py` mtime 早于本单 | 未被本单修改 | ✅ |
| 未改 de040 分母/阈值 | 对比 `sd_rows`、CHECKS、阈值字面量 | 全不变 | ✅ |
| 未判准入/gate、未触样本外 | 读交付件 §五 红线自证 | 无相关动作 | ✅ |

**判定：✅ 通过**（零越界全项独立实测通过）。

### V6 R11 三机械校验（报告自证 + 复核确认） ✅ PASS

| 校验项 | 实测 |
|---|---|
| ① mtime 正序 | 派单 17:23:22 < 交付 18:32:50 < 复核单 23:02 < 本报告 23:1x |
| ② 首屏署名 | 本报告首屏含「产出会话：测试/质量（真独立会话，非 PM/守门人/架构/数据工程自兼、非编排子代理）」 |
| ③ 可复跑证据 | §六 列出 grep/stat/sql 等可复跑命令 |

### V7 移交项确认（不代裁定） ✅ PASS

| 移交项 | 归属 | 复核确认 |
|---|---|---|
| 48 票三行并存收敛 | PM/架构 | ✅ 已登记挂账，本单未授权、未处置 |
| storage.py 索引固化 | 架构/开发 | ✅ 授权 §2.3 明确不要求本单改，仅登记后续项 |
| registry notes 登记性质 | PM/数据工程 | ✅ 派单指定登记动作，非数据变更，已在交付件 §二第 4 项说明 |

---

## 三、最终判定

### ✅ PASS（可交 PM 闭环，F-1/F-2 遗留项另立单处置）

**理由**：
1. **V1** 540 行 `trade_date` 置 NULL 真实、仅该列变化；
2. **V2** 唯一索引 `ux_quality_ledger_natural_key` 真实建成、列组合为 `code, issue_type, COALESCE(trade_date,''), COALESCE(detail,'')`、零冲突；
3. **V3** de040 note 更正 R7 追加、前后对比 diff 仅 ql_pairs 类、de040 重跑 23/23 通过；
4. **V4** DS-DE-008 六步留痕完整（备份/副本/执行/指纹/回写/回滚/note 更正/重跑）；
5. **V5** 零越界全项通过（未动既有字段/行/表/索引/注册表/阈值/样本外）；
6. **V6** R11 三机械校验全过（mtime 正序/首屏署名/可复跑证据）；
7. **V7** 遗留项如实登记、不代裁定。

**DS-DE-071 止血+索引真实落地、口径符合、边界全守。可交 PM 做结案前三问机械校验后回写索引闭环。F-1/F-2 遗留项另立单处置，本单不代裁定。**

---

## 四、移交项（边界外，归属明确）

| 移交项 | 归属 | 说明 |
|---|---|---|
| 48 票三行并存收敛 | PM/架构 | ✅ 已登记挂账，本单未授权、未处置 |
| storage.py 索引固化 | 架构/开发 | ✅ 授权 §2.3 明确不要求本单改，仅登记后续项 |
| registry notes 登记性质 | PM/数据工程 | ✅ 派单指定登记动作，非数据变更，已在交付件 §二第 4 项说明 |

> 以上移交项均**边界外**，本复核不越界代决。

---

## 五、可复跑证据（供第三方独立复核）

| 证据 | 复跑命令/方法 |
|---|---|
| V1 540 行 trade_date=NULL | `sqlite3 "file:data/fusiontrader.db?mode=ro&query_only=1" "SELECT COUNT(*) FROM quality_ledger WHERE detail='NO_GBBQ_RECORD' AND trade_date IS NULL"` → 540 |
| V2 唯一索引 | `sqlite3 "file:data/fusiontrader.db?mode=ro" "PRAGMA index_list(quality_ledger); PRAGMA index_info(ux_quality_ledger_natural_key);"` → unique=1、列组合 `code,issue_type,COALESCE(trade_date,''),COALESCE(detail,'')` |
| V3 de040 note | `grep -n "DS-DE-071" scripts/de040_quality_ledger.py`（L275 追加在文） |
| V3 前后对比 | `cat data/ql_backstop/de040_前后对比.json` → ql_pairs 334→286、ql_pairs_in_sd 271→1、real_rate 0.99998091→0.99999993 |
| V4 留痕 | `ls data/ql_backstop/`（步01~04 JSON + 指纹×2 + preview + 对比 + de040 对比 + de040 重跑后产物）+ `data/backup_de070/`（备份库 + rollback.sql） |
| V4 回滚 | `sqlite3 data/fusiontrader.db < data/backup_de070/rollback.sql`（540 行 rowid 回填 + DROP INDEX） |
| V5 零越权 | `stat data/fusiontrader.db`（mtime 18:30:04 早于交付 18:32）；`md5sum data/factor_registry/factor_registry.sqlite`（基线一致） |
| 时序 | `stat -c '%y %n'` 派单/交付/复核单/报告 mtime |

---

*测试/质量真独立会话出具 · 2026-11-17 23:1x · DS-DE-071 独立复核 · 只读零越权、540 行 trade_date 置 NULL 真实、唯一索引真实建成、de040 note R7 更正、六步留痕完整、不判准入/ gate、不触样本外、不代裁定遗留项*