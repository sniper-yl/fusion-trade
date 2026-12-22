# 派单：DS-QA-332 · DS-DEV-314 信号台账展示放开两列 + 全景页边界文案 · R11 独立复核

> **单号**：DS-QA-332　**复核对象**：DS-DEV-314（索引 #641，状态「待复核」）
> **派发角色**：PM（台账 PM-1533）　**承接角色**：测试/质量　**性质**：R11 独立复核（**前端展示改动**）
> **独立性要求（R11）**：独立会话产出，不采信开发 / PM 自述；所有数字独立重跑或独立探针，附可复跑命令与输出。
> **被复核交付**：`流转/交付-DS-DEV-314-信号台账放开两列与全景页文案-开发.md`（9093B，mtime 2026-12-22 18:30:31）
> **patch**：`流转/patch-DS-DEV-314-信号台账放开两列与全景页文案-开发.patch`（3212B / 48 行，**MD5 `138de33c81ab9e74621054ef9906a94b`**，3 文件 = 3 改，+5 −3）
> **PM 粗评**：`流转/粗评-DS-DEV-314-信号台账放开两列与全景页文案-PM.md`（PM-1533，PASS，**非独立复核**）
> **基线 commit**：`1244466`（工作区前端三文件含本单改动，未提交）
> **回执**：开发侧 `orchestrator/v1/state/receipts/DONE_DS-DEV-314.md`（`stage: check` / `role: dev`，已由管道收取）
> **提示词**：见会话正文（`📌 提示词见会话正文`）

---

## §一 复核对象（3 文件，严格无第四文件）

| # | 文件 | 改动 |
|---|---|---|
| 1 | `web/src/api.ts` | 第 **325** 行注释：原「R-C1 禁展示 confidence/trigger_factor/position_suggestion」→「DS-DEV-314 起放开展示 confidence/trigger_factor；操作建议列仍禁展示」。**类型/接口零改动**（`position_suggestion` 类型声明保留，属后端契约） |
| 2 | `web/src/components/BacktestView.tsx` | 第 **451** 行注释更新为「10 列」；第 **464-465** 行新增两列：`置信度`（`confidence`，0–1→百分比）/`触发因子`（`trigger_factor`，原样字符串）；列序 日期/代码名称/方向/置信度/触发因子/依据批次/信号价/现价/5日收益/结果 |
| 3 | `web/src/copy.ts` | 第 **303** 行 `boundary` 去掉「；不展示 IC/门槛/通过率等研究结论」一句，前半句「本页不输出 score/rank/信号方向/买卖指令。」原样保留 |

**依据**：用户 2026-12-13 拍板「展示放开取②」（只放开 `confidence` / `trigger_factor`，`position_suggestion` 继续不展示）；索引 #641 备注 + 台账 PM-1342/PM-1508/PM-1516。

---

## §二 复评判据（B1–B6，逐项独立实测）

> PM 已在粗评 §三～§五 给出实测值，**QA 须独立重跑，不得引用 PM 数字**。标「**必做**」者为本单验收核心。

1. **B1 范围零越界（必做）**：`git diff --stat -- web/src` 必须 = **3 文件 / +5 −3**；`git status --short -- web/src` 仅这三文件 `M`，无未跟踪；`git ls-files --others --exclude-standard -- web/src` 为空。任何第四文件、任何后端/数据口径改动 = FAIL。
2. **B2 展示层边界（必做）**：`confidence` / `trigger_factor` 的 `dataIndex` 直取既有 `/api/signals` 字段，无新增接口、无 mock、无写库；`grep -rn position_suggestion web/src` 在**展示层**（`components/` `views/`）必须 0 命中（`api.ts:334` 类型声明允许，属后端契约）。放开 `position_suggestion` = FAIL。
3. **B3 反例 R1–R3 独立重做**：
   - R1：`confidence`/`trigger_factor` 为 null/空 → 渲染 `DSH` 占位，不得出现 `NaN` / `undefined` / 空白破格（核 render 分支：`v != null ? (Number(v)*100).toFixed(1)+'%' : DSH`；`v ?? DSH`）。
   - R2：展示层 `position_suggestion` 零命中（同 B2）。
   - R3：`grep -rn '不展示 IC' web/src` = 0；构建产物 grep = 0；治理文档（台账/索引/派单）中的历史引用**不得改写**、不判 FAIL。
4. **B4 构建复现（必做）**：`cd web && ./node_modules/.bin/tsc --noEmit` **rc=0**；`./node_modules/.bin/vite build --outDir <独立目录> --emptyOutDir` **rc=0**（**禁在 PM 主仓直接 `npm run build`**，会覆盖现网 `web/dist/`）；产物 `index-BvC9ndmI.js` 2,349,557B + `index-zyhyE8xQ.css` 18,567B，**哈希须与交付件一致**；`web/dist/` mtime 须保持 **2026-12-19 01:45** 未变。
5. **B5 文案与注释逐字核**：`copy.ts:303` 新文案 = `本页不输出 score/rank/信号方向/买卖指令。`（逐字）；`api.ts:325` 注释逐字核对；两处之外无文案漂移。
6. **B6 三必答 + 红线**：`sign_gate.validate_deliverable(role="DEV")` = **True**；交付件 §三-D 三必答在位且非空；无 `data/` 写入、无后端接口/字段契约改动、无复权/口径改动、无 `git add .`/`-A`；R11.1 时效链（交付件 mtime 18:30:31 晚于 patch 18:27:08、粗评 19:2x、本派单）。

