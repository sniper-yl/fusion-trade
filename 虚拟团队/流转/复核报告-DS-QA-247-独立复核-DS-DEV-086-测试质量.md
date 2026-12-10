# 复核报告 · DS-QA-247 · 独立复核 DS-DEV-086（UI 全量返工原型一致）

产出会话：测试/质量（独立会话，首次）
复核对象：DS-DEV-086（UI 全量返工——完全按原型实现，页面与原型一致）｜ 对应复核单：DS-QA-247（凭据 `orchestrator/v1/state/todo/R11_DS-DEV-086.md`）
本报告 mtime：2026-12-08 22:48 +0800（晚于派单 20:44、粗评 22:30、PENDING 22:30，R11.1 时序满足）
复核性质：R11 独立重跑（不采信 PM 粗评与开发自述作结论；对照粗评+交付件独立实测）
取证目录：`data/dsqa247/`（逐文件非零，见文末清单）

---

## 一、结论：PASS（J1~J7 实质全过；末尾 3 条非阻断观察项如实列出，不掩盖）

- R11 独立复核结论 **PASS**；不代 PM 下结案结论，按派单 §六仍须 PM 逐项对照 + **用户逐页视觉确认 8788** 后才结案，R11 PASS 不替代用户确认。
- 功能缺陷：**0 条**。红线触碰：**0 条**（R1 造数、R4 指标双写等均未触碰，逐条见第二节）。
- 口径：按 `05-公共条款 §四` R11 唯一合法产出者规则，本报告由测试/质量会话撰写；PM 粗评仅作线索，全部否决项/关键项由本会话独立重跑。

## 二、判据 J1~J7 独立实测（命令 + 结果，证据落 `data/dsqa247/`）

### J7 构建部署（独立重跑）
- 命令：`cd web && npm run build`，输出 `data/dsqa247/build_rerun.log`；实测 `BUILD_EXIT=0`，3572 modules，`dist/assets/index-ROGoRMFT.js`（2,270.70 kB）重建，与开发 `data/dsdev086/build.log` 同哈希同名。
- 服务实测：`ps -p 781478` 显示 uvicorn `web.server:app --port 8788` 22:14:22 起；`curl GET / -> 200`。
- 接口实测（本会话独立 curl，非引用交付件）：`data/dsqa247/api_signals_indep.json` 10,004 B；`data_date=2026-12-08`、`count=30`、`fwd_items=14`；逐字段核对 `outcome/fwd_ret_5d/fwd_ret_10d/signal_price/cur_price/batch/data_date` 七字段**全部存在**（`{...: True}`）；`summary` 含 `n_total=375/n_judged=14/n_fwd5=14/hit_rate_5d=0.5/avg_fwd_ret_5d=0.017153`。J7 PASS。

### J2 九图表实例接线（独立重跑 Playwright）
- 命令：`cd web && node evidence_charts_086.mjs`，输出 `data/dsqa247/chart_rerun.log`；实测 `实例总数=9`。
- 4 渲染（canvas=1）：`dash:sec:treemap` / `live:attr:livenav` / `live:trade:funnelbox` / `bt:siglib:fwdhist`。
- 5 空态（canvas=0，`data-empty=1` 容器+标识在位）：`dash:sec:quad` / `live:attr:piebox` / `bt:perf:curve` / `bt:perf:mheat` / `bt:perf:pheat`。
- `dash:mkt` radar 按 DS-AR-070 既有裁定不接，原型唯一未接实例，不计缺口；净值曲线显式标识 `bt:perf:curve` 命中（已知必改项③）。J2 PASS。

