# 交付 DS-DEV-030 续令② · 产品体验补全：搜索接线 + 首页核心信息 + 联动闭环

【交付】
任务对应：DS-DEV-030 续令②（索引 #471-2，P0，闸门① 放行后开工）
线别：系统线
改了什么（git 改动文件清单）：
- 后端 `web/server.py`：①breadth 端点**去重重写**（原文件存在两处重复 `@app.get("/api/market/breadth")` 定义——本回合坐实并合并；改 trade_calendar 最近开市日回退 + stock_daily 单次扫描聚合，原 5 次分扫 ~11.4s → 1 次；返回体加 `as_of`）②新增 `GET /api/search?q=`（stock_meta 代码+名称模糊匹配，mode=ro，限 20 条，空 q 空态）
- 前端 `web/src/api.ts`：`api.search()` + `SearchResp` 类型 + `MarketBreadthResp.as_of`
- 前端 `web/src/components/common/StockSearch.tsx`：接通 `/api/search`（代码/名称双检索、结果行整行可点、状态 Tag、空态/加载态）
- 前端 `web/src/components/DashboardView.tsx`：市场宽度/量能卡消费 breadth 实值 + as_of 徽标 + 零值引导空态
- 前端 `web/src/components/layout/BottomBar.tsx`：成交流水 `onRow` 整行点击 → SELECT_STOCK（R-C）
- 前端 `web/src/copy.ts`：EMPTY_GUIDE 空态引导文案统一收录（R-D）
- 前端白色残留清扫（R-D/PM-754）：7 组件 19 处内联硬编码色（#fff/#fafbfc/#eef0f3）→ CSS 变量
零改动：R-1/R-2/R-3 与续令① 已验收代码（grep 复核在位）、indices 端点、indicators、demo、生产库（wal 0 字节）

## 一、R-A 搜索接线（P0 · 旅程断点之首）

- **后端新增 `GET /api/search?q=`**（派单授权项）：stock_meta 代码+名称模糊匹配，mode=ro，限 20 条，空 q 空态不报错
- StockSearch 接通：输入 600519 / 茅台 → 双向命中 → 结果行点击 → SELECT_STOCK → 抽屉打开（闭环）
- ⌘K 唤起可用（续令① 已接，本单验证）
- **实测**：`/api/search?q=600519` → `{"code":"sh.600519","name":"贵州茅台"}`；`?q=茅台` 同命中；Playwright 全旅程：⌘K → fill 600519 → Enter → 结果列表（截图 01）→ 点击 → 抽屉「标的详情 · sh.600519」打开（截图 02）

## 二、R-B 首页核心信息接线（P0 · 第一印象）

- **后端 breadth 去重重写**：坐实原文件两处重复定义（FastAPI 首个注册生效）→ 合并为单定义；取数口径同 indices（trade_calendar 最近开市日回退，周日不空窗）；stock_daily **单次扫描聚合**（SUM CASE 涨/平/跌 + 量能，替代原 5 次分扫 11.4s）；返回体加 `as_of`
- **实测**：`/api/market/breadth` → `{"trade_date":"2026-11-27","as_of":"2026-11-27","up":5020,"flat":25,"down":174,"volume":139554761704,"amount":1999484825436,...}`
- DashboardView 市场宽度/量能卡消费实值 + `as_of` 徽标 + 零值引导空态（"暂无数据 · 可点击「同步数据」"）
- **实测**（Playwright innerText）：`市场宽度 as_of 2026-11-27 上涨 5,020 平盘 25 下跌 174 …量能分析 as_of 2026-11-27 成交额 1,999,484,825,436`（截图 03）

## 三、R-C 成交流水行点击联动（P1 · 交互闭环）

- BottomBar 流水表 `onRow` 整行点击 → `dispatch SELECT_STOCK(code)` → 抽屉打开切对应股票（与 Sidebar/搜索同口径）
- **实测**：点击流水 id62 行（sh.600004）→ 抽屉「标的详情 · sh.600004」打开（截图 04）。注：首轮自动化失败系测试选择器命中盯盘页持仓表（无 handler 的另一张表），作用域限定 BottomBar tabpane 后复测通过——非功能缺陷，如实登记

## 四、R-D 空态引导 + 深色白色残留（P1 · PM-754 并入）

- **空态引导**：宽度/量能零值不再裸"——"改引导空态（"暂无数据 · 可点击「同步数据」同步后查看"）；文案统一收录 `copy.ts EMPTY_GUIDE`（notSynced/comingSoon/noSource/noWatchlist，基线 DS-DEV-031 落地后并入）
- **白色残留清扫**：7 组件 **19 处**内联硬编码色（#fff/#fafbfc/#eef0f3）→ CSS 变量（WatchView 左栏+TradingChart 容器等深色盯盘页白色残留块根治）
- **实测**：深色盯盘页内联白底残留断言 = **0**（截图 05）；深色首页全景（截图 06）

