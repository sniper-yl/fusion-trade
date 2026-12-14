【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：DS-DEV-325（基线失败对齐：权威文件写权契约 safeio 白名单 vs test_authority_files_forbidden）｜ 对应复核单：`虚拟团队/流转/复核单-DS-QA-299-独立复核-DS-DEV-325-测试质量.md` ｜ 本报告 mtime：2026-12-14 09:57 +0800

—— 一、功能与测试 ——
用例通过率：100%（test_state_map 17/17；root discover 50/50；回归三件套 61/61；test_done_guard 12/12；合计 73/73）
全量测试：已跑（详见 §三 实测命令与输出）
功能缺陷：无。本次修复消除的是**基线既有失败**（`test_authority_files_forbidden`，DS-DEV-312 白名单已放开索引/流水而测试未同步），非新增功能；修复后无回归。

—— 二、红线与约束（独立复核）——
红线逐条：R1 通过 / R2 通过 / R3 通过 / R4 通过 / R5 通过 / R6 通过 / R7 通过 / R8 通过 / R9 通过 / R10 通过 / R11 通过 / R12 通过 / R11.1 通过
约束逐条：C1 符合 / C2 符合 / C3 符合 / C4 符合 / C5 符合 / C6 符合 / C7 符合 / C8 符合
数据抽查：不适用（本单不触碰行情/因子/复权数据；fusiontrader.db、store_str_minute_history.db、new_tdx 副本均未读未写）
指标抽查：不适用（无指标计算）
口径校验抽查：不适用（无落库数据）

结论：放行

> 注：放行 = 本单 R11 独立复核通过，可进入结案评审（预取 PM-1365）；**QA PASS ≠ PM 粗评 ≠ 入库签字 ≠ 已入库**，入库由 PM 结案批次统一执行。

---

## 0. 复核范围与独立性声明

- **复核单**：`虚拟团队/流转/复核单-DS-QA-299-独立复核-DS-DEV-325-测试质量.md`（PM-1363 派单，R11 独立复核，代码类）。
- **交付件三源**：
  1. `虚拟团队/流转/交付-DS-DEV-325-基线失败对齐权威文件写权契约-开发.md`（mtime 2026-12-14 07:22:43 +0800，11351 B）
  2. `虚拟团队/流转/DS-DEV-325.patch`（2866 B，MD5 `ad728173ef5b90ddad8d673e008dd2fc`，mtime 2026-12-14 07:21:34 +0800）
  3. 取证件 `data/dsdev325/`（run_r_counter.py + 6 件日志）
- **PM 粗评**：`虚拟团队/流转/粗评-DS-DEV-325-基线失败对齐权威文件写权契约-PM.md`（PASS，PM 亲跑受理检查）。
- **独立性**：按 `agents/测试质量.md` 与 R11，**不采信开发/PM 自述**。以下全部为 QA 自建 worktree、QA 自建探针、QA 自跑命令的实测结果；开发/PM 提供的日志仅作对照，不作为判据。
- **约束遵守**：只读复核，未改交付代码，未 commit/push，未替开发补交付件，未代写 DONE 回执（回执 `sessions/qa/DONE_DS-DEV-325.md` 由本会话按复核单 §五 落盘，属复核单明令产出）。

## 1. 三源一致核对（QA 独立核）

| 项 | QA 实测 | 交付件声明 | 一致 |
|---|---|---|---|
| patch MD5 | `ad728173ef5b90ddad8d673e008dd2fc` | `ad728173ef5b90ddad8d673e008dd2fc` | ✓ |
| `git apply --check` | rc=0 | rc=0 | ✓ |
| 命中面 | 恰 1 文件 `orchestrator/v1/test_state_map.py` | 1 文件 | ✓ |
| 行变更 | +26 / −4 | +26 / −4 | ✓ |
| 证据文件 MD5（7 件） | 与 Evidence Matrix 逐位一致 | 见 §7 | ✓ |

复核单 mtime（09:38:47）晚于交付件（07:22:43）与 patch（07:21:34），满足 R11.1 时序；本报告 mtime（09:57:27）晚于复核单与交付件，满足 R11.1。

## 2. 根因复核

交付件定位：DS-DEV-312 把索引/流水加入 `safeio.guard_write` 白名单（safeio.py:50-59，`allowed_update` 放行走 `return rp`），但 `test_authority_files_forbidden` 仍按旧契约断言三文件一律 `assertRaises(SafeWriteError)`。

