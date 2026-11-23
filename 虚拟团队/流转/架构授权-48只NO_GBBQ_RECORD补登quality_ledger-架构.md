# 架构授权确认 · 48 只 NO_GBBQ_RECORD 票补登 `quality_ledger`

> 出具：**架构**，2026-11-17 11:4x。
> **性质：授权确认单（本步只授权、不写库、不执行、不产交付物）**——补齐「用户拍板 + 架构授权 → 数据工程执行」授权链的一环。
> **触发**：用户 2026-11-17 直接拍板授权补登；`复核报告-阶段1-全量复权因子回填-测试质量.md` L126/L271 明确「48 只补登 quality_ledger 须**架构另行授权**，区别于已由 `DS-DE-047` 补登的 `sh.600006` 单行，两者不同闸门、不得混同」。

---

## 〇、一句话结论（回执 PM）

**架构确认授权**：向 `quality_ledger` 追加补登 48 只 `NO_GBBQ_RECORD` 票各 1 行、共 **48 行**（清单＝`data/adjfactor_48norecord_verify.csv`），`issue_type` 裁定**新设 `NO_GBBQ_RECORD` 枚举**（不复用既有 3 个可计算类枚举）、`detail` 写 NO_GBBQ_RECORD 语义、`trade_date` 留 `NULL` + 口径说明、`level_tag=advice`、`resolved=0`；数据工程走 `DS-DE-008` 六步写库 + 附随独立复核。本授权**仅覆盖这 48 行追加**，不覆盖/不改既有 581 行、不填 `adj_factor` 值、不判准入/gate、不触样本外。

---

## 一、授权对象与清单

- **补登对象**：48 只「白名单外（`included_in_whitelist=0`）、gbbq 全历史零记录（`gbbq_has_record=0`）、库内 `adj_factor` 全 NULL（`adj_factor_nonnull=0`）」的 `NO_GBBQ_RECORD` 票。
- **清单唯一来源**：`data/adjfactor_48norecord_verify.csv`（48 数据行，字段 `code / included_in_whitelist / gbbq_has_record / stock_daily_rows / adj_factor_nonnull`；复核报告 L117-124 已独立推导确认该 48 只与「不在白名单 ∩ 有行情 ∩ gbbq 零记录」清单双向逐代码一致）。
- **写入量**：每票 1 行，共 **48 行**，**只追加、不覆盖** `quality_ledger` 既有 581 行。

> **与 `DS-DE-047` 补登的 `sh.600006`（1 行）严格区分**：那是「库内因子与本地事件不符、在回填集内、可定位具体事件日」的**可计算类缺陷**（`issue_type=adjfactor_backfill`、`trade_date=2025-07-17`、`detail=COMPUTABILITY:dividend_event_missed_in_backfill@2025-07-17`），**已由 `DS-DE-047` 单独闭环**。本授权 48 只属「gbbq 全历史零记录、无事件日可锚定、未进回填集」的**无记录类**，**两者不同闸门，本授权不含 sh.600006，不得混同**。

---

## 二、字段口径裁定（逐列，照 quality_ledger 既有行同构）

`quality_ledger` 列：`id / ts / code / trade_date / issue_type / detail / resolved / level_tag`（`id` 自增、`ts` 写入时点，由数据工程按 DS-DE-047 既有写法生成，本授权不指定）。本授权裁定**业务 5 列**：

| 列 | 裁定值 | 裁定理由（基于既有 581 行实证） |
|---|---|---|
| **`issue_type`** | **`NO_GBBQ_RECORD`（新设枚举）** | 既有 3 个枚举 `adjfactor_backfill_hist2`(285) / `adjfactor_backfill_hist`(285) / `adjfactor_backfill`(11) **全部是「可计算类」缺陷**（detail 形如 `COMPUTABILITY:P_prev_missing@日期`＝有事件、前值缺失）。48 只票是「**gbbq 全历史零记录**」——**不是 P_prev 缺失、不是可计算**，语义不同；**沿用 `adjfactor_backfill` 会把「无记录」误标成「可计算」**，造成口径漂移（R5 防混填）。故**新设 `NO_GBBQ_RECORD` 枚举**（与既有可计算类并列、区分语义）。 |
| **`detail`** | `COMPUTABILITY:NO_GBBQ_RECORD@gbbq_full_history_zero` | 体现「gbbq 全历史零记录、无可计算依据、故留 NULL」语义，**不复用 `P_prev_missing`**（那是可计算类、且须带具体缺失日，48 只无此日可带）。格式沿用既有 `COMPUTABILITY:<类>@<锚>` 风格、`@` 后锚定「gbbq_full_history_zero」这一**状态**而非日期。 |
| **`trade_date`** | **`NULL` + 口径说明** | 既有 581 行 `trade_date` 全带具体事件日（如 `P_prev_missing@2001-06-30` → 2001-06-30），因其对应「某一具体分红/除权事件日」。48 只票是「**gbbq 全历史零记录**」——**没有任何事件日可锚定**；若取「该票 `stock_daily` 最早交易日」（如 48~376 行不等）会**造出一个该票并无对应事件的日期**，属 R1 造数风险。**故 `trade_date` 留 `NULL`，并在 detail 已注明「全历史零记录」状态，不锚定虚假日期**。 |
| **`level_tag`** | `advice` | 既有 581 行 `level_tag` **全部为 `advice`**（实测 distinct=1），沿用。 |
| **`resolved`** | `0` | 既有 581 行 `resolved` **全部为 0**（实测 distinct=1）；48 只 `adj_factor` 仍 NULL（未解决），沿用 `0`。 |

