---
task_id: DS-DEV-289
stage: dev
role: dev
---

# 完成回执：DS-DEV-289 · 数据新鲜度图表仪表盘

## 交付与落点

- **交付件**：`虚拟团队/流转/交付-DS-DEV-289-数据新鲜度图表仪表盘-开发.md`
- **唯一落点**：`web/src/components/DataView.tsx`，`renderQc()` · **数据全景 → 质检与新鲜度**
- **迁移**：`web/src/components/DashboardView.tsx`，DS-DEV-289 旧的不完整 / 伪趋势 / 重复新鲜度块已移除，迁至 `DataView.tsx`；不再双显。保留 comment 指向新落点。
- **图表**：每表状态指示器；`data:qc:freshness-gantt`（`workday_lag` 滞后 Gantt / timeline）；`data:qc:freshness-trend`（近 7 日逐日真值，含今天 + 前 6 日，仅已返回记录，无记录日 / `null` 不补 0 / 不补造）；图表在矩阵上方。
- **矩阵**：原「数据集新鲜度矩阵」8 列保留；antd `Collapse` 默认折叠；`明细表` 点击展开；行数 == API `items.length`；行明细保留。
- **数据**：唯一来源 `GET /api/monitor/data-freshness`；`info / warning / critical`；真实 `table`、`metric`、`latest`、`workday_lag`、`max_age_hours`、`passed`、`level`、`message`、`age_hours`、`timestamp` 不重定义；**缺数据 / `workday_lag=null` / 其他 null / undefined → `—`，不填 0 / 不造数**；`items=[]` / `items=null` / `reason` / API 失败 → 如实空态 / 降级，不崩溃、不显示假数据；不加 threshold line；无 ML。
- **未动**：无数据清洗 / 填充 / 指标计算 / DB / 后端 / 阈值 / acceptance criteria 变更；`web/src/components/common/LazyChart.tsx`、`web/src/api.ts`、`web/server.py` 未改。

## 改动文件（显式归属；全部未 commit / 未 push）

1. `web/src/components/DataView.tsx` — DS-DEV-289 imports、freshness helpers、近 7 日 `freshTrend`、`renderQc` 图表、折叠矩阵；`passed` 缺失显 `—`；`trendDays(7)` 修正为今天 + 前 6 个日历日。文件整体是 uncommitted，PM 仍须按 hunk / 归属审查。
2. `web/src/components/DashboardView.tsx` — **仅列出 DS-DEV-289 改动**：删除 `freshnessLevelColor`、`freshnessLevelText`、`dataFreshness`、`freshnessLoading`、`freshnessError`、`api.monitorDataFreshness()` effect、旧状态标签 / 伪趋势 / 卡片 / 折叠块；留 migration comment。**该文件同时含 unrelated pre-existing uncommitted output，含已关闭 DS-DEV-291 / DS-DEV-292 / DS-DEV-293，以及其他非本单输出；不得 `git add` 整文件为 DS-DEV-289；不得把整文件改动归给本单；本会话未改动已关闭单。**
3. `web/evidence_289_freshness.mjs` — 新增真实、可复跑验证脚本；覆盖 A1~A4 / E1~E4 / R1 / R4；其余 E / R 由本交付 + 验收自查，不伪造脚本输出。
4. `虚拟团队/流转/交付-DS-DEV-289-数据新鲜度图表仪表盘-开发.md` — 交付件，三必答、E1~E6、R1~R5、命令 + 实际输出、文件归属、R4 noise、无 commit / push。
5. `orchestrator/v1/sessions/dev/DONE_DS-DEV-289.md` — 本完成回执。先前 invalid untracked DONE 已读取确认无效（旧 `DashboardView` 落点、不存在取证 / 截图、`total=11`、不存在验证脚本路径等），已由本回执替换；未复用其内容。
6. `orchestrator/v1/sessions/dev/PENDING_DS-DEV-289.md` — Orca `ensure_pending` 生成；本会话**未编辑**；完成信号为本 DONE。（不将其误算为源码改动。）

**不列入本单 / 未改**：`虚拟团队/流转/派单-DS-DEV-289-*.md`、`虚拟团队/05-台账.md`、`虚拟团队/流转/00-任务闭环索引.md`、`虚拟团队/流转/01-任务变更流水.md`、纲领、角色文件、`复核报告-*`；仓库中这些文件或其他 unrelated uncommitted changes 若存在，均为既有工作区状态，本会话未改、未 restore、未 stage、未覆盖。