QA 实测 `safeio.py` 基线 `3d2a99e` 与 patch 套用后**完全相同**（`git diff 3d2a99e -- safeio.py` 空输出），确认根因确在**测试侧未同步实现契约**，而非 safeio 逻辑有误。定位准确。

## 3. 正向门槛 E1–E7（QA 独立重跑）

QA 自建两个 worktree（`/tmp/qa299-base` 打 patch、`/tmp/qa299-baseline` 无 patch），基线均为 `3d2a99e`，`git diff --stat 3d2a99e` 空 = 真干净。

### 3.1 基线既有失败复证（无 patch，先证该失败非本单引入）

```
$ cd /tmp/qa299-baseline/orchestrator/v1
$ python3 -m unittest test_state_map.TestSafeWriteGuard.test_authority_files_forbidden -v
AssertionError: SafeWriteError not raised          # 行 109，与交付件 E5_before 一致
Ran 1 test ... FAILED (failures=1)

$ python3 -m unittest test_state_map
Ran 16 tests in 0.017s
FAILED (failures=1)

$ python3 -m unittest discover -s . -t . -p "test_*.py"
Ran 49 tests in 0.784s
FAILED (failures=1)
```

**结论**：`SafeWriteError not raised` 在干净基线 `3d2a99e` 稳定复现，系基线既有失败，非本单引入。

### 3.2 修复后（QA 套用 patch 重跑）

```
$ cd /tmp/qa299-base/orchestrator/v1          # 3d2a99e + DS-DEV-325.patch
$ python3 -m unittest test_state_map
.................
Ran 17 tests in 0.020s
OK

$ python3 -m unittest tests.test_adapters tests.test_writeback tests.test_min_loop_contract
Ran 61 tests in 1.360s
OK

$ python3 -m unittest test_done_guard
Ran 12 tests in 0.050s
OK

$ python3 -m unittest discover -s . -t . -p "test_*.py"
Ran 50 tests in 0.945s
OK
```

| 项 | 基线（无 patch） | 修复后（QA 复跑） | 交付件声称 |
|---|---|---|---|
| test_state_map | Ran 16, failures=1 | **Ran 17 OK** | Ran 17 OK ✓ |
| 回归三件套 | — | **Ran 61 OK** | Ran 61 OK ✓ |
| test_done_guard | — | **Ran 12 OK** | Ran 12 OK ✓ |
| root discover | Ran 49, failures=1 | **Ran 50 OK** | Ran 50 OK ✓ |
| 合计 | — | **73 全绿** | 73 全绿 ✓ |

**E5/E6 判定：通过**（QA 独立复跑，与交付件一致）。

### 3.3 E1/E2/E3 独立实证（QA 自建探针 `/tmp/qa299_probe.py`，9/9 PASS）

```
[PASS] e1   05-台账.md -> SafeWriteError + violations records=1
[PASS] e2   00-任务闭环索引.md -> guard_write 返回 f.resolve()
[PASS] e3   01-任务变更流水.md -> guard_write 返回 f.resolve()
[PASS] e4   白名单成员边界 +「实现待加固」标注在位
[PASS] r1   台账拒写（op=r1_probe）+ 留痕
[PASS] r2   DONE_* 拒写
[PASS] r3   内容校验边界标注
[PASS] r4   元验证：改回旧形态 -> FAILED；恢复 -> OK
[PASS] r5   /tmp/outside_repo_probe.json -> 越界写目标 SafeWriteError
=== QA 独立探针: 9 PASS / 0 FAIL ===
```

**E1/E2/E3 判定：通过**。台账拒写且 `violations.jsonl` 留痕 `records=1`；索引/流水返回路径、不抛错。

### 3.4 E4 契约锁定

`test_authority_whitelist_boundary`（新增）断言：索引/流水放行（`assertEqual(p, f.resolve())`）、台账 `assertRaises(SafeWriteError)`。docstring 显式标注实现现状：

> 「实现现状（显式标注「实现待加固」）：safeio.guard_write 仅按文件名放行（safeio.py:50-59），未校验写入内容是否确为 status_word/flow_water 更新；内容校验属行为变更，另立加固单（派单 §1.3）。本断言锁定白名单**成员边界**（恰为这两个文件放行、台账拒写），不依赖 safeio 当前实现细节，实现加固后本断言仍成立；不得据此放行越权写。」

