# 交付：DS-DEV-325 · 基线失败对齐（权威文件写权契约：safeio 白名单 vs test_authority_files_forbidden）

- 单号：DS-DEV-325（派单：`虚拟团队/流转/派单-DS-DEV-325-基线失败对齐权威文件写权契约-开发.md`，执行范围 = 派单 §一、§五）
- 角色：开发工程师
- 日期：2026-12-14
- 工作区：独立 git worktree `/tmp/dsdev325-wt`，branch `dev/dsdev325`，基线 commit `3d2a99e`（PM-1361 DS-DEV-318 结案补记）
- PM 主仓落点（按 05 §一非 PM worktree 交接硬规则同批导出）：
  - 交付件：`虚拟团队/流转/交付-DS-DEV-325-基线失败对齐权威文件写权契约-开发.md`（本文件）
  - patch：`虚拟团队/流转/DS-DEV-325.patch` · 2866 B · MD5 `ad728173ef5b90ddad8d673e008dd2fc` · mtime 2026-12-14 07:21:34
  - 取证件目录：`data/dsdev325/`（data/ 永不进 git，规则合规；清单见 Evidence Matrix）
- patch 基线事实：`git diff --stat 3d2a99e` = **1 file changed, 26 insertions(+), 4 deletions(-)**（仅 `orchestrator/v1/test_state_map.py`，零删除、零改写既有行）
- 台账取号：本单为开发会话，按硬约束不写台账，回部落账归 PM（结案预取编号 PM-1365，见派单 §十）

## 一、影响面声明回执（05 §十.1）

本单声明影响面 = 派单 §二 一行文件，实际改动逐文件一致，范围外零改动：

| # | 文件 | 性质 | 行数 | MD5 |
|---|---|---|---|---|
| 1 | `orchestrator/v1/test_state_map.py` | 修改 | +26 / −4（仅 `test_authority_files_forbidden` 重写 + 新增 `test_authority_whitelist_boundary`） | 以 patch 为准（`git diff` 导出，MD5 见上） |

**回执：实际改动与声明一致，范围外零改动。** 核心六文件（state_map/v1bridge/three_read/heartbeat/sign_gate/safeio）+ `orchestrator/proto/` + `orchestrator.py` 对基线 `git diff` 为空（E6 实测 0 行）；`safeio.py` 一字未改（派单 §五.3）；真实索引/流水/台账零接触（测试只用 override 夹具 + 沙箱 V1_ROOT）；未 commit / 未 push；未用 `git add .` / `-A`。

## 二、【交付】三必答

1. **数据口径声明**：不适用——本单不触碰行情/因子/复权数据，`fusiontrader.db`、`store_str_minute_history.db`、`new_tdx` 副本一律未读未写。唯一磁盘写入面 = 测试沙箱临时目录（tempfile）与取证实测探针沙箱，真实索引/流水/台账仅以 `guard_write` 只读校验方式验证（全程未写）。
2. **指标来源声明**：不适用——本单无指标计算。文中全部数字（用例数 16→17 / 回归 73 / root discover 50 / MD5 / 退出码）均来自本会话命令实测，取证日志落盘于 `data/dsdev325/`。
3. **未成交记录声明**：不适用——本单非选择/交易链路，无成交、无候选池、无回测。

## 三、改了什么 / 怎么验收 / 自查结果

### 3.1 改了什么（仅 `orchestrator/v1/test_state_map.py`，+26/−4）

- **`test_authority_files_forbidden`（重写，对齐 DS-DEV-312 后写权契约）**：
  - E1：`05-台账.md` 仍 `assertRaises(SafeWriteError)`（白名单不含台账，契约不变）；
  - E2/E3：`00-任务闭环索引.md` 与 `01-任务变更流水.md` 改为断言**放行**——`guard_write` 返回路径（`assertEqual(p, f.resolve())`）、不抛 `SafeWriteError`。
- **新增 `test_authority_whitelist_boundary`（E4/R3 用途边界契约锁定）**：
  - 白名单成员边界：恰为索引/流水两文件放行、台账拒写；
  - 实现现状显式标注「**实现待加固**」：`safeio.guard_write`（safeio.py:50-59）仅按文件名放行、未校验写入内容是否确为 status_word/flow_water 更新；内容校验属行为变更，另立加固单（派单 §1.3），本断言锁定**契约**（成员边界）不依赖实现细节，实现加固后仍成立；不得据此放行越权写。
