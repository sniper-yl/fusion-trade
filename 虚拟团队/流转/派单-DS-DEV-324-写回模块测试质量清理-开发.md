# 派单：DS-DEV-324 · 写回模块测试质量清理（自反断言修复 + 幂等边角 + 流水日期口径 + k5 时序判据）

> **单号**：DS-DEV-324
> **索引**：#649（新单，派单时插入）
> **台账回合**：PM-1363（派单）
> **派发角色**：PM　**承接角色**：开发
> **任务性质**：新派单（测试质量清理 / 登记待办落地）　**立单时间**：2026-12-14
> **优先级**：P1

---

## §零 前置状态核实确认（派单前必填，不填不准派单）

- [x] 白名单检查通过：非白名单任务（`pre_dispatch_check.sh DS-DEV-324` rc=0）
- [x] 索引实行已读：索引无 DS-DEV-324 行（新单，#649 空闲；系统线最后一行 #648 = DS-DEV-320 结案）
- [x] 台账最新回合已读：末回合 PM-1362（DS-DEV-317 结案），台账无 DS-DEV-324 记录
- [x] 交付件/报告 mtime 已读：本单尚无交付件（新单）
- [x] 三源一致性确认：☑ 一致（新单，无既存三源记录；编号未占用）
- [x] hm_map 专项核查：不涉及

> **派单人确认**：我已完成上述所有核查，确认三源一致，同意派单。
> **派单人/时间**：PM · 2026-12-14 07:12

---

## §一 任务目标

### 1.1 背景（登记待办落地，有据可查）

本单承接 DS-DEV-317 / DS-DEV-318 / DS-DEV-320 结案时登记的测试质量非阻断观察项，均为**已结案单的遗留清理**，不改变既有功能结论。四项均经 PM 与 R11 复核定位到具体代码行，非推测：

| 编号 | 来源 | 问题 | 涉及文件:行 |
|---|---|---|---|
| O1 | DS-QA-297 §七 O1 / PM-1360 台账 | `test_writeback.py` 两条末行断言为自反式恒真，无校验力 | `tests/test_writeback.py:126`、`:173` |
| O2 | DS-QA-297 §七 O2 衍生 | `writeback._flow_last_done` 只看末行，幂等判据在「末行是他单/非结案行」时失效 | `writeback.py:108-117` |
| O5 | DS-QA-297 §七 O5 / 台账 PM-1362 | 流水「日期」列用 UTC，与既有行本地日期口径不一致 | `writeback.py:104` |
| 317-C1 | DS-DEV-317 粗评 C1 / DS-QA-296 | `test_k5_dispatched_must_move` 偶发失败（1/10），根因是 mtime 同秒截断竞态 | `tests/test_min_loop_contract.py:185` |

### 1.2 本单目标

在 `orchestrator/v1/writeback.py` 及其测试上做**小范围、低风险**的口径与测试修复，收口上述四项：

1. **O1 自反断言修复**：`test_writeback.py` 两条恒真断言改为与写前基线对照，恢复实际校验力；
2. **O2 幂等边角修复**：`_flow_last_done` 改为扫描本单全部流水行判结案，消除「末行是他单」时重复追加结案流水；
3. **O5 流水日期口径**：`_flow_row` 日期列 UTC → 本地，与流水表既有行一致；
4. **317-C1 时序判据测试侧修复**：k5 用例不再用 `os.utime(done, None)`，改为显式设 DONE mtime = `pending_at[check] + 1`，消除同秒截断竞态。**仅测试侧修复，不碰 `v1bridge.py` 生产代码**。

### 1.3 非目标（本单不做）

- **不改 `v1bridge.py`**：317-C1 的根因是判据两侧精度不对等（`pending_at` 亚秒 vs mtime 秒粒度），测试侧显式设 mtime 即可根治；生产侧 mtime 容差改动属行为变更，**不在本单**，如需另立单；
- **不改 `safeio.py`、`state_map.py`、`three_read.py`、`heartbeat.py`、`sign_gate.py`、`orchestrator.py`、`orchestrator/proto/`**（核心六文件 + proto 零改动）；
- **不碰真实 `虚拟团队/流转/00-任务闭环索引.md`、`01-任务变更流水.md`、`05-台账.md`**（测试只用 override 夹具）；
- **不引入平台专有依赖、绝对路径、subprocess**（`纲领/03` §八 约束 1）；
- **不改 `test_state_map.py` 的基线失败对齐**（属 DS-DEV-325，另一张单）。

---

## §二 影响面声明（开工前写进交付件开头，05 §十.1）

