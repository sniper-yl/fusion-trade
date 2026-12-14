# 派单：DS-DEV-326 · 修复 m6_e2e_drill.py 诊断路径 `--keep` 下 KeyError（O2 另单）

> **单号**：DS-DEV-326
> **索引**：#651
> **台账回合**：PM-1370（派单）
> **派发角色**：PM　**承接角色**：开发
> **任务性质**：新派单（缺陷修复：诊断打印路径健壮性 + 回归测试；不改正式门控、不改 wakeup.py 契约）　**立单时间**：2026-12-14
> **优先级**：P2
> **上游来源**：DS-QA-300 独立复核报告（DS-DEV-319 R11）观察项 O2；PM-1367 结案评审登记「另立单」
> **前置**：DS-DEV-319（`8b63280`）已结案入库，演练脚本已在 PM 主仓；前置满足

---

## §零 派单前置状态核实

- [x] 索引行已读：系统线末行 650，本单 #651 新建
- [x] 台账回合已读：末尾 PM-1369 / PM-1367，无本单执行回合
- [x] 编号裁决：DS-DEV-326 未占用（全仓 grep 零命中）；R11 预取 DS-QA-301、收口预取 PM-1371
- [x] `pre_dispatch_check.sh DS-DEV-326` 通过（2026-12-14，交互确认三源一致）
- [x] 纲领指纹校验：00~08 逐文件 9/9 PASS（v2026-12-13.3）

---

## §一 任务说明

### 1.1 缺陷现象

`orchestrator/v1/drill/m6_e2e_drill.py:801-803` 的**诊断打印路径**在 `--keep` 模式下抛 `KeyError`：

```
801  delivered = d.jsonl("state/wakeup.jsonl")   # 变量名误导：实际返回全部记录
803  f" {[(r['task_id'], r['stage'], r['channel']) for r in delivered]}"  # 直接下标取 channel
```

`--mode explode` 的沙箱日志含 `skipped/backoff` 记录（由 `wakeup.py:324-331` 产生，无 `channel` 字段），`invalid_hold` 类 skipped（`wakeup.py:278-283`）连 `task_id`/`stage` 都无。QA 取证日志 `/tmp/qa300-evidence/r3_explode_keep.log` traceback 指向 `:803`，rc=1。

### 1.2 触发条件（精确）

- **必要条件**：`--keep`（`Drill.exit()` 在 `finally` 中先于诊断打印执行，`:790-791`；`--keep` 跳过 `shutil.rmtree` 使 `:801` 读到真实记录；无 `--keep` 时沙箱已删、读到空列表、推导式空转不报错）。
- `--root` 单独使用不触发（只改沙箱落点，不阻止 `exit()` 清理）；它是与 `--keep` 配对的诊断选项。
- **正式门控路径不受影响**：`check_r3`（`:693-699`）用 `r.get("event") == "delivered"` 过滤后再 `r.get("channel")`，写法安全；诊断打印纯输出用途，不参与门控判定。

### 1.3 本单范围

**只改诊断打印路径的健壮性 + 补回归测试**，不改：
- `orchestrator/v1/wakeup.py`（各 skipped 变体刻意不含 channel，是既定契约，`test_wakeup.py` 依赖之）；
- 任何门控判定逻辑（`results`/`gates`/`res` 的计算与 append）；
- 核心六文件、`orchestrator.py`、`proto/`、`adapters/`。

### 1.4 修复指引（最小改动 · 非强制 prescribing）

- `:801` 变量改名（如 `records`），或就地保留 delivered 语义：`[r for r in records if r.get("event") == "delivered"]`（与 `check_r3` 一致）；
- `:803` 三个下标改为 `.get()`：`r.get("task_id")`、`r.get("stage")`、`r.get("channel")`；
- 保证 `--keep --mode explode` 与 `--keep` 叠加含 `invalid_hold` skipped 时均不抛异常；
- 补一个自动化回归测试覆盖该诊断路径（当前无测试覆盖 `main()`，唯一证据是 QA 手工取证）。

---

## §二 验收门槛

### §三-A 必达门槛（E 门）

| # | 门槛 | 判据 |
|---|---|---|
| E1 | KeyError 消除 | `--keep --mode explode` 复跑 rc=0，诊断打印含 skipped 记录且不抛异常；`/tmp/qa300-evidence/r3_explode_keep.log` 原崩溃场景复现脚本通过 |
| E2 | 字段缺失健壮 | 构造含 `invalid_hold` skipped（无 task_id/stage）的 wakeup.jsonl，`--keep` 下诊断打印不抛 `KeyError`（含 task_id/stage/channel 三类缺失全覆盖） |
| E3 | 正式路径不变 | 四模式（null/fs_queue/explode/fail-delivery）`--repeat 3` 全 13/13 门控 PASS，与修复前一致；`check_r3` 等门控逻辑零改动 |
| E4 | 契约不破 | `wakeup.py` 的 skipped 记录结构零改动；`orchestrator/v1/tests/test_wakeup.py` 全绿 |
| E5 | 回归测试到位 | 新增测试覆盖 `--keep` 诊断路径（含 skipped 记录），全量相关测试 OK；测试本身不污染真实 state |
| E6 | 核心零改动 | 核心六文件 + `orchestrator.py` + `wakeup.py` + `proto/` + `adapters/` `git diff` 为空 |
| E7 | 平台无关 | 新增代码无平台专名、无绝对路径；无 `new_tdx` 硬编码 |
| E8 | patch 可套用 | patch 基于基线 `8b63280`，可干净 apply，列文件清单 + MD5，无越权文件 |

### §三-B 反例门槛（必填，≥3 条）

