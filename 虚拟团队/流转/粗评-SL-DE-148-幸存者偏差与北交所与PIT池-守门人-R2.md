# 粗评：SL-DE-148 · 退市清单三源对拍 + 退市股日线补齐 + 北交所解析 + PIT 可交易池（attempt 3）· 数据工程

- 单号：SL-DE-148（#5069，策略线）｜**性质**：数据补齐 + 新表/重建 `universe_tradable_pit`｜**粗评方**：守门人｜**日期**：2026-12-28
- 承接交付件：`outbox/SL-DE-148.3/交付-SL-DE-148-幸存者偏差与北交所与PIT池-数据工程.md`（14,002 B / `fcced1979545662348585b6983072ca3`）
- 配套 patch：`patch-SL-DE-148-scripts.patch`（45,429 B / `4df4529ff208b3a6b3a14aeaafe11394`，7 个 `scripts/slde148_*.py` 全量）
- 派单件：`派单-SL-DE-148-幸存者偏差与北交所与PIT池-数据工程.md`（含 R7 并行约束；本轮为 R11 FAIL 打回后的 attempt-3 返工）
- **标注：本粗评为「自查，非独立复核」。R11 复测另派 `SL-QA-154`（#5076），本粗评不替代 R11。**
- **结论：PASS_WITH_CAVEAT（放行 R11 复测）。** C5.1（76 行零成交误标）与 C5.2（`sh.688827` ipo NULL）已按 R11 缺陷修正，独立只读复核通过：零成交 `tradable=1` 归零、688827 两期纳入、未引入额外行变化（仅 281 行 = 77+2+202）、7 文件 patch 空树逐字节一致、现役其他表未动。

## 一、受理检查

| 项 | 结果 | 证据 |
|---|---|---|
| 件名 / 首行 / 三必答 | ✅ | `交付-SL-DE-148-…md`；首屏声明齐；三必答齐 |
| outbox / 回执 | ✅ | `outbox/SL-DE-148.3/`；DONE `stage: check, attempt: 3, status: done`（18:52）；accepted 20:19 |
| 机械体检 `check_delivery` | ✅ 9/9 | 含 patch 判域、矩阵机检 |
| Evidence Matrix 七列 | ✅ | E1–E10 在位；E8 960 B / `91e9978e…`、E9 32,360 B / `3fe5e65e…`、E10 95,871 B / `36f92fab…`、`pool_rebuild_diff.json` 113,797 B / `bbec9371…` 与矩阵一致 |
| patch 可应用 + 逐字节一致 | ✅ | 空树 `git apply --check` rc=0、`git apply` 成功；7 文件（`slde148_verify.py`、`slde148_backfill.py`、`slde148_s2_retry.py`、`slde148_s2_vendor.py`、`slde148_bj_ingest.py`、`slde148_sources.py`、`slde148_pit_pool.py` 6,146 B / `d122d7ae…`）与工作区全部 SAME |

## 二、R11 FAIL 缺陷修正独立复核（亲跑只读）

| R11 缺陷 | 修正复核 | 结论 |
|---|---|---|
| C5.1 76 行 `volume=0` 被标 `tradable=1/ok` | 只读 SQL：`universe_tradable_pit ⋈ stock_daily` 中 `tradable=1 且 volume<=0` = **0 行**；E9 记录 77 行修复（76 tradable 翻转 + 1 已退市 `traded_at_t` 1→0），38 期 | ✅ |
| C5.2 `sh.688827` ipo_date NULL → `no_data` | `universe_tradable_pit`：2010-01-29 `not_listed`；2026-11-13、2026-11-20 两期 `listed_at_t=1, traded_at_t=1, tradable=1, reason='ok'`；该码 204 行（not_listed/ok 两值） | ✅ |
| 只改缺陷不扩大改动 | E5 `pool_rebuild_diff.json`：insert 0 / delete 0 / update 281 = 76+1 零成交 + 2 纳入 + 202 上市前；表规模仍 1,208,700 行 / 204 期 / 5,925 码 / 2010-01-29~2026-11-20；2026-11-20 included=5,572 | ✅ |
| 写前快照 / 零写其他表 | `data/backup_slde148_pit3_20261228_182458.db` 9,361,719,296 B 在位；E8：快照全文件 MD5 `103a05fc…`、目标表 MD5 `72ffd49d…`、`stock_daily` 行数 14,673,432（独立复核 `stock_daily` 14,673,432 一致）；`quick_check` 因 0.5 MB/s 随机读改用 MD5+行数对拍（如实声明） | ✅（快照全量 MD5 由 R11 复算） |

## 三、CAVEAT（不阻断，交 R11）

1. **快照全文件 MD5 未由粗评重算**（9.36 GB）：只核文件在位与 size；R11 须实算并核与 E8 一致。
2. **`quick_check` 未跑**：以 `快照全文件 MD5 + 目标表有序行 MD5 + stock_daily 行数` 替代，风险低但非标准 `quick_check`，R11 需评估可接受性。
3. **主仓 `流转/交付-SL-DE-148-…md` 仍为 attempt-2 旧稿**（20,854 B / `e2238b5f…`，17:49），attempt-3 正文只在 outbox；以 outbox attempt-3（`fcced197…`）为准，R11/结案引用须注明。
4. E1/E5 命令引 `/tmp/qc148_diag.py`、`/tmp/qc148_diff.py` 临时脚本（未入库），产物 JSON 在 outbox；R11 复核时可用独立 SQL 重建等价对拍。

## 四、处置

- `#5069 SL-DE-148`：**执行中 → 待复核**（粗评 PASS_WITH_CAVEAT，放行 R11 复测）。
- 新号预取 `#5076 SL-QA-154`（SL-DE-148 attempt-3 独立复核 R11 复测），**已派发**，落 QA 派单件 + 票 `inbox/SL-QA-154.1.md`。
- 流水 2 行；台账 SL-395。

---

*守门人（策略线）· 2026-12-28 · 本粗评为自查，非独立复核*
