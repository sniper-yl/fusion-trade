# 派单：DS-DE-069 · 48 只 NO_GBBQ_RECORD 补登 `quality_ledger`（数据工程）

> **单号**：DS-DE-069（系统线数据工程段，前最大 DS-DE-068，落盘前 `grep -c "DS-DE-069"`=0 未占用）
> **索引**：#204（接 #203 DS-AR-036，编号顺延）
> **台账回合**：PM-261（PM 段，前最大 PM-260，自递增）
> **承接角色**：数据工程
> **派发方**：PM（系统线）
> **派发时间**：2026-11-17 13:3x
> **触发**：架构授权确认件 `架构授权-48只NO_GBBQ_RECORD补登quality_ledger-架构.md`（2026-11-17 11:4x）§四 已授权数据工程执行；用户 2026-11-17 指令「按架构授权 §四 派发数据工程执行单」。
> **📌 提示词见会话正文，本文件只留占位注记；承接角色按会话正文提示词执行**
> **状态**：🆕 **已派发生效·在途**（待数据工程执行交付）

---

## 一、授权依据与执行对象

- **授权来源**：`架构授权-48只NO_GBBQ_RECORD补登quality_ledger-架构.md`（2026-11-17 11:4x，架构）§四——授权数据工程走 `DS-DE-008` 六步写库 + 附随独立复核。
- **清单来源**：`data/adjfactor_48norecord_verify.csv`（48 行，字段 `code / included_in_whitelist / gbbq_has_record / stock_daily_rows / adj_factor_nonnull`）。
- **目标表**：`quality_ledger`（现有 581 行，`issue_type` 三枚举 `adjfactor_backfill`/`adjfactor_backfill_hist`/`adjfactor_backfill_hist2`，`level_tag=advice`、`resolved=0`）。
- **补登量**：48 行（每票 1 行，`code` 取自清单，其余列同值），只追加不覆盖既有 581 行。

---

## 二、字段口径（照架构授权 §二 裁定，逐列填入）

| 列 | 值 | 说明 |
|---|---|---|
| `code` | `<逐票取自 data/adjfactor_48norecord_verify.csv 的 code 列>` | 48 票代码，如 `sh.600070`、`sz.300379` 等 |
| `trade_date` | `NULL` | 48 只票 gbbq 全历史零记录，**无任何事件日可锚定**；取「最早交易日」会造出虚假日期（R1），故留 NULL |
| `issue_type` | `'NO_GBBQ_RECORD'` | **新设枚举**（不复用既有 3 个可计算类枚举）。48 只属「gbbq 全历史零记录、无事件可锚定」，语义与既有 `adjfactor_backfill*`（可计算、有事件日）不同，沿用会混淆口径（R5） |
| `detail` | `'COMPUTABILITY:NO_GBBQ_RECORD@gbbq_full_history_zero'` | 体现「gbbq 全历史零记录、无可计算依据、故留 NULL」语义，格式沿用既有 `COMPUTABILITY:<类>@<锚>`、`@` 后锚定状态而非日期 |
| `resolved` | `0` | 既有 581 行 `resolved` 全为 0，48 只 `adj_factor` 仍 NULL（未解决），沿用 0 |
| `level_tag` | `'advice'` | 既有 581 行 `level_tag` 全为 `advice`，沿用 |

> **关键口径**：`trade_date` 留 `NULL`（不取「最早交易日」——造虚假日期、违 R1）；`issue_type` 新设 `NO_GBBQ_RECORD`（不沿用既有 3 枚举——语义不同、混用即口径漂移 R5）。

---

## 三、执行要求（DS-DE-008 六步，全程只读核验、不改业务逻辑）

1. **写库前备份**：`cp data/fusiontrader.db data/backup_de069/fusiontrader_before_de069_<时点>.db`
2. **副本验证**：在副本上先跑 `INSERT`，逐表对比前后指纹（行数、md5），仅 `quality_ledger` 行数 581→629、仅本表变化、其余表 md5 不变
3. **幂等写入**：`INSERT INTO quality_ledger (code, trade_date, issue_type, detail, resolved, level_tag) VALUES (?, NULL, 'NO_GBBQ_RECORD', 'COMPUTABILITY:NO_GBBQ_RECORD@gbbq_full_history_zero', 0, 'advice')`；因 `code` 主键唯一、48 只 code 既有 581 行不含、纯追加无冲突，可用 `INSERT OR REPLACE` 幂等
4. **前后指纹**：生成 `data/fingerprint_after_de069.json`（带基准时点），含各表行数、md5、变化表清单
5. **三处回写（24h 内）**：
   - SL-009 状态列追加注记：`DATA-069`（48 只 NO_GBBQ_RECORD 补登，`quality_ledger` 581→629、issue_type 新设 NO_GBBQ_RECORD 48 行、单源 tdx_gbbq 口径）
   - `data_source_registry`：新增/更新对应行（如有）
   - 台账回合 `DE-075` 登记（数据工程段，含：执行事实、指纹锚点、留痕路径、单源标记）
