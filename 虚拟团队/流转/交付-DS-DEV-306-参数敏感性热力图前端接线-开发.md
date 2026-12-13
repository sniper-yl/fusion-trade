# 交付：DS-DEV-306 · 参数敏感性热力图前端接线

> **产出会话**：开发（独立执行会话）
> **派单**：`虚拟团队/流转/派单-DS-DEV-306-参数敏感性热力图前端接线-开发.md`（索引 #630 · 立单 PM-1338 · 2026-12-13）
> **执行**：开发 · 2026-12-13 · 台账回合 **DEV-075**
> **结论**：**PASS** — `bt:perf:pheat` 已接既有只读端点 `/api/backtest/parameter-grid`；20 格逐格与接口 `items[]` 数值一致；x=止损线 / y=topN 轴向四角实测正确；点格 → 抽屉 8 字段全部对拍一致；如实口径与统计窗口全部上屏；`config.param_scan` 死路径与「当前无端点」文案已清除；curve/mheat/8 统计卡零回归；console 0。CAVEAT 1 条（色阶极值为代码级核验，见 §六）。

---

## 一、影响面声明回执（05 §十.1，与派单 §二逐项对照）

| # | 派单 §二 允许文件 | 实际改动 | 与声明一致 |
|---|---|---|---|
| 1 | `web/src/api.ts` | 新增 `backtestParameterGrid()` 一个只读方法（+22 行），紧邻既有 `backtest*` 方法组 | ✅ |
| 2 | `web/src/components/BacktestView.tsx` | 仅 pheat 相关 5 处：`paramGrid` state、load 内并行拉取、detail kind 联合加 `'param'`、`renderPerf` 的网格映射+点击处理、pheat 卡片与 param 抽屉分支（+87/−18） | ✅ |

**禁止触碰清单零 diff 实测**（`data/dsdev306/diff_stat.txt`）：
```
$ git diff --stat web/server.py web/package.json web/package-lock.json
（0 行输出）
```
`common/*`、`layout/*`、`styles.css`、`WatchView.tsx`、`DashboardView.tsx` 本单**零改动**（复用 DS-DEV-087 已有的 `LazyChart.onChartReady` 钩子，未改组件）。

> 说明：工作区另有 304（DashboardView/WatchView/Proto.tsx）与 305（DataTable/WatchView 试点表）的在途改动，属已交付待 PM 受理单，**不计入本单**；本单 diff 仅上表 2 文件。

## 二、实现方式

1. **单一数据来源**：`api.backtestParameterGrid()` → `/api/backtest/parameter-grid`，`paramGrid.available` 为真才建图；失败/不可用 → `paramGrid=null` → 空态。
2. **轴向按派单口径**：`xLabels = grid.x_axis_labels`（止损线 `-4%/-5%/-6%/-8%`），`yLabels = grid.y_axis.map(String)`（topN `5/8/10/15/20`）；值 = `items[].annual_return_pct`（`null` 不画格，不补 0）。
3. **色阶**：`visualMap.min/max` 取真实极值（`Math.min/max` of paramData），只改配色范围不改数值。
4. **点格**：复用 `LazyChart.onChartReady` 绑定 `chart.off('click')` + `chart.on('click')`，用 `ev.value[0]/[1]` 反查 `(stop_loss_pct, top_n)` 命中的 item，开右侧抽屉（`kind:'param'`），9 项 `SgGrid` + 口径 `Note`。
5. **死路径清除**：`(config as any)?.param_scan` 整段删除；旧文案「参数敏感性需参数扫描回测数据，当前无端点」删除。

## 三、验收证据（`data/dsdev306/`，全非零）

### E1 接线（`pheat_assert.txt`）
```
请求 /api/backtest/parameter-grid: 3 次 · 响应码=[200,200,200] · available=true count=20
```

### E2 渲染 + 逐格数值对拍（E2/E3）
```
data-empty=null（非空态）· canvas=1
格数=20/20 · 逐格与接口 items[].annual_return_pct 一致=20/20
```
方法：扫描定位绘图区后逐格 hover，读 ECharts tooltip 真实文本（`topN 止损%：年化%`），再按标签反查接口 item 比对数值（非读代码、非读常量）。

### E3 轴向（四角实测）
```
左下={"topN":"5","stop":"-4%"}  ✅  右下={"topN":"5","stop":"-8%"}   ✅
左上={"topN":"20","stop":"-4%"} ✅  右上={"topN":"20","stop":"-8%"}  ✅
x 轴=止损线 自左向右 ["-4%","-5%","-6%","-8%"]（与接口 x_axis_labels 逐字一致）
y 轴=topN 自下向上 ["5","8","10","15","20"]（与接口 y_axis 逐字一致）
```

### E4 点格 → 抽屉（8 字段对拍）
点击 `(topN=15, 止损 -6%)` 格：
```
tooltip=「15 -6%：-16.526594902196667%」
抽屉=参数切片 · topN=15 · 止损 -6% | topN 15 | 止损线 -6% | 年化收益 -16.53% | 最大回撤 -29.6%
     | 夏普 -1.438 | 笔数 111 | 触发止损笔数 82 | 窗口 2024-11-04 ~ 2026-10-30 | 口径 未验证 · 仅供研究参考
字段对拍：topN ✅ 止损 ✅ 年化 ✅ 最大回撤 ✅ 夏普 ✅ 笔数 ✅ 触发止损 ✅ 窗口 ✅
接口同格原值：annual_return_pct=-16.526594902196667 / max_drawdown=-0.2962463671743829
             / sharpe=-1.4383771918018837 / n_trades=111 / n_stop_loss_trades=82
```
（截图 `pheat_click.png`）

