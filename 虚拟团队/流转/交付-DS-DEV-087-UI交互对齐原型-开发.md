# 交付：DS-DEV-087 · UI 交互对齐原型

任务对应：DS-DEV-087（索引 #604）· 台账回合 PM-1191 立单 · R11 预取 DS-QA-251 · 结案预取 PM-1192
线别：系统线（前端实现层，仅接线与行为对齐，不改数据层）

改了什么（git 改动文件清单，未提交；086R 未提交改动之上继续，未回退）：
- M `web/src/components/DashboardView.tsx`：自选盯盘 / 今日信号 / 涨停池行点击、指数卡与涨跌分布桶点击、连板天梯组点击；指数/分布/涨停梯队/涨停详情 4 类弹窗
- M `web/src/components/WatchView.tsx`：当前持仓 / 交易记录 / 触发记录 / 新进 / 跌出 / 因子表现行点击；结算/告警/因子/归因/敞口/漏斗 6 类弹窗；告警规则文案改为「规则引擎未接入」
- M `web/src/components/BacktestView.tsx`：最近成交 / 信号台账 / 分年度 / 链路时延行点击；分年度→当年月度明细、热力图点格→当月、链路→口径 3 类弹窗；移除原「信号详情」局部抽屉（改走全局个股抽屉）
- M `web/src/components/DataView.tsx`：定时任务 / 质检与对拍 / 新鲜度矩阵行点击 → 明细弹窗
- M `web/src/components/SettingsView.tsx`：三卡 extra「点击参数名查看说明」改为「参数说明见「说明」列」（原承诺无行为）
- M `web/src/components/common/LazyChart.tsx`：新增 `onChartReady` 回调（图表交互用，空态/实例标识逻辑未动）
- M `web/src/context/AppContext.tsx`：`SELECT_STOCK.source` 增加 `'table'`（复用既有 selector，未新增状态）
- A `web/evidence_087_interaction.mjs`：真实点击断言脚本（A/B/C/D/J5）

怎么验收（可运行、可点击、可复核）：
1. 打开 http://127.0.0.1:8788/ ，任选带数据行：看板›板块与自选›今日信号、看板›连板梯队›涨停池/连板天梯、验证›信号库›信号台账、实盘›交易与监控›交易记录、数据全景›总览与调度/质检与新鲜度——点行有弹窗或右侧个股抽屉（5 页签）。
2. 机器复核（本会话亲跑）：
   `cd web && node evidence_087_interaction.mjs ../data/dsdev087` → SUMMARY total=29 pass=27 fail=2（仅 A2/A3 因无数据行，见遗留）；console/pageerror=0。
3. 二级菜单无回归：`cd web && node evidence_verify_086r.mjs ../data/dsdev087` → 80 行 `OK rows=1 … clipped=false bad=[]`（80/80 命中 `bad=[]`）。
4. 构建：`cd web && npm run build` → BUILD_EXIT=0（data/dsdev087/build.log）。8788 `GET / = 200`、`/api/health status=ok`。

自查结果（逐项命令 + 实测输出，全部来自 `data/dsdev087/interaction.log`）：
- J1 A 类行点击→抽屉：
  - A1 自选盯盘：onRow 已接；实测 rows=0（无 watchlist 数据源，如实登记）
  - **A1b 今日信号：rows=8 → 点首行抽屉可见，页签 `K线+模型分|概况|财务|资讯|资金流`**（PM-1190 实测的 8 行站点即此表）
  - A2 当前持仓：rows=0（61 笔 sim 成交全部已平仓），onRow 已接
  - A3 最近成交：rows=0（`/api/backtest/trades?run_id=s3_threshold` 返回 `trades:[]`），onRow 已接
  - A4 信号台账：rows=9 → 抽屉打开
  - A5 指数卡：点击→指数详情弹窗（含「成分股涨跌 Top」区）visible=true
  - A6 涨跌分布桶：点击→弹窗含「区间样本股」visible=true
  - A7 连板天梯：组点击→「涨停梯队」弹窗 stockRows=3 → 点行→个股抽屉
