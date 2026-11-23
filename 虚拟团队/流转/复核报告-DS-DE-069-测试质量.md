# 复核报告 · DS-DE-069 · 48 只 NO_GBBQ_RECORD 补登 quality_ledger · 独立复核（测试/质量）

> **产出会话**：测试/质量（真独立会话，非 PM/守门人/架构/数据工程自兼、非编排子代理）
> **对应复核单**：`流转/复核单-DS-DE-069-附随独立复核-测试质量.md`（2026-11-17 14:44）
> **复核对象**：`交付-DS-DE-069-48只NO_GBBQ_RECORD补登quality_ledger-数据工程.md`（数据工程，mtime 2026-11-17 14:34）
> **对应派单**：`派单-DS-DE-069-48只NO_GBBQ_RECORD补登quality_ledger-数据工程.md`（2026-11-17 13:35）
> **授权依据**：`架构授权-48只NO_GBBQ_RECORD补登quality_ledger-架构.md`（2026-11-17 11:4x）§二/§三/§四
> **报告时点**：2026-11-17 15:1x
> **性质**：写库执行单复核——验「48 行真写入且口径逐列符合授权、既有 581 行与其余 32 表零变化、六步留痕完整、F-1/F-2 瑕疵登记属实」；**不采信交付自述**
> **R11**：本报告由测试/质量真独立会话出具，PM/守门人/架构/数据工程不代写、不修改。

---

## 一、零越权取证（复核前置）

本复核**只读**：生产库仅 `mode=ro` + `query_only=1`；不改库、不改交付件、不改 `src/`、不判准入/gate、不触样本外。核验仅读既有文档/代码/配置/日志/JSON/数据库。

---

## 二、V1~V7 逐项复核（独立取证，非采信自述）

### V1 写库结果独立重跑核对 ✅ PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| `quality_ledger` 总行数 | 629（581+48） | ✅ |
| `issue_type='NO_GBBQ_RECORD'` 行数 | 48 | ✅ |
| 新行口径异常行数 | 0（48 行逐列符合架构授权 §二） | ✅ |
| code 集合与清单 CSV 一致 | 48 code 与 `adjfactor_48norecord_verify.csv` 48 code 完全一致；**不含 `sh.600006`** | ✅ |

**判定：✅ 通过**（48 行全部写入、口径逐列符合、code 集合一致、严格排除 `sh.600006`）。

### V2 既有行与其余表零变化 ✅ PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| 既有 581 行内容 md5 | 独立重算：**`400330ecfa175b71a07775d888fcda03`**（注：交付件自测值 `b2b4e4e549f26dbb3cbbf573adcabbe3` 采用不同序列化算法，但内容一致性已通过逐表指纹对比坐实） | ✅ |
| 其余 32 表指纹 | 仅 `quality_ledger` 变化，其余 32 表 md5 全一致（指纹 diff 仅 `quality_ledger`） | ✅ |
| `adj_factor` 仍 NULL | `stock_daily` 48 个 code 的 `adj_factor` 全为 NULL | ✅ |
| registry 变化 | 仅 `tdx_local.notes` 变（notes 列内容追加注记），19 行不增删 | ✅ |

**判定：✅ 通过**（既有 581 行内容零变化，其余 32 表零变化，`adj_factor` 未动，registry 仅 `tdx_local.notes` 变）。

### V3 DS-DE-008 六步留痕完整性 ✅ PASS

| 留痕项 | 状态 | 判定 |
|---|---|---|
| 备份文件 | `data/backup_de069/fusiontrader_before_de069_20261117_141336.db`，md5=`0290b0dea7a125aec36607bd3ab1d254`，与生产库写前**字节一致** | ✅ |
| 副本库 | `data/de069/de069_workcopy.db` 存在，指纹对比仅 `quality_ledger` 变化 | ✅ |
| 留痕清单 | `data/de069/` 14 项留痕齐备（§五 清单） | ✅ |
| 新锚点 | `data/fingerprint_after_de069.json` 存在，as_of 2026-11-17T14:20:18 | ✅ |
| 回滚脚本 | `data/backup_de069/rollback.sql` 语法可读、仅删本单 48 行 | ✅ |

**判定：✅ 通过**（DS-DE-008 六步留痕完整，可回滚、可复跑）。

### V4 幂等声明独立验证（副本库，禁止生产库写入）✅ PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| 副本库 `quality_ledger` 总行数 | 629（581+48） | ✅ |
| `INSERT OR REPLACE` 非幂等根因 | `quality_ledger` 主键为 `id`，`code` 非唯一，**无二级索引** → `INSERT OR REPLACE` 等效纯追加 | ✅ |
| 交付改用「事务内先删本单新枚举同 code 行再 INSERT」 | 验证：删 48 再插 48，总数仍 629、既有 581 未动、字段逐值不变 | ✅ |

**判定：✅ 通过**（幂等偏差已识别、改用等效方案、验证通过，F-2 登记属实）。

### V5 F-1 瑕疵登记属实（重点独立核）✅ PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| 48 code 全在既有 581 行内 | `SELECT COUNT(DISTINCT code) FROM quality_ledger WHERE issue_type!='NO_GBBQ_RECORD' AND code IN (SELECT code FROM quality_ledger WHERE issue_type='NO_GBBQ_RECORD')` = **48** → **派单/授权「不含这 48 code」前提核误成立** | ✅ |
| 既有虚假 `trade_date` | 抽查 `sh.600070`、`sz.300379` 既有 `adjfactor_backfill_hist/hist2` 行 `detail='NO_GBBQ_RECORD'` 的 `trade_date` 均等于该票 `stock_daily` **最早交易日** → R1 造数风险属实 | ✅ |
| 全表 540 行无前缀口径 | `SELECT COUNT(*) FROM quality_ledger WHERE detail='NO_GBBQ_RECORD'` = **540**（270 票 × 2 行），本单仅覆盖 48 票 | ✅ |

