# 派单 · SL-QA-152 · 独立复核 SL-DE-149 停牌涨跌停可交易性推导表 · 测试质量

> **单号** SL-QA-152｜**索引** #5074｜**派单** 策略线守门人
> **角色**：测试/质量（QA）｜**优先级** P1｜**性质**：R11 独立复核（纯只读：不写库、不改现役表、不重抓源、不跑回测/OOS、不消耗 R3）
> **被复核单**：SL-DE-149（#5070，数据工程）｜**台账** SL-394

---

## §一 取件自检五要素（开工前逐项确认，会话正文回一行）

1. **单号**：`SL-QA-152`（票 `_queue/inbox/SL-QA-152.1.md`，领票后核对 attempt）；
2. **被复核件**：`虚拟团队/流转/_queue/outbox/SL-DE-149.1/交付-SL-DE-149-停牌涨跌停可交易性推导表-数据工程.md`（11,335 B / MD5 `3a1f6a217f9f92ee746713b8bdfb0490`）——**先复算 MD5，不符即停手回报**；
3. **守门人粗评**：`虚拟团队/流转/_queue/outbox/SL-DE-149.1/粗评-SL-DE-149-停牌涨跌停可交易性推导表-数据工程.md`（MD5 `a2ee95533aa88ea065f20bd31351e0e6`；**本粗评为「自查，非独立复核」，R11 须独立重跑，不采信其结论**）；
4. **派单原文**：`虚拟团队/流转/派单-SL-DE-149-停牌涨跌停可交易性推导表-数据工程.md`（3,994 B / MD5 `012929182c0a02454a01764ad051c475`）——判据 8 条 + §三 规则表为唯一验收口径；
5. **配套 patch**：`虚拟团队/流转/_queue/outbox/SL-DE-149.1/patch-SL-DE-149-v11.patch`（52,131 B / MD5 `f37a2fea04b909838145a1bf3f252ea5`）——干净 HEAD 上 `git apply --check` 复核，应用后 3 脚本与工作区逐字节比对。

## §二 复核对象与范围

- 表：`stock_tradability`（生产主库，**只读 URI** `mode=ro&query_only=1`），当前 15,075,959 行、`spec_version='tradability_v1.1'`、2010-01-04~2026-12-25、5,861 码。
- 脚本：`scripts/slde149_tradability.py`（22,443 B / `f6cecbb5…`）、`slde149_audit.py`（15,915 B / `891d3c0a…`）、`slde149_acceptance.py`（12,086 B / `bd455fe6…`）。
- 证据：`outbox/SL-DE-149.1/` 下 E1–E5（`slde149_acceptance.json`、`slde149_baostock_audit.json`、patch、`slde149_write_report.json`、`slde149_db_verify.json`）；写前快照 `data/backup_slde149_20261228_130432.db`、终态快照 `data/slde149final_20261228_165043.db`（**只读，不复制生产库**）。

## §三 R11 必核项（逐条给结论与证据，≥8 条）

1. `stock_tradability` DDL 与建表实测（16 列/PK `(code,trade_date)`/索引）；无 v1 残留（`spec_version` 全 `tradability_v1.1`）。
2. 停牌/涨跌停/零量/缺行四类分开归类（`suspend_basis` 四值 + `is_suspended`），listed 误标停牌=0、退市后仍有行=0。
3. 昨收取上一可用交易日、价格公式法 `round_half_up(昨收×(1±限幅),2)`、ST/北交所/新股首日规则；ST 取 `stock_st_history`（仅 2024-11-04 起）限制写明。
4. 写前快照（`scripts/db_snapshot.py` 产物）+ 现役 `stock_daily`/`trade_calendar` 写前后 md5 对拍复算；快照 8.98 GB 全量 md5 亲算或给出只读校验证据。
5. baostock `tradestatus`/`isST` 对拍复算（117,528 全对、ST 99.802% + 158 差异逐项），限速/只读合规；差异段 sz.000078 2026-05-06~06-16 是否影响 `tradable_buy/sell` 判定。
6. patch 可应用且与工作区 3 脚本逐字节一致（干净归档 `git apply --check` + 应用后 MD5 比对）。
7. Evidence Matrix 七列与实物逐项复算一致、禁「待填」占位；E1–E5 mtime/size/MD5 亲算。
8. 零 R3（不跑回测/OOS）、零写现役、零越界改动；复核报告落 `虚拟团队/流转/_queue/outbox/SL-QA-152.1/` 并同步 `流转/复核报告-SL-QA-152-…md`，结论仅 `通过` / `不通过`（附逐条证据）。

## §四 输出与流程

- 报告机检：`check_delivery` 通过；交付 `复核报告-SL-QA-152-独立复核-SL-DE-149-停牌涨跌停可交易性推导表-测试质量.md`，首行 `# 复核报告：SL-QA-152`。
- 复核只读；不得改主体交付件、不得代写守门人/DE 产出、不得 `git add .`/`-A`；不写台账（守门人记）。
- 结论 FAIL 须列明缺陷项与证据指针，供守门人触发 #5070 打回（`R11 FAIL 打回`）与 DE 返工。

---

*守门人（策略线）· 2026-12-28*
