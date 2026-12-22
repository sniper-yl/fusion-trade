---
task_id: DS-QA-332
stage: check
role: qa
---

# 完成回执：DS-QA-332（check 阶段，角色 qa）

- **复核对象**：DS-DEV-314（索引 #641，信号台账放开 confidence/trigger_factor 两列 + 全景页边界文案更正）
- **复核单**：`虚拟团队/流转/派单-DS-QA-332-独立复核-DS-DEV-314信号台账展示放开-测试质量.md`（mtime 2026-12-22 19:36:02）
- **复核报告**：`虚拟团队/流转/复核报告-DS-QA-332-DS-DEV-314信号台账展示放开-测试质量.md`（mtime 晚于复核单与被复核交付件，R11.1 时序成立）
- **产出会话**：测试/质量（独立会话，首次）
- **结论**：**放行（PASS_WITH_CAVEAT）**；功能缺陷 0 条、红线触碰 0 条；观察项 3 条（均非阻断）
- **B1–B6 结论**：B1 PASS（`git apply -R --check` 逐字节锁定工作区=1244466+patch；patch 前像 blob 7b9bb57/b88f958/9b3b644 与基线树全对齐）；B2 PASS（10 列实测、列序=日期/代码名称/方向/置信度/触发因子/依据批次/信号价/现价/5日收益/结果，DSH :14 界内，position_suggestion 前端零渲染）；B3 PASS（boundary 逐字=派单④，`\bIC\b|门槛|通过率` 全文件零命中）；B4 PASS（MD5 `138de33c81ab9e74621054ef9906a94b`、48 行、3212B、3 文件 +5−3 全复算一致）；B5 PASS（signals API 真实返回两字段；主库 mode=ro 全量复算 765/765 非空、∈[0,1]、score_threshold 750/no_threshold 15，与声明逐项一致；业界展示层常规，无自创口径）；B6 PASS（web/ 全域仅三文件 M，dist 未动，无其他单混入）
- **红线**：R1–R12+R11.1 逐条触碰 0；C1–C8 违反 0
- **三必答**：①本会话未 git add/commit；②未触复权口径、未引入第三套；③R11.1 时序机械可校验
- **CAVEAT/转 PM**：O-1 `BacktestView.tsx:4` 文件头注释残留「8列」（patch 范围外，建议补 1 行）；O-2 派单 §四-4 取号 QA-332 已被台账 83702 行占用，本回合按规则实取 **QA-338**，请 PM 更正派单件口径注记；O-3 三文件未 commit 态，结案前禁 checkout/reset/clean web/src
- **台账回合**：QA-338
- **git**：未提交（归 PM）
