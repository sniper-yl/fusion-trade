# 交付：DS-DEV-314 · 信号台账展示放开两列 + 全景页边界文案更正 · 开发

> **单号**：DS-DEV-314（索引 #641）｜**角色**：开发（DEV）｜**线**：系统线 DS-\*
> **派单**：`流转/派单-DS-DEV-314-信号台账放开两列与全景页文案-开发.md`（PM-1508 落盘 / PM-1516 补发提示词）
> **交付时间**：2026-12-22 18:2x｜**基线**：`1244466`（按派单 R7 注记 PM-1516；工作区前端三文件交付前干净）
> **R11**：适用，预取 DS-QA-332；结案预取 ≥PM-1520（按「台账最大 PM 号 +1」取）
> **回执**：`orchestrator/v1/sessions/dev/DONE_DS-DEV-314.md`（stage = board 当前阶段 `check`）

---

## §一 改了什么（仅派单允许面 · 3 文件）

| # | 文件 | 改动 | 依据 |
|---|---|---|---|
| 1 | `web/src/api.ts:325` | 注释更正：从「R-C1 禁展示 confidence/trigger_factor/position_suggestion」改为「DS-DEV-314 起放开展示 confidence/trigger_factor；操作建议列仍禁展示」 | §三-A4 |
| 2 | `web/src/components/BacktestView.tsx:451-466` | 信号台账由 8 列扩到 **10 列**：在「方向」后插入 `置信度`（`confidence`，0–1 转为百分比）与 `触发因子`（`trigger_factor` 原样字符串），列序 = 日期/代码名称/方向/置信度/触发因子/依据批次/信号价/现价/5日收益/结果；顶部注释同步更新 | §三-A1/A2 |
| 3 | `web/src/copy.ts:303` | `PANORAMA.boundary` 去掉「；不展示 IC/门槛/通过率等研究结论」一句，其余文案不变：`本页不输出 score/rank/信号方向/买卖指令。` | §三-A3 |

**没改（明确声明）**：
- 后端接口零改动（`web/server.py` 未动；`confidence`/`trigger_factor` 均来自既有 `/api/signals` 返回字段）；
- `position_suggestion` **未加入任何表格列**、展示层零引用（见 §三 R2）；
- 其他页面文案、其他组件、数据口径零改动；
- 无新增依赖、无版本号变更。

---

## §二 代码事实（交付时实测）

| 项 | 实测 |
|---|---|
| API 字段现状 | `web/src/api.ts:334` 类型已含 `confidence: number | null; trigger_factor: string | null; position_suggestion: number | null`（本单未改类型，仅改注释） |
| 服务端字段 | `web/server.py:1000-1020` `/api/signals` 返回 `confidence`（0–1 浮点，实测 min 0.0 / max 1.0 / 765 行全非空）与 `trigger_factor`（字符串，实测 `score_threshold` / `no_threshold`）——**无需后端改动** |
| 列变化 | 8 → 10；新增两列 dataIndex 直接取自 `filteredSignals` 既有项，无二次请求 |
| 类型检查 | `tsc --noEmit` **rc=0** |
| 构建 | `vite build --outDir /tmp/dsdev314_dist --emptyOutDir` **rc=0**（22–24s，即“独立目录构建”；未在主仓 `web/dist/` 直接 build） |

---

## §三 验收门槛逐条

### §三-A 正向门槛

- [x] **A1** 新增展示 `confidence`、`trigger_factor` 两列，数据来自既有 API 字段，不新增后端接口 —— `BacktestView.tsx:464-465` 两列 dataIndex 分别为 `confidence` / `trigger_factor`；`api.ts` 类型/接口零改动。
- [x] **A2** `position_suggestion` 不展示 —— 展示层 grep 0（见 R2）。
- [x] **A3** `copy.ts` 第 303 行去掉「不展示 IC/门槛/通过率等研究结论」一句，其余文案不变 —— diff 单行替换，前半句保留。
- [x] **A4** `api.ts` 第 325 行注释同步更正 —— 不再声称这两列不展示。

### §三-B 反例门槛

| # | 反例输入 | 实测 | 判定 |
|---|---|---|---|
| R1 | `confidence` / `trigger_factor` 为 null/空 | 渲染表达式实测：`confidence=null` → `—`（DSH 占位），`confidence=0.87` → `87.0%`；`trigger_factor=null` → `—`，字符串原样输出。无 `NaN`、无异常（`Number(null)` 分支被 `v != null` 拦住，不会走到 `toFixed`） | ✅ |
| R2 | 仍尝试读取 `position_suggestion` | `grep -rn position_suggestion web/src/components web/src/views` = **0 命中**；表格 10 列 dataIndex 中无该字段。API 类型声明仍保留该字段（后端契约需要，非展示） | ✅ |
| R3 | `copy.ts` 文案变更后 | `grep -rn "不展示 IC/门槛/通过率" web/src` = **0**；构建产物 `/tmp/dsdev314_dist/assets/index-*.js` 该句 = **0**；`git diff -- web/src` 仅 3 文件 / +5 −3，无意外改动 | ✅（全仓范围说明见 §六-1） |

### §三-C 回归

