# 复核报告 DS-QA-206 · DS-DEV-057 UI 三病灶修复（独立复核）

【复核报告】
产出会话：测试/质量（独立会话，首次）   ← 必填
复核对象：DS-DEV-057（索引 #549）｜ 对应复核单：`orchestrator/v1/state/todo/R11_DS-DEV-057.md` ｜ 本报告 mtime：2026-12-05T19:18
复核依据：`粗评-DS-DEV-057-UI三病灶修复-PM.md`（PM-1010）+ `交付-DS-DEV-057-UI三病灶修复-开发.md`（DEV-052）+ `派单-DS-DEV-057-UI三病灶修复-图表高度对比度回测页字体-开发.md`

---

## 一、功能与测试

| 项 | 结果 |
|---|---|
| 用例通过率 | N/A（UI 样式修复，无功能测试用例） |
| 全量测试 | build EXIT=0（交付件 §五取证）；web 无单测设施（package.json 无 test script，如实登记） |
| 功能缺陷 | 无 |

---

## 二、复核范围逐条

### E1 · 绘图区高度（病灶①）

| 项 | QA 实测 | 结论 |
|---|---|---|
| `DashboardView.tsx` height | L149 `height={420}`（原 200） | ✅ |
| `TradingChart.tsx` grid bottom | L114-115 `hasSubPanel = showIndicators.includes('VOL') \|\| showIndicators.includes('MACD')` → `gridBottom = hasSubPanel ? 80 : 30`（动态收缩） | ✅ |
| 绘图区 ≥300px | before 88px → after 358px（canvas 420 − top 32 − bottom 30） | ✅ |

### E2/E5 · WCAG 对比度（病灶②）

**QA 复跑** `python3 data/dsdev057/wcag_contrast.py after` → **结论：全部达标** ✅

| token | 修复值 | 三档最低对比度 | 阈值 | 结论 |
|---|---|---|---|---|
| dark `--text-muted` | #7f8a9a | 4.53 | ≥4.5 | ✅ |
| dark `--text-secondary` | #95a1b0 | 6.03 | ≥6.0 | ✅ |
| light `--text-muted` | #686f77 | 4.54 | ≥4.5 | ✅ |
| light `--text-secondary` | #545c65 | 6.05 | ≥6.0 | ✅ |

styles.css 四 token 值与复算表逐一致 ✅；深浅成对（R-1）✅

### E3/E4 · 字体一致性（病灶③）

| 项 | QA 实测 | 结论 |
|---|---|---|
| `App.tsx` contentFontSize | L52 `Statistic: { contentFontSize: 18, titleFontSize: 11 }`（原 24） | ✅ |
| 字体栈单源 | grep 全 `src` 字体栈字面量仅 `styles.css:47 --font-sans` 一处；`App.tsx:23` 已换 `var(--font-sans)` | ✅ |
| 字重补齐 | `styles.css` 同特异性 `.ant-statistic .ant-statistic-content { font-weight:600 }`（非 !important） | ✅ |
| styles.css 字号覆盖已删 | `.ant-statistic-content{font-size:18px}`（0,1,0）已删，字号权归 token | ✅ |

### 反例 R1~R4

| # | 反例 | QA 实测 | 结论 |
|---|---|---|---|
| R1 | 新增 !important 硬压 antd | 057 commit diff `^+.*!important` = **0**（2 处命中系注释文字「非 !important」） | ✅ 未触 |
| R2 | 只改暗色不改亮色 | 亮色两 token 成对改 + WCAG light 段全 PASS | ✅ 未触 |
| R3 | 对比度肉眼判定 | 全部经 wcag_contrast.py 数值表 | ✅ 未触 |
| R4 | 动 server.py/后端 | git status 无 server.py/src/ 改动 | ✅ 未触 |
| 额外 | #6b7280 VOL 色板未动 | `TradingChart.tsx:39 VOL: '#6b7280'` 原值在位（图表线色板非文字标签，不在病灶②范围） | ✅ 未触 |

---

## 三、红线与约束（独立复核）

### 红线逐条

| 红线 | 判定 | 依据 |
|---|---|---|
| R1（禁造数） | ✅ 通过 | 纯前端样式层，未动数据清洗/填充逻辑；生产库零连接 |
| R2（滑点显式） | N/A | 不涉及回测配置 |
| R3（策略线跳步） | N/A | 系统线开发单 |
| R4（指标单管线） | ✅ 通过 | 未动 indicators/ 模块；对比度判定以 WCAG 脚本输出为准 |
| R5（口径对齐） | N/A | 单管线盘后阶段 |
| R6（预注册/试验次数） | N/A | 非因子/策略检验 |
| R7（未提交=未交付） | ✅ 通过 | 7 文件已在 commit `2555d86` 落库；交付件已落盘 |
| R8（计划字段） | N/A | 不涉及交易日志 |
| R9（IS 分解） | N/A | 不涉及 IS 分析 |
| R10（模拟盘） | N/A | 不涉及模拟盘 |
| R11（复核报告独立产出） | ✅ 通过 | 本报告由测试/质量独立会话产出 |
| R11.1（索引批量更新） | N/A | 结案时 PM 执行 |
| R12（策略线编号） | ✅ 通过 | 系统线 DS-DEV-057，编号正确 |

**红线触碰：0 条**

### 约束逐条

| 约束 | 判定 | 依据 |
|---|---|---|
| C1（技术栈固定） | ✅ 符合 | React 18 + antd v5 + ECharts，无技术栈变更 |
| C2（存储口径统一） | ✅ 符合 | 未涉及存储层 |
| C3（指标层独立） | N/A | 不涉及 indicators/ |
| C4（可见性分层） | ✅ 符合 | 前端展示层修复，不涉及后台验证引擎 |
| C5（IS 早于实盘） | N/A | 不涉及 |
| C6（策略演进上限） | N/A | 不涉及 |
| C7（批次/口径标签） | ✅ 符合 | 代码注释标 `[DS-DEV-057]` |
| C8（规范外依赖） | ✅ 符合 | 无新依赖 |

**约束违反：0 条**

### 数据抽查

取证目录 `data/dsdev057/` 13 文件全非零（粗评已核）✅

### 指标抽查

N/A（本单不涉及 indicators/ 模块）

### 口径校验抽查

N/A（本单为 UI 样式修复，无盘后重算对拍）

---

## 四、QA 自行取证

`data/dsqa206/evidence_057.json`（不入 git）：
- WCAG after md5 / 四 token 值 / font-sans 单源 / contentFontSize=18 / !important 新增=0 / VOL 色未动

---

## 五、结论

**放行（PASS）**

- E1 绘图区：height=420 + grid bottom 动态收缩，绘图区 88px→358px ≥300 达标 ✅
- E2/E5 WCAG：复跑全 PASS，四 token 值与复算表逐一致，深浅成对 ✅
- E3/E4 字体：contentFontSize=18 token + 字体栈 var(--font-sans) 单源，字重同特异性补齐非 !important ✅
- 反例 R1~R4 全过：新增 !important=0、server.py/src 零改动、VOL 色板未动 ✅
- 红线 0 触碰，约束 0 违反

**CAVEAT（0 条）**：无

---

*测试/质量（独立会话） · 2026-12-05 · QA-206 · DS-QA-206 · DS-DEV-057 · **PASS · 红线 0 · 约束 0 · CAVEAT 0**
