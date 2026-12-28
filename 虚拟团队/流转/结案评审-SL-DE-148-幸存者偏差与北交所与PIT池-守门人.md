# 结案评审：SL-DE-148 · 幸存者偏差 + 北交所 + PIT 候选池（attempt-3，G1·DATA-1） · 守门人

> **单号**：SL-DE-148（#5069，策略线·数据工程）｜**关联 R11**：SL-QA-154（#5076，测试/质量，复测轮）｜**评审角色**：策略线守门人｜**时间**：2026-12-28（回合 SL-400）
> **被评对象**：`交付-SL-DE-148-幸存者偏差与北交所与PIT池-数据工程.md` 14,002 B / MD5 `fcced1979545662348585b6983072ca3`（`outbox/SL-DE-148.3/`，mtime 18:50:48，受理 20:19）；粗评 `粗评-SL-DE-148-幸存者偏差与北交所与PIT池-守门人-R2.md` 4,507 B / `2496d360cbb1dc7d543e561c943eec5e`（SL-395 PASS_WITH_CAVEAT）
> **R11 复核报告**：`复核报告-SL-QA-154-独立复核-SL-DE-148-attempt3-幸存者偏差与北交所与PIT池-测试质量.md` 11,165 B / `11667835371f230996dd3b3b7a61fcbc` + `evidence_QA154_independent.json` 4,502 B / `8b3776be29be0b2b7921169aaab0b205`（`outbox/SL-QA-154.1/`，封票 21:18:28，受理 21:19:01；主仓 `虚拟团队/流转/` 同稿 21:18）
> **主仓同步（本回合）**：`流转/交付-SL-DE-148-…-数据工程.md` 由 attempt-2 旧稿（20,854 B / `e2238b5f…`）更新为 attempt-3 终稿（14,002 B / `fcced197…`）；`流转/patch-SL-DE-148-scripts.patch` 45,429 B / `4df4529ff208b3a6b3a14aeaafe11394` 落盘。

## 一、三源核验

| 源 | 核对内容 | 结论 |
|---|---|---|
| 索引 | `#5069 SL-DE-148` 结案前「待复核」（SL-395 置入、SL-399 补正状态列漏改）；`#5076 SL-QA-154` 结案前「已派发」（SL-395 新取） | ✅ |
| 台账 | SL-395（attempt-3 粗评 PASS_WITH_CAVEAT + 新取 SL-QA-154）；本回合 SL-400 | ✅ |
| 票/交付 | `SL-QA-154.1` 封票 `done 21:18:28` → outbox 受理 21:19:01，manifest 3 件 11,165 B / 4,502 B / DONE；`check_delivery(qa, attempt=1, check)` **9/9 True**（K-1 仅告警：SL-* 单号、`data/` 路径引用不计失败） | ✅ |
| 复核报告 | outbox 与主仓同稿 `11667835…`；报告首行/三必答声明齐；Evidence Matrix 七列 + E1–E5 值校验通过（机检） | ✅ |

## 二、R11 复测结论亲核

- **结论**：**PASS_WITH_CAVEAT（通过，放行）**。SL-QA-151 判 FAIL 的两项实质缺陷已修正：
  - **C5.1（零成交误标 tradable=1）**：现表 `tradable=1 AND stock_daily.volume<=0` 行数 = **0**（守门人只读 URI 复算 = 0）；E9 修 77 行（76 行零成交翻转 + 1 行已退市 `traded_at_t` 翻转）与现表逐行一致，涉 38 个调仓日。
  - **C5.2（`sh.688827` 因 ipo_date NULL 漏纳）**：现表 2026-11-13 / 2026-11-20 均为 `tradable=1, reason='ok'`（守门人亲查确认）；2026-11-20 `tradable=1` 5,572 只。
- **表规模与口径**：`universe_tradable_pit` 1,208,700 行 / 204 期 / 5,925 码 / 2010-01-29~2026-11-20；`tradable=1` 须已上市、未退市且 `stock_daily.volume>0`；`eff_ipo=COALESCE(ipo_date, 首条 volume>0 日线日)`。
- **快照与写前一致性**：`data/backup_slde148_pit3_20261228_182458.db` 9,361,719,296 B，全文件 MD5 `103a05fc31c2a6ed83eefc0cf9babef4`（复核方独立复算，与交付一致）；目标表有序行 MD5（repr(row)，按 rebalance_date,code）`72ffd49dc4e6902b448b2a8fd2de4ec1`（1,208,700 行）；`stock_meta` / `universe_snapshot_pit` 快照 vs 现表逐字节摘要一致（5,563 码；756,951 行，守门人复算 756,951）。
- **patch/脚本**：`patch-SL-DE-148-scripts.patch` 45,429 B / `4df4529f…` 在空树可原样重建 7 个 `scripts/slde148_*.py`（`slde148_pit_pool.py` `d122d7ae…` 等与粗评 SL-395 一致）。
- **证据件**：E8 960 B / `91e9978e…`、E9 32,360 B / `3fe5e65e…`、E10 95,871 B / `36f92fab…`、`pool_rebuild_diff.json` 113,797 B / `bbec9371…`（与 SL-395 粗评一致）。

## 三、CAVEAT（结案保留，不阻断）

1. **E8 JSON 字段名与值错配**：`evidence_E8_snapshot_verify.json` 的 `pre_write_target_table_md5` 字段填了全文件 MD5（`103a05fc…`），正确有序行 MD5 应为 `72ffd49d…`；交付 §5 正文与 `pre_write_live_target_table_md5` 字段均正确。不影响数据与快照结论，后续修补证据 JSON 字段名/值。
2. **交付 §4 表述不严**：原文「204 调仓日 / 5,925 代码 / 1,208,700 行 与 `universe_snapshot_pit` 完全一致」不实——`universe_snapshot_pit` 实为 756,951 行 / 5,561 码（仅 204 调仓日一致）；`included` 语义属 `universe_snapshot_pit`（`included` 列），2026-11-20 `included=1` 2,731（以复核方实测为准）。池表口径本身经独立复算通过。
3. **活库漂移注记**：复核期间约 21:10 起 `stock_daily` 出现 `trade_date=2026-12-28` 的 5,211 行新日线（另一下游/日更进程写入），总数由 14,673,432 变为 14,678,643；`universe_tradable_pit` 摘要全程 `7cf0c8bf…` 未变，不归因于本单（守门人 21:24 复算 `stock_daily` 仍 14,678,643）。
4. **根目录交付旧稿**：`流转/交付-SL-DE-148…md` 此前停留在 attempt-2（20,854 B / `e2238b5f…`），本回合已用 attempt-3 终稿（`fcced197…`）覆盖。

## 四、结案结论

- **SL-DE-148（#5069）**：R11 复测 PASS_WITH_CAVEAT → 结案评审 **PASS_WITH_CAVEAT → 结案**（受理→粗评→R11 复测→结案评审→结案→git 齐备）。
- **SL-QA-154（#5076）**：复核报告受理通过并归档 → **结案**（索引 #5076 已派发→结案）。
- **入库**：7 个 `scripts/slde148_*.py` + `流转/patch-SL-DE-148-scripts.patch` + `流转/复核报告-SL-QA-154-…md` + `流转/交付-SL-DE-148-…md`（终稿）随本回合入主仓。
- **遗留**：CAVEAT-1/2 为证据 JSON/交付措辞瑕疵，不阻断；`#5065 SL-QA-148` 仍暂缓（待 SL-DE-145 结案）。
