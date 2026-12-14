# 派单：DS-DEV-328 · safeio 白名单内容校验加固（DS-DEV-325 QA 挂账落地）

> **单号**：DS-DEV-328
> **索引**：#653
> **台账回合**：PM-1370（派单）
> **派发角色**：PM　**承接角色**：开发
> **任务性质**：新派单（写路径守卫加固：`guard_write` 对白名单目标增加内容校验 + DS-DEV-325 测试补丁补应用；**唯一允许改 `safeio.py` 的单**，其余核心五文件仍零改动）　**立单时间**：2026-12-14
> **优先级**：P1
> **上游来源**：DS-DEV-325 QA 复核挂账「safeio 白名单内容校验加固另立单」；DS-DEV-319 结案评审 C2 CAVEAT 同项登记
> **前置**：DS-DEV-319/325 均已结案入库（`8b63280`）；`writeback.py` 绕行路径已登记 O4 另单，**不在本单**

---

## §零 派单前置状态核实

- [x] 索引行已读：系统线末行 650，本单 #653 新建
- [x] 台账回合已读：末尾 PM-1369 / PM-1367，无本单执行回合
- [x] 编号裁决：DS-DEV-328 未占用（全仓 grep 零命中）；R11 预取 DS-QA-303、收口预取 PM-1373
- [x] `pre_dispatch_check.sh DS-DEV-328` 通过（2026-12-14，交互确认三源一致）
- [x] 纲领指纹校验：00~08 逐文件 9/9 PASS（v2026-12-13.3）
- [x] PM 亲核：`safeio.py:52-59` 白名单命中即 `return rp`，注释「内容锁定由调用方上下文保证」，零校验；`writeback.py:64-77` `_atomic_write` 只调 `_guard`，不经过 `guard_write`

---

## §一 任务说明

### 1.1 待加固缺口

`orchestrator/v1/safeio.py:50-59`：

```
50    # DS-DEV-312 后：索引 / 流水在 advance / write-back 上下文放白（get_op() in {...}）
51    if rp.name in {"00-任务闭环索引.md", "01-任务变更流水.md"}:
52        return rp          # ← 仅凭文件名 + op 放行，零内容校验
```

注释称"内容锁定由调用方上下文保证"——该保证**无代码强制**。因此 `op="advance"` 或 `op="write-back"` 下，任意覆写索引/流水都能过守卫。

### 1.2 硬前置子任务 0：补应用 DS-DEV-325 测试补丁（必须先做）

PM 亲核发现：**DS-DEV-325 的补丁在 patch 文件中声明改 `orchestrator/v1/test_state_map.py`，但当前工作区文件未应用**（`git show 358c3e0 -- orchestrator/v1/test_state_map.py` 为空；当前 `:105-111` 仍是「索引/流水 assertRaises(SafeWriteError)」旧断言，与 DS-DEV-312 扩大白名单后的契约矛盾）。

- 本单**第一步**须把 `虚拟团队/流转/DS-DEV-325.patch` 中 `test_state_map.py` 的 diff 段**原样应用**到工作区（不改语义、不自行重写断言）；
- 该补丁已经 DS-QA-298/299 R11 PASS 结案，**只补应用、不重审**；
- 在 patch 与交付件中把此步单列为「§0 前置补丁补应用」，与加固主改动分列文件清单，便于 R11 区分；
- 若应用冲突 → 停手回报 PM，不自行裁决。

### 1.3 加固目标

让白名单不再是"仅文件名放行"，而是"文件名 + 操作 + **内容变换形态**"三重校验：

- 索引：新内容相对当前文件**只改某一行状态格**，且新状态值 ∈ 受控六词（已派发/执行中/待复核/复核通过/结案/暂缓），其余字节逐字不变；幂等 no-op（状态已是目标值、零写入）允许；
- 流水：新内容 = 当前内容 + **恰好一行五列尾部追加**，既有行零改动/零删除；
- 目标文件缺失或不可读 → 拒绝（不把"新建空文件"当成合法写入）；
- 未传内容参数 → 对白名单目标**fail closed**（拒绝 + violations 留痕），不沿用"调用方上下文保证"。

### 1.4 本单范围

**允许改**：
- `orchestrator/v1/safeio.py`（唯一允许改的核心文件，本单豁免"核心六文件零改动"）；
- `orchestrator/v1/test_state_map.py`（§1.2 前置补丁补应用 + 新增内容校验测试）；
- 可新增 `orchestrator/v1/tests/test_safeio_content_guard.py`（若测试太长，开发自定）。

**不改**：
- `writeback.py`（其 `_atomic_write`/`_guard` 绕过 `guard_write`，登记 **O4 另单**，本单不碰）；
- `fs_queue.py`（`dispatch_pointer` 调用点保持兼容）；
- 其余核心五文件 `state_map.py` / `v1bridge.py` / `three_read.py` / `heartbeat.py` / `sign_gate.py`；
- `wakeup.py` / `orchestrator.py` / `proto/` / `adapters/`；
- 真实索引/流水/台账内容（测试全在沙箱）。