- J2 C 类 5 页签：逐个点击均切换成功，面板文本 69 / 1134 / 21 / 555+ / 144 字符（财务为如实空态「—」，非空白）
- J3 B 类 13 处：涨停池 rows=8、交易记录 rows=9、分年度 rows=3、定时任务 rows=8、质检 rows=4、新鲜度 rows=27 均弹窗 PASS；新进/跌出/因子表现/触发记录/链路时延 0 行（onRow 已接，如实登记）
- J4 文案-行为：16 页扫描 17 条含「点击」的卡片 extra，**有数据行却无句柄 = 0**；空表登记 7 条；Settings 三卡未实现的「点击参数名」已改文案
- J5 无回归：模块切换 6/6、16 子页 16/16、console/pageerror=0、二级菜单 80 行全 OK（rows=1/clipped=false/nowrap）
- J6：BUILD_EXIT=0；`data/dsdev087/` 29 件 3,287,706 字节，`find -size 0` = 0

反例门槛（§三-B）：
- R1 五页签只有 1 个有内容/点不动 → **拒**：5/5 页签可切换且各自有内容或如实「—」（C 组 5 条 PASS）
- R2 无源数据造示意值 → **拒**：全部面板读既有接口；缺值一律 DSH「—」，未填 0、未 mock（指数成分股/区间样本股无源处直接 Empty 明示）
- R3 给原型未规定行点击的表加点击 → **拒**：只给原型 note 明确的表加；今日信号按原型全局 `tr[data-c]` 点击（原型 L834 全局处理器、L981 `data-c` 渲染）对齐，非自创
- R4 新造抽屉/全局状态 → **拒**：复用 `StockDetailDrawer` + `AppContext SELECT_STOCK`（仅枚举加 `'table'` 来源值，无新状态）
- R5 破坏 072/073/074/075/076 → **拒**：导航 80 行 verify 全 OK、16 子页全在、console 0；只改布局容器交互，未动 token/密度/子页分支/已接端点

数据口径声明：未动数据清洗/填充逻辑，未写库、未改任何数据集；抽屉与弹窗全部消费既有只读接口，缺值显示「—」。

指标来源声明：未动指标计算、未新增指标；归因/漏斗/热力图均为既有接口结果的呈现层聚合，未在前后端另写指标实现。

未成交/未执行记录：本单为交互接线，不产生信号、不执行交易。漏斗「执行后盈利/未执行」按 trades.execution_status 与 net_pnl 实计，未执行段当前 0 笔如实显示 0，未假设成交、未补数。

遗留/风险：
1. **A2 当前持仓 / A3 最近成交无数据行**（2/7）：sim 61 笔全部已平仓、s3_threshold 回测成交为空；onRow 已接，数据到位即生效，属数据层缺口不在本单白名单。
2. **自选盯盘无数据源**：前端无 watchlist 端点/表，恒 0 行；PM-1190 描述的 8 行实际是「今日信号」表（茂莱光学/华胜天成…），该表已修复（A1b）。若要自选盯盘有数据，需另立数据工程单补 watchlist 源。
3. B 类 5 处空表（新进/跌出/因子表现/触发记录/链路时延）已接 onRow，但当前 0 行，Playwright 无法点击验证。
4. 指数成分股 / 涨跌分区间样本股无数据源：弹窗入口与标题在位，列表为如实空态（禁 mock）。
5. 告警规则「点击行编辑」因规则引擎未接入，按 D 类改文案「规则引擎未接入 · 如实空态」。
6. 未 commit/push；未改台账/索引/流水/角色文件/其他任务单（§五 归 PM）。

台账取号自证：`grep "^## 回合 DEV-" 虚拟团队/05-台账.md` 末条 DEV-072 → 本单应取 **DEV-073**（按 §五.1 由 PM 登记，开发不写）。

产出会话：开发（本会话） · 2026-12-09
