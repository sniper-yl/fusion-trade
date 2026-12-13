---
task_id: DS-DEV-310
stage: dev
role: dev
---

# 完成回执：DS-DEV-310（dev 阶段，角色 dev）· 板块资金流 TOP 接线与失实文案更正

- 交付件：`虚拟团队/流转/交付-DS-DEV-310-板块资金流TOP接线与失实文案更正-开发.md`（首行合规，影响面回执 + 三必答齐全）
- 台账：回合 DEV-079
- 改动文件（未提交）：`web/src/components/DashboardView.tsx` 仅 3 hunk（`sectorFlowTop` state / mount effect 一行 `api.sectorFlow(6)` / 「板块资金流 TOP」卡）；server.py、api.ts 本单零 hunk
- 实测：E2 卡 6 行逐行与 `/api/v2/sectorflow?limit=6` 的 `industry/ni_yi` 一致 6/6、与同页「板块资金流」视图同行业数字一致 6/6、extra「asof 2026-12-11 · 主力净流入 · 亿」；E3 页面/源码「库内无表」0 命中、Note 由接口 source/vs 生成；E4 正值 rgb(229,72,77)、测试期注入负值 rgb(24,160,88)、tabular-nums；E5 空响应 → 空态 Note、0 行、无未捕获错误；E6 同页 11 卡/7 表/2 图与 309 基线一致、console 0、build EXIT=0
- 反例：R1 复用既有端点 / R2 未接 moneyflow_sector / R3 空态不填 0 / R4 未动同页板块资金流视图 / R5 失实句清零且文案接口驱动
- 数据口径：与同页「板块资金流」视图同源同端点同 limit（两处 6/6 一致）；`ni_yi` 原值两位小数；缺失「—」未填 0；未写库
- 指标来源：`stock_l4` 按申万一级行业聚合（接口自带 `source`/`vs` 标注），未接 indicators/、未引入第三套复权口径
- 遗留：CAVEAT 3 条——①当前 top6 全正无负值样本，绿色路径以测试期路由注入验证（未造数入库）；②api.ts 类型字段名与后端实际不符，按派单不改 api.ts，建议另立单；③空态时两处 Note 并存（均为如实标注）
- 边界：未 commit/push，未 `git add .`；未改后端；未写复核报告
- 结论：交付完成，待 PM 受理 + 亲跑逐行数值断言 → R11 DS-QA-285 → 结案评审（结案预取 PM-1346）
