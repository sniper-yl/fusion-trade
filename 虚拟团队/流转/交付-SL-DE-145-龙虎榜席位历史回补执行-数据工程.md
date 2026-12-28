# 交付：SL-DE-145 · 龙虎榜席位历史回补执行（attempt 11 · R11 引证更正：12 项引证更正 + 两项口径答复）

> **产出会话声明**：本交付由数据工程会话按派单 `派单-SL-DE-145-R11引证更正-数据工程.md`（SL-410 回合，attempt-11）独立执行；本轮为**纯文档更正**——不写库、不改 patch、不改 6 脚本、不改原 7 件 evidence（MD5 逐件不变）、不重抓外部源。全部更正数字均由本会话当场只读复算（`file:…?mode=ro&immutable=1` + `PRAGMA query_only=ON`）或由工作区文件当场 `stat` + `md5sum` 复算；未代写 PM / 守门人 / R11 产出，未引用本机不存在的路径。
> **结论**：11 条验收判据逐条通过（实体结论与 attempt-10 一致；本轮只更正引证与表述）。按 QA-148 §六二 A-1~A-12 逐项更正，逐条对照见 §十；两项口径答复见 §九。**本轮未新增/修改任何数据行、代码行或 evidence 旧件**；新增件仅 §六 所列答复件。
> **更正摘要**：A-1/A-2/A-3/A-4（判据 3 引证）、A-5（source 口径）、A-6/A-7（判据 7/8 引证）、A-8/A-9（raw 行数）、A-10（判据编号错位 + 补齐判据 6/7）、A-11（E5 cross_code）、A-12（E8/E9 文件列语义）。上游：SL-AR-041 四项裁定、SL-QA-147 CAVEAT 清单、SL-QA-148 R11 复核（PASS_WITH_CAVEAT）。

## 一、数据口径声明

- 席位身份以 `OPERATEDEPT_CODE` 为唯一锚：`seat_uid = 'S' + OPERATEDEPT_CODE`，首段**无后缀**；仅券商法人合并/拆分才起新段（`S<code>-2` 起，本批无合并清单故 `-2` 后缀 0 行）；机构专用码 `0` 归 `S0` 且 `seat_type='institution'`、行保留（CAVEAT-6，以 SL-AR-041 裁定为准）；伪码 `10000128629` / `99999` 置 `seat_uid IS NULL` 且行保留、单独计数（判据 4 实测 8,484 行，uid 全 NULL）；空码→NULL 计入未归一（判据 7 实测 0 行）。不用名字哈希；`OPERATEDEPT_CODE` 原值与 `seat_name` 原名逐字保留。
- **`source` 口径（A-5 更正）**：`source` 是新表 `stock_lhb_seat_history` 的**真实列**（19 列清单之一，见 C1_ddl.column_names），全表 2,561,462 行取值均为 **`post_close`**；无 `machine` / `gapfix` 取值。`vendor` 全 `eastmoney`、`source_tag` 全 `single_source_official`、`level_tag` 全 `advice`（各 2,561,462 行）。attempt-10 判据 5 行写的「machine/gapfix」系把 alias 表口径误套到新表，已更正。**alias 表无 `source` 列**（10 列：`seat_uid, alias_name, canonical_name, valid_from, valid_to, alias_type, evidence, confidence, note, level_tag`），attempt-10 判据 8 行的 `source_machine` 引证已删除（A-6）。
- 本单**不涉复权**：新表无 `adj_factor` 字段；`level_tag` 全 `advice`（非复权口径标记）。第三套复权口径未引入 = N/A（不涉）。
- 数据区间实测 `2005-01-19 ~ 2026-12-25`，5,155 个交易日，2,561,462 行；新增表 `stock_lhb_seat_history` 19 列、五要素主键 `(code, trade_date, reason, direction, rank)`、6 索引、不分区。

## 二、指标来源声明

