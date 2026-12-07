# 交付：DS-DEV-074 · UI 子页内容区分返工（16 子页塌缩缺陷修复）

> **产出会话**：开发（真独立执行会话，非 PM/守门人/测试自兼、非编排子代理）
> **派单**：`虚拟团队/流转/派单-DS-DEV-074-子页内容区分返工-开发.md`（索引 #588 · 台账 PM-1112 · 2026-12-07）
> **执行**：开发独立会话 · 2026-12-07
> **状态**：16 子页内容互异硬验收 PASS（去重 16/16、首60字相同对 0）；导航机制不回归；console 0 报错；build EXIT=0；待 PM 受理（R11 预取 DS-QA-234）

---

## ⚠️ 首屏 · 结论先行

1. **缺陷根因修复**：DS-DEV-072 落地了导航机制但 5 视图不消费 `activeSub`（实测消费=0），16 子页塌缩为 5 视图。本单在 5 视图组件内加 `state.activeSub` 分支渲染各子页专属内容——**导航机制（MODULES/SET_NAV/SUB_VIEW）不动**（§二 R5）。
2. **16 子页内容互异（R1 硬验收）**：Playwright 逐子页 innerText 实测——去重后唯一数 **16/16**、首60字相同对 **0**。
3. **返工中发现并修复路由缺陷**：TopBar `SUB_VIEW` 将 set 的 dp/tp/ui 误映射到 'data' 视图（072 遗留），致设置子页空渲染——修正为 'settings'（属视图路由接线，非导航机制改动）。
4. **数据诚实（R3）**：无数据子页显如实空态卡片并标注「§8 非目标：不新增数据层」，禁 mock；因子 IC/ICIR/相关性属研究结论指标（R-C1）明示不展示。
5. **导航不回归（R4）**：侧栏 6 模块、顶部动态子页、骨架屏、MODULES 数据驱动全保持；console 0 报错。

---

## 【交付】

- **任务对应**：DS-DEV-074 子页内容区分返工（系统线 P0，PM 派单；索引 #588；DS-DEV-072 对照验收缺陷返工）
- **线别**：系统线
- **改了什么**（全白名单 web/src/ 视图组件 activeSub 分支；导航机制未动）：
  - `web/src/components/DashboardView.tsx`：`const sub = state.activeSub` + mkt（现有大盘研判/指数/宽度/量能）/ ladder（趋势强度+涨跌停细节+连板天梯+晋级率断层+涨停池炸板池空态）/ sec（板块族空态+自选盯盘+今日信号）三分支
  - `web/src/components/WatchView.tsx`：state 解构 + top（现有选股/持仓成交）/ cmp（批次对比+因子，空态+R-C1 因子不展示注记）/ pos（持仓卡 poscards+当前持仓空态）/ attr（累计净值 vs 沪深300+归因空态）/ trade（交易记录表+漏斗告警空态）五分支
  - `web/src/components/BacktestView.tsx`：useApp + perf（现有 stats8+净值曲线+月度热力+子页 Tabs）/ siglib（命中率+信号台账空态）/ paper（Preflight+模拟账户+链路时延空态）三分支
  - `web/src/components/DataView.tsx`：useApp + ov（现有资产总览+同步/入库+ETL+定时任务+新鲜度）/ qc（质检对拍空态+新鲜度矩阵表）两分支
  - `web/src/components/SettingsView.tsx`：useApp + ui（密度滑块，073 成果保持）/ dp（数据质检 6 参数只读）/ tp（交易风控 6 参数只读）三分支
  - `web/src/components/layout/TopBar.tsx`：SUB_VIEW 修正 dp/tp/ui→'settings'（路由接线，非机制）
- **怎么验收**：§一 16 子页互异实测；§二 结构对照；§三 反例 R1~R4；§四 build
- **自查结果**：16/16 互异；导航不回归；console 0；build EXIT=0
- **数据口径声明**：本轮**未动任何数据口径/写库/后端**——纯视图分支渲染；各子页复用既有已 fetch 数据；无数据如实空态禁 mock
- **指标来源声明**：本轮**未动指标计算**；因子 IC/ICIR/相关性属研究结论指标（R-C1）明示不展示；涨跌色/字号 4 档/密度 token 全维持
- **未成交/未执行记录**：N/A（UI 层返工）
- **遗留/风险**：见 §六（1 项）

