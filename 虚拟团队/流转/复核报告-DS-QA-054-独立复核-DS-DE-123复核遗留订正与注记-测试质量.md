# 复核报告 · DS-QA-054 · 独立复核 DS-DE-123（DS-QA-050/051/052 复核遗留订正与注记）

> **署名**：测试 / 质量 **真独立会话**（非子代理、非数据工程、非 PM 代写）
> **复核对象**：`交付-DS-DE-123-DSQA050051052遗留订正与注记-数据工程.md`（DE-147，交付 mtime 2026-11-21 23:27:12）
> **任务性质**：R11 独立复核（新派单）· 全程生产库/实时库 `mode=ro`、未二次写库
> **复核时点**：2026-11-21 23:5x · **取证**：`data/dsqa054/`（`qa_verify.py` / `qa_evidence.json`（56 结论字段）/ `qa_verify.py` 复跑留痕）

---

## 〇、总评：**PASS_WITH_CAVEAT**

**一句话**：写库订正（块 A）、CNINFO 权威实证、NaN 加固及 16/16 单测、字段拆分（块 C）、块 D 未预造均**独立复跑坐实**；块 A 涉及的生产库单行回退真实、diff 恰好 1 行、零越权成立，可予放行。但存在两处非阻断瑕疵需处置：①块 B 的 DE-118 §二.2 勘误注记内一处**备份库时点数字误植**（写成 DE-117 备份库的 ctime=20:44:02，DE-118 自身备份库实为 ctime=20:19:49 / mtime=11-20 14:17:57）；②块 A 审计 `blockA_audit.json` 的 `post` 段未记录 `table_sha256`（交付正文称 755b33e9→abe873da，但 audit 文件 post 仅 row_count，且 pre_sha 算法未落盘、无法逐位独立复算）。二者均不影响"订正已落库 + 仅 1 行 + 零越权 + CNINFO 回退路径成立"的核心结论，故不定 FAIL、不纯 PASS。

**三档逐项定级**：

| 关注点 | 定级 | 一句话结论 |
|---|---|---|
| C-1 目标行回退 + 六步留痕 | ✅ **PASS**（附 sha 缺口注记） | 生产库目标行已回退且与 backup 逐字段一致，全表 diff 恰好 1 行 2 列、行数恒 241314 |
| C-2 CNINFO「真实无披露」 | ✅ **PASS** | 独立复跑函数返回 3 条与交付逐字一致，原始 537 条公告无任何 Q3 财报正文，回退不填值成立 |
| C-3 NaN 守卫 + 16/16 单测 | ✅ **PASS** | L266 守卫逐字在位、V2 回归 + V3 正常路径均在、16/16 全过 |
| C-4 四处 R7 注记 | ⚠️ **PASS_WITH_CAVEAT** | 四处落位/四要素/原文保留/核心事实成立，但 DE-118 §二.2 一处备份库时点数字误植需再更正 |
| C-5 字段拆分 | ✅ **PASS** | exempt_ids=2 + pending=29、语义对齐、其余字段原值未动 |
| C-6 块 D 未预造 | ✅ **PASS** | data/dsde123/ 仅 4 文件、无 11-23 假 run/假 conflicts |
| C-7 零越权 + 边界 | ✅ **PASS**（附时点注记） | 写库仅目标单行、脚本仅 do_upsert 一处、他表/裁定/报告/src 未动；实时库 23:49 系并发在途写入非本单 |

---

## 一、R11 三机械校验（全过）

1. **mtime 正序** ✅：派单 DS-DE-123 `22:07:59` < 脚本 `23:22:55` < 单测 `23:24:06` < 交付 `23:27:12` < QA 派单 `23:42:47` < 本报告。逐文件 mtime 见 `qa_evidence.json:checks.mtimes`，脚本判定 `mtime_order_ok=true`。
2. **真独立会话署名** ✅：本报告首屏署名测试/质量真独立会话；复核全程只读、未起子代理、未代写任何角色产出。
3. **证据可复跑** ✅：`data/dsqa054/qa_verify.py` 一键复跑 EXIT=0、产出 56 结论字段；复跑脚本只读被复核证据、仅写自身 `qa_evidence.json`。单测独立复跑 16/16（见 C-3）。

**复跑纪律（R7）落实**：本次复核脚本**不重写任何被复核方证据 JSON**（只读 `data/dsde123/`、`data/dsde118/backup_*`、生产库 mode=ro）；被复核方单测 `test_blockA_nan_upsert.py` 为纯内存 `:memory:` 单测，复跑前后对 5 个关键文件（audit/target/单测/backup/生产库）做 md5+mtime 对照，**ALL_EVIDENCE_UNCHANGED=True**，无需备份恢复、原件零污染。对照留痕见 `data/dsqa054/_before_rerun.json`。

