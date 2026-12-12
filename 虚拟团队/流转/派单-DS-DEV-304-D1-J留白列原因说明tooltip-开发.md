# 派单：DS-DEV-304 · D1-J 留白列原因说明 tooltip

> **单号**：DS-DEV-304（双编号：D1-J / item-36，见台账 PM-1337）　**索引**：#628　**立单回合**：PM-1338
> **派发角色**：PM　**承接角色**：开发　**优先级**：P1　**立单时间**：2026-12-13
> **任务性质**：纯前端增量（只加说明，不接线、不改后端、不造数）｜**R11 适用**，预取 **DS-QA-281**｜**结案预取**：PM-1342
> **上游来源**：方案 `虚拟团队/流转/方案-UI数据完备与同花顺交互对标-重做-2026-12-10.md` §8 前言（L414，C 类定义）、§8.7（L474）、§8.9 D1-J（L501）
> **本件替代件**：原 `派单-D1-J-证据闸门硬校验-开发.md`（PM-1335）首行误写「# 交付」、无派单正文、文件名串了 #626 的单，已改名并由本件整体重写（PM-1338）。

---

## §零 前置状态核实确认（PM 实查，非口述）

- [x] 白名单检查：DS-DEV-304 非白名单；`pre_dispatch_check.sh` EXIT 0（三源一致性由 PM 自判：无交付件/复核报告＝未开工，台账 PM-1335/1337 仅记录立派与编号）
- [x] 主仓 HEAD：`5e0b5f9`；`web/src` 工作区干净；现网 8788 跑 `index-BiguVwIt.js`（12-12 19:12 构建，不旧于 src）
- [x] **方案原件已落主仓**：`虚拟团队/流转/方案-UI数据完备与同花顺交互对标-重做-2026-12-10.md`（45,023 字节，MD5 `275180036584dee7fe37a89424701753`，与用户点名的 Orca 附件逐字节一致）。D1-J 原文：「C 类留白列补"原因说明"tooltip（用户不必猜横线含义）」
- [x] **方案 §8 清单是 12-11 口径，PM 12-13 实查更正两处**（照抄会把不实原因写进界面）：
  - 「当日跌停为空（真值）」**不实**：`/api/market/breadth` 探测的是 `stock_limit_down` 表，库内**没有这张表**（只有 `stock_limit_up`）→ `limit_down` 恒为 null，响应 `errors` 报 `missing_table`；同库 `market_snapshot.limit_down` 另有值（12-10 收盘 9）。真实成因＝数据源未接入，不是「当日无跌停」
  - 「因子表现 IC/ICIR/IC>0 占比」方案归 A 类（待接线），但 #622 DS-DEV-298 落地时按 UI 设计基线 §3.2 禁输出清单定为显「—」（复核报告 DS-QA-164「R-C1」）→ 现为**约束留白**
- [x] **逐处成因实查**（代码行号为 HEAD 现值；库表为只读 `mode=ro` + `query_only`）：
  - 情绪雷达「评分」：`market_judgement` 列为 `trade_date/stage/basis/risk/position_advice/allow_action/forbid_action/created_at/source`，**无评分字段**；架构裁定 DS-AR-070「附带项：dash:mkt 雷达图——唯一结论：原型示意残留，实现中剔除（不放开）」
  - 跌停 / 最高连板 / 昨日涨停表现：均为 `breadth?.x ?? DSH`（数据驱动），后端 `server.py` L1584-1612：`probe_derived("stock_limit_down")` 报 `missing_table`；`max_board`/`prev_limit_perf` 固定返回 null 并列入 `pending`（DS-DEV-032 起）
  - 催化 / 主因：`selection_results` 列为 `id/ts/batch/code/rank/score/factor_contributions/factor_library_status/source`，无催化、主因字段
  - 告警规则：库内无任何 alert / alarm / rule / warn 表；卡片 extra 现有文案「规则引擎未接入 · 如实空态」
  - 收益归因：卡片 Note 现有说明「live 库只有成交/资金流水与 1 期权益快照，没有逐笔已实现盈亏与持有期分桶」
- [x] **现网显示亲验**（Playwright，8788）：情绪雷达 extra「评分 — · 雷达图按架构裁定不接」；因子表现三列、因子相关性三行、收益归因三行、告警规则整表均显「—」且单元格本身无任何 hover 说明
- [x] **tooltip 先例**：antd `Tooltip`（`TradingChart.tsx:260`、`SettingsView.tsx:97`）；原生 `title` 属性（`StockDetailDrawer.tsx:162/284`、`DataView.tsx:160/371/437`、`WatchView.tsx:496`、`DashboardView.tsx:189/215/332`）
- [x] 冲突判定：与 DS-DEV-305 共用 `WatchView.tsx`（不同区块）与 `common/` 目录 → 见 §八；与 DS-DEV-306 无文件交集

