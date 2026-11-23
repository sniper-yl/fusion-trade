# 架构授权裁定 · `quality_ledger` 旧口径止血与唯一索引（DS-AR-038）

> 出具：**架构**，2026-11-17 17:2x（mtime 晚于派单 17:1x，R11 合规）。
> 派单：`派单-DS-AR-038-quality_ledger旧口径止血与唯一索引授权-架构.md`（PM-272，索引 #208，2026-11-17 17:1x）。
> 线别：**系统线**。
> **性质：授权裁定单（+0/+0，本步只授权、不写库、不建索引、不执行）**——补齐「架构授权 → 数据工程执行」授权链。触发＝用户 17:1x「采纳你的建议去执行」（PM 对 `交付-DS-DE-069` 移交 F-1/F-2 的处置建议）。
> **依据实证（本步 mode=ro 只读实扫，不采信自述）**：`quality_ledger` 总 629 行（`NO_GBBQ_RECORD` 48 / `adjfactor_backfill` 11 / `adjfactor_backfill_hist` 285 / `adjfactor_backfill_hist2` 285）；旧口径 `detail='NO_GBBQ_RECORD'` **540 行（`trade_date` 全非空＝虚假锚点）**；48 行新枚举 `issue_type='NO_GBBQ_RECORD'`/`detail='COMPUTABILITY:NO_GBBQ_RECORD@gbbq_full_history_zero'` 为**另一批、本单不触及**；`PRAGMA index_list`＝空（无唯一索引）；表达式索引 `UNIQUE(code,issue_type,COALESCE(trade_date,''),COALESCE(detail,''))` 冲突组数＝**0**（置 NULL 后 540 行内按 (code,issue_type,detail) 亦无重复组——同票 hist+hist2 的 issue_type 不同，不冲突）。

---

## 〇、两项裁定结论（回执 PM）

| 事项 | 裁定 | 一句话理由 |
|---|---|---|
| **① 540 行旧口径 `trade_date` 置 NULL** | ✅ **批准** | 该列现填「最早交易日」对「gbbq 全历史零记录」是**虚构事件锚点**（R1 造数 + 与 DS-DE-069 新口径「无事件可锚 → NULL」自相矛盾、R5 口径漂移）；置 NULL 是**止血**（不删行、不改 issue_type/detail/批次结构、不动 48 行新枚举），且使 `de040` 缺口统计回归真实。 |
| **② 加表达式唯一索引 `ux_quality_ledger_natural_key`** | ✅ **批准**（并入同一执行单） | 预检冲突组数＝0、可直接建；表达式版（非简单版）保留「同票同 issue_type 可多笔事件日」语义、`COALESCE` 解决 SQLite NULL 互不相等（置 NULL 后 540 行仍受约束）。并入同一执行单＝一次备份、一次指纹、一次独立复核，降低写库次数与复核成本。 |

**授权边界（写死）**：本授权**仅覆盖 ① 540 行 `trade_date` 列置 NULL + ② 建 1 个表达式唯一索引**；**不改 `issue_type`/`detail`/`resolved`/`level_tag`/行数**、**不删任何行**、**不动 48 行新枚举记录**、**不做第 2 步「三行并存收敛」（用户已明确挂账不做，本单不纳入）**。数据工程走 `DS-DE-008` 六步 + 附随独立复核。

---

## 一、事项① 裁定：540 行旧口径 `trade_date` 置 NULL（✅ 批准）

### 1.1 批准理由（基于实扫证据）

1. **R1 造数风险坐实**：540 行 `detail='NO_GBBQ_RECORD'`（旧口径，即「gbbq 全历史零记录、无事件可锚」的票），其 `trade_date` 现填「该票 `stock_daily` 最早交易日」（实扫 540 行全非空）。但「全历史零记录」意味着**该票并无任何对应分红/除权事件日**——填「最早交易日」是造出一个该票并无事件发生的**虚假锚点**。
2. **R5 口径一致性冲突坐实**：DS-DE-069 已按新口径补登 48 行（`issue_type='NO_GBBQ_RECORD'`、`trade_date=NULL`、`detail='COMPUTABILITY:NO_GBBQ_RECORD@gbbq_full_history_zero'`），明确「无事件可锚 → NULL」。旧口径 540 行与这 48 行**同一事实、两种表达**（一行填最早交易日、一行填 NULL），**口径漂移**——须收敛。
3. **统计口径实害坐实（`de040`）**：`scripts/de040_quality_ledger.py` L231（`ql_pairs`＝`DISTINCT(code,trade_date)`）/ L244（`ql_pairs_in_sd`）按「落在 `stock_daily` 可算域内」统计复权可算性缺口。540 行假日期**全部落在 `stock_daily` 域内**（它们就是各票最早交易日），被计入「域内缺口」→ **缺口数虚高**（把「本无事件、可算性无缺口」的票误判为「有缺口」）。置 NULL 后这 540 行 `trade_date` 不出现在 `DISTINCT(code,trade_date)` 的「域内」匹配中，**统计回归真实**（diff 仅 `ql_pairs` 类指标，行数/票数不变——见 §1.3 口径要求）。

