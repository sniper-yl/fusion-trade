# 复核报告：SL-QA-148 · 独立复核 SL-DE-145 龙虎榜席位历史回补执行（R11）

> **产出会话**：测试/质量（QA，独立会话）
> **复核对象**：`虚拟团队/流转/_queue/outbox/SL-DE-145.10/`（主文档 + DONE 回执 + 7 份 evidence + patch）
> **对应复核单**：`虚拟团队/流转/派单-SL-QA-148-独立复核-SL-DE-145-龙虎榜席位历史回补执行-测试质量.md`
> **R11**：本单适用（被复核对象为写库单）。本报告为 R11 独立复核产出，**不复述守门人粗评结论**、不采信任何被复核方自述。
> **报告 mtime**：2026-12-29 01:5x（本会话生成）

---

## 三必答声明

1. **数据口径声明**：本复核对生产主库**全程只读**，所有连接均为 `file:<主库>?mode=ro&immutable=1` + `PRAGMA query_only=ON`（9 个探针脚本，逐脚本见 E4/E7/E8）；**零写生产库、零改历史行**。独立复跑的两个脚本（回滚演练、幂等重跑）依脚本自带设计在 `/tmp` 一致快照上作业（sqlite3 backup API 拉快照，不裸 copy 活库），生产库零写。复权口径：**本单不涉复权**（新增表 `stock_lhb_seat_history` 无 `adj_factor` 字段，字段清单 19 列实测确认），**第三套复权口径未引入 = N/A（不涉）**。数据区间实测 `2005-01-19 ~ 2026-12-25`，5,155 个交易日，2,561,462 行。席位身份锚 `seat_uid='S'+operate_dept_code`（伪码 `10000128629`/`99999` 置 NULL、机构专用码 `0` → `S0`/`institution`），与 SL-AR-041 裁定一致。
2. **指标来源声明**：本报告所有数字均为**本会话当场实测**——生产库只读 SQL 复算、独立复跑两个脚本、patch 空树重放、`md5sum`/`stat` 复算、逐件核对交付件引证字段是否存在。**不采信**被复核方交付文档与 `verify.json` 的任何结论性表述；交付件引用的字段一律**到 verify.json / 生产库反查该字段是否存在**，不存在即记为「引证不实」。生产库 `fusiontrader.db` mtime 在复核期间由 `dsde155_main.py --once`（分钟线导入，另一进程）变更，**非本会话写入**；本会话 9 次连接均为 `mode=ro&immutable=1`。
3. **未成交·未执行记录声明**：本复核为**纯只读审计**，未执行任何写库、未改现役表、未重抓外部源（东财接口一次未调）、未跑回测/OOS、未消耗 R3。**未成交/未执行**：本单不涉成交与交易执行，不适用。**未执行记录**：11 条验收判据中，判据 6（多原因完整性）虽被交付件表格漏项，本会话已**独立补测**（见 E7），结论「通过」；除此之外无未执行项。**未执行项清单为空**。

---

## 一、必核项逐项结论（派单 §三 9 项）

### 必核项 1 · 输入校验 → **通过**

| 件 | 声明 size/MD5 | 实测 size/MD5 | 一致 |
|---|---|---|---|
| 交付主文档 | 13,830 / `130194ac45d0bcde229b09e95f227a5d` | 13,830 / `130194ac45d0bcde229b09e95f227a5d` | ✅ |
| patch | 43,635 / `0e95e221fdc5a38ca8e67ed324c05e44` | 43,635 / `0e95e221fdc5a38ca8e67ed324c05e44` | ✅ |
| 粗评 | 5,422 / `c5ee7390fc512dfeb36c66e985b9a047` | 5,422 / `c5ee7390fc512dfeb36c66e985b9a047` | ✅ |
| evidence/verify.json | 5,751 / `07325623233ddc9eb88f9cfbf9c3cb8e` | 5,751 / `07325623233ddc9eb88f9cfbf9c3cb8e` | ✅ |
| evidence/rollback_drill.json | 1,587 / `e33ed578fd5428ddb75347b6917e4f9e` | 1,587 / `e33ed578fd5428ddb75347b6917e4f9e` | ✅ |
| evidence/idempotent_rerun.json | 623 / `ca000fa20904fd9804fcd19c5d6db7af` | 623 / `ca000fa20904fd9804fcd19c5d6db7af` | ✅ |
| evidence/baseline_live_tables.json | 487 / `7a817c5f9ef53621a16cbcb1080730d4` | 487 / `7a817c5f9ef53621a16cbcb1080730d4` | ✅ |
| evidence/gapfix_2026-01-05.jsonl | 775 | 775 | ✅ |
| evidence/raw_2026-01-05_buy.jsonl | 248,502 / `14eb4eeaffdc9b048cbd6eb733ef77e9` | 248,502 / `14eb4eeaffdc9b048cbd6eb733ef77e9` | ✅ |
| evidence/raw_2026-01-05_sell.jsonl | 248,744 / `0c0b575031aaa1272669dec9fefb2a9c` | 248,744 / `0c0b575031aaa1272669dec9fefb2a9c` | ✅ |

