# 交付：DS-DEV-751 · doccheck A类游离件分类清单-开发

结论：A 类冻结快照 312 条四桶分类成立（可入库 104 / 应归档 181 / 应删 2 / 归守门人 25）；只读零写入；〔PM-1841 受理人形式补齐：原交付缺行首结论行，按 DS-QA-396 C7 建议就地补齐，不改实质〕

> **单号**：DS-DEV-751（索引 #797）｜**承接角色**：dev｜**attempt**：1
> **patch**：`虚拟团队/流转/patch-DS-DEV-751-doccheck-A类游离件分类清单.patch`（82136 B / MD5 bcf7dc09b623588129d91ca0a88492b6）
> **任务性质**：只读盘点（不入库、不删文件、不改 policy/台账/索引/流水）
> **快照时间**：2027-01-02 01:37:31｜**HEAD**：f5e81484｜**A 类**：312 条 / 10,669,621 bytes
> **四桶**：可入库 104 条 / 150,377 B；应归档 181 条 / 10,447,935 B；应删 2 条 / 1,358 B；归守门人 25 条 / 69,951 B

- **数据口径声明**：A 类口径唯一取自 `orchestrator/v1/config/versioning_policy.md` §1「类别 A（审计件证据线 · 一律纳入）」的 39 条 pattern（与 `scripts/doc_maintenance_check.py::_policy_patterns()` 同源），输入为 `git status --porcelain -uall` 冻结快照；只统计未跟踪（`??`）且命中 A 类 pattern 的逐文件条目，已跟踪 churn 属 C 类、机器态泄漏属 B 类，均不计入本清单。
- **指标来源声明**：条数/体积/单号线索来自 `free_files.csv`（`build_free_files.py` 对冻结快照逐文件 stat + MD5 生成）；doccheck 计数来自 `doccheck.txt`；git status 计数来自 `git_status.txt` 与 `git_status_uall.txt`。无回测、无因子、无信号、无成交、无下单。
- **未成交·未执行记录声明**：本单未执行 `git add` / `git rm` / `git mv` / 文件删除或移动，未运行 `queue_ticket.py claim/seal`，未写 DONE 文件，未改 `versioning_policy.md`、台账、索引、流水、代码或数据库；未处理任何 SL-* 文件。本单仅创建 outbox 交付件/证据与流转根交付副本。

## 一、口径与执行

1. **A 类定义**：`versioning_policy.md` §1 的 A 类 pattern 共 39 条，经 `doc_maintenance_check._policy_patterns()` 原样编译；路径锚定 `虚拟团队/流转/` 根或 `orchestrator/v1/` 等前缀，故 outbox 内的交付/证据文件不命中 A 类（policy 原文亦排除 `_queue/{claimed,resolved,rejected,bad}/`）。
2. **快照冻结**：`capture_baseline.py` 在同一进程内先抓 `git status --porcelain -uall`，再跑 `doccheck`，再复核一次状态，三者 A 类计数一致才落盘 `baseline.json`（见 `cmd_A1_capture_baseline.txt`），避免并发会话在命令间隙移动文件导致清单与 doccheck 脱节。
3. **逐文件清单**：`build_free_files.py` 读 `baseline.json` + `git_status_uall.txt`，对每条路径 stat（size/mtime）并计算 MD5，按派单四桶口径分类，输出 `free_files.csv`；`build_summary.py` 再由 CSV 汇总 `summary.txt`。两者均为只读脚本，不写仓库。
4. **对账**：doccheck 当次 A 类 312 条，本清单 312 条，delta=0；plain/`-uall` 两种 git status 口径的差异见 §三。

## 二、A 类四桶清单

### 2.1 可入库（104 条 / 150,377 bytes）