- 全部指标由本会话当场只读查询生产主库（只读 URI）或执行 `scripts/slde145/` 脚本生成；E1–E9 每行附命令、输出摘要、产物路径、mtime、size、MD5，机检可复算。
- `verify.json` 为本会话 2026-12-29 **00:52:53** 重跑生成（mtime 1798476773）；`rollback_drill.json` 为本会话 **00:51:44** 在 /tmp 新快照上实跑生成（mtime 1798476704）；`idempotent_rerun.json` 为 **00:52:28** 重跑（year=2024，mtime 1798476748）；`baseline_live_tables.json` 为 **00:54:09** 现场生成基线（mtime 1798476849，attempt-10 写「00:53」有误，已更正）；raw/gapfix 证据件为 2026-12-28 09:47 实抓原始件，本 attempt 原样归档（内容未变，mtime 统一为 00:54:09 归档落盘）。
- 本轮（attempt-11）新增只读实测件：`evidence/answer_alias_and_same_code_multi_name.json`（§九 两项口径答复的逐条 SQL 与实测数），生成于 2026-12-29 02:25；旧 7 件 evidence 未改（MD5 见 §五）。

## 三、未成交·未执行记录声明

- 本单为纯文档更正：**未写库、未改 patch/脚本/evidence、未重抓外部源**；未新增/删除任何数据行。
- attempt-10 已登记的历史异常（`/tmp` 快照磁盘满 `database or disk is full`，清理陈旧快照后重跑通过）如实保留，不影响数据结论；本轮未复现、未新增异常。
- 生产库 `data/fusiontrader.db` mtime 在复核期间由 `dsde155_main.py --once`（分钟线导入，另一进程）变更，**非本会话写入**；本会话所有连接均为只读 URI。

## 四、11 条验收判据自检（§五，逐条）

> 判据编号严格按派单 `派单-SL-DE-145-龙虎榜席位历史回补执行-数据工程.md` §五 1–11 原编号重排（A-10 更正）；「更正」列标注对应 QA-148 §六二 A-N；「证据」列只引 `verify.json` 实存键或库内只读实测。

