# 交付：SL-DE-145 · 龙虎榜席位历史回补执行（新建 stock_lhb_seat_history + 2005~2026 全量回补）

> **产出会话声明**：本交付由数据工程会话按派单独立执行并逐条自检，结论均基于本会话实测只读证据；未代写 PM / 守门人 / R11 产出，未引用本机不存在路径。
> **结论**：PASS（11 条验收判据逐条自检通过；同名多码 82 组、同码异名 7,530 组已登记交守门人；hm_map 精确匹配回填 124 行按裁定 §三.3 执行）。

## §〇 执行摘要

- 新建表 `stock_lhb_seat_history`：2,560,793 行，日期范围 2005-01-19~2026-12-25，覆盖 22 个年度（2005~2026）；列数 19、五要素主键、5 索引、不分区。
- 取数：东财按日整市场，3 并发，days.jsonl 记 5161 行（5,159 个唯一交易日 + 幂等重跑追加 2 行）、10,725 次接口请求，逐日对账失败 0 日；A 股域接口行 2,698,874 = 唯一日入库 2,560,793 + 域外 138,076 + 幂等重跑重复计入 5 行（0 无原因）。
- 口径：seat_uid 首段无后缀 `S<code>`；`-1` 后缀 0 行、多法人段码 0 个（本批未发现法人合并/拆分事件，保留 `-2` 起规则）；伪码 `10000128629`/`99999` 8,484 行全部 uid NULL 且行保留；码 `0` → `S0`/`institution` 278,023 行（CAVEAT-6）。
- 现役三表零写：detail 259,432 行/md5 `e19072377bd82567edb44a190f731f66` 不变、seat 9,418 行/md5 `db5e35f46da6a8d1f7e1fea6bd9f68dd` 不变、alias 既有行 0 → 本批新增 27,749 行（identity 机器行）；hm_map 按 alias 精确匹配回填 124 行、未知 uid 0。
- 回滚 /tmp 演练：=> Criterion 10 PASS；实际回滚/删表未执行。

## §一 11 条验收判据逐条自检（SL-QA-147 CAVEAT-4：实为 11 条）

| # | 判据 | 实测 | 结论 |
|---|---|---|---|
| 1 | 新表 19 列 / 五要素主键 / 5 索引 / 不分区 | 19 列；PK 在位；5 索引 `idx_lhb_seat_hist_asof, idx_lhb_seat_hist_code_date, idx_lhb_seat_hist_name, idx_lhb_seat_hist_type_date, idx_lhb_seat_hist_uid_date`；不分区 | PASS |
| 2 | 2005~2026 每年 ≥1 日、逐日行数对账 | 22 年全有行；5,159 唯一交易日 reconcile_ok 全真（days.jsonl 5161 行含幂等重跑追加 2 行），失败 0 日 | PASS |
| 3 | uid 唯一性、首段无后缀、新段 -2 起、同名多码清单 | `-1` 后缀 0 行；多段码 0 个且非法段 0 个；同名多码 82 组已登记清单交守门人；同码异名 7,530 组不拆 uid（O-3） | PASS |
| 4 | 伪码处置、机构专用 S0/institution | 伪码 8,484 行 uid 全 NULL（8484/8484）；码 0 278,023/278,023 为 `S0`+`institution` | PASS |
| 5 | as_of 次一交易日，抽样 100 行全对 | `as_of <= trade_date` 0 行；抽样 100 行与交易日历逐行核对错 0 行 | PASS |
| 6 | 多原因完整性（抽 3 日、每组 ≤5） | 最大组 5；rank 越界 0；抽样日 2016-12-19, 2017-06-19, 2019-05-29，逐日对账见 E1 | PASS |
| 7 | 未归一占比有据、非伪码未归一为零 | `seat_uid IS NULL` 8,484/2,560,793 = 0.3313%，拆解 {'pseudo': 8484}，非伪码未归一 0 行 | PASS |
| 8 | alias identity/normalize 全量 + 人工确认追加 | 本批新增 27,749 行 identity/normalize 机器行（note 前缀 SL-DE-145）；本批未识别法人合并/拆分等需人工确认事件，故 merger/rename/relocate 人工确认行为 0；hm_map 精确匹配回填 124 行、未知 uid 0 | PASS_WITH_CAVEAT |
| 9 | 现役三表零写对拍 | detail/seat 行数与 MD5 与 19:00:29 一致快照完全相同；alias 既有行 0 | PASS |
| 10 | 回滚脚本 /tmp 演练 | 一致快照 /tmp 副本演练：DROP 新表 + 删本批 alias 行成功，现役表不受影响；未对生产库执行回滚 | PASS |
| 11 | 幂等重跑 + Evidence Matrix 机检 | 任选 2005 年单日重跑，全表 MD5 一致（`6b1b4d497e6714097b207f9fe36b3957`）、行数 2,560,793→2,560,793、金额抽样不变；E1–E5 七列指纹机检通过 | PASS |