### 1.2 授权动作（精确到列，防越权）

```
UPDATE quality_ledger
SET trade_date = NULL
WHERE detail = 'NO_GBBQ_RECORD' AND trade_date IS NOT NULL;
-- 影响行：540（实扫预检）。只改 trade_date 1 列。
```

| 列/对象 | 处置 | 说明 |
|---|---|---|
| `trade_date` | 540 行 → `NULL` | 本授权唯一改动 |
| `issue_type` | **不动** | 保留 `adjfactor_backfill_hist`/`hist2` 批次溯源 |
| `detail` | **不动** | 保留 `NO_GBBQ_RECORD` 原值（R7 不删原文） |
| `resolved` / `level_tag` / `id` / `ts` / 行数 | **不动** | 行数仍 629 |
| 48 行新枚举（`issue_type='NO_GBBQ_RECORD'`/`detail='COMPUTABILITY:…'`） | **不动** | `trade_date` 本就 NULL，本授权 WHERE 不命中 |
| 第 2 步「三行并存收敛」 | **不做**（挂账） | 用户明确挂账，本单不纳入 |

### 1.3 `de040` 缺口统计口径表述要求（裁定第①项必答 ②）

**裁定：置 NULL 后须同步更正 `scripts/de040_quality_ledger.py` 的 `real_rate` 口径说明（L266~L275 `scope=「明细级·复权可算性」` 段），表述要求如下**：

1. **`ql_pairs`（L231，`DISTINCT(code,trade_date)`）语义变更须写明**：置 NULL 后，`quality_ledger` 中 `trade_date IS NULL` 的 540 行（`detail='NO_GBBQ_RECORD'` 旧口径）**不再计入 `DISTINCT(code,trade_date)` 的「域内可算性缺口」匹配**（NULL 不与任何 `stock_daily.trade_date` 匹配、`WHERE EXISTS` 不命中）；其统计含义从「该票某事件日缺复权」转为「该票 gbbq 全历史零记录、无事件日可锚定、可算性无缺口」——**属「无记录类」而非「可算性缺口类」**。
2. **`real_rate` 分子口径（L267~L270）**：分子 `ql_pairs_in_sd` 在置 NULL 后**自动回落**（540 行假日期不再计入域内分子），`real_rate` 回归「真实有可算性缺口的比例」。de040 该 `note` 字段须补一句：「`detail='NO_GBBQ_RECORD'`（旧口径 540 行）`trade_date` 已置 NULL，**不计入可算性缺口分子**（gbbq 全历史零记录、无事件日可锚）；可算性缺口分子现仅含 `detail='COMPUTABILITY:P_prev_missing@…'` 类可计算行」。
3. **不新增指标、不改分母**：分母 `sd_rows`（`stock_daily` 行数）不变；只更正 `note` 文案 + 确认分子自动回落，**不新增 de040 CHECKS 项、不改 0.1%/0.5%/0.7 等阈值**。
4. **交付要求**：数据工程执行单须**附带 de040 口径 `note` 更正**（改 L271~L275 `note` 字符串，R7 追加不删原 note 历史）+ 重跑 `de040` 留痕 `data/ql_backstop/`（前后 `ql_pairs`/`ql_pairs_in_sd`/`real_rate` 对比 JSON，证「diff 仅 ql_pairs 类、行数/票数不变」）。

---

## 二、事项② 裁定：加表达式唯一索引 `ux_quality_ledger_natural_key`（✅ 批准，并入同一执行单）

### 2.1 批准理由（基于预检证据）

1. **可直接建**：PM 17:1x 只读预检 + 本步实扫，**表达式版冲突组数＝0、简单版冲突组数＝0**，建索引无失败风险。
2. **为何用表达式版而非简单版 `UNIQUE(code,issue_type)`**（裁定认可派单 §三 论据）：`detail` 含 `@日期`（如 `COMPUTABILITY:P_prev_missing@2000-12-31`），设计上**同票同 issue_type 可对应多笔不同事件日的缺记录**；简单版会在将来卡死合法的多笔事件日写入。表达式版以 `COALESCE(detail,'')` 把 `detail` 纳入自然键，**保留「同 issue_type 多事件日」语义**。
3. **为何必须 `COALESCE(trade_date,'')`**：SQLite `NULL != NULL`——若直接 `UNIQUE(code,issue_type,trade_date)`，事项① 置 NULL 后这 540 行**完全不受约束**（唯一性形同虚设）。`COALESCE(trade_date,'')` 把 NULL 归一到空串，**置 NULL 后 540 行仍受唯一性约束**（540 行按 (code,issue_type,detail) 无重复组，实扫 0 冲突，可安全建）。

