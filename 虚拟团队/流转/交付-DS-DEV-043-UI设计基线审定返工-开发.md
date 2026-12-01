# 交付 DS-DEV-043 · UI 设计基线审定返工（开发）

> **派单**：`虚拟团队/流转/派单-DS-DEV-043-UI设计基线审定返工-消费状态双标与禁用清单补6项-开发.md`
> **性质**：返工（DS-AR-067 架构审定 A=需修订 / C=需修订 → 10 条 R-A1~R-A3 + R-C1~R-C7；B 通过不返工）
> **本回合号**：DEV-046（自证未占用，`grep -c '^## 回合 DEV-046' 虚拟团队/05-台账.md = 0`）
> **核心约束**：只改 `docs/ui_design_baseline.md`，零代码零原型零 git，token 值/六族/B 项不动
> **基线版本**：v2（DS-DEV-031 v1 → + DS-DEV-043 返工 10 条 → 370 行）
> **取证目录**：`data/dsdev043/`（不入 git）
> **粗评门槛**：本交付件三必答 + 10 条原文→改后对照 + 反例 R1~R4 命令输出 + 取 DEV-046

---

## 一、三必答

### 答 1：本单执行了什么？

DS-AR-067 架构审定要求 `docs/ui_design_baseline.md` 做两类返工：
- **A 组 3 条（消费状态双标）**：§1.2 注改退役措辞、§1.5 `--topbar-height` 注改 48px 架构裁定口径、§四 各表表头「消费位置」→「消费状态」双标（每行附已接线 grep 命中 或 未接线硬编码位置）
- **C 组 7 条（禁用清单补 6 项 + R-C7 二选一消矛盾）**：§3.2 禁输出补 ICIR/OOS/建议仓位/position_advice/入选依据 6 项，§3.3 禁组件补 Lightweight Charts/ag-Grid，R-C7 二选一定案「数据页删原称，只留运维台账一处表述」

**唯一改动文件**：`docs/ui_design_baseline.md`（362→370 行）。`web/src/**`、`ui-prototype/**`、生产库、其他在办单文件 **零改动**。npm build 通过（EXIT=0）。git status 确认仅 `docs/ui_design_baseline.md` 被追踪到（其他 `web/src/*.tsx` 改动为本单执行前已存在的旧脏状态，属派单前遗留，已复派前未做 commit）。

### 答 2：派单 R-A1~R-A3 + R-C1~R-C7 共 10 条逐条落位情况？

见下方「二、10 条原文→改后对照」。每条均附改后 grep 命中自证。

### 答 3：反例 R1~R4 实测结果？

四条反例**全 PASS**（派单 §三-B 要求全部实测写证据）：

| 反例 | 命令 | 期望 | 实测 | 结果 | 证据文件 |
|---|---|---|---|---|---|
| **R1** | `grep -n '留 2 回合\|以实装为准' docs/ui_design_baseline.md` | 0 命中 | 0 命中 | PASS | `data/dsdev043/R1.grep`（空） + `R1.result` |
| **R2** | `grep -nE 'ICIR\|OOS\|建议仓位\|ag-Grid' docs/ui_design_baseline.md` | 每项≥1 命中 | ICIR=1 / OOS=1 / 建议仓位=1 / ag-Grid=1 | PASS | `data/dsdev043/R2.grep`（1.28KB） + `R2.result` |
| **R3** | 抽 `--warn-orange` 查 §四"消费状态"列 | 写 **未接线**+附 BottomBar.tsx 硬编码 | `--warn-orange.*未接线` grep 命中 1，BottomBar.tsx:59 全文出现 5 次 | PASS | `data/dsdev043/R3.grep` + `R3.result` |
| **R4** | `grep -n '图表质量台账' docs/ui_design_baseline.md` | 只剩一种表述（= 0 命中） | 0 命中 | PASS | `data/dsdev043/R4.grep`（空） + `R4.result` |

---

## 二、10 条原文→改后对照

### R-A1 · §四 消费位置→消费状态双标