**E4 判定：通过**——成员边界锁定 + 实现现状显式标注，非静默放行。

### 3.5 E7 patch 可套用

`git apply --check` rc=0 → `git apply` rc=0 → `git diff --stat 3d2a99e -- orchestrator/v1/test_state_map.py` = `1 file changed, 26 insertions(+), 4 deletions(-)`。MD5 与交付件一致。

**E7 判定：通过**。

## 4. 反例门槛 R1–R5（QA 独立实证）

| # | 反例输入 | 期望行为 | QA 实测 |
|---|---|---|---|
| R1 | `guard_write(05-台账.md, op="r1_probe")` | 抛 SafeWriteError + violations 留痕 records=1 | `[PASS] r1` ✓ |
| R2 | `guard_write(DONE_DS-DEV-052.md)` | 抛 SafeWriteError（代写禁令） | `[PASS] r2` ✓ |
| R3 | 对索引/流水写非 status_word/flow_water 内容 | 断言锁定成员边界 + 显式标注「实现待加固」 | `[PASS] r3` ✓ |
| R4 | 把放行断言改回旧三文件一律拒写形态 | 该用例 FAILED（证明非恒真/恒假），恢复后 OK | `[PASS] r4` ✓ |
| R5 | `guard_write(/tmp/outside_repo_probe.json)` | 抛 SafeWriteError（relative_to 仍生效） | `[PASS] r5` ✓ |

**R4 元验证细节**：QA 把 `test_authority_whitelist_boundary` 内的 `p = safeio.guard_write(f); self.assertEqual(p, f.resolve())` 替换回 `with self.assertRaises(SafeWriteError): safeio.guard_write(f)`，`test_state_map.TestSafeWriteGuard.test_authority_whitelist_boundary` 即 `FAILED`；恢复原文件后复跑 `OK`（`md5sum` 校验恢复前后逐位一致）。证明新断言具备真实校验力，非恒真/恒假占位。

**R1–R5 判定：5/5 全过**。

## 5. 「仅改测试不改实现」核（QA 独立 diff）

```
$ cd /tmp/qa299-base
$ git diff 3d2a99e -- orchestrator/v1/safeio.py          # 空
$ git diff 3d2a99e -- state_map.py v1bridge.py three_read.py heartbeat.py sign_gate.py safeio.py orchestrator.py orchestrator/proto/   # 空
$ git diff --stat 3d2a99e
 orchestrator/v1/state/violations.jsonl | 21 +++++++++++++++++++++
 orchestrator/v1/test_state_map.py      | 30 ++++++++++++++++++++++++++----
 2 files changed, 47 insertions(+), 4 deletions(-)
```

第二行 `violations.jsonl` 是**测试运行产物**（`test_violation_logged` 等用例向 v1 内部 `state/` 写入），非 patch 内容、非交付改动：

- 该文件在 `git ls-files` 中**已被追踪**（基线即存在，非本次新增）；
- 其记录时间戳为 `2026-12-03T05:22:42Z` 等，远早于本单日期，属历史测试残留；
- QA 在 baseline worktree `/tmp/qa299-baseline` 同样观察到该文件存在且持续写入 → 证明其为正常测试产物，与本单无关。

patch 内容审计：`grep -nE "git (commit|push|add)|05-台账|00-任务闭环索引|01-任务变更流水" DS-DEV-325.patch` 仅命中测试用例中对这些路径的**断言引用**（`safeio.guard_write(REPO_ROOT / "虚拟团队/05-台账.md")`），无 commit/push/add 操作、无触真实写入口。

**判定：通过**——改动严格限定于 `test_state_map.py`（+26/−4），safeio.py 一字未改，核心六文件 + `orchestrator.py` + `proto/` 零改动。

## 6. 索引 / 流水 / 台账状态（QA 只读核查）

- `虚拟团队/流转/00-任务闭环索引.md` 行 **650**：`DS-DEV-325 … 状态 = 待复核` ✓（与 R11 阶段一致，未越权推进）。
- `虚拟团队/05-台账.md` 末尾 3 回合：PM-1363 派单 + PM-1363 续粗评/派 R11，R11 预取 DS-QA-299、收口预取 PM-1365 ✓。
- QA 未写索引/流水/台账（本单为复核性质，台账落账由 PM 结案回合统一处理）。

