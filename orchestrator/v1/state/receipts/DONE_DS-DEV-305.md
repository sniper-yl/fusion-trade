---
task_id: DS-DEV-305
stage: dev
role: dev
---

# 完成回执：DS-DEV-305（dev 阶段，角色 dev）· 返工（虚拟模式横向滚动）

- 打回依据：PM-1340（虚拟模式横向滚动不可用，scroll.x 固定 'max-content'）
- 交付件：`虚拟团队/流转/交付-DS-DEV-305-通用DataTable基建-开发.md`（文末「返工交付（v2）」章节）
- 台账：回合 DEV-081
- 改动文件（未提交）：`web/src/components/common/DataTable.tsx`（totalWidth 求和、虚拟模式 scroll.x=数值、ResizeObserver 测容器宽、useVirtual 加 totalWidth≤containerW 条件、补 [data-dt-scroll] 横向容器）
- 根因实测：antd 5.29 虚拟表无 .ant-table-content 横向滚动层，裁剪层 overflow-x:hidden（header sw=1096/cw=879），仅改数值 scroll.x 仍被裁
- 实测（data/dsdev305r/assert_305r.txt）：窄 1000px 注入 220 行 → 虚拟=false、分页=true、横向 scrollLeft 0→200（sw 1094/cw 879）；宽 1600px → 虚拟=true、分页=false、纵向 scrollTop 0→400（sh 8140/ch 480）；默认 30 行两视口非虚拟+分页；console 全 0；build EXIT=0
- 反例：未改试点表列/行行为、未改 package.json（零新依赖）
- 遗留：CAVEAT 1 条——虚拟与横向滚动互斥（antd 限制），超宽表退回非虚拟；窄视口验证用测试期路由注入 220 行（不入库不入代码）
- 边界：未 commit/push；未写复核报告
- 结论：返工完成（PASS_WITH_CAVEAT），待 PM 受理 → R11 DS-QA-279 → 结案评审（结案预取 PM-1340）
