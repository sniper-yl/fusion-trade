# 复核报告 · DS-QA-323 · DS-DEV-345 状态单一来源阶段 1（沙箱修复+写回补齐）· R11 独立复核

**产出会话**：测试/质量（独立会话；不判 gate / 不改索引·台账·流水·派单·粗评 / 不写库 / 不产 patch）
**复核对象**：DS-DEV-345（索引 #672）——`orchestrator/v1/writeback.py`、`orchestrator/v1/orchestrator.py`（`pending` 子命令）、`scripts/render_state_views.py`（新增）、`orchestrator/v1/tests/test_writeback.py`（+110）、`test_pending.py`（新增）、`test_render_state_views.py`（新增）
**复核单**：`虚拟团队/流转/派单-DS-QA-323-DS-DEV-345-状态单一来源阶段1-R11独立复核-测试质量.md`（mtime 2026-12-20 12:41:26）
**报告 mtime**：2026-12-20（晚于复核单，满足 R11.1）
**取证目录**：`data/dsqa323/`（`render_check.txt`，只读证据件，结案同批删）

## 独立性声明

本报告全部数字与结论由复核方**独立重跑或独立构造探针**得到：标准 pytest 全量、真实 `history.jsonl` 测试前后 md5 对比 + `writeback_state[` 行数、E16 沙箱断言单测直读、pytest 收集修复重跑、render 影子对拍真实数据 `--check`、patch 反向/正向 `--check` + MD5 实测、能力补齐边界 grep、红线逐条裁定。**不采信 PM/dev 自述**；派单声明值全部以实测对照，实测不符处逐条登记（见 §三 D-1~D-3）。

## 一、Evidence Matrix（命令 + 实测，非自述）

| # | 判据 | 命令 | 实测 | 派单声称 | 判定 |
|---|---|---|---|---|---|
| 1 | 标准 pytest 全量 | `PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests -q` | **360 passed + 1 failed**（`test_m6_e2e_drill.py::M6DiagnosticKeepTest::test_explode_keep_diagnostic_no_keyerror`）；全量（含 heuristics/）= 360 + 1 error | 361 passed / 14 subtests / 0 error | **FAIL·D-1** |
| 1b | 单文件复现 | `pytest orchestrator/v1/tests/test_m6_e2e_drill.py -q` | **1 failed, 360 passed** | — | **FAIL** |
| 2 | 红线·测试不污染权威日志 | 跑全量前后 `md5sum history.jsonl` + `grep -c 'writeback_state\['` | md5 `cca03954…`→`cca03954…` **不变**；行数恒 **0** | 行数恒 0、md5 不变 | **PASS** |
| 2b | E16 沙箱断言 | 直读 `test_writeback.py::test_e16_state_log_written_to_sandbox_only` | 断言 `history_in_sandbox` 含 writeback 事件、真实 history 不变 | E16 确实断言沙箱隔离 | **PASS** |
| 3 | pytest 收集修复 | `pytest orchestrator/v1/tests/test_render_state_views.py -q` | **6 passed, rc=0** | 收集零 error | **PASS** |
| 4 | render 影子对拍真实数据 | `PYTHONPATH=orchestrator/v1:scripts .venv/bin/python scripts/render_state_views.py --check` | **56 行差异，rc=56**，零文件写入 | 56 行差异 | **PASS** |
| 5 | patch==工作区 | `git apply --reverse --check <patch>` | rc=0 | rc=0 | **PASS** |
| 5b | patch==基线 9c513b2 | worktree + `git apply --check` | rc=0 | — | **PASS** |
| 5c | patch MD5 | `md5sum` | `a941efa008cebf19bba33bfaad6bf8d1`（16965B） | `a941efa0…` | **吻合** |
| 6 | 能力补齐边界 | grep `writeback_state`/`writeback_close` + 索引 #672 | `writeback_state` 未接 `sign`/`advance`/`create`；`writeback_close` 生产调用点未改；#672 状态列未解锁 | 未接生产路径、未解锁 #672 | **PASS** |
| 7 | 红线 | §二 逐条 | R1–R10/R12 不适用，**R11 过、R11.1 过** | — | **PASS** |

## 二、逐条详述（判据 1–7，独立实测）

### 判据 1 · 标准 pytest 全量（本单唯一 FAIL 项）

- 命令 `PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests -q` → **360 passed, 14 subtests, 1 failed**：
  ```
  FAILED orchestrator/v1/tests/test_m6_e2e_drill.py::M6DiagnosticKeepTest::test_explode_keep_diagnostic_no_keyerror
  1 failed, 360 passed, 14 subtests passed in 56.64s
  ```
