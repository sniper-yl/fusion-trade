# 复核报告 · DS-QA-251 · 独立复核 DS-DEV-087（UI 交互对齐原型）

【复核报告】
产出会话：测试/质量（独立会话，首次） · 2026-12-09 13:52 +0800
复核对象：DS-DEV-087（索引 #604）交付件 + 取证 + 8788 线上实测
对应复核单：派单-DS-QA-251-独立复核-DS-DEV-087-UI交互对齐原型-测试质量.md（mtime 2026-12-09 13:40:25 +0800）
本报告 mtime：写入时刻 2026-12-09 13:52 +0800（晚于派单/复核单，满足 R11.1 时序）
独立复跑取证落点：`data/dsqa251/`（QA 独立目录，未覆盖开发交付取证 `data/dsdev087/`）

> **独立性声明（R11）**：本报告由测试/质量会话独立产出，不采信开发自述；所有数字均由复核方独立重跑或构造探针得到。PM 自查结论（PM-1195 PASS_WITH_CAVEAT）仅作线索，不作为本复核结论依据。

---

## 三层结论

**事实（独立复跑可证）**
1. `npm run build` → `BUILD_EXIT=0`，3572 modules transformed，`✓ built in 22.38s`。
2. `node evidence_087_interaction.mjs ../data/dsqa251` → `SUMMARY total=29 pass=27 fail=2`，`FAILED: A2,A3`；两条 FAIL 均标注「无数据行」；`consoleErrors=[]`。
3. `node evidence_verify_086r.mjs ../data/dsqa251` → 80 行 `: OK`、0 行 `: BAD`，末行 `→ ../data/dsqa251/verify_086r.log`；`funnel` 主色 `#4d9fff/#a08ff0/#ff4d4f` 在位，`bt:perf:mheat` 非空中空态、`bt:perf:pheat` 如实空态。
4. QA 独立截图 `data/dsqa251/A1b-sec-signal-drawer.png`、`A7-ladder-drawer.png` 经视觉核验为真实 UI：右侧抽屉标题「标的详情 · sh.688502 / sz.002268」，5 页签 `K线+模型分|概况|财务|资讯|资金流` 可见，非拼接/空图。
5. `dscan.json` 独立复算：`fullScan=17`、`unhandled=0`、`emptyCaveat=7`；`interaction_results.json`：`results=29 pass=27 fail=A2,A3 consoleErrors=[]`。
6. 接口探针：`GET /api/backtest/trades?run_id=s3_threshold` → `{"trades":[]}`；`GET /api/sim/trades` → `count=61`，逐条核 `all_closed=True open=0`（61 笔全平仓）；`GET /=200`、`/api/health status=ok`。
7. 代码边界：`git diff web/src/context/AppContext.tsx` 仅 `SELECT_STOCK.source` 枚举增 `'table'`；`LazyChart.tsx` 仅增 `onChartReady` 回调与空态 `data-key/data-empty` 容器；三处行点击均 `dispatch({ type:'SELECT_STOCK', code, source:'table' })`，复用全局 `StockDetailDrawer` + AppContext，无新造抽屉/全局状态。
8. 纲领版本：`cd 虚拟团队/纲领 && sha256sum *.md` 逐行与 `VERSION.md` 指纹清单一致（00~08 全匹配），读到的是已登记版本 `v2026-12-08.1`。

**推断（基于事实的分析，非实测结论）**
1. A2/A3 的 FAIL 是**数据源空态**而非实现缺陷：接口实测 61 笔 sim 全平仓、回测 trades 为空，故无行可点；`onRow` 已接，数据到位即生效。与交付件「遗留 1」及 PM-1195 CAVEAT 一致。
2. A7 开发取证 `groups=3 stockRows=3`、QA 复跑 `groups=4 stockRows=1` 的差异来自连板梯队当日分组数据变化，两次均 `modal=true drawer=true`，判据（组→弹窗→行→抽屉）成立，不影响 PASS。
3. 原型 `fusiontrader-prototype-v8-advisor.html` L835 注释写「抽屉四页签」属陈旧注释，实际 L846/L853 `for(var i=0;i<5;i++)` 为 5 个 pane；实现 5 页签与原型可执行代码一致，非过度实现。
4. 今日信号行点击采用原型 L834 全局 `tr[data-c]` 处理器 + L981 `data-c` 渲染口径，非自创交互（反例 R2 不成立）。

