# 派单：DS-DEV-306 · 参数敏感性热力图（pheat）前端接线

> **单号**：DS-DEV-306　**索引**：#630　**立单回合**：PM-1338
> **派发角色**：PM　**承接角色**：测试质量　**优先级**：P1　**立单时间**：2026-12-13
> **任务性质**：前端只读接线（消费既有后端端点，无后端/数据改动）｜**R11 适用**，预取 **DS-QA-280**｜**结案预取**：PM-1341
> **上游来源**：PM 2026-12-13 现状梳理亲验发现（台账 PM-1338）：#614 DS-DE-293 已补参数扫描端点，线上 `bt:perf:pheat` 仍空态。

---

## §零 前置状态核实确认（PM 实查，非口述）

- [x] 白名单检查：DS-DEV-306 非白名单；`pre_dispatch_check.sh` EXIT 放行（三源=新单立单）
- [x] 主仓 HEAD：`5e0b5f9`（gitea 已同步）；索引系统线末行 #627；无在途开发单
- [x] **线上亲验（Playwright，8788，dist `index-BiguVwIt.js` 12-12 19:12 构建，不旧）**：perf 页等待 6s 并滚动到可见后，`bt:perf:pheat` 仍 `data-empty="1"`、canvas=0；空态文案「—（参数敏感性需参数扫描回测数据，**当前无端点**；禁照抄原型示意值）」；同页 `curve`、`mheat` 均已渲染
- [x] **后端已有数据**：`GET /api/backtest/parameter-grid` → `available=true`、`count=20`（5 topN × 4 止损）、`x_axis_labels=['-4%','-5%','-6%','-8%']`、`y_axis=[5,8,10,15,20]`、`value=annual_return_pct`、`start=2024-11-04`、`end=2026-10-30`、`verification_status=未验证 · 仅供研究参考`、带 `caveat`（日收盘止损口径、未校准）
- [x] **前端网络日志**：perf 页只请求 `config` / `equity` / `trades`，**从不请求 `parameter-grid`**；`web/src/api.ts` 无对应方法
- [x] **根因（契约不匹配）**：`BacktestView.tsx` L189 `paramRows = config?.param_scan ?? []`（期望字段 `topN`/`stop`/`annual`）——后端从未在 config 里提供该字段；后端做的是独立端点且字段名为 `top_n`/`stop_loss_pct`/`annual_return_pct`。两边各自完成，接口对不上
- [x] **附带差异**：L190-193 现有加工把 topN 作 x 轴、止损作 y 轴，与原型（x=止损线、y=topN，原型 L1196-1197）**相反**；L188 / L339 注释与空态文案「无端点」已过时，与事实不符

> **派单人确认**：三源一致，缺口与根因实查确凿，同意派单。**PM · 2026-12-13 · PM-1338**

---

## §一 任务目标

让 perf 页「参数敏感性」热力图用后端**既有**的真实参数扫描数据渲染，并对齐原型的轴向与点击交互、如实标注口径：

1. **接线**：前端请求 `/api/backtest/parameter-grid`，映射为热力图数据，复用既有 `buildHeatmapOption` 渲染（与 mheat 同一构建器、同一套着色 token）
2. **轴向对齐原型**：x=止损线（-4% / -5% / -6% / -8%），y=topN（5 / 8 / 10 / 15 / 20），值=年化%
3. **点击切片**（原型 L1200：点击 → 明细弹窗）：点任一格子弹出该格明细，用接口真实字段（topN / 止损 / 年化 / 最大回撤 / 夏普 / 笔数 / 触发止损笔数）
4. **如实口径**：页面可见「未验证 · 仅供研究参考」及后端 `caveat` 的含义；统计窗口用接口真实 `start` / `end`
5. **清死路径与过时文案**：移除 `config.param_scan` 旧读法；更正「无端点」注释与空态文案

---

## §二 影响面声明（05 §十.1）