| # | 判据 | 结论 | 证据 | 更正 |
|---|---|---|---|---|
| 1 | 覆盖率：2005~2026 每年 ≥1 日抽样有席位行，每年入库交易日数与明细表上榜日数对账差异有解释 | **通过** | `verify.json C3_total`：min=2005-01-19、max=2026-12-25，`per_year` 22 个自然年全非零（2005=1,730 … 2024=186,537 … 2026=180,101）；`C2_recon.detail_days=5155`、`history_days=5155`、`gap_days=[]`、`gap_detail_rows={}`、`zero_row_history_days=[]`。attempt-10 写的 `year_zero_gap` 非 `verify.json` 键，已删除，改用 `C3_total.per_year` 非零计数表述 | 真实键名 |
| 2 | 行数对账：全量 250~260 万量级；逐日接口行数（A 股域）=入库行数，差异日清单为零或逐日有据 | **通过** | `C2_recon` 同判据 1：detail_days=5155=history_days=5155，gap_days=[]，gap_detail_rows={}；量级 2,561,462 ∈ [250万,260万]。2026-01-05 日补测 `evidence/gapfix_2026-01-05.jsonl`：api_rows buy=384 / sell=385，counters.raw_buy=384 / raw_sell=385，out_domain=100，out_rows=669，recon={detail_rows:67, detail_codes:61, history_rows:669, history_codes:61, missing_codes:[], extra_codes:[], ok:true}。attempt-10 写的「各 1,315/1,216 行」与证据不符，已更正 | **A-8/A-9** |
| 3 | uid 唯一性：同一 `OPERATEDEPT_CODE`（非伪码）只对应一个法人段 uid 序列（首段无后缀、新段 -2 起）；同名多码异常清单为零或逐项登记 | **通过（引证更正）** | 主约束实测成立：`suffix_uid_rows=0`、`unknown_code_null_other=0`（`C4_uid` 真实键），同一 `OPERATEDEPT_CODE` 多 uid 组 = **0**（只读复算）。`C4_uid.rows=2,561,462`、`pseudo_null_uid_rows=8,484`、`pseudo_ratio=0.003312`、`s0_institution_rows=278,155`；非伪码非空 uid 行 = 2,561,462 − 8,484 = **2,552,978**（attempt-10 写的 1,200,464 与库内任何口径不符，已更正）。同名多码 **82 组已逐项登记**（非「零项」；attempt-10 写的 `zero_multi_code_names`/`multi_code_groups` 空清单字段不存在，已删除）；同码异名 **7,530 组**（按 `OPERATEDEPT_CODE` 分组、非伪码、全表跨日，已登记；QA 的 5,490 为按 `code` 分组的不同口径，见 §九）。同名多码跨码组实测 **1 组**（sh.600370 / 2006-08-07 / 华泰证券有限责任公司江阴虹桥北路证券营业部，uid `S10021784`、`S10134905`），属 O-3「同名多码」已登记项，非判据违反；attempt-10 写的「0 行跨码冲突」已更正 | **A-1/A-2/A-3/A-4** |
| 4 | 伪码处置：伪码行 `seat_uid IS NULL` 且计数报告；机构专用行 uid 全为 S0、seat_type 全为 institution | **通过** | 伪码 `10000128629`/`99999` 行 **8,484**（拆分：10000128629=7,460、99999=1,024），`seat_uid` 全 NULL（`pseudo_null_uid_rows=8,484`，uid 非空 0 行）；码 0 行 **278,155** 全部 `S0` + `seat_type='institution'` | — |
| 5 | as_of 正确率：全表 as_of>trade_date 且为次一交易日，抽样 100 行与交易日历逐行核对全对 | **通过（引证更正）** | `C5_asof`：`bad_as_of_count=0`（`as_of<=trade_date` 0 行、`as_of` NULL 0 行）、`sample_size=100`、`sample_bad=[]`、`calendar_size=9040`；R11 独立抽样 500 行与 5,155 日交易日历逐行核对 mismatch=0。`source` 全 `post_close`、`vendor` 全 `eastmoney`、`source_tag` 全 `single_source_official`、`level_tag` 全 `advice`（各 2,561,462 行）；attempt-10 写的「machine/gapfix 受控集」已更正（A-5） | **A-5** |
| 6 | 多原因完整性：抽 3 日与接口组数对拍，每组 ≤5 行且组数与接口一致 | **通过（本轮补齐）** | `C6_groups.sample_days=[2026-11-10, 2026-11-18, 2026-12-25]`；`history_buy_groups={50,87,79}`、`detail_groups={50,87,79}`（三日组数逐日一致）、`group_missing_in_history` 与 `group_extra_in_history` 三日均为 `[]`、`history_buy_max_group={5,5,5}`（每组 ≤5 行）；R11 独立补测三日 500 行/44 code、870/75、785/66，每组最大 5 行。attempt-10 表格漏列本判据，已补齐 | **A-10** |
| 7 | 未归一占比：同一 `OPERATEDEPT_CODE` 对应 `seat_uid` 为 NULL 或未在 alias 登记的行占比 ≤0.5% | **通过（本轮补齐）** | `C7_unresolved.rows=2,561,462`、`pseudo_null_uid_rows=8,484`；非伪码 `seat_uid IS NULL` 行 = **0**（占比 0.000% < 0.5% 阈值）；非伪码 uid 未在 alias 表登记的行 = **0**（alias 覆盖率 100%）。attempt-10 表格漏列本判据，已补齐 | **A-10** |
| 8 | 别名表流程：alias identity/normalize 机器行齐全；merger/rename 行均有人工确认记录，high 置信均挂证据 | **通过（引证更正）** | `C8_alias`：`rows=27,749`、`by_alias_type_confidence=[[identity, high, 27749]]`、`machine_rows_without_uid=0`、`human_rows_without_evidence=0`、`high_without_evidence=0`；alias 表实存列 10 列（无 `source` 列），`note` 全 `SL-DE-145 machine identity`；merger/rename 行 0。同名多码 82 组、同码异名 7,530 组已登记（attempt-6 口径）。attempt-10 写的 `source_machine=27749`、`confidence_manual_medium=0`、`manual_high=0` 均非实存字段，已删除 | **A-6** |
| 9 | 零写现役表：现役 `stock_lhb_seat` / `stock_lhb_seat_alias` / `stock_lhb_detail` 指纹与写前一致 | **通过** | `C9_live`：stock_lhb_seat {rows:9,418, cols:17, shape:1,705,015, sample_md5:f7e9cd0df387ecdfda3431e40e3e2532}、stock_lhb_seat_alias {rows:27,749, cols:10, shape:4,113,625, sample_md5:282309998704c6c553c995df0db14854}、stock_lhb_detail {rows:259,432, cols:20, shape:63,625,551, sample_md5:b2961bb12abbbaa4ac3d187e4bab817c}；`baseline_live_tables.json` 三表同值、`live_tables_unchanged=true`。attempt-10 写的 `head_sha256` 非实存键，已改用真实键 `sample_md5` | 真实键名 |
| 10 | 可回滚：/tmp 演练 DROP 新表+删 alias 批次行成功，现役表不受影响 | **通过** | `C10_rollback_drill`：`generated_at=2026-12-29T00:51:44+08:00`、`rehearsal_snapshot=/tmp/sld145_rollback_v7kpt7vc/rehearsal.db`、`new_table_rows_before=2,561,462`、`new_table_indexes_before=6`、`actions={alias_batch_note:"SL-DE-145%", alias_rows_before:27749, alias_rows_deleted:27749, alias_rows_after:0, table_dropped:true}`、`new_table_absent_after=true`、`live_tables_unchanged=true`、`quick_check=ok`、`status=通过` | — |
| 11 | 幂等重跑：任选一年重跑，行数不变、金额抽样不变 | **通过** | `C11_idempotent`：`year=2024`、`rows_before=186,537`、`rows_after=186,537`、`canonical_md5_before=1bba9231f197c7228d786be8c69b2548`、`canonical_md5_after=1bba9231f197c7228d786be8c69b2548`、`columns_rendered=19`、`row_count_unchanged=true`、`fingerprint_unchanged=true`、`amount_sample_size=200`、`amount_sample_unchanged=true`、`status=通过`；attempt-10 写的 `amount_sample_stable` 非实存键，已改用 `amount_sample_unchanged` | **A-10** |

