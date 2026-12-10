# 交付：DS-DEV-086 返工 · 二级菜单错行 + 热力图/漏斗图着色
任务对应：DS-DEV-086（返工）· 索引 #602 · PM-1185 立单 · 粗评 PM-1184 · R11 预取 DS-QA-248 · 结案预取 PM-1186
线别：系统线（前端实现层，仅修用户点名的两项，不推倒重来）

改了什么（git 改动文件清单，未提交，结案统一提交）：
- M web/src/components/layout/TopBar.tsx（数据新鲜度状态条从右侧操作区移出，作为顶栏独立一行；二级 Tab 行宽不再被状态区挤占）
- M web/src/components/layout/TopBar.css（顶栏两行结构 `min-height`+`flex-wrap`；`.nav-tabs` 改 `flex-wrap:wrap`+`row-gap`（与原型 #subtabs 一致）；`.nav-tab` 加 `flex:0 0 auto` + `white-space:nowrap`，杜绝压字竖排）
- M web/src/components/WatchView.tsx（漏斗 `live:trade:funnelbox`：五段结构 + 原型五色 + `sort:'descending'` + `gap:3`；0 值段不显示面积标签；盈利笔数取 review.per_trade 实算，与 attr 累计净值同源）
- M web/src/components/BacktestView.tsx（热力图公共构建器 `buildHeatmapOption` + `heatColorRange()`：visualMap 三档色对齐原型；mheat 用之，pheat 接入同一构建器，数据未到位返回 null → 空态「—」）
- M web/src/styles.css（新增图表着色 token：`--chart-funnel-1..5`、`--chart-heat-neg/mid/pos`，组件经 `tokenColor()` 注入，禁散落硬编码）
- A web/evidence_nav_086r.mjs（多视口二级菜单布局实测）
- A web/evidence_verify_086r.mjs（导航 5 视口×16 页 + 漏斗像素取色 + 热力图容器实测）
- A web/evidence_heat_stub_086r.mjs（热力图着色链路测试桩：route 拦截注入合成曲线，仅验渲染，非线上数据）
- A web/evidence_pagecompare_086r.mjs（J6 逐页对照：原型 file:// 与线上 8788 同视口逐页截图 + 卡片/图表/表列/导航抽取）
- A 虚拟团队/流转/对照表-DS-DEV-086-返工-逐页对照-开发.md（J6 口径：16 页逐页打勾，含差异登记）

取证（不入 git）：data/dsdev086r/ 42 件 5,711,501 字节——16 张线上子页截图（mkt…ui.png）+ 16 张原型同页截图（proto-*.png）+ trade/perf 详情 + nav-1440/1280 + heatmap-stub.png + build.log + server_restart.log + verify_086r.log + nav_layout.log + heatmap_stub.log + page_by_page.json + evidence_log.txt，逐文件非零

怎么验收（可运行、可点击、可复核）：
1. 打开 http://127.0.0.1:8788/ ，顶栏第 1 行为 logo + 二级 Tab + 搜索/提醒/日期/用户，第 2 行右对齐数据新鲜度状态条；16 子页逐页切，二级 Tab 始终单行水平排列（1280/1366/1440/1600/1920 均然）。
2. 机器复核：`cd web && node evidence_verify_086r.mjs ../data/dsdev086r` → 80 行（5 视口×16 页）全 `OK rows=1`，`bad=[]`、`clipped=false`；末段输出漏斗 canvas 取色与热力图容器状态。
3. 漏斗着色：进「实盘 › 交易与监控」，漏斗按原型分色（成交笔数 `#4d9fff` / 按提示执行 `#a08ff0` / 执行后盈利 `#ff4d4f`，0 值段无面积）；线上 canvas 像素取色实测前三色 = `#4d9fff 13155px²`、`#a08ff0 8735px²`、`#ff4d4f 2014px²`（`verify_086r.log`）。
4. 热力图着色链路：`node evidence_heat_stub_086r.mjs ../data/dsdev086r`（测试桩）→ 渲染出色阶格与色条，像素取色含 `#39455c`（中性）、`#743946`（偏正）、`#2a5950`（偏负）等插值，见 `heatmap-stub.png`（图内已标「测试桩」语境，不冒充线上数据）。
5. J6 逐页对照（PM-1186 口径）：`node evidence_pagecompare_086r.mjs ../data/dsdev086r` 逐页打开原型与线上截图，结果见 `虚拟团队/流转/对照表-DS-DEV-086-返工-逐页对照-开发.md`（16 页逐页打勾 + §三差异登记）；辅助数据 `page_by_page.json`。
6. 部署证据：`data/dsdev086r/server_restart.log`——BUILD EXIT=0、dist `index-DM3lT3TI.js` 01:40:50 重建、uvicorn 01:42:05 启动、GET / = 200、/api/signals 七字段齐全。

