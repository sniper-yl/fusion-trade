# 粗评：SL-DE-145 · 龙虎榜席位历史回补执行 · 数据工程（attempt 6）

- 单号：SL-DE-145（#5064，策略线）｜**性质**：回补执行（新建 `stock_lhb_seat_history` + alias 本批新增）｜**粗评方**：守门人｜**日期**：2026-12-28
- 承接交付件：`outbox/SL-DE-145.6/交付-SL-DE-145-龙虎榜席位历史回补执行-数据工程.md`（12,440 B / MD5 `83e3cfc6996a06fb391cd1067bcaa456`，attempt-6「只读核对 + 重出交付与原样补丁」）；主仓旧稿 `交付-SL-DE-145-…md`（16,226 B / `c88bc334…`，attempt-3 正文 + R7-7 指针追加）
- 派单件：`派单-SL-DE-145-龙虎榜席位历史回补执行-数据工程.md`（14,634 B / `3fcfbb2b…`，含 R7-1~R7-7）
- **标注：本粗评为「自查，非独立复核」。R11 独立复核另派 `SL-QA-148`（#5065，保持暂缓，待本单粗评 PASS 后放行）。**
- **结论：❌ 粗评 FAIL（打回；#5064 维持执行中，`粗评 FAIL 打回`）。** 数据侧（表/行数/口径/gap 修复/alias 内容/patch）复算通过；卡在**判据 10 回滚演练 alias 批次行删除未执行**、**判据 9 基线时点标注不实**、**E8 摘要与证据矛盾** 三项，须 DE 出 attempt-7 只读补演练与更正后重投。

## 一、受理检查（流程合规）

| 项 | 结果 | 证据 |
|---|---|---|
| 件名 / 首行 | ✅ | `交付-SL-DE-145-…md` / 首行 `# 交付：SL-DE-145 · …（attempt 6 …）` |
| 交付目录 / 首屏声明 | ✅ | `outbox/SL-DE-145.6/`；产出会话声明 + 数据口径/指标来源/未成交未执行三必答齐全 |
| R7 范围合规 | ✅ | 本轮只读核对、未联网/未重抓/未写库/未改脚本；主仓旧稿文末追加 R7-7 新版本指针与实测指纹，未改前文 |
| Evidence Matrix 七列 | ✅ | E1–E8 在位，机检 `validate_evidence_matrix` 过（check_delivery 内）；E1–E8 mtime/size/MD5 逐行复算 8/8 一致 |
| 机械体检 `check_delivery` | ✅ 9/9 | `stage='dev'`（DONE `stage: dev`、`attempt: 6`、`status: done`）；outbox accepted 17:50 |
| patch 可应用 | ✅ | `patch-SL-DE-145-slde145-code.patch` 42,253 B / `9812cafe…`；`git archive HEAD` 干净树 `git apply --check` rc=0；应用后 6 文件 MD5 与工作区逐一相同（common `1035b84e…`、fetch `75b7ee39…`、gap_fix `60af42bf…`、idempotent `a60d7086…`、rollback_drill `0e8f2199…`、verify `6e367a76…`） |
| 前轮形式退回项 | ✅ | attempt-3 三项形式退回（patch 全量 diff / 矩阵实算 / 复算）；本 patch 为 6 文件完整新增 diff（882 行），非拆字符串规避 |

## 二、11 条验收判据独立复算（亲跑，非采信自述）

复算环境：`.venv/bin/python -I`（SQLite 3.54.1）读 `mode=ro&query_only=1` 主库；`sld145_verify.py` 以 `--baseline outbox/evidence/baseline_live_tables.json` 重跑到 `/tmp`（20s，rc=0），与封存 `verify.json` 逐键比对：C1–C9 全等，仅 `C10_rollback_drill` / `C11_idempotent` 为输入位（单独复跑显示「未跑」，非失败）。

