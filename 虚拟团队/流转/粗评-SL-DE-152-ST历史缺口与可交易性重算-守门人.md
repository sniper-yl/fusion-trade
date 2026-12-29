# 粗评：SL-DE-152 · ST 历史缺口修补与可交易性重算 · 守门人（自查，非独立复核）

> **单号**：SL-DE-152（#5079，策略线）｜**粗评方**：策略线守门人（自查）｜**日期**：2026-12-29
> **被评件**：`_queue/outbox/SL-DE-152.2/交付-SL-DE-152-ST历史缺口与可交易性重算-数据工程.md`（17,032 B / MD5 `caae80052de2074ca83d0dcac72e1097`，attempt-2）；同稿 `虚拟团队/流转/交付-SL-DE-152-…md`。
> **性质声明**：本粗评为守门人自查（受理后放行 R11 的门槛粗评），不替代 R11 独立复核；SL-QA-157（#5082）唤醒后全部判据独立重跑。

---

## 一、受理检查

| 项 | 结果 |
|---|---|
| 件名/首行 | `交付-SL-DE-152-ST历史缺口与可交易性重算-数据工程.md`，首行 `# 交付：SL-DE-152 · …` ✅ |
| 三必答 | 数据口径声明 / 指标来源声明 / 未成交·未执行记录声明 三字段齐（交付头块）✅ |
| 封票回执 | `DONE_SL-DE-152.md` stage=check status=done（11:15 seal，mechanical 通过）✅ |
| patch | `patch-SL-DE-152-scripts.patch` 29,048 B / `5faf57db4637de645e358ead1f2395a5`；`scripts/slde152_st_gap_fix.py` 已入库（`e3cd5866`）✅ |
| Evidence | evidence/ 15 件（before/after rows、fingerprint before/after、verify before/after、idempotent_rerun、snapshot.txt、price_behavior、sweep1/sweep2、tradability_before_after.csv、etl_run_log_entry 等）✅ |
| 零越界 | 授权面=UPDATE stock_st_history（sz.000078 窗口行）+ stock_tradability 单码重算；fingerprint before/after 抽核：stock_daily / trade_calendar 全表指纹逐列不变 ✅ |
| 派单原文 | `派单-SL-DE-152-ST历史缺口与可交易性重算-数据工程.md`（11,721 B / `73cb30574146b2ef98cdae33ce43c58d`）✅ |

## 二、判据对照（派单 §二 硬判据 → 粗评实测）

| # | 判据 | 结果 | 守门人亲核证据 |
|---|---|---|---|
| 1 | 写前快照（db_snapshot.py） | ✅ | `data/backup_sz_000078_slde152_20261229_092711.db` 9,372,573,696 B / mtime 1798507750（09:29:10）/ quick_check=ok，实物在盘（evidence/snapshot.txt） |
| 2 | sz.000078 ST 段双证 | ✅（附 CAVEAT-1） | baostock isST 逐日=1 vs 库 121 行 is_st=0（verify_sz000078_before.json，missing_rows=0）；价格行为仅佐证 |
| 3 | 121 行修补（0→1，source_tag 改标） | ✅ | fingerprint_after：stock_st_history target_only sum(is_st) 0→121、sum(length(source_tag)) 968→2178（`baostock_corrected`） |
| 4 | stock_tradability 受影响行重算 | ✅ | fingerprint_after：target_only sum(round(limit_pct*10000)) 121000→60500（0.10→0.05），limit_up/down 价随 5% 重算 |
| 5 | 除目标行外全表零改动 | ✅ | fingerprint before/after 逐表逐列：non_target_count 与 same_code_other_dates 全等（stock_daily/trade_calendar/两表非目标行零漂移） |
| 6 | 幂等重跑 0 diff | ✅ | idempotent_rerun.json：签名相等（4,124 行 sig `5fa5292e…` before=after） |
| 7 | 零越界（授权面外零写） | ✅（附注） | 幂等重跑曾补出 2026-12-28 越界行 1 行，执行方自纠删除并留 etl_run_log rowid=33；终态签名与写后一致 |
| 8 | 影响面收敛（只此一只） | ✅ | L1 全市场价格行为扫（5,861 码）→ 9 候选逐只复核；L2 206 只 ST 池全量 baostock 比对 → 51 有差异中 50 只为近月 isST 未回填滞后（非历史漏标，列 §八 R-2 遗留） |

## 三、反例核对

1. 近月滞后不误扩权：50 只 `db=1/baostock=0` 全部判定为 baostock 近月未回填、不属本单授权，未越界改行 ✅
2. 越界行自纠：2026-12-28 重算补出 1 行 → 删除恢复写前行集 + etl_log 留痕 ✅
3. CAVEAT-1 显式写明：价格行为 14 个交易日 >5.5%（含 10 个 10% 限幅收盘日），与 5% 限幅矛盾；交付以 baostock isST 为权威源、价格行为仅佐证，反证逐日清单在案（price_behavior_sz000078.json）✅

## 四、守门人自查记录（非独立复核）

- fingerprint before/after 由守门人直读 JSON 抽核（§二 3/4/5 行数值），非转抄交付自述；
- 快照文件与幂等签名守门人亲验在盘；
- 粗评 PASS_WITH_CAVEAT：CAVEAT-1（权威源冲突留证）与 R-2 遗留（近月 50 只滞后另列）不阻断放行，转 R11 必核。

## 五、结论

**PASS_WITH_CAVEAT**（判据 8/8 达成；反例 3/3 通过；CAVEAT-1 + R-2 遗留转 R11 必核）→ 放行 R11：SL-QA-157（#5082）唤醒。

*守门人（本会话） · 2026-12-29 · 粗评-SL-DE-152*
