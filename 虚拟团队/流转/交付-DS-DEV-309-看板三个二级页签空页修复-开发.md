# 交付：DS-DEV-309 · 看板三个二级页签空页修复

> **产出会话**：开发（PM 主仓 `/home/super/workbuddy/fusion-trade`，非 worktree）
> **派单**：`虚拟团队/流转/派单-DS-DEV-309-看板三个二级页签空页修复-开发.md`（索引 #633 · 立单 PM-1339 · 2026-12-13）
> **执行**：开发 · 2026-12-13 · 台账回合 **DEV-078**
> **结论**：**PASS_WITH_CAVEAT** — 三个页签点击后切到「板块与自选」并定位/高亮对应区块（卡片数 1→11 = 基线），定位目标滚入视口、高亮 ≥1s 后无残留；导航元数据只在后端注册表声明、前端零写死映射；13 个非锚子页 A/B 计数零差异。

---

## 一、影响面声明回执（05 §十.1，与派单 §二逐项对照）

| # | 派单 §二 允许文件 | 实际改动 | 与声明一致 |
|---|---|---|---|
| 1 | `web/server.py` | **仅 3 行**：`MODULES` 里 `str / ns / sf` 三项各加 `anchor_sub` + `anchor_target` | ✅ |
| 2 | `web/src/api.ts` | `navModules` 的 `subs` 类型加两个可选字段 | ✅ |
| 3 | `web/src/context/AppContext.tsx` | `SET_NAV` 加可选 `anchor`；状态加 `anchorTarget` / `anchorSeq`；reducer 记录目标并递增 seq | ✅ |
| 4 | `web/src/components/layout/TopBar.tsx` | 页签点击分支：带元数据 → 切 `anchor_sub` + 带 `anchor`；不带 → 原行为 | ✅ |
| 5 | `web/src/components/DashboardView.tsx` | 三区块传 `anchorId`；新增定位 effect（滚动 + 1.2s outline 高亮） | ✅ |
| 6 | `web/src/components/views/sec-three.tsx` | 三个 Section 加可选 `anchorId` prop，仅落到各自 `<Card data-anchor>`；**业务逻辑零改动** | ✅ |

**禁止触碰清单零 diff 实测**：
- `data/`、`src/`、`scripts/`、`orchestrator/` 未触碰；无新增/修改业务端点
- `MODULES` 其余 13 个 sub 字段零改动（server.py 本单删除行=3，即被替换的 3 条旧 sub 行；另一 hunk 为 **DS-DEV-308** 的端点块，已在 DEV-077 交付待受理）
- `sec-three.tsx` 的数据请求（`api.strongPool/newStocks/sectorFlow`）与渲染内容零改动
- `DashboardView.tsx` 其余区块、其余视图、`common/*`、`styles.css`、`package.json`/lock 未触碰（高亮用内联 outline，未新增/修改 CSS token）

## 二、实现要点

1. **导航唯一可信来源 = 后端注册表**：目标只在 `/api/nav/modules` 声明；前端读 `s.anchor_sub` / `s.anchor_target`，**没有** `str/ns/sf → 目标` 的写死表（E4 grep 断言）。
2. **选中态如实**：`SET_NAV` 的 `sub` 取 `anchor_sub`（= `sec`），故「板块与自选」为选中态，被点页签不保持高亮。
3. **定位与高亮**：`DashboardView` 在 `sub==='sec' && anchorTarget` 时对 `[data-anchor="<target>"]` 执行 `scrollIntoView({behavior:'smooth',block:'center'})`，并设 `outline: 2px solid #faad14; outline-offset: 2px`，1.2s 后恢复原值。outline 不参与布局 → 无尺寸抖动。
4. **重复点击同一页签**：`anchorSeq` 递增，effect 依赖含 seq，可再次触发滚动+高亮。

## 三、验收证据（`data/dsdev309/`，全非零）

### E1 影响面（`diff_stat.txt` / `scope_309.txt`）
```
web/server.py                          | 73 +++++++++++++++++++++++++--
web/src/api.ts                         | 53 ++++++++++++++++++-
web/src/components/DashboardView.tsx   | 90 +++++++++++++++++++++++++++-------
web/src/components/layout/TopBar.tsx   | 20 +++++---
web/src/components/views/sec-three.tsx | 12 ++---
web/src/context/AppContext.tsx         | 17 ++++++-
server.py 本单删除行=3（即被替换的 3 条旧 sub 行）；本单 hunk 内容见 scope_309.txt
```
（server.py 的 +67 属 DS-DEV-308 端点；api.ts / DashboardView / WatchView 相关增量含 304/306/307/308 在途改动，本单段已在 scope 中单列）