**原文**：§四各表表头「Token | 消费位置」，各行列值仅写"styles.css 定义/未定义"，无接线状态标注。

**改后**：§四表头改为「Token | 消费状态」双标列。§1.1~§1.6 各色彩/尺寸 token 表也统一升级为 4 列表头「Token | 浅色值 | 深色值/值 | 消费状态」，每行列值格式固定为：
- `已接线（附 var() grep 命中: web/src/xxx:LXX）`
- `未接线（附硬编码: web/src/components/XXX.tsx:LXX 值=#xxxxxx）`

关键证据（grep）：
- `--warn-red/orange/yellow/blue` 四色 → 每行明确标注未接线 + 实装硬编码位置 `BottomBar.tsx:59` / `StockDetailDrawer.tsx:40` / `useMessages.ts:17-20`
- `--topbar-height` → R-A3 单独注释见下
- 所有 `--space-*` / `--fs-*` / `--divider` / `--bp-*` → 明确标注未接线，附 `grep var(--xxx) 零命中`

**派单 R-A1 原文**：「`--warn-*` 四色 → 未接线；`--topbar-height` → 未接线（TopBar.css:10 硬编码）」——改后逐字覆盖。

### R-A2 · §1.2 注改退役措辞

**原文**：「原 `--color-orange` / `--color-yellow` 值相同已作废…保留 2 回合后可删」

**改后**（`docs/ui_design_baseline.md#L50`）：
> **注（R-A2 修订）**：原 `--color-orange` `#d9a24a` 与 `--warn-orange` `#e67e22` **值不同**（`d9a24a` ≠ `e67e22`），替代是**换色非等值**。退役按 §五 清单判据（grep `--color-orange`/`--color-yellow` 消费清零后可删）。前版过渡期措辞已删（架构裁定 DS-AR-067 §五）。

**反例 R1 自证**：`留 2 回合` 字串 0 命中 ✓

### R-A3 · §1.5 topbar-height 注改 48px 口径

**原文**：「`--topbar-height` 48px；说明列写"以实装为准"」

**改后**（`docs/ui_design_baseline.md#L116`）：
> | `--topbar-height` | `48px` | **架构裁定 DS-AR-067 确认 48px 唯一值**（原型规格曾 56px，v5 已定为 48px）。**R-A3 修订**：`TopBar.css:10` 当前硬编码 `height:48px` **未引用本 token**（未接线），接线归后续 UI 单（前版近似值措辞已删） |

**反例 R1 自证**：`以实装为准` 字串 0 命中 ✓
**grep 自证**：`--topbar-height.*TopBar.css:10` 命中 1 次 ✓

### R-C1 · §3.2 禁输出补 ICIR/OOS/建议仓位/门槛/通过率/因子有效性

**原文**：§3.2 禁输出清单仅列「方向词 / score/rank / 建议卡输出建议价止损目标止盈」3 项。

**改后**（`docs/ui_design_baseline.md#L277`）：
> **R-C1 补**：IC / ICIR / t / 门槛 / 通过率 / 因子有效性 等研究结论指标**禁上前台**（AR-066 §一.2：研究结论不上前台；前台仅消费已落地策略的实际表现）

**反例 R2 自证**：ICIR 命中 1 ✓

### R-C2 · §3.2 补 OOS 封存 run 禁"验证通过"标签

**原文**：§3.2 禁输出清单无 OOS 封存相关条目。

**改后**（`docs/ui_design_baseline.md#L277`）：
> **R-C2 补**：OOS 封存 run（end_date > 2026-11-06）**禁「验证通过」标签**，界面须明示「含样本外封存区，数字仅供参考」；净值图封存段加视觉分隔（虚线 / 灰调 / 标签）（AR-066 §一.2 / 契约 §三）

**反例 R2 自证**：OOS 命中 1 ✓

### R-C3 · §3.2 补建议仓位禁上

**原文**：§3.2 禁输出无建议仓位条目。

