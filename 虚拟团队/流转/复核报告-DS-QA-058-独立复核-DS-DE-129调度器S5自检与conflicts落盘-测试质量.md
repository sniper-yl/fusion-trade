# 复核报告 · DS-QA-058 · 独立复核 DS-DE-129（调度器 S5 自检门 + conflicts 裁定路径落盘）（测试/质量真独立会话）

> **产出会话**：测试/质量真独立会话（非 PM/守门人/架构/数据工程自兼、非子代理、非代笔）
> **复核对象**：`交付-DS-DE-129-调度器S5自检与conflicts落盘-AR054-Q3Q4-数据工程.md`（台账 DE-155，mtime 2026-11-22 09:04:32）+ `scripts/dsde118_disclosure_scheduler.py`（S5/write_conflicts 新增）+ `data/dsde129/` 全证据 + `data/slde090r/conflicts/` 裁定路径样本
> **任务性质**：独立复核 R11（承接 DS-DE-129 改源码，非推翻复核）
> **取证隔离**：`data/dsqa058/`（qa_verify.py + qa_evidence.json + md5 基线/后验 + 4 留痕 R7 备份件 + 复跑副产物收编件 qa_rerun_conflicts_20261122_095427.json + qa_rerun_isolated.db；生产库全程 mode=ro 零写入）
> **结论定级**：**PASS_WITH_CAVEAT**
> **三档总评**：**达标**（S5 硬门与 conflicts 落盘实现正确、复跑全过；两条 caveat 均不构成阻断）

---

## 一、R11 三机械校验（全过）

1. **mtime 正序**：调度器脚本改 09:02:11 → 单测/e2e 脚本 09:03 → 留痕与裁定路径样本 09:04 → 交付件 09:04:32 → 台账 DE-155 09:1x → 本 QA 派单 09:12:55 → 本报告 09:5x ✅
2. **首屏署名**：本文件首屏「测试/质量真独立会话」✅
3. **证据可复跑**：单测与 e2e 均已本会话独立复跑（EXIT=0）；被复核件 md5 基线/后验 diff 空（`baseline_md5.txt` vs `post_md5.txt`，复跑覆写的 4 份留痕已按 R7 备份恢复逐位一致）；`data/dsqa058/qa_verify.py` 独立可跑 ✅

---

## 二、C-1~C-5 逐项定级

| # | 关注点 | 定级 | 关键实测（独立复跑/实查，不采信自述） |
|---|---|---|---|
| **C-1 S5 逻辑正确·阈值不放宽** | **PASS** | 脚本 md5 实测 `fc2b4c5f…` 与交付声称改后值一致；`selfcheck_s5(threshold=0.95)` 默认参数在位、main 调用未传其它阈值；作用域 `WHERE change_count > 0`（本批更新行）两处 SQL 均在；检查列 `actual_disclosure_date IS NOT NULL + TRIM<>''`；本批 0 行 `if total else 1.0` 真空通过如实标注；`failed_codes` 清单在位；**准入硬门**：`all_pass = s1 and s2 and s3 and s4 and s5`、不过即 `status=selfcheck_fail`；`selfcheck_s1~s4` 四函数均未被删改；`do_upsert` 原 6 字段逻辑未动、仅追加 `run_id` ✅ |
| **C-2 S5 单测** | **PASS** | 本会话独立复跑 `data/dsde129/test_selfcheck_s5.py` = **7/7 PASS、EXIT=0**（T1 全非空、T2 >5% 空 FAIL+清单、T3 历史 NULL 不入分母、T4 真空通过、T5a/T5b 边界 95%→PASS/90%→FAIL）；单测用临时 sqlite 库不触业务库；跑后按 R7 备份恢复留痕 `test_selfcheck_s5_result.json` 至原 md5（`ac100b36…`）/mtime（09:03:44）✅ |
| **C-3 Q4 conflicts 落盘+端到端** | **PASS** | `CONFLICTS = WORK/"conflicts"` 且 `WORK = data/slde090r` → 实测指向裁定路径；旧 `EVID/conflicts` 落盘分支代码中已不存在；`write_conflicts` 8 字段与 AR-054 Q4 字段表逐字一致（code/report_period/old_actual/new_actual/source/reason/ts/run_id）；样本 `conflicts_20261122_090402.json` 实查 1 条 8 字段全、ts=ISO 秒级东八区；本会话独立复跑 `e2e_conflicts_verify.py` **PASS、EXIT=0**（隔离单表副本 241,314 行、seed sh.600519/20260630 old=2026-08-15、造 cninfo new=2026-09-30 → ins=0/upd=1/conf=1、落盘读回一致）；run log 实际键含 `conflicts_count`+`conflicts_file`（main L573-574）与回执引用一致 ✅ |
| **C-4 路径矛盾处置** | **PASS** | AR-054 原文（mtime 11-21 22:55，早于本单未动）路径口径即 `data/slde090r/conflicts/`；本单统一到裁定路径**正确**；无需回 AR-054 追加澄清注记（裁定原文本身无矛盾，矛盾在旧代码实现侧，交付 §2.1 已说明）✅ |
| **C-5 硬边界** | **PASS** | 生产库 mtime=00:24:40 全程未变；de038 脚本 md5 仍 `446eb24d…`（未被牵连，DS-DE-127 边界守住）；AR-051 裁定原文 mtime 11-20 未动；`data/slde090r/run_*.json` 仍 5 份无新增；旧 run log（11-21 20:21 改前版产出）实测**无 S5/conflicts_count/conflicts_file 键**——从结构反证 S5/conflicts 确为本单新增、改前版行为未追溯污染 ✅ |