### E2 不再空页（逐页签，`assert_309.txt`）
```
基线「板块与自选」cards=11 tables=7 canvas=2
强势池   → cards=11（=基线）· 目标 strongpool 与视口相交 top=874 < vh=1100
次新榜   → cards=11（=基线）· 目标 newstocks  与视口相交 top=869 < vh=1100
板块资金流 → cards=11（=基线）· 目标 sectorflow 与视口相交 top=879 < vh=1100
三页签选中态均为 ["板块与自选"]
```

### E3 高亮（同一脚本，时序采样）
```
强势池   : @0.35s=solid rgb(250,173,20) · @0.95s=solid · 1.85s 恢复 outline=none, offset=""
次新榜   : @0.35s=solid rgb(250,173,20) · @0.95s=solid · 1.85s 恢复 outline=none, offset=""
板块资金流 : @0.35s=solid rgb(250,173,20) · @0.95s=solid · 1.85s 恢复 outline=none, offset=""
```
（截图 `anchor_highlight.png`）

### E4 导航仍由注册表驱动
```
/api/nav/modules 三项=[{"key":"str",...,"anchor_sub":"sec","anchor_target":"strongpool"},
                      {"key":"ns",...,"anchor_sub":"sec","anchor_target":"newstocks"},
                      {"key":"sf",...,"anchor_sub":"sec","anchor_target":"sectorflow"}]
TopBar 写死映射命中=false（正则查 str/ns/sf ↔ strongpool/newstocks/sectorflow 双向）
TopBar 使用注册表字段 anchor_sub/anchor_target=true
```

### E5 不回归（13 非锚子页 A/B 前后对照）
A = 当前实现；B = 浏览器端拦截 `/api/nav/modules` 去掉 `anchor_*`（复现修复前导航行为，**仅测试期拦截，不入代码**）：
```
13 子页 A/B 计数差异=0（cards/tables/canvas 全等）
三锚页签：修复前(B) cards=1/1/1 → 修复后(A) cards=11/11/11（基线 11）
console errors：A=0 · B=0
npm run build EXIT=0（✓ built in 22.24s，build.log）
```

## 四、反例自查（R1~R5）

| # | 反例 | 自查 |
|---|---|---|
| R1 删掉三个页签 | 页签保留，点击定位到内容处 | ✅ |
| R2 复制成三个独立页面 | 未复制；内容仍在「板块与自选」页内 | ✅ |
| R3 前端写死 str/ns/sf→目标 | E4 grep 命中=false；目标只来自注册表 | ✅ |
| R4 改三个视图的数据请求/渲染 | `sec-three.tsx` 仅加 `anchorId` prop 与 `data-anchor`，请求/计算/表格零改动 | ✅ |
| R5 新增/改业务端点 | 无；仅 `MODULES` 三项元数据 | ✅ |

## 五、三必答

- **数据口径声明**：本单不涉数据读取与计算；未写库；未新增请求；三个视图的取数与展示保持原样。
- **指标来源声明**：未动任何指标/计算；未接 `indicators/`；未改盘后/实时口径。
- **未成交/未执行记录**：纯导航与定位，不涉信号/回测，无未成交记录（N/A）。

## 六、CAVEAT（如实登记）

1. **「修复前」对照为运行时复现**：工作区无 309 之前的历史构建产物，B 组以浏览器端拦截 `/api/nav/modules` 去掉 `anchor_*` 复现旧行为（三页签 cards=1 空页、13 子页计数与 A 相同），未另建旧版构建。拦截仅在测试期，不入代码不入库。
2. **高亮色为内联 `#faad14`**：未新增/修改 `styles.css` 与既有 token（派单允许新增高亮样式，本单选择零 CSS 改动）；如需走 token 可在后续单统一。
3. **注册表改动需重启预览服务**：8788 原进程无 `--reload`，已按原命令重启以加载新注册表（health 200，`/api/nav/modules` 实测返回三项元数据）。
4. **定位为 `block:'center'` 平滑滚动**：目标在视口内时位置随容器高度浮动（实测 top≈870），断言用「与视口相交」而非固定像素。

## 七、交付物与取证清单

- 代码：`web/server.py`（3 行元数据）、`web/src/api.ts`、`web/src/context/AppContext.tsx`、`web/src/components/layout/TopBar.tsx`、`web/src/components/DashboardView.tsx`、`web/src/components/views/sec-three.tsx`
- 取证 `data/dsdev309/`：`assert_309.txt`、`scope_309.txt`、`diff_stat.txt`、`build.log`、`anchor_highlight.png`
- 脚本：`web/evidence_ui_309.mjs`
- 台账：回合 **DEV-078**
- R11 预取：DS-QA-284；结案预取：PM-1345

*开发 · 2026-12-13 · DEV-078 · DS-DEV-309 交付（PASS_WITH_CAVEAT · 4 条 CAVEAT 已登记）*
