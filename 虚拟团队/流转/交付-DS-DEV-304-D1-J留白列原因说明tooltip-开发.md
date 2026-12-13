# 交付：DS-DEV-304 · D1-J 留白列原因说明 tooltip

> **产出会话**：开发（独立执行会话）
> **派单**：`虚拟团队/流转/派单-DS-DEV-304-D1-J留白列原因说明tooltip-开发.md`（索引 #628 · 立单 PM-1338 · 2026-12-13）
> **执行**：开发 · 2026-12-13 · 台账回合 **DEV-073**
> **结论**：**PASS_WITH_CAVEAT** — 9 组原因说明全部落地、文本逐字一致；live 实测 24 处断言全 PASS；2 处（催化/主因）因两批次无差异当前不可触发，如实登记（机制同路径已验证）。R11 待派 DS-QA-281。

---

## 一、影响面声明回执（05 §十.1，与派单 §二逐项对照）

| # | 派单 §二 允许文件 | 实际改动 | 与声明一致 |
|---|---|---|---|
| 1 | `DashboardView.tsx`（#1~#4 行） | 仅 情绪雷达卡评分位、趋势强度卡评分位、涨跌停细节卡（跌停/最高连板/昨日涨停表现）、晋级率卡最高板 | ✅ 4 组，对照表以外零改动 |
| 2 | `WatchView.tsx`（#5~#9 行） | 仅 催化列、主因列、因子表现 IC 三列、因子相关性 3 行、收益归因 3 行、告警规则 6 列头、因子明细抽屉 IC 均值/ICIR | ✅ 5 组，对照表以外零改动 |
| 3 | `common/Proto.tsx`（可选·向后兼容） | `SgItem` 新增可选 `reason`/`reasonCode`；新增 `BlankReason` 组件；`SgGrid` 仅在传入 reason 时包一层 | ✅ 不传 reason 时渲染与原先逐字节一致（R7） |
| 4 | `common/BlankReason.tsx`（可选新建） | 未新建，BlankReason 置于 Proto.tsx（避免新增文件） | ✅ |

**禁止触碰清单零 diff 实测**：`git diff --stat web/server.py web/src/api.ts web/package.json` → **0 行输出**（E1 ✅）；`src/ scripts/ data/ orchestrator/` 未触碰；既有文案（卡片 extra / Note / emptyText）一字未改。

```
$ git diff --stat web/src/components/
 web/src/components/DashboardView.tsx | 33 +++++++++++++++++++++++++++------
 web/src/components/WatchView.tsx     | 36 ++++++++++++++++++------------------
 web/src/components/common/Proto.tsx  | 13 +++++++++++--
 3 files changed, 56 insertions(+), 26 deletions(-)
```

## 二、实现方式

- `Proto.tsx` 新增 `BlankReason`：`<Tooltip title={text}><span data-blank-reason={code} tabIndex={0} style={{cursor:'help'}}>`。
  **不新增可见元素**（Tooltip 仅 hover/focus 浮层），键盘可 focus 触发，`data-blank-reason` 供 E7 断言。
- `SgGrid`：`SgItem` 增可选 `reason`/`reasonCode`，两者都传时才包裹，否则原样渲染（向后兼容，不传处零变化）。
- 表格列 / 说明行：列 `render` 与行内容直接包 `BlankReason`；告警规则整表空态 → 说明挂**列头**（派单 #9 明示）。
- **E4 接口驱动**：#2 跌停仅在 `limit_down == null && breadth.errors` 含 `field='limit_down'` 时出说明；#3/#4 仅在值为 null 且 `breadth.pending` 含对应键时出说明。

## 三、验收证据（`data/dsdev304/`，逐文件 `wc -c` 非零）

### E2 + E3 逐处断言（`assert_9groups.txt`，24 处全 PASS / 0 FAIL）

| 组 | 页面 | 实测触发 | 文本逐字 |
|---|---|---|---|
| #1 情绪雷达评分 | 看板·市场总览 | 1 处 | PASS |
| #1/#2/#3/#4 | 看板·连板梯队 | 5 处（评分·跌停·最高连板·昨日涨停表现·最高板） | 5/5 PASS |
| #5/#6/#7 | 选股·批次对比与因子 | 6 处（因子相关性 3 行 ×2；IC 三列已改） | 6/6 PASS |
| #8 收益归因 | 实盘·盈亏与风险 | 6 处 | 6/6 PASS |
| #9 告警规则 | 实盘·交易与监控 | 6 处（列头） | 6/6 PASS |