---

## 二、七关注点逐项裁定

### C-1（核心·写库订正）—— ✅ PASS（附 sha 缺口注记）

**独立只读查证**（`mode=ro`）：

- 生产库 `sh.688613 / report_period=20260930`：`actual_disclosure_date=NULL`、`as_of=2026-11-19 12:11:43`、`change_count=0` ✅，与 backup 库 `backup_dsde118_20261121_201949.db` 同主键**逐字段完全一致**（`C1_prod_equals_backup=true`、`C1_rollback_values_ok=true`）。回退目标值正确。
- **全表逐行 diff（决定性证据）**：以 `blockA_table_snapshot_before.json`（241314 行订正前快照）对当前生产库全表 241314 行逐字段比对——key 集合完全一致、`C1_key_sets_equal=true`；差异**恰好 1 行、2 字段**：`as_of` 2026-11-21 20:19:49→2026-11-19 12:11:43、`change_count` 1→0；其余 241313 行零改动（`C1_diff_exactly_one_row=true`）。与 `blockA_audit.json:diff` 逐字吻合。
- **六步留痕完整**：pre `table_sha256=755b33e9…`、row_count 241314→241314、`final_row` 与生产库现值一致、`diff` 单条、`backup_snapshot` 路径在（`C1_audit_rowcount=[241314,241314]`）。

**缺口（非阻断）**：`blockA_audit.json:post` 段仅 `row_count`、**无 `table_sha256`**（`C1_audit_post_has_sha=false`）；交付正文 §A2 称 post=`abe873da…`，但该值未落入审计文件，且 pre_sha 生成算法未随脚本落盘，本会话尝试 8 种序列化均无法逐位复现 755b33e9…。**影响**：指纹链的形式完备性不足，但"仅 1 行变化"已由更强的全表逐行 diff 独立坐实，不依赖 sha。**处置**：建议后续写库留痕将 post_sha 一并落盘、并记录 sha 算法（供守门人/数据工程知悉，不阻断本单）。

### C-2（核心·CNINFO 路径裁定依据）—— ✅ PASS

**独立复跑**（`fetch_cninfo_window('688613','2026-10-01','2026-12-31')`，`proxies=None` 直连）：

- 函数返回 **3 条**，与交付 §A1 描述逐字一致：①「收到上交所《关于公司无法按期披露 2026 年第三季度报告的监管工作函》的公告」actual=2026-10-31；②「无法在法定期限内披露 2026 年第三季度报告的风险提示性公告」actual=2026-10-31；③「2026 年半年度报告」actual=2026-08-29。（`C2_all_actual_non_q3=['2026-08-29','2026-10-31']`）
- 交叉核验原始 CNINFO 列表（totalAnnouncement=537）：该窗口内**无任何「2026 年第三季度报告」财报正文**；两条 10-31 公告标题含「第三季度报告」但均为「无法按期披露」的监管函/风险提示（actual=2026-10-31 实为 first_scheduled_date 附近，非财报披露日），半年报系 Q2 期。东财 NaN 经 CNINFO 交叉证实为**真实无披露**而非抓取故障。

**裁定**：CNINFO 实证与"回退不填值"路径完全一致，非错杀真值（`C2_no_real_q3_report=true`）。回退路径成立。

### C-3（核心·代码加固）—— ✅ PASS

- **守卫逐字在位**：`scripts/dsde118_disclosure_scheduler.py` L266-269 为 `if not actual or isinstance(actual, float) or not isinstance(actual, str) or actual.strip() == "":` —— 同时拦 NaN(float)/None/非字符串/空串，`C3_guard_literal_inplace=true`，且该加固在全脚本仅此一处（`C7_guard_only_in_do_upsert=true`）。
- **16/16 单测独立复跑全过**（`C3_all_pass=true`、`C3_pass_count=16`、EXIT=0）：
  - **V2 回归用例**（原缺陷所在）：已存在行(as_of=11-19,cc=0)+NaN → skipped=1、updated=0、as_of/cc 不变、actual 保持 NULL ✅（`C3_has_V2_regression=true`）。
  - **V3 正常路径**（不破坏）：已存在行+真实字符串「2026-10-30」 → updated=1、actual 更新、source_tag→cninfo ✅（`C3_has_V3_normal=true`）。
  - V1 空表+NaN→skip 无 INSERT、V4 None/空串/int0 全 skip，均 PASS。

