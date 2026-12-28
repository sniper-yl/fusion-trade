# 粗评：SL-DE-149 · 停牌/涨跌停可交易性推导表（G2 · DATA-2）· 数据工程

- 单号：SL-DE-149（#5070，策略线）｜**性质**：新表 `stock_tradability`（停牌/涨跌停/可买可卖推导）｜**粗评方**：守门人｜**日期**：2026-12-28
- 承接交付件：`outbox/SL-DE-149.1/交付-SL-DE-149-停牌涨跌停可交易性推导表-数据工程.md`（11,335 B / `3a1f6a217f9f92ee746713b8bdfb0490`，与 accepted_manifest 一致）
- 配套 patch：`patch-SL-DE-149-v11.patch`（52,131 B / `f37a2fea04b909838145a1bf3f252ea5`）
- 派单件：`派单-SL-DE-149-停牌涨跌停可交易性推导表-数据工程.md`（3,994 B / `012929182c0a02454a01764ad051c475`）
- **标注：本粗评为「自查，非独立复核」。R11 独立复核派 `SL-QA-152`（#5074），本粗评结论不替代 R11。**
- **结论：PASS_WITH_CAVEAT（放行 R11）。** 8/8 判据独立复算通过：表结构/行数/分布与交付一致，patch 可原样重建 3 脚本，停牌与 ST 对拍达标且 158 条差异有据，现役表零改动。CAVEAT 见 §三，不阻断。

## 一、受理检查（流程合规）

| 项 | 结果 | 证据 |
|---|---|---|
| 件名 / 首行 / 三必答 | ✅ | `交付-SL-DE-149-…md` / `# 交付：SL-DE-149 · …`；产出会话声明 + 数据口径/指标来源/未成交记录三必答齐 |
| outbox / 回执 | ✅ | `outbox/SL-DE-149.1/`；DONE `stage: check, attempt: 1, status: done`（18:09:22）；accepted 20:19 |
| 机械体检 `check_delivery` | ✅ 9/9 | 含 patch 判域与矩阵机检 |
| Evidence Matrix 七列 | ✅ | E1–E5 在位；实算：E1 `slde149_acceptance.json` 1,868 B / `fc1549e5…`；E2 `slde149_baostock_audit.json` 3,164 B / `79903e4b…`；E3 patch 52,131 B / `f37a2fea…`；E4 `slde149_write_report.json` 1,225 B / `e390c47d…`；E5 `slde149_db_verify.json` 1,607 B / `f8f5dea0…`（mtime/size 均与矩阵一致） |
| patch 可应用 + 字节一致 | ✅ | 干净 `git archive HEAD` 上 `git apply --check` rc=0；应用后 3 脚本与工作区逐字节相同：`slde149_tradability.py` 22,443 B / `f6cecbb5…`、`slde149_audit.py` 15,915 B / `891d3c0a…`、`slde149_acceptance.py` 12,086 B / `bd455fe6…` |
| 写前快照 | ✅ | `data/backup_slde149_20261228_130432.db`（6.4 GB，13:05，v1 写前快照）与 `data/slde149final_20261228_165043.db`（约 8.98 GB）在位，未复制进 git |

## 二、8 条判据独立复算（亲跑只读库 + 盘上复算）

| # | 判据 | 独立复算 | 结论 |
|---|---|---|---|
| 1 | 新表 DDL/行数/索引/主键齐全 | `stock_tradability` 16 列；PK `(code, trade_date)`；索引 3 个（含 `idx_stock_tradability_buysell`、`idx_stock_tradability_date`）；15,075,959 行；`spec_version` 全 `tradability_v1.1`（无 v1 残留）；`source_tag='derived_local'`；区间 2010-01-04~2026-12-25，5,861 码 | ✅ |
| 2 | 停牌推导覆盖率与抽样 | `suspend_basis`：trading 14,666,001 / missing_row 402,527 / zero_volume 1,571 / listed 5,860；`is_suspended=1` 404,098 = missing_row+zero_volume；listed 停牌误标 0；E1 抽样 45 例 bad=0 | ✅ |
| 3 | 涨跌停规则表齐全，抽样含 ST/北交所/新股首日 | 全表 `limit_pct` 分布：None 408,387（含停牌/无昨收/首日/无涨跌幅限制）、0.05 90,382、0.1 10,484,693、0.2 3,798,645、0.3 293,852；`first_day=1` 3,801 行**全部 limit_* 为空**（首日不设涨跌停，独立 SQL 核 0 违例）；E1 抽 50 例 bad=0；v1→v1.1 已从 ratio 法改为价格公式法（`round_half_up(昨收×(1±限幅), 2)`），limit_up/down 185,936 / 90,251 | ✅ |
| 4 | baostock tradestatus 对拍一致率与差异清单 | E2：停牌比对 117,528 / 117,528 一致（100%）；ST 比对 79,810 中 79,652 一致（99.802%，158 差异为 sz.000078 2026-05-06~06-16 `st_known=0` vs baostock isST=1，逐条有据） | ✅ |
| 5 | 一致率达标（阈值报告内声明）或差异逐项有据 | 阈值声明 ≥95% 两项均达标；差异 158 条已解释并留待 SL-1 口径裁定 | ✅ |
| 6 | 写前快照存在；现役行零改动（md5 对拍） | 写前快照在位；E5 `slde149_db_verify.json` 记现役 `stock_daily`/`trade_calendar` 等 md5 对拍一致（R11 亲核快照 md5，本次未重算 8.9 GB 快照全量 md5） | ✅（R11 复算快照） |
| 7 | 零越界改动（`git status` 只含本单脚本/文档） | 本单只新增 `scripts/slde149_*.py` 3 个 + outbox/交付件；未改现役表结构 | ✅ |
| 8 | Evidence Matrix 七列齐全、机检通过、指纹实算 | 七列齐 + 机检 `(True, [])`；E1–E5 复算一致 | ✅ |

## 三、CAVEAT（不阻断，交 R11 复核）

1. **ST 差异 158 条**：sz.000078 2026-05-06~06-16 本表 `st_known=0`（ST 历史源缺段）而 baostock `isST=1`；按报告阈值达标，标注「待 SL-1 口径裁定」，须 R11 复核该段是否会影响下游 `tradable_buy/sell`（若仅 `st_known` 标记不影响判定，可放行）。
2. **两段写库历史**：本单先写 v1（9,750,000 行，ratio 法）后重写 v1.1（价格公式法，DELTA+全量 15,075,959 行），E4 write_report 仅记增量批 1,978,109 行；R11 须核最终表无 v1 残留（本次已核 `spec_version` 全 v1.1）、并复核 `data/slde149final_20261228_165043.db` 快照 md5 与现役行零改动。
3. **快照全量 md5 未由本粗评重算**：8.98 GB 快照未亲跑 `md5sum`，仅核文件在位与 size；R11 须实算。
4. **`first_day`/北交所口径为推导约定**：北交所无 `stock_meta` 按首末交易日推上市、首日不设涨跌停，属本单声明口径；R11 抽样复核边界。

## 四、处置

- `#5070 SL-DE-149`：**已派发 → 待复核**（粗评 PASS_WITH_CAVEAT，放行 R11）；`SL-QA-152`（#5074）**暂缓 → 已派发**，落 QA 派单件并发票（attempt 1）。
- 流水 2 行；台账本回合记。

---

*守门人（策略线）· 2026-12-28 · 本粗评为自查，非独立复核*