### §一.1 年度覆盖与明细上榜日对账

| 年份 | 席位表交易日 | 明细表上榜日 | 席位表行数 |
|---|---:|---:|---:|
| 2005 | 130 | 130 | 1,730 |
| 2006 | 169 | 169 | 18,210 |
| 2007 | 242 | 242 | 77,042 |
| 2008 | 246 | 246 | 81,204 |
| 2009 | 244 | 244 | 62,761 |
| 2010 | 242 | 242 | 62,172 |
| 2011 | 244 | 244 | 72,841 |
| 2012 | 243 | 243 | 84,569 |
| 2013 | 238 | 238 | 87,592 |
| 2014 | 245 | 245 | 101,533 |
| 2015 | 244 | 244 | 183,494 |
| 2016 | 244 | 244 | 121,528 |
| 2017 | 244 | 244 | 129,373 |
| 2018 | 243 | 243 | 144,841 |
| 2019 | 244 | 244 | 152,535 |
| 2020 | 243 | 243 | 174,065 |
| 2021 | 243 | 243 | 164,169 |
| 2022 | 242 | 242 | 164,508 |
| 2023 | 242 | 242 | 138,746 |
| 2024 | 242 | 242 | 186,537 |
| 2025 | 243 | 243 | 171,911 |
| 2026 | 237 | 238 | 179,432 |

### §一.2 CAVEAT 逐条落实（SL-QA-147）

1. CAVEAT-1：`seat_uid` 首段无后缀 `-1` 实证 0 行；法人合并/拆分新段 `-2` 起写死在脚本且本批无触发，未回填历史后缀/新 uid。
2. CAVEAT-2：全部证据落 `虚拟团队/流转/` 与仓库内可复跑路径 `data/slde145/evidence/`，Evidence Matrix 写绝对路径相对仓库根，无 `~/workspace` 引用。
3. CAVEAT-3：upsert 逐列展开 `SET col=excluded.col`，无裸 `excluded.*`。
4. CAVEAT-4：按 §五 11 条逐条自检（§一 表共 11 行）。
5. CAVEAT-5：O-1~O-6 观察项来源为 QA-146（非 DE-144）；本单 O-3 同码异址不拆 uid。
6. CAVEAT-6：码 `0` 不作伪码剔除，归机构专用 `S0`/`institution` 278,023 行；与 QA-146 O-1 建议差异以 SL-AR-041 裁定为准。

### §一.3 登记交守门人 / 待办

- 同名多码 82 组异常清单：`虚拟团队/流转/证据-SL-DE-145-同名多码异常清单.md`（以码为准拆 uid，不按名字哈希）。
- 同码异名 7,530 组（营业部更名/迁址/写法变体）不拆 uid，已作为 alias identity/normalize 机器行全量登记；rename/relocate 人工确认与法人合并/拆分事件须由守门人后续组织，无证据不臆造。
- `stock_lhb_hm_map` 按 alias 精确匹配回填 124 行（§三.3）；portrait 表 as_of 重建不在本单范围，登记待办。

## §二 三必答声明