| # | 路径 | 大小(B) | mtime | 单号线索 | 桶 | 理由 | 建议 |
|---|---|---|---|---|---|---|---|
| 1 | `orchestrator/v1/sessions/de/DONE_DS-DE-301.md` | 243 | 2027-01-02 01:30:05 | DS-DE-301 | 可入库 | 系统线会话留痕（de，DS-DE-301），A 类审计件 | `git add -- orchestrator/v1/sessions/de/DONE_DS-DE-301.md` |
| 2 | `orchestrator/v1/sessions/de/PENDING_DS-DE-302.md` | 704 | 2027-01-02 01:04:56 | DS-DE-302 | 可入库 | 系统线会话留痕（de，DS-DE-302），A 类审计件 | `git add -- orchestrator/v1/sessions/de/PENDING_DS-DE-302.md` |
| 3 | `orchestrator/v1/sessions/dev/PENDING_DS-DEV-751.md` | 698 | 2027-01-02 01:28:00 | DS-DEV-751 | 可入库 | 系统线会话留痕（dev，DS-DEV-751），A 类审计件 | `git add -- orchestrator/v1/sessions/dev/PENDING_DS-DEV-751.md` |
| 4 | `orchestrator/v1/sessions/dev/PENDING_DS-DEV-752.md` | 694 | 2027-01-02 01:28:01 | DS-DEV-752 | 可入库 | 系统线会话留痕（dev，DS-DEV-752），A 类审计件 | `git add -- orchestrator/v1/sessions/dev/PENDING_DS-DEV-752.md` |
| 5 | `orchestrator/v1/sessions/qa/DONE_C5-QA-1.md` | 209 | 2026-12-29 23:13:24 | C5-QA-1 | 可入库 | 系统线会话留痕（qa，C5-QA-1），A 类审计件 | `git add -- orchestrator/v1/sessions/qa/DONE_C5-QA-1.md` |
| 6 | `orchestrator/v1/sessions/qa/DONE_DS-QA-372.md` | 217 | 2026-12-30 15:28:44 | DS-QA-372 | 可入库 | 系统线会话留痕（qa，DS-QA-372），A 类审计件 | `git add -- orchestrator/v1/sessions/qa/DONE_DS-QA-372.md` |
| 7 | `orchestrator/v1/sessions/qa/DONE_DS-QA-373.md` | 217 | 2026-12-30 16:30:30 | DS-QA-373 | 可入库 | 系统线会话留痕（qa，DS-QA-373），A 类审计件 | `git add -- orchestrator/v1/sessions/qa/DONE_DS-QA-373.md` |
| 8 | `orchestrator/v1/sessions/qa/DONE_DS-QA-374.md` | 217 | 2026-12-30 17:30:43 | DS-QA-374 | 可入库 | 系统线会话留痕（qa，DS-QA-374），A 类审计件 | `git add -- orchestrator/v1/sessions/qa/DONE_DS-QA-374.md` |
| 9 | `orchestrator/v1/sessions/qa/DONE_DS-QA-375.md` | 217 | 2026-12-30 18:07:52 | DS-QA-375 | 可入库 | 系统线会话留痕（qa，DS-QA-375），A 类审计件 | `git add -- orchestrator/v1/sessions/qa/DONE_DS-QA-375.md` |
| 10 | `orchestrator/v1/sessions/qa/DONE_DS-QA-376.md` | 217 | 2026-12-30 20:40:45 | DS-QA-376 | 可入库 | 系统线会话留痕（qa，DS-QA-376），A 类审计件 | `git add -- orchestrator/v1/sessions/qa/DONE_DS-QA-376.md` |
| 11 | `orchestrator/v1/sessions/qa/DONE_DS-QA-392.md` | 243 | 2027-01-02 00:36:01 | DS-QA-392 | 可入库 | 系统线会话留痕（qa，DS-QA-392），A 类审计件 | `git add -- orchestrator/v1/sessions/qa/DONE_DS-QA-392.md` |
| 12 | `orchestrator/v1/sessions/qa/PENDING_DS-DEV-750.md` | 676 | 2027-01-02 00:33:03 | DS-DEV-750 | 可入库 | 系统线会话留痕（qa，DS-DEV-750），A 类审计件 | `git add -- orchestrator/v1/sessions/qa/PENDING_DS-DEV-750.md` |
| 13 | `orchestrator/v1/sessions/qa/PENDING_DS-QA-369.md` | 736 | 2026-12-30 11:23:39 | DS-QA-369 | 可入库 | 系统线会话留痕（qa，DS-QA-369），A 类审计件 | `git add -- orchestrator/v1/sessions/qa/PENDING_DS-QA-369.md` |
| 14 | `orchestrator/v1/sessions/qa/PENDING_DS-QA-393.md` | 708 | 2027-01-02 00:33:40 | DS-QA-393 | 可入库 | 系统线会话留痕（qa，DS-QA-393），A 类审计件 | `git add -- orchestrator/v1/sessions/qa/PENDING_DS-QA-393.md` |
| 15 | `orchestrator/v1/state/hold/DS-DE-302.md` | 286 | 2027-01-02 01:35:03 | DS-DE-302 | 可入库 | 系统线当前挂起件（DS-DE-302），A 类审计件 | `git add -- orchestrator/v1/state/hold/DS-DE-302.md` |
| 16 | `orchestrator/v1/state/hold/DS-DEV-750.md` | 285 | 2027-01-02 01:35:05 | DS-DEV-750 | 可入库 | 系统线当前挂起件（DS-DEV-750），A 类审计件 | `git add -- orchestrator/v1/state/hold/DS-DEV-750.md` |
| 17 | `orchestrator/v1/state/hold/DS-DEV-751.md` | 287 | 2027-01-02 01:35:03 | DS-DEV-751 | 可入库 | 系统线当前挂起件（DS-DEV-751），A 类审计件 | `git add -- orchestrator/v1/state/hold/DS-DEV-751.md` |
| 18 | `orchestrator/v1/state/hold/DS-DEV-752.md` | 287 | 2027-01-02 01:35:04 | DS-DEV-752 | 可入库 | 系统线当前挂起件（DS-DEV-752），A 类审计件 | `git add -- orchestrator/v1/state/hold/DS-DEV-752.md` |
| 19 | `orchestrator/v1/state/hold/DS-QA-393.md` | 286 | 2027-01-02 01:35:04 | DS-QA-393 | 可入库 | 系统线当前挂起件（DS-QA-393），A 类审计件 | `git add -- orchestrator/v1/state/hold/DS-QA-393.md` |
| 20 | `orchestrator/v1/state/receipts/DONE_DS-DE-300.md` | 243 | 2027-01-01 11:36:35 | DS-DE-300 | 可入库 | 系统线完成回执（DS-DE-300），A 类审计件 | `git add -- orchestrator/v1/state/receipts/DONE_DS-DE-300.md` |
| 21 | `orchestrator/v1/state/receipts/DONE_DS-DE-301.md` | 243 | 2027-01-02 01:29:20 | DS-DE-301 | 可入库 | 系统线完成回执（DS-DE-301），A 类审计件 | `git add -- orchestrator/v1/state/receipts/DONE_DS-DE-301.md` |
| 22 | `orchestrator/v1/state/receipts/DONE_DS-DEV-725.md` | 220 | 2026-12-30 16:36:06 | DS-DEV-725 | 可入库 | 系统线完成回执（DS-DEV-725），A 类审计件 | `git add -- orchestrator/v1/state/receipts/DONE_DS-DEV-725.md` |
| 23 | `orchestrator/v1/state/receipts/DONE_DS-DEV-726.md` | 220 | 2026-12-29 16:12:39 | DS-DEV-726 | 可入库 | 系统线完成回执（DS-DEV-726），A 类审计件 | `git add -- orchestrator/v1/state/receipts/DONE_DS-DEV-726.md` |
| 24 | `orchestrator/v1/state/receipts/DONE_DS-DEV-727.md` | 220 | 2026-12-29 17:51:28 | DS-DEV-727 | 可入库 | 系统线完成回执（DS-DEV-727），A 类审计件 | `git add -- orchestrator/v1/state/receipts/DONE_DS-DEV-727.md` |
| 25 | `orchestrator/v1/state/receipts/DONE_DS-DEV-728.md` | 216 | 2026-12-30 01:06:42 | DS-DEV-728 | 可入库 | 系统线完成回执（DS-DEV-728），A 类审计件 | `git add -- orchestrator/v1/state/receipts/DONE_DS-DEV-728.md` |
| 26 | `orchestrator/v1/state/receipts/DONE_DS-DEV-730.md` | 220 | 2026-12-29 19:53:06 | DS-DEV-730 | 可入库 | 系统线完成回执（DS-DEV-730），A 类审计件 | `git add -- orchestrator/v1/state/receipts/DONE_DS-DEV-730.md` |
| 27 | `orchestrator/v1/state/receipts/DONE_DS-DEV-732.md` | 220 | 2026-12-29 21:06:03 | DS-DEV-732 | 可入库 | 系统线完成回执（DS-DEV-732），A 类审计件 | `git add -- orchestrator/v1/state/receipts/DONE_DS-DEV-732.md` |
| 28 | `orchestrator/v1/state/receipts/DONE_DS-DEV-733.md` | 220 | 2026-12-30 14:22:47 | DS-DEV-733 | 可入库 | 系统线完成回执（DS-DEV-733），A 类审计件 | `git add -- orchestrator/v1/state/receipts/DONE_DS-DEV-733.md` |
| 29 | `orchestrator/v1/state/receipts/DONE_DS-DEV-734.md` | 220 | 2026-12-30 07:53:20 | DS-DEV-734 | 可入库 | 系统线完成回执（DS-DEV-734），A 类审计件 | `git add -- orchestrator/v1/state/receipts/DONE_DS-DEV-734.md` |
| 30 | `orchestrator/v1/state/receipts/DONE_DS-DEV-735.md` | 220 | 2026-12-30 16:05:23 | DS-DEV-735 | 可入库 | 系统线完成回执（DS-DEV-735），A 类审计件 | `git add -- orchestrator/v1/state/receipts/DONE_DS-DEV-735.md` |
| 31 | `orchestrator/v1/state/receipts/DONE_DS-DEV-737.md` | 220 | 2026-12-30 13:41:11 | DS-DEV-737 | 可入库 | 系统线完成回执（DS-DEV-737），A 类审计件 | `git add -- orchestrator/v1/state/receipts/DONE_DS-DEV-737.md` |
| 32 | `orchestrator/v1/state/receipts/DONE_DS-DEV-739.md` | 220 | 2026-12-31 00:44:58 | DS-DEV-739 | 可入库 | 系统线完成回执（DS-DEV-739），A 类审计件 | `git add -- orchestrator/v1/state/receipts/DONE_DS-DEV-739.md` |
| 33 | `orchestrator/v1/state/receipts/DONE_DS-DEV-742.md` | 220 | 2026-12-31 16:23:05 | DS-DEV-742 | 可入库 | 系统线完成回执（DS-DEV-742），A 类审计件 | `git add -- orchestrator/v1/state/receipts/DONE_DS-DEV-742.md` |
| 34 | `orchestrator/v1/state/receipts/DONE_DS-DEV-746.md` | 247 | 2027-01-01 16:55:28 | DS-DEV-746 | 可入库 | 系统线完成回执（DS-DEV-746），A 类审计件 | `git add -- orchestrator/v1/state/receipts/DONE_DS-DEV-746.md` |
| 35 | `orchestrator/v1/state/receipts/DONE_DS-DEV-747.md` | 247 | 2027-01-01 18:44:48 | DS-DEV-747 | 可入库 | 系统线完成回执（DS-DEV-747），A 类审计件 | `git add -- orchestrator/v1/state/receipts/DONE_DS-DEV-747.md` |
| 36 | `orchestrator/v1/state/receipts/DONE_DS-DEV-748.md` | 247 | 2027-01-01 21:02:51 | DS-DEV-748 | 可入库 | 系统线完成回执（DS-DEV-748），A 类审计件 | `git add -- orchestrator/v1/state/receipts/DONE_DS-DEV-748.md` |
| 37 | `orchestrator/v1/state/receipts/DONE_DS-DEV-749.md` | 247 | 2027-01-02 00:16:30 | DS-DEV-749 | 可入库 | 系统线完成回执（DS-DEV-749），A 类审计件 | `git add -- orchestrator/v1/state/receipts/DONE_DS-DEV-749.md` |
| 38 | `orchestrator/v1/state/receipts/DONE_DS-DEV-750.md` | 247 | 2027-01-02 00:27:12 | DS-DEV-750 | 可入库 | 系统线完成回执（DS-DEV-750），A 类审计件 | `git add -- orchestrator/v1/state/receipts/DONE_DS-DEV-750.md` |
| 39 | `orchestrator/v1/state/receipts/DONE_DS-QA-364.md` | 217 | 2026-12-29 17:38:15 | DS-QA-364 | 可入库 | 系统线完成回执（DS-QA-364），A 类审计件 | `git add -- orchestrator/v1/state/receipts/DONE_DS-QA-364.md` |
| 40 | `orchestrator/v1/state/receipts/DONE_DS-QA-366.md` | 217 | 2026-12-29 20:53:20 | DS-QA-366 | 可入库 | 系统线完成回执（DS-QA-366），A 类审计件 | `git add -- orchestrator/v1/state/receipts/DONE_DS-QA-366.md` |
| 41 | `orchestrator/v1/state/receipts/DONE_DS-QA-370.md` | 217 | 2026-12-30 11:46:25 | DS-QA-370 | 可入库 | 系统线完成回执（DS-QA-370），A 类审计件 | `git add -- orchestrator/v1/state/receipts/DONE_DS-QA-370.md` |
| 42 | `orchestrator/v1/state/receipts/DONE_DS-QA-371.md` | 217 | 2026-12-30 11:49:56 | DS-QA-371 | 可入库 | 系统线完成回执（DS-QA-371），A 类审计件 | `git add -- orchestrator/v1/state/receipts/DONE_DS-QA-371.md` |
| 43 | `orchestrator/v1/state/receipts/DONE_DS-QA-378.md` | 217 | 2026-12-31 01:54:05 | DS-QA-378 | 可入库 | 系统线完成回执（DS-QA-378），A 类审计件 | `git add -- orchestrator/v1/state/receipts/DONE_DS-QA-378.md` |
| 44 | `orchestrator/v1/state/receipts/DONE_DS-QA-379.md` | 217 | 2026-12-31 02:48:54 | DS-QA-379 | 可入库 | 系统线完成回执（DS-QA-379），A 类审计件 | `git add -- orchestrator/v1/state/receipts/DONE_DS-QA-379.md` |
| 45 | `orchestrator/v1/state/receipts/DONE_DS-QA-386.md` | 243 | 2027-01-01 14:28:37 | DS-QA-386 | 可入库 | 系统线完成回执（DS-QA-386），A 类审计件 | `git add -- orchestrator/v1/state/receipts/DONE_DS-QA-386.md` |
| 46 | `orchestrator/v1/state/receipts/DONE_DS-QA-387.md` | 243 | 2027-01-01 16:33:26 | DS-QA-387 | 可入库 | 系统线完成回执（DS-QA-387），A 类审计件 | `git add -- orchestrator/v1/state/receipts/DONE_DS-QA-387.md` |
| 47 | `orchestrator/v1/state/receipts/DONE_DS-QA-388.md` | 243 | 2027-01-01 17:29:31 | DS-QA-388 | 可入库 | 系统线完成回执（DS-QA-388），A 类审计件 | `git add -- orchestrator/v1/state/receipts/DONE_DS-QA-388.md` |
| 48 | `orchestrator/v1/state/receipts/DONE_DS-QA-389.md` | 243 | 2027-01-01 19:14:12 | DS-QA-389 | 可入库 | 系统线完成回执（DS-QA-389），A 类审计件 | `git add -- orchestrator/v1/state/receipts/DONE_DS-QA-389.md` |
| 49 | `orchestrator/v1/state/receipts/DONE_DS-QA-390.md` | 243 | 2027-01-01 20:57:42 | DS-QA-390 | 可入库 | 系统线完成回执（DS-QA-390），A 类审计件 | `git add -- orchestrator/v1/state/receipts/DONE_DS-QA-390.md` |
| 50 | `orchestrator/v1/state/receipts/DONE_DS-QA-391.md` | 243 | 2027-01-01 21:42:23 | DS-QA-391 | 可入库 | 系统线完成回执（DS-QA-391），A 类审计件 | `git add -- orchestrator/v1/state/receipts/DONE_DS-QA-391.md` |
| 51 | `orchestrator/v1/state/receipts/DONE_DS-QA-392.md` | 243 | 2027-01-02 00:35:03 | DS-QA-392 | 可入库 | 系统线完成回执（DS-QA-392），A 类审计件 | `git add -- orchestrator/v1/state/receipts/DONE_DS-QA-392.md` |
| 52 | `orchestrator/v1/state/rejected_DS-DE-300.json` | 694 | 2027-01-01 13:52:19 | DS-DE-300 | 可入库 | 系统线拒收回执（DS-DE-300），A 类审计件 | `git add -- orchestrator/v1/state/rejected_DS-DE-300.json` |
| 53 | `orchestrator/v1/state/rejected_DS-DEV-725.json` | 655 | 2026-12-29 12:00:03 | DS-DEV-725 | 可入库 | 系统线拒收回执（DS-DEV-725），A 类审计件 | `git add -- orchestrator/v1/state/rejected_DS-DEV-725.json` |
| 54 | `orchestrator/v1/state/rejected_DS-DEV-727.json` | 670 | 2026-12-29 17:10:04 | DS-DEV-727 | 可入库 | 系统线拒收回执（DS-DEV-727），A 类审计件 | `git add -- orchestrator/v1/state/rejected_DS-DEV-727.json` |
| 55 | `orchestrator/v1/state/rejected_DS-DEV-729.json` | 670 | 2026-12-29 17:35:04 | DS-DEV-729 | 可入库 | 系统线拒收回执（DS-DEV-729），A 类审计件 | `git add -- orchestrator/v1/state/rejected_DS-DEV-729.json` |
| 56 | `orchestrator/v1/state/rejected_DS-DEV-731.json` | 655 | 2026-12-29 20:20:03 | DS-DEV-731 | 可入库 | 系统线拒收回执（DS-DEV-731），A 类审计件 | `git add -- orchestrator/v1/state/rejected_DS-DEV-731.json` |
| 57 | `orchestrator/v1/state/rejected_DS-DEV-732.json` | 655 | 2026-12-29 20:50:04 | DS-DEV-732 | 可入库 | 系统线拒收回执（DS-DEV-732），A 类审计件 | `git add -- orchestrator/v1/state/rejected_DS-DEV-732.json` |
| 58 | `orchestrator/v1/state/rejected_DS-DEV-739.json` | 846 | 2026-12-31 02:25:04 | DS-DEV-739 | 可入库 | 系统线拒收回执（DS-DEV-739），A 类审计件 | `git add -- orchestrator/v1/state/rejected_DS-DEV-739.json` |
| 59 | `orchestrator/v1/state/rejected_DS-DEV-747.json` | 906 | 2027-01-01 20:35:04 | DS-DEV-747 | 可入库 | 系统线拒收回执（DS-DEV-747），A 类审计件 | `git add -- orchestrator/v1/state/rejected_DS-DEV-747.json` |
| 60 | `orchestrator/v1/state/rejected_DS-DEV-748.json` | 704 | 2027-01-01 21:05:03 | DS-DEV-748 | 可入库 | 系统线拒收回执（DS-DEV-748），A 类审计件 | `git add -- orchestrator/v1/state/rejected_DS-DEV-748.json` |
| 61 | `orchestrator/v1/state/rejected_DS-QA-365.json` | 648 | 2026-12-29 20:20:04 | DS-QA-365 | 可入库 | 系统线拒收回执（DS-QA-365），A 类审计件 | `git add -- orchestrator/v1/state/rejected_DS-QA-365.json` |
| 62 | `orchestrator/v1/state/rejected_DS-QA-367.json` | 648 | 2026-12-29 23:15:04 | DS-QA-367 | 可入库 | 系统线拒收回执（DS-QA-367），A 类审计件 | `git add -- orchestrator/v1/state/rejected_DS-QA-367.json` |
| 63 | `orchestrator/v1/state/rejected_DS-QA-371.json` | 648 | 2026-12-30 11:50:03 | DS-QA-371 | 可入库 | 系统线拒收回执（DS-QA-371），A 类审计件 | `git add -- orchestrator/v1/state/rejected_DS-QA-371.json` |
| 64 | `orchestrator/v1/state/rejected_DS-QA-378.json` | 648 | 2026-12-31 01:55:04 | DS-QA-378 | 可入库 | 系统线拒收回执（DS-QA-378），A 类审计件 | `git add -- orchestrator/v1/state/rejected_DS-QA-378.json` |
| 65 | `orchestrator/v1/state/rejected_DS-QA-379.json` | 648 | 2026-12-31 02:50:02 | DS-QA-379 | 可入库 | 系统线拒收回执（DS-QA-379），A 类审计件 | `git add -- orchestrator/v1/state/rejected_DS-QA-379.json` |
| 66 | `orchestrator/v1/state/rejected_DS-QA-391.json` | 696 | 2027-01-01 21:45:03 | DS-QA-391 | 可入库 | 系统线拒收回执（DS-QA-391），A 类审计件 | `git add -- orchestrator/v1/state/rejected_DS-QA-391.json` |
| 67 | `orchestrator/v1/state/todo/R11_DS-DEV-750.md` | 362 | 2027-01-02 00:33:03 | DS-DEV-750 | 可入库 | 系统线流转审计件（交付/派单/patch） | `git add -- orchestrator/v1/state/todo/R11_DS-DEV-750.md` |
| 68 | `orchestrator/v1/tasks/check/DS-DE-302.json` | 640 | 2027-01-02 01:35:03 | DS-DE-302 | 可入库 | 当前 check 阶段任务卡（DS-DE-302），系统线状态件 | `git add -- orchestrator/v1/tasks/check/DS-DE-302.json` |
| 69 | `orchestrator/v1/tasks/check/DS-DEV-751.json` | 635 | 2027-01-02 01:35:03 | DS-DEV-751 | 可入库 | 当前 check 阶段任务卡（DS-DEV-751），系统线状态件 | `git add -- orchestrator/v1/tasks/check/DS-DEV-751.json` |
| 70 | `orchestrator/v1/tasks/check/DS-DEV-752.json` | 630 | 2027-01-02 01:35:04 | DS-DEV-752 | 可入库 | 当前 check 阶段任务卡（DS-DEV-752），系统线状态件 | `git add -- orchestrator/v1/tasks/check/DS-DEV-752.json` |
| 71 | `orchestrator/v1/tasks/done/DS-DEV-725.json` | 2714 | 2027-01-02 01:36:08 | DS-DEV-725 | 可入库 | 已完成任务卡（DS-DEV-725），系统线状态件 | `git add -- orchestrator/v1/tasks/done/DS-DEV-725.json` |
| 72 | `orchestrator/v1/tasks/done/DS-DEV-726.json` | 1770 | 2027-01-02 01:36:09 | DS-DEV-726 | 可入库 | 已完成任务卡（DS-DEV-726），系统线状态件 | `git add -- orchestrator/v1/tasks/done/DS-DEV-726.json` |
| 73 | `orchestrator/v1/tasks/done/DS-DEV-729.json` | 918 | 2027-01-02 01:36:10 | DS-DEV-729 | 可入库 | 已完成任务卡（DS-DEV-729），系统线状态件 | `git add -- orchestrator/v1/tasks/done/DS-DEV-729.json` |
| 74 | `orchestrator/v1/tasks/done/DS-DEV-730.json` | 1496 | 2027-01-02 01:36:10 | DS-DEV-730 | 可入库 | 已完成任务卡（DS-DEV-730），系统线状态件 | `git add -- orchestrator/v1/tasks/done/DS-DEV-730.json` |
| 75 | `orchestrator/v1/tasks/done/DS-DEV-731.json` | 889 | 2027-01-02 01:36:10 | DS-DEV-731 | 可入库 | 已完成任务卡（DS-DEV-731），系统线状态件 | `git add -- orchestrator/v1/tasks/done/DS-DEV-731.json` |
| 76 | `orchestrator/v1/tasks/done/DS-DEV-732.json` | 3204 | 2027-01-02 01:36:10 | DS-DEV-732 | 可入库 | 已完成任务卡（DS-DEV-732），系统线状态件 | `git add -- orchestrator/v1/tasks/done/DS-DEV-732.json` |
| 77 | `orchestrator/v1/tasks/done/DS-DEV-733.json` | 4118 | 2027-01-02 01:36:11 | DS-DEV-733 | 可入库 | 已完成任务卡（DS-DEV-733），系统线状态件 | `git add -- orchestrator/v1/tasks/done/DS-DEV-733.json` |
| 78 | `orchestrator/v1/tasks/done/DS-DEV-735.json` | 4586 | 2027-01-02 01:36:11 | DS-DEV-735 | 可入库 | 已完成任务卡（DS-DEV-735），系统线状态件 | `git add -- orchestrator/v1/tasks/done/DS-DEV-735.json` |
| 79 | `orchestrator/v1/tasks/done/DS-QA-364.json` | 1573 | 2027-01-02 01:36:34 | DS-QA-364 | 可入库 | 已完成任务卡（DS-QA-364），系统线状态件 | `git add -- orchestrator/v1/tasks/done/DS-QA-364.json` |
| 80 | `orchestrator/v1/tasks/done/DS-QA-365.json` | 745 | 2027-01-02 01:36:35 | DS-QA-365 | 可入库 | 已完成任务卡（DS-QA-365），系统线状态件 | `git add -- orchestrator/v1/tasks/done/DS-QA-365.json` |
| 81 | `orchestrator/v1/tasks/done/DS-QA-366.json` | 1085 | 2027-01-02 01:36:35 | DS-QA-366 | 可入库 | 已完成任务卡（DS-QA-366），系统线状态件 | `git add -- orchestrator/v1/tasks/done/DS-QA-366.json` |
| 82 | `orchestrator/v1/tasks/done/DS-QA-367.json` | 771 | 2027-01-02 01:36:35 | DS-QA-367 | 可入库 | 已完成任务卡（DS-QA-367），系统线状态件 | `git add -- orchestrator/v1/tasks/done/DS-QA-367.json` |
| 83 | `orchestrator/v1/tasks/done/DS-QA-370.json` | 2190 | 2027-01-02 01:36:36 | DS-QA-370 | 可入库 | 已完成任务卡（DS-QA-370），系统线状态件 | `git add -- orchestrator/v1/tasks/done/DS-QA-370.json` |
| 84 | `orchestrator/v1/tasks/done/DS-QA-371.json` | 1892 | 2027-01-02 01:36:36 | DS-QA-371 | 可入库 | 已完成任务卡（DS-QA-371），系统线状态件 | `git add -- orchestrator/v1/tasks/done/DS-QA-371.json` |
| 85 | `orchestrator/v1/tasks/rejected/DONE_DS-DE-300.md` | 251 | 2027-01-01 11:41:51 | DS-DE-300 | 可入库 | 被退回任务回执（DS-DE-300），系统线状态件 | `git add -- orchestrator/v1/tasks/rejected/DONE_DS-DE-300.md` |
| 86 | `orchestrator/v1/tasks/rejected/DONE_DS-DEV-725.md` | 220 | 2026-12-29 11:57:35 | DS-DEV-725 | 可入库 | 被退回任务回执（DS-DEV-725），系统线状态件 | `git add -- orchestrator/v1/tasks/rejected/DONE_DS-DEV-725.md` |
| 87 | `orchestrator/v1/tasks/rejected/DONE_DS-DEV-726.md` | 216 | 2026-12-29 10:34:45 | DS-DEV-726 | 可入库 | 被退回任务回执（DS-DEV-726），系统线状态件 | `git add -- orchestrator/v1/tasks/rejected/DONE_DS-DEV-726.md` |
| 88 | `orchestrator/v1/tasks/rejected/DONE_DS-DEV-727.md` | 220 | 2026-12-29 16:05:23 | DS-DEV-727 | 可入库 | 被退回任务回执（DS-DEV-727），系统线状态件 | `git add -- orchestrator/v1/tasks/rejected/DONE_DS-DEV-727.md` |
| 89 | `orchestrator/v1/tasks/rejected/DONE_DS-DEV-729.md` | 220 | 2026-12-29 17:29:30 | DS-DEV-729 | 可入库 | 被退回任务回执（DS-DEV-729），系统线状态件 | `git add -- orchestrator/v1/tasks/rejected/DONE_DS-DEV-729.md` |
| 90 | `orchestrator/v1/tasks/rejected/DONE_DS-DEV-731.md` | 220 | 2026-12-29 20:15:37 | DS-DEV-731 | 可入库 | 被退回任务回执（DS-DEV-731），系统线状态件 | `git add -- orchestrator/v1/tasks/rejected/DONE_DS-DEV-731.md` |
| 91 | `orchestrator/v1/tasks/rejected/DONE_DS-DEV-732.md` | 220 | 2026-12-29 20:48:19 | DS-DEV-732 | 可入库 | 被退回任务回执（DS-DEV-732），系统线状态件 | `git add -- orchestrator/v1/tasks/rejected/DONE_DS-DEV-732.md` |
| 92 | `orchestrator/v1/tasks/rejected/DONE_DS-DEV-739.md` | 220 | 2026-12-31 00:45:05 | DS-DEV-739 | 可入库 | 被退回任务回执（DS-DEV-739），系统线状态件 | `git add -- orchestrator/v1/tasks/rejected/DONE_DS-DEV-739.md` |
| 93 | `orchestrator/v1/tasks/rejected/DONE_DS-DEV-747.md` | 247 | 2027-01-01 18:45:04 | DS-DEV-747 | 可入库 | 被退回任务回执（DS-DEV-747），系统线状态件 | `git add -- orchestrator/v1/tasks/rejected/DONE_DS-DEV-747.md` |
| 94 | `orchestrator/v1/tasks/rejected/DONE_DS-QA-363.md` | 217 | 2026-12-29 11:00:30 | DS-QA-363 | 可入库 | 被退回任务回执（DS-QA-363），系统线状态件 | `git add -- orchestrator/v1/tasks/rejected/DONE_DS-QA-363.md` |
| 95 | `orchestrator/v1/tasks/rejected/DONE_DS-QA-364.md` | 217 | 2026-12-29 11:10:42 | DS-QA-364 | 可入库 | 被退回任务回执（DS-QA-364），系统线状态件 | `git add -- orchestrator/v1/tasks/rejected/DONE_DS-QA-364.md` |
| 96 | `orchestrator/v1/tasks/rejected/DONE_DS-QA-365.md` | 217 | 2026-12-29 20:20:02 | DS-QA-365 | 可入库 | 被退回任务回执（DS-QA-365），系统线状态件 | `git add -- orchestrator/v1/tasks/rejected/DONE_DS-QA-365.md` |
| 97 | `orchestrator/v1/tasks/rejected/DONE_DS-QA-367.md` | 217 | 2026-12-29 23:10:35 | DS-QA-367 | 可入库 | 被退回任务回执（DS-QA-367），系统线状态件 | `git add -- orchestrator/v1/tasks/rejected/DONE_DS-QA-367.md` |
| 98 | `orchestrator/v1/tasks/rejected/DONE_DS-QA-369.md` | 217 | 2026-12-30 11:42:44 | DS-QA-369 | 可入库 | 被退回任务回执（DS-QA-369），系统线状态件 | `git add -- orchestrator/v1/tasks/rejected/DONE_DS-QA-369.md` |
| 99 | `虚拟团队/流转/patch-DS-DE-301-freshness-update超时根因诊断.patch` | 22028 | 2027-01-02 01:35:11 | DS-DE-301 | 可入库 | 系统线流转审计件（交付/派单/patch） | `git add -- 虚拟团队/流转/patch-DS-DE-301-freshness-update超时根因诊断.patch` |
| 100 | `虚拟团队/流转/patch-DS-DEV-750-todoR11滞留治理.patch` | 20987 | 2027-01-02 00:25:31 | DS-DEV-750 | 可入库 | 系统线流转审计件（交付/派单/patch） | `git add -- 虚拟团队/流转/patch-DS-DEV-750-todoR11滞留治理.patch` |
| 101 | `虚拟团队/流转/交付-DS-DE-301-freshness-update超时根因诊断-数据工程.md` | 21076 | 2027-01-02 01:35:16 | DS-DE-301 | 可入库 | 系统线流转审计件（交付/派单/patch） | `git add -- 虚拟团队/流转/交付-DS-DE-301-freshness-update超时根因诊断-数据工程.md` |
| 102 | `虚拟团队/流转/交付-DS-DEV-742-qa唤醒链模型切CodeBuddy内置DeepSeek到期回落magpie-开发.md` | 12479 | 2026-12-31 16:22:41 | DS-DEV-742 | 可入库 | 系统线流转审计件（交付/派单/patch） | `git add -- 虚拟团队/流转/交付-DS-DEV-742-qa唤醒链模型切CodeBuddy内置DeepSeek到期回落magpie-开发.md` |
| 103 | `虚拟团队/流转/交付-DS-DEV-750-todoR11滞留治理-开发.md` | 9382 | 2027-01-02 00:26:48 | DS-DEV-750 | 可入库 | 系统线流转审计件（交付/派单/patch） | `git add -- 虚拟团队/流转/交付-DS-DEV-750-todoR11滞留治理-开发.md` |
| 104 | `虚拟团队/流转/粗评-DS-DE-301-freshness-update超时根因诊断-PM.md` | 5910 | 2027-01-02 01:35:40 | DS-DE-301 | 可入库 | 系统线流转审计件（交付/派单/patch） | `git add -- 虚拟团队/流转/粗评-DS-DE-301-freshness-update超时根因诊断-PM.md` |