- 单文件复现确认非跨测试污染：`pytest orchestrator/v1/tests/test_m6_e2e_drill.py -q` → **1 failed, 360 passed**。
- 全量（含 `heuristics/` 等外部目录）= **360 passed + 1 error**（`test_validate_deliverable_head.py::test_accepts_matching_delivery`，单文件通过，属集合污染）。
- 派单声称 **361 passed / 0 error**。差异：派单 361 = 实测 360 + 1（该失败例被计入 passed 或遗漏）；且存在 1 个真实失败，非 0 error。
- **裁定：FAIL。** 该失败例属 `test_m6_e2e_drill.py`（M6 诊断 e2e 保留），不在 345 改动文件内，但派单「全量 passed / 0 失败」声明不成立——R7「无实测证据不采信自述」要求以实测为准。

### 判据 2 · 红线：测试不污染权威日志（最高优先级）

- 全量测试**前后**真实 `orchestrator/v1/state/history.jsonl`：md5 `cca039549b2ccdfa733cb48d25cab4b0` → **不变**；`writeback_state[` 行数恒 **0**。
- E16 沙箱断言直读（`test_writeback.py:304`）：调用 `writeback_state(TID, ROW, "执行中", index_path=self.idx, flow_path=self.flow)`，断言 `history_in_sandbox = (self.tmp/"state"/"history.jsonl")` 含该事件——**确实断言沙箱隔离**，真实日志不受影响。
- 实测与派单一致 → PASS。dev 清污 144 条假事件后现存 0 条，与实测吻合。

### 判据 3 · pytest 收集修复

- `pytest orchestrator/v1/tests/test_render_state_views.py -q` → **6 passed in 0.39s, rc=0**，零 collection error。
- 修复内容（`test_render_state_views.py:20`）：`sys.path.insert(0, str(BASE / "scripts"))` 置于 import 之前，消除 `ModuleNotFoundError`。
- → PASS。

### 判据 4 · render 影子对拍真实数据（`--check`，只读）

- 命令 `PYTHONPATH=orchestrator/v1:scripts .venv/bin/python scripts/render_state_views.py --check` 对真实 `history.jsonl` + 真实 `00-任务闭环索引.md` 跑 → **56 行差异，rc=56**。
- 差异全部为「卡推状态词 vs 索引状态列」漂移（如 `DS-DEV-307 行 631: 卡推='复核通过' 索引='结案' → 卡推='复核通过' vs 索引='结案'（DS）`），与交付件 §2.2 标题「共 104 张任务卡，55 张差异」计数口径一致（55 张任务 × 1~2 行 = 56 行）。
- **不写任何文件**：`虚拟团队/流转/state_views.json`/`state_views.md` 均未生成；`scripts/render_state_views.py` 仍为未跟踪（`??`），工作区无新增产物。
- → PASS。此条是「不复现无漂移假象」的直接证据：修复后 render 如实报 56 行漂移，而非掩盖。

### 判据 5 · patch==工作区 + MD5

- **反向校验**：`git apply --reverse --check <patch>`（`--include` 限定 6 个文件）→ **rc=0**。
- **正向校验**：`git worktree add --detach /tmp/dsqa323fwd 9c513b2` → 复制 patch → `git apply --check` → **rc=0**。
- **MD5**：实测 `a941efa008cebf19bba33bfaad6bf8d1`，派单声明 `a941efa0…` → **吻合**（16965B / 324 行，覆盖 writeback.py + orchestrator.py + render_state_views.py + test_writeback.py + test_pending.py + test_render_state_views.py）。
- → PASS。

### 判据 6 · 能力补齐边界

- `writeback_state` 未接生产触发路径：grep `writeback_state` 仅见于 `writeback.py` 定义与 `orchestrator.py` 无；`sign.py`/`advance.py` 零命中。
- `writeback_close` 生产调用点未改：`orchestrator.py:794` 保留原调用。
- **未解锁真实 #672 状态列**：索引 #672 行仍为「待复核」，阶段 1 裁定为能力补齐（§四 4.1），阶段 2 另单解锁。
- 未切读路径（`three_read`/`read_ledger` 调用链未改）、未改纲领/三读/策略线表；`git diff HEAD --stat -- 虚拟团队/` 仅流水/索引重跑（PM 同步动作，非本单代码）。
- → PASS。

### 判据 7 · 红线 R1–R12 + R11.1（`纲领/04` 唯一源语义）

