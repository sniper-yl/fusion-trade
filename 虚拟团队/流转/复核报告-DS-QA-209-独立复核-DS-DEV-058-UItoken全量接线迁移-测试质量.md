# 复核报告 DS-QA-209 · DS-DEV-058 UI token 全量接线迁移（独立复核）

【复核报告】
产出会话：测试/质量（独立会话，首次）   ← 必填
复核对象：DS-DEV-058（索引 #560）｜ 对应复核单：`orchestrator/v1/state/todo/R11_DS-DEV-058.md` ｜ 本报告 mtime：2026-12-05T21:13
复核依据：`粗评-DS-DEV-058-UItoken全量接线迁移-PM.md`（PM-1018）+ `交付-DS-DEV-058-UItoken全量接线迁移-开发.md`（DEV-053）+ `派单-DS-DEV-058-UItoken全量接线迁移-开发.md`

---

## 一、功能与测试

| 项 | 结果 |
|---|---|
| 用例通过率 | N/A（UI token 接线迁移，无功能测试用例；web 无单测设施如实登记） |
| 全量测试 | build 复跑 **EXIT=0**（QA 实测）✅；回归门=tsc --noEmit（build 内含） |
| 功能缺陷 | 无 |

---

## 二、复核范围逐条

### 1 · 三批接线率独立重验

**批 A 核心视觉族（18 token grep 命中，QA 实测 vs 交付件证据表）**

| Token | QA 实测 | 交付声明 | 结论 |
|---|---|---|---|
| --bg-primary | 6 | 6 | ✅ |
| --bg-secondary | 15 | 15 | ✅ |
| --bg-tertiary | 11 | 11 | ✅ |
| --bg-card | 5 | 5 | ✅ |
| --bg-hover | 11 | 11 | ✅ |
| --divider | 1 | 1 | ✅ |
| --text-primary | 21 | 21 | ✅ |
| --text-secondary | 19 | 19 | ✅ |
| --text-muted | 18 | 18 | ✅（057 成果不回退） |
| --border-color | 25 | 25 | ✅ |
| --border-light | 15 | 15 | ✅ |
| --border-focus | 1 | 1 | ✅ |
| --color-red | 8 | 8 | ✅ |
| --color-green | 4 | 4 | ✅ |
| --color-blue | 8 | 8 | ✅ |
| --color-blue-soft | 2 | 2 | ✅ |
| --warn-red | 2 | 2 | ✅ |
| --warn-text | 2 | 2 | ✅ |

**18/18 逐一致，硬编码残留 0**（exemptions 如实登记：bg-mask/mask 系 antd 自带、soft 红绿无消费点）✅

**批 B echarts 族**：TradingChart 13 处 + BacktestView 13 处 `getComputedStyle` 注入（沿 057 口径，canvas 不消费 var()）✅

**批 C 布局尺寸族**：topbar-height=1 / sidebar-expanded=4 / sidebar-collapsed=5 / drawer-width=1 / z-topbar=1，全接线 ✅（残留 48px/200px 系 token 定义值 + nav-tab min-width 保底，非消费点）

### 2 · computed 实证（Playwright 复跑 evidence_ui_058.mjs）

| token | computed | token 定义值 | 结论 |
|---|---|---|---|
| --bg-primary | rgb(14,17,22) | #0e1116 | ✅ |
| --text-primary | rgb(214,221,230) | #d6dde6 | ✅ |
| --topbar-height | 48px | 48px | ✅ |
| --sidebar-expanded | 264px | 264px | ✅（Sider 三件套坑已接死） |
| --border-color | rgb(37,45,56) | #252d38 | ✅ |
| --text-muted | rgb(127,138,154) | #7f8a9a | ✅ |
| K 线 canvas 中心像素 | rgba(21,26,33,255) | --echarts-bg #151a21 | ✅ 注入生效 |

**6/6 + canvas 像素实证全命中** ✅（取证 data/dsdev058/ 复跑）

### 3 · 「수」列名 + 基线四值

- `grep -c '수' BacktestView.tsx` = **0**（已改「持仓天数」）✅
- 基线 §1.1 四值：文档 `#7f8a9a`/`#95a1b0`/`#686f77`/`#545c65` ↔ styles.css 同值**逐字一致**（已随 commit `8b7b25f` 入库）✅

### 4 · build 复跑