### 2.2 应归档（181 条 / 10,447,935 bytes）

| # | 路径 | 大小(B) | mtime | 单号线索 | 桶 | 理由 | 建议 |
|---|---|---|---|---|---|---|---|
| 1 | `orchestrator/v1/state/hold/_resolved/DS-DE-301_resolved_latest.md` | 347 | 2027-01-02 01:35:05 | DS-DE-301 | 应归档 | 历史已解决挂起件（state/hold/_resolved/） | `移归档目录（人工裁定）` |
| 2 | `orchestrator/v1/state/hold/_resolved/DS-DE-302_resolved_latest.md` | 286 | 2027-01-02 01:30:04 | DS-DE-302 | 应归档 | 历史已解决挂起件（state/hold/_resolved/） | `移归档目录（人工裁定）` |
| 3 | `orchestrator/v1/state/hold/_resolved/DS-DEV-725_resolved_latest.md` | 4534 | 2026-12-30 17:10:05 | DS-DEV-725 | 应归档 | 历史已解决挂起件（state/hold/_resolved/） | `移归档目录（人工裁定）` |
| 4 | `orchestrator/v1/state/hold/_resolved/DS-DEV-726_resolved_latest.md` | 345 | 2026-12-29 19:35:06 | DS-DEV-726 | 应归档 | 历史已解决挂起件（state/hold/_resolved/） | `移归档目录（人工裁定）` |
| 5 | `orchestrator/v1/state/hold/_resolved/DS-DEV-728_resolved_latest.md` | 349 | 2026-12-30 11:57:50 | DS-DEV-728 | 应归档 | 历史已解决挂起件（state/hold/_resolved/） | `移归档目录（人工裁定）` |
| 6 | `orchestrator/v1/state/hold/_resolved/DS-DEV-729_resolved_latest.md` | 3399 | 2026-12-29 22:30:05 | DS-DEV-729 | 应归档 | 历史已解决挂起件（state/hold/_resolved/） | `移归档目录（人工裁定）` |
| 7 | `orchestrator/v1/state/hold/_resolved/DS-DEV-730_resolved_latest.md` | 285 | 2026-12-29 22:30:25 | DS-DEV-730 | 应归档 | 历史已解决挂起件（state/hold/_resolved/） | `移归档目录（人工裁定）` |
| 8 | `orchestrator/v1/state/hold/_resolved/DS-DEV-731_resolved_latest.md` | 3764 | 2026-12-30 00:10:05 | DS-DEV-731 | 应归档 | 历史已解决挂起件（state/hold/_resolved/） | `移归档目录（人工裁定）` |
| 9 | `orchestrator/v1/state/hold/_resolved/DS-DEV-732_resolved_latest.md` | 349 | 2026-12-30 12:08:38 | DS-DEV-732 | 应归档 | 历史已解决挂起件（state/hold/_resolved/） | `移归档目录（人工裁定）` |
| 10 | `orchestrator/v1/state/hold/_resolved/DS-DEV-733_resolved_latest.md` | 5699 | 2026-12-30 21:45:06 | DS-DEV-733 | 应归档 | 历史已解决挂起件（state/hold/_resolved/） | `移归档目录（人工裁定）` |
| 11 | `orchestrator/v1/state/hold/_resolved/DS-DEV-734_resolved_latest.md` | 5840 | 2026-12-30 18:05:04 | DS-DEV-734 | 应归档 | 历史已解决挂起件（state/hold/_resolved/） | `移归档目录（人工裁定）` |
| 12 | `orchestrator/v1/state/hold/_resolved/DS-DEV-735_resolved_latest.md` | 285 | 2026-12-30 17:10:56 | DS-DEV-735 | 应归档 | 历史已解决挂起件（state/hold/_resolved/） | `移归档目录（人工裁定）` |
| 13 | `orchestrator/v1/state/hold/_resolved/DS-DEV-737_resolved_latest.md` | 5065 | 2026-12-30 17:15:05 | DS-DEV-737 | 应归档 | 历史已解决挂起件（state/hold/_resolved/） | `移归档目录（人工裁定）` |
| 14 | `orchestrator/v1/state/hold/_resolved/DS-DEV-742_resolved_latest.md` | 287 | 2026-12-31 16:20:03 | DS-DEV-742 | 应归档 | 历史已解决挂起件（state/hold/_resolved/） | `移归档目录（人工裁定）` |
| 15 | `orchestrator/v1/state/hold/_resolved/DS-DEV-750_resolved_latest.md` | 285 | 2027-01-02 01:30:06 | DS-DEV-750 | 应归档 | 历史已解决挂起件（state/hold/_resolved/） | `移归档目录（人工裁定）` |
| 16 | `orchestrator/v1/state/hold/_resolved/DS-DEV-751_resolved_latest.md` | 287 | 2027-01-02 01:30:04 | DS-DEV-751 | 应归档 | 历史已解决挂起件（state/hold/_resolved/） | `移归档目录（人工裁定）` |
| 17 | `orchestrator/v1/state/hold/_resolved/DS-DEV-752_resolved_latest.md` | 287 | 2027-01-02 01:30:04 | DS-DEV-752 | 应归档 | 历史已解决挂起件（state/hold/_resolved/） | `移归档目录（人工裁定）` |
| 18 | `orchestrator/v1/state/hold/_resolved/DS-QA-363_resolved_latest.md` | 3181 | 2026-12-30 17:10:02 | DS-QA-363 | 应归档 | 历史已解决挂起件（state/hold/_resolved/） | `移归档目录（人工裁定）` |
| 19 | `orchestrator/v1/state/hold/_resolved/DS-QA-364_resolved_latest.md` | 344 | 2026-12-29 19:36:13 | DS-QA-364 | 应归档 | 历史已解决挂起件（state/hold/_resolved/） | `移归档目录（人工裁定）` |
| 20 | `orchestrator/v1/state/hold/_resolved/DS-QA-365_resolved_latest.md` | 286 | 2026-12-29 22:30:03 | DS-QA-365 | 应归档 | 历史已解决挂起件（state/hold/_resolved/） | `移归档目录（人工裁定）` |
| 21 | `orchestrator/v1/state/hold/_resolved/DS-QA-366_resolved_latest.md` | 347 | 2026-12-29 22:35:05 | DS-QA-366 | 应归档 | 历史已解决挂起件（state/hold/_resolved/） | `移归档目录（人工裁定）` |
| 22 | `orchestrator/v1/state/hold/_resolved/DS-QA-367_resolved_latest.md` | 2571 | 2026-12-30 00:12:52 | DS-QA-367 | 应归档 | 历史已解决挂起件（state/hold/_resolved/） | `移归档目录（人工裁定）` |
| 23 | `orchestrator/v1/state/hold/_resolved/DS-QA-368_resolved_latest.md` | 2178 | 2026-12-31 13:46:18 | DS-QA-368 | 应归档 | 历史已解决挂起件（state/hold/_resolved/） | `移归档目录（人工裁定）` |
| 24 | `orchestrator/v1/state/hold/_resolved/DS-QA-369_resolved_latest.md` | 286 | 2026-12-30 11:45:04 | DS-QA-369 | 应归档 | 历史已解决挂起件（state/hold/_resolved/） | `移归档目录（人工裁定）` |
| 25 | `orchestrator/v1/state/hold/_resolved/DS-QA-370_resolved_latest.md` | 3019 | 2026-12-30 11:51:13 | DS-QA-370 | 应归档 | 历史已解决挂起件（state/hold/_resolved/） | `移归档目录（人工裁定）` |
| 26 | `orchestrator/v1/state/hold/_resolved/DS-QA-371_resolved_latest.md` | 284 | 2026-12-30 12:06:00 | DS-QA-371 | 应归档 | 历史已解决挂起件（state/hold/_resolved/） | `移归档目录（人工裁定）` |
| 27 | `orchestrator/v1/state/hold/_resolved/DS-QA-387_resolved_latest.md` | 3101 | 2027-01-01 18:41:31 | DS-QA-387 | 应归档 | 历史已解决挂起件（state/hold/_resolved/） | `移归档目录（人工裁定）` |
| 28 | `orchestrator/v1/state/hold/_resolved/DS-QA-388_resolved_latest.md` | 348 | 2027-01-01 20:30:04 | DS-QA-388 | 应归档 | 历史已解决挂起件（state/hold/_resolved/） | `移归档目录（人工裁定）` |
| 29 | `orchestrator/v1/state/hold/_resolved/DS-QA-393_resolved_latest.md` | 286 | 2027-01-02 01:30:05 | DS-QA-393 | 应归档 | 历史已解决挂起件（state/hold/_resolved/） | `移归档目录（人工裁定）` |
| 30 | `orchestrator/v1/state/receipts/DONE_DS-DE-300_20270101060003.md` | 239 | 2027-01-01 13:57:49 | DS-DE-300 | 应归档 | 主回执之外的时间戳历史副本（stage/created_at 已被主回执取代） | `移归档目录（人工裁定）` |
| 31 | `orchestrator/v1/state/receipts/DONE_DS-DE-300_20270101072003.md` | 239 | 2027-01-01 15:17:27 | DS-DE-300 | 应归档 | 主回执之外的时间戳历史副本（stage/created_at 已被主回执取代） | `移归档目录（人工裁定）` |
| 32 | `orchestrator/v1/state/receipts/DONE_DS-DEV-727_20261230143003.md` | 216 | 2026-12-30 22:25:55 | DS-DEV-727 | 应归档 | 主回执之外的时间戳历史副本（stage/created_at 已被主回执取代） | `移归档目录（人工裁定）` |
| 33 | `orchestrator/v1/state/receipts/DONE_DS-DEV-728_20261230024503.md` | 216 | 2026-12-30 10:44:05 | DS-DEV-728 | 应归档 | 主回执之外的时间戳历史副本（stage/created_at 已被主回执取代） | `移归档目录（人工裁定）` |
| 34 | `orchestrator/v1/state/receipts/DONE_DS-DEV-734_20261230052004.md` | 216 | 2026-12-30 13:17:47 | DS-DEV-734 | 应归档 | 主回执之外的时间戳历史副本（stage/created_at 已被主回执取代） | `移归档目录（人工裁定）` |
| 35 | `orchestrator/v1/state/receipts/DONE_DS-DEV-737_20261230084502.md` | 216 | 2026-12-30 16:42:31 | DS-DEV-737 | 应归档 | 主回执之外的时间戳历史副本（stage/created_at 已被主回执取代） | `移归档目录（人工裁定）` |
| 36 | `orchestrator/v1/state/receipts/DONE_DS-DEV-746_20270101094004.md` | 243 | 2027-01-01 17:36:42 | DS-DEV-746 | 应归档 | 主回执之外的时间戳历史副本（stage/created_at 已被主回执取代） | `移归档目录（人工裁定）` |
| 37 | `orchestrator/v1/state/receipts/DONE_DS-DEV-747_20270101111003.md` | 243 | 2027-01-01 19:08:57 | DS-DEV-747 | 应归档 | 主回执之外的时间戳历史副本（stage/created_at 已被主回执取代） | `移归档目录（人工裁定）` |
| 38 | `orchestrator/v1/state/receipts/DONE_DS-DEV-747_20270101112752.md` | 243 | 2027-01-01 19:27:16 | DS-DEV-747 | 应归档 | 主回执之外的时间戳历史副本（stage/created_at 已被主回执取代） | `移归档目录（人工裁定）` |
| 39 | `orchestrator/v1/state/receipts/DONE_DS-QA-378_20261231015002.md` | 213 | 2026-12-31 09:48:00 | DS-QA-378 | 应归档 | 主回执之外的时间戳历史副本（stage/created_at 已被主回执取代） | `移归档目录（人工裁定）` |
| 40 | `orchestrator/v1/state/receipts/DONE_DS-QA-379_20261231032503.md` | 213 | 2026-12-31 11:21:01 | DS-QA-379 | 应归档 | 主回执之外的时间戳历史副本（stage/created_at 已被主回执取代） | `移归档目录（人工裁定）` |
| 41 | `orchestrator/v1/state/todo/_done/R11_DS-AR-071.md` | 360 | 2026-12-08 14:21:36 | DS-AR-071 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 42 | `orchestrator/v1/state/todo/_done/R11_DS-DE-270.md` | 652 | 2026-12-05 14:34:12 | DS-DE-270 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 43 | `orchestrator/v1/state/todo/_done/R11_DS-DE-271.md` | 652 | 2026-12-05 15:06:04 | DS-DE-271 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 44 | `orchestrator/v1/state/todo/_done/R11_DS-DE-272.md` | 1109 | 2026-12-05 18:26:08 | DS-DE-272 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 45 | `orchestrator/v1/state/todo/_done/R11_DS-DE-273.md` | 1287 | 2026-12-05 18:54:11 | DS-DE-273 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 46 | `orchestrator/v1/state/todo/_done/R11_DS-DE-274.md` | 1577 | 2026-12-05 20:34:47 | DS-DE-274 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 47 | `orchestrator/v1/state/todo/_done/R11_DS-DE-275.md` | 1486 | 2026-12-06 01:27:36 | DS-DE-275 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 48 | `orchestrator/v1/state/todo/_done/R11_DS-DE-277.md` | 1220 | 2026-12-06 12:09:03 | DS-DE-277 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 49 | `orchestrator/v1/state/todo/_done/R11_DS-DE-279.md` | 1007 | 2026-12-06 16:53:20 | DS-DE-279 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 50 | `orchestrator/v1/state/todo/_done/R11_DS-DE-280.md` | 1047 | 2026-12-06 16:53:20 | DS-DE-280 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 51 | `orchestrator/v1/state/todo/_done/R11_DS-DE-281.md` | 1307 | 2026-12-06 19:27:37 | DS-DE-281 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 52 | `orchestrator/v1/state/todo/_done/R11_DS-DE-282.md` | 1618 | 2026-12-06 19:27:37 | DS-DE-282 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 53 | `orchestrator/v1/state/todo/_done/R11_DS-DE-283.md` | 1351 | 2026-12-06 19:27:37 | DS-DE-283 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 54 | `orchestrator/v1/state/todo/_done/R11_DS-DE-284.md` | 1698 | 2026-12-06 20:01:19 | DS-DE-284 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 55 | `orchestrator/v1/state/todo/_done/R11_DS-DE-285.md` | 1500 | 2026-12-06 23:55:49 | DS-DE-285 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 56 | `orchestrator/v1/state/todo/_done/R11_DS-DE-286.md` | 1701 | 2026-12-06 23:55:50 | DS-DE-286 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 57 | `orchestrator/v1/state/todo/_done/R11_DS-DE-287.md` | 554 | 2026-12-08 12:38:26 | DS-DE-287 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 58 | `orchestrator/v1/state/todo/_done/R11_DS-DE-293.md` | 360 | 2026-12-10 18:14:41 | DS-DE-293 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 59 | `orchestrator/v1/state/todo/_done/R11_DS-DE-300.md` | 360 | 2027-01-01 15:28:06 | DS-DE-300 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 60 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-057.md` | 1619 | 2026-12-05 19:13:29 | DS-DEV-057 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 61 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-058.md` | 1524 | 2026-12-05 21:08:47 | DS-DEV-058 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 62 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-061.md` | 1286 | 2026-12-06 00:38:39 | DS-DEV-061 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 63 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-062.md` | 1450 | 2026-12-06 01:29:38 | DS-DEV-062 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 64 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-063.md` | 1148 | 2026-12-06 09:22:57 | DS-DEV-063 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 65 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-064.md` | 1281 | 2026-12-06 09:42:29 | DS-DEV-064 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 66 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-065.md` | 1171 | 2026-12-06 09:22:57 | DS-DEV-065 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 67 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-066.md` | 1190 | 2026-12-06 09:22:57 | DS-DEV-066 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 68 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-067.md` | 1148 | 2026-12-06 12:28:18 | DS-DEV-067 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 69 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-068.md` | 1136 | 2026-12-06 12:28:18 | DS-DEV-068 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 70 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-069.md` | 995 | 2026-12-06 13:23:13 | DS-DEV-069 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 71 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-070.md` | 998 | 2026-12-06 13:23:13 | DS-DEV-070 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 72 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-071.md` | 1489 | 2026-12-06 20:36:05 | DS-DEV-071 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 73 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-072.md` | 2038 | 2026-12-07 06:59:28 | DS-DEV-072 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 74 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-073.md` | 1298 | 2026-12-07 11:02:45 | DS-DEV-073 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 75 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-074.md` | 1814 | 2026-12-07 14:31:47 | DS-DEV-074 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 76 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-075.md` | 1465 | 2026-12-07 15:25:48 | DS-DEV-075 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 77 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-076.md` | 1897 | 2026-12-07 17:29:09 | DS-DEV-076 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 78 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-077.md` | 362 | 2026-12-08 12:43:23 | DS-DEV-077 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 79 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-078.md` | 362 | 2026-12-08 13:20:56 | DS-DEV-078 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 80 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-079.md` | 362 | 2026-12-08 14:14:29 | DS-DEV-079 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 81 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-080.md` | 362 | 2026-12-08 13:56:51 | DS-DEV-080 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 82 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-081.md` | 362 | 2026-12-08 14:25:27 | DS-DEV-081 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 83 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-083.md` | 362 | 2026-12-08 15:44:37 | DS-DEV-083 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 84 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-084.md` | 362 | 2026-12-08 16:33:46 | DS-DEV-084 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 85 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-086.md` | 362 | 2026-12-08 22:30:08 | DS-DEV-086 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 86 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-086R.md` | 2251 | 2026-12-09 11:49:35 | DS-DEV-086 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 87 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-289.md` | 362 | 2026-12-10 19:11:32 | DS-DEV-289 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 88 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-314.md` | 362 | 2026-12-22 19:24:42 | DS-DEV-314 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 89 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-316.md` | 362 | 2026-12-13 21:29:05 | DS-DEV-316 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 90 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-318.md` | 362 | 2026-12-20 13:15:44 | DS-DEV-318 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 91 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-324.md` | 364 | 2026-12-14 09:38:59 | DS-DEV-324 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 92 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-325.md` | 364 | 2026-12-14 09:38:59 | DS-DEV-325 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 93 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-336.md` | 362 | 2026-12-20 13:15:44 | DS-DEV-336 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 94 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-340.md` | 362 | 2026-12-20 13:15:44 | DS-DEV-340 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 95 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-341.md` | 362 | 2026-12-20 13:15:44 | DS-DEV-341 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 96 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-344.md` | 362 | 2026-12-20 13:15:44 | DS-DEV-344 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 97 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-353.md` | 362 | 2026-12-22 19:55:47 | DS-DEV-353 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 98 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-354.md` | 362 | 2026-12-22 17:24:10 | DS-DEV-354 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 99 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-355.md` | 362 | 2026-12-22 19:47:22 | DS-DEV-355 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 100 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-356.md` | 362 | 2026-12-23 13:40:23 | DS-DEV-356 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 101 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-357.md` | 362 | 2026-12-24 11:33:15 | DS-DEV-357 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 102 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-359.md` | 362 | 2026-12-24 20:39:57 | DS-DEV-359 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 103 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-360.md` | 362 | 2026-12-24 20:39:57 | DS-DEV-360 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 104 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-361.md` | 362 | 2026-12-26 21:56:31 | DS-DEV-361 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 105 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-362.md` | 362 | 2026-12-25 23:24:50 | DS-DEV-362 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 106 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-725.md` | 362 | 2026-12-30 17:07:21 | DS-DEV-725 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 107 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-726.md` | 362 | 2026-12-29 19:36:03 | DS-DEV-726 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 108 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-727.md` | 362 | 2026-12-30 23:51:37 | DS-DEV-727 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 109 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-728.md` | 362 | 2026-12-30 11:35:52 | DS-DEV-728 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 110 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-730.md` | 362 | 2026-12-29 20:40:30 | DS-DEV-730 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 111 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-732.md` | 362 | 2026-12-30 11:43:02 | DS-DEV-732 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 112 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-733.md` | 362 | 2026-12-30 19:43:38 | DS-DEV-733 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 113 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-734.md` | 362 | 2026-12-30 18:02:58 | DS-DEV-734 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 114 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-735.md` | 362 | 2026-12-30 16:10:21 | DS-DEV-735 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 115 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-737.md` | 362 | 2026-12-30 17:14:24 | DS-DEV-737 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 116 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-739.md` | 362 | 2026-12-31 02:24:21 | DS-DEV-739 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 117 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-740.md` | 362 | 2026-12-30 23:51:36 | DS-DEV-740 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 118 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-741.md` | 362 | 2026-12-31 12:57:33 | DS-DEV-741 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 119 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-746.md` | 362 | 2027-01-01 18:01:46 | DS-DEV-746 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 120 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-747.md` | 362 | 2027-01-01 20:34:05 | DS-DEV-747 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 121 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-748.md` | 362 | 2027-01-01 21:36:54 | DS-DEV-748 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 122 | `orchestrator/v1/state/todo/_done/R11_DS-DEV-749.md` | 362 | 2027-01-02 00:23:54 | DS-DEV-749 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 123 | `orchestrator/v1/state/todo/_done/sweep_manifest_20270102-002337.json` | 21198 | 2027-01-02 00:23:37 | DS-AR-071 | 应归档 | R11 待办历史轮次输出（state/todo/_done/） | `移归档目录（人工裁定）` |
| 124 | `orchestrator/v1/tasks/archive/DS-DE-300_20270101055139.json` | 749 | 2027-01-01 13:51:34 | DS-DE-300 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 125 | `orchestrator/v1/tasks/archive/DS-DE-300_20270101062136.json` | 2136 | 2027-01-01 14:21:36 | DS-DE-300 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 126 | `orchestrator/v1/tasks/archive/DS-DE-300_20270101072707.json` | 3483 | 2027-01-01 15:25:03 | DS-DE-300 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 127 | `orchestrator/v1/tasks/archive/DS-DE-300_20270101072728.json` | 3808 | 2027-01-01 15:27:07 | DS-DE-300 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 128 | `orchestrator/v1/tasks/archive/DS-DE-301_20270101173331.json` | 763 | 2027-01-02 01:30:03 | DS-DE-301 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 129 | `orchestrator/v1/tasks/archive/DS-DE-301_20270101173650.json` | 1196 | 2027-01-02 01:35:05 | DS-DE-301 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 130 | `orchestrator/v1/tasks/archive/DS-DEV-725_20261230090715.json` | 760 | 2026-12-30 17:05:03 | DS-DEV-725 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 131 | `orchestrator/v1/tasks/archive/DS-DEV-725_20261230090721.json` | 1062 | 2026-12-30 17:07:15 | DS-DEV-725 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 132 | `orchestrator/v1/tasks/archive/DS-DEV-726_20261229085943.json` | 777 | 2026-12-29 16:59:35 | DS-DEV-726 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 133 | `orchestrator/v1/tasks/archive/DS-DEV-726_20261229085946.json` | 1111 | 2026-12-29 16:59:43 | DS-DEV-726 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 134 | `orchestrator/v1/tasks/archive/DS-DEV-728_20261230033123.json` | 1956 | 2026-12-30 11:30:04 | DS-DEV-728 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 135 | `orchestrator/v1/tasks/archive/DS-DEV-728_20261230033211.json` | 2362 | 2026-12-30 11:31:23 | DS-DEV-728 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 136 | `orchestrator/v1/tasks/archive/DS-DEV-730_20261229124030.json` | 969 | 2026-12-29 20:40:30 | DS-DEV-730 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 137 | `orchestrator/v1/tasks/archive/DS-DEV-732_20261230034121.json` | 764 | 2026-12-30 11:40:05 | DS-DEV-732 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 138 | `orchestrator/v1/tasks/archive/DS-DEV-732_20261230034122.json` | 1185 | 2026-12-30 11:41:21 | DS-DEV-732 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 139 | `orchestrator/v1/tasks/archive/DS-DEV-733_20261230114018.json` | 749 | 2026-12-30 19:40:03 | DS-DEV-733 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 140 | `orchestrator/v1/tasks/archive/DS-DEV-733_20261230114239.json` | 1231 | 2026-12-30 19:40:18 | DS-DEV-733 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 141 | `orchestrator/v1/tasks/archive/DS-DEV-734_20261230031329.json` | 1059 | 2026-12-30 11:13:29 | DS-DEV-734 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 142 | `orchestrator/v1/tasks/archive/DS-DEV-734_20261230093712.json` | 2047 | 2026-12-30 17:35:04 | DS-DEV-734 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 143 | `orchestrator/v1/tasks/archive/DS-DEV-734_20261230100258.json` | 2294 | 2026-12-30 18:00:04 | DS-DEV-734 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 144 | `orchestrator/v1/tasks/archive/DS-DEV-735_20261230080958.json` | 816 | 2026-12-30 16:09:54 | DS-DEV-735 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 145 | `orchestrator/v1/tasks/archive/DS-DEV-735_20261230080959.json` | 1070 | 2026-12-30 16:09:58 | DS-DEV-735 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 146 | `orchestrator/v1/tasks/archive/DS-DEV-737_20261230070310.json` | 825 | 2026-12-30 15:03:02 | DS-DEV-737 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 147 | `orchestrator/v1/tasks/archive/DS-DEV-737_20261230070313.json` | 1137 | 2026-12-30 15:03:10 | DS-DEV-737 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 148 | `orchestrator/v1/tasks/archive/DS-DEV-737_20261230091423.json` | 2464 | 2026-12-30 17:14:23 | DS-DEV-737 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 149 | `orchestrator/v1/tasks/archive/DS-DEV-746_20270101090250.json` | 826 | 2027-01-01 17:00:03 | DS-DEV-746 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 150 | `orchestrator/v1/tasks/archive/DS-DEV-746_20270101090325.json` | 1217 | 2027-01-01 17:02:50 | DS-DEV-746 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 151 | `orchestrator/v1/tasks/archive/DS-DEV-746_20270101095232.json` | 2476 | 2027-01-01 17:50:03 | DS-DEV-746 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 152 | `orchestrator/v1/tasks/archive/DS-DEV-746_20270101095302.json` | 2877 | 2027-01-01 17:52:32 | DS-DEV-746 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 153 | `orchestrator/v1/tasks/archive/DS-DEV-747_20270101114655.json` | 2503 | 2027-01-01 19:45:03 | DS-DEV-747 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 154 | `orchestrator/v1/tasks/archive/DS-DEV-747_20270101114708.json` | 2861 | 2027-01-01 19:46:55 | DS-DEV-747 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 155 | `orchestrator/v1/tasks/archive/DS-DEV-747_20270101131302.json` | 3937 | 2027-01-01 21:12:31 | DS-DEV-747 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 156 | `orchestrator/v1/tasks/archive/DS-DEV-748_20270101132710.json` | 957 | 2027-01-01 21:25:04 | DS-DEV-748 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 157 | `orchestrator/v1/tasks/archive/DS-DEV-748_20270101132942.json` | 1272 | 2027-01-01 21:27:10 | DS-DEV-748 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 158 | `orchestrator/v1/tasks/archive/DS-DEV-749_20270101162353.json` | 755 | 2027-01-02 00:20:03 | DS-DEV-749 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 159 | `orchestrator/v1/tasks/archive/DS-DEV-749_20270101162354.json` | 1163 | 2027-01-02 00:23:53 | DS-DEV-749 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 160 | `orchestrator/v1/tasks/archive/DS-DEV-750_20270101163302.json` | 736 | 2027-01-02 00:31:20 | DS-DEV-750 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 161 | `orchestrator/v1/tasks/archive/DS-DEV-750_20270101163303.json` | 1144 | 2027-01-02 00:33:02 | DS-DEV-750 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 162 | `orchestrator/v1/tasks/archive/DS-QA-364_20261229113605.json` | 965 | 2026-12-29 19:36:05 | DS-QA-364 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 163 | `orchestrator/v1/tasks/archive/DS-QA-370_20261230035052.json` | 1486 | 2026-12-30 11:50:48 | DS-QA-370 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 164 | `orchestrator/v1/tasks/archive/DS-QA-371_20261230040542.json` | 801 | 2026-12-30 12:05:22 | DS-QA-371 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 165 | `orchestrator/v1/tasks/archive/DS-QA-371_20261230040545.json` | 1124 | 2026-12-30 12:05:42 | DS-QA-371 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 166 | `orchestrator/v1/tasks/archive/DS-QA-386_20270101065921.json` | 776 | 2027-01-01 14:55:03 | DS-QA-386 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 167 | `orchestrator/v1/tasks/archive/DS-QA-386_20270101065926.json` | 1216 | 2027-01-01 14:59:21 | DS-QA-386 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 168 | `orchestrator/v1/tasks/archive/DS-QA-387_20270101083835.json` | 790 | 2027-01-01 16:35:03 | DS-QA-387 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 169 | `orchestrator/v1/tasks/archive/DS-QA-387_20270101083925.json` | 1241 | 2027-01-01 16:38:35 | DS-QA-387 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 170 | `orchestrator/v1/tasks/archive/DS-QA-388_20270101093221.json` | 1223 | 2027-01-01 17:32:21 | DS-QA-388 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 171 | `orchestrator/v1/tasks/archive/DS-QA-389_20270101112636.json` | 1161 | 2027-01-01 19:26:36 | DS-QA-389 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 172 | `orchestrator/v1/tasks/archive/DS-QA-390_20270101131152.json` | 1134 | 2027-01-01 21:11:52 | DS-QA-390 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 173 | `orchestrator/v1/tasks/archive/DS-QA-390_20270101131302.json` | 2247 | 2027-01-01 21:12:31 | DS-QA-390 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 174 | `orchestrator/v1/tasks/archive/DS-QA-391_20270101140647.json` | 1434 | 2027-01-01 22:06:47 | DS-QA-391 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 175 | `orchestrator/v1/tasks/archive/DS-QA-392_20270101164726.json` | 1090 | 2027-01-02 00:47:26 | DS-QA-392 | 应归档 | 历史任务卡归档（tasks/archive/），非当前态 | `移归档目录（人工裁定）` |
| 176 | `orchestrator/v1/tasks/rejected/DONE_DS-DEV-727_20261229091004.md` | 220 | 2026-12-29 17:09:05 | DS-DEV-727 | 应归档 | 主回执之外的时间戳历史副本（stage/created_at 已被主回执取代） | `移归档目录（人工裁定）` |
| 177 | `orchestrator/v1/tasks/rejected/DONE_DS-DEV-729_20261229093504.md` | 220 | 2026-12-29 17:30:05 | DS-DEV-729 | 应归档 | 主回执之外的时间戳历史副本（stage/created_at 已被主回执取代） | `移归档目录（人工裁定）` |
| 178 | `orchestrator/v1/tasks/rejected/DONE_DS-DEV-747_20270101123504.md` | 243 | 2027-01-01 19:28:05 | DS-DEV-747 | 应归档 | 主回执之外的时间戳历史副本（stage/created_at 已被主回执取代） | `移归档目录（人工裁定）` |
| 179 | `虚拟团队/流转/_evidence/准星-734-345-20270101231931/00-任务闭环索引.md` | 796498 | 2027-01-01 23:19:31 | DS-DE-261,DS-QA-192,DS-DE-260 | 应归档 | 历史 QA 轮次现场快照（_evidence/，无 tracked 同内容副本） | `移归档目录（人工裁定）` |
| 180 | `虚拟团队/流转/_evidence/准星-734-345-20270101231931/01-任务变更流水.md` | 340233 | 2027-01-01 23:19:31 | DS-DEV-030,DS-QA-143 | 应归档 | 历史 QA 轮次现场快照（_evidence/，无 tracked 同内容副本） | `移归档目录（人工裁定）` |
| 181 | `虚拟团队/流转/_evidence/准星-734-345-20270101231931/05-台账.md` | 9098741 | 2027-01-01 23:19:31 | — | 应归档 | 历史 QA 轮次现场快照（_evidence/，无 tracked 同内容副本） | `移归档目录（人工裁定）` |

