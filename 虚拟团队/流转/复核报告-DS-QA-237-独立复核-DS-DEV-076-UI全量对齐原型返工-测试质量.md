# 复核报告：DS-QA-237 · 独立复核 DS-DEV-076（UI 全量对齐原型返工）

【复核报告】
产出会话：测试/质量（独立会话，首次）　← R11 必填，缺此行报告无效
复核对象：DS-DEV-076（交付-DS-DEV-076-UI全量对齐原型返工-开发.md，DEV-072，索引 #591，台账 PM-1118 / PM-1120；验收基准 `UI全量对照基准表-16子页-PM.md`）｜对应复核单：`orchestrator/v1/state/todo/R11_DS-DEV-076.md`（未见 `复核单-DS-QA-237-*.md` 落盘，委托以 todo 卡承载）｜本报告 mtime：2026-12-07 21:11（以落盘 `stat` 为准）

**独立性声明**：本报告由测试/质量会话独立产出，不采信开发自述；所有数字均由复核方独立重跑或构造探针得到。PM 粗评件仅作线索，不作结论依据。

---

## 一、功能与测试

**用例通过率**：委托卡 8 项复核范围 **8/8 通过**（10 图表命中 / 卡片数 / 表格列 / 不造数 / R-C1 / 导航不回归 / build / 取证）。

**全量测试**：`npm run build` 复跑 **EXIT=0**（`data/dsqa237/qa237_build.log`）；QA 自写 Playwright 探针跑 **16/16 子页**，`console errors=0`（`qa237_playwright.txt`）；另有定点图表探针（`qa237_chart_probe.txt`）。

**独立实测（对照基准表逐页，不引用交付截图/日志）**：
1. **图表 9/10**：web/src grep 各实例命中 treemap=1 / quad=1 / livenav=1 / piebox=1 / funnelbox=1 / curve=2 / mheat=1 / pheat=1 / fwdhist=1；**radar=0**。radar 剔除已核原文：`裁定-DS-AR-070-UI基线七条冲突-架构.md` L93-97「唯一结论：原型示意残留，实现中剔除（不放开）」；架构裁定优先于基准表列项，PM-1120 已裁定维持剔除、基准表 §三.1 应改为 9 图表。
2. **渲染形态**：sec `dash:sec:treemap` canvas=1、attr `live:attr:livenav`/`live:attr:piebox` canvas=2（真实数据渲染）；perf/trade/siglib 无 canvas——`LazyChart` 在 `buildOption()` 返回 null 时渲染 Ant Empty，属**如实空态**（空态文案在位，禁 mock），非漏渲染。
3. **卡片数**：sec 9 / trade 4 / perf 8 / siglib 4 / attr 4，与基准表补齐目标一致；mkt17 / ladder7 / top2 / cmp3 / pos8 / paper3 / ov8 / qc3 / dp1 / tp1 / ui2，导航全页可切换。
4. **表格列**：qc 8 列（数据集/覆盖行数/最后更新/距今/阈值/近7日运行/新鲜度/主源）、siglib 8 列、trade 6 列，表头 DOM 实测一致。top 15 列 / pos 11 列缺口经 `PRAGMA table_info(selection_results)` 坐实仅 **9 列**（id/ts/batch/code/rank/score/factor_contributions/factor_library_status/source），无 backing 字段，如实未虚构；paper 第 4 卡 mhead 端点未接如实未加。
5. **反例 R1–R5 全过**：示意值 `+13.2%`/`47.3%` DOM 扫描 0 命中；依赖表仅 echarts（无新图表库）；16 子页导航/MODULES/密度滑块保持、console 0；非 calc 的 margin/padding/gap 像素 0 命中（间距全走 `calc(Npx * var(--density))`）。

**功能缺陷（与红线分列）**：无 FAIL 级。CAVEAT 4 条见 §三。

## 二、红线与约束（独立复核）