### 1.5 兼容性

现有生产调用点仅 `safeio.py:98 atomic_write`（写 state/ 目录、非白名单权威文件）与 `fs_queue.py:119`（写会话 PENDING 文件）——两者均不写索引/流水。新增内容参数须为 **keyword-only 可选参数**，默认值不得改变这两条路径行为；只允许在"白名单权威文件"分支强制要求。

---

## §二 验收门槛

### §三-A 必达门槛（E 门）

| # | 门槛 | 判据 |
|---|---|---|
| E1 | 白名单内容校验生效 | 传合法索引状态格变换 / 合法流水追加行 → `guard_write` 放行；传任意覆写内容 → `SafeWriteError` + violations 留痕 |
| E2 | fail closed | 白名单目标不传内容参数 → 拒绝并留痕；非白名单目标（`state/`、`sessions/`）行为与加固前逐字一致 |
| E3 | 行级约束 | 索引：除目标行状态格外任何字节变化均拒；状态值必须在受控六词内；流水：非"尾部恰好一行五列追加"均拒 |
| E4 | 幂等 | 状态已是目标值的 no-op 调用返回原路径、零写入、零 violations |
| E5 | 前置补丁到位 | §1.2 DS-DEV-325 `test_state_map.py` diff 段原样应用；新旧契约测试全绿，无 assertRaises 旧断言残留 |
| E6 | 核心边界 | 只允许 `safeio.py` 改动；其余核心五文件 + `writeback.py` + `fs_queue.py` + `wakeup.py` + `orchestrator.py` + `proto/` + `adapters/` `git diff` 为空 |
| E7 | 兼容 | `atomic_write` 与 `fs_queue.dispatch_pointer` 两条既有调用路径行为零变化；相关全量测试 OK |
| E8 | 平台无关 / patch | 无平台专名、绝对路径、`new_tdx`；patch 基于 `8b63280`，可干净 apply，列文件清单 + MD5，无越权文件 |

### §三-B 反例门槛（必填，≥3 条）

| # | 反例输入（怎么造） | 期望行为 |
|---|---|---|
| R1 | `op="advance"` + 索引整文件覆写（状态格以外字节变） | `SafeWriteError` + violations 留痕，文件零改动 |
| R2 | `op="write-back"` + 流水尾部追加 4 列 / 六列行 | `SafeWriteError`，流水零改动 |
| R3 | 白名单目标不传内容参数 | `SafeWriteError`（fail closed），非白名单同类调用仍放行 |
| R4 | 索引目标行状态值 `"完成"`（非受控六词） | `SafeWriteError`，零写入 |
| R5 | 目标文件不存在时传合法内容 | `SafeWriteError`，不创建文件 |
| R6 | 试图把 `writeback.py` 接进 guard_write（O4 范围） | 不得实施——本单不碰 writeback；如已改判 FAIL |

**判定**：E1–E8 + R1–R6 全过才算交付。

---

## §四 结论分档

- **PASS**：E1–E8 + R1–R6 全过，前置补丁到位，仅 `safeio.py` + 测试改动；
- **PASS_WITH_CAVEAT**：全门过但存在不影响加固有效性的观察项——**O4（writeback 绕行）必须作为 CAVEAT 登记**，不得宣称"所有写回路径已受保护"；
- **FAIL**：任一 E/R 门槛未过，或改动越出 §1.4（尤其改 `writeback.py` / 其余核心五文件）。

---

## §五 执行约束

1. **独立 worktree**：基线 `HEAD = 8b63280`；交付 patch 仅含本单改动（含 §1.2 前置补丁补应用，单列）；
2. **核心豁免限一份**：只有 `safeio.py` 允许改，其余五核心文件零改动；
3. **不碰写回路径**：`writeback.py` 属 O4 另单；不修改真实索引/流水/台账；
4. **不采信自述**：E1/E2/E3 须附真实命令 + 输出与沙箱文件内容取证；
5. **测试隔离**：新增测试不得污染真实 state（复用 `SandboxCase` 或 `mock.patch.object`），真实 `violations.jsonl` 前后 sha256 一致；
6. **不 commit / 不 push / 不 `git add .` / 不 `git add -A`**；
7. **不写 `复核报告-*`**（QA 职责）；不修改派单文件；不碰 `data/`。

---

## §六 交付物与取证

1. `虚拟团队/流转/交付-DS-DEV-328-safeio白名单内容校验加固-开发.md`（首行 `# 交付：DS-DEV-328`，含 §0 前置补丁补应用回执 + 影响面回执 + 三必答 + `## Evidence Matrix` 七列表头 + E 行取证；O4 登记）；
2. `虚拟团队/流转/DS-DEV-328.patch`（写明基线 commit / branch / 文件清单 / MD5；§1.2 前置补丁与加固主改动分列）；
3. 代码：`orchestrator/v1/safeio.py`（加固）、`orchestrator/v1/test_state_map.py`（前置补丁 + 新测试），可选新增测试文件；
4. 非 PM worktree 交付须同批导出到 PM 主仓 `虚拟团队/流转/`（patch + 交付件 + 代码），附路径/mtime/size/MD5 + 基线分支/commit + `git diff --stat`；未导出=未交付。