**未知（未实测/不在本单范围）**
1. 自选盯盘 watchlist 源、指数成分股、涨跌分区间样本股无后端端点，弹窗入口在位但列表为如实空态；本复核未验「有源时」的填充正确性。
2. A2/A3 在「有持仓/有成交」数据条件下点击是否开抽屉，本轮**未实测**（当前无数据行），按 R11「做不到就写未实测，不默认通过」如实登记为未知；判据 J1 对该两项的受控口径为 `rows=0 / onRow 已接`，本轮按该口径判定。
3. 未跑全量 pytest（本单判据为 J1~J6 三命令，派单未要求 pytest）；未做用户逐页视觉确认（属 PM 结案门，非 R11 范围）。

---

## 一、功能与测试

**用例通过率**：27/29 = 93.1%（原始脚本口径）；剔除 2 条数据源空态 FAIL 后，实现相关断言 27/27 = 100%。
**全量测试**：已跑三条派单指定取证命令（build / interaction / nav_verify），均独立复跑并留证于 `data/dsqa251/`；未跑 pytest（见未知 3）。

**功能缺陷（分列）**：
- 阻断级缺陷：**无**。
- 数据源空态 2 条（非实现缺陷，登记为 CAVEAT）：
  - A2 当前持仓：`FAIL A2 ... :: 无数据行`；接口 `all_closed=True open=0`，onRow 已接。
  - A3 最近成交：`FAIL A3 ... :: 无数据行`；接口 `trades:[]`，onRow 已接。
- 未发现可复现的功能 bug；console/pageerror=0。

**J1~J6 逐项判定**（均引自独立复跑输出 `data/dsqa251/interaction_qa.log` / `build_qa.log` / `nav_verify_qa.log`）：

| 判据 | 结论 | 关键复跑输出 |
|---|---|---|
| J1 A 类行点击→抽屉 | PASS（A2/A3 数据空态登记） | `A1b ... rows=8 tabs=K线+模型分\|概况\|财务\|资讯\|资金流`；`A4 ... rows=9`；`A5/A6 ... visible=true`；`A7 ... modal=true stockRows=1 drawer=true`；`A2/A3 ... 无数据行` |
| J2 C 类 5 页签 | PASS | 5 条 `PASS C 抽屉页签 ... 可切换且有内容 :: chars=69/1134/21/582/144`；财务 chars=21 为如实空态「—」 |
| J3 B 类 13 处 | PASS | `B1 rows=8`、`B6 rows=9`、`B9 rows=3`、`B11 rows=8`、`B12 rows=4`、`B13 rows=27` 均弹窗 PASS；B3/B4/B5/B8/B10 0 行如实登记 |
| J4 文案-行为一致 | PASS | `PASS D ... scan=17 违规=无 空表登记=7`；`B7/D ... extra=规则引擎未接入 · 如实空态` |
| J5 无回归 | PASS | `J5a ok=6`、`J5b ok=16`、`J5c console/pageerror=0`；导航 `80 OK / 0 BAD`（5 视口×16 页） |
| J6 构建+取证 | PASS | `BUILD_EXIT=0`；开发取证 29 件 3,287,706 字节、`find -size 0` = 0（本复核未改动该目录） |

> 三条命令原样输出见本报告附录「命令与输出」。

---

## 二、红线与约束（独立复核）