## 真实取证（最终运行）

目录 `data/dsdev289/`（gitignored；全部 7 文件非零；3 张 1600×1100 PNG valid；`find ... -size 0` 无输出）：

- `build.log`
- `console.log`
- `interaction.json`
- `interaction.log`
- `E1-dashboard.png`
- `E3-matrix-expanded.png`
- `R4-degrade.png`

### Build

工作目录 `web/`；实际运行 `npm run build`；输出重定向 `../data/dsdev289/build.log`；返回值追加 `BUILD_EXIT`。

```text
> fusiontrader-mvp@0.1.0 build
> tsc --noEmit && vite build

✓ 3574 modules transformed.
✓ built in 21.56s
BUILD_EXIT=0
```

**复跑**：

```bash
cd web
npm run build
node evidence_289_freshness.mjs ../data/dsdev289
```

### Interaction（`interaction.log` verbatim checks / final counts）

```text
PASS A1 GET /api/monitor/data-freshness 返回 200 且 items 非空数组 :: status=200 items=27 reason=-
PASS A2 每个 item 含 table/level/passed/workday_lag 键；level ∈ {info,warning,critical}（R3 禁假设字段） :: levels=["info","warning","critical"]
PASS A3 workday_lag 为 number 或 null（null 未被填 0，R1 前提） :: null_count=4
PASS A4 按日参数可用（趋势图数据源为同一接口逐日实值） :: date=2026-12-07 status=200 items=26
PASS E1a 甘特图/时间轴已渲染（div[data-key=data:qc:freshness-gantt] + canvas 有非空像素） :: canvas_ink_pixels=77989
PASS E1b 趋势图已渲染（div[data-key=data:qc:freshness-trend] + canvas 有非空像素） :: canvas_ink_pixels=22274
PASS E1c 状态仪表盘：每表一个三色圆形指示器（数量 == API items 数） :: indicators=27 api_items=27
PASS E2a 状态仪表盘表名集合 == API items 表名集合（禁造数/禁多造/禁少造） :: ui=27 api=27 diff=[]
PASS E2b 每个指示器上的滞后值 == API 的 workday_lag（null → 「—」，R3 字段一致） :: mismatch=[]
PASS E3a 数据集新鲜度矩阵默认折叠（折叠面板，点击展开看明细） :: before_expand={"rows":0,"headers":1,"label":"明细表（27 个数据集 · 点击展开）"}
PASS E3b 点击展开后明细表可见且行数 == API items 数（27 张表明细） :: rows=27 api_items=27 label=明细表（27 个数据集 · 点击展开）
PASS R1a 无滞后字段的表「rt:query」距今列显「—」而非 0 :: cell="—"
PASS R1b 无数据的列（覆盖/行数）显「—」而非 0 :: cell="—"
PASS E4a 主流程 console error 数 = 0 :: console_errors=0 []
PASS E4b 主流程 pageerror 数 = 0 :: page_errors=0 []
PASS R4a API 不可用时图表降级为空态（data-empty=1），不渲染假数据 :: gantt_empty=true trend_empty=true
PASS R4b API 不可用时指示器 0 个且显如实空态文案（禁造数/禁显示假数据） :: indicators=0 text="暂无数据新鲜度记录（如实空态，禁 mock）"
PASS R4c API 不可用时页面不崩溃（无 pageerror，主体仍在） :: page_errors=0 body_alive=true console_errors=16 (其中网络中断噪声 16 条为本次主动 abort 所致，非应用错误)
SUMMARY total=18 pass=18 fail=0
```

### Console / artifact verification

```text
console_error_count=0
pageerror_count=0
degrade_console_error_count=16
degrade_pageerror_count=0
```

`degrade_console_error_count=16` **不计为应用错误**：R4 主动 `route.abort()` 断开 `**/api/monitor/data-freshness**`，Chromium 记录 failed-resource `net::ERR_FAILED`；`degrade_pageerror_count=0`；主流程 `console_error_count=0` / `pageerror_count=0`。不把这些主动断网噪声写成产品 console failure。

```text
BUILD_EXIT=0
SUMMARY total=18 pass=18 fail=0
```

## E1~E6 / R1~R5

