# 复核单 · DS-DE-071 · `quality_ledger` 旧口径止血（540 行 trade_date 置 NULL）+ 唯一索引 · 附随独立复核（测试/质量）

> **承接角色**：测试/质量（真独立会话，非 PM/守门人/架构/数据工程自兼、非编排子代理）
> **对应派单**：`派单-DS-DE-071-quality_ledger止血与唯一索引-数据工程.md`（mtime 2026-11-17 17:23:22）
> **复核对象**：`交付-DS-DE-071-quality_ledger止血与唯一索引-数据工程.md`（数据工程，mtime 2026-11-17 18:32:50）
> **授权依据**：`架构授权-quality_ledger旧口径止血与唯一索引-架构.md`（架构，mtime 2026-11-17 17:14）§〇~§三——两事项均批准，**先①后②**。
> **性质**：写库执行单复核——验「540 行 trade_date 置 NULL 真实、唯一索引真建成、de040 note 更正、零越界、六步留痕完整」；**不采信交付自述**
> **R11**：本复核单由 PM 派发，复核报告须由测试/质量真独立会话出具；报告未到账前不结案，PM 禁代写。

---

## 一、零越权前置

本复核**只读**：生产库仅 `mode=ro` + `query_only=1`；不改库、不改交付件、不改 `src/`、不判准入/gate、不触样本外、不创建/修改本复核单以外的处置决定。

---

## 二、V1~V7 逐项复核（独立取证）

### V1 动作① 540 行 trade_date 置 NULL 真实性

| 核查项 | 独立取证命令/方法 | 判定标准 |
|---|---|---|
| 受影响行数 | `sqlite3 "file:data/fusiontrader.db?mode=ro&query_only=1" "SELECT changes()"`（或交付件引用的 `cur.rowcount=540` 与独立 `SELECT COUNT(*) FROM quality_ledger WHERE detail='NO_GBBQ_RECORD' AND trade_date IS NULL` 对比） | = 540（与授权预检、PM 17:0x 预检、交付件自测三方一致） |
| 仅 `trade_date` 1 列变 | 对比 `data/ql_backstop/指纹_before.json` 与 `指纹_after.json`：`trade_date` 非空行数 581→41（41=629−48−540），其余列/行数/分布全不变 | 完全一致 |

### V2 动作② 唯一索引真实建成

| 核查项 | 独立取证命令/方法 | 判定标准 |
|---|---|---|
| 索引存在且唯一 | `sqlite3 "file:data/fusiontrader.db?mode=ro&query_only=1" "PRAGMA index_list(quality_ledger); PRAGMA index_info(ux_quality_ledger_natural_key);"` | 含 `ux_quality_ledger_natural_key`、`unique=1` |
| 列组合正确 | `PRAGMA index_info` 返回列序为 `code, issue_type, COALESCE(trade_date,''), COALESCE(detail,'')` | 表达式版正确 |
| 冲突组数 | 交付件副本预演 & 生产库执行两次 `CREATE UNIQUE INDEX` 均成功、冲突 0 | 冲突组数 0 |

### V3 动作③ de040 note 更正（R7 追加）+ 前后对比

| 核查项 | 独立取证命令/方法 | 判定标准 |
|---|---|---|
| note 追加 | 读 `scripts/de040_quality_ledger.py` L266~L275 `note` 字符串 | 含 `【DS-DE-071·2026-11-17 R7 追加】detail='NO_GBBQ_RECORD'（旧口径 540 行）trade_date 已置 NULL，不计入可算性缺口分子…`；原文零删改、仅追加 |
| 前后对比 | 读 `data/ql_backstop/de040_前后对比.json` | `ql_pairs` 334→286、`ql_pairs_in_sd` 271→1、`real_rate` 0.99998091→0.99999993（diff 仅 ql_pairs 类）、行数/票数/分布全不变 |
| de040 完整重跑 | `python scripts/de040_quality_ledger.py --stage t2`（monkeypatch `EVID`→`data/ql_backstop/de040_rerun_after/` 防污染） | 无报错、`check_pass_rate=23/23`、`note` 新文案 `%` 格式化正确 |

### V4 DS-DE-008 六步留痕完整性

| 留痕项 | 路径 | 判定标准 |
|---|---|---|
| 备份 | `data/backup_de070/fusiontrader.db` | md5 `e478ad3ee928d4069f124bbd6f8adf9a`、与生产库写前字节一致 |
| 副本预演 | `data/ql_backstop/步02_副本预演.json` | 540 行、索引建成、冲突 0 |
| 生产执行 | `data/ql_backstop/步03_生产执行.json` | 同一事务 UPDATE→校验→CREATE INDEX、COMMIT、索引可见 |
| 前后指纹 | `data/ql_backstop/指纹_before/after.json` + `步04_前后对比.json` | 629 行不变、分布不变、32 表 md5 全一致、仅 quality_ledger 变化、trade_date 非空 581→41、索引新增 |
| 三处回写 | SL-009 §十四 / registry `tdx_local.notes` / 台账 DE-076 | 均有注记、业务字段不变 |
| de040 note 更正 | `scripts/de040_quality_ledger.py` L266~L275 | 追加而非覆盖、R7 原文保留 |
| de040 重跑前后对比 | `data/ql_backstop/de040_前后对比.json` | diff 仅 ql_pairs 类、行数/票数/分布不变 |
| 回滚脚本 | `data/backup_de070/rollback.sql` | 语法可读、含 540 行 rowid 回填 + DROP INDEX |

### V5 零越界自证（红线）

| 核查项 | 独立取证 | 判定标准 |
|---|---|---|
| 未改 `issue_type`/`detail`/`resolved`/`level_tag`/`id`/`ts` | 对比 `指纹_before/after` 的 `issue_type` 分布、行数 | 48/11/285/285、629 行全不变 |
| 未删行、未做三行并存收敛 | `SELECT COUNT(*) FROM quality_ledger`；48 行新枚举 `detail` 前缀不变 | 629 行、`detail='COMPUTABILITY:NO_GBBQ_RECORD@...'` 48 行在 |
| 未改 `src/data/storage.py` | `stat src/data/storage.py` mtime 早于本单 | 未被本单修改 |
| 未改 de040 分母/阈值 | 对比 `sd_rows`、CHECKS、阈值字面量 | 全不变 |
| 未判准入/gate、未触样本外 | 读交付件 §五 红线自证 | 无相关动作 |

### V6 R11 三机械校验（报告自证 + 复核确认）

①mtime 正序：派单 17:23:22 < 交付 18:32:50 < 本复核单 < 复核报告；
②报告首屏署名「产出会话：测试/质量（真独立会话，非 PM/守门人/架构/数据工程自兼、非编排子代理）」；
③可复跑证据（上述 SQL/命令/路径全列）。

### V7 移交项确认（不代裁定）

| 移交项 | 归属 | 复核确认 |
|---|---|---|
| 48 票三行并存收敛 | PM/架构 | ✅ 已登记挂账，本单未授权、未处置 |
| storage.py 索引固化 | 架构/开发 | ✅ 授权 §2.3 明确不要求本单改，仅登记后续项 |
| registry notes 登记性质 | PM/数据工程 | ✅ 派单指定登记动作，非数据变更，已在交付件 §二第 4 项说明 |

---

## 三、判定与产出

V1~V7 全 PASS → 建议 PM 结案；任一 FAIL → 如实列明、退回数据工程。产出 `复核报告-DS-DE-071-测试质量.md`。