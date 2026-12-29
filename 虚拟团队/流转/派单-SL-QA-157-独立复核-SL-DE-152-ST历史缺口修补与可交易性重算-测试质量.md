# 派单 · SL-QA-157 · 独立复核 SL-DE-152 ST 历史缺口修补与可交易性重算 · 测试质量

> **单号**：SL-QA-157（#5082，策略线）｜**预取转正式**：2026-12-29（随 #5079 粗评放行唤醒，回合 SL-421）｜**承接角色**：测试/质量（QA，R11 独立复核，报告唯一产出者）
> **被复核单**：SL-DE-152（#5079，数据工程，写库修补单）
> **R11**：适用（写库单）

---

## §一 取件自检五要素

1. **单号**：SL-QA-157（票 `inbox/SL-QA-157.1.md`，qa/check/P1/attempt=1）。
2. **被复核件**：`虚拟团队/流转/交付-SL-DE-152-ST历史缺口与可交易性重算-数据工程.md`（17,032 B / MD5 `caae80052de2074ca83d0dcac72e1097`；同稿 `_queue/outbox/SL-DE-152.2/`）。
3. **守门人粗评**：`虚拟团队/流转/粗评-SL-DE-152-ST历史缺口与可交易性重算-守门人.md`（MD5 `bc13b654d2275f47f32056b18ea38dd1`；**自查，非独立复核**——结论不采信，全部判据独立重跑）。
4. **派单原文**：`虚拟团队/流转/派单-SL-DE-152-ST历史缺口与可交易性重算-数据工程.md`（11,721 B / MD5 `73cb30574146b2ef98cdae33ce43c58d`）。
5. **配套 patch/附件**：`patch-SL-DE-152-scripts.patch`（29,048 B / `5faf57db4637de645e358ead1f2395a5`）；`scripts/slde152_st_gap_fix.py`（已入库）；evidence 15 件（`_queue/outbox/SL-DE-152.2/evidence/`：before/after rows、fingerprint before/after、verify before/after、idempotent_rerun、snapshot.txt、price_behavior_sz000078、sweep1/sweep2、tradability_before_after.csv、etl_run_log_entry、fingerprint_dump、patch_apply_check）。

## §二 复核对象与范围

- 复核 `SL-DE-152` attempt-2 交付：`stock_st_history` sz.000078 2026-05-06~2026-10-30 共 121 行 `is_st` 0→1（source_tag `baostock`→`baostock_corrected`）；`stock_tradability` 单码重算 121 行 `limit_pct` 0.10→0.05（涨跌停价/mark/tradable_* 相应变化）。
- 只读复核：不写生产库、不改现役脚本、不重抓源、不跑回测/OOS、不消耗 R3；生产库只读 URI `file:...?mode=ro&immutable=1`。

## §三 R11 必核项（逐条独立重跑）

1. **写前快照**：`data/backup_sz_000078_slde152_20261229_092711.db` 实存、9,372,573,696 B、quick_check=ok，mtime 早于写库时刻。
2. **双证核**：baostock `isST` 对 sz.000078 目标窗口逐日独立查询（或对拍 `verify_sz000078_before.json` 抽样重算）确认 121 日 db=0 / baostock=1；价格行为法逐日清单（price_behavior_sz000078.json）独立复核——确认 14 日 >5.5% 反证在案、交付以 baostock 为权威源的裁定是否有据。
3. **修补正确性**：只读实测 `stock_st_history` 目标窗口 121 行 is_st=1、source_tag=`baostock_corrected`（对照 fingerprint_after）。
4. **重算正确性**：`stock_tradability` 目标窗口 121 行 limit_pct=0.05、涨跌停价按 5% 复算逐行抽核（≥5 行手工复算，对照 tradability_before_after.csv 与 fingerprint_after 聚合值）。
5. **零越界**：fingerprint before/after 独立复跑（同 expr 只读聚合）验证 stock_daily / trade_calendar / 两表非目标行聚合逐列不变；`git status` 无 data/ 现役库外越界改动。
6. **幂等重跑**：复跑 `slde152_st_gap_fix.py`（只读模式或干跑）确认 0 diff；idempotent_rerun.json 签名复核；2026-12-28 越界行自纠事件（etl_run_log rowid=33）定性（已删/已留痕/不构成数据缺陷）。
7. **影响面**：抽查 sweep2_cninfo_baostock_before.json 中 50 只近月滞后样本 3 只，确认其差异确为 2026-11 后日期、未被本单改动。
8. **Evidence Matrix 七列**（E 项/命令/输出摘要/产物路径/mtime/size/MD5）+ mtime 整数 + 三必答三字段 + 指纹机出（`fingerprint_check.py dump --tid SL-DE-152`）；MD5 逐件复算与实物一致。

## §四 输出与流程

- 报告落 `虚拟团队/流转/_queue/outbox/SL-QA-157.1/`（命名 `复核报告-SL-QA-157-独立复核-SL-DE-152-ST历史缺口修补与可交易性重算-测试质量.md`），首行 `# 复核报告：SL-QA-157`；**同批同步一份到 `虚拟团队/流转/` 根**（DONE 接缝与结案闸门只认流转根，缺同步会被 C-6 拒收）。
- §0 独立性声明必填（未采信粗评结论，全部判据独立重跑）；结论三档 PASS / PASS_WITH_CAVEAT / FAIL；FAIL → 守门人触发打回。
- 报告完成后 `seal`（`queue_ticket.py seal --tid SL-QA-157 --role qa`）写 DONE。

*守门人（策略线）· 2026-12-29*