---

## 一、16 子页 innerText 互异实测（data/dsdev074/subpage_distinct.txt + subpage_texts.json）

```
看板/市场总览 · 看板/连板梯队 · 看板/板块与自选
选股/模型批次 · 选股/批次对比与因子
实盘/持仓 · 实盘/盈亏与风险 · 实盘/交易与监控
验证/回测绩效与参数 · 验证/信号库 · 验证/模拟盘
数据全景/总览与调度 · 数据全景/质检与新鲜度
设置/数据与质检 · 设置/交易与风控 · 设置/显示与交互

==== 互异性核验（R1）====
16 子页 · 去重后唯一数=16 · 首60字相同对=0 ✅ 全部互异
侧栏模块=6（6）✅
console errors=0 ✅
```

## 二、每子页结构对照原型（§一 清单逐项在位）

| 子页 | 关键结构（实测首60字/截图） |
|---|---|
| dash/mkt | 大盘研判+指数卡+市场宽度+量能（现有） |
| dash/ladder | 趋势强度/涨跌停细节/连板天梯/晋级率与断层/涨停池炸板池（截图 dash_ladder.png） |
| dash/sec | 板块族空态+自选盯盘+今日信号（截图 dash_sec.png） |
| watch/top | 选股表+持仓与成交（现有） |
| watch/cmp | 批次对比/新进跌出Top榜/因子表现（R-C1 因子不展示注记） |
| live/pos | 持仓卡 poscards（实测 sh.600004 等）+当前持仓空态 |
| live/attr | 累计净值 vs 沪深300（实测末值 -639.09）+归因空态 |
| live/trade | 交易记录表（实测 sh.600004 long…）+漏斗告警空态 |
| bt/perf | stats8+净值曲线+月度热力+子页 Tabs（现有） |
| bt/siglib | 命中率统计+信号台账空态（截图 bt_siglib.png） |
| bt/paper | Preflight+模拟账户+链路时延空态 |
| data/ov | 资产总览+同步/入库+ETL+定时任务+新鲜度（现有） |
| data/qc | 质检对拍空态+新鲜度矩阵表 |
| set/ui | 密度滑块（073 保持，截图 set_ui.png） |
| set/dp | 数据质检 6 参数只读 |
| set/tp | 交易风控 6 参数只读 |

## 三、反例门槛（实测）

| # | 反例输入 | 期望 | 实测 |
|---|---|---|---|
| R1 | 子页切换后内容仍相同（塌缩未修） | FAIL | 16 子页去重唯一数=16、首60字相同对=0 ✅ |
| R2 | 新增数据层/后端实现 | FAIL | git diff 全在 web/src/ 视图组件；server.py/api.ts 未动（072 遗留未提交项除外）✅ |
| R3 | mock 填充无数据子页 | FAIL | 无数据子页显「§8 非目标：不新增数据层——如实空态，禁 mock」；因子属 R-C1 明示不展示 ✅ |
| R4 | 导航机制回归（写死清单/丢骨架屏） | FAIL | MODULES 仍后端返回、侧栏 6 模块、顶部动态子页、骨架屏、console 0 全保持 ✅ |

## 四、build

`npm run build` EXIT=0（多次：各视图分支 + TopBar 路由修正后）

## 五、取证

`data/dsdev074/`：subpage_distinct.txt 3225B / subpage_texts.json 3485B / dash_ladder.png / dash_sec.png / bt_siglib.png / set_ui.png（全非零）

## 六、遗留/风险（1 项，不阻断）

1. **部分子页内容以「如实空态 + 结构占位」呈现**：板块热力 treemap、涨停池/炸板池个股清单、当前持仓浮盈、收益归因拆解、信号台账、Preflight、质检对拍明细等——其数据接口属 §8 非目标（不新增数据层/后端），本轮按派单「无数据子页如实空态」处理，结构分区在位、文案标注数据源归属。若 PM 认为某子页须接现有已入库端点（如 limit_pool/moneyflow_sector 已有表），可另立单补数据接线（属数据消费接线，非本返单塌缩缺陷范围）。

---

*开发 · 2026-12-07 · DEV-070 · DS-DEV-074 交付（16 子页内容区分返工）· 待 PM 受理（R11 预取 DS-QA-234）*
