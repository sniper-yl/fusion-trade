# 交付：DS-DEV-310 · 板块资金流 TOP 接线与失实文案更正

> **产出会话**：开发（PM 主仓 `/home/super/workbuddy/fusion-trade`，非 worktree）
> **派单**：`虚拟团队/流转/派单-DS-DEV-310-板块资金流TOP接线与失实文案更正-开发.md`（索引 #634 · 立单 PM-1339 · 2026-12-13）
> **执行**：开发 · 2026-12-13 · 台账回合 **DEV-079**
> **结论**：**PASS_WITH_CAVEAT** — 卡内 6 行接 `/api/v2/sectorflow?limit=6` 真实行业榜，逐行与接口 `industry/ni_yi` 一致、与同页「板块资金流」视图同行业数字一致；失实句「库内无表」清零，Note 改由接口 `source`/`vs` 字段生成；涨红跌绿实测（负值路径以测试期注入验证）；空态如实。

---

## 一、影响面声明回执（05 §十.1，与派单 §二逐项对照）

| # | 派单 §二 允许文件 | 实际改动 | 与声明一致 |
|---|---|---|---|
| 1 | `web/src/components/DashboardView.tsx` | **本单 3 个 hunk**：①`sectorFlowTop` state（2 行）；②mount effect 内一行取数 `api.sectorFlow(6)`；③「板块资金流 TOP」卡整块（-12/+21） | ✅ |

**禁止触碰清单零 diff 实测**（`data/dsdev310/diff_stat.txt` / `own_hunks.txt`）：
- 本单**未改** `web/server.py`、`web/src/api.ts`（diff 中 server.py +67 / api.ts +28 属 **DS-DEV-308**，api.ts 另 +22 属 **DS-DEV-306**，均已在 DEV-077/DEV-075 交付待受理）
- 同页「板块资金流」视图（`SectorFlowSection` / `views/sec-three.tsx`）**零改动**（仅新增 prop 属 309 单，本单未再动）
- 其余区块、`common/*`、`layout/*`、`styles.css`、`package.json`/lock 未触碰
- `DashboardView.tsx` 其余 hunk 属在途 DS-DEV-304（评分/广度说明）、307（板块 5 日动量）、309（页签定位）

## 二、实现要点

1. **同源**：`api.sectorFlow(6)`（`/api/v2/sectorflow?limit=6`），与同页底部「板块资金流」视图同一端点同一 `limit` 语义，保证两处数字一致。
2. **取值按后端实际字段**：`ni_yi`（亿，优先）/ `net_inflow_yi`（api.ts 声明的旧字段名，兜底），未按 `api.ts` 类型声明写死；**未改 api.ts**。
3. **显示**：行业名 + 净流入（`+X.XX`，两位小数，`fontVariantNumeric: tabular-nums`），颜色走 `chgColor(net_inflow)`（正红负绿，全站口径）。
4. **口径标注**：卡 extra `asof {接口 asof} · 主力净流入 · 亿`；Note `按申万一级行业聚合个股主力净流入 · {source} · {vs}`（`source`/`vs` 取接口字段，`verification_status` 兜底）。
5. **空态**：`items` 为空 → Note「板块资金流接口无数据——如实空态（禁 mock）；不填 0」，不抛错。

## 三、验收证据（`data/dsdev310/`，全非零）

### E1 影响面
`diff_stat.txt` / `own_hunks.txt`：本单仅 `DashboardView.tsx` 3 个 hunk（state / 取数一行 / 该卡）；server.py、api.ts 无本单 hunk。

### E2 数值一致（脚本逐行断言）
```
卡 extra=「asof 2026-12-11 · 主力净流入 · 亿」· 接口 asof=2026-12-11 · 一致=true
逐行一致=6/6
行明细=[["公用事业","+16.27",rgb(229,72,77),tabular-nums],["电力设备","+9.21"],["基础化工","+7.69"],
        ["纺织服饰","+7.55"],["建筑材料","+4.82"],["商贸零售","+4.45"]]
同页板块资金流视图 Tags=["公用事业: 16.27亿(0↑/0↓)","电力设备: 9.21亿(0↑/0↓)",…]
与同页视图同行业数字一致=6/6
```