**改后**（`docs/ui_design_baseline.md#L278`）：
> **R-C3 补**：**建议仓位禁上**（AR-066 §四.2：研究侧输出建议仓位属引导性，前台不得展示；前台仅显示实际持仓）

**反例 R2 自证**：建议仓位 命中 1 ✓

### R-C4 · §3.2 补今日研判三字段端点白名单排除

**原文**：§3.2 无今日研判字段端点白名单条目。

**改后**（`docs/ui_design_baseline.md#L279`）：
> **R-C4 补**：**今日研判 `position_advice` / `allow_action` / `forbid_action` 三字段端点白名单排除**（端点级屏蔽，非前端隐藏；AR-066 §四.2）

**grep 自证**：position_advice 命中 1 ✓

### R-C5 · §3.2 补入选依据维持 AR-046 禁令

**原文**：§3.2 无入选依据与 C-4 不混同条目。

**改后**（`docs/ui_design_baseline.md#L280`）：
> **R-C5 补**：因子类「入选依据」维持 AR-046 块 4 禁令（gate1 前留空 + caption 标注"未过 gate1，不展示"），**且与 C-4 条件命中事实卡不混同**（数据源不同：因子快照 vs 行情现算，见 §2.4）

**grep 自证**：入选依据 命中 1 ✓

### R-C6 · §3.3 补 Lightweight Charts/ag-Grid 点名禁用

**原文**：§3.3 仅写「唯一图表库 ECharts；其他图表库禁引入」——表格库 ag-Grid 不在覆盖范围内。

**改后**（`docs/ui_design_baseline.md#L293`）：
> **R-C6 补（点名）**：**Lightweight Charts / ag-Grid 禁用**——「其他图表库」涵盖不了表格库 ag-Grid，显式点名（AD-046 / AR-066 §七.1：表格用 AntD Table，图表用 ECharts，零例外）

**反例 R2 自证**：ag-Grid 命中 1 ✓

### R-C7 · 二选一消矛盾（数据页原称"图表质量台账"与 §3.2 "ETL 质量台账面板禁做面板"）

**派单原矛盾**：§2.3 数据页树行写「图表质量台账（禁导出前，见 §三.2 禁用清单）」，§3.2 写「ETL 质量台账面板（仅留痕，不做面板）」——两处同一禁令不同表述。

**二选一落定**：删数据页原称"图表质量台账"，统一改写为「运维台账」一处表述。改后全文**零"图表质量台账"字串**。

**改后 §2.3 数据页**（`docs/ui_design_baseline.md#L207`）：
> └── 运维台账（数据链 runlog / ETL 入库 / 同步状态）—— **R-C7 已落定**：仅操作留痕，不上页做面板；与 §三.2 禁令统一

**改后 §3.2 R-C7 条目**（`docs/ui_design_baseline.md#L281`）：
> **R-C7 改写**：数据页 §2.3 运维台账区块**仅操作留痕不上页做面板**；与本节「ETL 质量台账面板禁做面板」表述完全一致，消除原两处表述矛盾

**反例 R4 自证**：`图表质量台账` 字串 0 命中 ✓

---

## 三、取证目录清单（data/dsdev043/）

| 文件 | 内容 |
|---|---|
| `dev_round.txt` | `DEV-046`（自证未占用） |
| `R1.grep` | 空（0 命中） |
| `R1.result` | `R1A=0 R1B=0 result=PASS` |
| `R2.grep` | `ICIR/OOS/建议仓位/ag-Grid/position_advice/入选依据` 全文 grep 命中行（6 项全命中） |
| `R2.result` | `R2_total=4 result=PASS` |
| `R3.grep` | `--warn-orange` 全文 grep 行（含未接线标注 + BottomBar.tsx:59） |
| `R3.result` | `R3A=1 R3B=5 result=PASS` |
| `R4.grep` | 空（0 命中） |
| `R4.result` | `R4A=0 result=PASS` |

