# 派单：DS-DEV-058 · UI token 全量接线迁移（基线 v2「未接线」三批 → 开发）

> **单号**：DS-DEV-058
> **索引**：#560（系统线任务表新行）
> **台账回合**：PM-1014
> **派发角色**：PM　**承接角色**：开发
> **任务性质**：新派单（UI 复刻链续接：基线 v2 规格已审定，本单做实装接线）
> **优先级**：P1

---

## §零 前置状态核实确认（派单前必填，不填不准派单）

- [x] 白名单检查：DS-DEV-058 非白名单任务（pre_dispatch_check EXIT=0，19:4x）
- [x] 索引实行已读：#560 原不存在（新行）；#549（057）已结案、无同主题在办单；DS-DEV-056 为骨架任务5 预留不占
- [x] 台账最新回合已读：PM-1012/1013；UI 链水位=039/042/043/057 全结案
- [x] 交付件/报告 mtime 已读：无本单旧交付件；基线 v2（DS-DEV-043 交付）在案
- [x] 三源一致性确认：一致（DS-DEV-058 全库 0 命中）
- [x] hm_map 专项核查：不涉及（纯前端，零写库）

> **派单人确认**：我已完成上述所有核查，确认三源一致，同意派单。
> **派单人/时间**：PM · 2026-12-05

---

## §一 任务目标

把 `docs/ui_design_baseline.md`（v2，R-4 消费状态表）登记的「未接线」token 分三批全量接线：CSS `var()` 消费替换组件硬编码，达成**单一 token 源**（基线头注：「后续所有 UI 单验收增加一条『符合本基线』」）。

| 批 | 范围（以基线 R-4 表消费状态列为准） | 代表文件 |
|---|---|---|
| **A 核心视觉族** | `--bg-*`（primary/secondary/tertiary/card/hover/mask）、`--text-primary/secondary/muted`、`--border-color/-focus/-light`、`--divider`、`--warn-*`、`--color-red/green/blue(-soft)` | LayoutShell、各 View、styles.css 消费点 |
| **B echarts 图表族** | `--echarts-*`（bg/axis-line/crosshair/grid-line/k-up/k-down/ma5/10/20/60/text/volume-up/down）——canvas 不消费 CSS var()，**沿 057 口径 getComputedStyle 读解析值** | TradingChart.tsx、BacktestView.tsx |
| **C 布局尺寸族** | `--topbar-height`（TopBar.css:10 硬编码 48px→var）、`--sidebar-expanded`、`--drawer-width`、`--space-*`、`--fs-*`、`--radius-*`、`--shadow-*`、`--z-*` | TopBar.css、styles.css、布局组件 |

**同单顺手收口（基线一致性，2 件）**：
1. 基线 §1.1 文档值同步：dark `--text-muted #7f8a9a`、`--text-secondary #95a1b0`、light `#686f77`/`#545c65`（DS-DEV-057 已改 CSS，基线文档还是旧值）
2. `BacktestView.tsx:148` 列名乱码「수」→ 更正为中文列名（成交明细 holding_days）

**精确清单以基线 R-4 表消费状态列为准**；交付前须全量 grep 复核（基线双标可能滞后于代码实况，以现势 grep 为准并逐 token 在交付件登记接线结果）。

## §二 前两次漏洞 → 本单针对性硬化

- DS-QA-158 FAIL（039 复核）：「自测只证明能跑」→ 本单 §三-B 反例门槛全为「该失败时会失败/残留会被抓出」。
- PM-974（读配置≠跑验证）：token 接线验收**禁目视**——每 token 以 grep 命中数与硬编码残留数为准，数值入交付件。

## §三 验收门槛

### §三-A 正向门槛（必填）
- [ ] A/B/C 三批各附「接线率证据」：批内每个 token `grep -rn "var(--<token>)" web/src/` 命中 ≥1，且对应硬编码旧值残留 = 0（原样贴 grep 输出； echarts 族豁免 CSS var()，以 getComputedStyle 注入代码位置为证）
- [ ] `--text-muted` 等已接线 token 不回退（057 成果保持）
- [ ] 深色 U-1 强制态下视觉回归：`npm run build` EXIT=0 + Playwright 前后截图对照（market/backtest 两页，沿 039/057 取证口径）
- [ ] 基线 §1.1 文档值同步（4 值）+ 「수」列名更正
- [ ] 取证 `data/dsdev058/` 全非零 + 三必答

### §三-B 反例门槛（必填，不得留空，不得少于 3 条）