## 五、产品验收五问对照（续令② §三）

| 五问 | 判据 | 结果 |
|---|---|---|
| 1 第一印象 | 宽度/成交额/指数卡三区真实数值 as_of 一致 | ✅ 三区 as_of 全 2026-11-27（宽度 5020/25/174、成交额 2.0 万亿、指数 7 卡） |
| 2 核心旅程 | 搜索→抽屉 ≤3 步；流水→抽屉 1 步 | ✅ ⌘K→输入→点击=3 步（截图 01/02）；流水行点击=1 步（截图 04） |
| 3 空态体验 | 无裸"—"；空态有引导 | ✅ 宽度/量能零值引导空态；EMPTY_GUIDE 收录 copy.ts |
| 4 交互闭环 | 顶栏/流水/自选股可点击元素真实响应 | ✅ 搜索行→抽屉、流水行→抽屉、侧栏菜单/自选股（续令①）全接线 |
| 5 外观质感 | 与续令① 合并两态截图 | ✅ data/dsdev030/ 累计 14 张（浅/深全景+各特写） |

## 六、三必答

- **数据口径声明**：零清洗/填充改动。生产库零写（wal 0 字节）；/api/search 与 breadth 均 mode=ro 只读；breadth 数值来自端点实读（stock_daily 11-27 真实聚合），非交易日回退口径与 indices 一致；空态如实+引导文案不造数。
- **指标来源声明**：零指标计算改动，未动 indicators/ 与判据权重；breadth 为 stock_daily 当日收开关系计数（事实统计，AR-066 §一.1 白名单口径）；搜索为 stock_meta 事实检索。
- **未成交/未执行记录**：无新信号无成交假设；截图全程只读 GET（search/breadth/universe/trades/review）；无写接口调用。

## 七、验收对照（续令② 隐含门槛 + PM-754 并入项）

| 判据 | 结果 |
|---|---|
| 输入"600519"出结果、点击开抽屉 | ✅（截图 01/02） |
| ⌘K 可唤起 | ✅ |
| 市场宽度 8 项真实数值（对照 curl） | ✅ as_of=2026-11-27（up 5020/flat 25/down 174/涨跌停连板炸板 0——limit 族表当日无数据如实 0） |
| as_of 一致 | ✅ 宽度/量能/指数三区全 2026-11-27 |
| 流水 id62 行点击 → 抽屉 sh.600004 | ✅（截图 04） |
| 深色盯盘页 2 处白色残留 | ✅ 19 处全清扫，断言=0（截图 05） |
| 搜索下拉结果展示闭环 | ✅ 结果列表+状态 Tag+整行可点+点击关弹开抽屉 |
| npm run build / console | ✅ tsc 零错（console 仅 favicon 404 资源缺失，如实登记） |
| R11 | 待 PM 五问重跑后与主体/续令① 合并派 |

## 八、遗留/风险（报 PM 裁定）

1. breadth 性能：单扫聚合后实测约 4–5s（仍无索引可用，加索引属生产库写须数据工程六步另单）；前端已异步不阻塞他卡。
2. 涨停/跌停/连板/炸板当日值 0：limit 族表（DA-CMN-19）数据截止与 stock_daily 对齐情况待核，如实返回 0 未造数；max_board/prev_limit_perf 仍待补（同主体登记）。
3. stock_meta.status 值为 "1"（非中文"正常"）：前端 Tag 按 "正常" 判断未命中降级为原值 Tag——口径归数据字典域，未擅改，如实登记。
4. favicon 404 清理项（同续令①）。

## 九、边界自查

不动续令① 范围与主体 R-1/R-2/R-3 ✅（grep 复核在位）/ 不造数 ✅ / 不改判据·指标·indicators ✅ / 生产库零写（search mode=ro）✅ / 演示选股卡去留未动（归 DS-DEV-031+用户拍板）✅ / 未 git add·commit·push ✅ / 含代码改动 → 与主体/续令① 合并派 R11 ✅

## 十、产出

本交付件；后端 web/server.py（breadth 去重重写+/api/search）；前端 6 文件（api.ts/StockSearch/DashboardView/BottomBar/copy.ts + 白色清扫 7 组件）；npm run build 通过；截图 `data/dsdev030/` 累计 14 张（续令② 新增 6 张：搜索下拉/搜索联动抽屉/宽度卡实值/流水联动/深色盯盘/深色首页）。

*开发 · 2026-11-29 · DEV-032 · DS-DEV-030 续令② · R-A 搜索闭环实测命中 / R-B 宽度实值 as_of=11-27 / R-C 流水行点击联动 / R-D 19 处白色残留清零+引导空态 · build 过+红线全过+6 截图 · 生产库零写 · 待 PM 五问重跑+合并派 R11*