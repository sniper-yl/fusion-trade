---
task_id: DS-DEV-306
stage: dev
role: dev
---

# 完成回执：DS-DEV-306（dev 阶段，角色 dev）· 参数敏感性热力图前端接线

- 交付件：`虚拟团队/流转/交付-DS-DEV-306-参数敏感性热力图前端接线-开发.md`（首行合规；三必答在位）
- 台账：回合 DEV-075
- 前置状态如实登记：任务卡 `state=dev`、`pending_at[dev]` 已由 advance 登记、索引 #630=执行中；上一轮 DONE 因「无 PENDING 投递登记」被拒，本次PENDING 已补投后再落盘
- 改动文件（未提交）：`web/src/api.ts`（+22 行 `backtestParameterGrid()` 只读方法）、`web/src/components/BacktestView.tsx`（+65/-22 pheat 接线、抽屉、死路径清理）；`web/server.py` 的 73 行变更属 DS-DEV-308 新端点，非本单
- 实测（`data/dsdev306/pheat_assert.txt` 原样）：E1 `/api/backtest/parameter-grid` 3 次 200 · available=true count=20；E2/E3 20/20 逐格与 items[] 一致、四角轴向正确、x=止损线 y=topN；E4 点格抽屉 8 字段对拍全 ✅；E5 verification_status「未验证 · 仅供研究参考」+ caveat + 统计窗口 + 格数 20 在位、原型示意文案 0；E6 「当前无端点」文案 false；E7 curve/mheat canvas 各 1、8 统计卡在位、console 0
- 取证：`data/dsdev306/` 5 件（diff_stat.txt、pheat_assert.txt、perf_page.png、pheat_click.png、pheat_unavailable.png）
- CAVEAT 1 条：色阶极值为代码级核验，未在浏览器逐色取色
- 未 commit / push；无 production / data 写入，无 mock；无 QA
