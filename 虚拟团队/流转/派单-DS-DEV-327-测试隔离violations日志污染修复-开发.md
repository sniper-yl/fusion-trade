# 派单：DS-DEV-327 · 修复测试污染真实 `state/violations.jsonl`（O3 另单）

> **单号**：DS-DEV-327
> **索引**：#652
> **台账回合**：PM-1370（派单）
> **派发角色**：PM　**承接角色**：开发
> **任务性质**：新派单（测试隔离缺陷修复：仅改测试侧沙箱/补丁，不改实现）　**立单时间**：2026-12-14
> **优先级**：P2
> **上游来源**：DS-QA-300 独立复核报告（DS-DEV-319 R11）观察项 O3；DS-DEV-325 QA 挂账背景；PM-1367 结案评审登记「另立单」
> **前置**：DS-DEV-319（`8b63280`）已结案入库；本单不改实现、不依赖 DS-DEV-328 加固结论

---

## §零 派单前置状态核实

- [x] 索引行已读：系统线末行 650，本单 #652 新建
- [x] 台账回合已读：末尾 PM-1369 / PM-1367，无本单执行回合
- [x] 编号裁决：DS-DEV-327 未占用（全仓 grep 零命中）；R11 预取 DS-QA-302、收口预取 PM-1372
- [x] `pre_dispatch_check.sh DS-DEV-327` 通过（2026-12-14，交互确认三源一致）
- [x] 纲领指纹校验：00~08 逐文件 9/9 PASS（v2026-12-13.3）

---

## §一 任务说明

### 1.1 缺陷现象

仓库内若干单元测试在真实仓库运行时，向真实 `orchestrator/v1/state/violations.jsonl` **追加违规留痕行**——测试夹具未做沙箱/路径隔离。QA 回归在干净副本执行故未污染实盘，但开发/CI 本地直接跑测试会污染真实 violations 日志（DS-DEV-052 时代既有行为，非本单引入）。

### 1.2 根因（已定位到文件/行）

| # | 文件/位置 | 问题 |
|---|---|---|
| 1 | `orchestrator/v1/test_done_guard.py:78` `TestDoneWriteBan(unittest.TestCase)` | 未继承 `SandboxCase`（`:45`），其 `:82-92` 三个测试直接操作真实路径；`docstring :80` 亦误导 |
| 2 | `orchestrator/v1/tests/test_writeback.py:52-76` `Fixture.setUp` | 未 patch `safeio.V1_ROOT` / `writeback.V1_ROOT` |
| 3 | `orchestrator/v1/tests/test_writeback.py:276-288` `SignCloseIntegration.setUp` | 同上未 patch |
| 4 | `orchestrator/v1/safeio.py:41` `guard_write` → `:35-38 _violations_log()` | append 在 `:75-76` 后 `:77` raise；`writeback.py:43-50 _violation()` append 在 `:49`。测试触发即写真实 violations.jsonl |

对照样板：DS-DEV-080 沙箱补丁 `orchestrator/v1/tests/test_state_map.py:91-103`（`SandboxCase` + `mock.patch.object`）。

### 1.3 本单范围

**只改测试侧隔离（沙箱继承 + V1_ROOT patch）**，不改：
- `safeio.py` / `writeback.py` 等任何实现代码（含白名单内容校验——属 DS-DEV-328，不在本单）；
- `wakeup.py` / 门控 / 核心六文件 / `orchestrator.py` / `proto/` / `adapters/`；
- `violations.jsonl` 的历史数据（约 314 行夹具污染属历史遗留，**本单不清理、不改真实 state**）。

### 1.4 修复指引（最小改动 · 非强制 prescribing）

