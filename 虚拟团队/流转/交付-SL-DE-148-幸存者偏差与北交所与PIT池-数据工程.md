# 交付：SL-DE-148 · 退市清单三源对拍 + 退市股日线补齐 + 北交所解析 + PIT 可交易池（第 3 次 · R11 FAIL 返工补正）

- 单号：SL-DE-148（#5069，策略线）｜承接：数据工程｜日期：2026-12-28｜票面：`SL-DE-148.3`（第 3 次），本件落 `outbox/SL-DE-148.3/`
- 性质：数据补齐 + 新表返工。按 `SL-QA-151` R11 FAIL 指令（`派单` R7-5）补正 C5 两项实质口径-实现偏差，并处置 C6/C7 caveat；不重抓、不改写退市补行/北交所既有行、不改 `adj_factor` 口径、不消耗 R3。
- R11：适用（写库 + 池口径）；独立复核由守门人另派。

**产出会话声明**：本件在仓根执行；执行期 git 只读（`git status` / `git diff` / 空树临时仓 `git apply --check`+`git apply`），无 `git add` / `git add -N` / `git reset` / `git stash` / `git checkout`（派单 R7-1）；未写台账回合、未提交（R7-2）；生产库写窗口串行，写前用 `scripts/db_snapshot.py` 做在线一致快照（R7-3）；无外部网络请求。

**数据口径声明**：运行主库只读 URI `file:...?mode=ro&immutable=1` 核验；`universe_tradable_pit` 由 `scripts/slde148_pit_pool.py --apply` 重建（写连接 `timeout=30000` + locked 3 次退避 2/4/8s）。上市/退市/成交规则见 §1；`adj_factor` 未改；北交所 294,214 行 `vendor='tdx_local'`、退市补行 2 行沿用前值；`source_tag='slde148_pit_v1'` 保持不变，避免 120 万行无意义全量变更。

**指标来源声明**：全部数值均由本会话亲跑 SQL / `scripts/slde148_pit_pool.py` / `/tmp/qc148_diff.py` 全量逐行 diff 得出；`mtime`/`size`/`MD5` 由 `os.stat` + `hashlib.md5` 当场复算，无占位值、无复述前轮报告数字。

**未成交·未执行记录声明**：本轮无外部源抓取（零网络）；未跑回测/OOS；未派 R11；未写台账/索引；写前快照 `PRAGMA quick_check` 因本机磁盘随机读约 0.5 MB/s 需小时级而中止，改用「快照全文件 MD5 + 目标表全量有序行 MD5 对拍 + `stock_daily` 行数对拍」验证快照与写前活库一致（见 §5/E8），此处如实记录、不伪称 quick_check 完成。

## §0 R11 FAIL 返工对照（C5 两项 + C6/C7 caveat）

| 项 | SL-QA-151 判定 | 本轮补正 | 证据 |
|---|---|---|---|
| C5.1 | 76 行 `volume=0` 被标 `tradable=1/reason='ok'` | `traded` 仅从 `stock_daily.volume>0` 推导；零成交 76 行翻为 `suspended/tradable=0`，另 1 行已退市零成交的 `traded_at_t` 1→0 | `evidence_E9_zero_volume_repair.json`、`pool_rebuild_diff.json` |
| C5.2 | `sh.688827` 因 `stock_meta.ipo_date IS NULL` 被判 `no_data`，2026-11-13/11-20 有真实成交却被排除 | `eff_ipo = COALESCE(stock_meta.ipo_date, 该代码首条 volume>0 日线日)`；首成交日 `2026-11-10`，两调仓日纳入 `tradable=1/reason='ok'` | `evidence_E10_ipo_null_fallback.json` |
| C6 caveat | patch 7/7 与工作区字节一致，但当前工作区 `git apply --check` 因目标已存在报错，未执行空树实际 apply | 重新生成 7 文件全量新增 patch，在独立空树 `/tmp/qc148_emptytree2` 实测 `git apply --check` + `git apply` 均通过，落地 7/7 与工作区逐字节一致 | `patch-SL-DE-148-scripts.patch`（45,429 B） |
| C7 caveat | E8 6.2G 快照 md5 未复算 | 本轮写前快照全文件 MD5 `103a05fc31c2a6ed83eefc0cf9babef4`（9,361,719,296 B）已复算；目标表全量有序行 MD5 对拍 `universe_tradable_pit` 写前快照=写前活库=`72ffd49dc4e6902b448b2a8fd2de4ec1`（1,208,700 行）、`stock_daily`=14,673,432；`PRAGMA quick_check` 因随机读慢中止已如实披露 | `evidence_E8_snapshot_verify.json`、§5、E8 |