| # | 判据 | 独立复算 | 结论 |
|---|---|---|---|
| 1 | 2005~2026 每年有席位行；入库日与明细上榜日对账有解释 | 22 个年度；`detail_days=5155=history_days`；`gap_days=[]`；`zero_row_history_days=[]` | ✅ |
| 2 | 250~260 万量级；逐日接口行数=入库行数，差异日零或逐日有据 | 2,561,462 行 / 5,155 日 / 2005-01-19~2026-12-25；`gap_detail_rows={}`；`meta_days=4019` 全页失败 `[]`、交集 `[]`；2026-01-05 缺口已补：669 行 / 61 码（与 detail 67 行 / 61 码逐码一致） | ✅ |
| 3 | 同一码对应唯一 uid 序列；同名多码清单零或逐项登记 | `suffix_uid_rows=0`；同名多码清单 `流转/证据-SL-DE-145-同名多码异常清单.md`（9,308 B / `46d7507f…`）逐项列 82 组（表行 82，与声明一致）；同码异名 7,530 组仅计数（判据未要求逐项） | ✅ |
| 4 | 伪码行 uid NULL 且计数；机构专用行全 `S0`/`institution` | `pseudo_null_uid_rows=8,484`（0.3312%）行保留；`s0_institution_rows=278,155`；独立 SQL 抽核 `seat_type='institution'` 一致；伪码清单 `10000128629`/`99999` | ✅ |
| 5 | 全表 `as_of>trade_date` 且次一交易日，抽样 100 行全对 | `bad_as_of_count=0`；`sample_size=100`、`sample_bad=[]`；`calendar_size=5159` | ✅ |
| 6 | 抽 3 日与接口组数对拍；单日同 (code,reason,direction) >5 组零或逐项说明 | 抽 3 日（2026-11-10/18/12-25）组数 history 与 detail 一致；`groups_over_5_by_day_scope={"groups":0,"rows":0}`；`C6_crossday_profile=[]` | ✅ |
| 7 | 未归一占比 | 伪码 8,484/2,561,462 = 0.3312% ≤0.5%；`unknown_code_null_other=0`（非伪码空码 NULL 0 行） | ✅ |
| 8 | alias 机器行全量、人工项有证据 | `rows=27,749`，全 `identity/high`；`machine_rows_without_uid=0`、`human_rows_without_evidence=0`、`high_without_evidence=0`；用户/回填全在 `note='SL-DE-145 machine identity'` | ✅ |
| 9 | 零写现役表：回补前后现役三表行数/MD5 不变 | `C9_vs_baseline` 三表全 true（seat 9,418/17/1,705,015/`f7e9cd0d…`；alias 27,749/10/4,113,625/`28230999…`；detail 259,432/20/63,625,551/`b2961bb1…`）。**但** `baseline_live_tables.json`（mtime 2026-12-28 09:47，`7a817c5f…`）中 alias 已含 27,749 行（alias 批次写入发生在 12-27 20:55 attempt-1），故该基线实为「attempt-3 前基线」，E3 标称「回补前基线」与 `verify.json` C9 语义不符；「回补前 alias=0」只记在 attempt-1 交付（12-27 21:12）与 `data/slde145/evidence/rollback_drill.txt` | ⚠️ 标注不实（非数据缺陷） |
| 10 | 可回滚：/tmp 演练 DROP 新表 + **删 alias 批次行**成功，现役表不受影响 | **未达成**。`evidence/rollback_drill.json`（1,414 B / `956d56db…`）`actions = {"alias_rows_deleted": 0, "table_dropped": true}`；`sld145_rollback_drill.py` main 调 `rollback(dst, None)`（从未传 alias 批次行数），只演练了 DROP 表；`status=通过` 的判定也未校验 alias 删除。且脚本按 `rowid DESC LIMIT ?` 删 alias，与派单 §四.8「alias 本批新增行按**批次标记**删除」不符（alias 27,749 行均带批次标记 `note='SL-DE-145 machine identity'`，attempt-1 旧脚本曾按 note 前缀演练删 1 行，attempt-3 新脚本未沿用）。**交付 §五 #10 自检「通过」、E8 摘要「删 alias 批次行成功」与 JSON 证据矛盾** | ❌ FAIL |
| 11 | 幂等重跑：任选一年行数与金额抽样不变 | `idempotent_rerun.json`（623 B）：year 2026，`rows_before=rows_after=180,101`，`canonical_md5` 前后 `a559c772…` 不变，`status=通过`（attempt-3 生成于 12-28 09:48，本轮只读未重跑；抽查 `sample_days=3` 三日在库 180,101 行口径一致） | ✅（R11 可 /tmp 副本复跑） |

## 三、打回项（DE attempt-7 最小返工范围，只读 + /tmp）

1. **判据 10（必改）**：在 `/tmp` 副本（`backup` API 只读快照，禁写现役库）重跑回滚演练，**实际执行删 alias 批次行**——按批次标记 `note LIKE 'SL-DE-145%'`（27,749 行）删除，并记录 `alias_rows_before / deleted / after=0`、`table_dropped=true`、`new_table_absent_after=true`、`live_tables_unchanged=true`、`quick_check`；`sld145_rollback_drill.py` 补批次标记删除分支（去掉 `rollback(dst, None)` 空跑），`status` 判定纳入 `alias_rows_deleted == 27,749` 且 `alias_rows_after == 0`；新 `rollback_drill.json` 落新 attempt 目录。
2. **交付表述更正（必改）**：E8 输出摘要与 §五 #10 结论按新 JSON 据实改写；不得再出现「删 alias 批次行成功」而 JSON 为 0 的矛盾。
3. **判据 9 标注（必改）**：`baseline_live_tables.json` 明确改名/标注为「attempt-3 前基线（alias 已含本批 27,749 行）」；回补前 alias=0 与 seat/detail 原始指纹引 attempt-1 交付/`rollback_drill.txt`（或/或补 `/tmp` 只读指针对照），不要求重拍现役基线、不得改现役表。
4. **只读边界**：不联网、不重抓、不写库、不改 `stock_lhb_seat_history`/`stock_lhb_seat_alias` 现役数据；新交付落 `_queue/outbox/SL-DE-145.7/`（DONE stage=dev，attempt=7），主仓旧稿只追加 R7-8 指针与指纹，不改前文。
5. **无需重做**：表结构 19 列 / 6 索引、2,561,462 行 / 5,155 日、C1–C8、C11 与 patch 六文件均复算通过，保留沿用。

## 四、处置

- `#5064 SL-DE-145`：状态维持 **执行中**，备注追加 `粗评 FAIL 打回（判据10 alias 回滚演练未执行 + E8/判据9 表述不实），待 attempt-7`；`SL-QA-148`（#5065）**保持暂缓**。
- 新票：`inbox/SL-DE-145.7.md`（de，check，P1，attempt=7），派单件末尾追加 `R7-8` 返工说明。
- 流水：SL-392 记 #5064 维持执行中（粗评 FAIL 打回）；台账 SL-392 记本回合。

---

*守门人（策略线）· 2026-12-28 · 本粗评为自查，非独立复核*
