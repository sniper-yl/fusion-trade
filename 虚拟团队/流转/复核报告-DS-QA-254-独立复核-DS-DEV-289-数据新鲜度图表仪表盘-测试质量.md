# 复核报告 · DS-QA-254 · 独立复核 DS-DEV-289（数据新鲜度图表仪表盘）

【复核报告】
产出会话：测试/质量（独立会话，接续） · 2026-12-10 19:17 +0800
复核对象：DS-DEV-289（索引 #606）交付件 + 取证 `data/dsdev289/` + `web/src/components/DataView.tsx` 落点 + 线上实测
对应复核单：派单-DS-QA-254-独立复核-DS-DEV-289-数据新鲜度图表仪表盘-测试质量.md（mtime 2026-12-10 19:11:28 +0800）
本报告 mtime：写入时刻 2026-12-10 19:17 +0800（晚于派单件，满足 R11.1 时序）

> **独立性声明（R11）**：本报告由测试/质量会话独立产出，不采信开发自述与 PM-1268 粗评（仅作对照）；所有数字由 QA 独立复跑脚本、只读 API 复算、源码审计与截图目视得到。

---

## 三层结论

**事实（独立实测可证）**
1. **独立复跑交互断言**：`cd web && npm run build` → `BUILD_EXIT=0`；`node evidence_289_freshness.mjs ../data/dsqa254` → `INTERACTION_EXIT=0`、`SUMMARY total=18 pass=18 fail=0`（QA 独立目录，未覆盖开发取证）；QA 取证目录 7 类文件、零空件（486,614 B）。
2. **E1 三图表形态**：脚本实测 `E1a canvas_ink_pixels=77989`（甘特/时间轴）、`E1b=22274`（近 7 日趋势）、`E1c indicators=27 api_items=27`（三色状态指示器）；QA 目视 `data/dsqa254/E1-dashboard.png` 为真实渲染 UI——状态指示器 + 滞后交易日甘特条 + 近 7 日趋势 + 折叠矩阵，图表在矩阵上方，满足「至少一种」且远超。
3. **E2 / R3 API 实值**：QA 独立 curl `/api/monitor/data-freshness` → `n_items=27`、`levels={info:15,warning:7,critical:5}`、`null_workday_lag=4`（表名 rt:query / rt:trade_date / rt:write_delta / stock_disclosure_schedule），字段 `age_hours/latest/level/max_age_hours/message/metric/passed/table/timestamp/workday_lag`；脚本 `E2a ui=27 api=27 diff=[]`、`E2b mismatch=[]`；源码只读取实际存在字段，未假设 `lag_days`，未把 `age_hours` 冒充 `workday_lag`。
4. **E3 表格折叠**：脚本 `E3a before_expand={rows:0,headers:1,label:'明细表（27 个数据集 · 点击展开）'}`、`E3b rows=27 api_items=27`；QA 目视 `E3-matrix-expanded.png` 展开后 8 列矩阵真实渲染。
5. **E4 构建与 console**：QA 复跑 build EXIT=0（仅 chunk-size warning）；主流程 `console_errors=0`、`page_errors=0`（脚本 E4a/E4b）。R4 断网场景 `degrade_console_error_count=16` 均为主动 `route.abort()` 触发的 `Failed to load resource: net::ERR_FAILED` 网络噪声，`degrade_pageerror_count=0`——与应用错误分开记录，非失败。
6. **R1 缺数据不填 0**：脚本 `A3 null_count=4`、`R1a cell='—'`、`R1b cell='—'`；QA 源码审计未发现 `workday_lag ?? 0` / `age_hours ?? 0`（DashboardView 旧伪趋势 `age_hours ?? 0` 已被本单迁出并删除，QA 核 `git diff` 的删除行坐实）；`Gantt` 用 `workday_lag != null` 过滤、趋势 `connectNulls=false`、无记录日省略、不插值不预测。
7. **R4 失败降级**：脚本 `R4a gantt_empty=true trend_empty=true`、`R4b indicators=0 text='暂无数据新鲜度记录（如实空态，禁 mock）'`、`R4c page_errors=0 body_alive=true`；QA 目视 `R4-degrade.png` 显示三处如实空态文案、无崩溃、无假数据。源码含 `.catch(()=>null)`、`LazyChart` 空态。
8. **R2 过度实现 / R5 越权**：QA 核 `git status --short -- web/src/components/common/LazyChart.tsx web/src/api.ts web/server.py` 零输出（本单未改公共组件/API/后端）；改动仅 `DataView.tsx`（新增 DS-DEV-289 仪表盘 hunk）与 `DashboardView.tsx`（迁出错误落点 hunk），未新增 ML/预测/新 API/新清洗；QA 未改台账/索引/流水/派单。
9. **截图真实性与口径**：三张 PNG 经 QA 目视确为真实渲染（非拼接空图）；开发交付首屏声明「本模型不能读取图片像素」属如实边界，QA 本报告以实际目视 + DOM/canvas/API 数值双重取证，不采信自述。