| # | 反例输入（怎么造） | 期望行为（必须拒绝/告警/不落盘） |
|---|---|---|
| R1 | 对批内任一 token 故意保留一处硬编码旧值 → 跑残留 grep | 残留 grep 非零命中（证明验收手段能抓残留） |
| R2 | echarts option 直接写 `var(--echarts-bg)` 字面量（canvas 不消费）→ 渲染 | 图表底色不生效（证明必须走 getComputedStyle 注入，防假接线） |
| R3 | 改节流/业务逻辑/后端文件 → git status | 零命中：白名单外零改动（server.py/src//orchestrator/生产库） |

**判定**：三条全过才算交付；任一未验 = 交付不完整，PM 不予入库。

## §四 结论分档

PASS（全过）/ PASS_WITH_CAVEAT（非阻断缺陷如实登记）/ FAIL（任一硬门槛未过）。

## §五 执行约束

- ❌ 禁止用「N/N 通过」代替范围声明；交付件逐 token 登记接线结果与 grep 数值。
- ❌ **禁改 token 值本身**（六族值已经 DS-AR-067 审定通过）；禁增删 token 族（族不增，沿 057 §五口径）；禁改业务逻辑/后端。
- ❌ 主题强制 U-1 dark 不切；浅色 token 只成对同步消费（057 R-1 成对口径）。
- ❌ 19:30~21:30 主链窗禁跑重活；交付件只准文末 R7 追加（若返工）。

## §六 交付物与取证

- `交付-DS-DEV-058-UItoken全量接线迁移-开发.md`（首行「# 交付：DS-DEV-058」，三必答，逐 token 接线表）
- 取证目录 `data/dsdev058/`（wc -c 全非零：grep 证据/截图/computed 快照/build 日志）
- 台账取号：**回合 DEV-053**（DEV 段水位 DEV-052+1；落盘前 grep 自证）

## §七 零越权边界

- 白名单：`web/src/**`（组件/styles/layout CSS）、`docs/ui_design_baseline.md`（仅 §1.1 四值）、`data/dsdev058/`
- 禁碰：server.py、`src/`、orchestrator/、生产库、ui-config.json（图表高度是组件 prop 非 config）、`styles.css` token 定义值

## §八 后续流程

交付 → PM 受理+粗评 → **R11 必派**（代码改动，预取 **DS-QA-209**）→ 结案评审 → 结案 → git。

## §九 依据

- 基线 v2（DS-DEV-043 交付 + DS-AR-067 审定）：多处「迁移归后续 UI 单」明文指派
- 用户 2026-12-05 点名 A（「继续 UI 复刻，按 token 接线迁移三批立单」）
- 业界：design token 单源消费（CSS custom properties）为主流标准实践【适配】

## §十 Git 结案提交锁定（派单时预填，结案人不再改）

### ① 归属线
| 项 | 内容 |
|---|---|
| 线别 | ☑ 协调线（结案人=PM） |
| 判定依据 | 文件前缀 DS-、纯前端交付、不触策略线 gate |

### ② 预取编号
| 项 | 内容 |
|---|---|
| 本线当前最大号 | PM-1013 |
| 预取结案编号 | **PM-1015** |
| 锁定时点 | 2026-12-05（漂移则重算并说明） |

### ③ 结案判据
- [ ] §三-A 五项全 ☑（三批接线率证据 + build EXIT=0）
- [ ] §三-B R1~R3 全过
- [ ] R11（DS-QA-209）报告 PASS/以上　状态：☐ 通过 / ☐ 不适用
- **结案判定**：☐ 全部通过 → 结案放行提交　☐ 未通过 → 退回/返工

### ④ 交付物文件边界（结案 commit 只 add 这些）
| # | 文件/路径 | 性质 | 归属确认 |
|---|---|---|---|
| 1 | web/src/**（接线改动各文件） | 修改 | ☐ 属本单 |
| 2 | docs/ui_design_baseline.md | 修改（仅 §1.1 四值） | ☐ 属本单 |
| 3 | 虚拟团队/流转/交付-DS-DEV-058-*.md | 新增 | ☐ 属本单 |
> 边界声明：结案提交仅覆盖上表；工作区其他未结案改动一律不纳入。

---

*PM 派单 · 2026-12-05 · DS-DEV-058 · #560*

> **R7 更正注记（PM-1016，2026-12-05）**：本派单 §一「同单顺手收口」第 1 件（基线 §1.1 文档值同步）已按用户点名**解耦至 DS-DEV-059（#561）独立小单**——执行 058 时跳过该项，防重复编辑；第 2 件（BacktestView「수」列名）仍在本单范围。
