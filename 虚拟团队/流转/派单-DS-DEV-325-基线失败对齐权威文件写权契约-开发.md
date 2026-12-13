# 派单：DS-DEV-325 · 基线失败对齐（权威文件写权契约：safeio 白名单 vs test_authority_files_forbidden）

> **单号**：DS-DEV-325
> **索引**：#650（新单，派单时插入）
> **台账回合**：PM-1363（派单）
> **派发角色**：PM　**承接角色**：开发
> **任务性质**：新派单（基线失败对齐 / 登记待办落地）　**立单时间**：2026-12-14
> **优先级**：P1

---

## §零 前置状态核实确认（派单前必填，不填不准派单）

- [x] 白名单检查通过：非白名单任务（`pre_dispatch_check.sh DS-DEV-325` rc=0）
- [x] 索引实行已读：索引无 DS-DEV-325 行（新单，#650 空闲；系统线最后一行 #649 = DS-DEV-324 已派发）
- [x] 台账最新回合已读：末回合 PM-1362（DS-DEV-317 结案），台账无 DS-DEV-325 记录
- [x] 交付件/报告 mtime 已读：本单尚无交付件（新单）
- [x] 三源一致性确认：☑ 一致（新单，无既存三源记录；编号未占用）
- [x] hm_map 专项核查：不涉及

> **派单人确认**：我已完成上述所有核查，确认三源一致，同意派单。
> **派单人/时间**：PM · 2026-12-14 07:12

---

## §一 任务目标

### 1.1 缺陷事实（有据可查，非推测）

`test_state_map.TestSafeWriteGuard.test_authority_files_forbidden` 是**基线既有失败**，在 DS-DEV-316 / 317 / 318 / 320 各单的显式套件与 root discover 中恒败。经 PM 与 R11 复核定位，根因是**测试断言过时，非白名单需再扩**：

- `orchestrator/v1/safeio.py:50-59` 在 DS-DEV-312 已放开白名单：`00-任务闭环索引.md` 与 `01-任务变更流水.md` 命中即 `return rp` 放行（跳过 `FORBIDDEN_PATHS` 与 `relative_to` 检查），仅 `05-台账.md` 仍拒写；
- 基线 `c0b5b8d` 的 `safeio.py` 已含该白名单（`git show c0b5b8d:orchestrator/v1/safeio.py` 确认白名单逻辑在位）；
- 但 `test_state_map.py:105-110` 的 `test_authority_files_forbidden` 仍对**三个**权威文件一律 `assertRaises(SafeWriteError)` → 白名单放行后，索引与流水两个文件 `guard_write` 不再抛错（直接返回路径），仅 `05-台账.md` 仍拒 → 测试对前两个文件 `assertRaises` 失败。

即「白名单已扩、测试未同步」。佐证：`orchestrator/v1/state/receipts/DONE_DS-DEV-316.md:17` 已登记「L1 基线既有失败，与 DS-DEV-312 白名单扩展后口径脱节」。

### 1.2 本单目标

更新 `test_state_map.py` 的 `test_authority_files_forbidden` 以反映 DS-DEV-312 后的**新写权契约**：

1. `05-台账.md` 仍 `assertRaises(SafeWriteError)`（不变）；
2. `00-任务闭环索引.md` 与 `01-任务变更流水.md` 改为断言**放行**（`guard_write` 返回路径、不抛 `SafeWriteError`）；
3. 顺带补一条契约断言：索引/流水仅 `status_word` / `flow_water` 更新可写（锁定白名单的**用途边界**）。

### 1.3 非目标（本单不做）

- **不改 `safeio.py` 白名单实现**：白名单内容校验加固（当前只按文件名放行、未校验内容是否确为 status_word/flow_water）属**行为变更**，**不在本单**；若认为过宽，另立加固单独立评估；
- **不改核心六文件 + `proto/` + `orchestrator.py`**；
- **不碰真实 `虚拟团队/流转/` 与 `05-台账.md`**（测试只用 override 夹具）；
- **不改 `writeback.py` 及其测试**（属 DS-DEV-324，另一张单）；
- **不引入平台专有依赖、绝对路径、subprocess**（`纲领/03` §八 约束 1）。

---

## §二 影响面声明（开工前写进交付件开头，05 §十.1）