### C-4（块 B·四处 R7 注记）—— ⚠️ PASS_WITH_CAVEAT

**落位与四要素**（均 ✅）：四处注记全部追加、原文一字未动、四要素（被更正来源/正确事实/依据/不影响结论）齐备：

| # | 位置 | 注记标记 | 落位 |
|---|---|---|---|
| 1 | 交付-DE-118 §二.5 | `【勘误注记·DS-QA-051 S-2】` | 周五→周六、`--force` 绕周末不作交易日证据 ✅ |
| 2 | 交付-DE-118 §二.2 | `【勘误注记·DS-QA-051 S-6】` | mtime 仅 precheck 时点成立、20:21 刷新 ✅ |
| 3 | 交付-DE-117 §五 | `【勘误注记·DS-QA-052 S-3】` | 三处无点 code→带点 ✅ |
| 4 | 交付-DE-117 §四 | `【勘误注记·DS-QA-052 S-4】` | 备份 mtime copy2 继承、看 ctime ✅ |

**事实核对**：2026-11-21 确为**周六**（`date -d`=Saturday，`C4_1121_is_saturday=true`）；带点 code 与生产库 `stock_daily` 11-20 逐值一致（sh.600000=10.87 / sh.600519=1485.75 / sz.000001=12.22）。

**瑕疵（需再处置）**：第 2 处（DE-118 §二.2 S-6）注记写「备份库 mtime=20:21:14 系 copy2 继承源库 mtime 的表象，真实备份时点应看 ctime=20:44:02」。独立实测：
- DE-118 自身备份库 `backup_dsde118_20261121_201949.db`：mtime=**2026-11-20 14:17:57**、ctime=**2026-11-21 20:19:49**（`C4_DE118_backup_mtime/ctime`）。
- DE-117 备份库 `backup_20261121_204402.db`：mtime=2026-11-21 20:21:14、ctime=2026-11-21 20:44:02（`C4_DE117_backup_mtime/ctime`）。

即注记第 2 处把 **DE-117 备份库的时点数字误植到 DE-118 语境**（`C4_note_number_mismatch=true`）。QA-051 S-6 原文（本会话复核件）对 DE-118 的正确表述是"备份库 mtime=14:17:57（copy2 继承写前源库）、fp_before 20:21:14、主库 20:21 授权写"。注记的核心更正（生产库"mtime 未变"仅 precheck 时点成立）仍成立，但"备份库 ctime=20:44:02"对 DE-118 而言是错的（应为 20:19:49）。

**影响与处置**：纯表述/时点归属瑕疵，不涉数据实质、不改验收结论、不涉越权（DE-118 §二.2 注记的 mtime 因果澄清方向正确）。建议数据工程以 R7 再追加一条更正注记，写明"该处 20:21:14/20:44:02 误引 DE-117 备份库时点，DE-118 备份库真实为 mtime=11-20 14:17:57 / ctime=20:19:49"，或淡化为「备份时点以文件名 ts 为准」避免硬编码具体数字。不阻断本单放行。

### C-5（块 C·字段语义订正）—— ✅ PASS

- `data/dsde120/annotate_report.json`：新增 `exempt_ids=['DA-CMN-15','DA-CMN-16']`（2 项，`C5_exempt_ok=true`）；`pending_arch_ruling_ids` 保留 **29 项**且不含该 2 项（`C5_pending_len=29`、`C5_pending_excludes_exempt=true`）；`field_note` 追加在位（`C5_field_note_inplace=true`）。31=29+2 分列清晰、字段名与列项语义对齐。
- 其余字段原值未动：`n_assets=59`、`n_fields_changed=164`、`changed_fields` 164 条、`missing_from_ANN` 2 项、`untouched_already_filled` 7 项、`protected_field_violations=0`（`C5_other_fields` 已留痕）。主资产台账 JSON mtime 仍 19:50:40、未改（块 C 只动证据文件）。

### C-6（块 D·触发式边界）—— ✅ PASS

- `data/dsde123/` 实存仅 4 文件：`blockA_audit.json` / `blockA_table_snapshot_before.json` / `blockA_target.json` / `test_blockA_nan_upsert.py`；无任何 11-23 假 run、假 conflicts 文件（`C6_files`、`C6_no_prebuilt=true`）。块 D 触发条件明确为 11-23 首跑后，本轮未预造证据，**无 R1 造假红线触发**。

