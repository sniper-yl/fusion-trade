# 派单 · SL-QA-154 · 独立复核 SL-DE-148（attempt 3 返工）幸存者偏差与北交所与 PIT 池 · 测试质量

> **单号** SL-QA-154｜**索引** #5076｜**派单** 策略线守门人
> **角色**：测试/质量（QA）｜**优先级** P1｜**性质**：R11 独立复核复测（纯只读：不写库、不改现役表、不重抓源、不跑回测/OOS、不消耗 R3）
> **被复核单**：SL-DE-148（#5069，数据工程，attempt-3）｜**台账** SL-395
> **前序**：SL-QA-151（#5073）复核 attempt-2 判 FAIL（C5.1 零成交 76 行 + C5.2 `sh.688827` ipo NULL），已触发返工；本单为复测轮。

---

## §一 取件自检五要素（开工前逐项确认，会话正文回一行）

1. **单号**：`SL-QA-154`（票 `_queue/inbox/SL-QA-154.1.md`，领票后核对 attempt）；
2. **被复核件**：`虚拟团队/流转/_queue/outbox/SL-DE-148.3/交付-SL-DE-148-幸存者偏差与北交所与PIT池-数据工程.md`（14,002 B / MD5 `fcced1979545662348585b6983072ca3`）——**先复算 MD5，不符即停手回报**；
3. **守门人粗评**：`虚拟团队/流转/_queue/outbox/SL-DE-148.3/粗评-SL-DE-148-幸存者偏差与北交所与PIT池-数据工程.md`（**自查，非独立复核**，R11 须独立重跑）；
4. **派单原文**：`虚拟团队/流转/派单-SL-DE-148-幸存者偏差与北交所与PIT池-数据工程.md`（含 R7 并行约束与 R11 缺陷条目）；
5. **配套 patch**：`虚拟团队/流转/_queue/outbox/SL-DE-148.3/patch-SL-DE-148-scripts.patch`（45,429 B / MD5 `4df4529ff208b3a6b3a14aeaafe11394`）——空树 `git apply --check` + 应用后 7 文件与工作区逐字节比对。

## §二 R11 复测必核项

1. **C5.1 修正**：`universe_tradable_pit` 中 `tradable=1` 且 `stock_daily.volume<=0` 行数为 0；E9 77 行修复（76 tradable 翻转 + 1 已退市 traded_at_t）逐项有据、仅 38 期受影响。
2. **C5.2 修正**：`sh.688827` `eff_ipo` 回退首成交日 2026-11-10；2026-11-13、2026-11-20 两期 `tradable=1/reason='ok'`、其余期 `not_listed`；E10 成交量核对。
3. **改动边界**：`pool_rebuild_diff.json` insert 0 / delete 0 / update 281（77+2+202），表 1,208,700 行 / 204 期 / 5,925 码；2026-11-20 included=5,572；其他现役表（`stock_daily` 14,673,432 等）零改动。
4. **快照与写前一致性**：`data/backup_slde148_pit3_20261228_182458.db`（9,361,719,296 B）全文件 MD5 复算 `103a05fc31c2a6ed83eefc0cf9babef4`；目标表有序行 MD5 `72ffd49d…`；评估 `quick_check` 未跑以 MD5+行数替代的可接受性。
5. **patch 与脚本**：7 文件空树应用通过且与工作区逐字节一致；`slde148_pit_pool.py` 6,146 B / `d122d7ae…`。
6. **Evidence Matrix**：E1–E10 七列 + mtime/size/MD5 逐项复算一致，无占位/旧稿串用；主仓 `流转/交付-SL-DE-148-…md` 为 attempt-2 旧稿（已记录 CAVEAT），不得误引。
7. **只读与红线**：零 R3、零写现役、零越界、未执行 git 索引操作；DE 未写台账。
8. 报告落 `outbox/SL-QA-154.1/` 并同步 `流转/复核报告-SL-QA-154-…md`，结论仅 `通过` / `不通过`，逐条附证据；机检 `check_delivery` 通过；不 `git add .`/`-A`。

---

*守门人（策略线）· 2026-12-28*