> **派单人确认**：三源一致，逐处成因有出处，同意派单。**PM · 2026-12-13 · PM-1338**

---

## §一 任务目标

给界面上「本就应该留白」的「—」补上**原因说明**，让用户不必猜横线含义。只加说明，不接线、不改数、不改后端。

**范围裁定（PM）**：本单只覆盖「原因为裁定 / 约束 / 无数据源 / 未建设 / 后端未计算」的留白。**数据已在库、只差接线的留白不在本单**（见 §一末「不在本单」清单），那些要接线而不是加说明。

### 原因对照表（本单唯一口径；「界面说明文字」逐字照用，不得改写）

| # | 位置（HEAD 行号） | 留白 | 界面说明文字（逐字） | 原因码（`data-blank-reason`） | 驱动 |
|---|---|---|---|---|---|
| 1 | `DashboardView.tsx` L253（卡 extra）、L258、L296 | 情绪雷达 / 趋势强度卡「评分」 | 评分：雷达图与多维评分无数据资产支撑，经架构裁定 DS-AR-070 剔除，不放开。 | `ruling:DS-AR-070` | 固定 |
| 2 | `DashboardView.tsx` L304 | 跌停 | 跌停：跌停家数数据源未接入（接口报 missing_table），非 0。 | `source_missing:limit_down` | 接口 `errors` |
| 3 | `DashboardView.tsx` L305、L349 | 最高连板 / 最高板 | 最高连板：后端接口暂未计算（列入 pending），非 0。 | `backend_pending:max_board` | 接口 `pending` |
| 4 | `DashboardView.tsx` L311 | 昨日涨停表现 | 昨日涨停表现：后端接口暂未计算（列入 pending），非 0。 | `backend_pending:prev_limit_perf` | 接口 `pending` |
| 5 | `WatchView.tsx` L268、L284 | 批次变动「催化」「主因」 | 催化：无数据源（选股结果表无催化字段）。／主因：无数据源（选股结果表无主因字段）。 | `no_source:catalyst`／`no_source:main_reason` | 固定 |
| 6 | `WatchView.tsx` L308-310、L618-619 | 因子表现「IC均值」「ICIR」「IC>0 占比」；因子明细抽屉「IC均值」「ICIR」 | IC 均值：研究结论数值，按 UI 设计基线 §3.2 禁输出清单不上前台。（ICIR、IC>0 占比同此句式，仅换指标名） | `constraint:baseline-3.2` | 固定 |
| 7 | `WatchView.tsx` L324-325 | 因子相关性 / 冗余 3 行 | 因子相关性矩阵：研究结论指标，按 UI 设计基线 §3.2 禁输出清单不上前台。 | `constraint:baseline-3.2` | 固定 |
| 8 | `WatchView.tsx` L460-461 | 收益归因 3 行 | 收益归因：实盘库无逐笔已实现盈亏与持有期分桶数据。 | `no_source:realized_pnl` | 固定 |
| 9 | `WatchView.tsx` L528-533 | 告警规则 6 列（整表空态，说明挂列头） | 告警规则：规则引擎未接入、规则表未设计，本表暂无数据可展示。 | `not_built:alert_rules` | 固定 |

**不在本单（保持原样，diff 必须为零）**：
- 待接线（数据可得）：板块 5 日动量表（#621 结案但主仓未落地，待补件）、板块资金流 TOP（库内 `moneyflow_sector` 已有 4,234 行，页面「库内无表」文案失实，另单）、看板自选盯盘 量比/换手/5日、模型批次 标签/涨跌幅/20日K线/1日/3日/20日（D1-E）、回测页 费后占比/执行列、数据页新鲜度表 覆盖·近7日运行·主源、pheat（#630）
- 待采集 / 待计算（B 类）：封单/炸板次数/首次封板、尾盘状态/隔日溢价（D1-G）、晋级率（D1-H）、概念热度榜（D1-I）、指数换手率/主力资金、调度/下次、环节/时延/说明

---

## §二 影响面声明（05 §十.1）

**目标文件（至多 4 个，另加交付件/取证）：**

