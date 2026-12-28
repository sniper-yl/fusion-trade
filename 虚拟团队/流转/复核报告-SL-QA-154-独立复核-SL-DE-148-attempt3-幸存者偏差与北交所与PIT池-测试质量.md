# 复核报告：SL-QA-154 · 独立复核 SL-DE-148（attempt 3 返工）幸存者偏差与北交所与 PIT 池

- **产出会话**：测试/质量（QA）｜**单号**：SL-QA-154（#5076，策略线）｜**票次**：第 1 次（`outbox/SL-QA-154.1/`）
- **被复核单**：SL-DE-148（#5069，数据工程，attempt-3）｜**台账**：SL-395｜**性质**：R11 独立复核复测
- **复核性质**：纯只读。不写库、不改现役表、不重抓外部源、不跑回测/OOS、不消耗 R3。所有 DB 查询使用 `file:data/fusiontrader.db?mode=ro&immutable=1`。
- **日期**：2026-12-28

> **独立性声明**：本报告由测试/质量会话独立产出，不采信守门人粗评与数据工程自述；所有数值均由复核方独立重跑 SQL / 重算 MD5 / 空树 apply 得到。

## 三必答声明

- **数据口径声明**：复核方按派单与 `scripts/slde148_pit_pool.py` 文件头口径独立重推——`tradable=1` 须满足已上市、未退市且 `stock_daily.volume>0`；`eff_ipo = COALESCE(stock_meta.ipo_date, 该代码首条 volume>0 日线日)`；快照表摘要按 `select * from universe_tradable_pit order by rebalance_date, code` 逐行 `repr(row)` 的 MD5 计算。所有数字由复核方独立重跑得到。
- **指标来源声明**：本单为 PIT 候选池数据表复核，不涉指标计算；未使用任何指标层代码，无盘后/实时双管线问题。
- **未成交·未执行记录声明**：本复核为纯只读，未下单、未触发成交、未写任何表、未重抓外部源、未跑回测/OOS、未消耗 R3。

## 〇、复核结论

**通过（PASS_WITH_CAVEAT，放行）**。

SL-QA-151 判 FAIL 的两项实质缺陷（C5.1 零成交 76 行误标 `tradable=1/reason='ok'`；C5.2 `sh.688827` 因 `ipo_date IS NULL` 被判 `no_data` 致 2026-11-13/2026-11-20 漏纳）经独立复算已修正：

- `universe_tradable_pit` 中 `tradable=1` 且 `stock_daily.volume<=0` 行数 = **0**；E9 77 行（76 行 tradable 翻转 + 1 行已退市 `traded_at_t` 翻转）与现表逐行一致，涉 38 个调仓日。
- `sh.688827` 共 204 期：`not_listed` 202 期、`ok` 2 期（2026-11-13、2026-11-20），`tradable=1` 仅这两期；首成交日 2026-11-10，E10 204 行与现表逐行一致。
- `pool_rebuild_diff.json`：insert 0 / delete 0 / update 281（76+1+2+202），281 行与现表逐行一致；表 1,208,700 行 / 204 期 / 5,925 码。
- patch 空树 `git apply --check` + `git apply` 通过，7 文件与工作区逐字节一致；`slde148_pit_pool.py` 6,146 B / `d122d7aeb1cb6dd7049d47c8cb55d6f3`。
- Evidence Matrix E1–E10 的 mtime/size/MD5 逐项复算一致。

附 2 项非阻断 CAVEAT（见 §四）：E8 JSON 字段错填、交付 §4 兼容说明表述不实。

## §一 取件自检五要素

| # | 项 | 实测 | 结论 |
|---|---|---|---|
| 1 | 单号 / 票次 | `SL-QA-154`，票面 attempt=1，领票 `claimed/qa/SL-QA-154.1.md` | ✅ |
| 2 | 被复核交付件 | 14,002 B / MD5 `fcced1979545662348585b6983072ca3` | ✅ 与派单一致 |
| 3 | 守门人粗评 | 4,507 B / MD5 `2496d360cbb1dc7d543e561c943eec5e` | ✅ 在位 |
| 4 | 派单原文 | `派单-SL-DE-148-…-数据工程.md`（attempt-3 R7-5 补正指令） | ✅ 已读 |
| 5 | 配套 patch | 45,429 B / MD5 `4df4529ff208b3a6b3a14aeaafe11394` | ✅ 与派单一致 |

## §二 R11 复测必核项逐项

### 1. C5.1 修正 — 通过

| 检查 | 复核方实测 | 判定 |
|---|---|---|
| `tradable=1` 且 `stock_daily.volume<=0` | **0 行** | ✅ |
| E9 `updated_rows` / `tradable_flips` / `traded_at_t_only_flips` | 77 / 76 / 1 | ✅ |
| E9 77 行 `new` 与现表逐行对拍 | 0 不一致；涉 38 个调仓日 | ✅ |
| `tradable=1` 但 `reason!='ok'` | 0 行 | ✅ |
| `traded_at_t=1` 但 `reason!='ok'` | 0 行 | ✅ |