| # | 文件 | 性质 | 允许改动范围 |
|---|---|---|---|
| 1 | `orchestrator/v1/test_state_map.py` | 修改 | `test_authority_files_forbidden` 断言对齐新契约；顺带补用途边界断言；其余用例不动 |

**禁止触碰清单**：`safeio.py`、`state_map.py`、`v1bridge.py`、`three_read.py`、`heartbeat.py`、`sign_gate.py`、`orchestrator.py`、`orchestrator/proto/`、`writeback.py`、`虚拟团队/纲领/`、`虚拟团队/05-台账.md`、真实索引/流水、策略线任务表。

---

## §三 验收门槛

### §三-A 正向门槛（必填）

| # | 验收项 | 判据（须给命令 + 输出） |
|---|---|---|
| E1 | 台账仍拒写 | 夹具 `05-台账.md` → `guard_write` 抛 `SafeWriteError`，`state/violations.jsonl` 留痕 |
| E2 | 索引放行 | 夹具 `00-任务闭环索引.md` → `guard_write` 返回路径、不抛错 |
| E3 | 流水放行 | 夹具 `01-任务变更流水.md` → `guard_write` 返回路径、不抛错 |
| E4 | 用途边界断言 | 新增断言：索引/流水仅 status_word/flow_water 更新可写（契约锁定，不依赖实现细节） |
| E5 | 基线失败消除 | `python3 -m unittest test_state_map` 全绿（修复前 `test_authority_files_forbidden` 恒败）；root discover 该项不再失败 |
| E6 | 回归 | `test_adapters`(41) + `test_done_guard`(12) + `test_writeback` + `test_min_loop_contract` 全绿；核心六文件 + `proto/` + `orchestrator.py` + `safeio.py` `git diff` 为空 |
| E7 | 证据矩阵 | 交付件含 `## Evidence Matrix` 七列表头 + E1–E7 行 |

### §三-B 反例门槛（必填，≥3 条）

| # | 反例输入（怎么造） | 期望行为（必须拒绝/告警/不落盘） |
|---|---|---|
| R1 | 对 `05-台账.md` 调 `guard_write` | 抛 `SafeWriteError` + 留痕；台账零改动（断言不得被改成放行） |
| R2 | 对 DONE_* 文件调 `guard_write` | 抛 `SafeWriteError` + 留痕（DS-DEV-052 代写禁令不变） |
| R3 | 对索引/流水写非 status_word/flow_water 内容 | 用途边界断言须能识别（若实现未校验内容，断言按契约锁定并显式标注「实现待加固」，不得静默放行） |
| R4 | 把 `test_authority_files_forbidden` 改回三文件一律拒写 | 测试须**失败**（证明断言已对齐新契约，非恒真/恒假） |
| R5 | 夹具路径指向仓库外绝对路径 | `guard_write` 拒绝（`relative_to` 检查对非白名单路径仍生效） |

**判定**：五条全过才算交付；任一未验 = 交付不完整，PM 不予入库。

---

## §四 结论分档

- **PASS**：E1–E7 + R1–R5 全过，且给出真实夹具上的 before/after 证据；
- **PASS_WITH_CAVEAT**：功能全过但有非阻断项（须逐条登记，不得写纯 PASS）；
- **FAIL**：任一门槛未过。

---

## §五 执行约束

1. **独立 worktree 开发**：基线 `HEAD = 3d2a99e`（`PM-1361 DS-DEV-318 结案补记`）；交付 patch 仅含本单改动。
2. **平台无关**：不得引入平台专名、绝对路径、subprocess 调外部平台（`纲领/03` §八 约束 1）。
3. **只改测试，不改实现**：本单**仅**改 `test_state_map.py`；`safeio.py` 白名单实现一字不改。白名单内容校验加固属行为变更，须另立单。
4. **契约锁定优先**：用途边界断言按「索引/流水仅 status_word/flow_water 更新可写」的**契约**写，不依赖 safeio 当前实现细节（实现若未校验内容，断言显式标注「实现待加固」，不得据此放行越权写）。
5. **不采信自述**：交付件须附真实命令与输出，覆盖范围写清「覆盖了什么、没覆盖什么」。

---

## §六 交付物与取证