### E3 文案更正
```
页面「库内无表」命中=false · 源码命中=false
Note=「按申万一级行业聚合个股主力净流入 · stock_l4·非逐笔 · 未验证 · 仅供研究参考」
Note 含接口 source=true · 含接口 vs=true · extra 含 asof=true
```

### E4 涨跌色
```
6 行（全为正）色=rgb(229,72,77)（= --color-red #e5484d）· 全为正=true
测试期路由注入一条 ni_yi=-12.35 → 色=rgb(24,160,88)（= --color-green #18a058）· 值「-12.35」· tabular-nums
```

### E5 空态
```
接口 items=[] → 空态 Note 在位=true · 渲染行数=0 · 未捕获错误=0
```

### E6 不回归
```
同页 cards/tables/canvas=11/7/2（与 DS-DEV-309 交付时基线一致）
console errors：正常=0 · 注入负值=0 · 空态=0
npm run build EXIT=0（✓ built in 21.71s，build.log）
```

## 四、反例自查（R1~R5）

| # | 反例 | 自查 |
|---|---|---|
| R1 新开端点/改后端 | 复用既有 `/api/v2/sectorflow`；server.py 本单零 hunk | ✅ |
| R2 改接 `moneyflow_sector` | 未接该表（另单） | ✅ |
| R3 无数据填 0/估算 | 空态 Note，行数 0，不填 0 | ✅ |
| R4 改同页「板块资金流」视图 | `SectorFlowSection` 零改动；数字仍一致 6/6 | ✅ |
| R5 保留「库内无表」或未核实说法 | 页面/源码均 0 命中；Note 由接口字段生成 | ✅ |

## 五、三必答

- **数据口径声明**：与同页「板块资金流」视图**同源同端点同 limit**（`/api/v2/sectorflow?limit=6`），两处同行业数字一致（6/6 实测）；`ni_yi` 为接口原值，仅做两位小数显示；缺失一律「—」，未填 0；未写库、未新增请求以外的数据加工。
- **指标来源声明**：全部来自 `stock_l4_fund_flow_eastmoney` 按申万一级行业聚合（接口 `source="stock_l4·非逐笔"`，`vs="未验证 · 仅供研究参考"`）；未接 `indicators/`，未引入第三套复权口径。
- **未成交/未执行记录**：纯只读展示，不涉信号/回测执行，无未成交记录（N/A）。

## 六、CAVEAT（如实登记）

1. **当前 top6 全为净流入（无负值样本）**：涨红路径 6 行实测通过；负值→绿色路径以**测试期路由注入**一条 `ni_yi=-12.35` 验证（`rgb(24,160,88)`），未改代码、未造数入库。QA 可在真实出现负值行业时复验。
2. **`api.ts` 类型与后端字段名不一致（`net_inflow_yi`/`n_stocks` vs `ni_yi`/`ns`）**：按派单 §零「本单不改 api.ts」，取值用 `ni_yi ?? net_inflow_yi` 兜底；类型修正建议另立单（同页三视图也受影响）。
3. **卡内两处 Note 并存**：数据正常时只显示来源 Note；空态时上方另有空态 Note——均为如实标注，未新增装饰元素。

## 七、交付物与取证清单

- 代码：`web/src/components/DashboardView.tsx`（3 hunk）
- 取证 `data/dsdev310/`：`assert_310.txt`、`own_hunks.txt`、`diff_stat.txt`、`build.log`、`sectorflow_top.png`
- 脚本：`web/evidence_ui_310.mjs`
- 台账：回合 **DEV-079**
- R11 预取：DS-QA-285；结案预取：PM-1346

*开发 · 2026-12-13 · DEV-079 · DS-DEV-310 交付（PASS_WITH_CAVEAT · 3 条 CAVEAT 已登记）*