- **E1** 状态 + Gantt + 趋势已渲染；canvas 非空；图表在上；三类图表。**PASS**
- **E2** `E2a ui=27 api=27 diff=[]`；`E2b mismatch=[]`；`A1~A4` 真值；`level` / `workday_lag` 与 API 一致；禁造数 / 写死 / 假设字段。**PASS**
- **E3** 8 列；默认折叠；`E3a`；`E3b rows=27 api_items=27`；点击展开；既有行明细。**PASS**
- **E4** `npm run build` `tsc --noEmit && vite build` `BUILD_EXIT=0`；主流程 console / pageerror `0`；R4 pageerror `0`。**PASS**
- **E5** 7 证据文件非零；脚本可复跑；3 screenshots；build / console / interaction；无伪造日志。**PASS**
- **E6** 不改数据清洗 / 填充、指标、阈值、账本、索引、流水、派单、纲领、已关闭单；不 commit / push；无 `git add .` / `git add -A`；无 PROD / DB 写；保留 unrelated work。**PASS**
- **R1** `null` / undefined / 缺失 → `—` / 空态；`workday_lag=null` 不显 `0` / 不画 bar；趋势 `null` / 无记录不补 0；真实 `0` 保留；no `workday_lag ?? 0`；no `age_hours ?? 0`；`connectNulls=false`；全表无记录日省略。**PASS**
- **R2** 只实现规定图表 + 折叠表；无预测 / ML / 过度扩建；无其他单输出改动。**PASS**
- **R3** API 字段与真实返回一致；`info/warning/critical`；`items=null`；`reason`；不假设 `lag_days` / 不混 `age_hours` / `max_age_hours`；不把 `null` 填默认。**PASS**
- **R4** API 不可用 / 缺数据；`freshItems=[]`；`freshTrend=[]`；`data-empty=1`；空态；`.catch(()=>null)`；无 pageerror / 崩溃 / 假数据 / 伪装成功。**PASS**
- **R5** 未改账本 / 索引 / 流水 / 派单 / 粗评 / 复核；未伪造；未 `add` / commit / push；无越界文件；DS-DEV-289 与 unrelated changes 分离；`DashboardView.tsx` hunk-level attribution。**PASS**

## 三个必答声明

1. **数据口径声明（本轮是否动过数据清洗 / 填充逻辑？动了什么、是否打标记）**  
   未动数据清洗 / 填充 / 指标口径 / 数据库 / 采集 / 清洗规则。纯展示 `/api/monitor/data-freshness` 实值；缺数据 `—`；`workday_lag=null` 不补 0；不插值；不造数；无记录日省略；`info→达标`、`warning→警告`、`critical→超期` 只做展示。无标记需要添加。详见交付件 §六.1。
2. **指标来源声明（本轮是否动过指标计算？盘后与实时是否已同步？是否走 `indicators/`？）**  
   未动指标计算；盘后 / 实时无需同步；不走 `indicators/`，因为没有计算指标；不重算 `workday_lag` / `level` / `passed` / `max_age_hours`；不加阈值线。图表字段仅映射 API 已返回值。详见交付件 §六.2。
3. **未成交 / 未执行记录（涉及回测或信号时，是否有信号触发但未成交；逐条列出，不假设成交）**  
   不涉及回测、信号、下单、仓位、撮合、成交或执行；无信号触发、无信号触发但未成交、无订单未执行；逐条未成交 / 未执行列表为空；不造记录；数据新鲜度 `warning` / `critical` 不触发交易。详见交付件 §六.3。

## 最终工作区 / 边界

- 本 session 修改 / 新增仅本交付所列；其余 uncommitted changes 保留原状。
- `data/dsdev289/` 取证真实重跑；非零；不复用旧伪造；不交付本地路径作为唯一答案，交付件已落盘并随 PM 交接路径交付。
- **不 commit；不 push；不 `git add`；不 `git add -A`；PM batch-commit / push；PM 显式加入本单文件 / hunk；不要把混有 DS-DEV-291/292/293 与其他 unrelated output 的 `DashboardView.tsx` 整文件归给 DS-DEV-289。**
- `state=dev` + `pending_at.dev` 已核；本 DONE `mtime` 在 `PENDING` 登记之后；等待 PM accept / advance；不自改索引 / 台账 / 流水；不伪造状态；R11 预取 DS-QA-254；结案预取 PM-1208。