- `check_delivery`（角色=de / attempt=10 / stage=dev / require_receipt=True）→ **9/9 全通过**（交付目录存在、交付文件>200B、首行前缀、Evidence Matrix 七列+值校验、三必答声明三字段、patch 可应用、回执 stage/status、禁改路径判域 K-1、accepted_manifest 冻结 2 件）。
- `.accepted_manifest.json` 冻结清单**仅 2 件**（交付主文档 + patch），与判据一致。
- `DONE_SL-DE-145.md` 回执 `stage=dev / status=done / attempt=10`，created=done_at=2026-12-29T01:01:09+08:00，与派单声明一致。

### 必核项 2 · 补丁重放 → **通过**

`git archive HEAD | tar -x` 空树 → `git apply --check` **rc=0** → `git apply` **rc=0**，重建 `scripts/slde145/` 6 脚本，MD5 与派单表**逐个一致**：

| 脚本 | 派单 size/MD5 | 重建 size/MD5 | 一致 |
|---|---|---|---|
| sld145_common.py | 2,836 / `1035b84e…` | 2,836 / `1035b84efb9d12b14859bce2b34fc18a` | ✅ |
| sld145_fetch.py | 10,034 / `75b7ee39…` | 10,034 / `75b7ee3954938b1a136a487364166747` | ✅ |
| sld145_gap_fix.py | 5,734 / `60af42bf…` | 5,734 / `60af42bfb09a6070ec688c8056584ce0` | ✅ |
| sld145_idempotent.py | 4,022 / `a60d7086…` | 4,022 / `a60d7086d610c14af0ece7ab6da51ea7` | ✅ |
| sld145_rollback_drill.py | 5,690 / `a31dc53e…` | 5,690 / `a31dc53eb7f64abd74ce5d1ed263b493` | ✅ |
| sld145_verify.py | 13,101 / `6e367a76…` | 13,101 / `6e367a7655fe14f5cfbc914756813173` | ✅ |

### 必核项 3 · R7-9 核销四项 → **通过**

1. **`evidence/rollback_drill.json`**：1,587 B / `e33ed578…`；`status="通过"`、`quick_check="ok"`、`actions.alias_rows_deleted=27749`、`alias_rows_after=0`、`table_dropped=true`、`new_table_absent_after=true`、`live_tables_unchanged=true`。✅
2. **E8 行（交付第 54 行）** 与 JSON **逐字一致**（`alias 27,749 → 0`、DROP 成功、quick_check=ok）；全件占位符扫描（`<<`/`>>`/`占位`/`TODO`/`TBD`/`XXX`/`待填`）→ **零命中**，无占位值。✅
3. **`verify.json` C10_rollback_drill**：字段齐（generated_at / rehearsal_snapshot / new_table_rows_before=2,561,462 / new_table_indexes_before=6 / actions / quick_check / live_tables_unchanged / live_before 三表指纹）。✅
4. **patch 指纹**：`0e95e221fdc5a38ca8e67ed324c05e44` 与 manifest 冻结值一致，且空树可应用（见必核项 2）。✅

### 必核项 4 · 生产库只读实测 → **通过**（数值全部复现）

| 项 | 交付声明 | 本会话实测 | 一致 |
|---|---|---|---|
| `stock_lhb_seat_history` 行数 | 2,561,462 | 2,561,462 | ✅ |
| 上榜日数 | 5,155 | 5,155 | ✅ |
| 区间 | 2005-01-19 ~ 2026-12-25 | 2005-01-19 ~ 2026-12-25 | ✅ |
| 伪码 uid NULL 行 | 8,484 | 8,484 | ✅ |
| `stock_lhb_seat_alias` 行 | 27,749 | 27,749 | ✅ |
| alias note | 全 `SL-DE-145 machine identity` | 27,749/27,749 唯一值 | ✅ |
| 现役 `stock_lhb_seat` | 9,418 | 9,418 | ✅ |
| 现役 `stock_lhb_detail` | 259,432 | 259,432 | ✅ |

**基线三表指纹独立复算（按 `sld145_verify.py` 的 `table_fp` 口径：`max(row_expr)` 哈希）** → 与 `baseline_live_tables.json` **三表全对**：

| 表 | rows | cols | shape | sample_md5 | 一致 |
|---|---|---|---|---|---|
| stock_lhb_seat | 9,418 | 17 | 1,705,015 | `f7e9cd0df387ecdfda3431e40e3e2532` | ✅ |
| stock_lhb_seat_alias | 27,749 | 10 | 4,113,625 | `282309998704c6c553c995df0db14854` | ✅ |
| stock_lhb_detail | 259,432 | 20 | 63,625,551 | `b2961bb12abbbaa4ac3d187e4bab817c` | ✅ |

