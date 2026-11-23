# 复核报告 · `DS-DE-022` 附随独立复核（测试/质量，2026-11-10）

> **性质**：附随已编号 `DS-DE-022` 的独立复核 → **不占 `DS-QA-###` 号**（系统线任务派单编号规则 §五第 4 条 + §四判别表）。
> **复核对象**：`流转/交付-DS-DE-022-stock_st_period缺口补源-数据工程.md`（mtime **15:48:17**）。
> **复核单 mtime**：11-10 14:23 → 交付 15:48，**R11 时序成立**。
> **纪律**：只报不改；独立复跑**不采信自述**；生产库只读（`mode=ro` + `PRAGMA query_only=1`）；不写库、不改码、不改交付原文、不代签、不判放行；不占 `DS-QA-###` 号。
> **方法**：所有数字均独立 `sqlite3` 只读查询 + 重跑 `scripts/db_fingerprint.py` 比对，未引用交付自述数值作判据。

---

## 一、A 组 · 交付物与落盘核验（A1~A5）

| # | 项 | 独立核验结果 |
|---|---|---|
| A1 | 交付文件存在且 mtime 晚于派单 | ✅ 交付 mtime 15:48:17 > 派单 14:23，R11 时序成立 |
| A2 | 台账回合 `DE-027` 落盘 | ✅ `grep -c "^## 回合 DE-027"` = 1（本回执追加于该回合） |
| A3 | 34 行是否真在库 | ✅ 见 B2（34/34 在库） |
| A4 | 写前指纹＝旧锚点 | ✅ `fingerprint_after_de020.json` 存在（24 表，`stock_st_period`=1,319）；`fingerprint_after_de022.json` 新锚点存在（1,353）。de020 mtime 13:13:52 > DE-008 写库 13:11 → **de020 是有效「写前」锚点**（回应复核单特别提示(3)：DE-008 变更已含入 de020，零污染 diff 仅 `stock_st_period` 变化即自洽） |
| A5 | 证据文件在位 | ✅ `disposition_78.json`(360KB) / `per_item_evidence.json`(797KB) / `prewrite_audit.json` / `lday_corroboration.json`(67 条) / `profile_parsed.json` / `source_exchange.json` / `westock_probe.json` 全部存在 |

---

## 二、B 组 · 34 行补入真实性独立复跑（B1~B6，核心）

| # | 项 | 期望（自述） | 独立实测 | 判定 |
|---|---|---|---|---|
| B1 | 终态行数/票数 | 1,353 / 815 | `SELECT COUNT(*),COUNT(DISTINCT code)=`**1,353 / 815** | ✅ |
| B3 | status 分布自洽 | *ST 915 + ST 438 | `GROUP BY status`: *ST=**915**, ST=**438**, 合计=**1,353**，无第三类 status | ✅ |
| B4 | source_tag 全覆盖 | 全 `cninfo_fulltext`，空 0 | 空值=**0**；唯一值=`cninfo_fulltext` | ✅ |
| B5 | 前视/越窗防护 | start=ann 0；end<start 0；<2010-01-04 为 0 | start_date==ann_date=**0**；end<start=**0**；<2010-01-04=**0** | ✅ |
| B2 | 34 行逐条在库 | 34 全在 | 对 `disposition_78.json` 中 `inserted_row=true` 的 34 条，以主键 `(code, start_date=final_date, status)` 逐条查库：**缺失 0、end_date 不符 0** | ✅ |
| B6 | 10 行区间语义 | 起止合理、无重叠 | 抽 n14/19/25/26/30/31/32/35/36/37：start=生效日、end>start、与同 code 其他区间 **0 重叠** | ✅ |

**结论**：34 行全部真实写入，补入成立；口径无漂移。

---

## 三、C 组 · 双独立事实与渠道链（C1~C5，R1 核心）

