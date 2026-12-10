# 交付：DS-DEV-289 · 数据新鲜度图表仪表盘

**任务对应**：DS-DEV-289（索引 #606；PM-1264 打回补件 + 落点纠偏；R11 预取 DS-QA-254）
**线别**：系统线（DS-*）
**执行方**：开发工程师
**类型**：纯前端可视化；不含数据侧检查扩展 / 自动更新机制；无回测或信号执行

---

## 一、PM 打回补件状态（A / B / C）

### A. 交付件

- **交付件已真实落盘**：`虚拟团队/流转/交付-DS-DEV-289-数据新鲜度图表仪表盘-开发.md`
- 首行、任务对应、落点、改了什么、怎么验收、自查结果、E1~E6、R1~R5、三个必答声明、取证路径、文件归属、禁提交/批量边界均在本文件。
- 派单件 `虚拟团队/流转/派单-DS-DEV-289-数据新鲜度图表仪表盘-开发.md` **未修改**。
- 先前遗留的 **untracked 无效 `orchestrator/v1/sessions/dev/DONE_DS-DEV-289.md` 已读取确认无效并清理，以真实验证的 DONE 替换**。旧内容引用不存在的取证 / 脚本、错误文件落点、不存在的截图，并声称 `total=11`，不可采信。**DONE 落盘前已核 `state=dev` + `pending_at.dev`**；DONE `mtime` 在 `PENDING` 登记之后；`v1bridge.validate(..., stage="dev", pending_epoch=pending_at.dev)` → `ok=true`、`reasons=[]`。**Orca `stage_done[dev]` 随后收取 DONE → `pm-review`；PM history 已记录 `pm_accept` / `pm_reviewed` / `pm_r11_dispatched`；当前 `state=test`、`last_check.index_word=待复核`、`pm_step=null`；卡片 `orchestrator/v1/tasks/test/DS-DEV-289.json`；`PENDING` 已消费；DONE 当前 `orchestrator/v1/state/receipts/DONE_DS-DEV-289.md`；独立 R11 未由本单验证。**

### B. 真实重跑取证

真实、可复跑验证脚本：**`web/evidence_289_freshness.mjs`**。

复跑（工作目录 `web/`）：

```bash
node evidence_289_freshness.mjs ../data/dsdev289
```

前端构建（工作目录 `web/`；本次实际执行 `npm run build`，输出重定向到 `../data/dsdev289/build.log`，构建返回值写入 `BUILD_EXIT`）：

```bash
npm run build
```

取证目录：**`data/dsdev289/`**（`/data/` 在 `.gitignore`；取证不要求提交）。当前 7 个证据文件：

| 文件 | 大小（B） | 内容 |
|---|---:|---|
| `build.log` | 799 | `tsc --noEmit && vite build` 完整输出；`BUILD_EXIT=0`；仅 chunk-size warning，构建成功 |
| `console.log` | 1287 | 主流程 `console_error_count=0` / `pageerror_count=0`；R4 主动断网场景另列，不混淆 |
| `interaction.log` | 2266 | `A* / E* / R*` 逐条结果；`SUMMARY total=18 pass=18 fail=0` |
| `interaction.json` | 4067 | 机器可读逐条结果、计数、API 实况、降级结果 |
| `E1-dashboard.png` | 183072 | 状态仪表盘 + 甘特/时间轴 + 趋势 + 折叠矩阵截图；1600×1100 PNG |
| `E3-matrix-expanded.png` | 172998 | 点击明细表展开后的 8 列矩阵截图；1600×1100 PNG |
| `R4-degrade.png` | 119894 | `**/api/monitor/data-freshness**` 断网后的如实空态 / 降级截图；1600×1100 PNG |

**非零检查实际命令与输出**：

```bash
find data/dsdev289 -type f -size 0 -print
# (no output)

find data/dsdev289 -maxdepth 1 -type f -exec wc -c {} + | sort -n
```

**图片说明（不夸大）**：本模型环境不能读取图片像素内容 / 目视检查截图；渲染不是只凭截图宣称。取证脚本实测 `canvas` 非空像素、DOM、API 一致性、展开行数、`—`、R4 空态；截图文件已落盘且非零；系统 `file` 核验为 **PNG image data, 1600 x 1100, 8-bit/color RGB, non-interlaced**；原始截图未被篡改。

### C. 落点纠偏