**字段值汇总（数据工程照此写入，48 行逐票填 `code`，其余列同值）**：

```
code       = <逐票取自 data/adjfactor_48norecord_verify.csv 的 code 列>
trade_date = NULL
issue_type = 'NO_GBBQ_RECORD'
detail     = 'COMPUTABILITY:NO_GBBQ_RECORD@gbbq_full_history_zero'
resolved   = 0
level_tag  = 'advice'
```

> **裁定说明（回应任务书「issue_type 取值请你裁定或确认沿用」「trade_date 取值口径请你明确」）**：
> - `issue_type` **裁定新设 `NO_GBBQ_RECORD`**（不沿用既有 3 个可计算类枚举——语义不同、混用即口径漂移，见上表理由）。
> - `trade_date` **裁定留 `NULL`**（不取「该票 `stock_daily` 最早交易日」——那会造出无对应事件的虚假日期，违 R1；全历史零记录本无事件日可锚定，NULL + detail 状态说明最合规）。

---

## 三、授权边界（写死，防越权）

1. **仅补登这 48 行**：`quality_ledger` 追加 48 行（`code` 取自 48 清单，字段口径照 §二），**只追加不覆盖**既有 581 行（`sh.600006` 等既有行一字不动）。
2. **不改其他任何表/行/列**：本授权**仅限 `quality_ledger` 追加写**，不触 `stock_daily`/`adj_factor`/`data_source_registry`/`etl_state` 等任何其他表。
3. **不填 `adj_factor` 值**：48 只票 `adj_factor` **仍留 NULL**（AD-014「不启用网络源补缺」口径不变），本授权只登记缺陷、不解决缺陷。
4. **不判准入/gate、不触样本外**：纯质量台账登记，不改变任何因子准入、gate、样本外封存状态。
5. **不创建/修改任何 `复核报告-*.md`**（R11）：本授权是架构确认件，非复核报告；补登后的独立复核由数据工程/测试单另走（§四）。

---

## 四、写库通道与复核（授权数据工程执行）

- **写库通道**：授权数据工程走 **`DS-DE-008` 六步**——①写库前备份 + 副本验证 → ②`INSERT`（`INSERT OR REPLACE` 幂等，因 `code` 主键唯一、48 只既有 581 行不含这 48 只 code、纯追加无冲突）→ ③前后逐表指纹（`quality_ledger` 行数 581→629、仅本表变化、其余表 md5 不变）→ ④新锚点（`data/fingerprint_after_deXXX.json` 带基准时点）→ ⑤三处回写（SL-009 / registry / 台账回合）→ ⑥可回滚。
- **附随独立复核**：补登交付后，按 R11/SL-050 由**测试/质量真独立会话**出 `复核报告`（附随本授权，不占 `DS-QA-###` 号）；PM 粗评收口。
- **数据工程单**：本授权本身不立项数据工程执行单（那是 PM 派单职责）；架构只给出口径裁定与授权边界，数据工程承接时**以本件 §二 字段口径 + §三 边界为唯一依据**，不自改。

---

## 五、零越权声明 + 三个必答字段

1. **本步零写库**：架构侧仅产出本授权确认件，**未写 `quality_ledger`/任何库、未改代码、未改 registry、未改数据字典**。
2. **口径声明**：`issue_type` 新设 `NO_GBBQ_RECORD`、`trade_date` 留 NULL 两项**属字段口径裁定**（本授权作出），**未改既有 581 行任何取值、未改 `issue_type` 既有 3 枚举语义、未动阈值/门槛/Bonferroni α**。
3. **未成交/未执行记录**：无（纯授权确认，非交易/写库任务）。

---

## 六、回执 PM（移交项）

- 本授权链＝**用户 2026-11-17 拍板（已达成）+ 架构授权确认（本件，已达成）→ 待数据工程执行**。
- 待 PM 推进：①按本件 §四 派数据工程执行单（`DS-DE-008` 六步 + 附随独立复核）；②数据工程交付后 PM 粗评 + 独立复核报告到账后闭环；③索引/台账回写归 PM（架构侧不自改索引）。
- **追溯链**：用户拍板（2026-11-17）→ `复核报告-阶段1-全量复权因子回填` L126/L271（须架构另行授权）→ **本件（架构授权确认）** → 数据工程执行单（待派）。

**依据链**：`决策与口径台账.md` AD-014（48 只无记录票留 NULL + 登 quality_ledger、不启用网络源）/ AD-002（查失败留 NULL + 登台账）；`复核报告-阶段1-全量复权因子回填-测试质量.md` L117-124（48 只独立推导确认）/ L126（须架构另行授权）/ L270（48 清单仅作比对、复核方自建探针）；`data/adjfactor_48norecord_verify.csv`（48 行清单）；`quality_ledger` 既有 581 行实证（列结构 / `issue_type` 3 枚举 / `level_tag=advice` / `resolved=0` / `sh.600006` 行口径）；`DS-DE-008` 六步写库安全；`DS-DE-047`（sh.600006 单行补登先例，本授权严格区分不混同）；AD-020/AD-021/AD-022；R1（不造数）/R4/R5（防口径漂移）/R7/R11/SL-050。
