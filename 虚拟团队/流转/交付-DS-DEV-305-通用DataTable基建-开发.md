# 交付：DS-DEV-305 · 通用 DataTable 基建

> **产出会话**：开发（独立执行会话）
> **派单**：`虚拟团队/流转/派单-DS-DEV-305-通用DataTable基建-开发.md`（索引 #629 · 立单 PM-1338 · 2026-12-13）
> **执行**：开发 · 2026-12-13 · 台账回合 **DEV-074**
> **结论**：**PASS_WITH_CAVEAT** — 七项能力全部落地并交互实测；试点表 15 列/行点击/量比换手零回归；E7 虚拟滚动阈值已声明但因真实数据量不足未触发（如实登记，未造数）。

---

## 一、影响面声明回执（05 §十.1，与派单 §二逐项对照）

| # | 派单 §二 允许文件 | 实际 | 与声明一致 |
|---|---|---|---|
| 1 | `web/src/components/common/DataTable.tsx`（新建） | 新建 9,621 B，通用表格组件 | ✅ |
| 2 | `web/src/components/WatchView.tsx`（仅试点表） | 仅 top 区「模型批次」那一个表改为 `<DataTable>`（+1 行 import） | ✅ |

**零越界实测**：
- `git status`：`M web/src/components/WatchView.tsx` + `?? web/src/components/common/DataTable.tsx`，**无第三文件**
- `web/package.json` / `package-lock.json`：**零改动**（未新增依赖；列宽拖拽用原生 PointerEvent 实现）
- 其余 antd `<Table>` 计数不变（BacktestView 6 / DataView 4 / DashboardView 9 / StockDetailDrawer 4 / LhbOverview 1 / SectorIndexList 1 / SettingsView 3 / WatchView 8 处非试点表），见 `data/dsdev305/table_count.txt`

> **与 DS-DEV-304 同文件串行说明（派单 §八）**：`WatchView.tsx` 的 diff 含两单改动——304（#628，因子/批次变动/收益归因/告警规则区，**待 PM 受理中**）与本单试点表区。本单 hunk 仅 `@@ -17`（import）与 `@@ -193..215`（试点表），其余 hunk 属 304。本单已在 304 之上重跑 `npm run build`（EXIT=0）。

## 二、DataTable props 清单与用途

| prop | 类型 | 用途 |
|---|---|---|
| `tableKey` | `string` | 列显隐的 localStorage 命名空间（`dt.cols.<tableKey>`），不同表须不同 |
| `columns` | `DTCol[]` | 列定义（见下） |
| `dataSource` | `any[]` | 数据 |
| `rowKey` | `string \| (r)=>string` | 行键 |
| `onRow` | `(r)=>any` | 行事件（试点表用于点击开个股抽屉） |
| `pageSize` | `number`（默认 20） | 非虚拟模式分页 |
| `scrollY` | `number` | 表体高度（提供 + 行数达阈值才启用虚拟滚动） |
| `virtualThreshold` | `number`（默认 **200**） | 虚拟滚动阈值：`dataSource.length ≥ 阈值 && scrollY` 时自动启用 `virtual` 并关闭分页 |
| `emptyText` | `string` | 空态文案（缺省「暂无数据（如实空态，禁 mock）」） |
| `exportName` | `string`（默认 data） | 导出文件名前缀 |

`DTCol`：`key`（列显隐持久化键）/ `title` / `dataIndex?` / `width?` / `fixed?` / `numeric?`（右对齐 + tabular-nums + 默认数值排序）/ `sortValue?` / `filterOptions?` + `filterValue?`（两者都提供才启用筛选）/ `render?` / `csvValue?`。

**虚拟滚动阈值声明：200 行**（默认值；试点表当前 30 行，未达阈值）。

## 三、验收证据（`data/dsdev305/` 全非零）

### E1 组件落位
`[data-dt="watch.top"]` 实例 = 1；`package.json` 零 diff。

### E2 表头排序（模型分列）
```
原序=8.818,3.857,3.744 → 升序=1.929,1.934,1.942 → 降序=8.818,3.857,3.744 → 三击还原=true
升序正确=true 降序正确=true
```

### E3 条件筛选（信号列）
```
筛选前=20 行 → 选「卖出」后=0 行（当前全为买入，证明筛选生效）→ 取消后=20 行
```

### E4 列显隐 + 刷新保持
```
隐藏「换手」后列数=14 · localStorage dt.cols.watch.top=[rank,cn,sig,tag,cur,chg,score,k20,d1,d3,d5,d10,d20,lb]
刷新页面后 列数=14 · 含换手=false（保持 ✅）
```

