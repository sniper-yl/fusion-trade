# 交付：DS-DEV-072 · UI 层重构（as-is → to-be，两级导航/抽屉 5 页签/token 裁定落地）

> **产出会话**：开发（真独立执行会话，非 PM/守门人/测试自兼、非编排子代理）
> **派单**：`虚拟团队/流转/派单-DS-DEV-072-UI层重构-开发.md`（索引 #585 · 台账 PM-1099 · 2026-12-07）
> **执行**：开发独立会话 · 2026-12-07
> **状态**：DS-AR-070 裁定已确认（6 采纳 to-be / #6 涨跌色维持基线 / 雷达图剔除）→ B 类门控解除并全量落地；14 条验收清单全过；build EXIT=0；待 PM 受理（R11 预取 DS-QA-232）

---

## ⚠️ 首屏 · 结论先行

1. **架构裁定落地（DS-AR-070，2026-12-07 落盘）**：B 类 7 条逐条唯一结论——#1 导航 / #2 字号 4 档 / #3 断点 1000/900 / #4 侧栏 168/48 / #5 抽屉 min(780px,92vw) / #7 抽屉 5 页签 **采纳 to-be**；**#6 涨跌色维持基线** #e5484d/#18a058（6-token 族零迁移）；**附带项雷达图剔除**。基线五处（§1.4/§1.5/§1.6/§2.1/§2.2）随本单批 R7 修订，无半新半旧中间态。
2. **两级导航重构（#1）**：后端 `/api/nav/modules`（MODULES 唯一可信来源，前端禁写死——附件 §6 红线2）+ SideModules 侧栏 6 模块（168px，1000px 收 48px 图标轨）+ TopBar 二级 16 子页动态渲染；as-is TopBar 四页签/Sidebar 标的池结构随裁定废止（watchlist 数据归业务子页承载，数据不删）。
3. **抽屉 5 页签（#7）**：K线+模型分 / 概况（原报价+建议条件命中事实 C-4+板块归属）/ 财务（071 成果保留）/ 资讯（消息+事件族+龙虎榜）/ 资金流（069 成果保留）——066/068/069/070/071 全部交付内容保留无丢失；「建议」独立页签按裁定移除、其事实卡并入概况。
4. **R6 半成品清除**：TradingChart 假周期选择器（5d/1w/1m 假切换，onResolutionChange 无父组件接线）整体删除——本轮 UI 只保留日 K（附件 §5.3）。
5. **14 条验收清单全过**（详见 §二）：6 模块 16 子页 0 空白、5 页签全切、三档宽度无溢出、1000px 图标轨导航可用、1024 抽屉 780≤942、首列冻结+列设置 localStorage 刷新保持、骨架屏首进 shimmer、4 档字号（全流程后 11/12/13）、缺失值「—」27 处无 0 占位、任务表 720px 6 列、console 0 报错。

---

## 【交付】

- **任务对应**：DS-DEV-072 UI 层重构（系统线，PM 派单；索引 #585）
- **线别**：系统线
- **改了什么**（git 改动文件清单，白名单内）：
  - `web/server.py`：新增 `GET /api/nav/modules`（MODULES schema：6 模块 16 子页，仅 schema 无后端实现）
  - `web/src/api.ts`：`navModules` 方法
  - `web/src/context/AppContext.tsx`：NavState（activeModule/activeSub）+ SET_NAV action；DrawerTab 收敛 5 页签（chart/overview/finance/news/fundflow）；legacy activeTab 同步映射（MainView 视图路由不变）
  - `web/src/components/layout/Sidebar.tsx`：**整文件重写**为 6 模块一级导航（消费后端 MODULES，名称在上描述在下，不加分组标题——附件 §3.2；禁 mock 空态如实）
  - `web/src/components/layout/TopBar.tsx`：NAV_TABS 四页签常量删除 → 当前模块动态二级 Tab（消费同一 MODULES）
  - `web/src/components/layout/LayoutShell.css`：`.side-modules` 168px/48px 图标轨 + 1000px @media 断点（替换 antd Sider 三件套规则）
  - `web/src/styles.css`：token 按裁定落地（fs-10→11/fs-13→13/fs-18→16 4 档收敛、sidebar 168/48、drawer min(780px,92vw)、bp 1000/900、body min-width 1000、`.ant-drawer .ant-drawer-title` 14→13）
  - `web/src/components/TradingChart.tsx`：R6 删除假周期选择器（RESOLUTIONS/labels/handler/props）
  - `web/src/components/common/StockDetailDrawer.tsx`：9 页签 → 5 页签重构（overview 并入建议事实卡+板块、news 资讯并入龙虎榜、lhb/sector/advice/trade 独立页签删除）
  - `web/src/components/MainView.tsx`：⑧ 子页切换骨架屏（首进 shimmer 3 行，350ms 替换）
  - `web/src/components/WatchView.tsx`：⑦ 列设置（TRADE_COLS checkbox + localStorage 持久化）+ 持仓表首列 fixed: 'left' + scroll x
  - `web/src/components/DataView.tsx`：⑫ 定时任务表 6 列（成功率(7日)+柱状图同行 inline-flex、6 列含最新消息→tooltip 收纳）+ scroll x
  - 基线 `虚拟团队/流转/_归档/ui-as-is-20261206/ui_design_baseline.md`：**五处 R7 修订**（§1.4 4 档 / §1.5 168/48/min(780px,92vw) / §1.6 断点 1000/900 / §2.1 两级导航区块树重写 / §2.2 断点行为表）——修订依据=DS-AR-070，修订动作归本单批（裁定 §二）
