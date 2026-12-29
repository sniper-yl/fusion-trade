# 复核报告：DS-QA-366 · R11 独立复核 DS-DEV-730 worktree 治理统一规范与存量清理

> **单号** DS-QA-366｜**索引** #750｜**被复核单** DS-DEV-730（#748）· 第 2 次交付
> **复核人** 测试质量（R11 独立复核，只读）｜**日期** 2026-12-29
> **结论**：**PASS_WITH_CAVEAT** —— C1–C5 与反例 R1–R5 独立复算全部通过；4 条记录性 CAVEAT / 残留风险，均非交付功能缺陷，不阻断。

## 三必答声明

- **数据口径声明**：本次复核全部读自仓库内既有文件与独立搭建的临时 git 仓库，不触碰生产库、不写 `data/`、不改动任何在办任务的库副本；无复权口径变更（本单不涉及行情/复权字段）。
- **指标来源声明**：C1–C5 与 R1–R5 的判据均取 `派单-DS-QA-366` §二原文；单测/回归取 `_worktrees/DS-QA-366`（aacd4c74 + patch）实跑 pytest 输出，不采信交付件自述。
- **未成交·未执行记录声明**：本单为只读复核，无交易/下单动作；唯一写盘为本复核报告与 `_queue/outbox/DS-QA-366.2/evidence/` 证据、以及自建的 QA 沙箱 worktree（收尾已 remove + prune）。

## 一、机械项（独立复算）

| 项 | 实测 | 判定 |
|---|---|---|
| 交付件 | `交付-DS-DEV-730-worktree治理统一规范与存量清理-开发.md` 15,030 B / `c354c6618d2c580b5b74b2f4ad848205` | 与派单 §一一致 |
| patch | `patch-DS-DEV-730-worktree-policy-close-check.patch` 46,882 B / `59c61912f3828fcadcf043afb1e6dc55`（流转根与 outbox `.2` 两份同 MD5） | 与派单 §一一致 |
| patch 目标 | 4 个：`orchestrator/v1/tests/test_worktree_policy.py`、`scripts/close_release.py`、`scripts/worktree_policy.py`、`虚拟团队/流转/规范建议-worktree存放与清理-PM落笔.md` | 无 `data/`、无纲领正文、无 `.gitignore` |
| 基线可应用 | 干净 worktree @`aacd4c74` `git apply --check` rc=0、`git apply` rc=0 | 通过 |

## 二、C1–C5 独立复算

### C1 规范落地 — 通过
- `plan --tid DS-DEV-730|SL-DE-154|DS-QA-364|DA-SYS-05` → `.worktrees/<单号>` rc=0。
- `plan --tid ""|foo|123|DS-DEV|DS-730|ds-dev-1` → rc=2 且不输出合法路径。
- `audit`（真仓）rc=0、JSON 可解析，逐件含 `path/branch/head/compliant/contains_tid/tid_hint/in_data/sibling/in_tmp/age_days/dirty_count/violations`；实测 total=5（主仓 + `DS-DEV-726.3` + QA 沙箱 + 2 个 `/tmp/ft729*`），2 个 `/tmp` 标 `non_compliant_path/missing_ticket_number/tmp_lingering`。
- 违规标记独立复现：临时仓造 `data/wt901`→`under_data`+`missing_ticket_number`+`non_compliant_path`；`/tmp` 件→`tmp_lingering`；项目同级件→`project_sibling`。
- `check-close`：存在 `.worktrees/<单号>` 时 rc≠0 且点名 remove+prune；清理后 rc=0。

### C2 结案评审清理核查 — 通过
- `close_release.py --worktree-check <tid>`：无件 rc=0 `[worktree-check] PASS`；有件 rc=1 点名 `git worktree remove` + `git worktree prune`；`--id` 默认输出含 `worktree 结案清理核查` 区块；`--worktree-check` 无值且无 `--id` → argparse rc=2。
- 原 `test_dev360_fixes.py` 30 测随 15 新测同批全过（见 C4）。