| # | 项 | 独立实测 | 判定 |
|---|---|---|---|
| C1 | 源1 profile.dat 解析 | `profile_parsed.json`：4,920 条 / **0 坏日期** / 1994-11-01~2026-11-10 / st_name_records=**1,868** / st_distinct_codes=**744**。定性：历史简称变更日解析，非复权价反推、非无标记日反推 | ✅（详见 F-2 小差异） |
| C3 | 渠道链未跳源 | `westock_probe.json` 存在（15:05），21 样本证伪 `data_disclosure`/`data_dehydrated` 无 ST 日期字段 → 能力不符如实登记并降级到源3，非跳过 | ✅ |
| C4 | 无未释义列落库 | `stock_st_period` schema 恰 8 列（code/start_date/end_date/status/basis/source_tag/ann_date/note），无额外列 | ✅ |
| C5 | 27 条「无需补」定性 | 27 = 23 已覆盖（`covered_by_existing` 含库内真实区间，如 n1 `sz.002122` [2018-05-03,2021-06-15] *ST）+ 4 无状态变更。抽样确认**非「补不到」的托词** | ✅ |

### C2（最要紧）· 双独立事实是否真的独立 —— 逐条判

34 条 `agree_sources` 分布：
- `('cninfo_pdf','szse_change')` = **19**
- `('cninfo_pdf',)` = **13**
- `('szse_change','tdx_profile')` = **1**
- `('cninfo_pdf','tdx_profile')` = **1**

**独立判定：**
1. **21 条含 `szse_change`/`tdx_profile`**：戴帽日有 CNINFO PDF + 深交所变更表 / 本地简称表**双独立文本源** → 真双独立事实 ✅。
2. **13 条 `agree_sources=['cninfo_pdf']`**：戴帽日仅 CNINFO 单文本源；但对其逐一核 `lday_corroboration.json`，**13 条均有独立价格序列表证**——lday 为 tdx `vipdoc` 原始 OHLC，与 CNINFO 文本**异源、非同源缓存**，状态均为 `corroborated`/`partially_corroborated`。⚠️ 注意：这 13 条的 lday 条目 key 以**解除日（`end_date`）**为 target_date（例 `n19_sh.600610_2015-05-05` 对应区间 `[2014-03-28,2015-05-05)`），即印证的是「解除事件」这一独立可观测，而非戴帽日本身。
3. **结论**：R1「≥2 独立事实」**实质成立**——**无任何一行是「CNINFO + 同源缓存」**（lday 是真正异源价格序列）。但存在**结构性缺陷 F-1**（见第六節）：`agree_sources` / `independent_sources_agree` 对这 13 行记为 **1（单源）**，未把 lday 价格印证登记进结构化字段，且 lday 印证端为 `end_date` 而非 `start_date`，使「戴帽日双独立事实」在结构化层看似缺失。
4. **底线**：无造数、无同源伪装 → **R1 红线未触碰**。

---

## 四、D 组 · 写库安全五项与零污染（D1~D6，红线相关）

| # | 项 | 独立实测 | 判定 |
|---|---|---|---|
| D1 | 备份存在 | `data/backup_de022/fusiontrader_before_de022_20261110_152538.db`(3.24GB) + `BACKUP_PATH.txt` + `backup_check.json` 均存在 | ✅ |
| D2 | 副本验证 | `verify_copy.db`(3.24GB) 存在；`backup_check.json` 存在（本次复核**未重跑写入**，仅读 JSON 判定，符合「不要真写库」） | ✅ |
| D4 | 幂等 | `apply_result_prod_idempotent.json`: `decisions={'idempotent_skip_pk_exists':34}`, insert 0 | ✅ |
| D5 | 新锚点有效 | `fingerprint_after_de022.json` 有效（`stock_st_period`=1,353, md5 `68eb7cc3…`）；交付 §二/Q6 明写旧锚点 `fingerprint_after_de020.json` 声明失效 | ✅ |
| D3 | 零污染（核心） | **活库(17:00) vs 交付后指纹 `fingerprint_after_de022.json`：23 表行数+md5 全同（IDENTICAL）**；**vs 写前锚点 `fingerprint_after_de020.json`(13:13)：仅 `stock_st_period` 变化（1,319→1,353，md5 `5411eb80…`→`68eb7cc3…`），其余 22 表全同** | ✅ |

