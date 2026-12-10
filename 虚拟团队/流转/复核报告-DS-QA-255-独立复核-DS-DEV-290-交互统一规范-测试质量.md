# 复核报告 · DS-QA-255 · 独立复核 DS-DEV-290（交互统一规范）

【复核报告】
产出会话：测试/质量（独立会话，接续） · 2026-12-09 18:26 +0800
复核对象：DS-DEV-290（索引 #607）交付件 + 取证 `data/dsdev290/` + 8788 线上实测
对应复核单：派单-DS-QA-255-独立复核-DS-DEV-290-交互统一规范-测试质量.md（mtime 2026-12-09 18:15:50 +0800）
本报告 mtime：写入时刻 2026-12-09 18:26 +0800（晚于派单/复核单，满足 R11.1 时序）
独立复跑取证落点：`data/dsqa255/`（QA 独立目录，未覆盖开发交付取证）

> **独立性声明（R11）**：本报告由测试/质量会话独立产出，不采信开发自述；所有数字均由复核方独立重跑或构造探针得到。PM 自查（PM-1224 PASS，20/20）仅作线索，不作为本复核结论依据。

---

## 三层结论

**事实（独立复跑可证）**
1. `npm run build` → `BUILD_EXIT=0`，`3574 modules transformed`，产物 `index-Cug1VLZn.js`（与开发 build.log 哈希一致，证明复核的是同一份代码），`✓ built in 21.82s`。
2. `node evidence_290_interaction.mjs ../data/dsqa255` → `SUMMARY total=20 pass=20 fail=0`，`consoleErrors=[]`。
3. 按派单「独立浏览器上下文」要求，另起 **2 个全新 node/浏览器进程**复跑：`run2`、`run3` 均 `20/20 fail=0 console=[]`，排除单页弹层残留误判。
4. J6 稳定性跨 3 轮共 9 次采样全部开抽屉：`796/805/787`、`802/785/786`、`801/790/792 ms`，无超时。
5. `node evidence_verify_086r.mjs ../data/dsqa255` → `OK=80 BAD=0`（5 视口×16 页导航回归）。
6. 接口实测：`GET / = 200`；`GET /api/nav/modules` 模块标题含「回测验证」（「验证」已改）；`GET /api/monitor/tasks` 8 项、`/api/monitor/data-freshness` 27 项。
7. 源码核验：`AppContext` diff 仅 `SELECT_STOCK.source` 增 `'table'`（与 087 同口径，本单未新增全局状态）；未发现新造 Drawer 组件；SettingsView 中 4 个运行时阈值为 InputNumber（本地暂存），其余口径/策略常量均以 `<span>{v} <Tag>只读</Tag></span>` 渲染、无输入框；`labels.ts` 查不到时 `?? raw` 原样回显，不臆造。
8. 视觉核验（QA 独立截图）：`J1a-drawer.png` 为右侧「标的详情 · sh.688502」抽屉，5 页签 + 真实 K 线图；`J3a-param-explain.png` 为「参数说明 · 新鲜度预警天数」弹窗（含参数ID/当前值/可编辑性）；`J4b-task-labels.png` 定时任务首列中文名、技术 ID 为副标题。均为真实渲染 UI，非拼接空图。
9. 纲领版本：`sha256sum *.md` 逐行与 `VERSION.md` 指纹清单一致（`v2026-12-08.1`）。

**推断（基于事实的分析，非实测结论）**
1. 三轮独立进程结果完全一致，PM-1224 的 20/20 与 QA 复跑一致，可排除弹层残留导致的假阳性。
2. 开发 interaction.log 的 J3c `readonlyTags=2`（指「数据源与质检参数」卡内只读 Tag 数）与 J3e `readonly=6`（「交易与风控参数」卡内只读 Tag 数）口径不同，非数据矛盾；QA 复跑同值，且源码确认所有非阈值参数均不可编辑。
3. 开发交付件 J6 摘要 `776/780/807ms` 与 interaction.log `787/799/795ms` 为不同批次采样；QA 三轮 9 次采样均稳定，结论不受影响。
4. 「复权口径」在 `web/src/copy.ts` 为静态文案「价格基准：apply_hfq 单点（前复权）」、「数据源归属」未单列为参数；派单 J3 括号为示例枚举，全部口径/策略常量实测只读，红线 R3 未被触碰。

**未知（未实测/不在本单范围）**
1. **ECharts canvas 内部交互**（K 线图缩放、tooltip 悬停、分栏点击等）脚本未覆盖，按派单 §四标「需人工目视」，本复核**不据脚本判定其缺陷**；截图中 K 线正常渲染，但内部交互未实测。
2. 4 个运行时阈值编辑结果仅前端 localStorage 暂存，后端配置写接口未接入；跨端持久化/后端生效**未实测**（开发遗留 1，PM-1224 已接受过渡态）。
3. 自选盯盘 watchlist、指数成分股、分区间样本股仍无数据源；有源时的填充正确性不在本单范围。
4. 用户视觉确认（数据补齐后终验）属结案判据，非 R11 范围；本复核不代签 PM、不判结案。