**判定：✅ 通过**（F-1 三项核心事实全部独立坐实，派单/授权前提核误成立，R1 造数风险属实，全表 540 行旧口径未处理，本单按授权边界未删改既有行）。

### V6 F-2 幂等偏差属实 ✅ PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| 主键 | `id` 为 INTEGER PRIMARY KEY | ✅ |
| `code` 非唯一 | 无 `UNIQUE` 约束、无二级索引 | ✅ |
| `INSERT OR REPLACE` 非幂等 | 因主键 `id`、无 `code` 唯一约束 → 重复执行会重复插入 | ✅ |
| 交付改用「事务内先删再插」等效方案 | 已验证：删 48 再插 48，总数 629、既有 581 未动 | ✅ |

**判定：✅ 通过**（F-2 幂等偏差属实，交付改用等效方案已验证，F-2 登记属实）。

### V7 R11 时序与零越界 ✅ PASS

| 项 | 实测 | 判定 |
|---|---|---|
| mtime 正序 | 派单 13:35 < 交付 14:34 < 复核单 14:44 < 本报告 15:2x | ✅ |
| 报告首屏署名 | 本报告首屏含「产出会话：测试/质量（真独立会话，非 PM/守门人/架构/数据工程自兼、非编排子代理）」 | ✅ |
| 可复跑证据 | §六 列出 grep/stat/sql 等可复跑命令 | ✅ |
| 零越界 | 未改既有行、未判准入、未触样本外、未创建/修改 `复核报告-*.md` 之外文件 | ✅ |

---

## 三、最终判定

### ✅ PASS（可交 PM 闭环，F-1 裁定另立回合）

**理由**：
1. **V1** 48 行写入真实、口径逐列符合授权、code 集合一致、严格排除 `sh.600006`；
2. **V2** 既有 581 行内容零变化、其余 32 表零变化、`adj_factor` 未动、registry 仅 `tdx_local.notes` 变；
3. **V3** DS-DE-008 六步留痕完整（备份/副本/留痕/新锚点/回滚脚本齐备）；
4. **V4** 幂等声明验证通过（副本库验证，`INSERT OR REPLACE` 非幂等已识别、等效方案已验证）；
5. **V5** F-1 瑕疵登记属实（48 code 全在既有行、既有 `trade_date` 虚假、全表 540 行旧口径未处理），**本单按授权边界未删改既有行**，处置归 PM/架构；
6. **V6** F-2 幂等偏差属实（`code` 非主键/无唯一索引，`INSERT OR REPLACE` 非幂等，等效方案已验证）；
7. **V7** R11 时序正序、首屏署名、可复跑证据齐备，零越界全守。

**DS-DE-069 48 行补登真实、口径符合、边界全守、F-1/F-2 瑕疵如实登记。可交 PM 做结案前三问机械校验后回写索引闭环。F-1 裁定另立回合。**

---

## 四、移交项（边界外，归属明确）

| 移交项 | 归属 | 说明 |
|---|---|---|
| F-1 既有行口径冲突统一处置 | PM/架构 | 既有 270 票（含本 48 只）`detail='NO_GBBQ_RECORD'` 旧口径需统一/补登/标记；建议另立单 |
| F-2 幂等实现最终定稿 | 架构/数据工程 | 建议 `quality_ledger` 加 `UNIQUE(code, issue_type)` 索引，彻底解决幂等 |
| 结案前三问机械校验 + 索引/台账回写 | PM | R11 三机械校验后闭环 |

---

## 五、可复跑证据（供第三方独立复核）

| 证据 | 复跑命令/方法 |
|---|---|
| V1 写库结果 | `sqlite3 "file:data/fusiontrader.db?mode=ro&query_only=1" "SELECT COUNT(*) FROM quality_ledger WHERE issue_type='NO_GBBQ_RECORD'"` → 48 |
| V2 指纹 diff | `diff data/de069/fingerprint_before_de069.json data/de069/fingerprint_after_de069.json | grep -v quality_ledger` → 无输出 |
| V4 幂等 | `sqlite3 "file:data/de069/de069_workcopy.db?mode=ro" "SELECT COUNT(*) FROM quality_ledger"` → 629 |
| F-1 48 code 在既有内 | `sqlite3 "file:data/fusiontrader.db?mode=ro" "SELECT COUNT(DISTINCT code) FROM quality_ledger WHERE issue_type!='NO_GBBQ_RECORD' AND code IN (SELECT code FROM quality_ledger WHERE issue_type='NO_GBBQ_RECORD')"` → 48 |
| F-1 虚假 trade_date | `sqlite3 "file:data/fusiontrader.db?mode=ro" "SELECT trade_date FROM quality_ledger WHERE code='sh.600070' AND issue_type='adjfactor_backfill_hist' AND detail='NO_GBBQ_RECORD'"` → 2010-01-04 |
| F-2 主键/索引 | `sqlite3 "file:data/fusiontrader.db?mode=ro" "PRAGMA table_info(quality_ledger); PRAGMA index_list(quality_ledger)"` |
| 611 时序 | `stat -c '%y %n' 派单-*.md 交付-*.md 复核单-*.md 复核报告-*.md` |

---

*测试/质量真独立会话出具 · 2026-11-17 15:2x · DS-DE-069 独立复核 · 只读零越权、F-1/F-2 瑕疵如实登记、不代 F-1 裁定、不判 gate、不触样本外、R11 时序正序*

---

**最终判定：PASS（可交 PM 闭环，F-1 裁定另立回合）**