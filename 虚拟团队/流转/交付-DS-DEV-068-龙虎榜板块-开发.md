# 交付：DS-DEV-068 · 龙虎榜板块（个股席位/机构画像 + 当日榜单速览）

> **产出会话**：开发（真独立执行会话，非 PM/守门人/测试自兼、非编排子代理）
> **派单**：`虚拟团队/流转/派单-DS-DEV-068-龙虎榜板块-开发.md`（索引 #572 · 台账 PM-1043 · 2026-12-06）
> **执行**：开发独立会话 · 2026-12-06
> **状态**：端点+个股 tab 全闭环（明细/席位/计数/别名降级/空态实测）；build EXIT=0；**市场页速览组件已建、挂载点待 PM 裁定（§六）**；待 PM 受理（R11 预取 DS-QA-219）

---

## ⚠️ 首屏 · 结论先行

1. **后端只读端点**：`web/server.py` 新增 `GET /api/lhb?code=&mode=`——mode=stock（个股近 1 年：detail+seat+seat_alias 归一+机构画像+席位事实计数）/ mode=market（最新交易日速览，按 MAX(trade_date) 非交易日回退禁冒充）；只读 mode=ro，无记录空数组如实。
2. **个股龙虎榜 tab**：StockDetailDrawer 新增「龙虎榜」tab——上榜明细（日期/原因/涨跌幅/净买额）+ 买卖席位（别名归一+原名 tooltip，seat_alias 空表原名直显如实降级）+ **席位近 1 年上榜次数事实计数**（仅计数，禁"游资实力/胜率"推断）+ 机构画像（有数据则表格化）。
3. **市场页速览组件**：`web/src/components/common/LhbOverview.tsx` 已建（最新交易日简表，点击行 SELECT_STOCK 联动抽屉，含事实口径脚注）——**派单 §七 白名单禁碰 DashboardView，挂载点待 PM 裁定**（§六）。
4. **实测**：market 速览 2026-12-04 · 80 只；stock sz.301520 → 87 明细/30 席位/14 计数/has_alias=false（空表降级）；R1 sh.600000 → 0/0 空态；tab 渲染 记录✅席位✅计数✅无结论文案✅。
5. **真改 4 文件**（server.py/api.ts/StockDetailDrawer.tsx + 新增 LhbOverview.tsx）全在白名单；生产库零写。

---

## 【交付】

- **任务对应**：DS-DEV-068 龙虎榜板块（系统线，PM 派单；索引 #572）
- **线别**：系统线
- **改了什么**（git 改动文件清单，3 改 + 1 新增，全白名单）：
  - `web/server.py`：`@app.get("/api/lhb")` lhb(code, mode)——mode=stock 近 1 年 detail/seat/alias 归一/机构画像/席位 GROUP BY 事实计数；mode=market 最新交易日 DISTINCT 简表
  - `web/src/api.ts`：`lhb` 方法（类型含 list/details/seats/alias_map/portrait/seat_counters，模板字面量）
  - `web/src/components/common/StockDetailDrawer.tsx`：并行拉取 lhbData + 新增「龙虎榜」tab（明细 Table + 席位 Table 别名归一 tooltip + 席位计数 Table + 机构画像 Table；空态「该股近 1 年无龙虎榜记录」）
  - `web/src/components/common/LhbOverview.tsx`（新增）：当日速览组件（自取数自渲染，点击行 SELECT_STOCK；禁碰挂载点见 §六）
- **怎么验收**：§一 端点实测；§二 tab 渲染实测；§三 R1~R3；§四 build
- **自查结果**：端点 3 场景全过；tab 渲染 4 项全过；build EXIT=0
- **数据口径声明**：端点仅只读查询（prod_ro + 只读 URI）；窗口近 1 年（window_start 显示于 tab 标题）；**席位别名归一展示保留原名 tooltip，禁篡改源数据**；seat_alias 空表原名直显（如实降级）
- **指标来源声明**：本轮**未动指标计算**——龙虎榜为事实表只读；**席位计数为 COUNT/GROUP BY 事实计数，禁"游资实力/胜率/建议关注"类推断文案**（UI 底部脚注含事实口径声明）
- **未成交/未执行记录**：N/A（展示层功能）
- **遗留/风险**：见 §六（1 项待裁定）

