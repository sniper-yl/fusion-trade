# 交付：DS-DEV-327 · 测试隔离 violations 日志污染修复（开发）

> **单号**：DS-DEV-327　**索引行**：#652（PM 维护）　**台账回合**：PM-1370（派单）
> **承接角色**：开发　**任务性质**：新派单（仅测试侧沙箱/补丁，不改实现）
> **工作区**：`/tmp/dsdev327-wt`　**分支**：`kevin/ds-dev-327`　**基线**：`8b63280`
> **交付时间**：2026-12-14

## §一 影响面声明（回执）

| 目标文件 | 组件/符号 | 允许改动 | 禁止触碰 |
|---|---|---|---|
| `/tmp/dsdev327-wt/orchestrator/v1/test_done_guard.py` | `TestDoneWriteBan`（原 `unittest.TestCase` → `SandboxCase`）、类 docstring | 继承沙箱、修正误导注释 | 实现代码、`safeio.py`、`violations.jsonl` 历史行 |
| `/tmp/dsdev327-wt/orchestrator/v1/tests/test_writeback.py` | `Fixture.setUp`、`test_r3_ledger_target_rejected`、`SignCloseIntegration.setUp` | 对 `safeio.V1_ROOT` / `writeback.V1_ROOT` 打 `mock.patch.object`（`self.addCleanup(p.stop)`）；R3 断言改指沙箱 | 同上；`wakeup.py` / 门控 / `orchestrator.py` / `proto/` / `adapters/` |

与派单 §三-A E1–E8、§三-B R1–R4 一一对应；补丁只命中上述两个测试文件，`git diff --name-only 8b63280` 实测仅此两文件。

## §二 三个必答声明

1. **数据口径声明**：本单不产生/变更任何行情或策略数据口径；唯一涉及的数据文件是 `orchestrator/v1/state/violations.jsonl`， 视作只读对照，历史行零改动（真实文件 sha256 前后恒为 `be31ee82c83de8cd5fc7119356c1943dfd9b1f5dd54b94d13a3a9e68a2286d9e`）。
2. **指标来源声明**：本单无收益/IC/IR/PSR 等绩效指标；验收指标为 sha256 一致性、沙箱 violations 行数、unittest 通过数、实现零 diff、平台 grep 命中数，均来自本机实测命令输出（见 Evidence Matrix）。
3. **未成交/未执行记录**：本单不产生交易记录、不下单、不写库、不碰生产库/分钟线库/tdx 数据；未执行任何 commit / push / `git add` / 索引/台账/流水/复核报告写入。

## §三 修复说明（仅测试侧）

1. `test_done_guard.py`：`TestDoneWriteBan` 由 `unittest.TestCase` 改为继承同类内已有的 `SandboxCase`（`DS-DEV-080` 样板），`safeio.V1_ROOT` 在 setUp 被指向 `tempfile` 沙箱；类 docstring 中「只触发拒绝，不落盘，安全」的误导文案改为说明拒绝路径同样会写 violations。
2. `tests/test_writeback.py`：`Fixture.setUp` 对 `safeio.V1_ROOT` 与 `writeback.V1_ROOT` 各加一个 `mock.patch.object`，指向 `self.tmp/state` 所在的沙箱根并用 `addCleanup` 还原；`test_r3_ledger_target_rejected` 的 violations 断言从真实 `BASE / "state"` 改为 `self.tmp / "state"`，并要求文件必须存在（消除原 `if exists` 空转）。
3. `tests/test_writeback.py`：`SignCloseIntegration.setUp` 在既有 `orchestrator` 全局 patch 列表上补两条 `safeio.V1_ROOT` / `writeback.V1_ROOT` patch，使 `sign close` 失败路径的 `safeio_violation` 留痕同样落沙箱。

实现文件 `safeio.py` / `writeback.py` / `wakeup.py` / `orchestrator.py` 零改动；真实 violations 历史 312 行不清理、不重写。

## §四 验收结果（E1–E8 / R1–R4）

