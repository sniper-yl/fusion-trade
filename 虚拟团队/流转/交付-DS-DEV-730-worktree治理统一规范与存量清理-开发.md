# 交付：DS-DEV-730 · worktree 治理统一规范与存量清理 · 开发

> **单号** DS-DEV-730（#748，系统线）｜**承接角色**：开发｜**attempt**：2｜**票**：`_queue/claimed/dev/DS-DEV-730.2.md`
> **派单**：`虚拟团队/流转/派单-DS-DEV-730-worktree治理统一规范与存量清理-开发.md`
> **基线**：派单时 `master@aacd4c74`；施工 worktree `.worktrees/DS-DEV-730` @ `aacd4c74`（交付已导出并清理；出交付时 main HEAD 因并行会话推进为 `4d1189bf`，本单 patch 在 clean HEAD archive 上 `git apply --check` rc=0）
> **patch**：`patch-DS-DEV-730-worktree-policy-close-check.patch`（46,882 B / `59c61912f3828fcadcf043afb1e6dc55`）
> **落点说明**：派单 §六 模板写 `_queue/outbox/DS-DEV-730.1/evidence/`，但当前票 attempt=2（`.1` 已 void 到 `_state/void/DS-DEV-730.1.md`），按票面与 seal 规则实际交付落 `_queue/outbox/DS-DEV-730.2/`；patch 与交付件已同批复到 PM 权威落点 `虚拟团队/流转/`，证据在 outbox `.2/evidence/`。

## 三必答声明

- **数据口径声明**：零写库，未碰 `data/` 任何库文件或目录，未运行 sqlite 写操作/快照；未改动 `adj_factor` / `level_tag` 等任何复权口径。
- **指标来源声明**：不涉及指标计算，未改动任何指标/因子代码。
- **未成交·未执行记录声明**：不涉及回测、信号、下单或实盘动作。

## 一、交付物清单

| # | 交付物（相对仓库根） | 性质 | size(B) | MD5 |
|---|---|---|---|---|
| 1 | `patch-DS-DEV-730-worktree-policy-close-check.patch`（含下列 4 件 unified diff） | 新增 patch | 46882 | `59c61912f3828fcadcf043afb1e6dc55` |
| 2 | `scripts/worktree_policy.py`（patch 内） | 新增 | 20277 | `ecd2051ce91352fcc98127f28ed3c1c6` |
| 3 | `scripts/close_release.py`（patch 内） | 修改 | 17121 | `cafb5989fbbcac806d4aee501762ab4b` |
| 4 | `orchestrator/v1/tests/test_worktree_policy.py`（patch 内） | 新增 | 13225 | `9170d6b580f046bf47c7b8aef311eec2` |
| 5 | `虚拟团队/流转/规范建议-worktree存放与清理-PM落笔.md` | 新增建议稿（未改纲领正文） | 4433 | `bf58528b22df07485ec2995928775fc2` |
| — | `虚拟团队/流转/交付-DS-DEV-730-worktree治理统一规范与存量清理-开发.md` | 本交付件（同步 outbox `.2/`） | 见 seal 冻结清单 | — |
| — | `_queue/outbox/DS-DEV-730.2/evidence/`（E1–E5 + 逐件 worktree 归档） | 证据 | 见 Evidence Matrix | 见 Evidence Matrix |

## 二、实现说明

### 2.1 `scripts/worktree_policy.py`（新增）

- `plan --tid <单号>`：以 `^[A-Z][A-Z0-9]*-[A-Z][A-Z0-9]*-\d+$` 校验，合法输出 `.worktrees/<单号>`；空/`foo`/纯数字/缺号段一律 rc=2 且 stdout 不输出合法路径。
- `audit`：解析 `git worktree list --porcelain`，逐件输出是否主仓、是否合规路径、是否含单号（`tid_hint`）、是否在 `data/`、是否项目同级、是否 `/tmp` 滞留、目录 mtime/存活天数、脏行数、HEAD、违规原因；支持 `--json`。合规路径允许 `.worktrees/<单号>` 与既有约定 `.worktrees/<单号>.<attempt>`。
- `remove --path ... --tid ... --confirmed`：必须命中 PM 确认清单 JSON（`--confirm-file` 或 outbox 默认查找）；拒绝主仓、仓库根、他单/保留标准位置、不在清单内路径；脏 worktree 必须清单含 `archive_dir` 且 `status.txt`/`diff.patch`/`head.txt` 齐备并显式 `--force`；成功后自动 `git worktree prune` 并打印 before/after 登记差集。
- `check-close --tid <单号>`：匹配目录名中的全单号、扁平单号或数字段（覆盖 `/tmp/wt729base` 类遗留名），跳过主仓自身；命中即 rc=1 并逐条点名 `git worktree remove [--force] <path>` + `git worktree prune`，清理后 rc=0 PASS。