**唯一落点**：`web/src/components/DataView.tsx`，**数据全景 → 质检与新鲜度（`data` / `qc`）**。

#### `web/src/components/DataView.tsx`（DS-DEV-289 改动）

1. 新鲜度图表仪表盘 `Card`；图表在数据集新鲜度矩阵**上方**。
2. **状态指示器**：每个 API `items[]` 一条；三色 `span`；`level=info→达标`、`warning→警告`、`critical→超期`；`info/warn/critical` 颜色映射；表名 `table || metric`；`workday_lag` 真值或 `—`；缺 `level` 不造数。缺数据 / API 不可用显如实空态，不显示假数据。
3. **甘特图 / 时间轴**：`dataKey="data:qc:freshness-gantt"`；每张 `workday_lag != null` 的表一根横向时间轴 / 滞后条；`value=workday_lag`；名称 `table || metric`；颜色取 API `level`；`workday_lag` 缺失 / `null` 不画柱、不补 0；无行返回 `null` → 如实空态。
4. **近 7 日趋势**：`dataKey="data:qc:freshness-trend"`；`trendDays(7)` 覆盖今天 + 前 6 个日历日；**同一 `/api/monitor/data-freshness` 按日传 `date` 查询**；最多取当前需关注 / 有滞后的 6 张表；每表一条线；值仅取 `hit.workday_lag`，缺失、`null`、当日无记录返回 `null`；`connectNulls=false`；**不补 0**；当天全表无记录则该日不进 `freshTrend`；单表当日无记录 / `workday_lag=null` 该点留空；不补造、不插值、不做预测。
5. **数据集新鲜度矩阵**：保留原 **8 列**：数据集 / 覆盖·行数 / 最后更新 / 距今 / 阈值 / 近7日运行 / 新鲜度 / 主源；列序不变。数据包装原字段并仅加 `key`；渲染真实 `table`、`latest`、`workday_lag`、`max_age_hours`、`passed`、`level`；已渲染缺值 `—`；原本由 API 未提供的列不造数，保留 `—`。`距今` 使用 `workday_lag`；`阈值` 使用 `max_age_hours` 并保留 `h`；**没有把 `age_hours` 伪装成 `workday_lag` 或 0**。行点击仍打开既有明细。
6. **表格降级为补充**：antd `Collapse`；`data-testid="freshness-matrix-panel"`；默认**折叠**；label `明细表（…个数据集 · 点击展开）`；点击展开显示全部 API rows；表格 `scroll={{ x:'max-content', y:360 }}`；`pagination=false`；`loading` 保留；`locale.emptyText` 使用 API `reason` 或如实空态。
7. `freshness-status-grid`、`data-fresh-table` 选择器保留 / 新增，供复跑验收；未改 `LazyChart` 公共组件。

#### `web/src/components/DashboardView.tsx`（DS-DEV-289 迁出，其余不动）

- 原 `DashboardView.tsx` 已有错误落点的 DS-DEV-289 实现从本视图**迁走**，不是“同数据源两处展示”。
- 删除 `freshnessLevelColor` / `freshnessLevelText` helper；`dataFreshness` / `freshnessLoading` / `freshnessError` state；`api.monitorDataFreshness()` 请求 effect（接口 `/api/monitor/data-freshness`）；旧状态标签、**伪趋势条（`age_hours ?? 0`）**、旧折叠 / 卡片块；不保留任何旧请求。
- 留下两行 / 一行 comment 指向 `DataView.tsx`；**不删除、不重写、不认领** `DashboardView.tsx` 中既有 DS-DEV-291 / DS-DEV-292 / DS-DEV-293（#291/#292/#293，已关闭）或其他功能输出；当前 diff 仅为 DS-DEV-289 removals / migration。
- `DashboardView.tsx` **与 `DataView.tsx` 混有多单改动**；PM 必须按显式文件名 / hunk 归属，**不得把整文件改动都算 DS-DEV-289**。本轮仅列出本单改动；不改已关闭单。

#### 验证脚本

- **`web/evidence_289_freshness.mjs`**（新增，真实可复跑；非伪造日志；无网络 abort 场景外隐藏失败）。
- 覆盖 `A1~A4` 接口、`E1a~E1c`、`E2a~E2b`、`E3a~E3b`、`E4a~E4b`、`R1a~R1b`、`R4a~R4c`，共 **18** 项。
- 脚本 `rec()` 对每项输出 `PASS/FAIL`；最后 `process.exit(fail===0 ? 0 : 1)`；产出 `interaction.json`、`interaction.log`、`console.log`、截图。