### E5 列宽拖拽
```
代码/名称 列宽 186 → 306（Δ120，真实指针拖拽）· 首列固定（.ant-table-cell-fix-left 在位）
滚动容器 overflow-x=auto（宽度够时无溢出，需要时可横向滚动）
```

### E6 数值右对齐
```
模型分列 th=right td=right font-variant-numeric=tabular-nums 值=8.818
```

### E7 虚拟滚动（**CAVEAT**）
- 组件层已实现：`virtualThreshold=200` + `scrollY` 同时满足时启用 antd `virtual` 并关闭分页；
- **未 live 触发**：试点表当前真实数据 30 行 < 200 行，站点无同结构 ≥200 行的只读数据集可安全接入（其余表均属「本单不迁移」范围）。按派单要求**如实登记 CAVEAT，未造数演示**（R1/R5）。

### E8 导出 CSV
```
文件=模型批次-2026-12-12.csv · UTF-8 BOM=true · 表头1+数据30 行 · 表头 15 列
首行=1,茂莱光学 sh.688502,买入,—,—,—,8.818476,—,—,—,—,—,—,—,—
含缺失占位「—」=true · 中文表头正常
```
（隐藏列时不导出——列显隐与导出同用 `visible` 集合）

### E9 试点接入零回归
```
列数=15 列名列序：# / 代码/名称 / 信号 / 标签 / 现价 / 涨跌幅 / 模型分 / 20日K线 / 1日 / 3日 / 5日 / 10日 / 20日 / 量比 / 换手（与改造前逐字一致）
行点击 → 抽屉打开=true 标题=标的详情 · sh.688502
量比/换手列仍在（数据缺失显「—」）
涨跌色：chgColor 渲染路径保留（5日/10日当前全「—」，无着色样本）
```

### E10 构建
`npm run build` **EXIT=0**；页面 `console errors=0`；侧栏 6 模块 / 顶部子页正常。

## 四、反例自查（R1~R5）

| # | 反例 | 自查 |
|---|---|---|
| R1 顺手迁移多表/越界 | 仅 2 个声明文件；其余 38 处 `<Table>` 零改动 | ✅ |
| R2 新增 npm 依赖 | `package.json`/lock 零 diff，拖拽用原生 PointerEvent | ✅ |
| R3 导出缺失写成 0/空 | 导出缺失为「—」（实测首行含 14 个「—」） | ✅ |
| R4 试点既有行为改变 | 15 列/列序/行点击抽屉/量比换手/涨红跌绿全保持 | ✅ |
| R5 造数演示虚拟滚动 | 未造数；E7 如实 CAVEAT | ✅ |

## 五、三必答

- **数据口径声明**：未动任何数据清洗/填充逻辑；未写库、未新增端点；缺失一律「—」，未填 0；导出同口径。
- **指标来源声明**：未动指标计算、未接 `indicators/`；R-C1 研究结论字段仍不上前台。
- **未成交/未执行记录**：纯前端组件改造，不涉信号/回测，无未成交记录（N/A）。

## 六、CAVEAT（如实登记）

1. **E7 虚拟滚动未 live 触发**：阈值 200 已声明并实现，试点表 30 行不足；站点无可安全接入的 ≥200 行同结构只读数据集。**不造数**。QA 可在任一真实 ≥200 行数据集上接入同组件复验（组件为通用件）。
2. **E5 横向滚动**：列宽拖拽后表格总宽 1359px 未超容器（1920 视口下），`overflow-x:auto` 在位但未出现实际溢出条；首列冻结已实测在位。

## 七、交付物与取证

- 代码：`web/src/components/common/DataTable.tsx`（新建）、`web/src/components/WatchView.tsx`（试点表一处）
- 取证 `data/dsdev305/`：`interaction_assert.txt`、`diff_stat.txt`、`table_count.txt`、`watchview_hunks.txt`、`e4_hidden_after_reload.png`、`e5_resized.png`、`模型批次-2026-12-12.csv`
- 台账：回合 **DEV-074**

*开发 · 2026-12-13 · DEV-074 · DS-DEV-305 交付（PASS_WITH_CAVEAT · E7 未 live 触发已登记）*

---

# 返工交付（v2）· PM-1340 打回 · 虚拟模式横向滚动

> **打回缘由**（PM-1340）：PM 亲跑 12 项通过，但**虚拟模式横向滚动不可用**（`scroll.x` 固定 `'max-content'`），粗评不过，退回执行中。
> **执行**：开发 · 2026-12-13 · 台账回合 **DEV-081** · 结论 **PASS_WITH_CAVEAT**

