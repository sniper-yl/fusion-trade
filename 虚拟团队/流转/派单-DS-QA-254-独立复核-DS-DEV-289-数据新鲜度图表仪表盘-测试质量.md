# 派单：DS-QA-254 · 独立复核 DS-DEV-289 · 数据新鲜度图表仪表盘

**单号**：DS-QA-254
**复核对象**：DS-DEV-289（索引 #606）
**承接**：测试/质量（独立会话，R11 复核报告唯一产出者）
**日期**：2026-12-10
**性质**：R11 独立复核（前端 UI 变更，05 公共条款四适用）

## 一、复核对象

- 交付件：`虚拟团队/流转/交付-DS-DEV-289-数据新鲜度图表仪表盘-开发.md`
- 取证目录：`data/dsdev289/`（7 文件，逐文件非零）
- 可复跑脚本：`web/evidence_289_freshness.mjs`（`cd web && node evidence_289_freshness.mjs ../data/dsdev289`）
- 粗评件：`虚拟团队/流转/粗评-DS-DEV-289-数据新鲜度图表仪表盘-PM.md`（PM 自查 PASS，非独立复核）
- 落点：`web/src/components/DataView.tsx`（数据全景→质检与新鲜度）

## 二、判据（取源派单 §三 E1~E6 + §四 R1~R5，未改）

- **E1**：图表形式仪表盘已实现（甘特图/时间轴 + 状态指示器 + 趋势图，至少一种）
- **E2**：图表数据来自 `/api/monitor/data-freshness` 实值，禁造数、禁写死示意值
- **E3**：表格保留为补充（折叠面板，点击展开看明细）
- **E4**：前端构建通过（`npm run build` BUILD_EXIT=0），console/pageerror = 0
- **E5**：取证齐全（截图 + build.log + console log，落 `data/dsdev289/` 逐文件非零）
- **E6**：不动红线（不造数、不写死示意值、不改既有清洗规则）
- **R1 造数禁令**：缺数据「—」不填 0，禁造示意值（DSH 口径）
- **R2 过度实现**：禁新增未规定的功能
- **R3 API 一致性**：图表数据字段须与 `/api/monitor/data-freshness` 实际返回一致，禁假设字段
- **R4 失败降级**：API 不可用/缺数据时图表降级显示（禁崩溃、禁显示假数据）
- **R5 红线**：禁改台账/索引/流水、禁伪造证据

## 三、报告要求

- 报告文件：`虚拟团队/流转/复核报告-DS-QA-254-独立复核-DS-DEV-289-数据新鲜度图表仪表盘-测试质量.md`
- 报告 mtime 须晚于本派单件 mtime（R11.1 时序）
- DONE：`orchestrator/v1/sessions/qa/DONE_DS-DEV-289.md`（front-matter task_id/stage=test/role=qa）
- QA 不代签 PM close、不改索引/流水/台账主表

## 四、独立性声明

本复核由测试/质量独立会话产出，不采信开发/PM 自述；PM-1268 粗评基线仅作对照。所有数字由 QA 只读 URI 独立复算或自写脚本得到。

*项目经理（PM） · 2026-12-10 · PM-1268 · 派 R11 DS-QA-254*