### 2. C5.2 修正 — 通过

| 检查 | 复核方实测 | 判定 |
|---|---|---|
| `sh.688827` 首条日线 | 2026-11-10 / volume 10,516,524 | ✅ |
| `sh.688827` reason 分布 | `not_listed` 202 期、`ok` 2 期 | ✅ |
| `tradable=1` 期 | 仅 2026-11-13、2026-11-20 | ✅ |
| 2026-11-13 / 2026-11-20 成交量 | 5,572,659 / 2,506,792（close 95.98 / 80.15） | ✅ |
| E10 204 行与现表逐行对拍 | 0 不一致 | ✅ |
| `ipo_date` 输出列 | 保留 NULL（未伪造） | ✅ |

### 3. 改动边界 — 通过

| 检查 | 复核方实测 | 判定 |
|---|---|---|
| `pool_rebuild_diff.json` counts | inserted 0 / deleted 0 / updated 281 | ✅ |
| 分类计数 | C5.1_zero_volume 76、C5.1_zero_volume_delisted_flag 1、C5.2_ipo_null_included 2、C5.2_ipo_null_pre_listing 202 | ✅ |
| 281 行 `new` 与现表逐行对拍 | 0 不一致 | ✅ |
| 表规模 | 1,208,700 行 / 204 期 / 5,925 码；日期 2010-01-29~2026-11-20 | ✅ |
| 2026-11-20 `tradable=1` | 5,572 | ✅ |
| `stock_meta` / `universe_snapshot_pit` 快照 vs 现表摘要 | 两者均逐字节摘要一致（5,563 码；756,951 行） | ✅ |
| `stock_daily` 行数 | 快照 14,673,432；评审时现表 14,678,643（见下注） | ✅ 本单未触碰 |

> **评审期间活库漂移注记**：复核开始时 `stock_daily` 为 14,673,432 行（与快照一致）；约 21:10 起现表出现 `trade_date=2026-12-28` 的 5,211 行新日线（另一下游/日更进程写入），总数变为 14,678,643。`universe_tradable_pit` 摘要全程保持 `7cf0c8bf…` 不变，本单池表不受影响；此漂移不归因于 SL-DE-148。

### 4. 快照与写前一致性 — 通过（附 CAVEAT-1）

| 检查 | 复核方实测 | 判定 |
|---|---|---|
| 快照文件 | 9,361,719,296 B / mtime 1798453655 | ✅ |
| 全文件 MD5 复算 | `103a05fc31c2a6ed83eefc0cf9babef4` | ✅ 与交付一致 |
| 快照目标表有序行 MD5（`repr(row)`，按 rebalance_date,code） | `72ffd49dc4e6902b448b2a8fd2de4ec1`（1,208,700 行） | ✅ 与交付 §5 一致 |
| 现表写后摘要 | `7cf0c8bf396e5daecabc417b0830fc0d`（与快照不同属预期，281 行差异） | ✅ |
| `quick_check` 未跑、以 MD5 + 行数替代 | 交付已如实披露；复核方认可其可接受性（快照由 sqlite3 backup API 生成，全文件 MD5 与表摘要双重对拍） | ✅ 接受 |

### 5. patch 与脚本 — 通过

| 检查 | 复核方实测 | 判定 |
|---|---|---|
| 空树 `git apply --check` | 通过 | ✅ |
| 空树 `git apply` | 通过，落地 7 文件 | ✅ |
| 7 文件与工作区逐字节比对 | 7/7 `cmp` 一致 | ✅ |
| `slde148_pit_pool.py` | 6,146 B / `d122d7aeb1cb6dd7049d47c8cb55d6f3` | ✅ |

### 6. Evidence Matrix — 通过

E1–E10 七列齐全，mtime/size/MD5 逐项复算一致（明细见 §五）。主仓 `流转/交付-SL-DE-148-…md` 为 attempt-2 旧稿，本报告未引用，仅以 `outbox/SL-DE-148.3/` 为准。

### 7. 只读与红线 — 通过

复核全程只读 URI，未写库、未改现役表、未执行 git 索引操作；被复核交付件未见 `data/`、`config/*_connector.json`、跨线域改动（patch 仅 7 个 `scripts/slde148_*.py`）。相关红线：R1（无造数/插值，`ipo_date` 保持 NULL、`tradable` 由真实成交推导）、R3（未消耗）、R7（证据已落盘、复核方独立复算）、R11（本报告独立产出）、R12（无 DS 前缀混用）。

## §三 粗评 caveat 处置复核

- 粗评称「独立只读复核通过」，与本次独立复算一致；粗评中「quick_check 未跑以 MD5+行数替代」已如实披露，复核方接受。
- 粗评未披露 §四 两项 CAVEAT，由本报告补充记录。

