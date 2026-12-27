# 派单 · DS-DEV-715 · T16 route 感知幂等收口（工作区未归属改动）· 开发

> **单号** DS-DEV-715｜**索引** #718｜**派单回合** PM-1649（2026-12-27 00:34）
> **角色**：开发（DEV）｜**优先级** P1｜**线**：系统线 DS
> **基线** `HEAD = ad1e2c2`（714 已入库，D-5 已在 HEAD）
> **依据**：PM-1644 粗评 C-3；工作区 `scripts/queue_monitor.py` 18:43 同批编辑留下的 T16 段（注释标 `DS-DEV-713 T16`）

---

## §一 背景（已实证）

18:43 那批编辑把两处改动写进了工作区 `scripts/queue_monitor.py`：

1. **D-5**（`_attempt_sealed()` + `release_sealed_claimant`）→ 已由 DS-DEV-714 交付并入库（`ad1e2c2`）。
2. **T16**（`_routed_attempt(summary)` + `route_round()` 的 attempt 感知幂等）→ **不在 713/714 任何 patch 内、无归属单、无证据、无测试**，至今只在工作区（相对 `ad1e2c2` 的 diff = `+19 −2`）。

PM-1644 粗评 C-3 已登记：该改动会影响 `route_round` 的幂等判断（原逻辑：`pm_inbox/<tid>.md` 存在即跳过路由 → 返工 attempt 2 被整单跳过），属自流转真实缺陷的修复，但**未经任何复核**。本单给它一个正式归属。

## §二 判据

| # | 判据 | 要求 |
|---|---|---|
| T16-1 | patch 只含 T16 增量 | 基线 `ad1e2c2`；`git apply --numstat` 仅 `scripts/queue_monitor.py`（约 +19 −2）+ 新增测试/沙箱文件；**不含** D-5（`_attempt_sealed`/`release_sealed_claimant` 0 命中）、不含 713 的 D-1~D-4 hunk |
| T16-2 | attempt 感知幂等正确 | 沙箱（`/tmp` 队列根）两轮：①同一 attempt 已路由 → 再跑 `route_round` 跳过；②attempt 递增（返工）→ 重新路由并生成新摘要 |
| T16-3 | 既有行为回归 | 已有 `route_round` 相关测试全过；未 seal/未 accepted 等既有分支行为不变 |
| T16-4 | C8 双树 0 新增失败 | `git archive HEAD` 两棵（A=`ad1e2c2`、B=A+patch），`env -u FT_ZCODE_MODE .venv/bin/python -m pytest orchestrator/v1 -q`，`^FAILED` diff 为空 |
| T16-5 | 零越权/零写库 | 不碰 `data/`、`虚拟团队/**`（交付件除外）；沙箱全在 `/tmp`；不 commit |

**若判定该改动不应保留**（如与 `route_round` 语义冲突）：在交付件 §九 写明理由与证据，给出回退方案（删该段），判据改为「回退后双树 0 新增失败」。二者取一，不得两头都留。

## §三 交付物（四件齐）

1. `交付-DS-DEV-715-T16-route感知幂等收口-开发.md`（首行 `# 交付：`；三必答三字段；`## Evidence Matrix` 七列 `E 项/命令/输出摘要/产物路径/mtime/size/MD5`，E1–E5 实值禁占位符）；
2. `patch-DS-DEV-715-…-开发.patch`；
3. `_evidence/DS-DEV-715/T16-{1..5}.md`（真跑输出）；
4. `DONE_DS-DEV-715.md`。

## §四 交付路径与 seal

- 写 `虚拟团队/流转/_queue/outbox/DS-DEV-715.<attempt>/` → `python3 scripts/queue_ticket.py seal --tid DS-DEV-715 --attempt <N> --role dev --stage check`。
- 闸门不过会自动拒收，票回 `bad/`；**不要**手写 DONE 绕过。

## §五 遇歧义

先检索再裁决（纲领 05 §九）；判据不可达或与已结案 713/714 冲突时，**停在交付件 §九 写明并回报**，不得自行改判据。

*PM · 2026-12-27 · PM-1649 · 派单 DS-DEV-715*