| 项 | 判据 | 实测结果 |
|---|---|---|
| E1 | 全量相关测试前后真实 violations sha256 一致 | PASS：两个真实文件（PM 主仓 + 工作区）前后均 `be31ee82…6d9e` |
| E2 | 违规行落沙箱、可逐条指认 | PASS：持久化沙箱探针 5 测试 OK，3 个沙箱 `violations.jsonl` 各 1 行 |
| E3 | 两改动文件全部测试 OK、实现零改动 | PASS：`test_done_guard` 12/12、`tests.test_writeback` 11/11 均 OK |
| E4 | 实现零 diff、历史零改动 | PASS：`git diff --exit-code 8b63280 --` 对 4 个实现文件与 violations 均为空 |
| E5 | 沙箱补丁与 DS-DEV-080 样板同构 | PASS：`mock.patch.object` + `addCleanup(p.stop)` + `tempfile` 沙箱，对齐 `test_state_map.py:91-103` |
| E6 | selfcheck / board 可执行 | PASS：`orchestrator.py selfcheck` 受控六词一致；`board` 正常输出任务视图 |
| E7 | 平台无关 | PASS：两改动文件对 Trae/ZCode/new_tdx/home 前缀 grep 零命中；新增行零命中 |
| E8 | patch 可干净套用 | PASS：基于 `8b63280`，干净 worktree `/tmp/dsdev327-verify` 上 `git apply --check` 与 `git apply` 均通过 |
| R1 | 复现/消除污染对照 | PASS（隔离副本）：修复前 312→315 行、sha `be31ee82…`→`b4968945…`；修复后真实文件零新增 |
| R2 | 三个污染点全覆盖 | PASS：`TestDoneWriteBan` 两点 + `Fixture`（R3 台账拒绝）+ `SignCloseIntegration`（失败留痕）均在沙箱 |
| R3 | 既有契约/契约测试不破 | PASS（`test_080_isolation_guard` 3/3、`test_state_map` 15/16，唯一失败为基线既有，见遗留） |
| R4 | 实现零改动、历史零改动 | PASS（同 E4） |

**污染复现（隔离副本，非真实文件）**：`/tmp/opencode/dsdev327-prefix` 为工作区基线只读副本，先 `sha256sum` 得 `be31ee82…` / 312 行，跑 `test_done_guard.TestDoneWriteBan` 与 `tests.test_writeback.Fixture.test_r3_ledger_target_rejected` + `SignCloseIntegration.test_sign_close_writeback_failure_nonzero` 后变 `b4968945…` / 315 行；新增行分别指向 `/tmp/DONE_anything.md`、沙箱外 `sessions/dev/DONE_X.md`、真实台账路径。真实 PM 主仓与工作区文件在该操作前后均未变。

**修复后套件（工作区）**：`test_done_guard` Ran 12 OK；`tests.test_writeback` Ran 11 OK；`tests.test_080_isolation_guard` Ran 3 OK；`test_state_map` Ran 16、FAILED (failures=1)；`python3 /tmp/opencode/dsdev327_probe.py` Ran 5 OK，产出 3 个沙箱 violations 文件各 1 行。

## §五 遗留事项

1. **基线既有失败（不越界修）**：`test_state_map.TestSafeWriteGuard.test_authority_files_forbidden` 在修复前基线副本 `/tmp/opencode/dsdev327-prefix` 与修复后工作区均 `AssertionError: SafeWriteError not raised`，属基线既有失败，非本单引入，未修。
2. **派单路径笔误**：派单 §1.1 与用户提示词写 `orchestrator/v1/tests/test_state_map.py:91-103`，仓库实际文件为 `orchestrator/v1/test_state_map.py:91-103`（该类确在 91–103 行），按实际文件对齐样板。
3. **历史污染行不清理**：真实 `violations.jsonl` 312 行历史夹具遗留保持原样（派单 §1.3 明禁清理）。
4. 未派 R11、未写复核报告、未动索引/台账/流水；结案与否由 PM 判定。

## 实况三行

- 工作区 `/tmp/dsdev327-wt`，分支 `kevin/ds-dev-327`，基线 `8b63280`，改动文件 2 个（均为测试）。
- 交付件 `虚拟团队/流转/交付-DS-DEV-327-测试隔离violations日志污染修复-开发.md`，取证件目录 `data/dsdev327/`（不在 git）。
- patch `虚拟团队/流转/DS-DEV-327.patch`，size 3204，MD5 `3d93c37013eb46b236b0831fa7f04e36`，干净 worktree `git apply --check` PASS。

## 命令清单（便于复核器定位符号）