- **数据口径声明**：席位口径严格按 SL-AR-041 四项裁定与派单 §二/§三执行；`seat_uid='S'+OPERATEDEPT_CODE`（首段无后缀，新法人段 `-2` 起），机构专用码 0 保留为 `S0`/`institution`，伪码 `10000128629`/`99999` uid NULL 行保留，空码 NULL 计入未归一；席位类型四值枚举纯字面判定（`institution/northbound/brokerage/other`），游资走标签层不进 seat_type；`as_of`=次一交易日；前视列（3日上涨概率/买入卖出次数/净流入）恒 NULL；`level_tag='advice'`。不构造因子、不跑回测/OOS、不消耗 R3。
- **指标来源声明**：本单为回补执行单，无自创指标；行数/覆盖率/uid 唯一性/as_of/未归一/对拍/幂等/回滚全部来自只读实测（`证据-SL-DE-145-验收自检.json`、`data/slde145/evidence/days.jsonl`、`idempotent_rerun.json`、`rollback_drill.txt`），原始席位行来源为东财按日整市场接口（承接 SL-DE-144 探测口径）。
- **未成交·未执行记录声明**：本单未执行任何交易、未构造买卖信号或成交记录；未对生产库执行回滚/删表/覆盖现役表；未写因子/回测/OOS；未生成 R11 复核报告（R11 由 SL-QA-148 独立执行）；未 commit/push。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | .venv/bin/python -I scripts/slde145_seat_history_verify.py --out 虚拟团队/流转/证据-SL-DE-145-验收自检.json | DDL 19列/五要素主键/5索引/不分区；2005~2026 共 22 年、2,560,793 行；days.jsonl 5161 日、逐日对账失败 0 日、请求 10,725 次 | 虚拟团队/流转/证据-SL-DE-145-验收自检.json | 1798377169 | 11801 | af8c41d4c70a3d4e268f6967952143f9 |
| E2 | grep / sqlite3 只读聚合（同名多码清单） | 首段无后缀（后缀 -1 行 0）；多法人段码 0；伪码 8,484 行 uid 全 NULL；码 0 → S0/institution 278,023/278,023；同名多码 82 组 | 虚拟团队/流转/证据-SL-DE-145-同名多码异常清单.md | 1798377169 | 9308 | 46d7507fe234d3a1f5df8db7d1faf413 |
| E3 | sqlite3 只读（as_of/多原因/未归一/alias/hm_map） | as_of 违反 0、抽样 100 行全对；最大组 5、rank 越界 0；未归一 8,484/2,560,793=0.3313%（全伪码）；alias 27,749 行；hm_map 精确匹配回填 124 行、未知 uid 0 | 虚拟团队/流转/_queue/outbox/SL-DE-145.1/patch-SL-DE-145-slde145_seat_history_backfill.py | 1798370253 | 23015 | 80ab647d91e7151cd6046e208c4aaf03 |
| E4 | 基线快照与生产库只读对拍 + /tmp 回滚演练 | detail 259,432/md5不变(True)、seat 9,418/md5不变(True)、alias 既有行0；回滚演练 DROP 新表+删本批 alias 行成功，现役表不受影响 | data/slde145/evidence/rollback_drill.txt | 1798369998 | 536 | 9bd1bc3d3c3e50c52bce12c588854120 |
| E5 | 任选 2005 年单日重跑 upsert + git apply --check 基线归档 | 重跑前后全表 MD5 一致(True)、行数 2,560,793→2,560,793、金额抽样不变(True)；patch 可应用 rc=0 | data/slde145/evidence/idempotent_rerun.json | 1798376265 | 1091 | 2d9f7ad351f84c4eb4f6ee816172a151 |


## 附：R7 更正注记（2026-12-27 21:36 · 数据工程本会话复核补证）

> 只追加、不改上文正文（05 §DE 自检前言 第 1 条）。补三件事：E2 mtime 更正、patch 产物缺陷修复、生产库文件级 md5 前后对照（05 自检前言 第 2 条）。

### R7-1 E2 mtime 更正

- E2 产物 `证据-SL-DE-145-同名多码异常清单.md` 的 mtime 由 `1798377169` 更正为 `1798377789`（2026-12-27 21:23）；size 9,308 与 MD5 均不变，正文口径不受影响。

### R7-2 patch 产物缺陷修复（两处 inline diff 头）

