# 派单：DS-DEV-057 · UI 三病灶修复（图表绘图区高度 + 文字对比度 + 回测页字体一致性）

> **单号**：DS-DEV-057　**索引**：#549　**台账回合**：PM-969
> **派发角色**：PM（系统线）　**承接角色**：开发
> **任务性质**：新派单（用户实测反馈三问题，PM 已定位到代码行；用户授权 PM 直接派发）　**立单时间**：2026-12-04 17:25
> **优先级**：P1（用户可读性痛点，DS-DEV-053 遗留同域）

## §零 前置状态核实确认

- [x] 白名单检查：不涉及
- [x] 索引实行已读：#545（DS-DEV-055）结案、#546/#547 待复核——无同主题在办单；DS-DEV-056 预留（骨架任务5），本单跳 057 不占
- [x] 台账最新回合已读：PM-968（055 结案）
- [x] 交付件 mtime：无（新单）
- [x] 三源一致性：☑ 一致
- [x] PM 实测定位（截图×2 + 代码+量化计算）：见 §一 三病灶证据

---

## §一 任务目标（三病灶，证据均在案）

### 病灶① 图表绘图区被压扁（用户：「上下的高度太小」）
- **根因（实证）**：`DashboardView.tsx:149` 传 `height={200}`；`TradingChart.tsx:155` ECharts grid `top:32, bottom:80`（为 500px 全功能图设计）→ **绘图区=200−32−80=88px**，K 线压成窄带、卡片上下大片空白（用户截图实测吻合）
- **修复**：市场页图高度提升至 **≥420**（容器），grid 边距**按比例或按子面板显隐收缩**（VOL/MACD 关闭时 bottom 80 应缩至轴标签所需 ~30）；验收=绘图区实测 ≥300px

### 病灶② 文字对比度不足（用户：「颜色要调整，对比度不够看不清」）
- **根因（PM 按 WCAG 实算）**：`styles.css:24` `--text-muted:#6b7686` 在三档暗背景对比度 **4.11/3.80/3.44 < AA 4.5**；`--text-secondary:#8b97a6` 5.89~6.37 贴边——截图小灰字（列标签/轴标签/说明）全用此色系
- **修复**：暗色 `--text-muted` 提亮至三档背景全部 **≥4.5**（约 `#96a0ae` 量级，最终以对比度计算为准）、`--text-secondary` 提至 **≥6**；**亮色成对同步改**（基线 R-1 浅/深成对条款，`styles.css:379-381`）；图表轴标签硬编码 `#6b7280`（`BacktestView.tsx:67/72`）一并换 token
- **验收**：交付含 **WCAG 复算脚本输出**（每 token×每背景 ≥ 阈值表）

### 病灶③ 回测页数字字体与整体不一致（用户：「这一页字体和整体不一致」）
- **根因（实证）**：`styles.css:308` `.ant-statistic-content{font-size:18px}` 特异性 0,1,0 **输给** antd v5 `:where().ant-statistic .ant-statistic-content`（0,2,0）→ 覆盖失效，回测页 Statistic 实渲 **antd 默认 24px/字重400**；而首页指数卡为自定义 **18px/字重600**（`DashboardView.tsx:179`）→ 大小+粗细双不一致
- **修复【业界标准·antd v5】**：走 `App.tsx:14` ConfigProvider `theme.components.Statistic`（contentFontSize/titleFontSize 等 token）统一，替代打不赢的 CSS 覆盖；**顺带**归一字体栈双源：`App.tsx:21` token fontFamily 与 `styles.css:46` `--font-sans` 现为两串（antd 栈缺 Segoe UI）→ 统一为同一字符串来源（基线 R-5b 双源病根）
- **验收**：Playwright 读 market/backtest 两页数字 computed font-size/weight **逐一致** + 截图对照

## §二 针对性硬化（DS-DEV-053 教训）

053 只修了 BottomBar 折叠，未查「用户所指高度问题」的真实载体（图表容器）→ 本单 §一 每项带 file:line 根因，交付须含**修复前后实测对照**，禁「机制已有」代替「用户视角已好」。

## §三 验收门槛

### §三-A 正向
- [ ] E1 绘图区高度：修复前后 ECharts 实际绘图带高度实测（脚本/截图）≥300px
- [ ] E2 对比度：WCAG 复算表（muted/secondary × 三暗背景 × 亮背景）全达标
- [ ] E3 字体一致：market/backtest 数字 computed style 一致（Statistic token 生效实证，非 CSS 覆盖侥幸）
- [ ] E4 字体栈归一：App.tsx 与 styles.css 同一来源（diff 证据）
- [ ] E5 深浅成对：亮色主题同步核对（R-1）
- [ ] E6 回归：`npm run build` EXIT=0 + 既有单测全绿 + 其他页签抽查无波及

### §三-B 反例（≥3）
| # | 反例输入 | 期望 |
|---|---|---|
| R1 | 用 `!important` 硬压 antd 类名替代 token | 驳回（治标复发源） |
| R2 | 只改暗色不改亮色 | 驳回（R-1 成对条款） |
| R3 | 对比度「肉眼觉得亮了」无数值表 | 驳回（须脚本输出） |
| R4 | 动 server.py/后端接口 | 违规（纯前端+styles 白名单） |

## §四 结论分档
PASS=六项+四反例全过；FAIL=任一病灶未实测闭环。

## §五 执行约束
- **白名单**：`web/src/**`（TradingChart.tsx / DashboardView.tsx / BacktestView.tsx / styles.css / App.tsx）+ `ui-prototype/ui-config.json` 如涉默认值；**禁改** server.py、src/、纲领 token 定义语义（值可调、族不增）
- 图表高度改动注意与 DS-DEV-053 的 BottomBar 网格互不回归（折叠态主区=视口−48 保持）
- 交付件首行 `# 交付：DS-DEV-057 · …`；取证 `data/dsdev057/` wc -c 非零；DE 硬自检三行实况同样适用本单

## §六 交付物与取证
`虚拟团队/流转/交付-DS-DEV-057-UI三病灶修复-开发.md` + `data/dsdev057/`（对比度计算输出/两页 computed style 快照/build 日志）

## §七 零越权边界
不改后端、不改数据、不改 token 语义定义、不动 #546/#547 在办域（margin/风险日历）、不碰 orchestrator。

## §八 后续流程
交付 → PM 受理+粗评 → **派 R11 DS-QA-198**（实质改动必派）→ 结案评审 → 结案 → git（§十）

## §九 依据
用户截图×2（16:5x/17:1x 实测反馈）；PM 定位证据：`DashboardView.tsx:149`、`TradingChart.tsx:155`、`styles.css:24/308/379-381`、`App.tsx:21`、`BacktestView.tsx:67/72`、WCAG 对比度计算（本回合台账 PM-969）；基线 `docs/ui_design_baseline.md` R-1/R-5b；`纲领/06` 协议格式。

## §十 Git 结案提交锁定

| ①归属线 | ☑ 协调线（PM 结案提交）——DS-DEV-* 系统线纯前端 |
|---|---|
| ②预取编号 | 结案预取 **PM-970**；R11 预取 **DS-QA-198**（QA 段最大 197 已预取+1）；锁定 2026-12-04 |
| ③结案判据 | E1~E6 + R1~R4 + R11 PASS |
| ④交付物边界 | `交付-DS-DEV-057-*.md`、`web/src/`（白名单内逐个点名）、`data/dsdev057/`（不入 git） |

*PM 派单 · 2026-12-04 · DS-DEV-057*
