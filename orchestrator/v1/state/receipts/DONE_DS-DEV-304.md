---
task_id: DS-DEV-304
stage: dev
role: dev
---

# 完成回执：DS-DEV-304（dev 阶段，角色 dev）· 返工（R7 更正注记 · 8 组）

- 打回依据：PM-1340（初版漏读派单末尾 R7 更正注记，baseline-3.2 说明 7 处在位）
- 交付件：`虚拟团队/流转/交付-DS-DEV-304-D1-J留白列原因说明tooltip-开发.md`（文末「返工交付（v2）」章节）
- 台账：回合 DEV-080
- 改动文件（未提交）：`web/src/components/WatchView.tsx`（仅「因子相关性 / 冗余」卡：Note 改无数据源口径 + 3 行×2 列 BlankReason 改 `no_source:factor_corr`）
- #6 移出本单：IC均值/ICIR/IC>0 占比 + 抽屉 IC 两处已由 DS-DEV-308 显示真值，本单不再含该组
- 实测（data/dsdev304r/）：源码 baseline-3.2=0、R-C1=0；8 组逐页在位（DS-AR-070 2 / limit_down 1 / max_board 2 / prev_limit_perf 1 / factor_corr 6 / realized_pnl 6 / alert_rules 6）；#6 因子表现 26 行 IC 三列无原因说明；#7 hover 浮层文本逐字符合注记；页面「R-C1 禁上前台」=false；console 0；build EXIT=0
- 边界：未 commit/push；未写复核报告；未改后端
- 结论：返工完成（PASS · 8 组口径），待 PM 受理 → R11 DS-QA-281 → 结案评审（结案预取 PM-1342）
