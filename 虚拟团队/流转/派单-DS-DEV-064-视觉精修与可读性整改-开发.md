# 派单：DS-DEV-064 · 视觉精修与可读性整改（对标 antd v5 / Material 暗色 / 金融终端惯例）

> **单号**：DS-DEV-064　**索引**：#567　**台账回合**：PM-1032
> **派发角色**：PM　**承接角色**：开发
> **任务性质**：新派单（视觉系统整改，源自用户详细评审 + 「参考业界实现与最新设计元素、尽量美观」指令）
> **优先级**：P1
> **执行前置**：**排在 DS-DEV-061/062/063 全部结案后开工**——本单改全局 `styles.css` 与多组件，与 061/062/063 同文件区，串行防撞车（§八 教训）

---

## §零 前置状态核实确认

- [x] 白名单检查：DS-DEV-064 非白名单（pre_dispatch EXIT=0）
- [x] 索引实行已读：#567 原不存在；061/062/063 在办同区已声明排后
- [x] 台账最新回合已读：PM-1029；现状实测见 §一（字号/色值/硬编码违规均 grep 定位）
- [x] 三源一致性确认：一致

> **派单人确认**：三源一致，同意派单。**PM · 2026-12-05**

---

## §一 任务目标（四组，均附业界出处，见 §九）

### 1. 字体系统（对标 antd v5 字号体系 + 金融终端 tabular-nums）
- 采用 antd v5 标准字号阶：**正文 base 14px**（现 --fs-13）、次要 13、标签/表头 **12px**（现多处 fs-11=11px 是「最伤眼」根因）、标题 16/20/24；**除角标外禁止任何 <12px 文字**。
- **所有数字显示加 `font-variant-numeric: tabular-nums`**（KPI、表格价格/涨跌幅、回测指标）——金融终端对齐铁律（Bloomberg/TradingView 通行），消除数字跳动。
- 大数字（KPI/指数值）letter-spacing -0.01em 收紧；正文 line-height 1.5（antd 1.5714）。
- 字重层级：卡片标题/表头 600、正文 400（057 已立此则，全量补齐未达标的）。