## §1 修复后池口径与规则文本（`scripts/slde148_pit_pool.py` 文件头写死）

- **上市**：`eff_ipo <= t`；`eff_ipo = COALESCE(stock_meta.ipo_date, 该代码 stock_daily 中首条 volume>0 日线日)`。北交所取本地首日线 bar 日；`ipo_date IS NULL` 且无任何 `volume>0` 日线者维持 `no_data`。输出列 `ipo_date` 仍保留 `stock_meta` 原值（NULL），仅由 `eff_ipo` 推导 `listed_at_t`/`reason`/`tradable`，将重建差异限于受影响行。
- **退市**：`out_date IS NOT NULL AND out_date <= t` → `delisted_before_t=1`，不计入（严格 `t < out_date` 方可在池）。**更正前轮交付件 §1/E8 中「`delisted_before_t ⇔ out_date < t`」的表述错误，统一为 `out_date <= t`**（脚本实现原本即为 `<=`，本轮消除文实不一致）。
- **成交**：`traded_at_t=1 ⇔ stock_daily` 在 `t` 日存在 `volume>0` 的行；`volume<=0` 且已上市未退市标 `suspended`。
- **`tradable = listed_at_t AND NOT delisted_before_t AND traded_at_t`**；`reason` 优先序 `no_data > not_listed > delisted > suspended > ok`。不含市值带/ST/流动性筛选（属选股层规则，见 `rule_version`）。

## §2 C5.1 零成交 76 行修复与全表逐行 diff

- 修复前实测：`join stock_daily` 得 `tradable=1 AND (volume IS NULL OR volume<=0)` 共 **76 行**，涉 `sh.600003`×2（其中 1 行即 2010-02-26 退市日 `traded_at_t` 误置 1）、`sz.000787`×37、`sz.000805`×38，跨 38 个调仓日。
- 修复后：76 行 `tradable=1/reason='ok'` → `tradable=0/reason='suspended'`；另 1 行 `2010-02-26 sh.600003`（`out_date=2010-02-26`）`traded_at_t` 1→0、`reason='delisted'`/`tradable=0` 不变。合计零成交相关更新 **77 行**，零成交误标归零。
- **全表逐行 diff**（`pool_rebuild_diff.json`，快照 vs 重建后）：插入 0、删除 0、更新 **281 行**，四类全部枚举到行：
  - `C5.1_zero_volume`：76 行；
  - `C5.1_zero_volume_delisted_flag`：1 行；
  - `C5.2_ipo_null_included`：2 行；
  - `C5.2_ipo_null_pre_listing`：202 行（§3）；
  - `OTHER`：0 行。
- 行数不变：`universe_tradable_pit` 仍为 1,208,700 行 / 204 期 / 5,925 代码。

## §3 C5.2 `sh.688827` 与 `ipo=NULL` 回退判定

- 全库 `stock_meta.ipo_date IS NULL` 仅 **1 只**：`sh.688827`（钶锐锶）；其 `stock_daily` 首条 `volume>0` bar 为 `2026-11-10`，共 34 根 bar、成交量合计 139,742,722。
- 两个 R11 点名的调仓日：`2026-11-13`（vol=5,572,659，close=95.98）、`2026-11-20`（vol=2,506,792，close=80.15）由 `tradable=0/reason='no_data'` 翻为 `tradable=1/reason='ok'`，`listed_at_t=1/traded_at_t=1`。
- 其余 **202 期**（均早于 2026-11-10）由 `no_data` 翻为 `not_listed`（`listed_at_t=0/traded_at_t=0/tradable=0`），语义从「缺数据」更正为「尚未上市」，与其余代码上市前处理一致。204 行完整前后值见 `evidence_E10_ipo_null_fallback.json` 的 `all_204_rows_sh_688827`。

## §4 抽查时点 + 与现有 204 期兼容/差异

抽查 4 个时点（含 R11 点名的 2026-11-13/11-20 在 §3）：

