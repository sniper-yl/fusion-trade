# 派单 · DS-DEV-717 · 接缝 B 收口：`repo_root` 透传到 session DONE 落点 · 开发

> **单号** DS-DEV-717｜**索引** #722｜**派单回合** PM-1657（2026-12-27 19:10）
> **角色**：开发（DEV）｜**优先级** P1｜**线**：系统线 DS
> **基线** `8b4ae60`（DS-DEV-716/DS-QA-353 结案 + PM-1656 进度板入库）
> **依据**：DS-QA-353（#721）报告 C-2 + 结案评审 §六 观察项 1。

---

## §一 缺口（现状实测）

`queue_ticket._session_done_path(role, tid, root=None)` 已支持 `root`，但两个调用点都没传：

| 调用点 | 现状 | 后果 |
|---|---|---|
| `scripts/queue_monitor.py` route_round 的 B 接缝（`qt._session_done_path(role, tid)` / `qt._write_session_done(role, tid, stage)`） | 无 root | `run_round(..., repo_root=X)`（worktree / 独立树）时回执写到主仓 `V1_ROOT`，目标树 `X/orchestrator/v1/sessions/<role>/DONE_<tid>.md` 缺失 |
| `scripts/queue_ticket.py` `cmd_seal` 的 `_write_session_done(role, args.tid, s_stage)` | 无 root（seal 已有 `--repo-root` 参数） | 同上：seal 在 worktree 跑，回执落主仓 |

## §二 判据 T17-1..T17-3

| # | 判据 | 要求 |
|---|---|---|
| T17-1 | monitor 透传 | `run_round(queue_root, ..., repo_root=X)` 且票 accepted → 沙箱 `X/orchestrator/v1/sessions/<role>/DONE_<tid>.md` 存在；主仓同名路径**未被写**（断言文件不存在或 mtime 未变） |
| T17-2 | seal 透传 | `seal --repo-root X` 写 `X/orchestrator/v1/sessions/<role>/DONE_<tid>.md`；`--repo-root` 缺省时行为与现状一致（写 `V1_ROOT`） |
| T17-3 | 不回归 | `test_dev716_seam_gates.py`（B 接缝）、`scripts/test_dev361_unit.py` 全绿；「已存在不覆盖」语义不变 |

## §三 交付要求

- **patch 文件域白名单**：`scripts/queue_ticket.py`、`scripts/queue_monitor.py`、`orchestrator/v1/tests/test_dev717_repo_root_done.py`（新建）。**禁碰** `data/`、`虚拟团队/`、卡片、台账、索引。
- **交付件**：首行 `# 交付：DS-DEV-717 …`；含三必答三字段（数据口径声明 / 指标来源声明 / 未成交·未执行记录声明）；`## Evidence Matrix` 七列（`E 项 / 命令 / 输出摘要 / 产物路径 / mtime / size / MD5`），E1–E5 行填实值（禁占位符）。
- **交付落点**：`虚拟团队/流转/_queue/outbox/DS-DEV-717.1/`（交付件 + patch + `DONE_DS-DEV-717.md`），随后跑
  `.venv/bin/python scripts/queue_ticket.py seal --tid DS-DEV-717 --role dev --repo-root /home/super/workbuddy/fusion-trade`。
- 零写库；C8 双树：HEAD 与 HEAD+patch 各跑相关测试，贴 `^FAILED|^ERROR` 集合 diff（须为空）。
- 不 commit（PM 入库）。

*PM · 2026-12-27 · PM-1657 · 派单 DS-DEV-717*