### 2.2 `scripts/close_release.py`（修改）

- 新增 `--worktree-check [TID]`（可单独跑；省略参数时沿用 `--id`；也支持 `--repo-root` 测试沙箱）。
- 默认 `--id <单号>` 结案评审输出追加「worktree 结案清理核查」区块并纳入退出码；原有交付件/链接件/patch/点名 `git add` 完整性闸和输出逻辑保留。
- 存在对应 worktree 时 rc≠0 且点名 `git worktree remove`/`git worktree prune`；清理后 rc=0 PASS。原 `test_dev360_fixes.py` 30 测全过，无回退。

### 2.3 规范建议稿与单测

- `规范建议-worktree存放与清理-PM落笔.md` 仅交建议原文（拟入 `纲领/05-公共条款.md` 与 `纲领/01-状态与流程定义.md`），**未改任何纲领正文**。
- 新单测 15 例覆盖 `plan/audit/remove/check-close`、`close_release` 集成与 R1–R5 全部反例。

## 三、验收门槛实测（C1–C5）

### C1 规范落地 — 通过（含现场件数偏差如实披露）

- `plan --tid DS-DEV-730` stdout=`.worktrees/DS-DEV-730` rc=0；空/`foo`/`123`/`DS-DEV` 均 rc=2 且无合法路径。
- `audit`：**派单 §一快照为 9 件（主仓 + 8 非主仓），本单开工清理前现场实测 6 件（主仓 + 5 非主仓）**。差异为派单快照的 4 个 `/tmp` worktree（`/tmp/head-check-727`、`/tmp/qa3644base.MLHtPI`、`/tmp/wt729base`、`/tmp/wt729chk`）已在主机重启/外部清理后先于本单清理消失：文件系统不存在、`git worktree list --porcelain` 无登记、`.git/worktrees` 无元数据，主机 uptime 1:38，本会话未对它们执行任何 remove（证据 `evidence/00-tmp-legacy-absent.txt`、`00-audit-before-cleanup.txt`）。现场 6 件均逐件标出违规原因（主仓、726 同级、726.3 合规保留、730 施工、data 两件 `under_data`/`missing_ticket_number`/`non_compliant_path`）；不伪造不存在的 9 件实跑结果。
- 建议文本已交 `虚拟团队/流转/规范建议-worktree存放与清理-PM落笔.md`。

### C2 结案评审清理核查 — 通过

- 清理前 `close_release.py --worktree-check DS-DEV-730`：rc=1，输出对应 `.worktrees/DS-DEV-730` 并点名 `git worktree remove --force ...` + `git worktree prune`。
- 清理后同命令：rc=0，`[worktree-check] PASS`；无 worktree 单号 `DS-DEV-999` rc=0 PASS；`--id DS-DEV-730` 默认输出包含 worktree 区块。
- 原 `test_dev360_fixes.py` 30 passed；全量回归无新增失败（见 C5）。

### C3 存量清理 — 现场可清理件已全部归档后删除，保留件未动

| # | 路径 | HEAD | 清理前脏行 | 处置与归档 |
|---|---|---|---|---|
| 1 | `data/dev362-verify` | `09903137` | 4 | 归档 `evidence/worktrees/01-data-dev362-verify/`（status/diff/head + 2 未跟踪文件原样）；`remove --confirmed --force` 6→5 |
| 2 | `data/dev362-wt` | `09903137` | 4 | 归档 `evidence/worktrees/02-data-dev362-wt/`；`remove --confirmed --force` 5→4 |
| 3 | `/tmp/head-check-727` | `85c86de5`（派单快照） | 0 | 开工清理前已不存在（见 `evidence/00-tmp-legacy-absent.txt`），无法现场归档/remove；不在当前登记清单 |
| 4 | `/tmp/qa3644base.MLHtPI` | `971ce98e`（派单快照） | 1 | 同上，已先于清理消失；不在当前登记清单 |
| 5 | `/tmp/wt729base` | `971ce98e`（派单快照） | 1 | 同上，已先于清理消失；不在当前登记清单 |
| 6 | `/tmp/wt729chk` | `971ce98e`（派单快照） | 12 | 同上，已先于清理消失；不在当前登记清单 |
| 7 | `/home/super/workbuddy/fusion-trade-wt-dsdev726` | `bfa37576` | 2 | 归档 `evidence/worktrees/07-fusion-trade-wt-dsdev726/`；其 diff 与已归档 `_queue/outbox/DS-DEV-725.3/patch-DS-DEV-725-SYS9模型健康熔断-开发.patch` **逐字节相同**（`diff` rc=0，证据 `uniqueness-check.txt`，无独有未入库交付）；`remove --confirmed --force` 4→3 |
| — | `.worktrees/DS-DEV-730`（本单施工 worktree） | `aacd4c74` | 4 | 交付导出后归档 `evidence/worktrees/03-ds-dev-730-self/`；`remove --confirmed --force` 3→2 |
| 8 | `.worktrees/DS-DEV-726.3` | `bfa37576` | 5 | **保留未动**（head/status 复核一致） |