### 2.2 索引命名 / 列组合裁定

**批准派单 §三 给定的索引定义，命名与列组合认可**：

```sql
CREATE UNIQUE INDEX IF NOT EXISTS ux_quality_ledger_natural_key
  ON quality_ledger(code, issue_type, COALESCE(trade_date,''), COALESCE(detail,''));
```

- **命名 `ux_quality_ledger_natural_key`**：认可（`ux_` 前缀表唯一索引、`natural_key` 表自然键语义，与既有命名风格一致）。
- **列组合 `(code, issue_type, COALESCE(trade_date,''), COALESCE(detail,''))`**：认可（即「自然键」＝同票同缺陷类同事件日同说明才重复，业务上合法多笔事件日/多说明不冲突）。

### 2.3 `IF NOT EXISTS` 与幂等建索引脚本要求（裁定必答 ②）

**裁定：必须满足**：
1. **`IF NOT EXISTS` 强制**：索引 DDL 一律带 `IF NOT EXISTS`（幂等、可重跑、不报「索引已存在」）——如上定义。
2. **独立幂等脚本**：数据工程须落**独立建索引脚本**（如 `scripts/ql_ux_index.py` 或并入执行脚本的独立函数），**单独可跑、可重复跑**，脚本内先 `PRAGMA index_list` 查现状再建、建后 `PRAGMA index_list` + `EXPLAIN`/冲突复检留痕 `data/ql_backstop/`（证 0 冲突、索引已建、`code` 无重复自然键）。
3. **同步建表 DDL 裁定（边界问答「`src/data/storage.py` 建表 DDL 是否需同步索引定义」）**：**本单不要求改 `src/data/storage.py`**——本索引是**对既有生产库的一次性修复**（对已存在、无唯一约束的表补建），**不属建表 DDL 演进**。但**裁定登记一条后续项（非本单执行）**：若日后 `quality_ledger` 需重建/新库初始化，须评估是否把该唯一索引并入 `storage.py` 建表 DDL（归后续数据工程/架构变更单，本单不代决、不越权改 `src/`）。

### 2.4 并入同一执行单裁定（必答 ③）

**裁定：事项① 与事项② 并入同一张数据工程执行单**——理由：① 同表（`quality_ledger`）同批次变更，一次备份（DS-DE-008 第①步）可覆盖两动作；② 一次前后指纹（第③步）同时证「540 行 trade_date 置 NULL + 新增 1 索引」；③ 一次附随独立复核（不占 `DS-QA-###` 号）覆盖两动作，降低写库次数与复核成本；④ 事项② 的索引约束依赖事项① 的 NULL 归一（`COALESCE` 语义），两动作须同批落库才自洽。**执行顺序＝先 ① 置 NULL → 再 ② 建索引**（先归一、后加约束，避免建索引时 540 行 NULL 行语义未定）。

---

## 三、执行要求（DS-DE-008 六步 + 索引幂等 + 回滚方案）

**写库通道＝`DS-DE-008` 六步**（数据工程承接，本授权给口径与边界、不代执行）：

