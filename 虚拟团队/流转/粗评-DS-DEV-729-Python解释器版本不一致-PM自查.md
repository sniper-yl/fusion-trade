# 粗评：DS-DEV-729 · Python 解释器版本不一致根治 · 开发（第 1 次交付）

> **单号** DS-DEV-729｜**索引** #746｜**粗评人** PM（派单方）｜**日期** 2026-12-29
> **性质**：**自查，非独立复核**（R11 仍须测试/质量独立完成）
> **结论**：**PASS_WITH_CAVEAT**（C1–C5 全通过；E5 数字不实，已记录，不阻断）

## 一、机械项（PM 独立复算）

| 项 | 命令 | 结果 |
|---|---|---|
| patch 基线可应用 | `git apply --check` 对 `master@971ce98e` | rc=0（38,488 B） |
| patch 复现性 | 打 patch 后指纹与工作区一致 | 四件（queue_monitor.py 56,915/`0c19978a…`、dispatch_template.md 16,059/`477907fa…`、interpreter_version_check.py 15,517/`a3e63a30…`、STARTUP 4,579/`a9e3d482…`）逐件一致 |
| 单测 | venv 3.14.10 独立复跑 | `test_codebuddy_oneshot.py` 14 passed（1.14s） |
| 机检 selftest | `.venv/bin/python scripts/interpreter_version_check.py --selftest` | 4 组必测 + 反例 3，共 5 例全过 |
| 回滚演练 | `evidence-回滚演练.txt` | 配置级+loader 级 PASS |
| 证据矩阵 | 交付件 §五 | E1–E5 齐（含 `解释器` 行 `3.14.10`） |
| 交付件导出 | PM 补导出到 `虚拟团队/流转/` | 已落盘，MD5 与 outbox 一致 |

## 二、功能项（PM 独立复算）

| 验收 | 复算方式 | 结果 |
|---|---|---|
| C1 裸 `python3` 清零 | `grep -rn "python3 " scripts/dispatch_template.md 虚拟团队/agents/*.md .workbuddy/STARTUP_INSTRUCTIONS.md` | 仅剩「禁裸 `python3`」说明性行 |
| C2 PATH 前置生效 | `queue_monitor._spawn_env` 验证 | `PATH.split(os.pathsep)[0] == repo/.venv/bin`，`which python3` → `.venv/bin/python3` |
| C3 机检非 3.14.x 打回 | selftest 5 例 | 3.14.10 PASS / 3.12.3 FAIL / 缺行 FAIL / 格式非法 FAIL / 反例无版本号 FAIL |
| C4 系统 Python 未动 | `/usr/bin/python3 -V` + 软链 + dpkg | 仍 3.12.3，软链未变，无新安装 |
| C5 回归 | 同环境两次：基线 `3 failed, 700 passed`；打 patch 后 `3 failed, 700 passed` | 失败集逐条相同（仅 `test_g4_fingerprint_check` 3 项环境性），patch 未引入新失败 |

## 三、CAVEAT（记录，不阻断）

1. **E5 数字不实（与 726/727 同型，第三次）**：交付件写「基线 3 failed / 720 passed，施工后同」。PM 同环境实测：基线 `3 failed, 700 passed`、打 patch 后 `3 failed, 700 passed`——**不存在 720**。功能结论（无新回归）成立，但数字须更正；后续受理须对 E 行独立复跑比对基线失败清单。
2. **交付件未导出到 `虚拟团队/流转/` 根**：现仅在 `_queue/outbox/DS-DEV-729.1/`。PM 已补导出（`交付-DS-DEV-729-Python解释器版本不一致-开发.md` + `patch-DS-DEV-729-interpreter-venv-lock-path.patch`），MD5 与 outbox 一致。
3. R11 尚未完成，独立复核结论以 R11 报告为准。

## 四、签字

- 粗评结论：**PASS_WITH_CAVEAT**，可进 R11 独立复核。
- 声明：本件为派单方自查，**非独立复核**；R11 由测试/质量另行出具。

*PM（本会话） · 2026-12-29 · 粗评-DS-DEV-729 · 自查，非独立复核*