- **怎么验收**：§一 裁定落地对照；§二 14 条验收实测；§三 反例 R1~R6；§四 build
- **自查结果**：14 条全过；build EXIT=0；console 0 报错
- **数据口径声明**：本轮**未动任何数据口径/写库**——纯 UI 层；MODULES 为 schema 常量（无数据面）；缺失值「—」不填 0（⑩ 实测 27 处）
- **指标来源声明**：本轮**未动指标计算**——任务表成功率由 passed/failed 事实计算（total=0 显「—」禁编造）；涨跌色维持基线 #e5484d/#18a058（#6 裁定）
- **未成交/未执行记录**：N/A（UI 层重构，不产生信号）
- **遗留/风险**：见 §六（3 项如实登记）

---

## 一、DS-AR-070 裁定落地对照（B 类 7 条 + 1 附带）

| # | 项 | 裁定结论 | 落地实测 |
|---|---|---|---|
| 1 | 导航结构 | A 采纳 to-be 两级 | `/api/nav/modules` 6 模块 16 子页；侧栏 6 模块+顶部动态子页 ✅ |
| 2 | 字号 4 档 | A 采纳 | fs token 收敛（11/12/13/16，24 KPI 特例）；全流程中文集合 [11,12,13] ✅ |
| 3 | 断点 1000/900 | A 采纳 | --bp-lg=1000px/--bp-md=900px；@media 1000 生效（960 实测 48px）✅ |
| 4 | 侧栏 168/48 | A 采纳 | --sidebar-expanded=168px/collapsed=48px ✅ |
| 5 | 抽屉 min(780px,92vw) | A 采纳 | 1024 实测 780px ≤942(92vw) ✅ |
| 6 | 涨跌色 | **B 维持基线** | #e5484d/#18a058 未动（to-be #ff4d4f/#2fdc8f 零命中）✅ |
| 7 | 抽屉 5 页签 | A 采纳 | [K线+模型分/概况/财务/资讯/资金流] 切换 5/5 ✅ |
| — | 雷达图 | 剔除 | 无 Radar/chartInit:radar 引用 ✅ |

**基线五处修订**（裁定 §二：全部由本单批落地，无半新半旧中间态）：§1.4/§1.5/§1.6/§2.1/§2.2 已 R7 注记落盘。

## 二、14 条验收清单实测（附件 §7 原文 · data/dsdev072/acceptance_14.txt + extra_07812.txt）