- [x] `npm run build` 等价链路成功（`tsc --noEmit` rc=0 + `vite build` rc=0），**输出到 `/tmp/dsdev314_dist`**，未覆盖现网 `web/dist/`。
- [x] 既有测试无新增失败：本单零 Python 代码改动，`tests/` 不受影响；前端无测试脚本（`web/package.json` 仅 dev/build/preview），以 `tsc --noEmit` 为类型回归门。
- [x] 产物检查：`/tmp/dsdev314_dist/assets/index-BvC9ndmI.js`（2,349,557 B）+ `index-zyhyE8xQ.css`（18,567 B）；bundle 内含「置信度」「触发因子」两列标题。

---

## §三-D 三必答

1. **数据口径声明**：本单为**纯前端展示改动**，未动任何数据清洗、填充、复权口径；`confidence` / `trigger_factor` 字段本身与后端写入口径零改动；零写库（全程未连生产库写模式）。
2. **指标来源声明**：本单**未动任何指标计算**。两列数据直接取自既有 `/api/signals` 返回字段（`confidence` 仅做 ×100 显示格式化，`trigger_factor` 原样渲染），盘后/实时双管线零改动，不涉 R4。
3. **未成交/未执行记录**：**不适用** —— 本单为前端台账展示与文案改动，不含选股、下单、撮合、成交回放环节，无「信号触发但未成交」对象。

---

## §四 结论自述（非 gate 判定）

| 栏 | 自述 |
|---|---|
| A1–A4 | 4/4 通过 |
| R1–R3 | 3/3 实测通过 |
| 构建 | `tsc --noEmit` rc=0；`vite build`（独立目录）rc=0 |
| 改动范围 | 仅 api.ts / BacktestView.tsx / copy.ts 三文件；+5 −3 |
| 零越权 | 未改后端/数据口径/其他页面；未 `git add .`/`-A`；未 commit/push |

**最终分档由 R11（DS-QA-332）独立复核裁定**；开发不自判 PASS。

---

## §五 MD5 表

| 文件 | 路径 | MD5 |
|---|---|---|
| `api.ts`（改后） | `web/src/api.ts` | `0391d5ab99d7d5e8d7317153876408e5` |
| `BacktestView.tsx`（改后） | `web/src/components/BacktestView.tsx` | `58a42772e750b7889bc0b88b8afb5ace` |
| `copy.ts`（改后） | `web/src/copy.ts` | `9e85f44c2a3b33454fcfef5bc3f08a65` |
| patch | `虚拟团队/流转/patch-DS-DEV-314-信号台账放开两列与全景页文案-开发.patch` | `138de33c81ab9e74621054ef9906a94b`（48 行） |
| 构建产物 | `/tmp/dsdev314_dist/assets/index-BvC9ndmI.js` | （取证用，结案同批删） |

**patch 口径**：`git diff -- web/src/api.ts web/src/components/BacktestView.tsx web/src/copy.ts` 导出；`git apply --check` 于交付基线 rc=0（工作区即其终态，反向 check rc=0 可验）。

---

## §六 如实登记（自曝项 / 边界说明）

1. **R3 的「全仓零命中」按代码域成立，治理文档仍有 6 处引用**：`grep -rn "不展示 IC/门槛/通过率"` 全仓 6 命中，全部在 `虚拟团队/05-台账.md`（1）、`流转/00-任务闭环索引.md`（1）、`派单-DS-DEV-314-*.md`（4）——均为规则/历史记录对本句的引用，**不属于前端文案、不得改写**（台账/索引属 PM 领域，派单文件执行者一字不能改）。代码域（`web/src`）与构建产物均 0。
2. **R2 的「接口无该字段」按字面未满足**：`api.ts` 类型仍声明 `position_suggestion`（后端 `/api/signals` 实际返回该字段）。本单只按用户拍板「展示取②」执行：**不展示**该列；从 API 类型中删字段属后端契约变更，超出派单「不改后端接口」范围，未做。若 R11 认为须连类型一起删，请 PM 另派后端契约单。
3. **`confidence` 渲染口径**：数据库为 0–1 浮点（实测 max=1.0、765 行非空），前端按 `×100` 保留 1 位小数显示为百分比（`100.0%`），非 0–100 整数口径。若产品要求显示「0.98」这类原值，可在 R11 提出后调整。
4. **卡片当前阶段为 `check`**（`board` 实测），故回执 front-matter `stage: check`；若 PM 先登记「执行中」推进到 `dev`，以 PM 推进后的 board 为准（本回执按投递时点取）。
5. **构建未在 PM 主仓直接执行**：`vite build --outDir /tmp/dsdev314_dist`；`web/dist/` 现网产物未触碰（mtime 未变）。

---

## §七 Git 结案提交锁定（引用派单 §十，附实际边界）

- 归属线：系统线 DS-\*，PM 结案提交；
- 本单结案 commit 应只含：`web/src/api.ts`、`web/src/components/BacktestView.tsx`、`web/src/copy.ts` + 本交付件 + patch + 粗评/复核件；
- **不得纳入**本会话之外的在途改动（`src/factors/*` 等 DS-DEV-353 域、`orchestrator/v1/*` 等 DS-DEV-354/355 域）。

---

*开发 · 2026-12-22 · DS-DEV-314 交付（信号台账 8→10 列 + 全景页边界文案）· 零写库 · R3 未消耗 · 未 commit/push*