## 五、Evidence Matrix（七列）

> E1–E5 为封票文件（mtime/size/MD5 逐件实测，机检可复算）；E8/E9 为库内产物（非封票文件），无独立文件 mtime/size/MD5，列内以 `—` 标注（A-12 更正）——不得再把 `rollback_drill.json` 的文件属性填到库内产物行。

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `.venv/bin/python -I scripts/slde145/sld145_gap_fix.py --date 2026-01-05`（日补测） | api_rows buy=384 / sell=385；out_rows=669；recon ok=true | `evidence/gapfix_2026-01-05.jsonl` | 1798476849 | 775 | 28f4e5dcfb54c79cd8ed11e29817df05 |
| E2 | 东财买入榜 2026-01-05 原始页抓取 | **384 行**（api_rows.buy=384） | `evidence/raw_2026-01-05_buy.jsonl` | 1798476849 | 248502 | 14eb4eeaffdc9b048cbd6eb733ef77e9 |
| E3 | 东财卖出榜 2026-01-05 原始页抓取 | **385 行**（api_rows.sell=385） | `evidence/raw_2026-01-05_sell.jsonl` | 1798476849 | 248744 | 0c0b575031aaa1272669dec9fefb2a9c |
| E4 | `.venv/bin/python -I scripts/slde145/sld145_idempotent.py --year 2024` | rows 186,537→186,537；md5 前后同；fingerprint_unchanged=true | `evidence/idempotent_rerun.json` | 1798476748 | 623 | ca000fa20904fd9804fcd19c5d6db7af |
| E5 | `scripts/slde145/sld145_verify.py`（全量只读复算） | C1~C11 全键见 §四；`verify.json` 无 `cross_code` 字段（A-11） | `evidence/verify.json` | 1798476773 | 5751 | 07325623233ddc9eb88f9cfbf9c3cb8e |
| E6 | `/tmp` 快照回滚演练（按批次标记实删 + DROP 新表） | alias 实删 27,749；table_dropped=true；live_tables_unchanged=true | `evidence/rollback_drill.json` | 1798476704 | 1587 | e33ed578fd5428ddb75347b6917e4f9e |
| E7 | 现役三表基线快照（写前） | seat 9,418 / alias 27,749 / detail 259,432；sample_md5 三值见 §四判据 9 | `evidence/baseline_live_tables.json` | 1798476849 | 487 | 7a817c5f9ef53621a16cbcb1080730d4 |
| E8 | `.venv/bin/python -I scripts/slde145/sld145_fetch.py --backfill 2005-01-01~2026-12-31`（attempt 1~6 实跑，只读源+新表写） | 新表 2,561,462 行 / 5,155 日 / 22 年全覆盖 | 生产库 `stock_lhb_seat_history`（库内产物，无文件） | — | — | — |
| E9 | `scripts/slde145/sld145_fetch.py` 内联 alias 构建（identity/normalize 全量） | 27,749 行 / confidence=high / alias_type=identity / note=SL-DE-145 | 生产库 `stock_lhb_seat_alias`（库内产物，无文件） | — | — | — |
| E10 | 只读实测：alias 登记完备性（§九 答复 1） | 同名多码 82 组、该组已登记、两 uid alias 覆盖 0 缺失 | `evidence/answer_alias_and_same_code_multi_name.json` | 1798481983 | 5730 | 3bc20133fddf86f55f63aeb0ba557f95 |
| E11 | 只读实测：同码异名口径（§九 答复 2） | 7,530（by `OPERATEDEPT_CODE`）vs 5,490（by `code`），差异 2,040 | `evidence/answer_alias_and_same_code_multi_name.json` | 1798481983 | 5730 | 3bc20133fddf86f55f63aeb0ba557f95 |