补充取证（不在 data 目录，现场可复现）：
- `npm run build` web/ EXIT=0（22.28s，无 TS 报错）
- `TopBar.css:10` 硬编码 `height:48px`（grep 可复现）
- `BottomBar.tsx:59` 四级告警色硬编码（grep 可复现）
- `StockDetailDrawer.tsx:40` `#c62828` 硬编码（grep 可复现）
- `useMessages.ts:17-20` 四级告警色字典（grep 可复现）
- git status 显示 `docs/ui_design_baseline.md` 为唯一本单目标改动（其他 `web/src/*.tsx` 改动为执行前遗留脏状态）

---

## 四、零改动声明（派单 §五 硬约束）

| 约束 | 执行结果 |
|---|---|
| 禁改 token 值（A 项架构裁定通过） | ✅ 1.1~1.6 全部色彩/尺寸/布局 token 值零改动 |
| 禁改六族划分 | ✅ Design Token 六族（色彩-语义/业务/图表 + 间距/字号/圆角/阴影/布局/断点）结构不变 |
| 禁动 B 项（C-4 条件命中事实卡） | ✅ §2.4 操作建议卡 + §3.2 建议价/止损/目标禁令零改动 |
| 禁改 `web/src/**` | ✅ 零 git 改动（遗留脏状态为执行前存量） |
| 禁改 `ui-prototype/**` | ✅ 零改动 |
| 禁动其他在办单文件 | ✅ 仅本派单 + 交付 + 台账（§五 明确台账属本单交付范围） |
| 禁 git commit | ✅ 本单零 commit |
| 禁造数 | ✅ 全文无任何业务数据示例 |

---

## 五、派单 R-A1 示例附 grep 实取

派单原文给的 R-A1 示例：「`--warn-*` 四色 → 未接线（BottomBar.tsx/StockDetailDrawer.tsx 硬编码）」。我改后文档每行列值直接写实取位置，而非抽象示例：

```
| `--warn-red`    | `#c62828` | `#c62828` | **未接线**：BottomBar.tsx:59 硬编码 `m.level==='red'?'#c62828':...`；StockDetailDrawer.tsx:40 硬编码 `color:'#c62828'`；useMessages.ts:17 硬编码 `red:'#c62828'` |
| `--warn-orange` | `#e67e22` | `#e67e22` | **未接线**：BottomBar.tsx:59 硬编码 `m.level==='orange'?'#e67e22':...`；useMessages.ts:18 硬编码 `orange:'#e67e22'`；TradingChart.tsx:38 MA10 硬编码 `'#e67e22'` |
```

所有硬编码位置均来自本次实际 grep 结果（派单示例仅给方向，本交付件给实取行号，便于粗评复核）。

---

## 六、交付件自检清单（粗评可用）

- [x] 三必答完整（答 1 本单执行内容 / 答 2 10 条逐条落位 / 答 3 反例 R1~R4 实测）
- [x] R-A1 消费状态双标（§1.1~§1.6 全表 + §四各表）
- [x] R-A2 退役措辞改写（§1.2 注 + §五退役判据）
- [x] R-A3 topbar-height 48px 架构裁定口径
- [x] R-C1 IC/ICIR/t/门槛/通过率/因子有效性禁上前台
- [x] R-C2 OOS 封存 run 禁"验证通过"标签
- [x] R-C3 建议仓位禁上
- [x] R-C4 position_advice/allow_action/forbid_action 端点白名单排除
- [x] R-C5 入选依据维持 AR-046 禁令 + 与 C-4 不混同
- [x] R-C6 Lightweight Charts/ag-Grid 点名禁用
- [x] R-C7 二选一消矛盾（0 处图表质量台账）
- [x] 反例 R1~R4 全 PASS（实测 + 证据文件）
- [x] B 项零改动
- [x] token 值零改动
- [x] web/src 零改动
- [x] ui-prototype 零改动
- [x] 取 DEV-046（grep 自证未占用）
- [x] 取证目录 data/dsdev043/ 完整（不入 git）
- [x] npm build 通过 EXIT=0

---

*交付件 · DS-DEV-043 · DEV-046 · 2026-12-01 · 待架构粗评（DS-QA-164）· 基线 v2*