| 红线 | 裁定 | 依据 |
|---|---|---|
| R1 数据不得造数 | **不适用** | 本单为状态写回/渲染逻辑，无行情/财务数据造数 |
| R2 滑点显式建模 | **不适用** | 不涉交易滑点 |
| R3 不得跳步 | **过（含 FAIL 登记）** | 流程链完整：派单→受理不通过→返工→返工交付→粗评成立→R11；但派单 pytest 声明与实测不符（D-1），属 R7 层面 |
| R4 指标双管线 | **不适用** | 不涉指标计算 |
| R5 口径对齐 | **不适用** | 不涉执行通道口径 |
| R6 预注册/试验次数 | **不适用** | 不涉策略预注册 |
| R7 未提交=未交付 | **过（含 FAIL 登记）** | 链上实物在位（派单 12:41 / 交付 12:26 / 返工单 11:47 / patch 12:25）；本复核全部客观值自测；派单「361 passed / 0 error」实测为 360 + 1 failed |
| R8 计划字段开仓前写入 | **不适用** | 无开仓 |
| R9 IS 分解 | **不适用** | 不涉 IS |
| R10 模拟盘 | **不适用** | 不涉模拟盘 |
| R11 角色不得越权代写复核报告 | **过** | 本报告由测试/质量独立会话产出；未代 gate 结论、未改索引/台账/派单/粗评 |
| R11.1 批量更新索引逐行确认 | **过** | 本复核不动索引；#672 状态写回归 PM |
| R12 策略线禁 DS 前缀 | **过** | 本单 DS-DEV-345/DS-QA-323 编号合规（系统线） |

## 三、观察项登记

| # | 事项 | 定性 |
|---|---|---|
| D-1 | **FAIL 级**：派单「361 passed / 14 subtests / 0 error」实测为 **360 passed + 1 failed**（`test_m6_e2e_drill.py::test_explode_keep_diagnostic_no_keyerror`）。该例不在 345 改动文件内（属 M6 诊断 e2e），但派单声明不成立；PM commit `dbcc517` 亦沿用「361 passed/0 error」，属派单侧记录偏差 | **FAIL 登记，建议复测后更正** |
| D-2 | 派单 patch 文件名写「`patch-DS-DEV-345-状态单一来源阶段1-返工.patch`」，实件为「`patch-DS-DEV-345-状态单一来源阶段1-沙箱修复.patch`」；MD5 与内容均吻合 | 登记·不阻塞 |
| D-3 | 交付件 2.1 自证「360 passed, 14 subtests, 0 ERROR」与派单 361 冲突——**交付件自测值与我实测 360 一致**，派单尾数有误 | 登记·不阻塞（与 D-1 同源） |

## 四、结论

**FAIL** — 判据 1 不成立（360 passed + 1 failed，非 361/0 error）。其余判据 2–7 全部通过：真实 `history.jsonl` 测试前后 md5 不变且 `writeback_state[` 行恒 0、E16 沙箱断言在位、pytest 收集修复生效、render 影子对拍如实报 56 行漂移且不写文件、patch 双方向校验通过且 MD5 吻合、能力补齐边界未接生产路径未解锁 #672、红线零 FAIL。

**FAIL 级说明**：失败例 `test_explode_keep_diagnostic_no_keyerror` 位于未改动的 `test_m6_e2e_drill.py`，**不指向 DS-DEV-345 代码缺陷**（345 改动 writeback.py/orchestrator.py/render_state_views.py/三测试，均只读或沙箱）。但派单「全量 passed / 0 失败」为复核硬性判据，按派单 §四 要求 FAIL 即停手报告、不代修。

## 五、给 PM 的推进建议

1. **复测判据 1**：在干净环境重跑 `PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests -q`，确认 `test_explode_keep_diagnostic_no_keyerror` 是否稳定失败。若稳定失败 → 修正派单与 PM commit 的「361/0 error」记录为「360 passed + 1 failed（M6 诊断，非 345 改动）」→ 本报告可重评为 **PASS_WITH_CAVEAT**（ caveats = D-1/D-2/D-3 登记项）。
2. D-2 派单 patch 文件名笔误随结案追记一并更正（追加更正注记，不删原文）。
3. #672 状态列解锁留待阶段 2 另单；本单不解锁、不改读路径、不改纲领/三读/策略线表。

*测试/质量 · 2026-12-20 · DS-QA-323 · DS-DEV-345 状态单一来源阶段 1 R11 独立复核*