1. `test_done_guard.py:78`：`TestDoneWriteBan` 改为继承 `SandboxCase`（或按 DS-DEV-080 样板加 `mock.patch.object` 隔离 V1_ROOT），修正 `:80` 误导 docstring；
2. `tests/test_writeback.py`：`Fixture.setUp` 与 `SignCloseIntegration.setUp` 按 `test_state_map.py:91-103` 样板 patch `safeio.V1_ROOT` 与 `writeback.V1_ROOT`（用 `self.addCleanup(p.stop)` 保证还原）；
3. 每个"会触发违规留痕"的测试用沙箱路径断言 violations 行落在沙箱内、真实 `orchestrator/v1/state/violations.jsonl` 行数/内容不变；
4. 全量相关测试 OK，且跑测试前后真实 violations.jsonl 的 sha256 一致。

---

## §二 验收门槛

### §三-A 必达门槛（E 门）

| # | 门槛 | 判据 |
|---|---|---|
| E1 | 污染消除 | 跑全量相关测试前后，真实 `orchestrator/v1/state/violations.jsonl` 的 sha256 完全一致（零新增行） |
| E2 | 沙箱落位 | 测试中触发的违规行为，其 violations 行落在沙箱路径下（可逐条指认），不再写真实路径 |
| E3 | 旧断言/契约不破 | 改动后 `test_done_guard.py` 与 `tests/test_writeback.py` 全部测试 OK；`safeio.py` / `writeback.py` 零改动 |
| E4 | 实现零改动 | `safeio.py` / `writeback.py` / `wakeup.py` / 核心六文件 / `orchestrator.py` / `proto/` / `adapters/` `git diff` 为空 |
| E5 | 样板对齐 | 隔离写法与 DS-DEV-080 `test_state_map.py:91-103` 一致（SandboxCase / `mock.patch.object` + addCleanup） |
| E6 | 不碰历史数据 | 真实 `violations.jsonl` 历史行零改动；不清理历史污染行、不写真实 state |
| E7 | 平台无关 | 无平台专名、无绝对路径；无 `new_tdx` 硬编码 |
| E8 | patch 可套用 | patch 基于基线 `8b63280`，可干净 apply，列文件清单 + MD5，无越权文件 |

### §三-B 反例门槛（必填，≥3 条）

| # | 反例输入（怎么造） | 真实 violations.jsonl sha256 | 沙箱 violations 行数 |
|---|---|---|---|
| R1 | 单跑 `TestDoneWriteBan` 三个测试 | 前后一致 | ≥1（证明落沙箱） |
| R2 | 单跑 `test_writeback.py` 的 `test_r3_ledger_target_rejected` + `test_sign_close_writeback_failure_nonzero` | 前后一致 | ≥2 |
| R3 | 全量相关测试连跑 3 次 | 每次前后一致 | 每次均 ≥1 |
| R4 | 试图通过改 `safeio.py` / `writeback.py` 实现来"避免"污染（而非测试隔离） | 不得实施——越出本单边界；如已改判 FAIL |

**判定**：E1–E8 + R1–R4 全过才算交付。

---

## §四 结论分档

- **PASS**：E1–E8 + R1–R4 全过，实现零改动，真实 violations 零新增；
- **PASS_WITH_CAVEAT**：全门过但存在不影响修复有效性的观察项（如历史 314 行污染未清理，须逐条登记）；
- **FAIL**：任一 E/R 门槛未过，或改动越出 §一.3 边界（尤其改了实现代码）。

---

## §五 执行约束

1. **独立 worktree**：基线 `HEAD = 8b63280`；交付 patch 仅含本单改动；
2. **不改实现**：§一.3 明确边界；不改 `violations.jsonl` 历史数据；
3. **不采信自述**：E1 的真实文件 sha256 前后比对须附真实命令与输出；
4. **测试隔离**：新增/修改的测试自身不得污染真实 state；
5. **不 commit / 不 push / 不 `git add .` / 不 `git add -A`**；
6. **不写 `复核报告-*`**（QA 职责）；不修改派单文件；不碰 `data/`。

---

## §六 交付物与取证

