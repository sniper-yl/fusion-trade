---
task_id: DS-DEV-307
stage: dev
role: dev
---

# 完成回执：DS-DEV-307（dev 阶段，角色 dev）· DS-DEV-297 补件（板块 5 日动量表落地主仓）

- 交付件：`虚拟团队/流转/交付-DS-DEV-307-DS-DEV-297补件-板块5日动量表落地主仓-开发.md`（首行合规，影响面回执 + 与原 patch 异同 + 三必答齐全）
- 台账：回合 DEV-076
- 改动文件（未提交）：`web/src/components/DashboardView.tsx` 仅 2 个 hunk——补 `txtSort` 本地辅助函数（HEAD 缺、patch 依赖）+「板块 5 日动量」卡落地（dataSource `[]`→`quadItems`、extra 加「· N 行业」、行业/5日两列 sorter、趋势/相位恒「—」、新 Note、旧失实文案删除）
- 实测（`data/dsdev307/`，脚本 `web/evidence_ui_307.mjs`）：E2 渲染 31 行=接口 count、extra「斜率=加速度 · 31 行业」、表头四列逐字不变；E4「5日」31/31 逐行 === `fmtPct(ret_5d)`；E5 5日 升/降/三击还原 + 行业 zh-CN 升/降/还原 全过；E6 31 行趋势/相位全「—」；E3 旧文案源码 0 命中、新空态 + 数据源 Note 在位；E7 quad 页面请求 1 次（与象限图共用）、canvas 2、console 0、build EXIT=0
- 反例：R1 未编造趋势/相位 / R2 server.py+api.ts 本单零 hunk / R3 仅 2 hunk 不越界 / R4 未带 296/298 / R5 列名列序不变
- 数据口径：未动清洗/填充、未写库、未新增请求、`ret_5d` 按既有 `fmtPct` 口径、缺失「—」未填 0；指标来源 `/api/sector/quad` 单端点（自带未验证标注）、未接 indicators/、未引入第三套复权口径；未成交=N/A
- 遗留：CAVEAT 3 条——①新空态文案未 live 触发（接口恒 31 行，已落源码未造数）；②「5日」排序 null 排最后分支无真实缺值样本；③`scroll={{y:230}}` 沿用原 patch 固定高度
- 边界：未 commit/push，未 `git add .`；未改后端；未写复核报告；未带 296/298 hunk
- 结论：交付完成，待 PM 受理 + 亲跑粗评（逐行数值断言 + 两列排序）→ R11 DS-QA-282 → 结案评审（结案预取 PM-1343）