### C3 存量清理 — 通过
- `worktree-removal-confirmed.json` 列 4 件，每件带 `archive_dir`；归档 `evidence/worktrees/{01,02,03,07}` 均含 `status.txt/diff.patch/head.txt`（另含 diff-stat/untracked/README）。
- `00-cleanup-remove.log`：before=6 → 5 → 4 → 3 → 2，4 次 `git worktree remove --force` 均先「已核归档证据」，prune 均 rc=0，差集与 before/after 自洽；仅 #7 带 uniqueness-check。
- `.worktrees/DS-DEV-726.3` 保留未动（HEAD `bfa37576`，5 个脏文件，与 PM 自查 CAVEAT 3 一致）。
- 交付件 Evidence Matrix E1–E5 的 size/MD5 逐项与磁盘实算一致（5/5 OK）。

### C4 单测与证据矩阵 — 通过
- `pytest test_worktree_policy.py test_dev360_fixes.py` → **45 passed**（15 新 + 30 既有）。
- 交付件含 `## Evidence Matrix` 七列（E 项/命令/输出摘要/产物路径/mtime/size/MD5），含 `解释器` 行 `3.14.10`；`scripts/interpreter_version_check.py <交付件>` rc=0 `VERDICT: PASS - 解释器行版本 3.14.10（3.14.x）`。

### C5 全量回归 — 通过（无新增失败）
- 基线（aacd4c74 反向撤销 patch）：`8 failed, 695 passed, 3 skipped`。
- 打 patch：`8 failed, 710 passed, 3 skipped`。
- 失败集逐条相同（diff 为空），patch 净增 +15 passed；8 个失败均为环境性（`test_zcode_adapters` 报 `常驻宿主不可用（FT_ZCODE_MODE=host）`；`test_g4_fingerprint_check` 报流转域内无同 MD5 文件），与 patch 无关。

## 三、R1–R5 反例独立复算（27 项全过）

| 反例 | 构造 | 结果 |
|---|---|---|
| R1 非法单号 | `plan` 空/foo/123/DS-DEV/DS-730/ds-dev-1 | 全 rc≠0、无合法路径 |
| R2 未确认删除 | `remove` 无 `--confirmed`；路径不在清单 | 均 rc=2 拒绝 |
| R3 删主仓/他单保留件 | 目标=仓库根；清单项 tid_hint≠tid | 均 rc=2 拒绝并点名保留件 |
| R4 结案闸 | `.worktrees/<tid>` 未清 → check-close rc≠0；清后 rc=0 | 通过 |
| R5 脏件未归档强删 | 脏 worktree 无归档 `--force` → 拒绝；补归档 + `--force` → 删除并 prune | 通过 |
| 假放行专项 | `.worktrees/DS-DEV-910` 未清 → check-close rc≠0 | 无假放行 |
| 边界 | 不存在单号 check-close rc=0；非法单号 rc≠0 | 通过 |

## 四、残留风险与 CAVEAT（均不阻断）

