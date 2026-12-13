---
task_id: DS-AR-071
stage: dev
role: ar
created_at: 2026-12-08T06:18:30Z
---

# DONE：DS-AR-071 · 架构线交付件命名口径裁定（重落回执）

> 本回执为**重落**：原 `DONE_DS-AR-071.md` 随 test_done_guard 单测误删实盘状态目录事故丢失（PM-1136 登记，HEAD 内亦无、不可恢复；缺陷已由 DS-DEV-080 修复结案）。按 PM 交接由 AR 执行方会话依原 AR-077 交付回合内容重落，裁定件本体未动。

- 交付件：`虚拟团队/流转/裁定-DS-AR-071-架构线交付件命名口径裁定-架构.md`（首行 `# 裁定 · DS-AR-071`，mtime 2026-12-08 10:13:31 +0800，台账回合 AR-077）
- 裁定结论：架构线交付件统一前缀 = `裁定-`（canonical）；`架构判定-` = deprecated alias（仅 4 份历史件）；`交付-` = legacy（仅 DS-AR-001~047 早期件）
- 路径取舍：**Path A**（改 orchestrator 识别层，认 AR 段别名集 {裁定-, 架构判定-, 交付-}）；拒 Path B（批量改名历史件，违反 §三 append-only + R7 历史不可改 + 不顺手修）
- 验收判据：J1 DS-AR-070 命名类 reason 归零 / J2 本裁定件被识别 / J3 结论唯一性 grep=0 / J4 受理检查通过 / J5 历史不被改动
- 影响面：three_read.py:172,242 + orchestrator.py:410,413 + sign_gate.py:104-111（类型分流，AR ruling 不强求三必答）；仅 AR 段，DE/DEV/QA/SL 不动；执行层归 DS-DEV-079（#595，PM-1132 立单）
- 术语表/协议格式变更建议（裁定 §七 提出，由 PM doc-sync 承接）：纲领/00-术语表.md §七 前缀表追加 canonical/deprecated/legacy 标注；纲领/06-协议格式.md §角色产出表补架构行；agents/architect.md「每回合必须产出」追加前缀约定
- 边界：本单零改码、零写库、未改历史文件名、未写复核报告（R11 必派 DS-QA-238）、不判 gate、未触 git；R4/R5 不适用（不涉及 indicators/ 双管线）
- 下一步：PM 重新受理 → 粗评 → R11 DS-QA-238 → 结案

*架构（执行方会话，重落回执） · 2026-12-08 · AR-077 · DS-AR-071*
