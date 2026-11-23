# 复核单 · DS-DE-008 V4 + DS-DE-020 合并独立复核（测试/质量）

| 项 | 内容 |
|---|---|
| 单号 | 合并复核单（DS-DE-008 V4 registry 修正 + DS-DE-020 `stock_st_period` 缺口补源） |
| 性质 | **附随独立复核**（不占 `DS-QA-###` 编号） |
| 承接角色 | **测试/质量（独立会话）** |
| 出具人 | PM |
| 出具时间 | 2026-11-14 08:3x |
| 依据 | `01-红线与约束.md` **R11**；用户 2026-11-13 23:08「后续严格按照流程来，独立复核由测试完成」；台账 `PM-174` 硬条（PM 禁止创建/修改 `复核报告-*.md`） |
| 前置状态 | 两单均已交付、已落库，PM 已完成独立核验（`PM-189`），状态＝「已交付·PM 核验通过·**待独立复核**」。**PM 核验结论只能当线索，不得引用其结论** |

---

## 一、为什么合并成一张单

两单都是**写库型交付的只读复核**（复核本身不改库、不改码，只独立重跑验证），证据文件各自独立、互不耦合，可在一个测试会话内顺序跑完，故合并派一张单。**重要**：交付件自述与 PM 核验（`PM-189`）**只能当线索**（指向要重点核的疑点），**不得引用其结论、不得在其末尾追加一段就当作复核**。必须自行重跑、自行撰写报告。

---

## 二、`DS-DE-008` V4 registry 修正必核项（❌ 为否决项，必须自己动手实测）

> 交付件：`交付-DS-DE-008-V4修正-数据工程.md`（mtime 02:30:14）；确认单：`执行确认-DS-DE-008-V4-registry修正指纹重取-PM.md`（00:45:13）；台账：`DE-050`；索引 #11。

| # | 核什么 | 怎么核 |
|---|---|---|
| 008-1 ❌ | **registry 修正属实** | 只读 SQL：`SELECT cover_start, notes FROM data_source_registry WHERE name='stock_daily'`，核对 `cover_start='2010-01-04'`、`notes` 为 V4 值（「2010-01-04 起全量覆盖；stock_daily 14,196,628 行；5,498 票；adj_factor 非空 1,916,937（13.5%）」）；registry 总行数 16 |
| 008-2 ❌ | **指纹 diff 仅 registry 变** | 读 `data/de008_v4/diff_de008_v4.json`，核对 `changed=['data_source_registry']`、`n_changed=1`、`added/removed` 为空；**独立重算** `data_source_registry` 全表内容 md5，应等于 after 值 `26b3ac8df815feeaf7ae8abcd58e218c`；before/after 两份指纹（`data/de008_v4/fingerprint_before/after_de008_v4.json`）逐表比对，其余 27 表 rows 须全等 |
| 008-3 ❌ | **新锚点与当前库全等** | 读 `data/fingerprint_after_de008_v4.json`（as_of 应为 `2026-11-14T02:27:40`，28 表），**自己只读 SQL 逐表数行数**与锚点比对（重点：`stock_daily` 14,196,628 / `stock_st_period` 1,353 / `universe_snapshot` 1,123,726 / `daily_market_cap` 13,486,834 / `trade_calendar` 4,128） |
| 008-4 ❌ | **备份可回滚** | 按 `data/backup_de008_v4/BACKUP_PATH.txt` 指向的备份库，`mode=ro` 打开，核对备份内 `data_source_registry.stock_daily` 的 `notes` 是**写前旧值**（266 字符长文本）而非新值——证明备份确为写前快照、回滚路径真实 |
| 008-5 | **SL-009 / 字典同步** | 读 `SL-009` 总表 stock_daily 行 cover_start 是否为 2010-01-04；读 `数据字典.md` §六 stock_daily 行尾是否含 02:3x 更正注记（只增不删） |
| 008-6 | **R11 时序** | `stat` 三件 mtime：确认单 00:45:13 < 执行（备份 02:23 / 锚点 02:27:40）< 交付 02:30:14 |
| 008-7 | **零越界** | 交付件 §三边界声明逐项 grep 自证：未碰 `src/`/`web/`（脚本仅 `scripts/de008_v4_*.py`）、未开 B 段闸门、幂等（UPDATE 重跑命中同一行） |