**目标文件（仅 2 个，另加交付件/取证）：**

| # | 文件 | 性质 | 允许改动 |
|---|---|---|---|
| 1 | `web/src/api.ts` | 修改 | backtest 段新增一个只读方法（如 `backtestParameterGrid()`）及返回类型 |
| 2 | `web/src/components/BacktestView.tsx` | 修改 | 仅 perf 区「参数敏感性」卡片及其数据加工（L188-193、L339-350 一带）与所需明细弹窗 |

**组件/函数**：`api.backtestParameterGrid`（新增）；`renderPerf` 内 pheat 数据加工；`buildHeatmapOption`（**只复用，不改签名**）；明细弹窗复用既有 `setDetail({ kind, title, row })` 先例（分年度表 L320-327 即此写法）。

**禁止触碰清单：**
- `web/server.py`、`src/`、`scripts/`、`data/`——**不新增/不修改后端端点，不重算网格，不写库**
- `BacktestView.tsx` 内 pheat 以外的全部区块（stats8、curve、mheat、分年度、最近成交、siglib、paper）与文件头部的着色 token 定义
- `DashboardView` / `WatchView` / `DataView` / `SettingsView` / `common/*` / `layout/*` / `styles.css`
- `package.json` / lock

**与 E 项对应**：E1→文件 1；E2~E4、E6→文件 2 的渲染与交互；E5→文件 2 的口径文案；E7→两文件整体。

---

## §三 验收门槛

### §三-A 正向门槛（开发自检 + QA 复核 + PM 亲跑均须对照）

- [ ] **E1 接线**：perf 页加载时发出 `GET /api/backtest/parameter-grid` 并 200；`api.ts` 有对应方法
- [ ] **E2 渲染**：线上 `bt:perf:pheat` 的 `data-empty` 不为 `1`、canvas=1；**20 格全部有值**，逐格与接口 `items[].annual_return_pct` 一致
- [ ] **E3 轴向**：x 轴为止损线 4 档、y 轴为 topN 5 档，顺序与接口 `x_axis_labels` / `y_axis` 一致
- [ ] **E4 点击切片**：点击任一格子弹明细，显示 topN / 止损 / 年化 / 最大回撤 / 夏普 / 笔数，数值与接口该条 item 一致
- [ ] **E5 如实口径**：页面可见「未验证 · 仅供研究参考」与 caveat 含义（如「日收盘止损口径 · 未校准」）；窗口日期取自接口 `start` / `end`；**原型示意文案零出现**（「样本外 2025-06 起」「过拟合检验 … 82%」「最优 topN=10 · 止损-6% → 14.1%」等 grep 不到）
- [ ] **E6 空态**：接口 `available=false` 或请求失败时如实空态；全站不再出现「当前无端点」字样
- [ ] **E7 不回归 + 构建**：`curve` / `mheat` / stats8 / 分年度 / 最近成交不受影响；console errors=0；`git diff` 仅命中 2 个声明文件；`npm run build` EXIT=0

### §三-B 反例门槛

| # | 反例输入 | 期望行为 |
|---|---|---|
| R1 | 照抄原型示意值（14.1% / 82% / 2025-06 等） | 拒：页面数值全部来自接口 |
| R2 | 改后端、重算网格、写库 | 拒：只消费既有端点；`server.py` 无 diff |
| R3 | 保留 `config.param_scan` 旧读法形成双来源 | 拒：删除死路径，单一来源 |
| R4 | 隐藏后端 `verification_status` / `caveat`，或把它包装成「已验证」 | 拒：如实标注 |
| R5 | 为好看写死色阶范围致现网数值无法分辨，或改动数值 | 拒：数值原样；色阶须让 20 格深浅可辨 |

---

## §四 结论分档

PASS / PASS_WITH_CAVEAT（如色阶在极端值下可辨性有限等，如实登记）/ FAIL。任一反例被触发即 FAIL。