### J1 / J3 / J5 结构逐页比对（原型 HTML 与线上 DOM 双向独立抽取）
- 原型侧：`python3 web/evidence_proto_086.py ui-prototype/.../fusiontrader-prototype-v8-advisor.html > data/dsqa247/structure_proto_indep.json`（6,266 B）。
- 线上侧：`node evidence_struct_086.mjs ../data/dsqa247` → `data/dsqa247/structure_live.json`（16 页，`consoleErrors=0`）。
- 逐页判定（`data/dsqa247/structure_compare.txt`）：
  - **J1 卡片**：16 页业务卡标题/数量/顺序与原型 h3 逐一前缀匹配全过；线上每页首行抬头条 = 原型顶栏 `#vtitle`+`.nb`，按对照表说明排除计数（mkt 2→3、ladder 6→7、sec 7→8、cmp 6→7、attr 4→5、trade 4→5、perf 5→7、siglib 2→4、paper 3→4、ov 1→2、qc 2→3；top/pos/dp/tp/ui 的抬头条即业务卡，计数相等）。
  - **J3 表格**：所有带 `<th>` 的表格列数/列名/列序与原型逐字一致（ladder 6/5、top 15、cmp 8、pos 11、perf 6/7、siglib 8、ov 6、qc 4/8、trade 6/6/4、dp/tp/ui 3 列等）。线上表数约为原型 2×：antd 固定表头克隆同一张表所致，去重后逐表一一对应（见观察项 O2 涉及的两张原型无 `<th>` 表）。
  - **J5 导航**：6 模块 + 16 子页标签文字与层级与原型 `MODULES` 一致（`structure_live.json.nav`；`/api/nav/modules` 独立 curl 同证）。
- J1/J3/J5 PASS。

### J4 数值可追溯性抽查（≥3 页，本会话独立 curl + 接口解析）
取证：`data/dsqa247/ep_*.json`（breadth / indices / limit-up / backtest/config / review / data/freshness / monitor/data-freshness）。
- **mkt（页1）**：`up=4881 / flat=33 / down=305`（= 页面上涨/平盘/下跌家数，截图 `mkt.png` 实见）；指数 `000001.SH close=3618.689 as_of 2026-12-04`（= 3,618.69）；8 档柱计数 39/23/109/134/366/1525/1830/1193 合计 5,219 与页面一致；平均 +3.51% / 中位 +3.59% 为呈现层聚合，无示意值；涨停/跌停与情绪雷达评分无源 → 显「—」。
- **ladder（页2）**：`/api/limit-up` 实返 38 行，页面涨停池取前 8 实值；封单/炸板次数/首次封板库内无字段 → 「—」，未见 0 充数（截图 `ladder.png` 实见）。
- **perf（页9）**：`/api/backtest/config` 实返 `annual_return=-0.03518→-3.5%`、`max_drawdown=-0.21194→-21.2%`、`sharpe=-0.3053→-0.31`、`n_trades=4`、`n_unfilled=0`，与页面 stats 卡逐项一致；超额/盈亏比/费后占比无源 → 「—」（截图 `perf.png` 实见）。
- **attr（页7）**：`/api/review` 实返 `total_net_pnl=-639.0854→-639.09`，与页面一致；基准对齐/行业集中度无源 → 「—」，未照抄原型 mock +12.4%。
- **siglib（页10）**：`/api/signals.summary` `hit_rate_5d=0.5→50.0%`、`avg_fwd_ret_5d=0.017153→+1.72%`、`n_judged=14`；台账 8 列，无前向收益显「—/数据不足」（截图 `siglib.png` 实见）。
- **qc（页13）**：`/api/monitor/data-freshness` 实返 27 项，level 分布 `info=5 / warning=20 / critical=2`、`passed=5`，与页面「27/5/20/2」一致。
- J4 PASS（6 页抽查，> 要求 ≥3 页）。

### J6 视觉（抽查）
本会话独立重出 16 页截图至 `data/dsqa247/*.png`（`node evidence_ui_086.mjs ../data/dsqa247`，UI_EXIT=0）。目视核对 mkt / ladder / perf / siglib：深色主题、红涨绿跌（上涨 4881 红、下跌 305 绿）、字号档位/卡片间距一致；空态容器保留并明写「如实空态，禁 mock」。J6 抽查 PASS。

## 三、红线与约束（独立复核，逐条）