| 时点 | 行数 / included | delisted 样例 | included 样例 |
|---|---|---|---|
| 2010-01-29 | 5925 / 1663 | sh.600001, sh.600002, sh.600065, sh.600092, sh.600181 | sh.600000, sh.600004, sh.600005, sh.600006, sh.600007 |
| 2015-06-30 | 5925 / 2335 | sh.600001, sh.600002, sh.600003, sh.600065, sh.600087 | sh.600000, sh.600004, sh.600005, sh.600006, sh.600007 |
| 2021-06-30 | 5925 / 4410 | sh.600001, sh.600002, sh.600003, sh.600005, sh.600065 | bj.920000, bj.920010, bj.920021, bj.920030, bj.920047 |
| 2026-11-20 | 5925 / 5572 | sh.600001, sh.600002, sh.600003, sh.600005, sh.600065 | bj.920000, bj.920001, bj.920002, bj.920003, bj.920005 |

兼容说明：204 个调仓日（`2010-01-29`~`2026-11-20`）、5,925 代码、1,208,700 行与 `universe_snapshot_pit` 完全一致；主键 `(rebalance_date, code)`、11 列 schema、`source_tag='slde148_pit_v1'` 均不变，下游读取无需迁移。差异仅为上述 281 行（其中 `tradable` 取值翻转 78 行＝76 降 + 2 升），全部逐行列入 `pool_rebuild_diff.json`。

## §5 快照 / 现役已有行零改动 / 零越界改动

- 写前快照：`data/backup_slde148_pit3_20261228_182458.db`，`scripts/db_snapshot.py` `snapshot()`（sqlite3 backup API 在线一致 + keep=2 轮转），9,361,719,296 B，mtime `1798453655`。快照与写前活库 `universe_tradable_pit` 全量有序行 MD5 均为 `72ffd49dc4e6902b448b2a8fd2de4ec1`（1,208,700 行），`stock_daily` 均 14,673,432 行。
- 写后对账：`universe_tradable_pit` 1,208,700 行，`stock_daily` 14,673,432 行（退市补行 2 行 + 北交所 294,214 行均不变）；本轮只执行 `delete/insert universe_tradable_pit`，未触碰任何其它现役表与 `adj_factor` 口径。
- 零越界改动：`git status --porcelain` 中本会话产生的变更仅 `scripts/slde148_pit_pool.py`（+本 outbox 目录与 git 忽略的写前快照）；无 `git add` / 无台账/索引写入。

## §6 E9 / E10 独立 JSON 证据与 C6/C7 caveat 处置