**反例门槛 R1~R5（派单 §三）**
- R1 造数禁令：**通过**。复跑 `dscan` 17 条含点击文案卡中 `unhandled=0`；`git diff` 新增行仅见「如实空态，禁 mock」注释与 `—`，无 `Math.random`/填 0/mock 值；A2/A3 无行即如实 FAIL，未造示意行。
- R2 过度实现：**通过**。原型 L834/L981 全局 `tr[data-c]` 口径支持今日信号点击；D 扫描无「有数据行却无句柄」，亦未发现原型未规定的新增点击承诺（17 条承诺均对应原型 note）。
- R3 抽屉复用：**通过**。AppContext 仅加 `'table'` 枚举；三处 `dispatch SELECT_STOCK source:'table'`；无新抽屉组件/状态。
- R4 结构抽取仅辅助：**通过**。主判据为 Playwright 真实点击 → drawer/modal `isVisible()`；截图为真实渲染 UI。结构扫描仅用于 D/J5 辅助。
- R5 红线 R1~R6：**通过**（见下）。

**红线逐条（R1–R12 + R11.1）**：R1 通过（无造数）/ R2 通过（N/A，未动回测滑点配置）/ R3 通过（N/A，系统线）/ R4 通过（未动 indicators 模块；LazyChart 仅加回调）/ R5 通过（N/A，未接执行通道）/ R6 通过（N/A，无因子/试验变更）/ R7 通过（取证齐全、可复跑）/ R8 通过（N/A）/ R9 通过（N/A）/ R10 通过（N/A）/ R11 通过（本报告由测试/质量独立产出，mtime 晚于派单）/ R11.1 通过（首屏三要素齐 + 时序成立）/ R12 通过（系统线 DS 前缀使用正确）。
**红线触碰：0 条；一票否决未触发。**

**约束逐条 C1–C8**：C1 符合（React/TS/AntD/ECharts 技术栈未变）/ C2 符合 / C3 符合（未新建指标模块）/ C4 符合 / C5 符合 / C6 符合 / C7 符合（缺值 `—`、空态显式）/ C8 符合（未引入规范外依赖）。**约束违反：0 条。**

**数据抽查**：本单零数据写入/零改库，无「被填充/插值」的抽查对象 → N/A；替代覆盖为 17 条点击文案卡全量扫描（unhandled=0）+ 61 笔 sim 成交逐条 `exit_date` 核验 + 回测 trades 空态实测。
**指标抽查**：本单未新增/修改任何指标计算，盘后与实时指标来源同一 `indicators/` 未被触碰 → N/A；`LazyChart` diff 仅为回调与空态容器，无指标实现变更。
**口径校验抽查**：本单无落库数据重算 → N/A；弹窗/抽屉均消费既有只读接口，缺值显示 `—`，见 R1 核查。

**产品视角评审**：是否符合产品定义（`纲领/02-产品定义.md`）：是（交互按 v8-advisor 原型 note 逐条对齐，未改产品范围）；业界最佳实现对照：【适配】行点击→详情抽屉/弹窗为 Ant Design Pro 表格+抽屉的常规交互范式，复用全局 context 状态而非局部副本；易用性/可用性：达标（5 页签可切换、有内容或如实空态、16 页文案与行为一致、80 行导航无裁切不可读）。

---

## 结论

**PASS（放行）** —— J1~J6 全过，反例 R1~R5 全过，红线 0 触碰、约束 0 违反；三条取证命令独立复跑结果与 PM 自查一致。

**随附 CAVEAT（2 项，不阻断，属数据侧无源非实现缺陷）**：
1. A2 当前持仓 rows=0（61 笔 sim 全平仓，接口实测 `open=0`），onRow 已接。
2. A3 最近成交 rows=0（`/api/backtest/trades?run_id=s3_threshold` → `trades:[]`），onRow 已接。
本复核**不代签 PM 结案**、不改台账/索引/流水、不代跑 DONE 收取；A2/A3 在未来有数据条件下的点击行为未实测（见未知 2）。