**推断（基于事实的分析，非实测结论）**
1. E1-dashboard 截图中 `rt:query` 显示「— 超期」——`workday_lag=null` 但 API `level=critical`，指示器按 API level 映射、滞后值显「—」，符合「不造数、level 实值」口径，非缺陷。
2. 主流程 18/18 与 QA 复跑逐条一致，无随机性；R4 断网 16 条 console 噪声系测试诱发，与交付记载一致。
3. `DashboardView.tsx` 与 `DataView.tsx` 混有多单改动，QA 仅按 `git diff` 的 DS-DEV-289 hunk 归属判断，不把整文件改动归本单。

**未知（未实测/不在本单范围）**
1. 截图像素级篡改检测未做（仅目视 + `file` 类型/非零 + 脚本数值断言）；交付方未改原始截图的自述未被独立证明，但 QA 复跑生成的新截图与开发截图显示一致。
2. 后端 `/api/monitor/data-freshness` 数据补齐（DS-DE-289-A 范围）不在本单；14 因子 pending / 数据滞后为数据侧遗留，本单仅如实呈现。
3. 用户视觉确认属结案判据，非 R11 范围；本复核不代签 PM close。

---

## 一、判据逐条（E1~E6 + R1~R5）

| 判据 | 结论 | 关键独立实证 |
|---|---|---|
| E1 图表形式仪表盘 | PASS | canvas_ink 77989/22274、indicators=27；QA 目视三种图表真实渲染 |
| E2 数据来自 API 实值 | PASS | QA 独立 curl 27 items/null 4；E2a diff=[]、E2b mismatch=[]；源码无假设字段 |
| E3 表格保留为补充 | PASS | E3a 默认折叠 rows=0、E3b 展开 rows=27；QA 目视 8 列矩阵 |
| E4 build/console | PASS | BUILD_EXIT=0；主流程 console_errors=0、page_errors=0；R4 噪声单列 |
| E5 取证齐全 | PASS | 开发 7 件零空；QA 独立 7 类零空 486,614 B |
| E6 不动红线 | PASS | 未改 LazyChart/api.ts/server.py；无造数/填0/改清洗；未 commit |
| R1 缺数据「—」不填 0 | PASS | null_count=4、cell='—'；源码无 `?? 0`、connectNulls=false、旧伪趋势已迁出 |
| R2 过度实现 | PASS | 仅新增要求的图表/指示器/折叠；无 ML/预测/新 API/新清洗 |
| R3 API 一致性 | PASS | 字段与真实返回一致；未假设 lag_days；age_hours 不冒充 workday_lag |
| R4 失败降级 | PASS | 空态 true、indicators=0、pageerror=0、body_alive；QA 目视无假数据 |
| R5 红线 | PASS | 未改台账/索引/流水/派单；未伪造证据 |

**功能缺陷**：无阻断级缺陷。

---

## 二、红线与约束（独立复核）

**红线逐条（R1–R12 + R11.1）**：R1 通过（缺值「—」、不填 0、无造数）/ R2 通过（无滑点配置改动）/ R3 通过（N/A）/ R4 通过（未动 `indicators/`）/ R5 通过（N/A）/ R6 通过（N/A）/ R7 通过（取证齐全、可复跑）/ R8 通过（N/A）/ R9 通过（N/A）/ R10 通过（N/A）/ R11 通过（本报告独立产出，mtime 19:17 > 派单 19:11:28）/ R11.1 通过（首屏三要素齐 + 时序成立）/ R12 通过（系统线 DS 前缀正确）。**红线触碰：0 条。**
**约束逐条 C1–C8**：全部符合（未改技术栈/存储口径/指标模块；缺失如实；未引入规范外依赖）。**约束违反：0 条。**