### 2. 颜色与对比度（对标 Material 暗色层级 + WCAG AA 硬底）
- `--text-primary` #d6dde6 → **#E8EAED**（≈Material 暗色 primary 87% 白，更亮护眼）。
- `--text-secondary` **#95a1b0 保持不动**（057 实测 WCAG 6.03 已达标，盲改会回退）。
- 真问题修复：把「该用 secondary 却用了 muted(#7f8a9a)+小字号」的标签（如 Sidebar 计数、表头）提到 secondary 或提字号。
- **清除硬编码违规**：`MainView.tsx:32` `fontSize:11`+`color:'#9ca3af'` 归 token；全量 grep 组件内残留硬编码色/字号清零。
- **合规角标醒目化**：`UNVERIFIED` 角标（DataView.tsx:55/BacktestView.tsx:106/StockDetailDrawer）由 `<Tag color="default">` 灰 → **琥珀 `color="warning"`**（antd colorWarning #faad14），做成描边小徽章——越显眼越能防「把未验证当已验证」。

### 3. 间距与层次（对标 antd sizeStep + Material 暗色 elevation）
- 卡片内边距/栅格间距对齐 **8px 网格**（antd sizeXS=8/size=16），缓解用户反馈的「密度疲劳/费眼」。
- 暗色分层用**提亮表面 + 1px 描边**（Material 暗色 elevation 原则：暗底阴影不可见，靠 surface 亮度差），核对 `--bg-card` 与 `--bg-primary` 的亮度阶梯是否足够区分。

### 4. 数据可视化与微交互（参考 TradingView / 现代仪表盘）
- ECharts：网格线/轴线低透明度、tooltip 统一深色卡片样式、crosshair、`animationDuration≈300ms` 平滑过渡、成交量渐变面积（沿用 057/058 token 注入口径，禁改业务色板）。
- 表格：数值列右对齐 + tabular-nums、表头 sticky、行 hover 态。
- 微交互：按钮/链接 hover 过渡 150ms；异步加载用 **Skeleton 骨架屏**替代空白 Empty（今日研判/指数卡等首屏区）。

## §二 前两次漏洞 → 本单针对性硬化

- 057/058「目视≠验证」：改色后**必重跑 WCAG 复算全 PASS**（脚本口径同 057 `wcag_contrast.py`）；字号/硬编码以 grep 计数为验收，禁肉眼。
- 058「token 单源」：本单新增/调整一律走 token，禁再引入硬编码。

## §三 验收门槛

### §三-A 正向门槛
- [ ] 字号：`grep -rn 'fs-11\|fs-10\|fontSize: *1[01]\b' web/src/` 除角标白名单外 = 0；正文=14、表头/标签≥12
- [ ] tabular-nums：所有数字容器命中（grep + 抽查 computed）
- [ ] WCAG：改色后复算表**全 PASS**（AA 4.5/大字号 3.0），primary #E8EAED、secondary 未回退
- [ ] 硬编码清零：`grep -rn "color: *'#[0-9a-fA-F]\{6\}'" web/src/components/` 残留=0（走 token）
- [ ] 合规角标=琥珀 warning（截图实证）
- [ ] 间距 8px 网格抽查 + 暗色 elevation 阶梯核对
- [ ] `npm run build` EXIT=0；四页签前后截图对照（市场/回测/盯盘/数据）
- [ ] 取证 `data/dsdev064/` 全非零 + 三必答

### §三-B 反例门槛
| # | 反例输入 | 期望行为 |
|---|---|---|
| R1 | 故意留一处 fs-11 或硬编码色 → grep | 非零命中（验收手段能抓） |
| R2 | 把 secondary 改暗到 <AA | WCAG 复算 FAIL 拦下（防回退） |
| R3 | 改业务逻辑/数据口径/后端 | git diff 零命中（纯样式层） |

## §四 结论分档

PASS / PASS_WITH_CAVEAT / FAIL。

## §五 执行约束

- ❌ 禁改 token 的**语义与族划分**（DS-AR-067 锁定）；本单只调**值**（字号阶/primary 色/elevation）与消费接线——若判定需动族结构，停手报 PM 转架构
- ❌ 禁改业务逻辑/数据口径/后端；禁引入新依赖（动效走 CSS/ECharts 原生）
- ❌ 美观以**可读性+一致性**为先，禁炫技动效/无意义装饰（用户要「美观」但底线是专业终端的克制，参 057「未验证不上页面」精神）
- ❌ 19:30~21:30 主链窗禁跑重活

## §六 交付物与取证

- `交付-DS-DEV-064-视觉精修与可读性整改-开发.md`（首行「# 交付：DS-DEV-064」，三必答 + 逐项 grep/WCAG/截图证据）
- 取证 `data/dsdev064/`（WCAG 复算表、字号 grep、四页签前后截图、computed tabular-nums）
- 台账取号：**回合 DEV-059**（落盘前 grep 自证）

## §七 零越权边界

- 白名单：`web/src/styles.css`、`web/src/App.tsx`（ConfigProvider token）、各 View/组件样式与数字渲染点、`web/src/copy.ts`（如需）、`data/dsdev064/`
- 禁碰：server.py、src/ 业务逻辑、orchestrator/、生产库、数据口径；061/062/063 已改的逻辑区只读不改

## §八 后续流程

交付 → PM 受理+粗评 → **R11 必派**（全局样式+多组件，预取 **DS-QA-214**）→ 结案评审 → 结案 → git。

## §九 依据（业界出处）

- **Ant Design v5 主题 token 默认值**（本次 WebFetch 实测 ant.design/docs/react/customize-theme）：fontSize base=14/SM=12/LG=16、borderRadius=6/8、sizeXS=8/size=16、colorWarning=#faad14、darkAlgorithm 下 colorBgElevated 略亮于 container【照搬其字号阶与间距阶】
- **Material 暗色规范**：文字层级 primary≈87%/secondary≈60%/tertiary≈38% 白、暗底 elevation 靠提亮表面非阴影【适配；本次 material.io 检索超时，值系既有规范常识，与 057 WCAG 实测达标值一致，标「待核」采用】
- **金融终端惯例**：数字 tabular-nums/等宽对齐、数值列右对齐、sticky 表头（Bloomberg/TradingView 数据密集终端通行做法）【照搬】
- **WCAG 2.1 AA**：057 已建立复算口径，本单硬底【照搬】
- 用户 2026-12-05 详细评审 + 「参考业界实现与最新设计元素、尽量美观」指令

## §十 Git 结案提交锁定

### ① 归属线：☑ 协调线（结案人=PM）
### ② 预取编号：结案 **PM-1033**｜锁定 2026-12-05
### ③ 结案判据
- [ ] §三-A 九项全 ☑（含 WCAG 全 PASS + 硬编码清零 + 角标琥珀）
- [ ] §三-B R1~R3 全过
- [ ] R11（DS-QA-214）报告 PASS/以上　状态：☐ 通过 / ☐ 不适用
- **结案判定**：☐ 全部通过 → 结案放行提交
### ④ 交付物文件边界
| # | 文件/路径 | 性质 |
|---|---|---|
| 1 | web/src/styles.css | 修改（字号阶/色值/间距/tabular-nums） |
| 2 | web/src/App.tsx | 修改（ConfigProvider token） |
| 3 | 各 View/组件数字渲染与角标点 | 修改 |
| 4 | 虚拟团队/流转/交付-DS-DEV-064-*.md | 新增 |

---

*PM 派单 · 2026-12-05 · DS-DEV-064 · #567*

> **R7 补充注记（PM-1038，2026-12-06，开工前修订）**：①正文字号 14px **经用户确认**（§一.1 维持）。②并入用户评审批次与截图像素分析新发现四项：**(a) 数值格式化规范**——成交额单位换算（万亿/亿，实测裸数字 2,021,966,607,682）+ 全部未 toFixed 数值统一 2~3 位（实测平均 R 出现 17 位小数）；**(b) 三时段切换无快照显示全 0 → 「未更新」**（沿 X-3 禁 0 冒充口径，实测误导）；**(c) 新鲜度状态条时间格式统一**（ISO `T` → 空格）；**(d) 图表指标标签样式统一**（MA5/MA20 蓝底 vs 其余灰底）+ 图表卡撑满。③对比度显式点名：涨跌幅红 `#e5484d`=4.47:1、Logo `#2f6fed`=3.84:1 均不达 AA——§三-A WCAG 全 PASS 硬门槛执行时**必须**一并修复。④「空态按钮」子项已由 DS-DEV-063 承接，本单不含。

> **R7 补充注记②（PM-1043，2026-12-06，开工前修订·并入外部顾问核实补充）**：
> ① **深色文字层级只以 antd token 为准**（#FFFFFFD9/A6/40 三级），Material 3 的 87/60/38%（#E0E0E0/#A0A0A0/#6C6C6C）**仅作校验参考、不作取值来源**——两套口径禁混用；
> ② **禁毛玻璃/玻璃拟态材质承载文字**（2026 趋势但官方自警对比度风险，本项目涨跌幅红已 4.47:1 差一口气）；
> ③ 背景维持 #0e1116（≈M3 #121212 档，禁纯黑）、主文字 #E8EAED（≈87-90% 白，禁纯白）维持；
> ④ **WCAG 扩围**：非文本 3:1 逐条测——绿跌色（不只红涨）、MA 线、crosshair、涨跌柱，产出「线颜色对比度表」；
> ⑤ **对比度校验脚本化**：Playwright 读 computedStyle 自动算全表，全绿才收，后续改样式自动挡；
> ⑥ **卡片职责自检**：每卡先写一句「回答什么问题」，答不出的合并/删（Bento Grid 信息权重原则：同权重统一高度=061 已修基线，不同权重才可差异化）；
> ⑦ **Dark-First Design 纳入设计原则**（灰阶层级/语义色/发光边界/图表可读性/禁用态/错误态/长时间舒适度七项自查）；
> ⑧ P3 可选：图表键盘可达（TradingView 惯例 Tab 切换/Alt+Enter 最大化【已核实 tradingview.com/support】）。
> 依据：`流转/调研-UI业界功能与视觉对比-核实补充-20261206.md`（外部顾问 2026-12-06，7 处待核全部转已核实）。