自查结果：
- J1 二级菜单：5 视口 × 16 页 = 80 次实测全 OK（`rows=1`、`tabH=[28]`、`whiteSpace=nowrap`、`clipped=false`）；截图 `nav-1440.png`/`nav-1280.png` 单行水平。修复前同脚本在 1440/1366/1280 全部 `BAD rows≥2`（Tab 被压成竖排），已对比确认。
- J2 漏斗着色：五段数据（成交笔数/按提示执行/改价改量/未执行/执行后盈利）+ 原型五色 + `sort='descending'` + `gap=3`；线上渲染三色（另两段现网计数为 0，如实无面积，不补示意值）。
- J3 热力图着色：`buildHeatmapOption` 统一 visualMap（min -20 / max 20，三档 token 色）；mheat 数据到位即着色（测试桩已实测渲染）；pheat 接同一构建器，数据源未到位（DS-DE-288）→ 空态「—」，容器与实例标识在位（`data-empty=1`）。
- J4 构建部署：BUILD EXIT=0；dist 重建；server.py 重启；8788 GET / = 200（server_restart.log）。
- J6 逐页对照（补充指令）：16 页卡片顺序/标题、图表实例渲染与着色、表格列名列序、二级菜单布局逐页与原型对照打勾（15 页全过；sec 今日信号第 3 列口径差异如实登记，未擅改）；证据 16 对截图 + page_by_page.json。
- J5 不回归：16 页结构/9 图表实例子/表格列/导航文字未改（本轮只动顶栏布局与两处图表 option 及色 token）；`evidence_log.txt` 16 页卡头/表/图计数与上一轮一致，console errors=0。

反例门槛（派单 §三-B）：
- R1 数据未到位强渲染热力图 → **拒**：mheat/pheat 数据数组为空时 `buildHeatmapOption` 返回 null，LazyChart 渲染容器 + `data-empty="1"` + 空态「—」，线上实测两卡 `found=true, empty=true`；未写任何示意值（stub 仅离线测试，未进线上、未落库）。
- R2 漏斗单一色充数 → **拒**：线上 canvas 像素取色命中三种独立色（蓝/紫/红），单一色会只出现一种主色。
- R3 只修被点名页 → **拒**：16 子页 × 5 视口全覆盖实测，非只改 mkt/trade/perf。
- R4 硬编码色值 → **拒**：色值全部进 `styles.css` token（`--chart-funnel-*` / `--chart-heat-*`），组件经 `tokenColor()` 读取；option 内无裸 hex（fallback 仅为 token 缺省兜底，与首轮同规范）。

数据口径声明：（本轮是否动过数据清洗/填充逻辑？动了什么、是否打标记）
未动数据清洗/填充逻辑，未写库、未改任何数据集。热力图验证用 route 拦截在浏览器侧注入合成曲线（`STUB_ONLY`、`verification_status=测试桩`），仅存在于该次无头浏览器会话，未落盘、未进线上、未影响 8788 实际返回。业务取数仍读现网只读接口。

指标来源声明：（本轮是否动过指标计算？盘后与实时是否已同步？是否走 indicators/）
未动指标计算、未新增指标、未改盘后/实时口径。漏斗各段与热力图数值均为既有接口/既有计算结果的呈现层聚合（成交三态计数、review.per_trade net_pnl、月度收益=equity 月末比），未在前后端另写指标实现。

未成交/未执行记录：（涉及回测或信号时，是否有信号触发但未成交；逐条列出，不假设成交）
本单为布局与着色返工，不产生信号、不执行交易、不回测撮合。漏斗「未执行」段=现网 61 笔成交中 execution_status 非「按提示执行」者，实测为 0（全量「按提示执行」），如实显示 0，未假设成交、未补数；交易记录表执行状态原样呈现。

遗留/风险：
1. 热力图（mheat/pheat）线上仍为空态：着色配置已在位并经测试桩验证可着色，真实数据依赖 DS-DE-288 补源；数据到位即着色的前提是接口字段形状按 `equity_curve[{d,equity}]` / `param_scan[{topN,stop,annual}]` 落，若形状不同需同步调整 `buildHeatmapOption` 入参。
2. 漏斗现网只有 3 段可见（改价改量/未执行计数为 0），五段配置与配色在位；数据形态变化后无需再改前端。
3. 顶栏由单行改为两行（状态条独立一行），16 子页均适用；若要求严格单行，需要另立单重排右侧信息密度（本单不做）。
4. DONE 未落：按派单 §六.5 需等 PM 投 PENDING 后自落 `orchestrator/v1/sessions/dev/DONE_DS-DEV-086R.md`（mtime 晚于 PENDING）。
5. 未 commit/push，未改台账/索引/角色文件/其他任务单。
