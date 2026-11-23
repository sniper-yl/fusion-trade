# 复核单 · DS-DE-069 · 48 只 NO_GBBQ_RECORD 补登 quality_ledger · 附随独立复核（测试/质量）

> **承接角色**：测试/质量（真独立会话，非 PM/守门人/架构/数据工程自兼、非编排子代理）
> **对应派单**：`派单-DS-DE-069-48只NO_GBBQ_RECORD补登quality_ledger-数据工程.md`（mtime 2026-11-17 13:35）
> **复核对象**：`交付-DS-DE-069-48只NO_GBBQ_RECORD补登quality_ledger-数据工程.md`（数据工程，mtime 2026-11-17 14:2x）
> **授权依据**：`架构授权-48只NO_GBBQ_RECORD补登quality_ledger-架构.md`（11-17 11:4x）§二/§三/§四
> **性质**：写库执行单复核——独立重跑验证「48 行真写入且口径逐列符合授权、既有 581 行与其余 32 表零变化、六步留痕完整、F-1/F-2 瑕疵登记属实」；**不采信交付自述**
> **R11**：本复核单由 PM 派发，复核报告须由测试/质量真独立会话出具；报告未到账前不结案，PM 禁代写。

---

## 一、零越权前置

本复核**只读**：生产库仅 `mode=ro` + `query_only=1`；不改库、不改交付件、不改 `src/`、不判准入/gate、不触样本外、不创建/修改本复核单以外的处置决定。

---

## 二、V1~V7 逐项复核（独立取证）

### V1 写库结果独立重跑核对
| 项 | 独立取证 | 判定标准 |
|---|---|---|
| 总行数 | `SELECT COUNT(*) FROM quality_ledger` | = 629（581+48） |
| 新行口径 | `SELECT COUNT(*) FROM quality_ledger WHERE issue_type='NO_GBBQ_RECORD' AND (trade_date IS NOT NULL OR detail<>'COMPUTABILITY:NO_GBBQ_RECORD@gbbq_full_history_zero' OR resolved<>0 OR level_tag<>'advice')` | = 0（48 行逐列符合架构授权 §二） |
| code 集合 | 与 `data/adjfactor_48norecord_verify.csv` 48 code 比对 | 完全一致；**不含 `sh.600006`**（与 DS-DE-047 严格区分） |

### V2 既有行与其余表零变化
| 项 | 独立取证 | 判定标准 |
|---|---|---|
| 既有 581 行 | 用交付件同算法 md5（排除本单 48 行）复算 | = `b2b4e4e549f26dbb3cbbf573adcabbe3` |
| 其余 32 表 | 复跑 `scripts/de069_write_quality_ledger_48.py fingerprint` 子命令对比 `data/de069/fingerprint_before_de069.json` | 仅 `quality_ledger` 变化，其余 md5 全一致 |
| `adj_factor` 仍 NULL | `SELECT COUNT(*) FROM stock_daily WHERE code IN (48 code) AND adj_factor IS NOT NULL` | = 0（AD-014 口径不变） |
| registry | 对比 `registry_before/after_de069.json` | 仅 `tdx_local.notes` 变，19 行不增删 |

### V3 DS-DE-008 六步留痕完整性
备份文件存在且 md5=`0290b0dea7a125aec36607bd3ab1d254`；`data/de069/` 留痕清单（§五 14 项）逐项在场；新锚点 `data/fingerprint_after_de069.json` 存在；`data/backup_de069/rollback.sql` 语法可读、仅删本单 48 行。

### V4 幂等声明独立验证（在副本上，不碰生产库）
交付称二次执行「先删同 code 新枚举行再 INSERT」幂等。**副本 `data/de069/de069_workcopy.db` 上重跑一次**：总数仍 629、既有行不动。⚠️ 禁止在生产库重跑写入。

### V5 F-1 瑕疵登记属实（重点独立核）
| 项 | 独立取证 | 判定标准 |
|---|---|---|
| 48 code 全在既有 581 行内 | `SELECT COUNT(DISTINCT code) FROM quality_ledger WHERE issue_type<>'NO_GBBQ_RECORD' AND code IN (SELECT code FROM quality_ledger WHERE issue_type='NO_GBBQ_RECORD')` | = 48 → **派单/授权「不含这 48 code」前提核误成立** |
| 既有虚假 trade_date | 抽查若干既有 `adjfactor_backfill_hist/hist2` 行 `detail='NO_GBBQ_RECORD'`（无前缀）的 `trade_date` | 为该票 `stock_daily` 最早交易日（无事件可锚）→ R1 风险属实 |
| 全表 540 行无前缀口径 | `SELECT COUNT(*) FROM quality_ledger WHERE detail='NO_GBBQ_RECORD'` | = 540（270 票 × 2 行），本单仅覆盖 48 票 |

**注**：F-1 处置（统一口径/补登其余 222 只/保留三行并存）**归 PM/架构后续裁定，本复核只验登记属实，不代裁定**。

### V6 F-2 幂等偏差属实
`PRAGMA index_list(quality_ledger)` / `PRAGMA table_info` 独立核：主键=`id`、`code` 非唯一 → `INSERT OR REPLACE` 确不幂等，交付改「事务内先删后插」等效方案已验证 → 登记属实。

### V7 R11 时序与零越界
①mtime 正序：派单（13:35）< 交付（14:2x）< 本复核单 < 复核报告；②报告首屏署名「产出会话：测试/质量（真独立会话）」；③可复跑证据（SQL/命令全列）。零越界：未改既有行、未判准入、未触样本外、未创建复核报告以外文件。

---

## 三、判定与产出

V1~V7 全 PASS → 建议 PM 结案（F-1 裁定另立回合）；任一 FAIL → 如实列明、退回数据工程。产出 `复核报告-DS-DE-069-测试质量.md`。
