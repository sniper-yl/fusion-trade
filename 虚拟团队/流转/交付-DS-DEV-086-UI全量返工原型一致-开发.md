# 交付：DS-DEV-086 · UI 全量返工原型一致
任务对应：DS-DEV-086（索引 #602 · PM-1178 立单 · P0 UI 全量返工 · 唯一基准 v8 原型）
线别：系统线（前端实现层）

改了什么（git 改动文件清单，未提交，按公共条款 §二 由结案人统一提交）：
- M web/src/components/DashboardView.tsx（mkt 涨跌分布/广度卡 8 档柱+分隔条+均值/中位；ladder 6 卡，涨停池 6 列 / 炸板池 5 列；sec 7 卡 treemap/quad）
- M web/src/components/WatchView.tsx（top 15 列；cmp 6 卡含排名迁移 slope、因子表现 8 列；pos 11 列；attr 4 卡 livenav/piebox；trade 4 卡 funnelbox + 告警规则 6 列 + 触发记录 4 列）
- M web/src/components/BacktestView.tsx（perf stats8+5 卡、curve/mheat/pheat 三实例；siglib 命中率+fwdhist+台账 8 列；paper 3 卡）
- M web/src/components/DataView.tsx（ov 任务 6 列；qc 对拍 4 列 + 新鲜度矩阵 8 列）
- M web/src/components/SettingsView.tsx（dp/tp/ui 三张参数卡 3 列）
- M web/src/components/common/LazyChart.tsx（空态也保留图表容器与 data-key 实例标识，本轮补）
- A web/src/components/common/Proto.tsx（原型通用件：DSH「—」/ SgGrid / Note / SectionLabel / ProtoTag / ProtoPill / ProtoChip）
- M web/src/api.ts（新增取数入口：marketDist 8 档分布 / sectorHeat 板块热力 / accountEquity 双闸门账户 / names 代码名称行业映射）
- M web/server.py（新增 /api/market/dist、/api/sector/heat、/api/names 三只读端点；/api/nav/modules 描述文案对齐原型；/api/signals 增加 fwd_items 全表已回填前向收益，供 fwdhist 实例取数，本轮补）
- A web/evidence_ui_086.mjs（16 子页截图 + 结构计数取证）
- A web/evidence_struct_086.mjs（16 子页卡片/表格列/图表实例 DOM 抽取）
- A web/evidence_proto_086.py（原型 h3/data-key/th 抽取）
- A web/evidence_charts_086.mjs（9 图表实例渲染/空态实测）
- A 虚拟团队/流转/对照表-DS-DEV-086-原型vs实现-16子页-开发.md
- A 虚拟团队/流转/交付-DS-DEV-086-UI全量返工原型一致-开发.md（本文件）
取证（不入 git）：data/dsdev086/ 24 件，合计 2,146,102 字节，逐文件非零——16 张子页截图（mkt/ladder/sec/top/cmp/pos/attr/trade/perf/siglib/paper/ov/qc/dp/tp/ui.png）+ build.log + server_restart.log + api_signals.json + evidence_log.txt + chart_wiring.log + structure_proto.json + structure_live.json + evidence_rerun.log（前会话 21:42 旧 dist 产物，以本轮 22:19 evidence_log.txt 为准）

怎么验收（可运行、可点击、可复核）：
1. 打开 http://127.0.0.1:8788/ ，按侧栏 6 模块 / 16 子页逐页对照 `ui-prototype/advisor-20261206/fusiontrader-prototype-v8-advisor.html`；逐项判据见 `虚拟团队/流转/对照表-DS-DEV-086-原型vs实现-16子页-开发.md`。
2. 结构复核（机器可复现）：`cd web && node evidence_struct_086.mjs ../data/dsdev086` 生成线上 DOM 抽取；与 `data/dsdev086/structure_proto.json` 比对卡片标题、表格 th、data-key。本轮实测：16 页卡片标题/顺序一致、全部表格 th 逐字一致、9 图表实例去重命中 9。
3. 图表接线：`node evidence_charts_086.mjs` → 4 渲染（treemap / livenav / funnelbox / fwdhist），5 空态（quad / piebox / curve / mheat / pheat，容器与实例标识均在，`data-empty="1"`），空态原因见对照表 §二。
4. 截图复核：`data/dsdev086/*.png` 16 张（本轮 22:18~22:19 重出，1600×1000）。
5. 部署复核：`data/dsdev086/server_restart.log`——BUILD EXIT=0、dist index-ROGoRMFT.js 22:14:10、uvicorn 22:14:22 启动、GET / = 200、/api/signals 含 outcome/fwd_ret_5d/fwd_ret_10d/signal_price/cur_price/batch/data_date。