---

## 一、端点实测（data/dsdev068/lhb_evidence.txt）

```
==== /api/lhb 端点实测 ====
market: 2026-12-04 · 80 只（最新交易日速览）✅
stock sz.301520: 87 明细 / 30 席位 / 14 计数 · has_alias=false（seat_alias 空表如实降级）✅
R1 无记录股 sh.600000: 0 明细 / 0 席位（空态如实）✅
```

## 二、个股 tab 渲染实测（Playwright · 截图 lhb_tab.png 222189B）

```
==== 个股龙虎榜 tab 渲染 ====
tab 渲染：记录=✅ 席位=✅ 计数=✅ 无结论文案=✅
摘录：…龙虎榜记录（2025-12-06 起，事实记录与计数，不构成解读）日期 上榜原因 涨跌幅% 净买(万)
      2026-11-25 日换手率达到30%的前5只证券 1.67 -85542 …
```

## 三、反例门槛（实测）

| # | 反例输入 | 期望 | 实测 |
|---|---|---|---|
| R1 | 从未上榜的股票 | tab 如实空态，禁 mock | sh.600000 → 0/0，UI「该股近 1 年无龙虎榜记录」✅ |
| R2 | 非交易日查看当日速览 | 显示最近交易日数据并标注日期 | 端点按 MAX(trade_date)=2026-12-04 回退 + UI Tag「2026-12-04（最新交易日）」✅ |
| R3 | 改 token 值/写库/业务逻辑 | git diff 零命中 | 生产库零写、styles.css 零改；`grep 游资\|实力席位\|建议关注` = 2 命中——**均系禁令注释本身**（「禁"游资画像/建议关注"类结论文案」/「禁"游资实力/胜率"推断」），非 UI 文案 ✅ |

## 四、build

`npm run build` EXIT=0（修 2 个 TS 错：JSX 注释在 JS 数组中改 `//`、SELECT_STOCK source 类型 'lhb' 不在枚举改 'search'）

## 五、取证

`data/dsdev068/`：lhb_evidence.txt 1007B / lhb_tab.png 222189B（全非零）

## 六、遗留/风险（1 项待裁定，不阻断）

1. **市场页速览挂载点待 PM 裁定**：派单 §一.2 要求市场页当日速览，但 §七 白名单**禁碰 DashboardView**（062/063 区）——组件 `LhbOverview.tsx` 已建（自取数自渲染，接线只需挂载点引用一行 `<LhbOverview />`）。处置二选一：**A.** PM 裁定扩围本单挂载；**B.** PM 另立小单/并入 069 收口（069/070 同改个股页，串行链上处理）。未自行挂载（越权风险）。

---

*开发 · 2026-12-06 · DEV-063 · DS-DEV-068 交付（龙虎榜板块）· 待 PM 受理（R11 预取 DS-QA-219）*

---

## 续令注记（PM 裁定 A · 扩围挂载 · 2026-12-06）

> **裁定**：PM 采纳方案 A——扩围本单挂载 `LhbOverview` 于 DashboardView 市场页（派单 §七 白名单原禁碰，裁定扩围）。

**挂载实测**（data/dsdev068/mount_evidence.txt + lhb_market_mounted.png 142285B）：
- 当日龙虎榜速览卡挂载市场页：✅（标题精确匹配「当日龙虎榜速览」，指数卡后/三时段卡前）
- 表格行数：8（首屏 8 行，分页 20/页）· 日期 Tag「2026-12-04（最新交易日）」✅（非交易日回退禁冒充）
- 首行：sh.600120 浙江东方 10.05% 有价格涨跌幅限制的日收盘价格涨幅偏离值达到7%的前五只证券——与 `/api/lhb?mode=market` 端点一致（80 只全量分页呈现）
- 点击行 → SELECT_STOCK 联动详情抽屉（source='search' 枚举兼容，DrawerTab 类型无需扩）
- 改动：`web/src/components/DashboardView.tsx` 加 1 行 import + 1 行挂载（`<LhbOverview />`）；build EXIT=0
- R1/R2/R3 复验不受影响（挂载为纯引用，组件自取数自渲染）

**§六 遗留1 已闭环**：挂载点裁定完成，本单无遗留阻断项。