## 根因（实测，非推断）

1. `scroll.x='max-content'` + `virtual`：antd/rc-table 虚拟表不生成 `.ant-table-content` 横向滚动层，表体裁剪层为 `overflow-x:hidden`（实测 `ant-table-header` sw=1096 / cw=879、`overflow-x:hidden`），**没有可滚动的横向容器** → 窄视口下右侧列被裁掉。
2. 仅把 `scroll.x` 改为数值（按列宽求和）仍不够：虚拟表的裁剪层依旧 `hidden`，内容被裁而非滚动。

## 修复（`common/DataTable.tsx`，仅本组件）

1. **数值总宽**：`totalWidth = Σ(列宽 ?? 120)`；虚拟模式 `scroll.x = totalWidth`（不再用 `'max-content'`）。
2. **容器宽度测量**：`ResizeObserver` 监听滚动容器宽度 `containerW`。
3. **模式选择**：`useVirtual = scrollY && rows ≥ 阈值 && totalWidth ≤ containerW`——表宽超过容器时**不启用虚拟**，退回 antd 常规表格（`.ant-table-body` 自带 `overflow-x:auto`），横向滚动可用；表宽 ≤ 容器时启用虚拟（无横向滚动需求）。
4. 补一层 `[data-dt-scroll]` 横向滚动容器（`overflow-x:auto`），保证两种模式下卡片不被表格撑宽。

## 返工验收（`data/dsdev305r/assert_305r.txt`）

```
窄视口 1000（表宽 > 容器宽，注入 220 行）：
  容器宽=880 · 表宽=1094px · 虚拟=false · 分页=true · 行数=20
  横向滚动 scrollLeft 0 → 200（sw=1094 cw=879）✅
宽视口 1600（表宽 ≤ 容器宽，注入 220 行）：
  容器宽=1360 · 表宽=1359px · 虚拟=true · 分页=false · 渲染行数=14（仅视口行）
  虚拟纵向滚动 scrollTop 0 → 400（sh=8140 ch=480）✅
默认 30 行（未达阈值）：1000px / 1600px 均 虚拟=false、分页=true、20 行、console=0
console errors：全部 0
npm run build EXIT=0
```

## 返工 CAVEAT

1. **虚拟与横向滚动互斥（antd 限制）**：antd 5.29 虚拟表不支持横向滚动；本组件在「表宽 > 容器」时自动退回非虚拟以保证横向滚动可用。故超宽表不享受虚拟滚动，宽表 + 超高行数场景 DOM 数会上升（阈值仍为 200）。
2. 窄视口验证用**测试期路由注入 220 行**（复制既有行、改 code/rank，不入库不入代码）。

*开发 · 2026-12-13 · DEV-081 · DS-DEV-305 返工交付（PASS_WITH_CAVEAT · 虚拟/横向互斥已登记）*

## 返工后回归复验（PM v1 亲跑的 12 项交互，改动 scroll 结构后重跑）

`data/dsdev305r/assert_305r_regress.txt`（30 行、1600 视口、非虚拟路径）：

| # | 项 | 实测 |
|---|---|---|
| ① | 15 列列名列序 | `["#","代码/名称","信号","标签","现价","涨跌幅","模型分","20日K线","1日","3日","5日","10日","20日","量比","换手"]` 不变 |
| ② | 分页 | 在位，首屏 20 行 |
| ③ | 模型分排序 | 升序单调 ✅ 降序单调 ✅ 三击还原 ✅（首3升 1.929/1.934/1.942） |
| ④ | 信号筛选 | 选「卖出」→0 行（当前全买入）→ 取消恢复 20 行 |
| ⑤ | 列显隐 + 刷新保持 | 隐藏「换手」→14 列；刷新后仍 14 列、不含换手；localStorage `dt.cols.watch.top` 14 键 |
| ⑥ | 列宽拖拽 | 代码/名称 186 → 316（Δ130，指针拖拽） |
| ⑦ | 数值列 | th/td=right，`tabular-nums` |
| ⑧ | 导出 CSV | `模型批次-2026-12-13.csv`，BOM=true，15 列表头 + 30 数据行，缺失「—」 |
| ⑨ | 行点击 | 抽屉「标的详情 · sh.688502」打开 |
| ⑩ | console | errors=0 |

**结论**：305R 的 scroll 结构与容器测量未破坏任何 v1 已验交互项。

*开发 · 2026-12-13 · DEV-081 附：返工后回归复验 10/10 通过*