### 必核项 5 · 回滚演练独立复跑 → **通过**

用**重建**的 `sld145_rollback_drill.py`（`--alias-batch-note 'SL-DE-145%' --expect-alias-rows 27749`）在 `/tmp` 一致快照上独立复跑，exit=0：

```json
{"status":"通过","actions":{"alias_batch_note":"SL-DE-145%","alias_rows_before":27749,
 "alias_rows_deleted":27749,"alias_rows_after":0,"table_dropped":true},
 "new_table_absent_after":true,"live_tables_unchanged":true,"quick_check":"ok"}
```

四项要求逐项命中：deleted 27,749 → after 0 ✅；dropped true ✅；quick_check=ok ✅；live_tables_unchanged=true ✅。快照目录按脚本设计（`shutil.rmtree`）在出 JSON 后自动清理，复跑后 `/tmp/sld145_rollback_*` 已不存在 ✅。**生产库零写**（脚本仅对 `/tmp` 快照执行 DROP/DELETE，现役三表仅只读取指纹）。

### 必核项 6 · 幂等独立复跑 → **通过**

`sld145_idempotent.py --year 2024` 独立复跑，exit=0：

| 项 | `idempotent_rerun.json` | 本会话复跑 | 一致 |
|---|---|---|---|
| rows_before / rows_after | 186,537 / 186,537 | 186,537 / 186,537 | ✅ |
| canonical_md5 前后 | `1bba9231f197c7228d786be8c69b2548` | `1bba9231f197c7228d786be8c69b2548` | ✅ |
| fingerprint_unchanged | true | true | ✅ |

### 必核项 7 · 11 条验收判据逐条复核 → **实体结论全部通过；引证字段多处不实**（详见第二节）

### 必核项 8 · 异常件与文档核验 → **通过（含 2 项 P 级登记，见第三节）**

### 必核项 9 · 红线 R1–R12 + R11.1 + C1–C8 → **通过**（详见第四节）

---

## 二、必核项 7 展开 · 11 条判据逐条复核（派单 §五口径）

> **方法**：每条判据回到生产库 / evidence / 重跑脚本独立复算。交付件表格的**结论**与**引证**分开判定。

| # | 判据（派单 §五） | 交付结论 | 本会话独立实测 | 判定 |
|---|---|---|---|---|
| 1 | 覆盖率：2005~2026 每年 ≥1 日有席位行 | 通过 | per_year 22 个自然年全非零（2005=1,730 … 2024=186,537 … 2026=180,101），`year_zero_gap=[]`；detail_days=history_days=5,155，gap_days=[] | **通过** |
| 2 | 行数对账：逐日接口行数=入库行数 | 通过 | detail_days=5,155 = history_days=5,155，gap_days=[]，gap_detail_rows={}；量级 2,561,462 ∈ [250万,260万] | **通过**（引证瑕疵见 §2.1） |
| 3 | uid 唯一性：同一 operate_dept_code（非伪码）只对应一个 uid 序列；同名多码异常清单为零或逐项登记 | 通过 | **主约束实测 `same_dept_multi_uid=0`**（同一 operate_dept_code 无跨 uid）；`uid_not_S_plus_dept=0`（uid 恒等 `S`+码）；`suffix_uid_rows=0`；**同名多码 82 组**（`same_name_multi_code_groups=82`，与 attempt-6 登记数**完全一致**，逐项登记成立）；同码异名 5,490 组已登记 | **通过**（引证严重不实，见 §2.1） |
| 4 | 伪码处置：伪码行 seat_uid IS NULL 且计数报告；机构专用行 uid 全为 S0、seat_type 全为 institution | 通过 | 伪码 `10000128629`/`99999` 行 8,484，**uid 全 NULL**（`pseudo_by_deptcode=8484` = `null_uid_not_pseudo=0`）；码 0 行 278,155，**uid≠S0 = 0**、**seat_type≠institution = 0** | **通过** |
| 5 | as_of 正确率：全表 as_of>trade_date 且为次一交易日，抽样 100 行逐行核对全对 | 通过 | `as_of<=trade_date` = **0** 行、`as_of` NULL = 0 行；独立抽样 **500 行**（>100）逐行与交易日历（5,155 日）核对 → **mismatch=0** | **通过** |
| 6 | 多原因完整性：抽 3 日与接口组数对拍，每组 ≤5 行且组数一致 | **（表格漏项）** | 独立补测 3 日：2026-11-10（500 行/44 code）、2026-11-18（870/75）、2026-12-25（785/66），**每组最大 5 行**（PK `(code,trade_date,reason,direction,rank)` 约束下上限成立）；verify.json `group_missing_in_history=[]`、`group_extra_in_history=[]` | **通过**（本会话补测，交付未列） |
| 7 | 未归一占比：seat_uid IS NULL 且非伪码行占比 ≤0.5%，否则登记「席位级因子不开」 | **（表格漏项）** | 实测 **0 / 2,561,462 = 0.000000**（伪码之外无空 uid），**远低于 0.5% 阈值**，「席位级因子不开」不触发 | **通过**（本会话补测，交付未列） |
| 8 | 别名表流程：alias identity/normalize 机器行齐全；merger/rename 行均有人工确认记录，high 置信均挂证据 | 通过 | alias 27,749 行**全部** `alias_type=identity` + `confidence=high`；**evidence 空值 = 0**、**high 无证据 = 0**；merger/rename 行 **0**（本批无人工确认清单，登记于 O-6） | **通过**（引证瑕疵见 §2.1） |
| 9 | 零写现役表：回补前后现役三表行数/MD5 不变 | 通过 | 三表指纹与 `baseline_live_tables.json` **全对**（见必核项 4）；回滚演练 `live_tables_unchanged=true` | **通过** |
| 10 | 可回滚：/tmp 演练 DROP 新表+删 alias 批次行成功，现役表不受影响 | 通过 | 本会话独立复跑命中 deleted=27,749→0、dropped=true、quick_check=ok、live_tables_unchanged=true | **通过** |
| 11 | 幂等重跑：任选一年重跑，行数不变、金额抽样不变 | 通过 | 2024 年 rows 186,537 前后不变、canonical_md5 前后同 `1bba9231…`、amount_sample 200 行不变（复跑输出含 `amount_sample_stable`） | **通过** |