---

## 三、Caveat 两条（不阻断）

1. **K-1（轻微·锚点强度）：改前 md5 `827ad857…` 无第三方独立锚点**。与 DS-QA-057 复核的 de038（改前值锚自 DS-QA-055 留痕）不同，本单改前值仅见于交付 §三、台账 DE-155、派单三处同源自述。本会话以**结构反证**补足：改前版产出的 11-21 run log 无 S5/conflicts 键、改后脚本含之——「新增」方向坐实；但「改前恰为 827ad857」严格意义上不可独立验证（旧版文件无备份留存）。不构成功能疑虑；建议后续改脚本类交付把改前副本随证据目录留存（同 DS-DE-127 `de038_parity_check_modified.py` 先例）。
2. **K-2（中等·实现与裁定触发条件半句之差，转架构确认）：AR-054 Q4 触发条件裁定原文为「old_actual != new_actual（**含一方为 NULL**）」，代码实现仅覆盖双方非 NULL 且不同**：`do_upsert` 中 `old_actual is None` 分支（L296-302）直接更新、**不记冲突**（new 侧 NULL/NaN 已在 S-1 入口守卫 skip、根本进不了比较）。即「old 为 NULL→首次落值」当前不视为两源冲突。该语义大概率合理（空值补录非分歧），e2e 也只测了双方非 NULL 场景——但**实现与裁定文字存在半句差**，本复核判「不构成实现错误、构成口径表述缺口」，建议 PM 转架构一句话确认「含一方 NULL」的本意（若本意即「NULL 补录不算冲突」，则只需 AR-054 追加澄清注记；若本意要求 old NULL 也留痕，则需补一行）。
3. **程序提示（非被复核方问题）**：e2e 脚本落盘固定写裁定路径（复跑会新增 `conflicts_<新ts>.json`）——本会话复跑副产物已收编 `data/dsqa058/qa_rerun_conflicts_20261122_095427.json` 并从裁定路径移除，目录恢复交付时状态（仅 090402 一件）；隔离副本库同样收编。建议该 e2e 脚本后续加 `--out-dir` 参数避免复核方复跑污染裁定路径（与 C-3 of DS-QA-057 同源问题）。

---

## 四、边界自证

只出本报告 + `data/dsqa058/` 取证。未改任何被复核件原文（脚本 md5 前后 `fc2b4c5f…` 未动、4 份留痕复跑后按 R7 恢复逐位一致、裁定路径目录状态复原）；零写业务库（生产库 mtime 00:24:40 未变、e2e 全程单表隔离副本）；未判 gate（0/23）、未触 OOS、未升 admission、未起子代理、未改索引主表（台账 QA 段自取追加）。**复核放行 ≠ 11-23 首跑放行（Q5 触发式任务未预造、属实）≠ R5 闭环 ≠ DS-DE-108 结案 ≠ 升 admission**。

---

## 五、依据

`派单-DS-QA-058`（09:12:55）；`交付-DS-DE-129`（DE-155）；`scripts/dsde118_disclosure_scheduler.py` 全文审读（L44/L265/L316/L383/L547/L562-586）；`data/dsde129/` 六件；`data/slde090r/conflicts/conflicts_20261122_090402.json`；`data/slde090r/run_20261121_202116.json`（改前版结构反证）；`裁定-DS-AR-054`（Q3 参数表/Q4 口径表逐字核对）；`裁定-DS-AR-051` mtime 未动实查；台账 DE-155/PM-431/AR-056；`data/dsqa058/qa_evidence.json`（机械校验五段全 true）；`01-红线与约束.md` R1/R5/R7/R11。

---

*测试/质量真独立会话 · DS-QA-058 · 2026-11-22 09:5x · DS-DE-129 调度器 S5 自检门 + conflicts 落盘 R11 独立复核 · C-1~C-5 全 PASS · 结论 PASS_WITH_CAVEAT（K-1 改前 md5 锚点强度；K-2 触发条件「含一方 NULL」实现半句差转架构确认；程序提示 e2e 复跑落盘位）*