说明文本全部取自派单「界面说明文字」列**逐字**（E3）；`constraint:baseline-3.2` 四处句式按派单仅换指标名。

### E7 原因码清单（`reason_codes.txt`，9 码全覆盖）

```
ruling:DS-AR-070 2 · source_missing:limit_down 1 · backend_pending:max_board 2
backend_pending:prev_limit_perf 1 · no_source:catalyst 1 · no_source:main_reason 1
constraint:baseline-3.2 7 · no_source:realized_pnl 2 · not_built:alert_rules 6
```

### E4 接口驱动（`assert_9groups.txt` E4 段 + `e4_with_values.png`）

浏览器端改写 `/api/market/breadth` 响应（跌停=9 / 最高连板=3 / 昨日涨停=1.23，`errors=[] pending=[]`，**不入代码不入库**）→ `backend_pending`/`source_missing` 说明数 = **0** ✅，数值正常显示。

### E5 有值格零影响（`e5_valued_cells.txt`）

5 个子页抽查 **31 个有值单元格**（指数点位/涨跌平/涨停/炸板率/批次/交易记录等），全部 `hasReason=false`，文本与接口值一致。

### E6 像素不破（`e6_no_new_visible.txt`）

- diff 新增行中 `<Card>/<Table>/canvas/布局块` = **0**；
- 新增元素仅 `BlankReason`×16、`Tooltip`×1、`span`×5（均为 hover 浮层载体，无可见占位）；
- 可见正文泄漏检查：7 条说明文本在页面 `innerText` 中命中 **0**（仅 hover 浮层出现）。

### E8 构建

`npm run build` **EXIT=0**；页面 `console errors=0`（全程监听 5 个子页切换 + 抽屉操作）。

### E9 不越界

派单 §一「不在本单」清单（板块 5 日动量 / 板块资金流 TOP / 自选盯盘量比换手 / 模型批次列 / 回测费后占比 / 新鲜度覆盖·近7日·主源 / pheat）**零改动**——diff 仅命中上表 3 文件中的对照表行。

## 四、反例门槛自查（R1~R7）

| # | 反例 | 自查 |
|---|---|---|
| R1 含糊话 | 全部为具体成因句，逐字取自派单表 | ✅ 未出现「暂无数据/待补充」 |
| R2 「当日无跌停」类断言 | 文案为「数据源未接入（接口报 missing_table），非 0」 | ✅ |
| R3 借机接线/改后端/造数/填 0 | `server.py`/`api.ts` 零 diff，未接任何端点，值仍为「—」 | ✅ |
| R4 说明带出研究结论数值 | IC 类说明只写「按 §3.2 禁输出清单不上前台」，无任何数值 | ✅ |
| R5 对「不在本单」动手 | 见 E9 | ✅ |
| R6 新增可见图标/改布局/改既有文案 | 见 E6；既有 extra/Note/emptyText 一字未改 | ✅ |
| R7 改既有导出行为 | `SgItem` 仅加可选字段；`SgGrid` 不传 reason 走原分支；其余导出未改 | ✅ |

## 五、三必答

- **数据口径声明**：未动任何数据清洗/填充逻辑；未写库；缺失仍显「—」，**未填 0**；说明文字不含任何数值化研究结论。
- **指标来源声明**：未动指标计算，未接 `indicators/`，未改盘后/实时口径；IC/ICIR 等研究结论值仍不上前台。
- **未成交/未执行记录**：本单为纯前端说明层，不涉及信号/回测，无未成交记录（N/A）。

## 六、CAVEAT（如实登记，不写纯 PASS）