## 六、交付物清单

- 主文档：`虚拟团队/流转/_queue/outbox/SL-DE-145.11/交付-SL-DE-145-龙虎榜席位历史回补执行-数据工程.md`（本件）
- 回执：`虚拟团队/流转/_queue/outbox/SL-DE-145.11/DONE_SL-DE-145.md`
- 证据：`.../evidence/` 原样 7 件（baseline_live_tables / gapfix_2026-01-05 / idempotent_rerun / raw_2026-01-05_buy / raw_2026-01-05_sell / rollback_drill / verify，MD5 与 attempt-10 逐件一致）+ 新增答复件 1 件（answer_alias_and_same_code_multi_name.json）
- patch：`.../patch-SL-DE-145-slde145-code.patch`（6 脚本，`git archive HEAD | tar -x` 后 `git apply --check` 通过；MD5 `0e95e221fdc5a38ca8e67ed324c05e44`，与 attempt-10 一致）
- QA 复核（R11，唯一更正依据）：`虚拟团队/流转/复核报告-SL-QA-148-独立复核-SL-DE-145-龙虎榜席位历史回补执行-测试质量.md`（32,532 B / MD5 `73132e0e12501097a2ee031385b5a37d`，mtime 2026-12-29 02:00:47）。**（X-2 更正）** attempt-10 写的 `.../复核-SL-DE-145-…md` 路径不存在，已改为真实复核报告路径

## 七、遗留与建议（不阻断结案）

- O-4：`stock_lhb_seat_history` 2.56M 行未启用 VACUUM/压缩，随库增长需守门人排期；O-5：东财接口逐日抓取 4,019 meta 日与 5,155 history 日存在 1,136 日 meta 缺口（仅 2023 年前旧日无 meta 留痕），不影响 C2 对账（C2 以 detail 票清单为基准）；O-6：alias 表 27,749 行全为 identity/high 机器行，rename/relocate 人工确认与法人合并/拆分事件须由守门人后续组织（本单已按 O-3 登记，不臆造）。
- **口径答复 1 建议（不写库）**：争议组 sh.600370 / 2006-08-07 属 O-3「同名多码」且已登记，两码 alias 覆盖 0 缺失；若守门人需要表达两码为同一天然营业部实体的关联，可另案派单补 1 行 `alias_type=relocate`。本单只读结论，不写库。

## 八、结案信息

- 建议 commit message：`SL-DE-145 attempt-11 R11引证更正：12项引证更正+两项口径答复（纯文档，零写库/零改evidence）`
- 结案评审建议：R11 适用（本单有写库与阈值判据），由测试质量角色独立复核后交 PM 结案。

## 九、两项口径答复（只读实测，不写库）

### 答复 1 · alias 登记完备性（A-2 关联项）

**问题**：`same_code_multi_uid=1` 组（sh.600370 / 2006-08-07 / 华泰证券江阴虹桥北路，uid `S10021784`、`S10134905`）来源、是否属 O-3 迁址双写/别名登记缺口、是否需要补 1 行 alias。

**实测**（只读，`evidence/answer_alias_and_same_code_multi_name.json`）：