---

## 一、功能与测试

**用例通过率**：20/20 = 100%（三轮独立进程一致）。
**全量测试**：已跑派单判据交互脚本（3 轮）+ build + 086R 回归；未跑 pytest（本单判据为 J1~J7，派单未要求 pytest）。

**功能缺陷**：无阻断级缺陷。未发现可复现的交互回归或行为不一致。

**J1~J7 逐项判定**（引自独立复跑 `data/dsqa255/interaction_qa.log`）：

| 判据 | 结论 | 关键复跑输出 |
|---|---|---|
| J1 统一个股抽屉 | PASS | `J1a ... rows=20 tabs=5`；`J2a ... rows=8 tabs=5`；`J2b ... rows=8`；`J2c ... rows=9 tabs=5`；`J2d ... rows=9 tabs=5`；`J1b 天梯股票 chip 一步直达抽屉` |
| J2 四形态归一 | PASS | `J2a 涨停池行点击→个股抽屉（原无K线弹窗已废弃）`；`J2c2 ... drawer=true`（结算走右侧明细抽屉，非居中弹窗）；个股路径无居中弹窗残留；非个股明细统一右侧 Drawer |
| J3 设置页说明 | PASS | `J3a 参数名点击→说明弹窗`；`J3b 含参数ID/当前值/可编辑性`；`J3c inputs=4 readonlyTags=2`；`J3d value=5`；`J3e readonly=6 inputs=0`（红线常量只读） |
| J4 中文命名 | PASS | `J4a 菜单「验证」已改「回测验证」`；`J4b 服务心跳systemd_unit_heartbeat…`；`J4c 每日市值daily_market_cap…` |
| J5 弹层可关闭 | PASS | `J5a esc=true x=true mask=true`；`J5b 个股抽屉 Esc 可关且不遮挡`；`J5c 关后可再次正常点击` |
| J6 点击稳定 | PASS | `rows=8 times=796/805/787ms`（另两轮 `802/785/786`、`801/790/792`，共 9 次全开） |
| J7 build/console/取证 | PASS | `BUILD_EXIT=0`；`J7 console/pageerror=0 errors=0`；开发取证 22 件 2,214,299 B、`find -size 0`=0；回归 `OK=80 BAD=0` |

---

## 二、红线与约束（独立复核）

**反例门槛 R1~R6（派单 §三）**
- R1 两级钻取：**拒**。天梯 chip 一步直达抽屉（J1b）；Top20/涨停池/炸板池/交易记录/信号台账均一步到抽屉（J1~J2），无「先名单再详情」。
- R2 不同形态残留：**拒**。个股路径全为右侧统一个股抽屉（含 K 线 5 页签）；原涨停池无 K 线弹窗已废弃；仅「口径/参数说明」保留轻量 modal（派单允许）。
- R3 常量开放编辑：**拒**。J3e `readonly=6 inputs=0`；源码确认全部口径/策略常量无 InputNumber；4 个可编辑项均为运行时阈值且标「本地暂存」。
- R4 弹层关闭后遮挡：**拒**。J5a/b/c 三路径可关、关后可复点、不遮挡。
- R5 新造抽屉/全局状态：**拒**。AppContext 未新增状态（diff 仅枚举 `'table'`）；无新 Drawer 组件；复用既有 `StockDetailDrawer` + `AppContext SELECT_STOCK`。
- R6 造示意值：**拒**。`labels.ts` 映射缺失 `?? raw` 回显；无源面板保持如实空态；未写库、未改数据集；抽屉面板数据均来自既有只读接口。

**红线逐条（R1–R12 + R11.1）**：R1 通过（无造数，缺值 `—`）/ R2 通过（N/A，未动回测滑点）/ R3 通过（N/A，系统线）/ R4 通过（未动 `indicators/`）/ R5 通过（N/A）/ R6 通过（N/A）/ R7 通过（取证齐全、可复跑）/ R8 通过（N/A）/ R9 通过（N/A）/ R10 通过（N/A）/ R11 通过（本报告独立产出、mtime 18:26 > 派单 18:15:50）/ R11.1 通过（首屏三要素齐 + 时序成立）/ R12 通过（系统线 DS 前缀正确）。
**红线触碰：0 条；一票否决未触发。**

**约束逐条 C1–C8**：C1 符合 / C2 符合 / C3 符合（未新建指标模块）/ C4 符合 / C5 符合 / C6 符合 / C7 符合（缺值 `—`、空态显式、来源标记未动）/ C8 符合（未引入规范外依赖）。**约束违反：0 条。**

**数据抽查**：本单零数据写入/零改库 → N/A；替代覆盖：定时任务 8 项、数据集 27 项中文名逐项核对（J4b/J4c + 截图）、接口 `tasks=8 / freshness=27` 实测。
**指标抽查**：本单未新增/修改指标计算 → N/A；未动 `indicators/`，抽屉 K 线为既有接口呈现。
**口径校验抽查**：本单无落库数据重算 → N/A；口径/策略常量只读已实测（J3e + 源码）。