- 其余 14 个用例、`setUp/tearDown`、两个 DONE/越界/留痕用例零改动。

### 3.2 怎么验收（PM/复核按此复跑）

前置：PM 主仓干净工作区 `git apply --check 虚拟团队/流转/DS-DEV-325.patch` 通过后 `git apply`。复跑命令：

```bash
cd orchestrator/v1
python3 -m unittest test_state_map                 # 预期 Ran 17 … OK（修复前 16 用例 1 失败，见 E5 before 日志）
python3 -m unittest tests.test_adapters tests.test_writeback tests.test_min_loop_contract   # 预期 Ran 61 … OK
python3 -m unittest test_done_guard               # 预期 Ran 12 … OK
python3 -m unittest discover -s . -t . -p "test_*.py"  # 预期 Ran 50 … OK（基线 49 用例含 1 失败）
git diff --stat 3d2a99e -- orchestrator/v1/test_state_map.py   # 预期 1 file, +26/-4
git diff -- orchestrator/v1/state_map.py orchestrator/v1/v1bridge.py orchestrator/v1/three_read.py \
  orchestrator/v1/heartbeat.py orchestrator/v1/sign_gate.py orchestrator/v1/safeio.py \
  orchestrator/v1/orchestrator.py orchestrator/proto/   # 预期空输出
```

### 3.3 自查结果（本会话实测）

- **E5 before/after**：基线 worktree 复现 `test_authority_files_forbidden` FAIL（`AssertionError: SafeWriteError not raised`，Ran 16 failures=1）→ 修复后 Ran 17 OK；root discover 修复前该项恒败 → 现 Ran 50 OK 零失败。
- **E6 回归**：`tests.test_adapters`(41) + `tests.test_writeback` + `tests.test_min_loop_contract` = Ran 61 OK；`test_done_guard` = Ran 12 OK；合计 73 全绿。核心六文件 + proto + orchestrator.py + safeio.py `git diff` 实测 0 行。
- **R1–R5 反例**（探针脚本 `data/dsdev325/run_r_counter.py`，沙箱 V1_ROOT，5/5 PASS）：R1 台账拒写 + violations 留痕（records=1）；R2 `DONE_*` 拒写（DS-DEV-052 代写禁令不变）；R3 索引/流水放行 + 实现现状「仅按文件名放行、内容未校验」显式标注「实现待加固」；R4 元验证——临时把断言改回旧三文件一律拒写形态，该用例 FAILED（证明新断言非恒真/恒假），随后恢复修复版复跑 OK；R5 仓库外绝对路径 `/tmp/outside_repo_probe.json` 拒写（`relative_to` 检查对非白名单路径仍生效）。
- 硬约束自查：未 commit/push ✓；未 `git add .`/`-A` ✓；未碰真实索引/流水/台账 ✓；safeio.py 零改动 ✓；核心六文件 + proto diff 空 ✓；平台专名/绝对路径/subprocess 零引入 ✓；未写复核报告 ✓；未改派单文件 ✓。

## Evidence Matrix

取证脚本：`data/dsdev325/run_r_counter.py`（3206 B · MD5 `e8c1778ac58ec3e8e90d74388db00aaf`）。下表 size 单位字节，路径均相对仓库根（`data/dsdev325/` 与 `虚拟团队/流转/`），mtime 均为 `stat` 实测值（2026-12-14 07:2x）。