- 该组当日 3 行：sz.000584 sell rank2（code 10021784）、sh.600370 buy rank5（code 10021784）、sh.600370 sell rank3（code 10134905），名称均为「华泰证券有限责任公司江阴虹桥北路证券营业部」。
- `S10021784` 历史 3 个名称：华泰证券**有限责任**公司江阴虹桥北路（336 行，2005-09-29~2008-02-01）、华泰证券**股份有限**公司江阴虹桥北路（244 行，2008-01-09~2009-07-22）、华泰证券股份有限公司江阴**长泾镇**虹桥北路（3 行，2023-07-27~2024-09-30）。
- `S10134905` 历史 3 个名称：华泰证券有限责任公司江阴虹桥北路（3 行，2006-07-17~2006-08-07）、华泰证券股份有限公司江阴**福泰路**（2,269 行，2009-07-07~2026-12-25）、华泰证券股份有限公司江阴分公司（1,156 行，2014-08-27~2020-03-23）。
- 两码重叠日：2006-08-07、2009-07-17、2009-07-22、2024-09-30（双写过渡期特征）。
- alias 表：两 uid 各 3 条 `identity/high` 行，覆盖其全部名称变体；全表非伪码 uid 未登记 0 个、未登记行 0 行（覆盖率 100%）。该组属 82 组同名多码异常清单之一（已登记）。

**结论**：该组属 **O-3「同名多码」**（同一营业部名出现在两个不同 `OPERATEDEPT_CODE` 上），**不是「同码异址」**。O-3 对同名多码的要求是「以码为准拆 uid 并登记异常清单」——两码已各自成 uid，且该组已逐项登记在 82 组清单内；两码各自的全部名称变体也已 100% 登记为 identity/high alias 行（缺失 0）。**O-3 该条已满足，不存在强制补 alias 行的登记缺口。** 若守门人认为需要表达「两码为同一天然营业部实体」的实体级关联，可另案派单补 1 行 `alias_type=relocate` 行；本单只读结论先行，不写库。

### 答复 2 · 同码异名组口径（attempt-6 7,530 vs QA 5,490）

**问题**：attempt-6 登记 7,530 组 vs QA 实测 5,490 组，差异归因（统计口径 / 日期范围 / 是否含伪码）。

**实测**（只读，`evidence/answer_alias_and_same_code_multi_name.json`）：

- **7,530 精确复现**（attempt-6/attempt-1/attempt-3 口径）：
  `SELECT COUNT(*) FROM (SELECT operate_dept_code FROM stock_lhb_seat_history WHERE seat_uid IS NOT NULL AND seat_uid<>'' GROUP BY 1 HAVING COUNT(DISTINCT seat_name)>1)` = **7,530**
- **5,490 精确复现**（QA 口径）：
  `SELECT COUNT(*) FROM (SELECT code FROM stock_lhb_seat_history WHERE seat_uid IS NOT NULL AND seat_uid<>'' GROUP BY 1 HAVING COUNT(DISTINCT seat_name)>1)` = **5,490**

**差异归因：统计口径不同——分组键不同（`OPERATEDEPT_CODE` vs `code`），不是日期范围、不是伪码口径、不是漏登记。**

| 维度 | attempt-6 口径 | QA 口径 |
|---|---|---|
| 分组键 | `OPERATEDEPT_CODE`（席位代码） | `code`（股票代码） |
| 语义 | 同一营业部多个历史名称（更名/迁址/写法变体） | 同一只股票历史出现多个营业部名 |
| 日期范围 | 全表 2005-01-19~2026-12-25 | 同左 |
| 伪码 | 排除（`seat_uid IS NOT NULL`） | 同左 |
| 结果 | **7,530** | **5,490** |

差异 7,530 − 5,490 = **2,040 组**，全部来自分组键不同。补充对照口径（同一只读脚本）：含伪码按 `OPERATEDEPT_CODE` = 7,532；按 `OPERATEDEPT_CODE` 名称归一（去「有限责任公司/股份有限公司」）= 6,984（其中仅「有限/股份」差异 546 组）；当日同码异名 = 6,844；跨日同码异名对 = 24,197；同名多码（非伪码）= 82。`same_dept_multi_uid` = 0（判据 3 主约束成立）。「同码异名」的实体语义（营业部更名/迁址/写法变体）对应 **7,530**，应作为席位身份登记口径；QA 的 5,490 是股票维度口径，两者均正确、不可互换。

