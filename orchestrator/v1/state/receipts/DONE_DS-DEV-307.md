---
task_id: DS-DEV-307
stage: dev
role: dev
---

# 完成回执：DS-DEV-307（dev 阶段，角色 dev）· DS-DEV-297 补件（板块 5 日动量表落地主仓）

- 交付件：`虚拟团队/流转/交付-DS-DEV-307-DS-DEV-297补件-板块5日动量表落地主仓-开发.md`（首行合规；数据口径声明 / 指标来源声明 / 未成交 三必答在位）
- 台账：回合 DEV-076
- 前置状态：任务卡 `state=dev`、`pending_at.dev` 已由 advance 登记、索引 #631 执行中，三源一致
- 改动文件（未提交）：`web/src/components/DashboardView.tsx` 本单仅 2 处 hunk（`txtSort` 本地辅助 +13 行；「板块 5 日动量」卡 dataSource/sorter/Note/空态）；同文件其余 hunk 属 DS-DEV-296 / DS-DEV-298 共享未提交改动，非本单
- 实测（`data/dsdev307/assert_307.txt` 原样）：E2 卡 extra「斜率=加速度 · 31 行业」· 接口 count=31 · 渲染行数=31 · 一致；表头 行业/5日/趋势/相位；E4 5日列与接口 ret_5d 逐行一致 31/31；E6 趋势/相位 31 行全「—」、非空 0；E3 旧文案「板块指数无点位序列」源码 0 命中、新空态与数据源 Note 在位；E5 5日与行业升降序单调 + 三击还原均通过；E7 `/api/sector/quad` 请求 1 次（两卡共用）、canvas 2、console errors 0
- 取证：`data/dsdev307/` 7 件（assert_307.txt、build.log、diff_stat.txt、grep_text.txt、hunks.txt、own_hunks.txt、sec_page.png）
- CAVEAT 1 条：空态未 live 触发（源码在位、31 行时按设计不显示）
- 未 commit / push；无 production / data 写入，无 mock，未补造趋势/相位；无 QA