### E5 如实口径上屏
```
含 verification_status「未验证 · 仅供研究参考」=true
含 caveat「added optional daily-close stop; grid is…」=true
含统计窗口 2024-11-04 ~ 2026-10-30=true · 含格数 20=true
原型示意文案命中=[]（14.1% / 82% / 2025-06 / 「样本外 2025-06」/「过拟合检验」/「最优 topN=10」全部零命中）
```

### E6 空态反证（接口不可用时）
浏览器端改写 `/api/backtest/parameter-grid` 响应为 `available=false`（**仅测试期路由拦截，不入代码不入库**）：
```
data-empty=1 · canvas=0
空态文案=「参数扫描数据不可用（接口 available=false 或请求失败）——如实空态，禁 mock」
全站「当前无端点」零出现=true
```
（截图 `pheat_unavailable.png`）

### E7 不回归
```
curve={"empty":null,"canvas":1} · mheat={"empty":null,"canvas":1} · 8 统计卡（含年化收益）在位=true
console errors=0 ✅
npm run build EXIT=0（✓ built in 21.47s）
```

## 四、反例自查（R1~R6）

| # | 反例 | 自查 |
|---|---|---|
| R1 造数/示意值 | 20 格全部来自接口；`null` 不画、不补 0；无原型示意值（E5 零命中） | ✅ |
| R2 顺手接别的端点/改后端 | `server.py` 零 diff；未新增端点；未改 `common/*` | ✅ |
| R3 死路径残留 | `config.param_scan` 整段删除；旧「当前无端点」文案删除（E6 零命中） | ✅ |
| R4 把未验证结果说成已校准 | 卡片 Note + 抽屉均带 `未验证 · 仅供研究参考` + 原始 caveat + 真实窗口 | ✅ |
| R5 改 pheat 以外区块 | diff 仅上表 2 文件 5 处；curve/mheat/统计卡/年表/月度表/成交表零改动 | ✅ |
| R6 交互不可用/点了没反应 | 点格开抽屉实测通过（E4）；`off('click')` 防重复绑定 | ✅ |

## 五、三必答

- **数据口径声明**：未动任何数据清洗/填充/回测计算；未写库；缺失一律「—」或空态，**未填 0**；网格数值与 `verification_status`/`caveat` 原样上屏，未做任何"美化"改写。
- **指标来源声明**：全部消费 `/api/backtest/parameter-grid` 单端点；未接 `indicators/`，未改盘后/实时口径，未新增第三套复权口径。
- **未成交/未执行记录**：前端只读展示；接口 `items[]` 自带 `n_unfilled`，本单未展示未成交字段（不在派单字段清单内），无任何成交记录被改写。

## 六、CAVEAT（如实登记）

1. **色阶极值为代码级核验**：`visualMap.min/max = [min,max](paramData[2])` 由真实 20 格算出，但 Vite 打包内的 echarts 模块实例注册表不对外暴露，取证脚本无法从外部 `getInstanceByDom` 读 option 断言该两值；已以「20 格深浅可辨」的页面截图 + 代码审读核验。数值本身已 20/20 对拍（E2），此项不影响数值正确性。
2. **网格为负年化区间**：接口当前 20 格 `annual_return_pct` 全为负（-11.6% ~ -35.8%），属真实回测结果，未做任何截断或"看起来更好"的处理；UI 未按正负改色（热力图按 visualMap 连续色阶，不做红涨绿跌语义映射——年化% 非涨跌幅，避免误读）。

## 七、交付物与取证清单

- 代码：`web/src/api.ts`（+22）、`web/src/components/BacktestView.tsx`（+87/−18）
- 取证 `data/dsdev306/`：`pheat_assert.txt`（2,643 B）、`diff_stat.txt`、`pheat_click.png`（152,735 B）、`pheat_unavailable.png`（177,747 B）、`perf_page.png`（169,505 B）
- 台账：回合 **DEV-075**
- R11 预取：DS-QA-280；结案预取：PM-1341

*开发 · 2026-12-13 · DEV-075 · DS-DEV-306 交付（PASS · 1 条 CAVEAT 已登记）*

---

## 附注（2026-12-13 · 色阶 CAVEAT 1 补证已闭环）

CAVEAT 1「色阶极值仅代码级核验」现已有像素级实证（`data/dsdev306/color_scale.txt`，脚本 `web/evidence_ui_306_color.mjs`）：

- 色阶为三段 ramp：`--chart-heat-neg #1d6b45`（深绿）→ `--chart-heat-mid #39455c` → `--chart-heat-pos #a03136`（深红），明度非单调（故不能用明度单调性判定）。
- canvas 逐格取色（20 格）对拍 ramp 端点：
  - 最小年化格 `-35.83%` → rgb(30,116,74)，距 ramp 首色 #1d6b45 **10**（≈首色）
  - 最大年化格 `-11.60%` → rgb(175,52,58)，距 ramp 末色 #a03136 **16**（≈末色）
  - 中位值格 `-23.59%` → rgb(62,74,100)，距中间色 #39455c **11**
  - 两端色差 159、20 格中 18 个唯一色
- ⇒ `visualMap.min/max` 确为接口真实极值（[-35.83, -11.60]，非默认 -20/20），着色连续可辨。

*开发 · 2026-12-13 · DS-DEV-306 交付附注（CAVEAT 1 像素级补证闭环）*