| # | 文件 | 性质 | 允许改动范围 |
|---|---|---|---|
| 1 | `orchestrator/v1/writeback.py` | 修改 | O2 `_flow_last_done` 幂等扫描；O5 `_flow_row` 日期列本地化；其余一字不改 |
| 2 | `orchestrator/v1/tests/test_writeback.py` | 修改 | O1 两条自反断言修复；其余用例不动 |
| 3 | `orchestrator/v1/tests/test_min_loop_contract.py` | 修改 | 317-C1 k5 用例 mtime 显式设置；其余用例不动 |

**禁止触碰清单**：`safeio.py`、`state_map.py`、`v1bridge.py`、`three_read.py`、`heartbeat.py`、`sign_gate.py`、`orchestrator.py`、`orchestrator/proto/`、`虚拟团队/纲领/`、`虚拟团队/05-台账.md`、真实索引/流水、策略线任务表。

---

## §三 验收门槛

### §三-A 正向门槛（必填）

| # | 验收项 | 判据（须给命令 + 输出） |
|---|---|---|
| E1 | O1 断言恢复校验力 | `test_writeback.py` 两条断言改为写前基线对照；改回自反式则测试须能识别（见 R1 反例） |
| E2 | O2 幂等扫描 | `_flow_last_done` 对「本单结案行不在末行」的夹具返回 True，重复 close 不重复追加流水 |
| E3 | O5 日期本地化 | 新追加流水行日期列 = 本地日期（与 `date +%F` 同日）；既有行不受影响 |
| E4 | 317-C1 时序修复 | k5 用例连跑 ≥10 次全绿（修复前 1/10 偶发）；DONE mtime 显式 = `pending_at + 1` |
| E5 | 回归 | 既有 `test_writeback` + `test_min_loop_contract` + `test_adapters`(41) + `test_done_guard`(12) 全绿；核心六文件 + `proto/` + `orchestrator.py` `git diff` 为空 |
| E6 | 证据矩阵 | 交付件含 `## Evidence Matrix` 七列表头（E 项/命令/输出摘要/产物路径/mtime/size/MD5）+ E1–E6 行 |

### §三-B 反例门槛（必填，≥3 条）

| # | 反例输入（怎么造） | 期望行为（必须拒绝/告警/不落盘） |
|---|---|---|
| R1 | 把 O1 断言改回自反式（`assertEqual(x, x)`） | 测试须**失败**（证明断言有校验力，非恒真）；若仍绿 = 断言无效，交付不通过 |
| R2 | 夹具中本单结案行后追加他单结案行，再重复 close 本单 | 幂等：流水不重复追加本单结案行；`_flow_last_done` 返回 True |
| R3 | 夹具中本单结案行后追加同单非结案行（回退/重开中间态），再 close | 按「每单至多一行结案」契约：不重复追加结案行（或明确报契约冲突，不得静默重复写） |
| R4 | 跨日边界写入流水（本地 23:59 → 次日 00:01） | 日期列取写入时刻本地日期，不出现 UTC 跨日错位 |
| R5 | k5 用例 DONE mtime 设为 `pending_at` 同秒（不 +1） | 测试须能暴露时序倒挂（证明 +1 修复有效，非侥幸通过） |

**判定**：五条全过才算交付；任一未验 = 交付不完整，PM 不予入库。

---

## §四 结论分档

- **PASS**：E1–E6 + R1–R5 全过，且给出真实夹具上的 before/after 证据；
- **PASS_WITH_CAVEAT**：功能全过但有非阻断项（须逐条登记，不得写纯 PASS）；
- **FAIL**：任一门槛未过。

---

## §五 执行约束

1. **独立 worktree 开发**：基线 `HEAD = 3d2a99e`（`PM-1361 DS-DEV-318 结案补记`）；交付 patch 仅含本单改动。
2. **平台无关**：不得引入平台专名、绝对路径、subprocess 调外部平台（`纲领/03` §八 约束 1）。
3. **O2 契约先固化**：修复前在交付件写明「每单流水至多一行结案行」契约；`_flow_last_done` 改为扫描本单全部流水行，命中任一结案行即返回 True。**不得压制合法的同单多次结案**（若契约不允许多次结案，须在交付件明确并说明）。
4. **O5 仅改日期列**：`now_iso()` 及各处 ISO 时间戳仍用 UTC（时间戳用途），**仅「日期」列本地化**；不回写历史行（流水 append-only）。
5. **317-C1 仅测试侧**：不动 `v1bridge.py:101` 生产 mtime 比较；测试侧显式设 mtime 即可。
6. **不采信自述**：交付件须附真实命令与输出，覆盖范围写清「覆盖了什么、没覆盖什么」。