### 2.3 应删（2 条 / 1,358 bytes）

| # | 路径 | 大小(B) | mtime | 单号线索 | 桶 | 理由 | 建议 |
|---|---|---|---|---|---|---|---|
| 1 | `orchestrator/v1/tasks/archive/DS-QA-370_20261230035047.json` | 1141 | 2026-12-30 11:50:42 | DS-QA-370 | 应删 | 字节级重复：MD5 f15521df047ef44631e063a01e5a1e2c 与已跟踪件 虚拟团队/流转/_evidence/PM-1758-370结论行误打回审计/card-after.json 相同 | `删除（同内容已跟踪，证据见理由）` |
| 2 | `orchestrator/v1/tasks/rejected/DONE_DS-QA-371.md` | 217 | 2026-12-30 11:49:56 | DS-QA-371 | 应删 | 字节级重复：与 orchestrator/v1/state/receipts/DONE_DS-QA-371.md 同 MD5 30dcea2873ea45a16da732459947d4ac | `删除（同 MD5 保留件 orchestrator/v1/state/receipts/DONE_DS-QA-371.md）` |

### 2.4 归守门人（25 条 / 69,951 bytes）

| # | 路径 | 大小(B) | mtime | 单号线索 | 桶 | 理由 | 建议 |
|---|---|---|---|---|---|---|---|
| 1 | `orchestrator/v1/state/hold/SL-DEV-072.md` | 2544 | 2027-01-02 01:20:05 | SL-DEV-072 | 归守门人 | SL-* 策略线件（orchestrator/v1/state/hold/SL-DEV-072.md），按归线纪律只标记不处理 | `归守门人，不处理` |
| 2 | `orchestrator/v1/state/hold/SL-QA-172.md` | 287 | 2027-01-02 01:35:04 | SL-QA-172 | 归守门人 | SL-* 策略线件（orchestrator/v1/state/hold/SL-QA-172.md），按归线纪律只标记不处理 | `归守门人，不处理` |
| 3 | `orchestrator/v1/state/hold/_resolved/SL-DEV-068_resolved_latest.md` | 288 | 2026-12-31 11:16:49 | SL-DEV-068 | 归守门人 | SL-* 策略线件（orchestrator/v1/state/hold/_resolved/SL-DEV-068_resolved_latest.md），按归线纪律只标记不处理 | `归守门人，不处理` |
| 4 | `orchestrator/v1/state/hold/_resolved/SL-QA-172_resolved_latest.md` | 287 | 2027-01-02 01:30:05 | SL-QA-172 | 归守门人 | SL-* 策略线件（orchestrator/v1/state/hold/_resolved/SL-QA-172_resolved_latest.md），按归线纪律只标记不处理 | `归守门人，不处理` |
| 5 | `orchestrator/v1/state/receipts/DONE_SL-DEV-065.md` | 220 | 2026-12-30 03:39:57 | SL-DEV-065 | 归守门人 | SL-* 策略线件（orchestrator/v1/state/receipts/DONE_SL-DEV-065.md），按归线纪律只标记不处理 | `归守门人，不处理` |
| 6 | `orchestrator/v1/state/receipts/DONE_SL-DEV-065_20261230003003.md` | 216 | 2026-12-30 08:28:15 | SL-DEV-065 | 归守门人 | SL-* 策略线件（orchestrator/v1/state/receipts/DONE_SL-DEV-065_20261230003003.md），按归线纪律只标记不处理 | `归守门人，不处理` |
| 7 | `orchestrator/v1/state/receipts/DONE_SL-DEV-065_20261230015503.md` | 216 | 2026-12-30 08:30:04 | SL-DEV-065 | 归守门人 | SL-* 策略线件（orchestrator/v1/state/receipts/DONE_SL-DEV-065_20261230015503.md），按归线纪律只标记不处理 | `归守门人，不处理` |
| 8 | `orchestrator/v1/state/receipts/DONE_SL-DEV-065_20261230054504.md` | 216 | 2026-12-30 13:42:56 | SL-DEV-065 | 归守门人 | SL-* 策略线件（orchestrator/v1/state/receipts/DONE_SL-DEV-065_20261230054504.md），按归线纪律只标记不处理 | `归守门人，不处理` |
| 9 | `orchestrator/v1/state/rejected_SL-DEV-065.json` | 653 | 2026-12-30 06:25:03 | SL-DEV-065 | 归守门人 | SL-* 策略线件（orchestrator/v1/state/rejected_SL-DEV-065.json），按归线纪律只标记不处理 | `归守门人，不处理` |
| 10 | `orchestrator/v1/tasks/archive/SL-DE-155_20261231054444.json` | 764 | 2026-12-31 13:44:41 | SL-DE-155 | 归守门人 | SL-* 策略线件（orchestrator/v1/tasks/archive/SL-DE-155_20261231054444.json），按归线纪律只标记不处理 | `归守门人，不处理` |
| 11 | `orchestrator/v1/tasks/archive/SL-DE-155_20261231075855.json` | 2330 | 2026-12-31 15:55:02 | SL-DE-155 | 归守门人 | SL-* 策略线件（orchestrator/v1/tasks/archive/SL-DE-155_20261231075855.json），按归线纪律只标记不处理 | `归守门人，不处理` |
| 12 | `orchestrator/v1/tasks/archive/SL-DE-155_20261231075926.json` | 5009 | 2026-12-31 15:59:16 | SL-DE-155 | 归守门人 | SL-* 策略线件（orchestrator/v1/tasks/archive/SL-DE-155_20261231075926.json），按归线纪律只标记不处理 | `归守门人，不处理` |
| 13 | `orchestrator/v1/tasks/archive/SL-DE-155_20261231095652.json` | 6277 | 2026-12-31 17:56:46 | SL-DE-155 | 归守门人 | SL-* 策略线件（orchestrator/v1/tasks/archive/SL-DE-155_20261231095652.json），按归线纪律只标记不处理 | `归守门人，不处理` |
| 14 | `orchestrator/v1/tasks/archive/SL-DE-155_20261231095714.json` | 6529 | 2026-12-31 17:56:52 | SL-DE-155 | 归守门人 | SL-* 策略线件（orchestrator/v1/tasks/archive/SL-DE-155_20261231095714.json），按归线纪律只标记不处理 | `归守门人，不处理` |
| 15 | `orchestrator/v1/tasks/archive/SL-DEV-065_20261229171503.json` | 665 | 2026-12-30 01:15:02 | SL-DEV-065 | 归守门人 | SL-* 策略线件（orchestrator/v1/tasks/archive/SL-DEV-065_20261229171503.json），按归线纪律只标记不处理 | `归守门人，不处理` |
| 16 | `orchestrator/v1/tasks/archive/SL-DEV-065_20261230015029.json` | 1447 | 2026-12-30 09:50:04 | SL-DEV-065 | 归守门人 | SL-* 策略线件（orchestrator/v1/tasks/archive/SL-DEV-065_20261230015029.json），按归线纪律只标记不处理 | `归守门人，不处理` |
| 17 | `orchestrator/v1/tasks/archive/SL-DEV-069_20261231061150.json` | 829 | 2026-12-31 14:11:38 | SL-DEV-069 | 归守门人 | SL-* 策略线件（orchestrator/v1/tasks/archive/SL-DEV-069_20261231061150.json），按归线纪律只标记不处理 | `归守门人，不处理` |
| 18 | `orchestrator/v1/tasks/archive/SL-DEV-069_20261231124645.json` | 2815 | 2026-12-31 20:45:03 | SL-DEV-069 | 归守门人 | SL-* 策略线件（orchestrator/v1/tasks/archive/SL-DEV-069_20261231124645.json），按归线纪律只标记不处理 | `归守门人，不处理` |
| 19 | `orchestrator/v1/tasks/archive/SL-DEV-069_20261231124646.json` | 3221 | 2026-12-31 20:46:45 | SL-DEV-069 | 归守门人 | SL-* 策略线件（orchestrator/v1/tasks/archive/SL-DEV-069_20261231124646.json），按归线纪律只标记不处理 | `归守门人，不处理` |
| 20 | `orchestrator/v1/tasks/archive/SL-DEV-069_20270101020853.json` | 6088 | 2027-01-01 10:05:03 | SL-DEV-069 | 归守门人 | SL-* 策略线件（orchestrator/v1/tasks/archive/SL-DEV-069_20270101020853.json），按归线纪律只标记不处理 | `归守门人，不处理` |
| 21 | `orchestrator/v1/tasks/archive/SL-DEV-069_20270101020928.json` | 6571 | 2027-01-01 10:08:53 | SL-DEV-069 | 归守门人 | SL-* 策略线件（orchestrator/v1/tasks/archive/SL-DEV-069_20270101020928.json），按归线纪律只标记不处理 | `归守门人，不处理` |
| 22 | `orchestrator/v1/tasks/done/SL-QA-169.json` | 575 | 2027-01-02 01:36:49 | SL-QA-169 | 归守门人 | SL-* 策略线件（orchestrator/v1/tasks/done/SL-QA-169.json），按归线纪律只标记不处理 | `归守门人，不处理` |
| 23 | `orchestrator/v1/tasks/rejected/DONE_SL-DEV-065.md` | 220 | 2026-12-30 03:40:04 | SL-DEV-065 | 归守门人 | SL-* 策略线件（orchestrator/v1/tasks/rejected/DONE_SL-DEV-065.md），按归线纪律只标记不处理 | `归守门人，不处理` |
| 24 | `虚拟团队/流转/派单-SL-DEV-065-SL3主链评分止血-开发.md` | 14900 | 2026-12-30 01:13:31 | SL-DEV-065 | 归守门人 | SL-* 策略线件（虚拟团队/流转/派单-SL-DEV-065-SL3主链评分止血-开发.md），按归线纪律只标记不处理 | `归守门人，不处理` |
| 25 | `虚拟团队/流转/粗评-SL-DEV-065-SL3主链评分止血-守门人-R2.md` | 6784 | 2026-12-30 09:56:23 | SL-DEV-065 | 归守门人 | SL-* 策略线件（虚拟团队/流转/粗评-SL-DEV-065-SL3主链评分止血-守门人-R2.md），按归线纪律只标记不处理 | `归守门人，不处理` |