---

## §三 交付物

1. **复核报告**：`虚拟团队/流转/复核报告-DS-QA-332-独立复核-DS-DEV-314信号台账展示放开-测试质量.md`（B1–B6 逐条实测 + 命令/输出）。
2. **回执双件（R7 补正）**：
   - `orchestrator/v1/sessions/qa/DONE_DS-QA-332.md`（`task_id: DS-QA-332` / `stage: check` / `role: qa`）——本复核单卡片在 check 态。
   - `orchestrator/v1/sessions/qa/DONE_DS-DEV-314.md`（`task_id: DS-DEV-314` / `stage: test` / `role: qa`）——**被复核单 DS-DEV-314 卡片在 test 态**，`PENDING_DS-DEV-314.md` 已投在 `sessions/qa/`。
3. **取证**：`data/dsqa332/`（或 `/tmp/dsqa332/`；`data/` 禁入库，结案同批清理）。
4. **台账取号**：QA 段实际水位取下一个可用号（当前最大 **QA-337**，本单取 **QA-332** 前须 grep 确认未被占用）。

---

## §四 禁止事项

- ❌ 改索引 / 台账 / 交付件正文 / 粗评件（本单只读）；不判 gate、不签字、不结案。
- ❌ 写库、`sudo`、`git add .` / `-A`、碰 `data/fusiontrader.db` / 分钟线库。
- ❌ 在 PM 主仓直接 `npm run build`（覆盖现网）；构建只能 `--outDir` 独立目录。
- ❌ 改写治理文档中「不展示 IC/门槛/通过率」的历史引用（属 PM 领域规则/记录）。

---

## §五 零越权边界

只读代码 + 独立构建取证；不改任何被复核文件。发现 FAIL 只写报告 + 回执，不自行修代码。

---

## §六 结论分档

- **PASS**：B1–B6 全过。
- **PASS_WITH_CAVEAT**：核心全过，仅登记观察项（如 `confidence` 百分比呈现口径、`position_suggestion` 类型保留）。
- **FAIL**：范围越界 / 放开 `position_suggestion` / 文案遗漏 / 构建失败 / 展示层 null 报错。

---

## §七 依据

用户 2026-12-13 拍板（PM-1342）；派单 `派单-DS-DEV-314-信号台账放开两列与全景页文案-开发.md`；PM 粗评 PM-1533；`纲领/04-红线与约束.md` R1/R3/R7/R11/R12；`纲领/05-公共条款.md` §一/§四。

---

## §八 Git 结案提交锁定（派单时预填）

### ① 归属线
| 项 | 内容 |
|---|---|
| 线别 | ☑ 协调线（结案人=PM） |
| 判定依据 | 系统线 DS-\*，交付物为 web 前端代码 + 文档 |

### ② 预取编号
| 项 | 值 |
|---|---|
| 结案评审回合 | **≥PM-1534**（按台账实际水位取，粗评回合 PM-1533 之后；交付件原写 ≥PM-1520 已按实际水位校正） |
| R11 单号 | **DS-QA-332**（本单） |

### ③ 结案判据
- 本报告 PASS / PASS_WITH_CAVEAT；B1–B6 逐条有据；双回执到账。
- 结案后由 PM 点名 `git add` 三文件（`web/src/api.ts`、`web/src/components/BacktestView.tsx`、`web/src/copy.ts`）+ 交付/粗评/复核/patch 文档。

### ④ 交付物文件边界
`web/src/api.ts`、`web/src/components/BacktestView.tsx`、`web/src/copy.ts`（代码）；`流转/交付-DS-DEV-314-*.md`、`流转/粗评-DS-DEV-314-*-PM.md`、`流转/patch-DS-DEV-314-*.patch`、`流转/派单-DS-QA-332-*.md`、`流转/复核报告-DS-QA-332-*.md`（文档）。**禁碰** `web/dist/`、`data/`、后端。

---

> **【PM-1543 R7 更正 · 取号口径】** 本派单 §三-4 原文写「台账取号 → QA-332（已核未用）」**不成立**：台账第 83702 行「回合 QA-332」已被 DS-QA-333 报告占用。实际取号：前版报告实取 **QA-338**，更正版另取 **QA-339**（`grep -c "回合 QA-339" 虚拟团队/05-台账.md` = 0，未被占用）。今后取号一律按「台账最大回合号 + 1 且 grep 复查未被占用」，不采信派单内的预取号。依据：`复核报告-DS-QA-332-…-更正版.md` §六 O-3。