- 所有脏 worktree 均先归档且登记确认清单后才带 `--force`，无「未归档强删」；确认清单 `evidence/worktree-removal-confirmed.json`。
- 最终 `git worktree list --porcelain` 仅 **2 个：主仓 + `.worktrees/DS-DEV-726.3`**（证据 `evidence/00-worktree-list-after-all.txt`、`E3-cleanup-and-final-list.txt`）。

### C4 单测与证据矩阵 — 通过

- 新增 `test_worktree_policy.py` 15 例全过；与既有 `test_dev360_fixes.py` 合计 45 passed（temp clean HEAD+patch 复跑亦 15 + 30 passed）。
- 本交付件 `## Evidence Matrix` 七列，E1–E5 为实跑文件实算 mtime/size/MD5，含 `解释器` 行实值 `3.14.10`；`.venv/bin/python scripts/interpreter_version_check.py <交付件>` rc=0，输出 `VERDICT: PASS - 解释器行版本 3.14.10（3.14.x）`（证据 `evidence/C4-interpreter-version-check.txt`）。

### C5 回归与边界 — 通过

- 同环境全量回归（`PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests -q`）：
  - 基线（临时 worktree @ `aacd4c74`）：`3 failed, 700 passed, 3 skipped, 97 subtests passed`，失败 3 条；
  - 施工后（`.worktrees/DS-DEV-730` @ `aacd4c74` + 本单改动）：`3 failed, 715 passed, 3 skipped, 97 subtests passed`，失败 3 条；
  - 失败集逐条相同（`diff` rc=0）：3 条均为 `test_g4_fingerprint_check.py` 既有环境性失败，本单未改该文件、无新增失败。
- 边界：patch 仅 4 个目标文件（`scripts/worktree_policy.py`、`scripts/close_release.py`、`orchestrator/v1/tests/test_worktree_policy.py`、`虚拟团队/流转/规范建议...`），无 `data/**`、无 `虚拟团队/纲领/**`、无 `.gitignore`、无 `src/factors/**`；未写库（`data/fusiontrader.db` mtime=1798508360 即 09:39:20，早于本单开工 17:57，size=9372803072 未变；`data/store_str_minute_history.db` mtime 2026-11-27 未变）。

## 四、反例门槛（R1–R5，全过）

| # | 反例输入 | 实测结果 |
|---|---|---|
| R1 | `plan --tid ""` / `foo` / `123` / `DS-DEV` | 均 rc=2，stdout 无 `.worktrees/...`；E1 实跑 + 单测 `test_R1_plan_rejects_empty_foo_numeric_and_bare_prefix` PASS |
| R2 | `remove --path data/dev362-wt --tid DS-DEV-730` 未带 `--confirmed` 或清单不含该路径 | rc=2 拒绝，目标仍在 worktree 登记；单测 `test_R2_remove_without_confirmed_rejected` / `test_R2_remove_not_in_confirm_list_rejected` PASS |
| R3 | `remove` 主仓或保留件 `.worktrees/DS-DEV-726.3` | rc=2 拒绝，主仓/726.3 工作区与登记均未变；单测 `test_R3_remove_main_repo_rejected` / `test_R3_remove_retained_other_ticket_worktree_rejected` PASS |
| R4 | 临时仓库存在 `.worktrees/DS-DEV-999` 时跑 `close_release.py --worktree-check DS-DEV-999` | rc≠0 阻断，输出点名 `git worktree remove` + `git worktree prune`；清理后 PASS rc=0；单测 `test_R4_close_release_blocks_then_passes` PASS；真仓库清理前 730 阻断/清理后 PASS 见 E4 |
| R5 | 脏 worktree 未归档 diff 即 `remove --force` | rc=2 拒绝并要求先归档；补齐归档 + 确认清单后才允许 force；单测 `test_R5_dirty_unarchived_force_remove_rejected` / `test_R5_dirty_with_archive_and_force_removed_with_prune_and_diff` PASS |