- `sha256sum /home/super/workbuddy/fusion-trade/orchestrator/v1/state/violations.jsonl /tmp/dsdev327-wt/orchestrator/v1/state/violations.jsonl`
- `python3 -m unittest -v test_done_guard`
- `python3 -m unittest -v tests.test_writeback`
- `python3 -m unittest -v tests.test_080_isolation_guard`
- `python3 -m unittest -v test_state_map`
- `python3 /tmp/opencode/dsdev327_probe.py /tmp/opencode/dsdev327_sandbox_probe /tmp/dsdev327-wt/orchestrator/v1`
- `python3 orchestrator/v1/orchestrator.py selfcheck`
- `python3 orchestrator/v1/orchestrator.py board`
- `git diff --exit-code 8b63280 -- orchestrator/v1/safeio.py orchestrator/v1/writeback.py orchestrator/v1/wakeup.py orchestrator/v1/orchestrator.py`
- `git diff --name-only 8b63280`
- `git diff 8b63280 -- orchestrator/v1/test_done_guard.py orchestrator/v1/tests/test_writeback.py`
- `git apply --check /home/super/workbuddy/fusion-trade/虚拟团队/流转/DS-DEV-327.patch`
- `stat -c '%y %s %n'` / `md5sum` / `wc -l` / `tail -n 3` / `find`

## Evidence Matrix

| E 项 | 判据 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|---|
| E1 | 真实 violations 前后 sha256 一致 | `sha256sum` 两真实文件（见命令清单） | 前=后=`be31ee82c83de8cd5fc7119356c1943dfd9b1f5dd54b94d13a3a9e68a2286d9e`；复现副本 312→315 行 | `data/dsdev327/E1_baseline_sha256.txt` / `data/dsdev327/E1_prefix_repro.txt` / `data/dsdev327/E1_postfix_unittest.txt` | 2026-12-14 13:52:30 +0800 / 13:52:42 +0800 / 13:54:24 +0800 | 606 / 2752 / 6254 | 486ec23c6a2e8b07be4119530737d282 / d13b3deded28bfb10f32fadcfd0c0293 / 2dfba88ae955fd7219a3442812e3fcc9 |
| E2 | 沙箱落位可逐条指认 | `python3 /tmp/opencode/dsdev327_probe.py` + `find` + `wc -l` | 5 测试 OK；3 个沙箱 violations 各 1 行，含台账拒绝行 | `data/dsdev327/E2_sandbox_probe.txt` / `data/dsdev327/E2_sandbox_violations.jsonl` | 2026-12-14 13:54:57 +0800 / 13:55:11 +0800 | 2635 / 224 | 20a13159dc38c2d2bd5625be7ffe325b / c07e210416e437ee8f8ba64f8437e35c |
| E3 | 改动文件全部测试 OK | `python3 -m unittest -v test_done_guard` / `tests.test_writeback` | 12/12 OK；11/11 OK；实现零改动 | `data/dsdev327/E1_postfix_unittest.txt` | 2026-12-14 13:54:24 +0800 | 6254 | 2dfba88ae955fd7219a3442812e3fcc9 |
| E4 | 实现零 diff / 历史零改动 | `git diff --exit-code 8b63280 --` | 4 实现文件与 violations diff 均空；`IMPL_ZERO_DIFF=PASS` | `data/dsdev327/E4_E7_checks.txt` | 2026-12-14 13:55:11 +0800 | 1242 | b6f72d71f77e626ac2e4f844210f3e13 |
| E5 | 沙箱样板对齐 | `git diff 8b63280 --` 与 `orchestrator/v1/test_state_map.py` 对照 | `mock.patch.object` + `addCleanup` + `tempfile` 沙箱三要素齐 | `data/dsdev327/E4_E7_checks.txt` | 2026-12-14 13:55:11 +0800 | 1242 | b6f72d71f77e626ac2e4f844210f3e13 |
| E6 | selfcheck / board 可执行 | `python3 orchestrator/v1/orchestrator.py selfcheck` / `board` | 受控六词一致、board 正常输出 | `data/dsdev327/E6_selfcheck.txt` / `data/dsdev327/E6_board.txt` | 2026-12-14 13:55:11 +0800 / 13:55:11 +0800 | 232 / 3031 | 8399103f3ffb79f752020fd90318fb5a / 8ab83b5abf20d2614e05fbc3b442698f |
| E7 | 平台无关 | `grep -nE` 改动文件及新增行 | 平台专名/home 前缀/new_tdx 全零命中 | `data/dsdev327/E4_E7_checks.txt` | 2026-12-14 13:55:11 +0800 | 1242 | b6f72d71f77e626ac2e4f844210f3e13 |
| E8 | patch 可套用 | `git diff 8b63280 --` + `git apply --check` / `git apply` | 2 文件 +17/−6；apply --check PASS | `虚拟团队/流转/DS-DEV-327.patch` | 2026-12-14 13:55:24 +0800 | 3204 | 3d93c37013eb46b236b0831fa7f04e36 |