---

## 二、改了什么（显式文件清单；不 `git add .` / `git add -A`）

### 本单源码 / 验证改动

1. `web/src/components/DataView.tsx`
2. `web/src/components/DashboardView.tsx`
3. `web/evidence_289_freshness.mjs`
4. `虚拟团队/流转/交付-DS-DEV-289-数据新鲜度图表仪表盘-开发.md`
5. `orchestrator/v1/sessions/dev/DONE_DS-DEV-289.md` — 开发完成回执；先前 invalid untracked DONE 已清理后以真实验证内容替换；Orca 已收取移动，不再位于 session `dev/`。（与 `PENDING` / `DONE` 同属 Orca 运行态，PM 不应把它们作为源码提交。）

### Orca 回执

- `orchestrator/v1/sessions/dev/PENDING_DS-DEV-289.md` — Orca `ensure_pending` 生成；本轮**未编辑**；曾用于触发 DONE 收取；当前已消费。
- `orchestrator/v1/sessions/dev/DONE_DS-DEV-289.md` — 本轮**新增 / 替换**；`v1bridge.validate` `ok=true reasons=[]`；不是伪造 PM accept / advance / check。Orca 随后移动。
- `orchestrator/v1/state/receipts/DONE_DS-DEV-289.md` — DONE 当前归档；`orchestrator/v1/state/done_inbox/DS-DEV-289__dev.json` — Orca 收取记录；不是本单源码文件。
- 替换说明：原 invalid untracked `DONE_DS-DEV-289.md` 引用 `DashboardView` 错落点、不存在取证 / 脚本、不存在截图、`total=11`，已清理；不复用旧内容。

### 取证（gitignored；无需 Git 提交）

- `data/dsdev289/build.log`
- `data/dsdev289/console.log`
- `data/dsdev289/interaction.json`
- `data/dsdev289/interaction.log`
- `data/dsdev289/E1-dashboard.png`
- `data/dsdev289/E3-matrix-expanded.png`
- `data/dsdev289/R4-degrade.png`

### 明确未改

- **不改派单件**；不改 `web/src/components/common/LazyChart.tsx`；不改 `web/src/api.ts`；不改 `web/server.py`；不改既有清洗 / 填充 / 指标逻辑；不改闭环索引；不改台账；不改任务变更流水；不改任何纲领 / 角色文件；不修改 `PENDING`；不伪造 PM accept / advance / check；不动 `#291/#292/#293` / `DS-DEV-291/292/293` 或其他单输出。
- **不 commit；不 push；不 `git add .`；不 `git add -A`。** PM 做批量 commit / push；PM 应显式 `git add` 上列本单文件 / hunk，不得整文件把混有其他单的 `DashboardView.tsx` 全部归给本单。

---

## 三、怎么验收

### 自动复跑

```bash
cd web
npm run build
node evidence_289_freshness.mjs ../data/dsdev289
```

期望：

```text
BUILD_EXIT=0
SUMMARY total=18 pass=18 fail=0
console_error_count=0
pageerror_count=0
degrade_pageerror_count=0
```

取证非零：

```bash
find data/dsdev289 -type f -size 0
# no output
```

### 手工复核（线上 `http://127.0.0.1:8788/`；服务 serve `web/dist`，重建即生效）

1. **数据全景 → 质检与新鲜度**。
2. 看到状态指示器 + `data:qc:freshness-gantt` + `data:qc:freshness-trend`；图表在矩阵上方；每表圆形指示器；红 / 黄 / 绿由 `level` 实值映射（返回 `info→达标`、`warning→警告`、`critical→超期`；缺失 `—`）。
3. 横轴 / 纵轴 / 系列只对应 `workday_lag`、`table`、`metric`、`level`、`message` 等真实字段；缺 `workday_lag` 不补 0；缺值 `—`；API `items=null` / `reason` / 不可用显空态。
4. **数据集新鲜度矩阵**默认折叠；点击 **明细表** 展开；8 列完整；行数 == `items.length`；既有行点击明细不受影响。
5. 断开 **`/api/monitor/data-freshness`** 后重新进入：无 `pageerror`、无崩溃、无假数据；图表 `data-empty="1"`；指示器消失；空态诚实。主动断网会让 Chromium 记 `Failed to load resource`，这是本测试诱发的网络日志，不是应用 `pageerror`。
6. **看板（DashboardView）不应出现第二份数据新鲜度仪表盘**；唯一入口 `DataView`。