## §四 CAVEAT（非阻断，随单流转）

1. **CAVEAT-1 · E8 JSON 字段错填**：`evidence_E8_snapshot_verify.json` 中 `pre_write_target_table_md5 = 103a05fc31c2a6ed83eefc0cf9babef4`，该值实为快照**全文件** MD5；按交付 §5 与派单 §二.4，目标表有序行 MD5 应为 `72ffd49dc4e6902b448b2a8fd2de4ec1`（复核方从快照独立复算确为该值）。交付 §5 文本与 `pre_write_live_target_table_md5` 字段正确，仅该 JSON 字段错填，不影响数据与快照一致性结论；建议数据工程在后续维护中更正该字段。
2. **CAVEAT-2 · 交付 §4 兼容说明表述不实**：原文称「204 个调仓日、5,925 代码、1,208,700 行与 `universe_snapshot_pit` 完全一致」，实测 `universe_snapshot_pit` 为 **756,951 行 / 5,561 代码**（仅 204 个调仓日相同）；另 §4 表头与 E3 摘要用 `included` 指代 `universe_tradable_pit.tradable=1`（5,572），而该表并无 `included` 列，`universe_snapshot_pit.included` 在 2026-11-20 为 2,731。属措辞/术语不实，不影响池表数值结论；下游引用时应以 `tradable=1` 为准。

## §五 Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | 复核方 MD5 复算 交付/粗评/patch | 三件 MD5 与派单一致；独立证据 JSON 落盘 | `虚拟团队/流转/_queue/outbox/SL-QA-154.1/evidence_QA154_independent.json` | 1798463798 | 4502 | 8b3776be29be0b2b7921169aaab0b205 |
| E2 | 复核方只读 SQL 复算 C5.1/C5.2 | 零成交 tradable=1=0；sh.688827 两期 ok 其余 202 期 not_listed；11-20 tradable=1=5572 | `虚拟团队/流转/_queue/outbox/SL-QA-154.1/evidence_QA154_independent.json` | 1798463798 | 4502 | 8b3776be29be0b2b7921169aaab0b205 |
| E3 | 复核方逐行对拍 pool_rebuild_diff/E9/E10 | 281/77/204 行 new 与现表 0 不一致；分类 76+1+2+202 | `虚拟团队/流转/_queue/outbox/SL-DE-148.3/pool_rebuild_diff.json` | 1798454747 | 113797 | bbec9371fa272c1401ac4b7bfaec54cd |
| E4 | 复核方空树 git apply --check + apply 7 文件 | 通过；7/7 与工作区逐字节一致；脚本 6146B d122d7ae | `虚拟团队/流转/_queue/outbox/SL-DE-148.3/patch-SL-DE-148-scripts.patch` | 1798454503 | 45429 | 4df4529ff208b3a6b3a14aeaafe11394 |
| E5 | 复核方快照全文件 MD5 与目标表有序行 MD5 复算 | 全文件 103a05fc；快照表 72ffd49d 与交付 §5 一致；现表 7cf0c8bf | `data/backup_slde148_pit3_20261228_182458.db` | 1798453655 | 9361719296 | 103a05fc31c2a6ed83eefc0cf9babef4 |
| E6 | 被复核交付件取件校验 | 14002B fcced197；首行/三必答在位 | `虚拟团队/流转/_queue/outbox/SL-DE-148.3/交付-SL-DE-148-幸存者偏差与北交所与PIT池-数据工程.md` | 1798455048 | 14002 | fcced1979545662348585b6983072ca3 |
| E7 | E9 零成交修复证据核对 | 77 行、76 翻转+1 traded_at_t；38 期 | `虚拟团队/流转/_queue/outbox/SL-DE-148.3/evidence_E9_zero_volume_repair.json` | 1798454747 | 32360 | 3fe5e65ec5ded3f552dc39c18539bea3 |
| E8 | E8 快照证据核对 | 960B 91e9978e；含 CAVEAT-1 字段错填 | `虚拟团队/流转/_queue/outbox/SL-DE-148.3/evidence_E8_snapshot_verify.json` | 1798454936 | 960 | 91e9978e9a7f807a56e182ab5e271798 |
| E9 | E10 ipo NULL 回退证据核对 | 204 行、202 not_listed+2 ok；首成交 2026-11-10 | `虚拟团队/流转/_queue/outbox/SL-DE-148.3/evidence_E10_ipo_null_fallback.json` | 1798454747 | 95871 | 36f92fabe552beac24e4b7a9b3930804 |
| E10 | PIT 池脚本取件校验 | 6146B d122d7ae；patch 内字节一致 | `scripts/slde148_pit_pool.py` | 1798454498 | 6146 | d122d7aeb1cb6dd7049d47c8cb55d6f3 |

---

*测试/质量（QA）· SL-QA-154 · 2026-12-28*