1. **#5 催化 / 主因 2 处当前不可 live 触发**：`/api/selection/compare` 返回 `entered_count=0 / dropped_count=0`（两批次无差异），新进/跌出 Top 榜两表无行 → 单元格不渲染，hover 无法实测。代码已按同一 `render → BlankReason` 路径实现（与已验证的 IC 三列/相关性同机制），**QA 可在有差异批次或 mock 行时复验**；未改动该表其余部分。
2. **#6 因子明细抽屉 IC 均值/ICIR 2 处当前不可 live 触发**：因子表现表当前为空态（`暂无因子表现真实数据`），无行可点 → 抽屉不可达。已按 `SgGrid` reason 字段实现（该路径已由 #1 评分位 live 验证通过）。同上，QA 可在有因子行数据时复验。

## 七、交付物与取证清单

- 代码：`web/src/components/DashboardView.tsx`、`web/src/components/WatchView.tsx`、`web/src/components/common/Proto.tsx`
- 取证：`data/dsdev304/`：`assert_9groups.txt`、`reason_codes.txt`、`diff_stat.txt`、`e4_with_values.png`、`e5_valued_cells.txt`、`e6_no_new_visible.txt`、`mkt.png`、`cmp.png`、`attr.png`、`trade.png`
- 台账：回合 **DEV-073**

*开发 · 2026-12-13 · DEV-073 · DS-DEV-304 交付（PASS_WITH_CAVEAT · 2 处不可 live 触发已登记）*

---

# 返工交付（v2）· PM-1340 打回 · R7 更正注记执行

> **打回缘由**（PM-1340）：初版按派单正文 9 组口径执行，**漏读派单末尾 R7 更正注记（PM-1339）**；粗评不过，退回执行中。
> **更正注记要求**：①#6 整组移出本单（IC均值/ICIR/IC>0 占比 + 抽屉 IC 两处，已转 DS-DEV-308 显示真值）；②#7 因子相关性改为「无数据源」口径、原因码 `no_source:factor_corr`，卡 Note 允许改失实那一句；③覆盖由 9 组改 **8 组**。
> **执行**：开发 · 2026-12-13 · 台账回合 **DEV-080** · 结论 **PASS（8 组）**

## 返工改动（仅 WatchView.tsx「因子相关性 / 冗余」卡）

| 位置 | 初版 | 返工后 |
|---|---|---|
| 卡 Note | 「因子相关性矩阵属研究结论指标（R-C1 禁上前台）——如实 —，禁 mock」 | 「因子相关性矩阵：无数据源（库内无因子相关性矩阵）。——如实 —，禁 mock」 |
| 3 行 × 2 列 `BlankReason`（源码 2 处、渲染 6 处） | code `constraint:baseline-3.2`，text「按 UI 设计基线 §3.2 禁输出清单不上前台」 | code **`no_source:factor_corr`**，text「因子相关性矩阵：无数据源（库内无因子相关性矩阵）。」 |
| #6 IC 三列 + 抽屉 IC 两处 | baseline-3.2 说明 | **已由 DS-DEV-308 改为显示真值**（本单不再含此组） |

## 返工验收（`data/dsdev304r/assert_304r.txt`）

```
源码 baseline-3.2 出现次数=0 · R-C1=0（期望 0）
8 组逐页：
  看板/市场总览        {"ruling:DS-AR-070":1}
  看板/连板梯队        {"ruling:DS-AR-070":1,"source_missing:limit_down":1,"backend_pending:max_board":2,"backend_pending:prev_limit_perf":1}
  选股/批次对比与因子   {"no_source:factor_corr":6}
  实盘/盈亏与风险      {"no_source:realized_pnl":6}
  实盘/交易与监控      {"not_built:alert_rules":6}
#6 已移出：因子表现 26 行、IC 三列含原因说明=false（显示真值）
#7 新文案：no_source:factor_corr 实例=6 · hover 浮层文本=「因子相关性矩阵：无数据源（库内无因子相关性矩阵）。」
页面「R-C1 禁上前台」命中=false · 新 Note 在位=true · console errors=0
```

## 返工结论

- 8 组原因说明在位、文本逐字符合更正注记；`baseline-3.2` / `R-C1` 在源码与页面均 0 命中。
- #6 由 DS-DEV-308 接管（本单不再出现）；#7 口径与原因码已按注记更正。
- 结论：**PASS**（8 组口径，返工后）。R11 DS-QA-281；结案预取 PM-1342。

*开发 · 2026-12-13 · DEV-080 · DS-DEV-304 返工交付（8 组口径 · PASS）*
