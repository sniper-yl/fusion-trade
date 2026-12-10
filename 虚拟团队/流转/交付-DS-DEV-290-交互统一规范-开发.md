# 交付：DS-DEV-290 · 交互统一规范（统一个股详情抽屉 + 热区规则 + 中文命名 + 设置参数说明）

任务对应：DS-DEV-290（索引 #607）· 派单 PM-1220 · R11 预取 DS-QA-255 · 结案预取 PM-1221
线别：系统线（前端交互层；含 1 行后端导航文案）
优先级：P0
基线：在 086R + 087 未提交改动之上继续；未回退、未覆盖前单成果。

## 一、改动文件（git 工作区未提交）

| 文件 | 改动 |
|---|---|
| `web/src/labels.ts`（新增） | 任务 8 项 / 数据集 27 项 / 参数 20 项中文映射（查不到原样回显，不臆造） |
| `web/src/runtime-config.ts`（新增） | 4 个运行时阈值的前端本地暂存（localStorage + useSyncExternalStore），明确仅影响前端展示 |
| `web/src/components/SettingsView.tsx` | 参数名点击/hover 出说明；4 个运行时阈值可编辑；口径/策略常量 `只读` Tag；保留密度滑块 |
| `web/src/components/DataView.tsx` | 任务/数据集中文名 + 原始 ID 副标题；明细弹窗统一改右侧 Drawer；新鲜度阈值行接运行时阈值 |
| `web/src/components/DashboardView.tsx` | 涨停池/炸板池行→个股抽屉（废弃无 K 线弹窗）；天梯股票 chip 一步直达抽屉；明细统一抽屉；今日信号双请求合并为一次 |
| `web/src/components/WatchView.tsx` | Top20 模型批次行→个股抽屉；交易记录行→个股抽屉、结算改为行内「结算」入口开右侧抽屉；明细统一抽屉 |
| `web/src/components/BacktestView.tsx` | 月度/年度/链路明细由居中弹窗改为右侧 Drawer（个股行仍走统一抽屉） |
| `web/src/styles.css` | 新增 `.ft-clickable`（cursor:pointer + hover 高亮/下划线），A8 视觉提示 |
| `web/server.py` | `/api/nav/modules` 中 `bt` 模块 `title`: 验证 → 回测验证（1 行；前端禁写死清单，故改注册表） |
| `web/evidence_290_interaction.mjs`（新增） | J1~J7 真实点击断言脚本 |

说明：`BacktestView/DashboardView/WatchView/DataView/api.ts/TopBar/LazyChart/AppContext` 的其它 hunk 属 086R/087 既有未提交改动，本单只在其上增量，未回退。

## 二、逐项完成情况

### A 类·统一个股抽屉（J1/J2）
- Top20 模型批次 20 行：行点击 → `StockDetailDrawer` 5 页签（实测 20 行、tabs=5）。
- 涨停池 8 行 → 抽屉；炸板池 8 行 → 抽屉（原涨停池无 K 线弹窗已删除）。
- 天梯：股票 chip 点击 → 一步直达抽屉；分组行仍开「涨停梯队」名单（仅板级分组查看，列表行再点直达抽屉）。
- 交易记录 9 行 → 抽屉；原结算信息改为行内「结算」链接开右侧明细抽屉（仍可复核该笔开平仓字段）。
- 信号台账 9 行 → 抽屉（继承 087）。
- 复用 `StockDetailDrawer` + `AppContext`（SELECT_STOCK），未新造抽屉/全局状态（R5 拒）。
- 全站残留检查：个股点击路径无居中弹窗；月度/年度/链路/任务/质检等非个股明细统一为右侧 Drawer；仅「口径/参数说明」保留轻量 modal（派单 §一 A3 允许）。

### B 类·中文命名（J4）
- 定时任务 8 项：服务心跳 / 进程存活检查 / 磁盘空间检查 / 数据库容量检查 / 日志错误率检查 / 数据新鲜度检查 / 内存占用检查 / L2 业务指标；技术 ID 退为同格副标题 + `title` hover。
- 数据集 27 项全部中文（派单列 16 项全覆盖，另补 11 项同规则）：每日市值/股票日线/实时查询…；原始 ID 副标题保留。
- 菜单「验证」→「回测验证」（`/api/nav/modules` 实返验证）。