### C-7（零越权 + 边界）—— ✅ PASS（附时点注记）

- **写库范围**：本次交付对生产库仅目标单行 2 列 UPDATE（见 C-1 全表 diff），无其他行/表写入；生产库 mtime=23:22:25 系该授权写入，六步留痕齐。
- **脚本改动范围**：仅 `do_upsert` 过滤一处 NaN 加固（L266-269），脚本 mtime=23:22:55 < 交付 23:27:12，时序正常；未改抽查源四常量 / `REL_THRESHOLD=0.001` / PM-088 声明 / TTL 逻辑（本次未触碰这些文件）。
- **他产出未动**：`src/` 最新 11-18 23:11（未动）；实时库/裁定 DS-AR-053/054 原文（21:14/22:55）/三份原复核报告原文（21:13~21:35）/索引（23:43:48，PM 维护）/资产台账（19:50:40）均未由本交付改动。
- **gate/OOS/admission/子代理**：未判 gate（仍 0/23）、未触 OOS、未升 admission、未起子代理、未改计划任务。
- **时点注记**：`store_sys_realtime.db` mtime=2026-11-21 23:49:43（距复核时点仅数十秒）晚于交付 23:27:12（`C7_realtime_after_delivery=true`），系**并发在途会话写入**，不归本交付；与 QA-051 S-6「mtime 时点归属」同类，特此标注以免后续复核误读。

---

## 三、结论边界（硬边界遵守）

- **复核放行 ≠ 财报公告日数据实质达标 ≠ 抽查达标 ≠ R5 闭环 ≠ DS-DE-108 结案 ≠ 升 admission**。本单放行仅限「块 A 目标行回退已落库 + 仅 1 行 + 零越权」「块 C 字段语义订正」「块 B 注记主体成立」「块 D 未预造」。
- 块 A 的 S1 门补 actual 非空率（Q3）/ conflicts 落盘口径（Q4）/ 11-23 放行前置（Q5）**仍归架构 DS-AR-054**，本单不自行拍板；DS-AR-054 裁定（22:55:42）与派单表述如有冲突以裁定为准。
- 29 项待归类权归架构、admission 复签权归守门人、2 项 AUDIT（sh.688237/sz.002881）口径归守门人——本单均未涉及。
- C-4 注记数字误植的再更正属数据工程执行层、C-1 post_sha 缺口属留痕改进建议——均为处置建议，不由本复核自行订正原文/审计文件。

---

## 四、证据路径与复跑命令

**取证目录**：`data/dsqa054/`
- `qa_verify.py`：只读复跑脚本（生产库/备份库 `mode=ro`、仅写自身 `qa_evidence.json`）
- `qa_evidence.json`：56 结论字段（含 C1 全表 diff 明细、C2 函数返回、C3 单测计数、C4 注记与实测时点对照、C5 字段快照、md5 留痕）
- `_before_rerun.json`：单测复跑前 5 文件 md5/mtime 基线（对照证明零污染）

**复跑命令**（工程解释器全路径）：
```bash
cd D:/文档/WorkBuddy/FusionTrader
PY="C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe"
"$PY" data/dsqa054/qa_verify.py          # 全量只读复核，EXIT=0
"$PY" data/dsde123/test_blockA_nan_upsert.py   # NaN 单测 16/16（纯内存）
date -d 2026-11-21 +%A                   # Saturday
```

**关键只读 SQL**（C-1，已含于 qa_verify.py）：
```sql
SELECT code,report_period,actual_disclosure_date,as_of,change_count
FROM stock_disclosure_schedule
WHERE code='sh.688613' AND report_period='20260930';
-- 结果：actual=NULL, as_of=2026-11-19 12:11:43, change_count=0
```

---

## 五、依据清单

派单-DS-QA-054 全文；交付-DS-DE-123（DE-147）；派单-DS-DE-123（PM-423）；复核报告-DS-QA-051（S-1①②/S-2/S-6/S-3/S-4①）、QA-052（S-3/S-4）、QA-050（C-2）；台账 PM-423/PM-426；索引 #326/#328；`scripts/dsde118_disclosure_scheduler.py`（L266-269 守卫、L136-162 CNINFO）；`data/dsde123/` 四件；`data/dsde118/backup_dsde118_20261121_201949.db`；`data/dsde120/annotate_report.json`；`01-红线与约束.md` R1/R5/R7/R11；PM-088 双源口径。

---

*测试 / 质量真独立会话 · 2026-11-21 · DS-QA-054 · R11 独立复核 · PASS_WITH_CAVEAT*