## 三、统计与对账

| 桶 | 条数 | 体积(bytes) | 建议动作 |
|---|---|---|---|
| 可入库 | 104 | 150,377 | 逐条 `git add -- <path>`（见 §2.1 建议列） |
| 应归档 | 181 | 10,447,935 | 人工裁定后移归档目录 |
| 应删 | 2 | 1,358 | 有 MD5 重复证据，可删并释放工作区字节 |
| 归守门人 | 25 | 69,951 | 仅标记，交 SL 守门人处理 |
| **合计** | **312** | **10,669,621** | — |

- **预计入库文件数**：104（可入库桶逐文件；另有本单交付后将在流转根新增的 `交付-DS-DEV-751-*.md` 与 `patch-DS-DEV-751-*.patch` 2 个 A 类件，未计入本快照）。
- **预计可删释放量**：1358 bytes（应删桶 2 条；应归档桶 10,447,935 bytes 为移出工作区、非删除）。
- **git status 关系**：plain `git status --porcelain` 总行 676、未跟踪项 323（整目录折叠为 1 条）；`-uall` 逐文件总行 922、未跟踪文件 569。A 类 312 = `-uall` 未跟踪 569 中的审计件；非 A 未跟踪 = 569 - 312 = 257。doccheck 当次总 922 处 = A 312 + B 0 + C 318 + U 292，U 类含已跟踪未命中 C 的条目，故 U 不等于非 A 未跟踪。
- **delta 解释**：dispatch 基线 300（PM-1834，2027-01-02）与本次快照 312 差 +12；当日 mtime 的 A 类文件 58 条，差异来自派单后同日新增/并发会话移动（本单只读，无 add/rm/move）。