### C 类·设置页参数说明（J3）
- 参数名：hover 出 Tooltip、点击开说明弹层（含中文名/原始 ID/当前值/可编辑性/说明）。
- 可编辑：新鲜度预警天数、质检抽样条数、对拍一致率下限、因子覆盖下限（4 个 InputNumber，本地暂存并标 `本地暂存`；页脚显式说明后端配置写接口未接入、仅影响前端展示口径）。
- 只读：缺失值口径 / 任务成功率下限 / 全部交易风控参数 / 全部 UI 开关（`只读` Tag，红线 R3 拒）。

### D 类·交互健壮性（J5/J6）
- A6：今日信号原先重复请求 `/api/signals` 两次，合并为一次；点击 3 次采样 776/780/807ms 稳定打开抽屉。
- A7：明细抽屉（×/Esc/点遮罩）三路径实测可关，关后可再次点击；个股抽屉 Esc 可关且不遮挡。
- A8：`.ft-clickable` 统一 cursor/hover 高亮/下划线；表格行保持 antd 行 hover。

## 三、判据自测（证据：`data/dsdev290/interaction.log` + `interaction.json`）

| 判据 | 结果 | 实测摘要 |
|---|---|---|
| J1 统一个股抽屉 | PASS | Top20/涨停池/交易记录/信号台账 tabs=5；天梯 chip 直达 |
| J2 四形态归一 | PASS | 个股路径全抽屉；涨停池无 K 线弹窗已删除；非个股明细统一右侧抽屉 |
| J3 设置页说明 | PASS | 参数名点击出说明；4 可编辑 + 常量只读（inputs=4，readonly=6） |
| J4 中文命名 | PASS | 任务/数据集首列中文 + 原始 ID 副标题；菜单「回测验证」 |
| J5 弹层可关闭 | PASS | 明细抽屉 esc/x/mask 三路径全可关；抽屉关后可复点 |
| J6 点击稳定 | PASS | 今日信号 3 次采样全开，776~807ms |
| J7 build/console | PASS | `npm run build` EXIT=0；console/pageerror=0（20/20） |
| 回归 | PASS | 086R 二级菜单 80/80 OK、BAD=0（`verify_086r.log`） |

脚本：`node evidence_290_interaction.mjs ../data/dsdev290` → `SUMMARY total=20 pass=20 fail=0`。

## 四、数据与口径声明

- 未写库、未改任何数据集/清洗规则/指标计算；无造数、无示意值；缺值仍显「—」。
- 无源面板（指数成分股、区间样本股、资金流板块等）保持如实空态。
- 运行时阈值仅前端本地暂存，未写入 config，不影响后端告警与 monitor 判定（页脚已明示）。
- 未改台账/索引/流水/角色文件/其他任务单。

## 五、遗留与风险

1. 后端配置写接口未接入：4 个运行时阈值的编辑结果只在本浏览器生效，跨端不同步；需另立单接配置 API 后才算持久化。
2. 交易记录：行点击语义由「结算弹窗」调整为「个股抽屉」，结算改为行内链接（290 统一口径，087 的结算信息未丢失）。
3. 分年度/月度/链路/任务/质检明细改为右侧抽屉但无 5 页签（非个股，按「明细形态统一」处理）；若验收要求这些也套个股 5 页签，需另定。
4. 天梯分组行仍会先显示板级名单（派单 A2 允许「名单卡仅用于板级分组查看」），股票 chip 已一步直达。
5. 自选盯盘仍无 watchlist 数据源（0 行，接线在位）；指数成分股/分区间样本股无源。
6. 服务已重启加载新 dist 与 nav 注册表（8788，HTTP 200）。

## 六、取证

`data/dsdev290/`：build.log、interaction.log/json、http_check.log、server_restart.log、verify_086r.log、J1a/J1b/J2a/J2c/J2c2/J2d/J3a/J3d/J4b/J4c 截图、nav-1440/1280、perf/trade、final-page.png；脚本 `web/evidence_290_interaction.mjs`。

## 七、台账取号自证

`grep "^## 回合 DEV-" 虚拟团队/05-台账.md` 末条 = **DEV-072**（DS-DEV-076）→ 本单应取 **DEV-073**（按 §五.1 由 PM 登记，开发不写台账）。

产出会话：开发（本会话） · 2026-12-09