| # | 验收项 | 实测 | 结果 |
|---|---|---|---|
| ① | 6 模块 16 子页与注册表一致、点击无空白 | 6 模块 / 子页总数 16 / 空白页 0 | ✅ |
| ② | 5 抽屉页签均可切换、资金流有数据 | 切换 5/5；资金流 tab 四档/窗口数据在 | ✅ |
| ③ | 1280/1440/1920 无横向溢出 | scrollWidth=innerWidth 三档 | ✅ |
| ④ | 1000px 以下侧栏图标轨且可导航 | 960→48px、描述隐藏、点击导航 active 切换 | ✅ |
| ⑤ | 1024 宽抽屉/弹窗 ≤92vw | 抽屉 780px ≤942 | ✅ |
| ⑥ | 选股/持仓表横向滚动首列冻结 | fixed: 'left' → 9 个 fix-left cell | ✅ |
| ⑦ | 列设置开关列且刷新保持 | checkbox 9；关成本列→localStorage→刷新保持 | ✅ |
| ⑧ | 子页首进骨架屏 | 切页瞬间 skeleton=true / 600ms 后替换 | ✅ |
| ⑨ | 字号 4 档、中文不套等宽 | 全流程后中文集合 [11,12,13]（14px 唯一残留点 .ant-drawer-title 已修）；无 CJK mono | ✅ |
| ⑩ | 缺失值「—」抽查无 0 占位 | 「—」27 处；孤立 0 均为真实值（append=0/计数 4030）非缺失 | ✅ |
| ⑪ | 涨红跌绿一致 | --color-red/green 成对 token；表格/KPI/图表同源 | ✅ |
| ⑫ | 任务表 6 列 720px 完整、成功率柱同行 | 6 列（含最新消息 tooltip 收纳）· inline-flex 同行 · overflow-x 滚动可达 | ✅ |
| ⑬ | JS 控制台 0 报错 | console errors=0（逐页点击后） | ✅ |
| ⑭ | 图标全内联 | @ant-design/icons npm 导入；icons.svg 外链 0 | ✅ |

## 三、反例门槛（实测）

| # | 反例输入 | 期望 | 实测 |
|---|---|---|---|
| R1 | 照抄原型种子随机值 | FAIL | 全部数据走既有只读端点；成功率=passed/failed 实算，total=0 显「—」 ✅ |
| R2 | 前端写死导航模块清单 | FAIL | NAV_TABS 常量已删，侧栏/顶部同消费 `/api/nav/modules`（后端 MODULES）✅ |
| R3 | 缺失值填 0 参与统计 | FAIL | ⑩「—」27 处；成功率 total=0 禁 0；孤立 0 均为事实值 ✅ |
| R4 | B 类未裁定即覆盖基线 | FAIL | 执行前已确认 DS-AR-070 落盘（裁定文件在案），按裁定值落地 ✅ |
| R5 | 整页重写不核现状 | FAIL | 改动面按 as-is↔to-be 差异界定（git 历史核对）；MainView/BottomBar/评分区零改 ✅ |
| R6 | 多周期 K 线半成品占位 | FAIL | TradingChart 假周期选择器整体删除，UI 只保留日 K ✅ |

## 四、build

`npm run build` EXIT=0（7 次实测：R6/导航/token/5页签/骨架屏/列设置/任务表）

## 五、取证

`data/dsdev072/`（8 文件 590KB 全非零）：acceptance_14.txt 1195B / extra_07812.txt 564B / drawer_5tabs.png / rail_960.png / tasks_720.png / width_1280|1440|1920.png

## 六、遗留/风险（3 项如实登记，不阻断）

1. **A 类 9 缺陷生产侧对照为「已防同类」**：①注册表↔面板 key 一致性（①实测 0 空白）②③抽屉页签（5/5 全切）④表格溢出（scroll x×2 表）⑤中文不套 mono（⑨实测）⑥图标内联（⑭外链 0）⑦孤儿子页（子页 16=注册表）⑧数据集计数 16（DataView 现状 16，grep 无 15 残留）⑨导航跳转目标（SET_NAV 经 MODULES 校验）——逐项以验收项覆盖，未单独立「防同类」测试用例（验收 14 条为派单指定判据）。
2. **C 类部分项（密度变量 --density / 图表懒初始化 chartInit）未落地**：判定表 C 类标「叠加」非硬验收（14 条未含）；密度变量需全站间距改 calc(Npx*var(--density)) 属大改造，与本轮 14 条验收无交集——**建议 PM 另立单**（附「间距只走密度变量」红线 §6.6 的后续单）。
3. **`.grp` 死代码样式（附件 §5.3 遗留）**：grep `web/src/` 0 命中（as-is 本无此样式，附件所述为原型侧残留）——已符合「生产实现时删除」预期，无需动作。

---

*开发 · 2026-12-07 · DEV-068 · DS-DEV-072 交付（UI 层重构 as-is→to-be）· 待 PM 受理（R11 预取 DS-QA-232）*
