---
task_id: DS-QA-336
stage: check
role: qa
status: done
line: DS
index_row: 687
delivered_at: 2026-12-22
recheck_round: QA-340
verdict: PASS_WITH_CAVEAT
---

# 完成回执：DS-QA-336（check 阶段，角色 qa）—— R11 独立复核 DS-DEV-355

- **复核对象**：DS-DEV-355（索引 #686，bridge 出库 + 派单 SOP 补建卡）
- **复核单**：`虚拟团队/流转/派单-DS-QA-336-独立复核-DS-DEV-355自流转收尾卫生-测试质量.md`（mtime 2026-12-22 19:51，PM-1534）
- **复核报告**：`虚拟团队/流转/复核报告-DS-QA-336-独立复核-DS-DEV-355自流转收尾卫生-测试质量.md`（mtime 20:48:09，晚于交付件 18:11 与复核单 19:51，R11.1 时序成立；终值 md5 `99fc311020e5e4135581f4c8ddc9f5cb` / 20,491B，含 K-5 补登与 B6 交付件 M 态精确化，报告自此冻结）
- **结论**：**PASS_WITH_CAVEAT**——B1–B6 全部独立实测通过（/tmp 三独立 worktree 真跑 `--cached`：ls-files=0/盘 19 全保/探针静默/check-ignore :44 命中；反例裸 apply 与 --index 真删盘 19→2 坐实；test_m6_346 14/75 复现；同树全量 A/B 失败集一致零新增失败；sign_gate DEV=True；主仓零污染）。
- **Caveats**：K-1 派单/粗评/台账/索引两行共 **5 处交付件 MD5 登记串误**（`c65b29f59a…` ≠ 实测 `c65b29f4461ae80ce43b73ce53e65488`，与回执登记一致方为实测值）——请 PM 结案前 R7 更正；K-2 派单 §三「O-1~O-4」复核链无定义（疑模板引用错位，已按 QA 自登记 O-1~O-4 补位）；K-3 交付件回归命令调用目录未写明 + 基线计数属基树漂移；K-4 主仓 test_m6_346.py +21 行未提交漂移属他单；K-5 交付件头部 `/tmp/dsdev355_regen`「验证后移除」与实测不符（20:40 仍在盘；其余三 worktree §十-6 已如实自曝一致）→ 结案批次清理，不影响判定。
- **零越权**：未改派单/粗评/交付件/索引；未判 gate、未签字、未 git commit/add；取证 `/tmp/dsqa336`（临时 worktree 已删，日志留至结案）。
- **产出会话**：测试/质量（独立会话，DS-QA-336 首出）。