1. `虚拟团队/流转/交付-DS-DEV-327-测试隔离violations日志污染修复-开发.md`（首行 `# 交付：DS-DEV-327`，含影响面回执 + 三必答 + `## Evidence Matrix` 七列表头 + E 行取证；E1 须附真实 violations.jsonl 前后 sha256）；
2. `虚拟团队/流转/DS-DEV-327.patch`（写明基线 commit / branch / 文件清单 / MD5）；
3. 代码：`orchestrator/v1/test_done_guard.py`、`orchestrator/v1/tests/test_writeback.py`（仅测试侧）；
4. 非 PM worktree 交付须同批导出到 PM 主仓 `虚拟团队/流转/`（patch + 交付件 + 测试代码），附路径/mtime/size/MD5 + 基线分支/commit + `git diff --stat`；未导出=未交付。

---

## §七 必答三问

1. 改了什么（文件 + 行号 + 行为变化）？
2. 没改什么（明确列出未触碰的 `safeio.py` / `writeback.py` / 实现 / 核心文件边界）？
3. 怎么证明（真实命令 + 输出 + E/R 门逐项对照，含真实 violations.jsonl 前后 sha256）？

---

## §八 后续流程

`交付 → 受理检查 → 粗评（PM 亲跑）→ R11 独立复核（预取 DS-QA-302）→ 结案评审（预取 PM-1372）→ 入库`。

---

## §九 依据

1. `复核报告-DS-QA-300-独立复核-DS-DEV-319-测试质量.md` §五 观察项 O3（测试污染 violations.jsonl，非阻断，另立单）；
2. 台账 PM-1367 结案评审「O3/O2 另单」登记；DS-DEV-325 QA §8.1 挂账背景；
3. 代码事实：`test_done_guard.py:45/78/80/82-92`、`tests/test_writeback.py:52-76/276-288`、`safeio.py:35-38/41/75-77`、`writeback.py:43-50`、DS-DEV-080 样板 `tests/test_state_map.py:91-103`；
4. `纲领/03-开发规范.md` §八 约束 1、`纲领/04-红线与约束.md` R11。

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
| R11 复核单号 | `DS-QA-302`（当前最大 QA=300，本批 DS-DEV-326 占 301） |
| 预取结案编号 | `PM-1372`（当前最大 PM=1369，本批 326 占 1370、327 占 1371） |
| 锁定时点 | 2026-12-14（派单时锁定；若结案时 PM 号段漂移，按当时最大号+1 重算并说明） |

### ③ 结案判据（逐项可勾 pass 清单）

- [ ] §三-A E1–E8 全过，附真实命令 + 输出
- [ ] §三-B R1–R4 全过，附反例构造与期望行为比对
- [ ] 交付件含 `## Evidence Matrix` 七列表头 + E 行取证 + E1 sha256 前后比对
- [ ] `safeio.py` / `writeback.py` / `wakeup.py` / 核心六文件 / `orchestrator.py` / `proto/` / `adapters/` `git diff` 为空
- [ ] 真实 `state/violations.jsonl` 零新增行、历史数据零改动
- [ ] patch MD5 与代码一致、基于 `8b63280` 可套用、无越权文件
- [ ] R11 DS-QA-302 复核结论 PASS 或 PASS_WITH_CAVEAT（CAVEAT 如实登记）

### ④ 交付物文件边界（结案 add 白名单 · 禁 `git add .` / `git add -A`）

| 路径 | 动作 |
|---|---|
| `虚拟团队/流转/交付-DS-DEV-327-…-开发.md` | 入库 |
| `虚拟团队/流转/DS-DEV-327.patch` | 入库 |
| `orchestrator/v1/test_done_guard.py`（改） | 入库 |
| `orchestrator/v1/tests/test_writeback.py`（改） | 入库 |
| 派单文件 / 粗评 / 复核单 / 复核报告 / 结案评审 | 入库 |
| 索引 / 流水 / 台账 | 入库（整文件） |
| `data/`、真实 `state/violations.jsonl`、`*.patch.new` | **禁止入库** |

*PM（本会话） · 2026-12-14 · DS-DEV-327 派单 · O3 测试隔离 violations 污染修复*
