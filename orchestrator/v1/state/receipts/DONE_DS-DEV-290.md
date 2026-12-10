---
task_id: DS-DEV-290
stage: dev
role: dev
---

# 完成回执：DS-DEV-290（dev 阶段，角色 dev）· 交互统一规范

- 交付件：虚拟团队/流转/交付-DS-DEV-290-交互统一规范-开发.md
- 派单：虚拟团队/流转/派单-DS-DEV-290-交互统一规范-抽屉热区命名-开发.md（PM-1220）；R11 预取 DS-QA-255
- 取证：data/dsdev290/（build.log、interaction.log/json、http_check.log、server_restart.log、verify_086r.log、关键页截图 15 件；0 空件）
- 改动（未提交，086R/087 未提交改动之上增量）：新增 web/src/labels.ts、web/src/runtime-config.ts、web/evidence_290_interaction.mjs；改 SettingsView/DataView/DashboardView/WatchView/BacktestView/styles.css；web/server.py 1 行（bt 模块 title 验证→回测验证）
- 实测：J1/J2 个股点击全统一 StockDetailDrawer 5 页签（Top20 20 行、涨停池 8 行、炸板池 8 行、交易记录 9 行、信号台账 9 行、天梯 chip 直达）；非个股明细统一右侧 Drawer；J3 参数名点击出说明 + 4 运行时阈值可编辑 + 常量只读；J4 任务 8/数据集 27 中文名 + 原始 ID 副标题 + 菜单回测验证；J5 抽屉 ×/Esc/遮罩三路径可关；J6 今日信号 3 次采样 776/780/807ms 全开；J7 BUILD_EXIT=0、console/pageerror=0
- 机器断言：`node evidence_290_interaction.mjs ../data/dsdev290` → SUMMARY total=20 pass=20 fail=0；086R 回归 80/80 OK、BAD=0
- 反例：R1 无两级钻取（chip 直达）/ R2 个股路径无居中弹窗 / R3 口径策略常量只读 / R4 关后不遮挡（J5 全过）/ R5 复用既有抽屉与 AppContext / R6 无造数（缺值「—」）
- 数据口径：未写库、未改数据/指标；运行时阈值仅浏览器本地暂存并在页面明示后端接口未接入
- 遗留：后端配置写接口未接入（阈值本地暂存，跨端不同步）；交易记录结算改为行内链接（信息未丢失）；8788 已重启加载新 dist
- 边界：未 commit/push；未改台账/索引/流水/角色文件/其他任务单
- 结论：交付完成，待 PM 粗评与 R11 DS-QA-255 独立复核
- 产出会话：开发（本会话）