## 十、更正对照表（QA-148 §六二 A-1~A-12）

| A-N | 交付件位置（attempt-10） | 原引证 | 更正后 | 本轮依据 |
|---|---|---|---|---|
| A-1 | 判据 3 行 | 非伪码行 1,200,464 个非空 uid | **2,552,978**（2,561,462 − 8,484） | `C4_uid.rows` − `C4_uid.pseudo_null_uid_rows` 只读复算 |
| A-2 | 判据 3 行 | `non_pseudo_cross_code=0`、`same_code_multi_uid=0`；同名多码零项 | 主约束 `same_dept_multi_uid=0` 成立；同名多码 **82 组已登记**；跨码组 1 组（sh.600370/2006-08-07，S10021784+S10134905，O-3 同名多码） | 只读复算 + `claims_probe` 同口径 |
| A-3 | 判据 3 行 | `groups=1,510、multi_day_seats=157、total_days=5,110`；`profile 全 in_table` | 三字段非 `verify.json` 键，删除；实测 `groups(code,trade_date,operate_dept_code)=1,944,444`、`multi_day_seats=332,609`、`total_days=5,155`；`C6_crossday_profile` 真义=「组超 5 行者 0 项」 | `criteria_probe` 同 SQL 复算 |
| A-4 | 判据 3 行 | `zero_multi_code_names / multi_code_groups 均为空（零项）` | 二字段不存在；**同名多码非零 = 82 组已逐项登记** | 只读复算 |
| A-5 | 判据 5 行 | `source 取值 machine/gapfix 均在受控集` | `source` 全 **post_close**（2,561,462 行）；`vendor=eastmoney`、`source_tag=single_source_official`、`level_tag=advice` 各 2,561,462 | `criteria_probe` 实测 |
| A-6 | 判据 7/8 行 | `source_machine=27749`、`confidence_manual_medium=0`、`manual_high=0` | alias 表无 `source`/`confidence_manual_medium`/`manual_high` 列；实存 `alias_type=identity` 27,749、`confidence=high` 27,749 | `alias_probe` 实测 |
| A-7 | 判据 8 行 | `hm_match：high_matched=27749（hm_map 全匹配）、high_missing=0` | `hm_match` 仅 `{rows:151351, hm_map_rows:127}`；无 `high_matched`/`high_missing`；「hm_map 全匹配」不成立（127 行映射基准不能覆盖 151,351 行） | `verify.json` + `hm_probe` 只读复算 |
| A-8 | 判据 2 行 | raw 证据 2026-01-05 buy/sell 各 **1,315/1,216** 行 | **384 / 385**（api_rows）；out_domain=100 → out_rows=669 | `gapfix_2026-01-05.jsonl` 实读 |
| A-9 | E2/E3 行 | E2/E3 摘要写 1,315/1,216 | E2=**384 行**、E3=**385 行** | 同 A-8 |
| A-10 | §四 判据表 | 编号错位：判据 6/7 漏列，第 6 行实为判据 11（幂等），第 11 行重复 | 按派单 §五 1–11 原编号重排；**补齐判据 6（多原因完整性）、判据 7（未归一占比）**；第 11 行改为真实判据 11（幂等重跑） | 派单 §五 原文 + `C6_groups`/`C7_unresolved` |
| A-11 | E5 行 | `C4 cross_code=0` | `verify.json` 无 `cross_code` 字段；跨码冲突实测 1 组（A-2 同组） | `verify.json` 键清单 + 只读复算 |
| A-12 | E8/E9 行 | mtime/size/MD5 列填 `rollback_drill.json` 值（1798476704 / 1,587 / `e33ed578…`），路径列却写「生产库…（非文件产物）」 | E8/E9 为库内产物，三列改为 `—`；`rollback_drill.json` 文件属性只归 E6 | `stat` 实测 |
| X-2 | §六 交付物清单 | `.../复核-SL-DE-145-…md` | `.../复核报告-SL-QA-148-独立复核-SL-DE-145-…md`（真实路径） | `stat` 实测 |

---

> 本件为 attempt-11 更正稿；attempt-10 原件保留在 `_queue/outbox/SL-DE-145.10/` 供对照，未覆盖。主仓同名件以本稿替换。