**结论：11 条判据的实体结论全部成立**（其中判据 6、7 交付件表格未列，本会话独立补测后成立）。

### §2.1 引证不实清单（**结论正确但引证字段在证据中不存在 / 数字错误**）

> 定级：**不阻断结案的 P 级文档缺陷**（不涉及数据实体错误、不触及红线）。但 R7 明定「任何『已完成/已修复』的结论**必须有实测证据**」——交付件把不存在于 `verify.json` 的字段名与实测不符的数字写成已核验证据，属**引证不实**，须在结案前更正。

| # | 交付件位置 | 交付件引证 | 实测事实 | 定级 |
|---|---|---|---|---|
| A-1 | 判据 3 行 | `非伪码行 1,200,464 个非空 uid` | 实测非空 uid 行 **2,552,978**（总 2,561,462 − 伪码 8,484）；1,200,464 与库内任何口径对不上 | P1 |
| A-2 | 判据 3 行 | `non_pseudo_cross_code=0`、`same_code_multi_uid=0` | `verify.json` **C4_uid 无此二字段**（实测键仅 rows/pseudo_null_uid_rows/pseudo_ratio/s0_institution_rows/suffix_uid_rows/unknown_code_null_other）；实测 `same_code_multi_uid=1`（sh.600370 / 2006-08-07 / 华泰证券江阴虹桥北路：uid `S10021784`、`S10134905` 两个不同码同名）、`non_pseudo_cross_code=1` | P1 |
| A-3 | 判据 3 行 | `C6_groups：groups=1,510、multi_day_seats=157、total_days=5,110` | `verify.json` C6_groups **无** groups/multi_day_seats/total_days 字段；实测 `groups(code,trade_date,seat_name)=1,944,444`、`multi_day_seats=332,609`、`total_days=5,155`；`C6_crossday_profile=[]`（其真义是「组超 5 行者 0 项」，非「profile 全 in_table」） | P1 |
| A-4 | 判据 3 行 | `异常清单 zero_multi_code_names / multi_code_groups 均为空（零项）` | 二字段不存在于任何证据；**实测同名多码非零 = 82 组**（非空）。真实状态应为「82 组已逐项登记」（与 attempt-6 口径一致），而非「零项」 | P1 |
| A-5 | 判据 5 行 | `source 取值 machine/gapfix 均在受控集` | 实测 `source` **全为 `post_close`**（2,561,462 行），无 machine/gapfix 取值；`vendor=eastmoney`、`source_tag=single_source_official`、`level_tag=advice` 各 2,561,462 | P2 |
| A-6 | 判据 7 行 | `source_machine=27749`、`confidence_manual_medium=0`、`manual_high=0` | alias 表**无 `source` 列**（10 列：seat_uid/alias_name/canonical_name/valid_from/valid_to/alias_type/evidence/confidence/note/level_tag）；实测分布仅 `identity/high` 一组 27,749 | P2 |
| A-7 | 判据 8 行 | `hm_match：high_matched=27749（hm_map 全匹配）、high_missing=0` | `verify.json` hm_match **无** high_matched/high_missing 字段；实测 hm_match = `{rows:151351, hm_map_rows:127}`。**判据实体**（27,749 行 high 均挂证据、merger/rename 0 行）另行实测成立（见判据 8 行） | P2 |
| A-8 | E4 / E5 行 | `buy 1,315 行 / sell 1,216 行 原始 JSONL` | 实测两原始件 `rows` 长度 **384 / 385**（gapfix 证据 `api_count.buy=384 / sell=385` 一致）。**1,315 / 1,216 属 `data/slde145/evidence/days.jsonl` 的 2015-05-15 行**（`api_rows=1276, db_rows=1216`），与 2026-01-05 无关 → **跨日期张冠李戴** | P1 |
| A-9 | 判据 2 行 | `raw 证据（2026-01-05 buy/sell 各 1,315/1,216 行）…` | 同 A-8，应为 384/385 | P1 |
| A-10 | 判据 1/2/3 等 | 表格**判据编号与派单 §五错位** | 交付表第 6 行写「幂等重跑」，但派单判据 6 是「多原因完整性」；第 7 行写「alias 内容合规」，派单判据 7 是「未归一占比」；第 8 行写「高置信证据链」，派单判据 8 是「别名表流程」。**派单判据 6、7 两条在交付表格中被整体漏项**，第 11 行「幂等重跑（判据 6 同）」自相矛盾 | P1 |
| A-11 | E7 行 | `C4 cross_code=0` | `verify.json` 无 `cross_code` 字段；实测跨码冲突 **1**（见 A-2） | P2 |
| A-12 | E1 / E3 行 | mtime/size/MD5 列均填 `rollback_drill.json` 的值（1,797,476,704 / 1,587 / `e33ed578…`），路径列却写「生产库 …（非文件产物）」 | 交付件第 57 行已自注此为「同指回滚演练归档」的机检口径捷径；但该 mtime/size/MD5 **不描述** E1/E3 本身，列语义与行内容不符 | P3 |

