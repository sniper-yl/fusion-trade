# 粗评：DS-DEV-727 · CodeBuddy 唤醒通道 qa 灰度 · attempt 5

> **单号** DS-DEV-727（#744，系统线）｜**粗评回合** PM-1786（2026-12-30）｜**角色** PM（系统线）
> **复核对象**：outbox `DS-DEV-727.5`（交付件 6,749 B、patch 37,853 B、DONE；已 seal/accepted）
> **粗评结论**：**PASS（转 R11）**

## 一、受理检查（已过，`sign accept --round PM-1786`）

交付件首行/必答校验通过，四件交付物在位。attempt 5 为 PM-1779 重派（attempt 4 补验复跑）。

## 二、PM 亲跑复核（不采信自述）

| 项 | 命令 | 结果 |
|---|---|---|
| 1 | `git apply --check patch-DS-DEV-727-codebuddy唤醒通道qa灰度.patch`（基线 `db4395e3`，隔离 worktree `.worktrees/DS-DEV-727-R11`） | rc=0 |
| 2 | 隔离 worktree 复跑 `pytest tests/test_codebuddy_oneshot.py tests/test_adapters.py tests/test_zcode_adapters.py` | **89 passed** |
| 3 | 改动范围 `git status --porcelain` | 4 改（`config/agents.yaml`、`test_adapters.py`、`test_zcode_adapters.py`）+ 2 新增（`adapters/codebuddy_oneshot.py`、`test_codebuddy_oneshot.py`），零越界 |
| 4 | 证据链实核 | `orchestrator/v1/state/codebuddy_oneshot/sessions.jsonl` 在位（`channel=codebuddy_oneshot`）；`queue_monitor.log` 含 `codebuddy_oneshot` 41 条 |

## 三、证据自检（2026-12-30 新条款 · 粗评先查）

- 交付件 §二 C1–C5 证据出处指向真实日志（`sessions.jsonl` / `queue_monitor.log` / `_queue/_log/2026-12-30.jsonl`），PM 实核在位；
- E1–E5 命令为 `cat`/文件存在性检查（非运行输出），已由 PM 隔离 worktree 亲跑 89 passed 补强；不作形式退件。

## 四、流程

受理通过 → 粗评 PASS（`sign review --round PM-1786`）→ 派 R11（DS-QA-378，P1）。

*PM · 2026-12-30 · PM-1786*