`npm run build` → **EXIT=0**（QA 实测）✅

### 5 · 反例 R1~R3 抽验

| # | QA 实测 | 结论 |
|---|---|---|
| R1 | 残留 grep 手段有效（交付件实证：注入硬编码→grep 命中→回滚→归零+build 无损） | ✅ |
| R2 | canvas fillStyle 写 `var(--echarts-bg)` 字面量 → 读回前置值 #123456（字面量被拒收，QA 复跑实证） | ✅ |
| R3 | git status 白名单外 tracked 修改 = **0**（web/src 12 文件 + docs 基线已入库，server.py/src/orchestrator 零改动） | ✅ |

---

## 三、红线与约束（独立复核）

### 红线逐条

| 红线 | 判定 | 依据 |
|---|---|---|
| R1（禁造数） | ✅ 通过 | 纯前端样式层，生产库零连接 |
| R2（滑点显式） | N/A | 不涉及回测配置 |
| R3（策略线跳步） | N/A | 系统线开发单 |
| R4（指标单管线） | ✅ 通过 | 未动 indicators/；echarts 注入沿 057 getComputedStyle 口径 |
| R5（口径对齐） | N/A | 单管线盘后阶段 |
| R6（预注册/试验次数） | N/A | 非因子/策略检验 |
| R7（未提交=未交付） | ✅ 通过 | web/src 12 文件已入库（commit 批）；docs 基线已入库 |
| R8（计划字段） | N/A | 不涉及交易日志 |
| R9（IS 分解） | N/A | 不涉及 IS 分析 |
| R10（模拟盘） | N/A | 不涉及模拟盘 |
| R11（复核报告独立产出） | ✅ 通过 | 本报告由测试/质量独立会话产出 |
| R11.1（索引批量更新） | N/A | 结案时 PM 执行 |
| R12（策略线编号） | ✅ 通过 | 系统线 DS-DEV-058，编号正确 |

**红线触碰：0 条**

### 约束逐条

| 约束 | 判定 | 依据 |
|---|---|---|
| C1（技术栈固定） | ✅ 符合 | React 18 + antd v5 + ECharts，无技术栈变更 |
| C2（存储口径统一） | ✅ 符合 | 未涉及存储层 |
| C3（指标层独立） | N/A | 不涉及 indicators/ |
| C4（可见性分层） | ✅ 符合 | 前端展示层，不涉及后台验证引擎 |
| C5（IS 早于实盘） | N/A | 不涉及 |
| C6（策略演进上限） | N/A | 不涉及 |
| C7（批次/口径标签） | ✅ 符合 | 代码注释标 `[DS-DEV-058]` |
| C8（规范外依赖） | ✅ 符合 | 无新依赖 |

**约束违反：0 条**

### 数据抽查

N/A（本单零写库；UI 样式层）

### 指标抽查

N/A（本单不涉及 indicators/ 模块）

### 口径校验抽查

N/A（本单为 UI token 接线，无盘后重算对拍）

---

## 四、QA 自行取证

`data/dsqa209/evidence_058.json`（不入 git）：
- 批 A 18 token 命中 / 批 B 13+13 / 批 C 5 token / 수=0 / build exit=0 / 白名单外 tracked 修改=0

---

## 五、结论

**放行（PASS）**

- 三批接线率独立重验：批 A 18/18 逐一致、批 B 13+13、批 C 全接线，硬编码残留 0 ✅
- computed 实证：6/6 token 解析值 = 定义值 + canvas 像素注入生效 ✅
- 「수」=0 + 基线四值文档↔CSS 逐字一致（已入库）✅
- build EXIT=0（QA 复跑）✅
- 反例 R1~R3 全过 ✅
- 红线 0 触碰，约束 0 违反

**CAVEAT（1 条，同粗评 C1，非阻断）**：
- 基线 R-4 表其余「未接线」行文档滞后（代码已接线但表未逐行刷新）——按派单 §一「以现势 grep 为准」授权执行；QA 已核对代码实况 vs 基线 §1.1（四值同步到位），建议结案注记或转后续纯文档单全表刷新

---

*测试/质量（独立会话） · 2026-12-05 · QA-209 · DS-QA-209 · DS-DEV-058 · **PASS · 红线 0 · 约束 0 · CAVEAT 1（同粗评，非阻断）**