**A-2/A-4 是本次唯一触及判据 3 结论实质的项**，已独立查清并**不构成打回**：交付件所称「0 行跨码冲突 / 同名多码零项」与实测不符，但判据 3 的**判据原文**是「同名多码异常清单**为零或逐项登记**」——实测 82 组同名多码**已逐项登记**（attempt-6 交付同口径登记数一致），且**主约束**（同一 operate_dept_code 只对应一个 uid 序列）实测 `same_dept_multi_uid=0` 成立。故判据 3 **判定为「通过（引证须更正）」**。

### §2.2 回归溯源（供守门人判断返工范围）

- **A-8/A-9（1,315/1,216）是 attempt-10 引入的回归**：attempt-8 交付件 E4/E5 行原文为「2026-01-05 东财买入榜原始页 **384 行**（接口自报 count 与实际一致）」/「**385 行**」，与本次实测**一致**；attempt-10 改写为 1,315/1,216 后**变错**。原始件 MD5 `14eb4eea…`/`0c0b5750…` 两轮**未变**，即证据未变、是引用文字被改错。
- **A-2/A-3/A-4（不存在字段 + 1,200,464 / groups=1,510 …）在 attempt-8 未出现**：attempt-8 判据 3 行引的是 `suffix_uid_rows=0`、`unknown_code_null_other=0` 等**真实存在**的字段，且明写「同名多码 82 组、同码异名 7,530 组已登记交守门人（attempt-3 报告 §四）」——**与本次实测的 82 组口径一致**。attempt-10 把该行改写为「非伪码行 1,200,464 / non_pseudo_cross_code=0 / groups=1,510 / multi_day_seats=157 / total_days=5,110 / zero_multi_code_names 为空」，**这些字段在 verify.json 中一律不存在，且与生产库实测不符**。
  > 注：attempt-6 的「同码异名 7,530 组」与本次实测 **5,490 组**不一致（口径可能为「跨日同码异名」vs「全表同码异名」），attempt-10 改为「zero_multi_code_names 为空」把该登记项**抹掉**了。该项须在更正时明确口径并重新登记。

### §2.3 复核过程自身的口径澄清（防止误判为代码缺陷）

- `(code, trade_date, seat_uid)` 上的 419,781 组「重复」**非缺陷**：新表 PK 为 `(code, trade_date, reason, direction, rank)`，同股同日在不同 reason/direction/rank 下合法多行；按该 PK 复算无重复。
- `same_code_multi_uid=1`（A-2）**非判据违反**：按 SL-AR-041 §O-3「同码即同一 uid，不拆分」，**同一 seat_name 挂两个不同 operate_dept_code**（`S10021784`/`S10134905`）属**迁址/双写过渡期**，裁定要求两写法各建 alias 行（`alias_type=relocate` 或 `manual`+`medium`）——**该组是否已按裁定登记 alias 行，属登记完备性核查项，不影响 uid 唯一性主约束成立**。本会话实测 alias 表 27,749 行全为 `identity/high`，**未含** `relocate`/`manual` 类型；若该组要求单独 alias 行，则 alias 登记存在 1 组缺口，**建议守门人派单核实**（本会话不越权裁定）。

---

## 三、必核项 8 · 异常件处置与文档核验