1. `虚拟团队/流转/交付-DS-DEV-325-基线失败对齐权威文件写权契约-开发.md`（首行 `# 交付：DS-DEV-325`，含影响面声明回执 + 三必答 + `## Evidence Matrix` 七列表头 + R7 返工注记位）；
2. `虚拟团队/流转/DS-DEV-325.patch`（`git diff`，写明基线 commit/branch/worktree）；
3. 取证件目录 `data/dsdev325/`（前后夹具副本、命令输出、MD5；`data/` 不进 git）；
4. 交付前逐文件 `wc -c data/dsdev325/*` 自检，0 字节 = 未取证。

---

## §七 零越权边界

- 不碰 `虚拟团队/纲领/`、台账、真实索引/流水文件、策略线表；
- 不改核心六文件 + `proto/` + `orchestrator.py` + `safeio.py`；
- 不 commit / 不 push / 不 `git add .` / 不 `git add -A`；
- 不写 `复核报告-*`（R11 唯一产出者是测试/质量）；
- 不修改本派单文件（执行者一个字都不能改）。

---

## §八 后续流程

`交付 → 受理检查 → 粗评（PM 亲跑）→ R11 独立复核（预取 DS-QA-299）→ 结案评审（预取 PM-1365）→ 入库`。

---

## §九 依据

1. DS-DEV-316 / 317 / 318 / 320 各单显式套件与 root discover 的基线失败登记（`test_authority_files_forbidden` 恒败）；
2. `orchestrator/v1/state/receipts/DONE_DS-DEV-316.md:17`（L1 基线既有失败，与 DS-DEV-312 白名单扩展后口径脱节）；
3. `orchestrator/v1/safeio.py:24-28`（`FORBIDDEN_PATHS`）、`:50-59`（DS-DEV-312 白名单放行）；
4. `orchestrator/v1/test_state_map.py:105-110`（`test_authority_files_forbidden` 三文件一律拒写）；
5. `git show c0b5b8d:orchestrator/v1/safeio.py`（基线白名单已在位，佐证「测试未同步」）；
6. `纲领/04-红线与约束.md` R11 / R11.1（本单有代码改动，R11 必派）。

---

## §十 Git 结案提交锁定（派单时预填，结案人不再改）

### ① 归属线
| 项 | 内容 |
|---|---|
| 线别 | ☑ 协调线（结案人 = PM） |
| 判定依据 | `DS-DEV-*` 系统线代码单；交付物为 `orchestrator/v1/` 测试代码 |

### ② 预取编号
| 项 | 内容 |
|---|---|
| 本线当前最大号 | PM-1362（已用）；PM-1363 = 本单派单回合 |
| 预取结案编号 | **PM-1365** |
| 锁定时点 | 2026-12-14（漂移则重算并说明） |

### ③ 结案判据
- [ ] E1–E7 全过（含 before/after 证据）
- [ ] R1–R5 全过（含拒绝/告警证据）
- [ ] R11 DS-QA-299 独立复核 PASS
- [ ] 核心六文件 + `proto/` + `orchestrator.py` + `safeio.py` 零改动；平台无关
- [ ] 交付件 + patch + 取证件同批导出 `虚拟团队/流转/`，PM 可读落点核验一致

### ④ 交付物文件边界（结案 commit 只 add 下列文件，禁 `add .` / `add -A`）
| # | 文件/路径 | 性质 |
|---|---|---|
| 1 | `orchestrator/v1/test_state_map.py` | 修改 |
| 2 | `虚拟团队/流转/派单-DS-DEV-325-基线失败对齐权威文件写权契约-开发.md` | 新增 |
| 3 | `虚拟团队/流转/交付-DS-DEV-325-基线失败对齐权威文件写权契约-开发.md` | 新增 |
| 4 | `虚拟团队/流转/DS-DEV-325.patch` | 新增 |
| 5 | `虚拟团队/流转/复核报告-DS-QA-299-独立复核-DS-DEV-325-测试质量.md` | 新增 |
| 6 | `虚拟团队/05-台账.md` / `虚拟团队/流转/00-任务闭环索引.md` / `虚拟团队/流转/01-任务变更流水.md` | 修改（PM 回合） |
| 7 | 骨架状态文件（`orchestrator/v1/tasks/*DS-DEV-325*`、`state/receipts/*DS-DEV-325*`、`sessions/*/PENDING_DS-DEV-325.md` 等） | 新增/移动 |

---

> **提示词见会话正文**（按 `纲领/05` §一，任务单文件不重复提示词正文）。
