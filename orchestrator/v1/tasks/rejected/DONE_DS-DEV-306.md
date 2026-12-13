---
task_id: DS-DEV-306
stage: dev
role: dev
---

# 完成回执：DS-DEV-306（dev 阶段，角色 dev）· 参数敏感性热力图前端接线

- 交付件：`虚拟团队/流转/交付-DS-DEV-306-参数敏感性热力图前端接线-开发.md`（首行合规，影响面回执 + 三必答齐全）
- 台账：回合 DEV-075
- 改动文件（未提交）：`web/src/api.ts`（新增只读 `backtestParameterGrid()`，+22 行）、`web/src/components/BacktestView.tsx`（pheat 5 处，+87/−18）
- 实测：E1 `/api/backtest/parameter-grid` 3 次全 200、available=true count=20；E2 20/20 格 tooltip 真实值逐格与 `items[].annual_return_pct` 一致；E3 四角轴向实测（左下 5/-4%、右下 5/-8%、左上 20/-4%、右上 20/-8%）全 ✅；E4 点格开抽屉，topN/止损/年化/回撤/夏普/笔数/触发止损/窗口 8 字段全对拍；E5「未验证 · 仅供研究参考」+ caveat + 窗口 2024-11-04~2026-10-30 全上屏，原型示意文案零命中；E6 路由拦截 available=false → data-empty=1、canvas=0、空态文案正确（仅测试期拦截）；E7 curve/mheat/8 统计卡零回归、console 0、build EXIT=0
- 反例：无示意值/无补 0、server.py+package.json 零 diff、`config.param_scan` 死路径与「当前无端点」文案清零、未验证口径原样上屏、pheat 以外零改动、点格交互可用
- 数据口径：未动清洗/填充/回测计算、未写库、null 不画不补 0、caveat 原样上屏；指标来源仅消费 parameter-grid 单端点、未接 indicators/、未引入第三套复权口径；未成交=items 自带 n_unfilled 但不在派单字段清单内未展示
- 遗留：CAVEAT 2 条——①色阶 min/max 代码级核验（打包内 echarts 实例注册表不对外暴露，数值已 20/20 对拍）；②当前 20 格年化全负属真实结果，未截断未改色
- 边界：未 commit/push，未 `git add .`；未改后端；未写复核报告
- 结论：交付完成，待 PM 受理 + 亲跑粗评（点格开抽屉）→ R11 DS-QA-280 → 结案评审（结案预取 PM-1341）