6. **可回滚**：保留备份 `fusiontrader_before_de069_<时点>.db` + `rollback.sql`

---

## 四、留痕清单（落 `data/de069/`，可复跑、不覆盖历史）

| 留痕项 | 路径 |
|---|---|
| 清单 CSV | `data/de069/adjfactor_48norecord_verify.csv`（复制自源） |
| 写库脚本 | `scripts/de069_write_quality_ledger_48.py` |
| 执行日志 | `data/de069/de069_execute.log` |
| 前后指纹 | `data/de069/fingerprint_before_de069.json` / `fingerprint_after_de069.json` |
| 备份库 | `data/backup_de069/fusiontrader_before_de069_<时点>.db` |
| 回滚脚本 | `data/backup_de069/rollback.sql` |
| SL-009 注记 | `data/de069/sl009_note.txt` |
| 台账回合 | `data/de069/de069_de_ledger.md` |

---

## 五、验收标准（六项全 PASS 即放行）

| # | 验收项 | 判定 |
|---|---|---|
| 1 | `quality_ledger` 行数 581→629，新增 48 行 `issue_type='NO_GBBQ_RECORD'` | 逐行核对 `code` 与 48 清单一致 |
| 2 | 新行字段逐值符合 §二 裁定（`issue_type`、`detail`、`trade_date=NULL`、`resolved=0`、`level_tag=advice`） | 抽样 10 行逐字段核对 |
| 3 | 既有 581 行**零变化**（行数、md5、各字段值） | `quality_ledger` 既有行 md5 前后一致 |
| 4 | DS-DE-008 六步完整走完（备份、副本验证、幂等写入、指纹、三处回写、可回滚） | 留痕齐备、可复跑 |
| 5 | 三处回写到位（SL-009 注记、registry、台账 DE-075） | 24h 内、留痕落盘 |
| 6 | 零越界 | 不写生产库其他表、不改 registry 其他行、不改 `src/`、不判准入/gate、不触样本外 |

---

## 六、复核与闭环（R11/SL-050）

- 交付后由 PM 独立核验（粗评）+ 派发**附随独立复核单**（测试/质量真独立会话出具，不占 `DS-QA-###` 号）
- 复核报告 mtime 须晚于派单/复核单，首屏署名「测试/质量（真独立会话）」，§六 列可复跑证据
- 报告未到账前状态保持「已交付·待独立复核」，**PM 禁止创建或修改任何 `复核报告-*.md`**（R11）

---

## 七、边界与依据

- **边界**：仅补登 `quality_ledger` 48 行；不改既有 581 行、不改其他表、不改 `src/`、不改 registry 既有行、不判准入/gate、不触样本外、不填 `adj_factor` 值、不创建/修改任何 `复核报告-*.md`（R11）。
- **依据**：架构授权 `架构授权-48只NO_GBBQ_RECORD补登quality_ledger-架构.md` §二/§三/§四；`DS-DE-008` 六步写库安全；`quality_ledger` 既有 581 行实证；`决策与口径台账.md` AD-014/AD-002/AD-020；R1/R4/R5/R7/R11/SL-050。
- **编号**：DS-DE-069（DE 段，前最大 DS-DE-068），索引 #204，台账 PM-261 / DE-075。

---

## 八、提示词

📌 **提示词（给数据工程，DS-DE-069 48 只 NO_GBBQ_RECORD 补登 quality_ledger）**：

> 执行架构授权 `架构授权-48只NO_GBBQ_RECORD补登quality_ledger-架构.md` §四：按 `data/adjfactor_48norecord_verify.csv` 48 只清单，向 `quality_ledger` 追加 48 行 `issue_type='NO_GBBQ_RECORD'`、`trade_date=NULL`、`detail='COMPUTABILITY:NO_GBBQ_RECORD@gbbq_full_history_zero'`、`resolved=0`、`level_tag='advice'`。走 **DS-DE-008 六步**：备份→副本验证→幂等 INSERT→前后指纹→三处回写（SL-009/registry/台账 DE-075）→可回滚。留痕落 `data/de069/` 可复跑。验收六项：行数 581→629、字段逐值符合 §二 裁定、既有 581 行零变化、六步完整、三处回写到位、零越界。交付后 PM 粗评 + 附随独立复核（测试/质量真独立）。R11 禁 PM 代写复核报告。边界：仅补登 48 行、不改既有行/其他表/registry/src/、不判 gate、不触样本外。