## 四、应删重复性证据（逐条）

- `orchestrator/v1/tasks/archive/DS-QA-370_20261230035047.json`（1141 B）：字节级重复：MD5 f15521df047ef44631e063a01e5a1e2c 与已跟踪件 虚拟团队/流转/_evidence/PM-1758-370结论行误打回审计/card-after.json 相同。
- `orchestrator/v1/tasks/rejected/DONE_DS-QA-371.md`（217 B）：字节级重复：与 orchestrator/v1/state/receipts/DONE_DS-QA-371.md 同 MD5 30dcea2873ea45a16da732459947d4ac。

## 发现

1. **体量高度集中**：A 类 312 条中，`虚拟团队/流转/_evidence/准星-734-345-20270101231931/` 3 个快照件合计 10,235,472 bytes，占 A 类总体积 10,669,621 bytes 的 95.9%；按口径为历史 QA 轮次现场快照（无 tracked 同内容副本），归「应归档」而非「应删」。
2. **可删量很小**：312 条中仅 2 条满足字节级重复（1 条与已跟踪件同 MD5、1 条与 `state/receipts/` 保留件同 MD5），合计 1,358 bytes；未发现 0 字节或纯空白空壳。
3. **桶结构**：可入库 104 条（会话留痕/回执/任务卡/流转交付件），应归档 181 条（`tasks/archive/`、`state/todo/_done/`、`state/hold/_resolved/`、时间戳回执副本、`_evidence` 快照），归守门人 25 条（SL-* 已单独计数，未混入可入库）。
4. **并发漂移可解释**：本会话期间 doccheck A 类计数由 303→312 波动、HEAD 由其他会话推进；本次快照在同一进程内对账一致（delta=0），差异属同日新增与并发会话移动，非本单动作。
5. **outbox 不命中 A 类**：A 类 pattern 锚定流转根，`_queue/outbox/` 下的交付与证据文件不计入；本单交付后流转根将新增 2 个 A 类件（交付 + patch），预计可入库数 +2。