---

## 附录：命令与输出（独立复跑原文摘录）

```
$ cd /home/super/workbuddy/fusion-trade/web && npm run build > ../data/dsqa251/build_qa.log 2>&1; echo "BUILD_EXIT=$?"
BUILD_EXIT=0
✓ 3572 modules transformed.
dist/assets/index-Cu0z-Y0B.js   2,283.96 kB │ gzip: 735.58 kB
✓ built in 22.38s

$ cd web && node evidence_087_interaction.mjs ../data/dsqa251 > ../data/dsqa251/interaction_qa.log 2>&1; echo "INTERACTION_EXIT=$?"
INTERACTION_EXIT=2
PASS A1b 今日信号行点击→个股抽屉（PM 实测 8 行同站点） :: rows=8 tabs=K线+模型分|概况|财务|资讯|资金流
PASS C 抽屉页签 K线+模型分 可切换且有内容 :: chars=69
PASS C 抽屉页签 概况 可切换且有内容 :: chars=1134
PASS C 抽屉页签 财务 可切换且有内容 :: chars=21
PASS C 抽屉页签 资讯 可切换且有内容 :: chars=582
PASS C 抽屉页签 资金流 可切换且有内容 :: chars=144
FAIL A2 当前持仓行点击→个股抽屉 :: 无数据行
FAIL A3 最近成交行点击→个股抽屉 :: 无数据行
PASS A4 信号台账行点击→个股抽屉 :: rows=9
PASS A5 指数卡点击→指数详情弹窗（成分股 Top 区） :: visible=true
PASS A6 涨跌分布桶点击→区间样本股弹窗 :: visible=true
PASS A7 连板天梯→涨停梯队弹窗→个股抽屉 :: groups=4 modal=true stockRows=1 drawer=true
PASS B1 涨停池行点击→详情弹窗 :: rows=8
PASS B6 交易记录行点击→结算弹窗 :: rows=9
PASS B9 分年度行点击→当年明细弹窗 :: rows=3
PASS B11 定时任务行点击→执行历史弹窗 :: rows=8
PASS B12 质检行点击→样本明细弹窗 :: rows=4
PASS B13 新鲜度矩阵行点击→数据集明细弹窗 :: rows=27
PASS J5a 模块切换 6/6 :: ok=6 fail=
PASS J5b 16 子页切换 :: ok=16 fail=
PASS D 全站 16 页点击类文案：有数据行的承诺均有句柄 :: scan=17 违规=无 空表登记=7
PASS J5c console/pageerror = 0
SUMMARY total=29 pass=27 fail=2
FAILED: A2,A3

$ cd web && node evidence_verify_086r.mjs ../data/dsqa251 > ../data/dsqa251/nav_verify_qa.log 2>&1; echo "NAV_EXIT=$?"
NAV_EXIT=0
=== 汇总 ===  (grep -c ': OK ')
80
=== BAD 行数 ===  (grep -c ': BAD ')
0
funnel={"canvas":[536,200],"topColors":[["#4d9fff",13155],["#a08ff0",8735],["#ff4d4f",2014],...]}
heatmap DOM={"bt:perf:mheat":{"found":true,"empty":false},"bt:perf:pheat":{"found":true,"empty":true}}

$ curl -s 'http://127.0.0.1:8788/api/backtest/trades?run_id=s3_threshold'
{"run_id":"s3_threshold","trades":[],"verification_status":"未验证 · 仅供研究参考"}
$ curl -s 'http://127.0.0.1:8788/api/sim/trades' | python3 -c "..."
count= 61 all_closed= True open= 0
```

**QA 改动文件清单**：仅新增 `虚拟团队/流转/复核报告-DS-QA-251-...-测试质量.md`（本报告）与 `data/dsqa251/` 独立取证目录；未改代码、未改交付件、未改台账/索引/流水；未 commit/push（归 PM 结案人统一提交）。