**产品视角评审**：是否符合产品定义：是（交互按顾问验收的 6 个 P0 与根因逐条对齐，未改产品范围）；业界最佳实现对照：【适配】Ant Design Pro 表格 + 全局右侧 Drawer + 统一 context 状态，避免多形态弹窗；易用性/可用性：达标（一步到抽屉、中文命名、参数说明、三路径可关、cursor/hover 提示、80 行导航无裁切）。

---

## 结论

**PASS（放行）** —— J1~J7 全过（三轮独立进程一致），反例 R1~R6 全拒，红线 0 触碰、约束 0 违反；无阻断级功能缺陷。

**随附观察（不阻断、不计 CAVEAT）**：
1. ECharts canvas 内部交互未实测，标「需人工目视」，待用户终验时目视确认。
2. 4 个运行时阈值仅前端本地暂存、未持久化（PM-1224 已接受过渡态）；跨端生效需另立单接配置 API。
3. 「复权口径」为静态文案、「数据源归属」未单列参数；口径/策略常量均只读，红线未触碰。
本复核**不代签 PM 结案**、不改台账/索引/流水、不代跑 DONE 收取；用户视觉确认（数据补齐后终验）属结案判据，不在本单范围。

---

## 附录：命令与输出（独立复跑原文摘录）

```
$ cd web && npm run build > ../data/dsqa255/build_qa.log 2>&1; echo "BUILD_EXIT=$?"
BUILD_EXIT=0
✓ 3574 modules transformed.
dist/assets/index-Cug1VLZn.js   2,289.30 kB │ gzip: 737.55 kB
✓ built in 21.82s

$ cd web && node evidence_290_interaction.mjs ../data/dsqa255 > ../data/dsqa255/interaction_qa.log 2>&1; echo "INTERACTION_EXIT=$?"
INTERACTION_EXIT=0
PASS J4a 菜单「验证」已改「回测验证」 :: 看板|...|回测验证|...
PASS J1a Top20 模型批次行点击→个股抽屉（5 页签） :: rows=20 tabs=5 1094ms
PASS J2a 涨停池行点击→个股抽屉（原无K线弹窗已废弃） :: rows=8 tabs=5 1050ms
PASS J2b 炸板池行点击→个股抽屉 :: rows=8
PASS J1b 天梯股票 chip 一步直达抽屉（无两级钻取）
PASS J2c 交易记录行点击→个股抽屉 :: rows=9 tabs=5 1059ms
PASS J2c2 交易记录「结算」链接→该笔结算右侧抽屉（不触发行个股抽屉） :: drawer=true
PASS J2d 信号台账行点击→个股抽屉 :: rows=9 tabs=5 1026ms
PASS J3a 参数名点击→说明弹窗
PASS J3b 说明弹窗含参数ID/当前值/可编辑性
PASS J3c 4 个运行时阈值可编辑 + 常量只读 :: inputs=4 readonlyTags=2
PASS J3d 运行时阈值本地可编辑（回读一致） :: value=5
PASS J3e 策略/口径常量保持只读（红线） :: readonly=6 inputs=0
PASS J4b 定时任务首列中文名（技术ID退副标题） :: 服务心跳systemd_unit_heartbeat...
PASS J4c 数据集首列中文名 + 原始ID副标题 :: 每日市值daily_market_cap...
PASS J5a 明细抽屉 ×/Esc/点遮罩 三路径可关 :: rows=8 esc=true x=true mask=true
PASS J5b 个股抽屉 Esc 可关且不遮挡后续点击
PASS J5c 抽屉关闭后可再次正常点击
PASS J6 今日信号点击 3 次采样均稳定打开抽屉 :: rows=8 times=796/805/787ms
PASS J7 console/pageerror = 0 :: errors=0
SUMMARY total=20 pass=20 fail=0

$ # 全新浏览器进程复跑两轮（独立上下文）
RUN2 EXIT=0 → SUMMARY total=20 pass=20 fail=0；J6 times=802/785/786ms；console=[]
RUN3 EXIT=0 → SUMMARY total=20 pass=20 fail=0；J6 times=801/790/792ms；console=[]

$ cd web && node evidence_verify_086r.mjs ../data/dsqa255 > ../data/dsqa255/nav_verify_qa.log 2>&1
NAV_EXIT=0
OK=80 BAD=0

$ curl -s http://127.0.0.1:8788/api/nav/modules | head -c 400
{"modules":[{"key":"dash","title":"看板",...},{"key":"watch","title":"选股",...},{"key":"live","title":"实盘",...},
 {"key":"bt","title":"回测验证",...},{"key":"data","title":"数据全景",...},{"key":"settings","title":"设置",...}]}
```

**QA 改动文件清单**：仅新增 `虚拟团队/流转/复核报告-DS-QA-255-...-测试质量.md`（本报告）与 `data/dsqa255/` 独立取证目录；未改代码、未改交付件、未改台账/索引/流水；未 commit/push（归 PM 结案人统一提交）。