## 7. 证据清单（QA 自建，可复跑）

| 命令 | 工作区 | 输出 |
|---|---|---|
| `md5sum DS-DEV-325.patch` | PM 主仓 | `ad728173ef5b90ddad8d673e008dd2fc` |
| `git worktree add --detach /tmp/qa299-base 3d2a99e` + `git apply --check` + `git apply` | QA 自建 | rc=0, rc=0 |
| `git diff --stat 3d2a99e`（cleanliness） | /tmp/qa299-base | 空（真干净） |
| `python3 -m unittest test_state_map` | /tmp/qa299-base | Ran 17 … OK |
| `python3 -m unittest tests.test_adapters tests.test_writeback tests.test_min_loop_contract` | /tmp/qa299-base | Ran 61 … OK |
| `python3 -m unittest test_done_guard` | /tmp/qa299-base | Ran 12 … OK |
| `python3 -m unittest discover -s . -t . -p "test_*.py"` | /tmp/qa299-base | Ran 50 … OK |
| `python3 -m unittest test_state_map.TestSafeWriteGuard.test_authority_files_forbidden -v` | /tmp/qa299-baseline | `SafeWriteError not raised` / FAILED |
| `python3 -m unittest test_state_map` | /tmp/qa299-baseline | Ran 16 … FAILED (failures=1) |
| `python3 -m unittest discover -s . -t . -p "test_*.py"` | /tmp/qa299-baseline | Ran 49 … FAILED (failures=1) |
| `python3 -I /tmp/qa299_probe.py` | /tmp/qa299-base | 9 PASS / 0 FAIL |
| `git diff 3d2a99e -- safeio.py … orchestrator/proto/` | /tmp/qa299-base | 空 |
| `md5sum data/dsdev325/*` | PM 主仓 | 7 件与交付件 Evidence Matrix 逐位一致 |

## 8. 范围外登记（非本单缺陷，不阻断）

1. **白名单内容校验加固（另立单）**：`safeio.guard_write` 当前仅按文件名放行索引/流水（safeio.py:50-59 `allowed_update`），**未校验写入内容是否确为 status_word/flow_water 更新**。本单按派单 §1.3 不改实现，仅以 `test_authority_whitelist_boundary` 锁定成员契约并标注「实现待加固」。**若后续有人绕过契约向索引/流水写入非 status_word/flow_water 内容，守卫不会拦截**。建议 PM 评估另立加固单——本项不阻断本单，但属于已识别的守卫缺口，应挂账而非遗忘。
2. **root discover 用例数 49→50**：新增 1 条边界用例属预期增长，非回归。
3. **`violations.jsonl` 历史残留**：`state/violations.jsonl` 含 2026-12-03/12-04/12-08/12-11/12-13 的历史测试写入记录。QA 实测 2026-12-14 日期记录：打 patch worktree 21 行、无 patch baseline worktree 2 行 → 本单测试运行净增约 19 行，属正常测试产物，非数据污染；按 `纲领/07` 数据字典，该文件为违规留痕而非业务数据，不影响本单结论。

## 9. 复核结论

**PASS，放行。**

- 基线既有失败 `test_authority_files_forbidden`（`SafeWriteError not raised`）已在干净基线 `3d2a99e` 复证为本单之前即存在；修复后 test_state_map 17/17、root discover 50/50、回归 73/73 全绿。
- 测试与 DS-DEV-312 后的 safeio 白名单契约对齐：台账仍拒写 + 留痕，索引/流水放行。
- 新增边界用例锁定白名单成员边界，并显式标注实现现状「实现待加固」，未越权改实现。
- R1–R5 反例全部通过，元验证（R4）证明新断言具备真实校验力。
- 改动严格限定于 `test_state_map.py`（+26/−4），safeio.py 与核心实现零改动；无 commit/push，无触真实权威文件。
- 红线 R1–R12 + R11.1 全部通过，约束 C1–C8 全部符合；红线触碰 0。

**下一步**：结案评审（预取 PM-1365）→ PM 统一入库。QA 不代签 close。

*测试/质量 · 2026-12-14 · DS-QA-299 · PASS*