### 3.1 异常件登记（派单 §二 已预告 + 本会话新发现）

| 件 | 位置 | 性质 | 本会话处置 |
|---|---|---|---|
| X-1 | `outbox/SL-DE-145.10/复核报告-SL-DE-145-龙虎榜席位历史回补执行-测试质量.md`（4,631 B / `26f07b85…` / 00:59） | **无票、无派单的「复核报告」**；其自称「测试质量独立复核 PASS」并称主文档「4,5xx B」 | **不予采信**（派单 §二已明定）。**已登记**：该件与本报告**并存**于 SL-DE-145.10 封票目录内，**未在 accepted_manifest 冻结清单内**（清单仅 2 件：交付 + patch），故不影响封票完整性；其文件名前缀 `复核报告-` 易被后续流程误采信，**建议守门人按 §2.3 归档规则处置**（本会话不代为删除/移动他人产出） |
| X-2 | 交付 §六 `QA 复核：.../复核-SL-DE-145-龙虎榜席位历史回补执行-测试质量.md` | **文件名与流程不符**：该路径文件不存在；且「复核」不是交付件的合法产出类别（R11 复核报告由**测试/质量**会话独立产出，交付件不得代指） | **登记为 P 项（不阻断）**，按派单 §三第 8 项处理 |
| X-3 | `scripts/slde145/` 6 脚本在仓库中为**未跟踪**状态（`git ls-files` 空、`git status` 显示 `??`） | 与 R7「未提交 = 未交付」相关；patch 已随封票交付，代码入库动作属 PM 结案范围 | **登记，不阻断本复核**（本单为复核单，不承担入库动作；提请守门人/PM 在结案评审处理） |

### 3.2 交付文档合规核验

| 项 | 结果 | 证据 |
|---|---|---|
| 首行前缀 `# 交付：SL-DE-145 …` | ✅ 合规 | `check_delivery` 机械检查通过 |
| 首屏产出会话声明 | ✅ 合规 | 交付第 3 行「本交付由数据工程会话按派单…独立执行并逐条自检」 |
| 三必答声明（数据口径/指标来源/未成交·未执行记录） | ✅ 三节齐备 | 交付 §一/§二/§三 |
| Evidence Matrix 七列 + E1–E9 | ✅ 合规 | 七列齐、值校验通过、E1–E9 行在位 |
| 占位符扫描 | ✅ 零命中 | `<<`/`>>`/`占位`/`TODO`/`TBD`/`XXX`/`待填` 全无 |
| git 锁定四字段 | ✅ 已填 | 交付 §八，提交号留空待 PM 结案填 |
| 判据条数 | ⚠️ 见 A-10 | 交付按 11 条列，但**编号与派单 §五错位**，判据 6、7 漏项 |

---

## 四、必核项 9 · 红线 R1–R12 + R11.1 + C1–C8

| 红线 | 结论 | 依据 |
|---|---|---|
| R1 数据不得造数 | **PASS** | 新表 2,561,462 行逐行可追至东财接口原始页（raw 证据留证）；伪码行**保留不删**（uid 置 NULL）；未归一占比 0；无填充/插值痕迹；`level_tag='advice'` 全表标注 |
| R2 滑点显式建模 | **N/A** | 本单不涉成交/滑点 |
| R3 策略线不得跳步/复用 OOS | **PASS** | 本单为数据回补执行，无策略迭代、无 OOS 使用；未消耗 R3 |
| R4 指标不得双管线 | **PASS** | 本单不涉指标计算（仅席位事实表回补）；无第二套实现 |
| R5 口径对齐校验先行 | **PASS** | 口径由 SL-AR-041 已结案裁定 + SL-QA-147 复核清单给定，交付 §一逐字执行（含 CAVEAT-6 码 0 不剔除） |
| R6 预注册/试验次数 | **N/A** | 本单不涉因子开发 |
| R7 未提交=未交付；无实测证据不采信自述 | **PASS（有 P 级待更正）** | 交付件 7 份 evidence + patch 均实测可复算、指纹全对；但**引证字段多处不存在/数字错误**（§2.1 A-1~A-12），须更正后方满足「结论有实测证据」。另 X-3：`scripts/slde145/` 未提交入库 |
| R8 计划字段开仓前写入 | **N/A** | 本单不涉成交 |
| R9 IS 分解不得排除未成交 | **N/A** | 本单不涉 IS 分解 |
| R10 模拟盘数据生产层 | **N/A** | 本单不涉模拟盘 |
| R11 角色不得越权代写复核报告 | **PASS** | 本报告由测试/质量会话独立产出；PM/守门人/开发均未代写（X-1 匿名件已按 §二不予采信）。**时序机械校验**：本报告创建时间（2026-12-29 01:5x）**晚于**复核单 `派单-SL-QA-148-…md`（2026-12-29，策略线时序链成立）✅ |
| R11.1 批量更新索引须逐行确认 | **PASS** | 本会话**未**修改任务闭环索引/台账（复核单不越权）；索引行 #5065 状态由守门人维护 |
| R12 策略线任务编号严禁 DS 前缀 | **PASS** | 本单号 SL-QA-148 / 被复核 SL-DE-145，均为 SL 前缀 |
| C1 技术栈固定 | **PASS** | SQLite 存储 + Python；无 Redis/MySQL 引入 |
| C2 存储口径统一 | **PASS** | 单一 SQLite 主库（只读 URI）+ 本地文件证据；无混用 |
| C3 指标层独立成模块 | **N/A** | 本单不涉指标层 |
| C4 可见性分层 | **N/A** | 本单不涉前台/后台可见性 |
| C5 状态字段须在 S5 阶段定进数据字典 | **PASS** | 新表 19 列（实测）+ 6 索引（实测 `idx_lhb_seat_hist_asof`/`_code_date`/`_name`/`_type_date` 等）均由脚本 DDL 显式声明，非事后补 |
| C6 策略演进上限 | **N/A** | 本单不涉策略迭代 |
| C7 | **N/A** | 详见 `纲领/04-红线与约束.md` §二；本单不涉 |
| C8 | **N/A** | 同上；本单不涉 |