---

## §五 执行约束

1. **只读消费**：不新增、不修改任何后端端点；不写库；`server.py` 零 diff
2. **禁造数**：数值全部取自接口；缺失「—」不填 0；原型里的种子示意值一个都不抄
3. 着色沿用既有 `buildHeatmapOption` 与 `--chart-heat-*` token；不新增色值、不改既有 token
4. 涨红跌绿、等宽数字字体、密度变量、字号 4 档等既有口径不破
5. 不 commit / push、不 `git add .` / `-A`（仅 PM 逐文件提交）
6. **交付硬交接（05 §一）**：若在非 PM 主仓工作区产出，patch + 交付件（+ QA 报告）须同批导出到 PM 主仓 `虚拟团队/流转/`；每文件附路径 / mtime / size / MD5；patch 附 `git diff --stat` 与基线 branch / commit。**未导出 = 未交付**

---

## §六 交付物与取证

- 交付件：`虚拟团队/流转/交付-DS-DEV-306-参数敏感性热力图前端接线-开发.md`
  - 首行 `# 交付：DS-DEV-306`
  - 开头附**影响面声明回执**（实际改动的文件/符号，与 §二逐项对照）
  - 三必答齐全
- 取证：`data/dsdev306/`，逐文件 `wc -c` 非零，须含：
  - 20 格页面值与接口值的**逐格比对输出**（脚本断言，不是只有截图）
  - 点击切片的断言输出；E5 的 grep 结果；空态场景的断言输出
  - `npm run build` 日志；`git diff --stat`
- 台账取号：DEV 段下一可用号（落盘前 grep 自证，勿沿用 PM 预取）

---

## §七 零越权边界

- 白名单：`web/src/api.ts`、`web/src/components/BacktestView.tsx`（仅 pheat 区）、`data/dsdev306/`、本单交付件
- 禁碰：§二「禁止触碰清单」全部；不写复核报告（R11 归测试/质量）；不判 gate；不碰策略线

---

## §八 后续流程

交付 → PM 受理 + **亲跑**粗评（PM 自己点出 20 格比对与切片证据）→ R11 独立复核 DS-QA-280 → 结案评审 → 结案 → PM 逐文件 add + commit + push gitea。

**并行单**：DS-DEV-305（通用 DataTable）动 `common/DataTable.tsx` + `WatchView.tsx`，与本单文件无交集，可并行。

---

## §九 依据

- 台账 PM-1338（现状梳理亲验：pheat 空态 + 契约不匹配根因）
- 原型 `ui-prototype/advisor-20261206/fusiontrader-prototype-v8-advisor.html` L554（卡片与 note）、L1193-1203（heatmap：x=止损、y=topN、值=年化%；点击弹窗）
- 后端事实：`/api/backtest/parameter-grid` 实测返回（见 §零）；由 #614 DS-DE-293 落地
- 前端事实：`BacktestView.tsx` L188-193、L339-350；`api.ts` L353-358

---

## §十 Git 结案提交锁定

**① 归属线**：☑ 协调线（结案人=PM）
**② 预取编号**：结案 PM-1341
**③ 结案判据**：
- [ ] §三-A E1~E7 全过
- [ ] §三-B R1~R5 全拒
- [ ] R11 DS-QA-280 PASS / 以上
- [ ] PM 亲跑证据在案（20 格逐格比对 + 切片）；CAVEAT 如实登记

**④ 交付物文件边界（结案时只 add 这些）**：

| # | 文件/路径 | 性质 |
|---|---|---|
| 1 | web/src/api.ts | 修改 |
| 2 | web/src/components/BacktestView.tsx | 修改 |
| 3 | 虚拟团队/流转/交付-DS-DEV-306-*.md | 新增 |

---

*PM 派单 · 2026-12-13 · PM-1338 · DS-DEV-306 · #630（参数敏感性热力图前端接线）*
