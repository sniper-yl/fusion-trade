# 派单：DS-QA-336 · DS-DEV-355 自流转收尾卫生（bridge 出库 + 派单 SOP 补建卡） · R11 独立复核

> **单号**：DS-QA-336　**索引**：#687　**复核对象**：DS-DEV-355（索引 #686，状态「待复核」）
> **派发角色**：PM（台账 PM-1534）　**承接角色**：测试/质量　**性质**：R11 独立复核（**配置 + 文档 + 仓库索引卫生**）
> **独立性要求（R11）**：独立会话产出，不采信开发 / PM 自述；所有数字独立重跑或独立探针，附可复跑命令与原始输出。
> **被复核交付**：`流转/交付-DS-DEV-355-自流转收尾卫生bridge出库与派单SOP补建卡-开发.md`（26,842 B，mtime 2026-12-22 18:11，**MD5 `c65b29f59a689bcc7c1d2ecf25a0d05e`**）
> **patch**：`流转/patch-DS-DEV-355-自流转收尾卫生bridge出库与派单SOP补建卡-开发.patch`（1854 行 / 233,891 B，mtime 15:52，**MD5 `4cba5143c2da239fbef4bfbde8f99fc0`**）
> **PM 粗评**：`流转/粗评-DS-DEV-355-自流转收尾卫生bridge出库与派单SOP补建卡-PM.md`（PM-1534，**PASS，非独立复核**）
> **基线**：派单记 `706d258`；patch 重出基于 `ac18086`（PM-1518）；交付件返工于 PM-1522（仅补三必答字段名）
> **开发回执**：`orchestrator/v1/state/receipts/DONE_DS-DEV-355_20261222101503.md`（10:15:03Z 由 `v1bridge.collect` 收取归档，`stage: dev` / `role: dev`，已核对与交付件同 MD5）
> **提示词**：见会话正文（`📌 提示词见会话正文`）

---

## §一 复核对象（patch 20 文件 = 17 D + 3 M，严格无第 21 文件）

| # | 文件 | 改动 |
|---|---|---|
| 1 | `orchestrator/v1/state/bridge/recon/*.md`（14 个）+ `out/*.md`（3 个） | `git rm --cached` 出库（patch 中 17 个 `+++ /dev/null`）；**磁盘文件必须全部保留**（`heartbeat.json` / `watchdog_state.json` 与 17 个 `.md` 共 19 文件） |
| 2 | `.gitignore` | `:43-44` 新增 `orchestrator/v1/state/bridge/` 整目录规则（+2 行含注释），原两行 heartbeat/watchdog 规则保留不动 |
| 3 | `orchestrator/v1/config/versioning_policy.md` | §2 类别 B 删 2 行 recon/out 条目，增整目录规则行（A6 同步） |
| 4 | `scripts/dispatch_template.md` | 末尾新增 §十一「派单三步 + 三条验证 + 不建卡后果 + ④ 回执落点」（+30 行，既有 §零~§十 一字未改） |

**依据**：派单 `派单-DS-DEV-355-…开发.md`（PM-1517 派发，R7 更正注记 PM-1518 / PM-1522）；索引 #686 备注；台账 PM-1517/1518/1519/1522/1531/1532/1534。

---

## §二 复评判据（B1–B6，逐项独立实测）

> PM 粗评已给出实测值，**QA 须独立重跑，不得引用 PM 数字**。标「**必做**」者为本单验收核心。

1. **B1 范围零越界（必做）**：`grep "^diff --git" <patch> | wc -l` = **20**，`grep -c "^+++ /dev/null"` = **17**；`git apply --cached --stat <patch>` 仅上述 20 文件；无任何 `.py` / `data/` / 生产库 / 其他 `流转/` 文件改动；无 `git add .` / `-A` 痕迹。
2. **B2 A1–A3 出库与磁盘保留 + 污染探针（必做）**：**不得在 PM 主仓直接 apply**（并行在办单 staged/工作区活跃）。须在 `/tmp` 独立 worktree（基于 `ac18086` 或当前 HEAD 干净树）实跑 `git apply --cached <patch>`，然后独立核验：① `git ls-files orchestrator/v1/state/bridge/` = **0**；② `find orchestrator/v1/state/bridge -type f | wc -l` = **19**（17 `.md` + `heartbeat.json` + `watchdog_state.json`），逐个核对 17 个 `.md` 未丢；③ `git status --porcelain` 不出现任何 `orchestrator/v1/state/bridge/` 条目（整目录 ignore 生效，`git check-ignore -v` 命中 `orchestrator/v1/state/bridge/`）；④ 独立建/删一只探针文件两次 `git status` 取证（对应交付件 §五 A3）。**另验反例**：在同树跑 `git apply --index <patch>` 或裸 `git apply` 会误删磁盘 bridge 文件（交付件 §8.2 声称），核实该风险陈述属实与否并登记。
3. **B3 A4–A6 回归与只增核对（必做）**：`.venv/bin/python -m pytest orchestrator/v1/tests/test_m6_346.py -q` = **14 passed, 75 subtests passed**；`git diff <patch 中 dispatch_template.md 段>` 只增不删（+30 行，既有 §零~§十 零删除）；`versioning_policy.md` 与 `.gitignore` 规则一致、无残留冲突条目。
4. **B4 交付件 R1–R7 反例门槛独立复验**：逐条核对交付件 §三 R1–R7 的判据与命令输出，重点核 `close_release.py` tracked 核对不受影响、`LEAK_BRIDGE`（`tests/test_m6_346.py:31-35`）所引 3 个 bridge 路径磁盘仍在、`orchestrator/v1/*.py` + `adapters/*` 对 `state/bridge` 零代码依赖（B2 已实测时可直接引用自己的探针输出）。
5. **B5 三必答 + MD5 + 时序链**：`sign_gate.validate_deliverable(role="DEV")` = **True**；三必答字面字段齐（工程卫生单「数据口径声明 / 指标来源声明 / 未成交」按「不适用+理由」填）；交付件 / patch / 回执三处 MD5 与实测一致；交付件 mtime（18:11）晚于 patch（15:52）、回执收取（10:15:03Z 对应 18:15:03 本地）与粗评（19:44），R11.1 时效链成立。
6. **B6 零越权与口径**：零写库（不碰 `data/fusiontrader.db` / 分钟线库）、零复权口径引入、不判 gate、不签字、不改索引/台账/交付件正文；核对派单 §七 零越权边界逐条。