| # | 文件 | 性质 | 允许改动 |
|---|---|---|---|
| 1 | `web/src/components/DashboardView.tsx` | 修改 | 仅原因对照表 #1~#4 所列行（情绪雷达卡 extra 与评分位、趋势强度卡评分位、涨跌停细节卡、连板天梯「最高板」） |
| 2 | `web/src/components/WatchView.tsx` | 修改 | 仅原因对照表 #5~#9 所列行（批次变动两表、因子表现三列、因子相关性三行、收益归因三行、告警规则表、因子明细抽屉两行） |
| 3 | `web/src/components/common/Proto.tsx` | 修改（可选） | 仅向后兼容新增：如 `SgGrid` item 的可选 `reason` 字段。**既有导出的签名不变；不传 `reason` 时渲染结果与现在完全一致** |
| 4 | `web/src/components/common/BlankReason.tsx` | 新增（可选） | 一个留白说明小组件（如需要） |

**禁止触碰清单：**
- `web/server.py`、`web/src/api.ts`、`src/`、`scripts/`、`data/`、`orchestrator/`——不改后端、不加端点、不写库
- 两个视图文件中对照表以外的全部区块（含 §一「不在本单」清单的每一处留白）
- `common/LazyChart.tsx`、`common/StockDetailDrawer.tsx`、`layout/*`、其余视图、`styles.css`
- `package.json` / lock（不新增依赖）
- 既有文案一字不改（卡片 extra、Note、emptyText 维持现状）

**与 E 项对应**：E1→四文件边界；E2/E3/E7→对照表 9 组；E4→#2~#4；E5/E6→全站；E9→「不在本单」清单。

---

## §三 验收门槛

### §三-A 正向门槛（开发自检 + QA 复核 + PM 亲跑均须对照）

- [ ] **E1 影响面**：`git diff --stat` 仅命中 §二 四文件中实际改动的那些；`server.py` / `api.ts` / `package.json` / lock 零 diff
- [ ] **E2 覆盖**：对照表 9 组逐处可触发说明（hover 或键盘 focus 留白处）；取证含**逐处断言输出**（列出每处触发后的说明文本），不是只有截图
- [ ] **E3 文字逐字一致**：每处说明文本与对照表「界面说明文字」列**逐字一致**；不出现对照表以外的任何推断
- [ ] **E4 接口驱动**：#2~#4 仅在值为空且接口给出成因（`breadth.errors` / `breadth.pending`）时出现；接口返回数值时该处正常显数、无说明（验证方式：仅测试环境的浏览器端改写响应，不入代码、不入库）
- [ ] **E5 有值处零影响**：抽查 ≥ 20 个有值单元格，接入前后文本一致
- [ ] **E6 像素不破**：**不新增任何可见元素**，不改变既有尺寸与间距；16 子页的可见卡片数、表格数、图表实例数与本单前一致（取证：前后对照输出）；二级菜单行为不变
- [ ] **E7 可断言**：每处留白元素带 `data-blank-reason`，取值与对照表「原因码」列一致
- [ ] **E8 构建**：`npm run build` EXIT=0；console errors=0
- [ ] **E9 不越界**：对照表以外留白零改动（§一「不在本单」清单处 diff 为零）

### §三-B 反例门槛

| # | 反例输入 | 期望行为 |
|---|---|---|
| R1 | 含糊话（「暂无数据」「待补充」「—」），或与对照表不一致的改写 | 拒：文字逐字一致 |
| R2 | 把跌停写成「当日无跌停」，或任何「真值 / 确实为 0」类断言 | 拒：真实成因是数据源未接入 |
| R3 | 借机接线、改后端、造数、填 0 | 拒：只加说明 |
| R4 | 说明文字里带出研究结论数值（如把 IC 值放进说明） | 拒：违设计基线 §3.2 |
| R5 | 对「不在本单」清单的留白动手（加说明或接线） | 拒：那些要接线或采集，不是加说明 |
| R6 | 新增可见图标、改布局、改既有文案 | 拒：像素对齐不破 |
| R7 | 改 `SgGrid` / `DSH` 等既有导出的行为，导致不传 `reason` 的地方渲染变化 | 拒：向后兼容 |

---

## §四 结论分档

PASS / PASS_WITH_CAVEAT（如个别位置受容器 `overflow` / `pointer-events` 限制无法 hover，如实登记是哪一处）/ FAIL。任一反例被触发即 FAIL。

---

## §五 执行约束

1. 只读：不改后端、不加端点、不写库；`server.py` 零 diff
2. **禁造数**：说明里不出现任何数值化的研究结论；缺失一律「—」不填 0
3. 不新增可见元素；涨红跌绿、等宽数字字体、密度变量、字号 4 档等既有口径不破
4. 不 commit / push、不 `git add .` / `-A`（仅 PM 逐文件提交）
5. **交付硬交接（05 §一）**：若在非 PM 主仓工作区产出，patch + 交付件（+ QA 报告）须同批导出到 PM 主仓 `虚拟团队/流转/`；每文件附路径 / mtime / size / MD5；patch 附 `git diff --stat` 与基线 branch / commit。**未导出 = 未交付**