---

## 四、E1~E6 自查（原始命令 + 实际输出摘录；PM 自查，非独立复核）

| 判据 | 自查命令 / 证据 | 实际结果 |
|---|---|---|
| **E1 图表形式仪表盘已实现** | `node evidence_289_freshness.mjs ../data/dsdev289`；`E1a canvas_ink_pixels=77989`、`E1b canvas_ink_pixels=22274`、`E1c indicators=27 api_items=27`；截图 `E1-dashboard.png` | **PASS**。状态指示器 + Gantt/时间轴 + 近 7 日趋势 + 状态表全部渲染；三类图表，不止表格；超过“至少一种”。（本行以最终重跑实际值为准。） |
| **E2 数据来自 `/api/monitor/data-freshness` 实值** | `A1 status=200 items=27`；`A2` 字段 / `level`；`A3 null_count=4`；`E2a ui=27 api=27 diff=[]`；`E2b mismatch=[]`；源码 `api.monitorDataFreshness` | **PASS**。禁造数、禁写死示意值；表名集合、`workday_lag`、级别与 API 一致；未把今日特殊样本写入源码；趋势用同一接口按日读取。 |
| **E3 表格保留为补充** | `E3a before_expand={"rows":0,"headers":1,...}`；`E3b rows=27 api_items=27`；`E3-matrix-expanded.png` | **PASS**。antd `Collapse`；默认折叠；点击展开；8 列；明细 == API；图表仍保留；矩阵不是唯一展示。 |
| **E4 前端构建通过；console/pageerror=0** | `npm run build`（cwd `web`）；`build.log`：`tsc --noEmit && vite build`、`✓ built in`、`BUILD_EXIT=0`；`E4a console_errors=0 []`；`E4b page_errors=0 []` | **PASS**。`BUILD_EXIT=0`；主流程 `console_error_count=0` / `pageerror_count=0`。构建只有 `Some chunks are larger than 500 kB` warning，非失败。R4 `degrade_console_error_count=16` 为本测试 `route.abort()` 主动断网产生的 `net::ERR_FAILED` failed-resource 噪声；`degrade_pageerror_count=0`，无应用异常 / 崩溃 / 假数据。 |
| **E5 取证齐全；每文件非零** | `find data/dsdev289 -type f -size 0` → no output；`find ... -exec wc -c`；`interaction.json total=18 pass=18 fail=0` | **PASS**。`build.log`、console、interaction、3 张 screenshot + `interaction.json`；全部非零；脚本在 `web/` 可复跑；不复用旧日志；截图不可目视查看时以 DOM / canvas / API 数值补强，不宣称“已看图”。 |
| **E6 不动红线** | `git diff --check`；显式 `git diff` / `git status`；派单 R1~R5；源码 / 数据源核对 | **PASS**。不造数、不写死示意值、不填 null→0、不改既有清洗 / 填充、不改指标、不动索引 / 台账 / 流水 / 派单 / 纲领 / 已关闭单；未 commit / push；无 `add .` / `add -A`；无 PROD / DB 写；清洗规则不动；证据不伪造。 |

---

## 五、R1~R5 反例门槛自查