- `evidence_E9_zero_volume_repair.json`：32,360 B / MD5 `3fe5e65ec5ded3f552dc39c18539bea3`，含 77 行逐行 old/new、按代码与日期计数、76 行 tradable 翻转明细。
- `evidence_E10_ipo_null_fallback.json`：95,871 B / MD5 `36f92fabe552beac24e4b7a9b3930804`，含规则文本、`sh.688827` 首成交 bar、204 行完整前后值与 204 期全表快照。
- `pool_rebuild_diff.json`：113,797 B / MD5 `bbec9371fa272c1401ac4b7bfaec54cd`，含快照 MD5、全表 281 行逐行 diff 与四类计数。
- `patch-SL-DE-148-scripts.patch`：45,429 B / MD5 `4df4529ff208b3a6b3a14aeaafe11394`；空树 `/tmp/qc148_emptytree2` 实测 `git apply --check` 与 `git apply` 均通过，落地 7 文件与工作区 7/7 逐字节一致（C6 caveat 关闭）。
- `evidence_E8_snapshot_verify.json`：960 B / MD5 `91e9978e9a7f807a56e182ab5e271798`，含写前快照全文件 MD5 `103a05fc31c2a6ed83eefc0cf9babef4`（复算完成，C7 caveat 关闭）、目标表有序行 MD5 与 `stock_daily` 行数对拍，以及 `PRAGMA quick_check` 中止的如实记录（不伪称完成）。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `.venv/bin/python /tmp/qc148_diag.py`（ro&immutable 只读诊断） | 写前 1,208,700 行/204 期；零成交误标 76 行；ipo=NULL 仅 sh.688827 | `虚拟团队/流转/_queue/outbox/SL-DE-148.3/pool_rebuild_diff.json` | 1798454747 | 113797 | bbec9371fa272c1401ac4b7bfaec54cd |
| E2 | `.venv/bin/python -c "from db_snapshot import snapshot; snapshot(..., verify=True)"` | 在线一致快照 9,361,719,296 B，全文件 MD5 `103a05fc31c2a6ed83eefc0cf9babef4` | `虚拟团队/流转/_queue/outbox/SL-DE-148.3/evidence_E8_snapshot_verify.json` | 1798454936 | 960 | 91e9978e9a7f807a56e182ab5e271798 |
| E3 | `.venv/bin/python scripts/slde148_pit_pool.py --apply` | 204 期/5925 码/1,208,700 行；2026-11-20 included 5572 | `scripts/slde148_pit_pool.py` | 1798454498 | 6146 | d122d7aeb1cb6dd7049d47c8cb55d6f3 |
| E4 | `git diff -- scripts/slde148_pit_pool.py`→空树 patch + `git apply --check`+`git apply` | 7 文件全量 patch 空树应用通过，7/7 与工作区逐字节一致 | `虚拟团队/流转/_queue/outbox/SL-DE-148.3/patch-SL-DE-148-scripts.patch` | 1798454503 | 45429 | 4df4529ff208b3a6b3a14aeaafe11394 |
| E5 | `.venv/bin/python /tmp/qc148_diff.py <snapshot>` | 插入0/删除0/更新281：76+1 零成交、2 纳入、202 上市前 | `虚拟团队/流转/_queue/outbox/SL-DE-148.3/pool_rebuild_diff.json` | 1798454747 | 113797 | bbec9371fa272c1401ac4b7bfaec54cd |
| E6 | `evidence_E9_zero_volume_repair.json` | 77 行零成交修复（76 tradable 翻转 + 1 已退市 traded_at_t 翻转），38 期 | `虚拟团队/流转/_queue/outbox/SL-DE-148.3/evidence_E9_zero_volume_repair.json` | 1798454747 | 32360 | 3fe5e65ec5ded3f552dc39c18539bea3 |
| E7 | `evidence_E10_ipo_null_fallback.json` | sh.688827 首成交 2026-11-10；2 期纳入 + 202 期 not_listed | `虚拟团队/流转/_queue/outbox/SL-DE-148.3/evidence_E10_ipo_null_fallback.json` | 1798454747 | 95871 | 36f92fabe552beac24e4b7a9b3930804 |
| E8 | `evidence_E8_snapshot_verify.json` 机检 | 快照全文件 MD5 `103a05fc31c2a6ed83eefc0cf9babef4`；目标表 MD5 `72ffd49d…` 一致；stock_daily 14,673,432 一致 | `虚拟团队/流转/_queue/outbox/SL-DE-148.3/evidence_E8_snapshot_verify.json` | 1798454936 | 960 | 91e9978e9a7f807a56e182ab5e271798 |
| E9 | `evidence_E9_zero_volume_repair.json` 机检 | 76 行由 ok/tradable=1 → suspended/0；零成交误标归零 | `虚拟团队/流转/_queue/outbox/SL-DE-148.3/evidence_E9_zero_volume_repair.json` | 1798454747 | 32360 | 3fe5e65ec5ded3f552dc39c18539bea3 |
| E10 | `evidence_E10_ipo_null_fallback.json` 机检 | 2026-11-13/11-20 两期 sh.688827 纳入，成交量 5,572,659/2,506,792 | `虚拟团队/流转/_queue/outbox/SL-DE-148.3/evidence_E10_ipo_null_fallback.json` | 1798454747 | 95871 | 36f92fabe552beac24e4b7a9b3930804 |

## §8 验收判据 1–10 逐条自检

1. 退市清单三源对拍：首轮已交付（`outbox/SL-DE-148.1/.2/`，本轮不重抓，沿用已核证据）。
2. 退市补行行数/请求/重试：首轮已交付，本轮 `stock_daily` 14,673,432 行含补行 2 行核对未变。
3. 北交所入日线/入池：首轮 294,214 行 / 362 码，本轮池内 5,925 码包含北交所，未变。
4. PIT 规则写死：§1 与 `scripts/slde148_pit_pool.py` 文件头一致；`delisted_before_t ⇔ out_date <= t` 文实一致。
5. 抽查 3 时点（实抽 4 时点）：§4，含未退市股与已退市股样例。
6. 与 204 期兼容/差异：§4，schema/主键/行数/source_tag 不变，281 行差异逐行枚举。
7. 写前快照与写后行数对账：§5，快照 `db_snapshot.py` 产物，行数 1,208,700 / 14,673,432 对账一致。
8. 现役已有行零改动：仅重建 `universe_tradable_pit`；退市补行与北交所既有行、`adj_factor` 均未触碰。
9. 零越界改动：§5，无 git 索引操作、无台账写入、无其它文件变更。
10. C5 实质偏差修复 + E9/E10 JSON：§2/§3/§6，零成交误标归零、sh.688827 两期纳入、两份独立 JSON 证据落盘。
