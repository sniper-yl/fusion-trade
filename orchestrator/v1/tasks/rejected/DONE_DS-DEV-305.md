---
task_id: DS-DEV-305
stage: dev
role: dev
---

# 完成回执：DS-DEV-305（dev 阶段，角色 dev）· 通用 DataTable 基建

- 交付件：`虚拟团队/流转/交付-DS-DEV-305-通用DataTable基建-开发.md`（首行合规，影响面回执 + 三必答齐全）
- 台账：回合 DEV-074
- 改动文件（未提交）：新建 `web/src/components/common/DataTable.tsx`（9,621 B）+ `web/src/components/WatchView.tsx`（仅「模型批次」15 列试点表一处 + 1 行 import）
- 实测：七能力全落地——排序升/降/三击还原；筛选「卖出」→0 行；列显隐 15→14 列且刷新保持；列宽拖拽 186→306 首列冻结；数值列右对齐 + tabular-nums；虚拟滚动阈值 200（已实现）；导出 CSV UTF-8 BOM + 30 行 + 缺失「—」+ 中文正常；行点击抽屉打开「标的详情 · sh.688502」；build EXIT=0、console 0；package.json/lock 零 diff（未加依赖）
- 反例：仅 2 个声明文件、其余 38 处 `<Table>` 零改动、导出缺失「—」、试点既有行为零回归、未造数
- 数据口径：未动清洗/填充、未写库、缺失「—」未填 0；指标来源未动；未成交=N/A
- 遗留：CAVEAT 2 条——E7 虚拟滚动阈值 200 已实现但试点 30 行未 live 触发（未造数）；E5 拖拽后总宽未超容器，overflow-x:auto 在位但未出现溢出条
- 边界：未 commit/push，未 `git add .`；未改后端；未写复核报告
- 结论：交付完成，待 PM 受理 + 亲跑粗评 → R11 DS-QA-279 → 结案评审（结案预取 PM-1340）