**复权第三口径核查**（派单 §三第 9 项明令「不涉也须写明」）：新表 `stock_lhb_seat_history` 19 列实测清单**不含** `adj_factor` / `level_tag` 之外的任何复权字段，`level_tag` 全表 = `advice`（非复权口径标记）；现役表 `stock_lhb_seat` 等三表**未被改写**（指纹全对）。**结论：本单不涉复权，R11 复权口径红线第三套未引入 = N/A（不涉），确认无引入。**

---

## 五、Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size |MD5|
|---|---|---|---|---|---|---|
| E1 | `git archive HEAD` 空树解包 → `git apply --check` → `git apply` | apply --check rc=0；apply rc=0；重建 `scripts/slde145/` 6 脚本，MD5 与派单表逐个一致 | `虚拟团队/流转/_evidence/SL-QA-148/slqa148_patch_replay.sh` | 1798480583 | 618 |11bd09488604b7ec47844d3798c539b4|
| E2 | `md5sum`/`stat` 逐件复算（交付/patch/粗评/7 evidence，共 10 件） | 10 件 size+MD5 **全对**（详见 §一 必核项 1 表） | `虚拟团队/流转/_queue/outbox/SL-DE-145.10/交付-SL-DE-145-龙虎榜席位历史回补执行-数据工程.md` | 1798477151 | 13830 |130194ac45d0bcde229b09e95f227a5d|
| E3 | `check_delivery(SL-DE-145, de, attempt=10, stage=dev, require_receipt=True)` | **9/9 全通过**；accepted_manifest 冻结 2 件（交付+patch） | `虚拟团队/流转/_queue/outbox/SL-DE-145.10/.accepted_manifest.json` | 1798478486 | 332 |6010d6bb8a951f6022bca1ded73924c9|
| E4 | `.venv/bin/python -I` 只读探针（`mode=ro&immutable=1`）— 新表/alias/三表 | 行数 2,561,462 / 5,155 日 / 2005-01-19~2026-12-25；伪码 NULL 8,484；alias 27,749 全 `note='SL-DE-145 machine identity'`；现役三表 9,418/27,749/259,432 | `虚拟团队/流转/_evidence/SL-QA-148/slqa148_prod_readonly.py` | 1798480583 | 2232 |ead9e485c91524f3941e4fdd17431e22|
| E5 | `table_fp()` 同口径独立复算三表指纹 | `f7e9cd0d…` / `28230999…` / `b2961bb1…` — **与 baseline_live_tables.json 全对** | `虚拟团队/流转/_evidence/SL-QA-148/slqa148_baseline_recompute.py` | 1798480583 | 1432 |76506ffab5f96d7659075470f403ea8b|
| E6 | `sld145_rollback_drill.py --alias-batch-note 'SL-DE-145%' --expect-alias-rows 27749`（/tmp 快照） | status=通过；deleted 27,749→after 0；dropped=true；quick_check=ok；live_tables_unchanged=true；快照目录已自动清理 | `虚拟团队/流转/_evidence/SL-QA-148/rollback_drill_qa.json` | 1798480583 | 1587 |0b1ded857b99c0335a2e0c5f01c78560|
| E7 | 11 条判据独立复算（只读 SQL）+ 判据 6/7 补测 | 判据 4/5/7/8/9/11 全部实测通过；判据 6 补测 3 日 max_per_group=5；判据 3 主约束 `same_dept_multi_uid=0`、同名多码 **82 组**（≠交付件「零项」）；未归一占比 **0** | `虚拟团队/流转/_evidence/SL-QA-148/slqa148_criteria_probe.py` | 1798480583 | 3361 |ab32cb43d6c639c9b15c010149889937|
| E8 | `sld145_idempotent.py --year 2024` | rows 186,537→186,537；canonical_md5 前后同 `1bba9231f197c7228d786be8c69b2548`；fingerprint_unchanged=true | `虚拟团队/流转/_evidence/SL-QA-148/idempotent_qa.json` | 1798480583 | 623 |ca000fa20904fd9804fcd19c5d6db7af|
| E9 | `verify.json` / `evidence/*.json` 逐字段反查（字段是否存在 + 数值是否复现） | **A-1~A-12 共 12 项引证不实**（verify.json 不存在字段 8 项、数字错误 2 项、判据编号错位 1 项、E 行语义不符 1 项） | `虚拟团队/流转/_evidence/SL-QA-148/slqa148_c3_replicate.py` | 1798480583 | 1882 |3b60a57f5b54a89c7423c598110c59b0|

