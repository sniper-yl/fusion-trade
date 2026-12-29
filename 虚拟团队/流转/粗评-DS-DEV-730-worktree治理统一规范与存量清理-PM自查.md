# 粗评：DS-DEV-730 · worktree 治理统一规范与存量清理 · 开发（第 2 次交付）

> **单号** DS-DEV-730｜**索引** #748｜**粗评人** PM（派单方）｜**日期** 2026-12-29
> **性质**：**自查，非独立复核**（R11 仍须测试/质量独立完成）
> **结论**：**PASS_WITH_CAVEAT**（C1–C5 与反例 R1–R5 全通过；3 条记录性 CAVEAT，均非开发交付缺陷，不阻断）

## 一、机械项（PM 独立复算）

| 项 | 命令 | 结果 |
|---|---|---|
| patch 基线可应用 | 干净 worktree @`aacd4c74` `git apply --check` + `git apply` | rc=0（46,882 B / `59c61912…`） |
| patch 目标边界 | `grep "^diff --git"` | 仅 4 件（`scripts/worktree_policy.py`、`scripts/close_release.py`、`orchestrator/v1/tests/test_worktree_policy.py`、`规范建议-…md`），无 `data/`、无纲领正文、无 `.gitignore` |
| 导出一致性 | 流转根 vs outbox `.2` MD5 | 交付件 `c354c661…`、patch `59c61912…` 一致 |
| 定向单测 | `PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest test_worktree_policy.py test_dev360_fixes.py -q` | **45 passed**（15 新 + 30 既有） |
| Evidence Matrix | 交付件 §Evidence Matrix + `interpreter_version_check.py` | 七列 E1–E5 + `解释器` 行，`VERDICT: PASS - 3.14.10` |
| DONE 回执 | `stage=check status=done attempt=2` | 机械体检盖章通过 |

## 二、功能项（PM 独立复算）

| 判据 | 复算方式 | 结果 |
|---|---|---|
| C1 规范落地 | `worktree_policy.py plan/audit` | `plan --tid DS-DEV-730` → `.worktrees/DS-DEV-730` rc=0；`audit` 逐件标违规原因；建议文本已交 PM 落笔 |
| C2 结案评审清理核查 | `close_release.py --worktree-check DS-DEV-726` / `DS-DEV-999` | 有件 rc=1 点名 `git worktree remove --force` + `prune`；无件 rc=0 `[worktree-check] PASS` |
| C3 存量清理 | 交付件 §三 + 现场 `git worktree list` | 现场可清理 3 件（data 两件 + 726 同级件）+ 本单施工 730 均先归档 diff 后确认删除；`.worktrees/DS-DEV-726.3` 保留未动；交付时仅主仓 + 726.3 共 2 件 |
| C4 单测/证据 | 45 passed + 机检 | 通过 |
| C5 回归与边界 | 同环境全量 `pytest orchestrator/v1/tests -q` | 基线 `3 failed, 700 passed`；打 patch `3 failed, 715 passed`；失败集逐条相同（仅 3 项 `test_g4_fingerprint_check` 环境性），E5 数字属实 |
| R1–R5 反例 | `plan --tid foo` rc=2；`remove` 无 `--confirmed` rc=2；`remove .worktrees/DS-DEV-726.3 --confirmed` rc=2（不在确认清单）；`--worktree-check` 阻断/放行实测 | 五条全过 |

## 三、CAVEAT（记录，不阻断）

1. **派单 §十四 基线指纹漂移（PM 侧动作导致）**：`scripts/dispatch_template.md` 声明 `ca6e77b0…`（派单时），因 726 结案融合 §十三，HEAD 现为 `89ef3a67…`；`verify-dispatch --tid DS-DEV-730` 报 1/4 不符。非开发缺陷，不阻断本次受理；若需重发派单须刷新该行。
2. **`/tmp` 4 件先于本单清理消失**：`/tmp/head-check-727`、`/tmp/qa3644base.MLHtPI`、`/tmp/wt729base`、`/tmp/wt729chk` 在主机重启/外部清理后已不存在，无法现场归档/remove；交付件如实披露 `evidence/00-tmp-legacy-absent.txt`，未伪造，不阻断。
3. **交付后又出现 2 个 `/tmp` 验证副本**：当前 `git worktree list` 为 4 件（主仓 + `.worktrees/DS-DEV-726.3` + `/tmp/ft729_base_aacd` + `/tmp/ft729_baseline`，疑为 QA-365 R11 现场）。交付当时 2 件属实；这 2 件须在 R11 结束后按本单规范清理，不计入 730 交付缺陷。

## 四、签字

- 粗评结论：**PASS_WITH_CAVEAT**，可进 R11 独立复核。
- 声明：本件为派单方自查，**非独立复核**；R11 由测试/质量另行出具。

*PM（本会话） · 2026-12-29 · 粗评-DS-DEV-730 · 自查，非独立复核*