| E 项 | 判据 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|---|
| E1 | 夹具 `05-台账.md` → `guard_write` 抛 `SafeWriteError` + violations 留痕 | `run_r_counter.py` R1 探针 | `[PASS] R1 raise SafeWriteError: ⛔ 权威文件禁写…05-台账.md`；`[PASS] R1 留痕 records=1` | `R_counter.log` | 2026-12-14 07:21:53 | 1034 | `056d5193ed079066a9b58498b8c6b4a4` |
| E2 | 夹具 `00-任务闭环索引.md` → `guard_write` 返回路径、不抛错 | `test_state_map.test_authority_files_forbidden`（修复后） | `Ran 17 tests … OK`；断言 `p == f.resolve()` 通过 | `E5_test_state_map.log` | 2026-12-14 07:21:34 | 116 | `36bf0ea221031e9c9213fce940633230` |
| E3 | 夹具 `01-任务变更流水.md` → `guard_write` 返回路径、不抛错 | 同上（同一 for 循环两文件） | 同上，索引/流水两文件均断言放行 | `E5_test_state_map.log` | 2026-12-14 07:21:34 | 116 | `36bf0ea221031e9c9213fce940633230` |
| E4 | 用途边界断言：索引/流水仅 status_word/flow_water 更新可写（契约锁定，不依赖实现细节） | `test_state_map.test_authority_whitelist_boundary`（新增用例） | 白名单成员边界两文件放行 + 台账拒写；实现现状标注「实现待加固」 | `E5_test_state_map.log` | 2026-12-14 07:21:34 | 116 | `36bf0ea221031e9c9213fce940633230` |
| E5 | 基线失败消除；root discover 该项不再失败 | `python3 -m unittest test_state_map` + `discover`（before/after 对照） | before：`Ran 16 … FAILED (failures=1)`（`SafeWriteError not raised`）；after：`Ran 17 … OK`；discover：`Ran 50 … OK` | `E5_before_baseline_fail.log` / `E5_test_state_map.log` / `E5_discover.log` | 07:21:42 / 07:21:34 / 07:21:37 | 605 / 116 / 149 | `0763d7ca47fd1cf35843adfa2d6c009b` / `36bf0ea221031e9c9213fce940633230` / `0db2b335cffe336c76e47df22ea9cab0` |
| E6 | 回归：test_adapters(41) + test_done_guard(12) + test_writeback + test_min_loop_contract 全绿；核心六文件 + proto + orchestrator.py + safeio.py git diff 为空 | 三件套 + done_guard + `git diff` 实测 | `tests.*` Ran 61 OK；`test_done_guard` Ran 12 OK；合计 73 全绿；核心六文件+proto+orchestrator.py+safeio.py diff 实测 0 行 | `E6_regression.log` / `E6_done_guard.log` | 2026-12-14 07:21:36 | 440 / 111 | `e41bcfc98ee6a4b7c1603606b1f6c38b` / `9fbcbad0f09957d74b9bd9cbeaff9c4e` |
| E7 | 交付件含 `## Evidence Matrix` 七列表头 + E1–E7 行 | 本文件机械核对 | 表头 = `E 项｜判据｜命令｜输出摘要｜产物路径｜mtime｜size｜MD5`；E1–E7 七行在位 | 本交付件 | 2026-12-14 07:2x | — | — |

### §三-B 反例门槛（必填，≥3 条）

| # | 反例输入（怎么造） | 期望行为（实测结果） |
|---|---|---|
| R1 | 对 `05-台账.md` 调 `guard_write`（探针 op=r1_probe，沙箱 violations） | `[PASS]` 抛 `SafeWriteError: ⛔ 权威文件禁写…05-台账.md` + violations 留痕 records=1；断言未被改成放行（E1/E6 双证） |
| R2 | 对 `DONE_DS-DEV-052.md` 调 `guard_write` | `[PASS]` 抛 `SafeWriteError: ⛔ DONE_* 回执骨架禁写（DS-DEV-052 §一.1…）`（代写禁令不变） |
| R3 | 对索引/流水写非 status_word/flow_water 内容 | 实现现状「仅按文件名放行、内容未校验」→ 断言按契约锁定成员边界并**显式标注「实现待加固」**，不静默放行；加固归另立单（派单 §1.3） |
| R4 | 把 `test_authority_files_forbidden` 改回三文件一律拒写 | 实测该用例 **FAILED**（`SafeWriteError not raised`）→ 证明新断言已对齐新契约、非恒真/恒假；随后恢复修复版复跑 OK |
| R5 | 夹具路径指向仓库外绝对路径（`/tmp/outside_repo_probe.json`） | `[PASS]` 抛 `SafeWriteError: ⛔ 越界写目标（只允许 orchestrator/v1/ 内部）`（`relative_to` 检查对非白名单路径仍生效） |

**反例门槛判定：R1–R5 五条全过（5/5 PASS），交付完整。**

## 四、遗留 / 风险

1. **白名单内容校验加固（另立单）**：`safeio.guard_write` 当前仅按文件名放行索引/流水，未校验写入内容是否确为 status_word/flow_water 更新。本单按派单 §1.3 不改实现，仅以 `test_authority_whitelist_boundary` 锁定契约并标注「实现待加固」——若后续有人绕过契约写索引/流水其他内容，守卫不会拦截，建议 PM 评估另立加固单。
2. root discover 用例数 49→50：新增 1 条边界用例属预期增长，非回归。
3. 取证目录 `data/dsdev325/` 按规则不进 git，结案入库后由 PM 协调清理（与 DS-DEV-320 先例一致）。