## 五、覆盖范围与偏差声明

- **已覆盖**：C1–C5、R1–R5、15 个新单测、既有 `close_release` 行为回归、全量回归基线对比、patch 在 clean HEAD archive 上 `git apply --check` rc=0、逐件归档与最终 2 件清单。
- **如实披露偏差**：
  1. 派单 §三 C1「audit 机出 9 件」与本次现场实测 6 件（清理前）不一致：4 个 `/tmp` worktree 已在主机重启/外部清理中先于本单清理消失，无法补归档或重删；已保留派单 9 件快照口径、现场 6 件机出清单与缺失证据，不伪造实跑。可现场删除的 3 个存量（data 两件 + 726 同级件）与本单施工 730 共 4 件均已逐件归档后清理，最终只剩主仓 + 726.3。
  2. 派单 §六路径写 `.1/evidence`，实际票为 attempt 2（`.1` 已 void），按票/seal 规则落 `.2`；其余产物名与 dispatch 边界一致。
  3. 本单在 non-PM worktree 施工，按非 PM worktree 交接规则仅交付 patch，不在 main 源码目录直接落代码；main 中其他并行会话脏文件未触碰。
- **未覆盖/风险**：`/tmp` 4 件因先于清理消失，其逐件归档证据无法补齐；其余验收项齐备。R11 可依据 patch 在 clean HEAD 上复跑 15 新测与全量回归复核。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `.venv/bin/python .worktrees/DS-DEV-730/scripts/worktree_policy.py --repo-root /home/super/workbuddy/fusion-trade plan/audit/check-close ...` | plan DS-DEV-730=.worktrees/DS-DEV-730 rc=0；空/foo/123/DS-DEV rc=2；audit 清理前 6 件/3 违规、清理后 3 件；check-close 有件 rc=1 点名 remove+prune、无件 rc=0 | `虚拟团队/流转/_queue/outbox/DS-DEV-730.2/evidence/E1-worktree-policy-cli.txt` | 1798544985 | 4755 | 8b870d77adeb5901b6cca6981bd4e07e |
| E2 | `PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests/test_worktree_policy.py orchestrator/v1/tests/test_dev360_fixes.py -q` | 新测 15 passed；含既有 close_release 30 测合计 45 passed；temp clean HEAD+patch 复跑同样 15+30 passed，15 个测试名逐项 PASS | `虚拟团队/流转/_queue/outbox/DS-DEV-730.2/evidence/E2-unit-tests.txt` | 1798545118 | 3047 | 48b7ee0fdcc4ac19c58ea30619363ad8 |
| E3 | `worktree_policy.py remove --confirmed --force --confirm-file evidence/worktree-removal-confirmed.json` 与 `git worktree list --porcelain` | 4 个在册清理件逐件归档后 remove+prune（6→5→4→3→2）；/tmp 4 件先于清理消失并留缺失证据；#8 保留 5 脏行未动；最终仅主仓+726.3 共 2 件 | `虚拟团队/流转/_queue/outbox/DS-DEV-730.2/evidence/E3-cleanup-and-final-list.txt` | 1798545063 | 12842 | dfa5900adb33a3f53cc063d3f609c2f0 |
| E4 | `close_release.py --repo-root /home/super/workbuddy/fusion-trade --worktree-check DS-DEV-730`（清理前/后）与 `--worktree-check DS-DEV-999` | 清理前 rc=1 点名声明的 remove+prune 指令；DS-DEV-999 rc=0 PASS；清理后 DS-DEV-730 rc=0 PASS；--id 默认输出含 worktree 区块 | `虚拟团队/流转/_queue/outbox/DS-DEV-730.2/evidence/E4-close-release-worktree-check.txt` | 1798545054 | 1285 | e1d26eaa4dde45db2d06c0a075a0164f |
| E5 | `PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests -q` 基线 vs 施工后 + 边界复核 | 基线 3 failed/700 passed/3 skipped/97 subtests；施工后 3 failed/715 passed/3 skipped/97 subtests；失败集 diff rc=0 逐条相同；patch 仅 4 目标文件；DB mtime/size 未变 | `虚拟团队/流转/_queue/outbox/DS-DEV-730.2/evidence/E5-regression-and-boundary.txt` | 1798545078 | 4228 | 189f5c4af19052d52fbc3238f4648d97 |
| 解释器 | `.venv/bin/python -c 'import sys;print(sys.version.split()[0])'` | 3.14.10 | — | — | — | — |