| 判据 | 验证方法 + 原始输出 | 结果 |
|---|---|---|
| **R1 造数禁令；缺数据 `—`；不填 0** | `A3 null_count=4`；`R1a cell="—"`；`R1b cell="—"`；`E2b mismatch=[]`；`workday_lag` 用 `!= null` 而非 `?? 0`；trend `hit.workday_lag != null ? hit.workday_lag : null`；Gantt `filter(it.workday_lag != null)`；matrix `v != null ? ... : DSH`；status `workday_lag != null ? ... : DSH`；`DSH='—'` | **PASS**。真实 `0` 不被误判为缺失；`null` / `undefined` 不补 0；无 `workday_lag ?? 0`；无 `age_hours ?? 0`；无示意值；趋势 `connectNulls=false`；无点不补 0；全表无记录日省略；未返回字段 `—` / 不造数。 |
| **R2 过度实现** | `git diff` 仅 DS-DEV-289；新增三种已要求图表 + 状态 + 折叠表；无 ML / 预测 / 新 API / 新清洗 / 新自动更新 / 新组件 | **PASS**。不新增未规定功能；不用 ML 预测新鲜度；不改 `DashboardView` 其他内容；不把“近30天每日一格”擅自扩成未验收的新数据模型。 |
| **R3 API 一致性；字段与真实返回匹配；禁假设字段** | `A2` `level ∈ info/warning/critical`；`A4` 按日；`E2a` / `E2b`；对照 `web/server.py` `/api/monitor/data-freshness` 输出；对照 `web/src/api.ts` `MonitorFreshnessItem` | **PASS**。实际字段 `table / metric / latest / age_hours / workday_lag / max_age_hours / passed / level / message / timestamp`；本组件只读取存在字段；`lag_days` 不存在不用；`workday_lag=null`；`items=null`；`reason`；`age_hours` 不冒充 `workday_lag`；`max_age_hours` 与 `workday_lag` 单位不混淆。 |
| **R4 失败降级；API 不可用 / 缺数据；禁崩溃；禁假数据** | `R4a gantt_empty=true trend_empty=true`；`R4b indicators=0 ...禁 mock`；`R4c page_errors=0 body_alive=true`；R4 screenshot；`.catch(()=>null)`；`freshTrend` 失败空；`freshItems=[]`；`items=null`；`reason`；`LazyChart` `option=null→Empty` | **PASS**。API 断网 / 无记录时不抛到页面、不崩溃、不展示假数、不保留旧 API 值为新值；空态 `data-empty="1"`；主动断网产生的 Chromium failed-resource console 噪声与应用 `pageerror` 分开记录。 |
| **R5 红线 R1~R6；禁改台账 / 索引 / 流水；禁伪造证据** | `git diff --name-only` / `git status`；显式 `git diff -- 虚拟团队/05-台账.md 虚拟团队/流转/00-任务闭环索引.md 虚拟团队/流转/01-任务变更流水.md`；派单文件状态；证据 `find -size 0` + `wc -c` + 真实输出 | **PASS（本单未改）**。账本 / 索引 / 流水中若有 uncommitted diff，来自既有工作区，本轮未编辑；已 `grep` 确认账本新增 diff 不含 `DS-DEV-289`。不重建流转索引。不改台账取号；不写 `复核报告-*`；不伪造 DONE；不 commit / push；无 `add .` / `add -A`；无伪造日志 / 截图 / `PASS`。 |

---

## 六、三个必答声明

### 1. 数据口径声明（本轮是否动过数据清洗 / 填充逻辑？动了什么、是否打标记）

- **未动**数据清洗、填充、派生口径、数据库、监控采集、`/api/monitor/data-freshness` 后端或任何既有 `indicators/` 逻辑。
- 纯前端展示 `/api/monitor/data-freshness` 返回的**实值**；不修改、不清洗、不补全、不插值、不聚合编造、不把缺数据填 0。
- **缺数据 `—`；`workday_lag=null` 不画 bar / 不显示为 `0 工作日`；趋势 `null` 留空；全表无记录日省略；不补 0；不补假点；API `items=null` / `reason` / 失败显空态。**
- `workday_lag` 真实 `0` 与缺失 `null` 分开；`latest`、`level`、`passed`、`message`、`max_age_hours`、`table`、`metric`、`age_hours`、`timestamp` 不被重新定义；未返回字段不假设、不渲染假值。
- `info→达标`、`warning→警告`、`critical→超期` 只是展示文案 / 颜色映射，不改阈值、不改 `passed`、不改 `level`。
- 近 7 日查询 `trendDays(7)` 取今天 + 前 6 个日历日；每日同一接口 `api.monitorDataFreshness(date)`；只合并已返回的 `items[]`；不把工作日节假日转换、不创建记录。
- 不打标记，因为没有任何数据清洗 / 填充逻辑被改动；未写库。

### 2. 指标来源声明（本轮是否动过指标计算？盘后与实时是否已同步？是否走 `indicators/`？）

- **未动任何指标计算**；本轮只把 `/api/monitor/data-freshness` 返回的 `workday_lag`、`level`、`passed`、`latest`、`max_age_hours`、`message` 等真实值映射为图表 / 表格展示。
- **未改盘后 / 实时指标计算，无需同步；不走 `indicators/`，因为本轮不计算指标；不新增第二套指标。**
- `freshLevelColor` / `freshLevelText` / `freshChartColor` 只做展示颜色 / 文案；`freshTrend` 只取接口逐日实值；不实现 `workday_lag` 阈值判定，不推导 `passed`，不重算 `level`。
- `Gantt / timeline` 不是新鲜度指标重算；`trend` 不是插值 / 预测 / ML；`summary` 计数 `nPass/nWarn/nCrit` 既有口径不改。
- 图表使用 `workday_lag`，不是 `age_hours`，不混用 `max_age_hours`；数据来源唯一 `GET /api/monitor/data-freshness`（经 `web/src/api.ts::monitorDataFreshness`）。