## Evidence Matrix

<!-- evidence_gen:v1 rows=6 fp=54a20cf76f78d356d980498b2bb6b627 -->

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | .venv/bin/python -c "import sys;print(sys.version)" | 3.14.10 | 虚拟团队/流转/_queue/outbox/DS-DEV-751.1/_evidence/DS-DEV-751/cmd_interpreter.txt | 1798827636 | 54 | 7096f66d9e8701c9a03b650773bc8fcd |
| E1 | .venv/bin/python 虚拟团队/流转/_queue/outbox/DS-DEV-751.1/_evidence/DS-DEV-751/capture_baseline.py | [A1] rc=0，1.9s，首行：capture: A=317 doccheck_A=317 plain_total=683 plain_untracked=330 uall_total=944 uall_untracked=591 head=a847e0b1 | 虚拟团队/流转/_queue/outbox/DS-DEV-751.1/_evidence/DS-DEV-751/cmd_A1_capture_baseline.txt | 1798827548 | 256 | 7bf9db072a6f5d31aba77510d89cc3cc |
| E2 | bash -c 'set -o pipefail; grep -n "A 类" orchestrator/v1/config/versioning_policy.md │ tee 虚拟团队/流转/_queue/outbox/DS-DEV-751.1/_evidence/DS-DEV-751/policy_A.txt' | [A2] rc=1，0.0s，首行：（无输出） | 虚拟团队/流转/_queue/outbox/DS-DEV-751.1/_evidence/DS-DEV-751/cmd_A2_policy_A.txt | 1798827548 | 211 | 2be08769476ae0619ab1274d6221b339 |
| E3 | bash -c 'printf "git_status.txt（A1 冻结快照 · plain porcelain）\n"; cat 虚拟团队/流转/_queue/outbox/DS-DEV-751.1/_evidence/DS-DEV-751/git_status.txt' | [A3] rc=0，0.0s，首行：git_status.txt（A1 冻结快照 · plain porcelain） | 虚拟团队/流转/_queue/outbox/DS-DEV-751.1/_evidence/DS-DEV-751/cmd_A3_git_status.txt | 1798827548 | 36005 | 33150e1aa3c1fb0a6e3158b5f31b9bff |
| E4 | .venv/bin/python 虚拟团队/流转/_queue/outbox/DS-DEV-751.1/_evidence/DS-DEV-751/build_free_files.py | [A4] rc=0，1.6s，首行：A 类 317 条；可入库=107/139632B，应归档=183/10448219B，应删=2/1358B，归守门人=25/69951B；已写 虚拟团队/流转/_queue/outbox/DS-DEV-751.1/_evidence/DS | 虚拟团队/流转/_queue/outbox/DS-DEV-751.1/_evidence/DS-DEV-751/cmd_A4_free_files.txt | 1798827549 | 340 | 2506ba8bb8ad125f3ea711f3861867d3 |
| E5 | .venv/bin/python 虚拟团队/流转/_queue/outbox/DS-DEV-751.1/_evidence/DS-DEV-751/build_summary.py | [A5] rc=0，0.1s，首行：summary: A=317 可入库=107 应归档=183 应删=2 归守门人=25 git_untracked=591 doccheck_A=317 | 虚拟团队/流转/_queue/outbox/DS-DEV-751.1/_evidence/DS-DEV-751/cmd_A5_summary.txt | 1798827549 | 240 | 20ae1f9adb706699d58b9f92e404a336 |
| E6 | bash -c 'set -o pipefail; git -c core.quotepath=false status --porcelain │ tee 虚拟团队/流转/_queue/outbox/DS-DEV-751.1/_evidence/DS-DEV-751/git_status_after.txt' | [A6] rc=0，0.1s，首行：M .zcode/config.json | 虚拟团队/流转/_queue/outbox/DS-DEV-751.1/_evidence/DS-DEV-751/cmd_A6_git_status_after.txt | 1798827550 | 35975 | 473b31f1b3b740bb365d49ffbe5318eb |