**数据抽查**：QA 独立 curl API 全 27 项 + 4 处 null + 脚本 E2a/E2b 对账 + 源码 `?? 0`/mock 扫描（6+ 项），未发现填充/插值/造数。
**指标抽查**：图表仅呈现 API 既有 `workday_lag/level/passed`，未新增指标；未动 `src/indicators/`、`src/factors/`。
**口径校验抽查**：UI 表名集合与 API 逐项一致（diff=[]）、滞后值逐项一致（mismatch=[]）；`age_hours` 与 `workday_lag`、`max_age_hours` 未混用。

**产品视角评审**：是否符合产品定义：是（图表仪表盘按派单 E1~E6 实现，落点 DataView 纠偏）；业界最佳实现对照：【适配】状态指示器+甘特+趋势+折叠明细表、失败降级空态；易用性/可用性：达标（图表在前、明细折叠可展开、缺值「—」、断网不崩）。

---

## 结论

**PASS（放行）** —— E1~E6 全过、R1~R5 全拒、红线 0 触碰、约束 0 违反；三图表形态、API 实值、折叠明细、缺值「—」、断网降级均经 QA 独立复跑与目视核实，无造数/填 0/过度实现/越权。

**观察（不阻断）**：
1. R4 断网诱发 16 条 Chromium failed-resource console 噪声（`degrade_pageerror_count=0`），非应用错误。
2. `DashboardView.tsx` / `DataView.tsx` 混有多单改动，本复核仅按 DS-DEV-289 hunk 归属，未将整文件改动归本单。
3. 截图目视 + 脚本数值双重取证；未做像素级篡改检测（非本单要求）。

本复核**不代签 PM close**、不改索引/流水/台账主表；QA 仅自落回执与本报告、追加 QA-257 回合。

---

## 附录：命令与输出（独立实测原文摘录）

```
$ cd web && npm run build → BUILD_EXIT=0
$ node evidence_289_freshness.mjs ../data/dsqa254 → INTERACTION_EXIT=0
PASS A1 … items=27   PASS A3 … null_count=4
PASS E1a … canvas_ink_pixels=77989   PASS E1b … 22274   PASS E1c … indicators=27 api_items=27
PASS E2a … ui=27 api=27 diff=[]    PASS E2b … mismatch=[]
PASS E3a … before_expand rows=0    PASS E3b … rows=27 api_items=27
PASS R1a/R1b … cell="—"
PASS E4a console_errors=0 []       PASS E4b page_errors=0 []
PASS R4a gantt_empty=true trend_empty=true
PASS R4b indicators=0 text="暂无数据新鲜度记录（如实空态，禁 mock）"
PASS R4c page_errors=0 body_alive=true console_errors=16（主动 abort 噪声）
SUMMARY total=18 pass=18 fail=0

$ curl -s http://127.0.0.1:8788/api/monitor/data-freshness | … 
n_items=27 levels={'info':15,'warning':7,'critical':5} null_workday_lag=4
fields=['age_hours','latest','level','max_age_hours','message','metric','passed','table','timestamp','workday_lag']
null_lag_tables=['rt:query','rt:trade_date','rt:write_delta','stock_disclosure_schedule']

$ grep -nE 'workday_lag \?\? 0|age_hours \?\? 0' web/src/components/DataView.tsx → 零命中
$ git status --short -- web/src/components/common/LazyChart.tsx web/src/api.ts web/server.py → 零输出
$ find data/dsqa254 -maxdepth 1 -type f -size 0 -print → 零输出；wc -c 总计 486,614 B
$ QA 目视 E1-dashboard.png / R4-degrade.png → 真实渲染 UI / 如实空态无假数据
```

**QA 改动文件清单**：新增本报告；`orchestrator/v1/sessions/qa/DONE_DS-DEV-289.md`；台账 QA-257 回合；`data/dsqa254/` 独立取证。未改代码/交付件/索引/流水；未 commit/push（归 PM 结案人统一提交）。