| # | 反例输入（怎么造） | 期望行为 |
|---|---|---|
| R1 | `--keep --mode explode`（原崩溃场景） | rc=0、诊断打印不抛异常、skipped 记录以 `.get()` 安全呈现 |
| R2 | `--keep` + 注入 `invalid_hold` skipped（无 task_id/stage） | 诊断打印不抛 `KeyError`，三类字段缺失均健壮 |
| R3 | 四模式不带 `--keep`（正式路径） | 13/13 全过、沙箱正常清理、行为与修复前逐字一致 |
| R4 | 试图改 `wakeup.py` 给 skipped 补 channel 字段 | 不得实施——破坏既定契约、越出本单边界；如已改判 FAIL |

**判定**：E1–E8 + R1–R4 全过才算交付。

---

## §四 结论分档

- **PASS**：E1–E8 + R1–R4 全过，回归测试到位，核心/`wakeup.py`零改动；
- **PASS_WITH_CAVEAT**：全部门过但存在不影响修复有效性的观察项（须逐条登记）；
- **FAIL**：任一 E/R 门槛未过，或改动越出 §一.3 边界。

---

## §五 执行约束

1. **独立 worktree**：基线 `HEAD = 8b63280`；交付 patch 仅含本单改动；
2. **不改 wakeup.py / 门控逻辑 / 核心文件**（§一.3）；
3. **不采信自述**：交付件附真实命令与输出，覆盖/未覆盖分写；
4. **测试隔离**：新增测试不得污染真实 `orchestrator/v1/state/`（复用 `SandboxCase` 或 `mock.patch.object`）；
5. **不 commit / 不 push / 不 `git add .` / 不 `git add -A`**；
6. **不写 `复核报告-*`**（QA 职责）；不修改派单文件；不碰 `data/`。

---

## §六 交付物与取证

1. `虚拟团队/流转/交付-DS-DEV-326-诊断演练脚本keep-root路径KeyError修复-开发.md`（首行 `# 交付：DS-DEV-326`，含影响面回执 + 三必答 + `## Evidence Matrix` 七列表头 + E 行取证）；
2. `虚拟团队/流转/DS-DEV-326.patch`（写明基线 commit / branch / 文件清单 / MD5）；
3. 代码：`orchestrator/v1/drill/m6_e2e_drill.py`（修复）+ 新增测试文件（如 `orchestrator/v1/tests/test_m6_e2e_drill.py`）；
4. 非 PM worktree 交付须同批导出到 PM 主仓 `虚拟团队/流转/`（patch + 交付件 + 测试代码），附路径/mtime/size/MD5 + 基线分支/commit + `git diff --stat`；未导出=未交付。

---

## §七 必答三问

1. 改了什么（文件 + 行号 + 行为变化）？
2. 没改什么（明确列出未触碰的 `wakeup.py` / 门控 / 核心文件边界）？
3. 怎么证明（真实命令 + 输出 + E/R 门逐项对照）？

---

## §八 后续流程

`交付 → 受理检查 → 粗评（PM 亲跑）→ R11 独立复核（预取 DS-QA-301）→ 结案评审（预取 PM-1371）→ 入库`。

---

## §九 依据

1. `复核报告-DS-QA-300-独立复核-DS-DEV-319-测试质量.md` §五 观察项 O2（诊断路径 KeyError，非阻断，另立单）；
2. 台账 PM-1367 结案评审「O2/O3 另单」登记；
3. 代码事实：`m6_e2e_drill.py:801-803` 诊断打印、`check_r3:693-699` 安全写法、`Drill.exit():377-378`、`wakeup.py:278-283/324-331` skipped 记录契约；
4. `纲领/03-开发规范.md` §八 约束 1（平台无关）、`纲领/04-红线与约束.md` R11。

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
| R11 复核单号 | `DS-QA-301`（当前最大 QA=300，只增不复用） |
| 预取结案编号 | `PM-1371`（当前最大 PM=1369，本单派单占 1370） |
| 锁定时点 | 2026-12-14（派单时锁定；若结案时 PM 号段漂移，按当时最大号+1 重算并说明） |

### ③ 结案判据（逐项可勾 pass 清单）

- [ ] §三-A E1–E8 全过，附真实命令 + 输出
- [ ] §三-B R1–R4 全过，附反例构造与期望行为比对
- [ ] 交付件含 `## Evidence Matrix` 七列表头 + E 行取证
- [ ] 真实台账/索引/流水/state/卡片 `git diff` 为空；`wakeup.py` / 门控 / 核心六文件 / `orchestrator.py` / `proto/` / `adapters/` 零改动
- [ ] patch MD5 与代码一致、基于 `8b63280` 可套用、无越权文件
- [ ] R11 DS-QA-301 复核结论 PASS 或 PASS_WITH_CAVEAT（CAVEAT 如实登记）

### ④ 交付物文件边界（结案 add 白名单 · 禁 `git add .` / `git add -A`）

| 路径 | 动作 |
|---|---|
| `虚拟团队/流转/交付-DS-DEV-326-…-开发.md` | 入库 |
| `虚拟团队/流转/DS-DEV-326.patch` | 入库 |
| `orchestrator/v1/drill/m6_e2e_drill.py`（修复） | 入库 |
| `orchestrator/v1/tests/test_m6_e2e_drill.py`（新增，或开发声明的实际测试路径） | 入库 |
| 派单文件 / 粗评 / 复核单 / 复核报告 / 结案评审 | 入库 |
| 索引 / 流水 / 台账 | 入库（整文件） |
| `data/`、真实 `state/violations.jsonl`、`*.patch.new` | **禁止入库** |

*PM（本会话） · 2026-12-14 · DS-DEV-326 派单 · O2 诊断路径 KeyError 修复*