---

## §七 必答三问

1. 改了什么（文件 + 行号 + 行为变化；§0 前置补丁与主改动分列）？
2. 没改什么（明确列出 `writeback.py` / 其余核心五文件 / 真实权威文件边界，O4 归属）？
3. 怎么证明（真实命令 + 输出 + E/R 门逐项对照）？

---

## §八 后续流程

`交付 → 受理检查 → 粗评（PM 亲跑）→ R11 独立复核（预取 DS-QA-303）→ 结案评审（预取 PM-1373）→ 入库`。

---

## §九 依据

1. DS-DEV-325 QA 挂账「safeio 白名单内容校验加固另立单」；DS-DEV-319 结案评审 C2 同项登记；
2. 代码事实：`safeio.py:18-19,35-38,41,50-59,75-77,98`、`writeback.py:27,43-50,64-77`、`fs_queue.py:119`、`test_state_map.py:105-119`、`test_done_guard.py:78/88-91`；
3. PM 亲核：`git show 358c3e0 -- orchestrator/v1/test_state_map.py` 为空（DS-DEV-325 补丁未应用到当前工作区）；
4. **O4 新观察项（本单登记、另立单）**：`writeback.py:64-77` 原子写只走 `_guard`，不经过 `guard_write`，故即使本单加固生效，实际写回路径仍不受内容校验保护。本单不解决，结案时须作为 CAVEAT 登记；后续另立 DS-DEV-329（暂定号，实际按当时水位）处理，防止假闭环。
5. `纲领/03-开发规范.md` §八 约束 1、`纲领/04-红线与约束.md` R11；状态取值唯一源 `纲领/01-状态与流程定义.md`。

---

## §十 Git 结案提交锁定（派单时预填，结案人不再改）

### ① 归属线

| 项 | 内容 |
|---|---|
| 线别 | ☑ 协调线（结案人 = PM）　☐ 策略线（结案人 = 守门人）　☐ 跨线待用户裁 |
| 判定依据 | 单号 `DS-DEV-*` 属系统线；承接开发、交付代码/文档；按 DS-* 由 PM 入库的既有归属规则 |

### ② 预取编号

| 项 | 内容 |
|---|---|
| R11 复核单号 | `DS-QA-303`（当前最大 QA=300，本批 326/327 占 301/302） |
| 预取结案编号 | `PM-1373`（当前最大 PM=1369，本批 326/327/328 占 1370/1371/1372） |
| 锁定时点 | 2026-12-14（派单时锁定；若结案时 PM 号段漂移，按当时最大号+1 重算并说明） |

### ③ 结案判据（逐项可勾 pass 清单）

- [ ] §0 前置补丁 `test_state_map.py` 原样应用，回执附 diff 与来源 patch
- [ ] §三-A E1–E8 全过，附真实命令 + 输出
- [ ] §三-B R1–R6 全过，附反例构造与期望行为比对
- [ ] 交付件含 `## Evidence Matrix` 七列表头 + E 行取证
- [ ] **仅 `safeio.py` 一处核心文件改动**；其余核心五文件 + `writeback.py` + `fs_queue.py` + `wakeup.py` + `orchestrator.py` + `proto/` + `adapters/` `git diff` 为空
- [ ] 真实 `state/violations.jsonl` 与真实索引/流水/台账零改动（sha256 前后一致）
- [ ] patch MD5 与代码一致、基于 `8b63280` 可套用、无越权文件
- [ ] **O4（writeback 绕行）作为 CAVEAT 显式登记**，不宣称"所有写回路径已受保护"
- [ ] R11 DS-QA-303 复核结论 PASS 或 PASS_WITH_CAVEAT（CAVEAT 如实登记）

### ④ 交付物文件边界（结案 add 白名单 · 禁 `git add .` / `git add -A`）

| 路径 | 动作 |
|---|---|
| `虚拟团队/流转/交付-DS-DEV-328-…-开发.md` | 入库 |
| `虚拟团队/流转/DS-DEV-328.patch` | 入库 |
| `orchestrator/v1/safeio.py`（加固，唯一核心改动） | 入库 |
| `orchestrator/v1/test_state_map.py`（前置补丁 + 新测试） | 入库 |
| 新增测试文件（如开发声明） | 入库 |
| 派单文件 / 粗评 / 复核单 / 复核报告 / 结案评审 | 入库 |
| 索引 / 流水 / 台账 | 入库（整文件） |
| `data/`、真实 `state/violations.jsonl`、真实索引/流水/台账、`*.patch.new` | **禁止入库** |

*PM（本会话） · 2026-12-14 · DS-DEV-328 派单 · safeio 白名单内容校验加固 + O4 登记*