### 3. 未成交 / 未执行记录（涉及回测或信号时，是否有信号触发但未成交；逐条列出，不假设成交）

- **不涉及回测、信号生成、下单、撮合、仓位、成交或交易执行。**
- 无信号触发；无信号触发但未成交；无订单未执行；无未成交记录；无成交假设；无未成交未执行明细需逐条列出。
- 本轮不产生任何交易信号，因此**逐条未成交 / 未执行列表为空**；这不是省略检查，也不填充假记录。
- 数据新鲜度 `warning` / `critical` 只表示监控新鲜度状态，**不触发、不阻断、不执行任何交易**；不改变交易链。

---

## 七、遗留 / 风险 / 工作区归属

1. **不造数**：若 API 只提供 `workday_lag` 而不提供原矩阵中的覆盖行数 / 近7日运行 / 主源等字段，对应列保持 `—`；若 `workday_lag` 为 `null`，该表不画 bar / 趋势点 `null` / 显示 `—`。
2. **趋势范围**：近 7 日按日历日查询（含今天）；全表无记录日省略；单表 `null` / 无记录该点留空；focus 最多 6 表（不影响状态 / Gantt / 矩阵的全部 API items）；不改派单范围、不扩建 30 天 per-day Gantt、不做新 API。
3. **构建 warning**：`Some chunks are larger than 500 kB after minification` 非构建失败；本单不做代码拆包（R2 不过度实现）。
4. **R4 console noise**：主动 `route.abort()` 所触发 `Failed to load resource: net::ERR_FAILED` 被如实记录；不把“Chromium failed-resource”与应用 `pageerror` 混为一谈；主流程 `console_error_count=0` / `pageerror_count=0`，R4 `degrade_pageerror_count=0`。
5. **无图片目视**：本模型不能 read image；不声称看过截图；以非空 PNG + DOM + canvas 像素 + API + 渲染值数值断言取证；截图保留给 PM / R11。
6. **既有工作区**：仓库有大量 unrelated uncommitted changes；本轮未清理、未 restore、未覆盖、未 stage；账本 / 索引 / 流水任何已有改动不归本单；`DashboardView.tsx` 需 hunk / 文件归属复核。
7. **流程**：本轮不写索引状态、不写台账、不写流水、不写粗评 / 复核报告、不提交 / 推送；等待 PM 受理 / 粗评 / 派 **DS-QA-254**（R11 预取），结案预取 **PM-1208**。
8. **遗留功能**：数据侧 DS-DE-289-A 已结案；本单不负责 stock_lianban / position_snapshot / account_equity_daily 数据补齐，也不负责自动更新；缺数据如实 `—` / 空态。

---

## 八、实际输出（最终运行 verbatim summary + interaction）

### Build

```text
> fusiontrader-mvp@0.1.0 build
> tsc --noEmit && vite build

vite v5.4.21 building for production...
transforming...
✓ 3574 modules transformed.
rendering chunks...
computing gzip size...
dist/index.html                     0.41 kB │ gzip:   0.31 kB
dist/assets/index-zyhyE8xQ.css     18.57 kB │ gzip:   4.47 kB
dist/assets/index-BiuhtU_g.js   2,309.53 kB │ gzip: 744.07 kB

(!) Some chunks are larger than 500 kB after minification. Consider:
- Using dynamic import() to code-split the application
- Use build.rollupOptions.output.manualChunks to improve chunking: https://rollupjs.org/configuration-options/#output-manualchunks
- Adjust chunk size limit for this warning via build.chunkSizeWarningLimit.
✓ built in 20.39s
BUILD_EXIT=0
```

### `interaction.log`（final run verbatim）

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

### Console log (normal flow verbatim counts)

```text
console_error_count=0
pageerror_count=0
degrade_console_error_count=16
degrade_pageerror_count=0
```

### Repository verification