1. **写库前备份 + 副本验证**：备份 `data/fusiontrader.db` → `data/_backup/`（或既有备份目录），副本 `PRAGMA integrity_check` + 逐表行数/`md5` 验证一致；记备份锚点。
2. **执行 ① 置 NULL**：`UPDATE … SET trade_date=NULL WHERE detail='NO_GBBQ_RECORD' AND trade_date IS NOT NULL`，**受影响行＝540**（与实扫预检一致；若实测 ≠540 须停、回滚、报架构/PM）。
3. **执行 ② 建索引**：`CREATE UNIQUE INDEX IF NOT EXISTS ux_quality_ledger_natural_key ON quality_ledger(code,issue_type,COALESCE(trade_date,''),COALESCE(detail,''))`（幂等，冲突复检 0）。
4. **前后逐表指纹**：`quality_ledger` 行数仍 **629 不变**、`detail='NO_GBBQ_RECORD'` 仍 540 行、`issue_type` 分布不变（48/11/285/285）；**仅 `trade_date` 非空行数从 540→0（该 540 行域）回落** + `PRAGMA index_list` 由空→含 `ux_quality_ledger_natural_key`；**其余表 md5 不变**；新锚点 `data/ql_backstop/fingerprint_after.json`（带基准时点）。
5. **三处回写**：SL-009 / registry（`quality_ledger` 结构变更登记）/ 台账回合；**附 de040 口径 `note` 更正**（§1.3）+ 重跑 `de040` 留痕（前后 `ql_pairs`/`ql_pairs_in_sd`/`real_rate` 对比 JSON，证 diff 仅 ql_pairs 类、行数/票数不变）。
6. **可回滚 + 回滚方案（必答 ③）**：
   - **回滚①（置 NULL）**：备份锚点保留「原 540 行 trade_date 值」——从备份库 `SELECT code,trade_date FROM quality_ledger WHERE detail='NO_GBBQ_RECORD'` 导出 → 恢复写回（或整库从备份还原）。因 540 行原值＝各票最早交易日、可由 `stock_daily` 最早交易日**机械重算**，故即使备份丢失亦可按「该票 `stock_daily` 最早交易日」重算回滚（**仅回滚用、非重新造数**）。
   - **回滚②（建索引）**：`DROP INDEX IF EXISTS ux_quality_ledger_natural_key`（幂等、秒级、无损）。
   - **回滚触发条件**：受影响行 ≠540、或建索引冲突组 ≠0、或指纹显示非本表/非本列变化 → **立即停、回滚、报架构+PM**，不得带错写库。
   - **回滚后**：重取指纹锚点，`quality_ledger` 回到 629 行 / 无索引原状。

---

## 四、零越权声明 + 三个必答字段

1. **本步零写库/零建索引/零改码**：架构侧仅产出本授权确认件，**未写 `quality_ledger`/任何库、未建索引、未改 `src/`/`scripts/`/registry/数据字典**；本步仅 `mode=ro` 只读实扫 + 预检（留痕于本件 §〇 实扫值）。
2. **口径声明**：事项① 只改 `trade_date` 1 列（540 行）、不改 `issue_type`/`detail`/`resolved`/`level_tag`/行数、不动 48 行新枚举、不做第 2 步三行并存收敛（挂账）；事项② 只加 1 个表达式唯一索引、不改既有表结构列、不改 `de040` 阈值/分母。未动任何阈值口径（0.1%/0.5%/0.7/Bonferroni α/J1/J2 原样）。
3. **未成交/未执行记录**：无（纯授权裁定，非交易/写库任务）；不判准入/gate、不触样本外、不创建/修改任何 `复核报告-*.md`（R11）。

---

## 五、回执 PM（移交项）

- **授权链**＝用户 17:1x「采纳你的建议去执行」✅ + 架构授权确认（本件，✅ 两事项均批）→ **待数据工程执行**。
- **待 PM 推进**：① 按本件 §三 派**一张**数据工程执行单（DS-DE-008 六步，含 ① 置 NULL + ② 建索引 + de040 口径 note 更正 + 回滚留痕，先①后②、一次备份一次复核）→ ② 数据工程交付后 PM 粗评 + 附随独立复核（测试/质量真独立，不占 `DS-QA-###` 号）到账后闭环 → ③ 索引/台账回写归 PM（架构不自改索引）。
- **挂账明确**：第 2 步「48 票三行并存收敛」（旧 540 行与 48 行新枚举的进一步合并）**用户已确认挂账不做，本授权不纳入、不授权**。

**追溯链**：`交付-DS-DE-069` §六 F-1/F-2（数据工程如实登记）→ `复核报告-DS-DE-069` §四 移交项（F-1 既有行口径冲突→PM/架构、F-2 幂等定稿→架构/数据工程）→ 用户 17:1x「采纳建议执行」→ **本件（架构授权裁定）** → 数据工程执行单（待 PM 派，另立编号）→ 附随独立复核。

**依据链**：`派单-DS-AR-038-*`（PM-272，索引 #208）；`交付-DS-DE-069-48只NO_GBBQ_RECORD补登quality_ledger-数据工程.md` §六 F-1/F-2；`复核报告-DS-DE-069-测试质量.md` §四；`scripts/de040_quality_ledger.py` L229~L246/L266~L275（缺口统计口径）；本步 `mode=ro` 实扫（quality_ledger 629 行/540 旧口径行 trade_date 全非空/48 新枚举/索引空/表达式冲突组 0）；DS-AR-035 前序授权（48 行补登，`架构授权-48只NO_GBBQ_RECORD补登quality_ledger-架构.md`，`trade_date=NULL` 口径源）；`01-红线与约束.md` R1（不造数）/R5（防口径漂移）/R7（追加不删）/R11（时序+独立复核）；DS-DE-008 六步写库安全；AD-014/AD-002（gbbq 无记录留 NULL + 登台账）。