## 三、`DS-DE-020` 缺口补源必核项（❌ 为否决项，必须自己动手实测）

> 交付件：`交付-DS-DE-020-stock_st_period缺口补源-数据工程.md`（11-10 12:54~13:14）；台账：`DE-023`；索引 #38。**本单 11-10 已交付，本次未重做，只复核交付真实性**。

| # | 核什么 | 怎么核 |
|---|---|---|
| 020-1 ❌ | **24 行补入逐条在库** | **自己读交付件 §4.1 表格**（不要抄 PM 抽查的 5 条），把 24 行的 `code/start_date/end_date/status` 逐条用只读 SQL 在 `stock_st_period` 查：每条须命中且四字段全等；`note` 须含公告证据字样。**逐条计数，缺一条即否决** |
| 020-2 ❌ | **source_tag 口径在位** | 只读 SQL：`SELECT source_tag, COUNT(*) FROM stock_st_period GROUP BY source_tag`——`cninfo_fulltext` 应为 1,353 行、无 NULL、无七值外取值（`st_unknown` 应 0 行）；`end_date < start_date` 应 0 行 |
| 020-3 ❌ | **锚点链衔接无断层** | 读 `data/fingerprint_after_de020.json`（11-10 13:13:52，`stock_st_period` 应为 1,319 行）与现行锚点 `fingerprint_after_de008_v4.json`（1,353 行），自己 SQL 数当前库行数，解释 1,319→1,353 的增量归属（后续单 `DS-DE-027` 等），确认衔接一致、无异常跳变 |
| 020-4 | **五源证据在位** | `data/cninfo_st/backfill_de020/` 下：`checklist_parsed.json`（224+405 计数）、`source_evidence.json`（145 条）、`write_plan_prod.json`（24 行）逐一存在且可读；`data/backup_de020/` 备份在位（按 BACKUP_PATH.txt 只读打开可读） |
| 020-5 | **未越界** | 交付件 §五声明：仅 `stock_st_period` INSERT、未 UPDATE/DELETE 既有行；核对备份库中 `stock_st_period` 为 1,295 行（写前）→ 当前 1,353 行，差值链条自洽；`stock_st_history`/`stock_daily`/`trade_calendar`/`quality_ledger` 未被本单触碰（指纹比对） |
| 020-6 | **R11 时序** | `stat` 交付件 mtime（11-10 12:54~13:14 区间）晚于派单 mtime（11:40） |

## 四、独立性与证据要求

1. **自己跑、自己写**：报告里每个通过项都要指到「我跑的命令 + 我看到的输出/文件」。**指不出即写「未实测」，不得默认通过。**
2. **不得引用**：交付件自述、PM 核验（`PM-189`）结论、任何历史复核结论。PM 核验报告只能用来找疑点。
3. **否决项（❌）必须亲测**：做不到就在报告里显式写「未实测 + 原因」，由 PM 决定是否退回。
4. **只读库**：一律 `file:data/fusiontrader.db?mode=ro&query_only=1`（备份库同理只读打开）；**不改数据、不改码、不灌库、不判 gate、不判可用性、不触样本外**。
5. **报告首屏**须含署名行「**产出会话：测试/质量**」与出具时间，供 PM 做 R11 三条机械校验（① mtime 晚于派单/复核单 ② 署名非 PM ③ 能指到可复跑证据）。
6. **报告文件名**：`复核报告-DS-DE-008V4_DS-DE-020-合并独立复核-测试质量.md`，落 `虚拟团队/流转/`。

## 五、结论处置

- 报告到账且三条机械校验通过 → PM 回写索引 #11/#38 为「已结案」并更新台账。
- 存在否决项未过 → 报告显式点名，PM 退回数据工程返修（不自行补做）。
- 本单不判 gate、不判 `stock_st_period` 可用性、不解除任何三标记（`advice`/`system_only`/`blocked_pending_resume`）。