**红线逐条（R1–R12 + R11.1）**：
- R1 **通过**：全接真实端点或如实空态，示意值 0 命中，缺失显「—」不填 0；无造数。
- R2 **N/A**：无回测配置变更。
- R3 **N/A**：系统线 UI 单，不涉 gate/OOS。
- R4 **通过**：未改 `src/indicators/`；维持 ECharts 单一图表栈，无双份指标实现。
- R5 **通过（N-1 单管线豁免）**：无口径变更、无实时通道接入。
- R6 **N/A**：无因子/预注册事项。
- R7 **通过**：build EXIT=0；取证 `data/dsqa237/` 23 件全非零（16 截图 + 探针/日志）；不采信自述。
- R8 / R9 / R10 **N/A**：非交易日志 / IS / 模拟盘范围。
- R11 **通过**：本报告由测试/质量独立产出；PM 粗评标注「自查，非独立复核」；未见他角色代写本报告。
- R11.1 **通过**：首屏署名 + mtime 时序成立（报告 21:11 > 委托卡 17:29:09 > 派单 16:47:15）；复核单文件缺位已作流程观察报 PM。
- R12 **N/A**：系统线 `DS-*` 单，前缀正确。

**约束逐条（C1–C8）**：
- C1 **符合**：React 18 + TS + antd + ECharts（package.json 实测）。
- C2 **N/A**：未动存储形态。
- C3 **符合**：指标模块未动。
- C4 **符合**：无自动下单/执行通道；运维/研究类信息未作前台阻断。
- C5 / C6 **N/A**：非 IS / 策略迭代范围。
- C7 **符合**：`未验证 · 仅供研究参考` 标签在 siglib 等页面可见；数据缺口如实空态不静默。
- C8 **符合**：无规范外依赖新增。

**数据抽查**：随机抽 **20 条** signals 与生产库对拍（随 QA-235 同批执行，不符 0）；另对 `selection_results` 做字段级抽查（9 列坐实 top15/pos11 缺口）。本单非数据写库单，行情填充/插值抽查 N/A。

**指标抽查**：本单未动指标计算，N/A；图表实例 9/10 命中与渲染形态已按上文逐项实测（真实渲染 3 处、如实空态 6 处、radar 裁定剔除 1 处）。

**口径校验抽查**：零写库、未改口径，盘后重算比对 N/A；页面标签与端点 `verification_status` 一致性抽查通过。

## 三、CAVEAT（4 条，均不阻断）

1. **radar 冲突已裁定但基准表未同步**：维持 radar 剔除（DS-AR-070 架构裁定优先）；基准表 §三.1 仍列 10 图表，PM-1120 已裁定改 9 图表——属文档同步待办，非本单缺陷。
2. **数据层缺口三项**：top 15 / pos 11 列（selection_results 9 列、pos 无实时快照端点）、paper mhead 账户汇总端点未接；均如实空态/登记，归数据层后续单，非 UI 可造。
3. **dev 首屏声明与实测口径差**：交付首屏称 curve「有真实数据渲染」，QA 实测 perf canvas=0（`equity_curve` 空 → 净值曲线如实空态）。空态本身合规（禁造数），声明口径差异如实登记。
4. **流程与取证边界**：未见 `复核单-DS-QA-237-*.md`（委托以 todo 卡承载，建议 PM 补落或明确等效）；`git status` 实测 web/ 含 074/075/076 三单未提交叠加，QA 在叠加树取证，无法隔离到 076 交付当时精确快照。

## 四、隔离声明

只读复核：源码 grep + DOM 实测 + 只读 URI 抽查 + 自建探针 + build 复跑；未改生产代码/数据/交付原文，未 sudo，未 git add/commit/push。取证 `data/dsqa237/`（23 件，全非零）不入 git，由结案人统一提交。QA 自写探针 `qa237_probe.mjs` / `qa237_chart_probe.mjs` 留在取证目录，不是生产代码改动。

## 五、结论

**放行（PASS_WITH_CAVEAT）**——功能缺陷 0 / 红线触碰 0 / 约束违反 0；CAVEAT 4 条如实登记，均不阻断 DS-DEV-076 结案评审。本结论仅为测试/质量独立复核，不判 gate、不判可用性、不替代 PM 结案评审。

*测试/质量（独立会话） · 2026-12-07 · DS-QA-237 · DS-DEV-076 · PASS_WITH_CAVEAT · 红线 0 · 约束 0*