---

## §六 交付物与取证

1. `虚拟团队/流转/交付-DS-DEV-324-写回模块测试质量清理-开发.md`（首行 `# 交付：DS-DEV-324`，含影响面声明回执 + 三必答 + `## Evidence Matrix` 七列表头 + R7 返工注记位）；
2. `虚拟团队/流转/DS-DEV-324.patch`（`git diff`，写明基线 commit/branch/worktree）；
3. 取证件目录 `data/dsdev324/`（前后夹具副本、命令输出、MD5；`data/` 不进 git）；
4. 交付前逐文件 `wc -c data/dsdev324/*` 自检，0 字节 = 未取证。

---

## §七 零越权边界

- 不碰 `虚拟团队/纲领/`、台账、真实索引/流水文件、策略线表；
- 不改核心六文件 + `proto/` + `orchestrator.py`；
- 不 commit / 不 push / 不 `git add .` / 不 `git add -A`；
- 不写 `复核报告-*`（R11 唯一产出者是测试/质量）；
- 不修改本派单文件（执行者一个字都不能改）。

---

## §八 后续流程

`交付 → 受理检查 → 粗评（PM 亲跑）→ R11 独立复核（预取 DS-QA-298）→ 结案评审（预取 PM-1364）→ 入库`。

---

## §九 依据

1. DS-QA-297 复核报告 §七 O1/O2/O5（登记项原文与代码行定位）；
2. DS-DEV-317 粗评 C1 + DS-QA-296 复核（k5 偶发失败登记）；
3. `orchestrator/v1/writeback.py:104`（O5 日期列 UTC）、`:108-117`（O2 `_flow_last_done`）；
4. `orchestrator/v1/tests/test_writeback.py:126`、`:173`（O1 自反断言）；
5. `orchestrator/v1/tests/test_min_loop_contract.py:185`（317-C1 `os.utime(done, None)`）；
6. `orchestrator/v1/v1bridge.py:101-102`（mtime 判据，本单不碰，仅作根因参照）；
7. `纲领/04-红线与约束.md` R11 / R11.1（本单有代码改动，R11 必派）。

---

## §十 Git 结案提交锁定（派单时预填，结案人不再改）

### ① 归属线
| 项 | 内容 |
|---|---|
| 线别 | ☑ 协调线（结案人 = PM） |
| 判定依据 | `DS-DEV-*` 系统线代码单；交付物为 `orchestrator/v1/` 代码与测试 |

### ② 预取编号
| 项 | 内容 |
|---|---|
| 本线当前最大号 | PM-1362（已用）；PM-1363 = 本单派单回合 |
| 预取结案编号 | **PM-1364** |
| 锁定时点 | 2026-12-14（漂移则重算并说明） |

### ③ 结案判据
- [ ] E1–E6 全过（含 before/after 证据）
- [ ] R1–R5 全过（含拒绝/告警证据）
- [ ] R11 DS-QA-298 独立复核 PASS
- [ ] 核心六文件 + `proto/` + `orchestrator.py` 零改动；平台无关
- [ ] 交付件 + patch + 取证件同批导出 `虚拟团队/流转/`，PM 可读落点核验一致

### ④ 交付物文件边界（结案 commit 只 add 下列文件，禁 `add .` / `add -A`）
| # | 文件/路径 | 性质 |
|---|---|---|
| 1 | `orchestrator/v1/writeback.py` | 修改 |
| 2 | `orchestrator/v1/tests/test_writeback.py` | 修改 |
| 3 | `orchestrator/v1/tests/test_min_loop_contract.py` | 修改 |
| 4 | `虚拟团队/流转/派单-DS-DEV-324-写回模块测试质量清理-开发.md` | 新增 |
| 5 | `虚拟团队/流转/交付-DS-DEV-324-写回模块测试质量清理-开发.md` | 新增 |
| 6 | `虚拟团队/流转/DS-DEV-324.patch` | 新增 |
| 7 | `虚拟团队/流转/复核报告-DS-QA-298-独立复核-DS-DEV-324-测试质量.md` | 新增 |
| 8 | `虚拟团队/05-台账.md` / `虚拟团队/流转/00-任务闭环索引.md` / `虚拟团队/流转/01-任务变更流水.md` | 修改（PM 回合） |
| 9 | 骨架状态文件（`orchestrator/v1/tasks/*DS-DEV-324*`、`state/receipts/*DS-DEV-324*`、`sessions/*/PENDING_DS-DEV-324.md` 等） | 新增/移动 |

---

> **提示词见会话正文**（按 `纲领/05` §一，任务单文件不重复提示词正文）。