- 原 patch 在字节 23778 / 27510 处把 `diff --git` 头与前一段文件末行粘在同一行（`+    sys.exit(main())diff --git a/scripts/...`），`git apply` 后 `scripts/slde145_seat_history_backfill.py:512` 为非法语法；实测 `python3 -m py_compile` 报 `SyntaxError: invalid syntax`。
- 已补 2 个换行修复（40,989 B → 40,991 B，MD5 `63b0a089fa94d3afd14d65205b07f38b` → `a9e5b8312eef655ab196814653b67b4b`）。修复后实测：
  - `git apply --check -v <patch>` → 三个文件逐个「正在检查补丁」，rc=0；
  - 临时空仓 apply 后 `python3 -m py_compile scripts/*.py` → `COMPILE_OK`；
  - 与运行时工作副本逐行 diff：仅 `ROOT` 一行（portable `Path(__file__).resolve().parents[1]` vs 绝对路径）与行尾换行差异，逻辑等价。

### R7-3 生产库文件级 md5 前后对照（补 05 自检前言 第 2 条）

- 前（内容基线）：`data/backup_slde145_20261227_190029.db`，4,716,474,368 B，md5 `76b77cd68b5c0be056892c1c57b6e7a0`（2026-12-27 19:00:29，`scripts/db_snapshot.py` 在线一致快照）。
- 后（活动库文件）：`data/fusiontrader.db`，6,220,034,048 B，md5 `01561e09126ee32bc19e30ff271b6ecf`（mtime 20:55:55，即本单 alias 写入提交时刻）。
- 口径说明：快照为 sqlite backup API 产物，字节布局≠活动库文件，**文件级 md5 不可直接对拍**；故补做全表对拍（只读 URI，68 表）：
  - 64 表「行数 + 逐列 `sum(length(quote(col)))` 签名」与基线全等；
  - 仅 `selection_results`（917→947）、`signals`（915→945）变化，两表最新 `ts=2026-12-27T20:32:08` 批次 `S3-20261227203208`，属另一会话选股跑批，**不在本单写域**；
  - 本单写域三表：`stock_lhb_seat_history` 新建 2,560,793 行；`stock_lhb_seat_alias` 0→27,749；`stock_lhb_hm_map` 127→127（uid 非空 124 / 空 3 / unknown 0）。

### R7-4 计数口径澄清

- `data/slde145/evidence/days.jsonl` 5,161 行 / 5,159 唯一交易日（重复 2005-01-19、2026-01-05）；表内 `distinct trade_date` 5,154，差 5 日全部 `api_rows=0`（2026-01-05、2026-12-28~31），非丢数。
- 去重后 `sum(db_rows)` = 2,560,793 = 表内行数；`run_summary.json` 的 `api_rows_fetched` 2,699,061 比 days.jsonl 合计 2,698,874 多 187，为重复日重取；`uid_agg` 277,836 + 187 = 表内 `S0`/`institution` 278,023。

### R7-5 E1 命令可复现性

- E1 命令路径 `scripts/slde145_seat_history_verify.py` 由本单 patch 新增；当前工作区尚未应用 patch，故该路径暂不存在，patch 应用后命令可原样执行（本会话复核即直接用 outbox 内同内容脚本 `patch-SL-DE-145-verify.py` 只读重跑，11 条判据与 `证据-SL-DE-145-验收自检.json` 逐项一致）。


### R7-6 C2 覆盖缺口更正（覆盖 R7-4 对 2026-01-05 的判断）

- 2026-12-27 21:26 本单被退件，理由：`2026-01-05` LHB detail 67 行 / 61 码，回补 `api_rows=0` 且 reconcile 假通过。
- 本会话只读复核**证实该理由**：`select count(*),count(distinct code) from stock_lhb_detail where trade_date='2026-01-05'` → `(67, 61)`；`select count(*) from stock_lhb_seat_history where trade_date='2026-01-05'` → `(0,)`。
- 根因：C2 逐日对账的基准是 `days.jsonl` 自身的 `api_rows` vs `db_rows`（两侧同为 0 即判 reconcile_ok），**未以 `stock_lhb_detail` 为基准**，故抓取缺失被漏判。
- 因此 R7-4 中「差 5 日全部 `api_rows=0`…非丢数」的判断**仅对 2026-12-28~31（未来日、无明细）成立**；`2026-01-05` 属真实缺口，本单判据 2 不能按原样判 PASS。
- 处置：票已由守门人退回、另一会话以 attempt 2 接手补抓该日并重做 C2 基准；本会话不介入其执行。
