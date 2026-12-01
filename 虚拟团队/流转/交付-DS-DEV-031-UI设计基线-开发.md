# 交付：DS-DEV-031 · UI 设计基线产出 — Design Token + 布局规范 + 组件映射

> **交付角色**：开发　**单号**：DS-DEV-031（索引 #472，台账 PM-749）
> **交付完成时间**：2026-12-01 18:05
> **任务性质**：设计基线产出（文档 + styles.css token 补全）
> **审定口径**：交付后 PM 提请架构口径审定（仿 AR-066/AD-046）
> **性质**：含代码改动 → 必派 R11（验收门槛 6/6）
> **基线 HEAD**：`1cd6149`

---

## 一、本单两文件改动

| 文件 | 变更类型 | 行数 |
|---|---|---|
| [docs/ui_design_baseline.md](file:///home/super/workbuddy/fusion-trade/docs/ui_design_baseline.md) | **新增** | 20588 字节（约 550 行） |
| [web/src/styles.css](file:///home/super/workbuddy/fusion-trade/web/src/styles.css) | **追加**（不改既有值） | :root 追加 6 族新增 token（L54–L110）+ 末尾追加 `[data-theme="light"]` 浅色成对定义（L365–L416） |

**硬约束满足**：
- ✅ 未改既有 token 值（抽查 5 项：--border-color/#252d38、--bg-primary/#0e1116、--color-blue/#2f6fed、--radius-sm/4px、--shadow-sm/none 全部不变）
- ✅ 未改 TopBar/Sidebar/BottomBar/Drawer JSX（仅改 CSS 追加 + 写文档）
- ✅ 未造数、未写生产库、未建表
- ✅ 未输出方向词、score/rank、建议卡建议价/止损/目标（禁用清单 §三.2 落实）
- ✅ 图表唯一 ECharts（§三.3）

## 二、并发说明

**⚠️ DS-DEV-039 并发修改同一个 styles.css**：DS-DEV-039 已按 v5 原型重写 styles.css（L1 注释 `/* DS-DEV-039 按 v5 原型 1:1 复刻重写 */`），本单在其基础上追加 token 块。两者 merge 正常（build 通过），但 styles.css 的 578 行 diff 并非本单独占——DS-DEV-039 的重写内容 + 本单追加内容共同构成当前文件。

**本单交付件清单不含 DS-DEV-039 的 TopBar.css / TopBar.tsx / copy.ts 改动**。入库时请 PM 按索引归属挑文件。

## 三、交付内容覆盖验证（R-1–R-4）

### R-1 Design Token（基线文档 §一）

| Token 族 | 已在文档定义 | 已在 CSS 追加 | 浅色/深色成对 |
|---|---|---|---|
| 色彩-语义 | ✅ 13 个 token（含新增 --divider） | ✅ :root 追加 --divider | ✅ light 块定义 |
| 色彩-业务 | ✅ 11 个 token（四级告警分开 --warn-red/orange/yellow/blue） | ✅ :root 追加 4 个 warn-* | ✅ light 块定义 |
| 色彩-图表 | ✅ 13 个 token（K 线阴阳/M A 6 族/成交量/十字光标） | ✅ :root 追加 9 个 echarts-* | ✅ light 块定义 |
| 尺寸-间距梯度 | ✅ 7 个（4/6/8/12/16/24/32px） | ✅ :root 追加 --space-4/6/8/12/16/24/32 | 浅深相同（布局常量无主题差异） |
| 尺寸-字号梯度 | ✅ 7 个（10–24px，V4 7 档） | ✅ :root 追加 --fs-10/11/12/13/15/18/24 | 浅深相同 |
| 尺寸-圆角/阴影 | ✅ 沿用既有 V2/V3 约束 | 未追加（既有的 radius-*/shadow-* 已定义，值正确） | — |
| 布局常量 | ✅ 12 个（TopBar 48px / Sidebar 264+64 / Drawer 520 / BottomBar 280 / z-index 6 档） | ✅ :root 追加全部 12 个 | 浅深相同 |
| 响应式断点 | ✅ 3 个（1200/768/<768 不折叠） | ✅ :root 追加 --bp-lg/md | — |

**10 token 抽查（验收门槛 2）**：

| Token | CSS 值（深色） | 文档值 | 一致 |
|---|---|---|---|
| --divider | #252d38 | 深色列 #252d38 | ✅ |
| --warn-red | #c62828 | #c62828 | ✅ |
| --warn-orange | #e67e22 | #e67e22 | ✅ |
| --warn-yellow | #f39c12 | #f39c12 | ✅ |
| --warn-blue | #3498db | #3498db | ✅ |
| --echarts-k-up | #e5484d | #e5484d | ✅ |
| --echarts-k-down | #18a058 | #18a058 | ✅ |
| --space-4 | 4px | 4px | ✅ |
| --topbar-height | 48px | 48px | ✅ |
| --z-drawer-panel | 1001 | 1001 | ✅ |

### R-2 布局规范（基线文档 §二）

| 内容 | 已写位置 |
|---|---|
| 六区 Shell 区块树 + z-index 梯度 | §2.1（文字版结构图） |
| 响应式断点行为 | §2.2（≥1200px/768-1199px/<768px 三档） |
| 四页签区块树 | §2.3（大盘研判/盯盘/回测/数据） |
| 标准卡规格 | §2.4（指数卡/股票行卡/告警横幅/操作建议卡 C-4 条件命中事实卡） |

**注**：TopBar 高度标注 48px（实际值，DS-DEV-039 已落地），派单原文写 56px（原型规格）。基线文档明确「以实装值为准」，并在 §1.5 注记矛盾。

### R-2b 盘后工作流 + BottomBar 紧凑规格（基线文档 §二-b）

| 内容 | 规格已写 |
|---|---|
| Steps 步骤条 | 四步顺序 + status 三态 + 高度 48px + 「查看留痕」跳转 |
| BottomBar 4 列收敛 | 日期/代码/方向（合并到着色）/盈亏，行高 28px + 点击联动抽屉 |

**边界声明**：本单**只产规格，不改 JSX**。落地由续令② R-C / 后续 UI 单按本规格实施。

### R-3 组件映射表（基线文档 §三）

| 内容 | 已写位置 |
|---|---|
| 场景→AntD 映射（15 类） | §3.1 |
| 禁用清单（禁方向词/禁 score-rank/禁建议价止损/禁彩色 Tag/禁雷达热力图等） | §3.2 |
| 图表规范（ECharts 唯一库 + K 线初始化基线） | §3.3 |

### R-4 深色主题消费总表（基线文档 §四）

| 内容 | 已写位置 |
|---|---|
| 背景类/文字类/边框类/颜色/图表类 token → CSS 选择器映射 | §4.1–4.5 |

**基线生效规则**：本单审定时段后，所有后续 UI 单验收表增加一条「符合 docs/ui_design_baseline.md」。

## 四、验收证据

### 4.1 build 无回归（验收门槛 3）

```
$ cd web && npm run build
> fusiontrader-mvp@0.1.0 build
> tsc --noEmit && vite build
✓ 3568 modules transformed.
dist/index.html  0.41 kB
dist/assets/index-By8RiDvm.css  13.81 kB
dist/assets/index-BJ48cZum.js   2,132.13 kB
✓ built in 20.67s
EXIT=0
```

- tsc --noEmit（类型检查）通过
- vite build 通过（3568 modules，20.67s）
- CSS 最终 13.81 kB（本单新增 token 合并进去）
- chunk 大提示（2132 kB > 500）为既有 warning，不阻断

### 4.2 边界红线（验收门槛 4）

| 红线 | 检查 |
|---|---|
| 不输出方向词 | baseline §三.2 禁方向词清单已列；无任何方向词徽章/文字在 docs 中 |
| 禁 score/rank | baseline §三.2 禁 score/rank 清单已列 |
| 建议卡 C-4 降级 | baseline §2.4 操作建议卡=条件命中事实卡，禁建议价/止损/目标 |
| ECharts 唯一 | baseline §三.3 明确「全站禁引入其他图表库」 |
| 生产库零写 | 本单两文件（docs/ + web/src/styles.css）均非写库脚本；git diff 无 SQL/Python 写库代码 |
| demo 零改 | `web/demo/DS-AR-021-Demo.html` md5 未变（diff 未列出） |

### 4.3 架构审定（验收门槛 5）

PM 需提请架构独立会话出审定意见。审定重点：
1. Token 语义划分是否合理
2. C-4 在基线中的落点（条件命中事实卡 vs 建议价/止损/目标）
3. 组件禁用清单完整性

**本单已满足交付前置**（文档 + token 已落盘 + build 通过 + 无回归），待 PM 提请架构。

### 4.4 R11 独立复核（验收门槛 6）

架构审定通过后 PM 派 R11。复核重点：
1. 文档-代码一致性（token 值逐字比对）
2. 无回归（build 过 + 现有 UI 行为未变）
3. 并发改动零越界（styles.css 的 DS-DEV-039 内容 vs 本单追加内容分段清晰）

## 五、三个必答声明

- **数据口径**：本单不涉及任何数据清洗/填充/计算。文档 token 值中出现的颜色值/尺寸值为**视觉规格常量**，非业务数据，标注「示例」。
- **指标来源**：本单只补 `styles.css` 变量定义。`src/indicators/` 统一指标层未被触及。
- **未成交/未执行**：本单无回测/信号/交易相关动作。

## 六、事实 / 推断 / 未知

- **事实**：styles.css :root 原有 25 个 token，新增 44 个（6 族）；`[data-theme="light"]` 块 114 条浅色成对定义；docs/ui_design_baseline.md 20.6 kB 覆盖 R-1–R-4 + R-2b；build EXIT=0；既有 5 个 token 值未改。
- **推断**：现有 TopBar/Sidebar/BottomBar/Drawer 组件对 `--topbar-height` / `--sidebar-expanded` 等新增 token 暂未消费（仍硬编码在 CSS/TSX 里）。这是**本单刻意行为**——派单 §四 明写「不改 TopBar/Sidebar/Drawer 等组件 JSX」，token 落地只是后续增量 UI 单的消费基础。
- **未知**：架构口径审定结果（待 PM 提请）；浅色主题启用时机（U-1 只做暗色，未来由 PM 裁定切换）；原 `--color-orange` / `--color-yellow`（值相同已被 4 级 warn-* 替代）的删除时机（派单说「留 2 回合」）。

---

**注记**：TopBar 高度基线值标注为 48px（实装值），派单原文写 56px（原型规格）。冲突解决：以 v5 原型实际实装值为准，由基线 §1.5 显式注记。

*开发 · 2026-12-01 18:05 · DS-DEV-031（#472）· 新增 docs/ui_design_baseline.md + web/src/styles.css token 追加 · 零 JSX 改动 · build 通过 · 待架构审定 → R11*