---

## §三 交付物

1. **复核报告**：`虚拟团队/流转/复核报告-DS-QA-336-独立复核-DS-DEV-355自流转收尾卫生-测试质量.md`（B1–B6 逐条实测 + 可复跑命令与原始输出 + Evidence Matrix + 三必答声明 + O-1~O-4 结论）。
2. **回执双件（R7 补正）**：
   - `orchestrator/v1/sessions/qa/DONE_DS-QA-336.md`（`task_id: DS-QA-336` / `stage: check` / `role: qa`）——本复核单卡片在 check 态。
   - `orchestrator/v1/sessions/qa/DONE_DS-DEV-355.md`（`task_id: DS-DEV-355` / `stage: test` / `role: qa`）——**被复核单 DS-DEV-355 卡片在 test 态**，`PENDING_DS-DEV-355.md` 已投在 `sessions/qa/`。
3. **取证**：`/tmp/dsqa336/`（临时 worktree 与探针输出，结案同批删除；`data/` 禁入库）。
4. **台账取号**：本单沿用派单 §十② 预取号 **DS-QA-336（索引 #687）**，已核实 `orchestrator/v1/tasks/` 与 `流转/` 无同名卡片/派单件（#689 DS-QA-337 属 DS-DE-299，不冲突）；QA 写报告时按台账实际水位取 QA 回合号。

---

## §四 禁止事项

- ❌ 改索引 / 台账 / 交付件正文 / 粗评件（本单只读）；不判 gate、不签字、不结案。
- ❌ 写库、`sudo`、`git add .` / `-A`、碰 `data/fusiontrader.db` / 分钟线库。
- ❌ 在 PM 主仓直接 `git apply --cached <patch>` 或删/移 `orchestrator/v1/state/bridge/` 磁盘文件（并行在办单活跃，bridge 仍在写）。
- ❌ 改写治理文档中 PM-1517 实测等历史引用。

---

## §五 零越权边界

只读代码 + `/tmp` 独立 worktree 取证；不改任何被复核文件。发现 FAIL 只写报告 + 回执，不自行修代码。

---

## §六 结论分档

- **PASS**：B1–B6 全过。
- **PASS_WITH_CAVEAT**：核心全过，仅登记观察项（如 `git apply --index` 反例风险陈述精度）。
- **FAIL**：出库误删磁盘 / 范围越界 / 磁盘 bridge 丢失 / `test_m6_346` 回归失败 / `dispatch_template.md` 非只增 / 零越权边界破坏。

---

## §七 依据

派单 `派单-DS-DEV-355-自流转收尾卫生bridge出库与派单SOP补建卡-开发.md`（PM-1517 + R7 注记 PM-1518/1522）；PM 粗评 PM-1534；`纲领/04-红线与约束.md` R1–R12 + R11.1；`纲领/05-公共条款.md` §一/§四；`纲领/06-协议格式.md` §5。

---

## §八 Git 结案提交锁定（派单时预填）

### ① 归属线
| 项 | 内容 |
|---|---|
| 线别 | ☑ 协调线（结案人=PM） |
| 判定依据 | 系统线 DS-\*，交付物为仓库索引/配置 + SOP 文档 + R11 复核报告 |

### ② 预取编号
| 项 | 值 |
|---|---|
| 结案评审回合 | **≥PM-1535**（按台账实际水位取，粗评/派单回合 PM-1534 之后） |
| R11 单号 | **DS-QA-336**（本单，索引 #687；沿用派单 §十② 预取号） |

### ③ 结案判据
- 本报告 PASS / PASS_WITH_CAVEAT；B1–B6 逐条有据；双回执到账。
- 结案后由 PM 点名 `git add`：`.gitignore`、`orchestrator/v1/config/versioning_policy.md`、`scripts/dispatch_template.md`、`orchestrator/v1/state/bridge/out/*.md`（3）、`orchestrator/v1/state/bridge/recon/*.md`（14）的**索引出库**（`git rm --cached`）+ 交付/粗评/复核/patch/派单文档；**禁 `git add .` / `-A`**，禁把 `orchestrator/v1/state/bridge/` 磁盘文件重新入库。

### ④ 交付物文件边界
`.gitignore`、`orchestrator/v1/config/versioning_policy.md`、`scripts/dispatch_template.md`、17 个 bridge 文件从索引移除（磁盘保留）；`流转/交付-DS-DEV-355-*.md`、`流转/粗评-DS-DEV-355-*-PM.md`、`流转/patch-DS-DEV-355-*.patch`、`流转/派单-DS-DEV-355-*.md`、`流转/派单-DS-QA-336-*.md`、`流转/复核报告-DS-QA-336-*.md`（文档）。**禁碰** `data/`、生产库、`orchestrator/v1/*.py`。