---

## §六 交付物与取证

- 交付件：`虚拟团队/流转/交付-DS-DEV-304-D1-J留白列原因说明tooltip-开发.md`
  - 首行 `# 交付：DS-DEV-304`
  - 开头附**影响面声明回执**（实际改动的文件/符号，与 §二逐项对照）
  - 三必答齐全
- 取证：`data/dsdev304/`，逐文件 `wc -c` 非零，须含：
  - E2 的逐处断言输出（9 组，每组的说明文本）；E3 的逐字比对结果
  - E4 的接口驱动断言输出；E5 的有值格前后对照；E6 的 16 子页前后对照
  - E7 的 `data-blank-reason` 清单输出；E9 的「不在本单」处零 diff 输出
  - `npm run build` 日志；`git diff --stat`
- 台账取号：DEV 段下一可用号（落盘前 grep 自证，勿沿用 PM 预取）

---

## §七 零越权边界

- 白名单：`web/src/components/DashboardView.tsx`（仅对照表 #1~#4 行）、`web/src/components/WatchView.tsx`（仅 #5~#9 行）、`web/src/components/common/Proto.tsx`（仅向后兼容新增）、`web/src/components/common/BlankReason.tsx`（可选新建）、`data/dsdev304/`、本单交付件
- 禁碰：§二「禁止触碰清单」全部；不写复核报告（R11 归测试/质量）；不判 gate；不碰策略线

---

## §八 后续流程

交付 → PM 受理 + **亲跑**粗评（PM 自己逐处 hover 取证）→ R11 独立复核 DS-QA-281 → 结案评审 → 结案 → PM 逐文件 add + commit + push gitea。

**并行说明**：
- **DS-DEV-305（通用 DataTable）**：共用 `WatchView.tsx`（305 动 top 区模型批次表；本单动因子 / 批次变动 / 收益归因 / 告警规则，区块不重叠）与 `common/` 目录。**同一工作区须串行**；分工作区并行时，后交付方须在先交付方之上重跑 `npm run build` 并在交付件注明
- **DS-DEV-306（pheat）**：无文件交集，可并行

---

## §九 依据

- 方案原件 `虚拟团队/流转/方案-UI数据完备与同花顺交互对标-重做-2026-12-10.md` §8 前言 L414、§8.7 L474、§8.9 L501
- 成因出处：`流转/裁定-DS-AR-070-UI基线七条冲突-架构.md`（附带项：雷达图）；`流转/复核报告-DS-QA-164-…-测试质量.md`（R-C1 · §3.2 禁输出清单）；`流转/派单-DS-DEV-032-…`（`max_board` / `prev_limit_perf` 置 null 列入 pending）；索引 #622
- 现网与库表实查：`流转/取证-PM-1338-现网留白实查-PM.md`
- **依据强度如实区分**：情绪雷达评分、告警规则为方案 §8.7 明列；跌停方案明列但**成因已更正**；因子研究结论列、催化/主因、收益归因、最高连板、昨日涨停表现为 **PM 实查补充**（同属裁定 / 约束 / 无源 / 后端未计算，方案未列或归错类）
- **已知口径张力（不在本单裁决）**：方案 §4 建议放开因子明细展示，与设计基线 §3.2 禁输出清单相反，尚未经架构裁定统一；本单按**现行有效**的基线执行，若日后放开，另单接线并移除对应说明

---

## §十 Git 结案提交锁定

**① 归属线**：☑ 协调线（结案人=PM）
**② 预取编号**：结案 PM-1342
**③ 结案判据**：
- [ ] §三-A E1~E9 全过
- [ ] §三-B R1~R7 全拒
- [ ] R11 DS-QA-281 PASS / 以上
- [ ] PM 亲跑证据在案（逐处 hover 取证）；CAVEAT 如实登记，不写纯 PASS

**④ 交付物文件边界（结案时只 add 这些）**：

| # | 文件/路径 | 性质 |
|---|---|---|
| 1 | web/src/components/DashboardView.tsx | 修改 |
| 2 | web/src/components/WatchView.tsx | 修改 |
| 3 | web/src/components/common/Proto.tsx | 修改（若改） |
| 4 | web/src/components/common/BlankReason.tsx | 新增（若建） |
| 5 | 虚拟团队/流转/交付-DS-DEV-304-*.md | 新增 |

---

*PM 派单 · 2026-12-13 · PM-1338 · DS-DEV-304 · #628（D1-J 留白列原因说明 tooltip，item-36）*