---

## 六、复核结论

> **判定：PASS_WITH_CAVEAT**（R11 独立复核）

**一、实体层面全部成立，可支撑结案**：

- 11 条验收判据**逐条实测通过**（含交付件漏列的判据 6 多原因完整性、判据 7 未归一占比，本会话独立补测后成立）。
- 核心数据事实全部复现：新表 2,561,462 行 / 5,155 日 / 22 年全覆盖；伪码 8,484 行 uid 全 NULL；码 0 行 278,155 全部 `S0`+`institution`；alias 27,749 行全部 `identity`+`high`+证据非空；as_of 全表 > trade_date 且抽样 500 行次一交易日核对零错。
- 现役三表指纹**三表全对**，零写现役表成立。
- 回滚演练、幂等重跑**两个关键可回滚/幂等断言均由本会话独立复跑复现**（不采信交付方自述）。
- patch 空树可干净应用，6 脚本 MD5 **逐个一致**；`check_delivery` **9/9**。

**二、须在结案前更正的 P 级缺陷（不阻断结案，但不得原样结案）**：

1. **判据 3 行引证不实**（A-1~A-4）：引用的 `non_pseudo_cross_code` / `same_code_multi_uid` / `groups` / `multi_day_seats` / `total_days` / `zero_multi_code_names` 在 `verify.json` 中**均不存在**；「非伪码行 1,200,464」实测为 **2,552,978**；「同名多码零项」实测为 **82 组**（已逐项登记，**判据 3 仍成立**，但引证与表述须按 §2.2 更正）。
2. **判据 2 / E4 / E5 行数字错**（A-8/A-9）：2026-01-05 原始页实为 **384 / 385 行**，非 1,315 / 1,216（后者属 2015-05-15）。**这是 attempt-10 相对 attempt-8 的回归**——attempt-8 引的 384/385 是对的，原始件 MD5 两轮未变。
3. **判据编号错位**（A-10）：交付表格第 6/7/8 行与派单 §五**不对应**，派单判据 6、7 两条**整体漏项**，第 11 行「幂等重跑（判据 6 同）」自相矛盾。
4. **判据 5/7/8 引证字段不存在或无此列**（A-5/A-6/A-7/A-11）：`source` 实为 `post_close` 非 machine/gapfix；alias 表**无 `source` 列**；`hm_match` 实为 `{rows:151351, hm_map_rows:127}`。
5. **X-3**：6 脚本在仓库中未提交入库（R7「未提交=未交付」），属 PM 结案范围。
6. **X-1**：封票目录内存在无票无派单的 `复核报告-SL-DE-145-*.md`（4,631 B / `26f07b85…`），本报告**不予采信**，建议按归档规则处置，避免后续流程误采信。

**三、需守门人/PM 核实的两点（不属本单判据结论，但影响登记完备性）**：

- **alias 登记完备性**：`same_code_multi_uid=1`（sh.600370 / 2006-08-07 / 华泰证券江阴虹桥北路，同名两码 `S10021784`/`S10134905`）按 SL-AR-041 §O-3 属迁址双写，裁定要求**各建 alias 行（relocate 或 manual+medium）**；实测 alias 表 27,749 行**全为 `identity/high`，无 relocate/manual**。若该组确需单独 alias 行，则 alias 登记存在 1 组缺口，**建议派单核实**（本会话不越权裁定）。
- **同码异名组口径**：attempt-6 登记「7,530 组」，本会话实测「5,490 组」；attempt-10 将该项抹为「零项」。更正时须明确口径并重新登记。

**四、本复核的边界声明**：纯只读审计，生产库零写、零改历史行、零重抓外部源、零回测/OOS；未修改任何他人产出、未改索引/台账、未提交任何代码；所有结论均为本会话当场实测，可复算。

---

> **R11 声明**：本报告为测试/质量会话独立产出，未受守门人粗评结论影响，未采信被复核方自述与任何非本会话来源的结论性表述（X-1 匿名件已明确不予采信）。所有「通过」结论均附可复算命令与产物路径。
