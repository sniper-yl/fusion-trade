---
task_id: DS-DEV-087
stage: dev
role: dev
---

# 完成回执：DS-DEV-087（dev 阶段，角色 dev）· UI 交互对齐原型

- 交付件：虚拟团队/流转/交付-DS-DEV-087-UI交互对齐原型-开发.md
- 派单：虚拟团队/流转/派单-DS-DEV-087-UI交互对齐原型-开发.md（PM-1191）；R11 预取 DS-QA-251
- 取证：data/dsdev087/ 29 件 3,287,706 字节（find -size 0 = 0）
- 改动文件（未提交，086R 未提交改动之上继续、未回退）：web/src/components/DashboardView.tsx / WatchView.tsx / BacktestView.tsx / DataView.tsx / SettingsView.tsx / common/LazyChart.tsx / context/AppContext.tsx；新增 web/evidence_087_interaction.mjs
- 实测：A 类行点击→抽屉 A1b 今日信号 8 行、A4 信号台账 9 行、A5 指数卡、A6 涨跌分布桶、A7 连板天梯→涨停梯队→个股抽屉；C 类 5 页签 5/5 可切换（K线+模型分/概况/财务/资讯/资金流，财务如实「—」）；B 类 13 处逐条弹窗/抽屉（涨停池 8、交易记录 9、分年度 3、定时任务 8、质检 4、新鲜度 27 行均 PASS）；J4 文案-行为有数据行无句柄=0；J5 模块 6/6、16 子页 16/16、二级菜单 80/80 OK、console/pageerror=0；J6 BUILD_EXIT=0、8788 GET / = 200
- 机器断言：`node evidence_087_interaction.mjs` SUMMARY total=29 pass=27 fail=2（fail 仅 A2 当前持仓 / A3 最近成交无数据行，onRow 已接）；`node evidence_verify_086r.mjs` 80/80 bad=[]
- 反例：R1 五页签非单页可点（5/5 PASS）/ R2 无造数无 mock（缺值 DSH「—」）/ R3 只给原型 note 明确的表加点击 / R4 复用 StockDetailDrawer+AppContext（未新造抽屉，仅枚举加 'table'）/ R5 072~076 成果无回归
- 数据口径：未动数据清洗/填充、未写库、未改数据集；弹窗与抽屉全消费既有只读接口
- 遗留：A2/A3 及自选盯盘/新进/跌出/因子表现/触发记录/链路时延等空表已接 onRow、数据到位即生效；自选盯盘无 watchlist 源；指数成分股/区间样本股无源如实空态；告警规则引擎未接入已改文案
- 边界：未 commit/push，未改台账/索引/流水/角色文件/其他任务单（§五 归 PM）
- 结论：交互接线交付完成，待 PM 粗评与 R11 DS-QA-251 独立复核
- 产出会话：开发（本会话）