1. **fail-open（导入失败即跳过）**：`close_release._worktree_check` 在 `import worktree_policy` 失败时返回 `True`（跳过，rc=0）。已实测：临时隐藏模块后，存在 `.worktrees/DS-DEV-900` 仍 rc=0。两文件同 patch 同批提交，实战风险低，但属纵深防御缺口，建议后续改为 fail-closed 或在缺模块时告警。
2. **改名 worktree 逃逸**：`check-close` 按目录名单号（全/扁平/数字段）匹配，实测 `.worktrees/random-work`（名中无单号）不被识别 → rc=0 假 PASS；`audit` 会标 `non_compliant_path/missing_ticket_number`，但结案闸本身不拦。标准位置 `.worktrees/<单号>` 恒被命中，故不影响规定判据；建议补一条「`.worktrees/` 下非合规目录即阻断结案」的兜底。
3. **交付件 C1 笔误**：正文写「施工后 3 件（主仓 + DS-DEV-726.3 + 2 个 /tmp/ft729*）」，枚举为 4 件、且 `00-cleanup-remove.log` 收尾的 after=2（无 /tmp）；`/tmp` 2 件系交付后平行 QA-365 会话新增。计数表述自相矛盾，属记录性笔误，不影响清理结论。
4. **C5 绝对数差异**：交付件 E5 记「3 failed」，本复核现场为 8 failed（基线/打 patch 均同）；差值为环境性 zcode/g4 失败，失败集相同、无新增失败，不变式成立。
5. **PM 侧（非本单缺陷）**：派单基线指纹漂移（CAVEAT 1）、`/tmp/ft729*` 2 件现场残留（CAVEAT 3，须 R11 后清走）、`726.3` HEAD 与 registry 记录不一致（CAVEAT 3）——均属 PM/现场治理项。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `worktree_policy.py plan/audit/check-close` + 27 项反例探针（临时仓） | plan 合法→`.worktrees/<tid>`、非法→rc2；audit 违规标记齐全；R1–R5/假放行/边界 27/27 PASS | 虚拟团队/流转/_queue/outbox/DS-QA-366.2/evidence/E1-worktree-policy-cli.txt | 1798548718 | 4152 | 233af5f9113a21185af6d508a067176d |
| E2 | `pytest test_worktree_policy.py test_dev360_fixes.py -v` + `interpreter_version_check.py` | 45 passed；解释器行 3.14.10，VERDICT: PASS | 虚拟团队/流转/_queue/outbox/DS-QA-366.2/evidence/E2-unit-tests.txt | 1798548728 | 6075 | ed1678e91f36cb23200a6423bdef48ef |
| E3 | 清点确认清单/归档目录/清理日志 + 交付 E1–E5 哈希复算 | 4 件归档齐备、before=6→after=2、726.3 保留、交付 E1–E5 哈希 5/5 OK | 虚拟团队/流转/_queue/outbox/DS-QA-366.2/evidence/E3-cleanup-evidence.txt | 1798548733 | 5125 | 71b7fffe5ac577eb27d3d8909d3f6688 |
| E4 | `close_release.py --worktree-check` 集成（临时仓）+ 残留风险 A/B | 无件 rc0/有件 rc1 点名 remove+prune/--id 含区块；fail-open 与改名逃逸已实测 | 虚拟团队/流转/_queue/outbox/DS-QA-366.2/evidence/E4-close-release-worktree-check.txt | 1798548740 | 1279 | 30e98af52b0ec016dbb4a95b6e485da2 |
| E5 | 基线 vs 打 patch 全量 `pytest orchestrator/v1/tests` 对比 | 基线 8 failed/695 passed；打 patch 8 failed/710 passed；失败集相同、+15 passed | 虚拟团队/流转/_queue/outbox/DS-QA-366.2/evidence/E5-regression-baseline-vs-patched.txt | 1798548744 | 2067 | cd33ec58b7c8e05ab2455ab62bcf1a04 |

## 五、结论

DS-DEV-730 第 2 次交付的 **功能判据 C1–C5 与反例 R1–R5 全部独立复算通过**：`plan/audit/check-close` 行为正确、`close_release --worktree-check` 正确阻断与放行、存量清理逐件归档且保留件未动、45 定向单测全过、全量回归无新增失败。patch 可干净应用于 `aacd4c74`，无越界改动（无 `data/`、无纲领正文、无 `.gitignore`）。

结论 **PASS_WITH_CAVEAT**：4 条记录性 CAVEAT 与 2 条残留风险（fail-open、改名 worktree 逃逸）均非本次验收判据的阻断项，建议 PM 在落库后按残留风险 1/2 排后续加固单；CAVEAT 1/3（派单指纹漂移、`/tmp/ft729*` 现场残留）为 PM 侧治理项，与本单交付无关。