自查结果：
- `npm run build`（tsc --noEmit && vite build）：EXIT=0，3572 modules，dist 重建（见 build.log）。
- 16 子页 DOM 结构抽取：console errors=0；卡片/表格列/图表实例比对通过（structure_live.json vs structure_proto.json）。
- 9 图表实例：DOM 命中 9/9；4 渲染 5 空态（chart_wiring.log）。
- 导航：6 模块标题 + 16 子页标签与原型 MODULES 逐字一致；侧栏描述文案本轮按原型对齐（/api/nav/modules 实测）。
- 已知必改三项逐项确认：mkt 涨跌分布/广度卡 ✅、ladder 涨停池 6 列 / 炸板池 5 列 ✅（th 逐字）、perf 净值曲线实例标识 bt:perf:curve ✅（DOM 命中）。
- 未测/未覆盖：5 个空态图表无法给出渲染态截图（数据层无源），已如实标注，未用示意值补齐。

数据口径声明：（本轮是否动过数据清洗/填充逻辑？动了什么、是否打标记）
未动任何数据清洗/填充逻辑，未写入数据库，未造数。仅只读调用现网接口（breadth / stock_daily / signals / backtest_config / data-freshness / ui-config / account/equity / review）。/api/signals 新增 `fwd_items` 是对既有 `signals.fwd_ret_5d`（DS-DE-287 已回填字段）的只读查询出口（全表已回填按 id 倒序近 500 条），不改写入、不改清洗规则、不新增字段。

指标来源声明：（本轮是否动过指标计算？盘后与实时是否已同步？是否走 indicators/）
未动指标计算逻辑，未新增指标，盘后/实时口径均未改动，全部沿用 indicators/ 既有实现与既有接口回传值。页面内派生值（涨跌分布 8 档计数、平均涨跌/中位数涨、广度、年化/回撤/夏普、命中率 50.0%、前向收益分布分箱）均为对接口实返值的呈现层聚合，与原型同名指标同口径，未在前后端另写一份指标。

未成交/未执行记录：（涉及回测或信号时，是否有信号触发但未成交；逐条列出，不假设成交）
本单为 UI 结构返工，不产生新信号、不执行交易、不回测撮合。页面展示的既有未成交事实按数据层原样呈现：perf 页「未成交」计数沿用 /api/backtest/config 的 n_unfilled=0（现网快照，未做假设）；trade 页交易记录 9 行为既有实盘流水，仅展示不推断成交状态，执行状态列按库内值或 — 显示。本单未新增任何成交/未成交记录。

遗留/风险：
1. 5 个图表实例为空态（quad / piebox / curve / mheat / pheat）：容器、实例标识、接线入口已在位，数据层无源（行业二维资金流、持仓行业结构、回测 run_id 与参数网格）。补齐需另立数据线单，本单不造数、不写示意值。
2. 数据新鲜度类提示如实保留（持仓快照落后 27 交易日、涨停/跌停未更新至 2026-12-04、数据集 5/27 达标），属数据层状态，非 UI 缺口。
3. 工作区仍有 12-07 存量未提交改动（src/data/storage.py、config/daily_chain.yaml 等，DS-DE-287 线），本单未触碰。
4. DONE 未落：按派单 §四.6，须等 PM 投 PENDING 后由本会话自落 `orchestrator/v1/sessions/dev/DONE_DS-DEV-086.md`（mtime 晚于 PENDING）。
5. 8788 服务由本会话后台任务拉起（pid 见 server_restart.log），如需长期驻留请按现网既有方式接管。