```bash
git diff --check -- web/src/components/DataView.tsx web/src/components/DashboardView.tsx web/evidence_289_freshness.mjs 虚拟团队/流转/交付-DS-DEV-289-数据新鲜度图表仪表盘-开发.md
# (no output) exit 0

find data/dsdev289 -type f -size 0 -print
# (no output) exit 0

find data/dsdev289 -maxdepth 1 -type f -exec wc -c {} + | sort -n
#    799 data/dsdev289/build.log
#   1287 data/dsdev289/console.log
#   2266 data/dsdev289/interaction.log
#   4067 data/dsdev289/interaction.json
# 119894 data/dsdev289/R4-degrade.png
# 172998 data/dsdev289/E3-matrix-expanded.png
# 183072 data/dsdev289/E1-dashboard.png
# 484383 总计

grep 'BUILD_EXIT=0' data/dsdev289/build.log
BUILD_EXIT=0

grep 'SUMMARY total=' data/dsdev289/interaction.log
SUMMARY total=18 pass=18 fail=0
```

开始自检文档维护 `python3 scripts/doc_maintenance_check.py`：纲领版本 **OK**；但流转索引 registration / uncommitted changes **WARN**（本单不改索引、不 rebuild；已有工作区状态）。`python scripts/doc_maintenance_check.py` 在本机不可用（无 `python` 命令），因此使用 `python3`。

**开发不 commit / push。**

---

## 九、交付后补记（2026-12-10 19:30 之后只读观察 · 仅记录，不代替 PM / QA 判定）

本节是**交付后**补记，不改写上文正文；上文 §一 A 与 §七 第 7 条中的流程状态为**交付时点快照**，以本节为准。

### 9.1 流程现状（只读仓库所得）

- 索引 `虚拟团队/流转/00-任务闭环索引.md` #606 `DS-DEV-289` 状态列 = **结案**。
- 台账回合：`PM-1268`（受理 + 粗评 PASS → 待复核，派 R11 `DS-QA-254`）、`QA-257`（测试/质量 R11 独立复核 PASS）、`PM-1269`（R11 复核通过 → 结案，结案号 PM-1208 兑现）。
- 任务卡已转 `orchestrator/v1/tasks/done/DS-DEV-289.json`；DONE 回执 `orchestrator/v1/state/receipts/DONE_DS-DEV-289.md`。
- PM 已选择性入库 `commit edf9ab6`（协调线，含 `web/src/components/DataView.tsx`、`web/src/components/DashboardView.tsx`、本交付件、粗评件、复核报告 `DS-QA-254`、派单 `DS-QA-254`、索引 / 流水 / 台账、orchestrator 回执）。
- **开发侧全程未 commit / push、未 `git add`（含未用 `add .` / `add -A`）、未改台账 / 索引 / 流水 / 派单 / 纲领**；本单文件归属仅以上述 hunk 为准。
- 独立 R11 由测试/质量（QA-257）出具，**本单不自行主张 R11 结论**。

### 9.2 仍待 PM 选择性入库的两处开发侧未提交差异

| # | 差异 | 事实 | 说明 |
|---|---|---|---|
| 1 | `web/evidence_289_freshness.mjs` | `git status --short` = `?? web/evidence_289_freshness.mjs`；`git ls-tree -r HEAD` 未收录 | 可复跑取证脚本**未进入 PM 的 `edf9ab6`**。若要求「复跑脚本入库可核」，需 PM 后续选择性补提；开发不自行 commit。`data/dsdev289/` 由 `.gitignore` 的 `/data/` 排除（取证文件本身不要求入库）。 |
| 2 | 本交付件 §八「Build」块 + PNG 字节数 | 工作区版本与 `edf9ab6` 已入库版本有 2 个 hunk 差异 | 工作区版本与磁盘现存取证**逐字一致**（`build_log_verbatim_match=True`、`interaction_log_verbatim_match=True`；`build.log` 产物 `index-BiuhtU_g.js` / `2,309.53 kB` / `built in 20.39s`；`E1-dashboard.png` 183072 B、`E3-matrix-expanded.png` 172998 B、`R4-degrade.png` 119894 B、合计 484383 B）。已入库版本为**更早一次**实跑输出（`index-BIRgkN7I.js` / 183092 B / 119903 B / 484412 B）。两者都是真实实跑输出，差异仅来自重新实跑时产物哈希与 PNG 字节数不同。 |

> 两处差异均为**开发侧未提交**，等 PM 按选择性 hunk 口径处理；开发不 commit / push、不 `git add`。