### D6 · 红线闸剔除 4 行是否正确（确定结论）

- **`sz.000693`（越窗条）**：`per_item_evidence` n=21 显示**真实在先戴帽日 `2006-05-09` 已取证**（深交所变更表「聚友网络→*ST聚友@2006-05-09」+ 撤销公告 `63446008.PDF`「自 2014 年 1 月 10 日起撤销退市风险警示」），`prior_implementation_date_de020=2006-05-09`。上游拟把 as-of 窗口边界 `2010-01-04` 当 `start_date` 写入 → **R1 禁造数**，数据工程正确拒绝并保留证据交 PM 裁定（维持窗口 / 扩窗二选一）。**剔除正确：真实戴帽日确实取得到、且已落证据，并非懒政** ✅。
- **3 条重叠**（`sz.002711`/`sh.603007`/`sh.600610`）：与库内既有区间重叠，写入＝新建冗余行，违反 `DS-AR-015` §一 → 跳过正确 ✅。

---

## 五、必答五问（结论唯一）

1. **① 交付物与落盘是否成立**：成立（A1~A5 全过；A3 抽核 10 行＋34 行逐条全在库）。
2. **② 34 行是否真实、口径是否自洽**：是。B1=1,353/815；B3 *ST 915+ST 438；B6 10 行区间无重叠。
3. **③ 双独立事实是否成立、渠道是否未跳源**：C2 实质成立（R1 未触）；C3/C4/C5 全过。
4. **④ 写库安全五项与零污染是否成立**：D1~D5 全 PASS；D3 逐表 diff 见上（仅 `stock_st_period` 变化）；D6 `sz.000693` 剔除正确。
5. **⑤ 总判定**：**可采信**（附 F-1/F-2 登记，均非阻断、非红线）。

---

## 六、缺陷登记

- **红线触碰**：**无**（R1 禁造数 / R5 口径漂移 / R7 越权 / R11 时序 / L23 前视 均未触）。
- **F-1（功能性/登记缺陷，非阻断）**：`agree_sources` / `independent_sources_agree` 结构化字段对 13 条 `cninfo_pdf`-only 行记为单源（值 1），未把 lday 价格印证登记进结构化字段；且 lday 印证端为 `end_date` 而非 `start_date`。影响：自动化读者会误判 13 行仅单源。建议：补登 `agree_sources` 含 `'lday_corroboration'` 并注明印证端（`end_date`）；或于 `disposition_78.json` 增加 `corroboration_endpoint` 字段。
- **F-2（轻微自述不一致，非阻断）**：交付 §一称 profile ST 名称 **1,871** 条，`profile_parsed.json` 实测 `st_name_records=1,868`（差 3）。不影响解析正确性（0 坏日期），建议交付文字与实测对齐。

---

## 七、边界（明确不做）

- 只报不改；未写库 / 改码 / 改交付 / 改台账（仅按「不占 QA 号」口径追加本回执至 `DE-027`）。
- 不代 PM 裁定 `sz.000693` 扩窗、17 条待复核、4 条 held 行；不动 Q7 / `quality_ledger`；不恢复策略线、不判 gate。
- 本次复核未重跑任何写入脚本（D2/D4 仅读既有 JSON 判定），严格符合「不要真写库」约束。

**依据链**：复核单-DS-DE-022、交付-DS-DE-022、`05-台账.md` DE-027、DS-AR-015、DS-DE-020、SL-009、`01-红线与约束.md` R1/R5/R11、data/de022/*、`data/fingerprint_after_de020.json`、`data/fingerprint_after_de022.json`、`scripts/db_fingerprint.py`、独立重跑 `db_fingerprint`（17:00 活库）。