- R1 禁造数 **通过**：抽查 6 页数值均可溯真实接口；缺源处一律「—」；原型 mock（+12.4% / 5,587 只 / 情绪评分 61）未照抄；未写 0 充数。
- R2 滑点显式 **通过**：`/api/backtest/config` `slippage=0.0002` 在案，页面展示不改。
- R3 迭代轮数 **不适用**（UI 结构单，无策略试验）。
- R4 指标共用 **通过**：交付声明未动 `indicators/`，页面派生值为呈现层聚合；本会话核查新增端点 `/api/market/dist` 等为只读取数，未另写指标实现。
- R5 双管线一致性 **不适用**（无实时链路改动）。
- R6 因子上限 **不适用**。
- R7 更正注记优先 **通过**。
- R8 计划字段开仓前写入 **不适用**（无交易动作）。
- R9 未成交计入 IS **通过**：perf 页 `n_unfilled=0` 沿用 config 实值，无假设成交。
- R10 模拟盘按正式标准 **不适用**（paper 未启动，Preflight 1/9…9/9 显「—」如实）。
- R11 独立复核唯一产出 **通过**：本报告由测试/质量会话撰写，首屏含产出会话 + 对象 + 复核单。
- R11.1 首屏三要素 + mtime **通过**：首屏齐；报告 mtime 22:48 晚于派单 20:44 / 粗评 22:30 / PENDING 22:30。
- R12 策略线禁用 DS 前缀 **通过**（本单系统线 DS-*）。
- C1–C8：未发现违反；会话全程未 commit/push、未改台账/索引/角色文件/其他任务单、未触碰 12-07 存量改动、未代 PM 下结案结论。
- 数据抽查：6 页 ≥ 要求 ≥3 页；指标抽查：9 实例 = 要求 ≥5；落库口径抽查：6 接口 = 要求 ≥3。

## 四、非阻断观察项（如实列出，不影响 PASS）

- **O1 · 图表实例标识粒度**：原型 `data-key` 为粗粒度包裹键（如 `dash:sec` 同时包 treemap+quad、`bt:perf` ×3、`live:attr` ×2），实现使用细粒度实例键（`dash:sec:treemap` / `dash:sec:quad` / `bt:perf:curve` / `bt:perf:mheat` / `bt:perf:pheat` / `live:attr:livenav` / `live:attr:piebox` / `live:trade:funnelbox` / `bt:siglib:fwdhist`）。9 实例与原型 9 个图表容器一一对应，去重 9/9；J2「显式实例标识 + 9 个不少」满足。仅标识字符串粒度不同，非缺实例。
- **O2 · 原型两张无 `<th>` 表格**：sec「今日信号」`<table id="sigtbl">` 由 JS 填 3 列 tbody 无表头；trade 漏斗下方 `<table class="mini">` 亦无表头。实现为今日信号补 3 列头（代码/名称·方向·现价，与原型 3 个数据列同序），漏斗 mini 表两侧均无表头。列数/列序一致，不复原原型无表头形态；严格「列名逐字一致」对这两张原型无列名表不适用。
- **O3 · 5 个图表实例为空态**：quad / piebox / curve / mheat / pheat 数据层无源，容器+标识+接线入口在位，按派单 §一.3「接不到数据显示—但结构必须在」处理，非本单 UI 缺口；数据补齐须另立数据线单，本单未造数。

## 五、取证清单（`data/dsqa247/`，逐文件非零）

`structure_proto_indep.json` · `structure_live.json` · `structure_compare.txt` · `chart_rerun.log` · `build_rerun.log` · `api_signals_indep.json` · `nav_modules_indep.json` · `ui_rerun.log` · `ep_market_breadth.json` · `ep_market_indices.json` · `ep_limit-up.json` · `ep_backtest_config.json` · `ep_review.json` · `ep_data_freshness.json` · `ep_monitor_data-freshness.json` · 16 张 `*.png`（mkt/ladder/sec/top/cmp/pos/attr/trade/perf/siglib/paper/ov/qc/dp/tp/ui）。

*测试/质量（独立会话） · 2026-12-08 · DS-QA-247 · R11 独立复核 PASS*
