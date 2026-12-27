# 派单 · DS-DEV-720 · `pm_inbox` 受理后归档：修「PM 有 14 件待验收」假提醒 · 开发

> **单号** DS-DEV-720｜**索引** #725｜**派单回合** PM-1661（2026-12-27 19:30）
> **角色**：开发（DEV）｜**优先级** P1｜**线**：系统线 DS
> **基线** 以派单当日 HEAD 为准（PM 派单时贴 commit）
> **依据**：PM-1656 进度板实测（`STATUS.md` 首版把 14 件历史票全列成待验收）＋ `queue_monitor.log` 每拍打「提醒：PM 有 14 件待验收」。

---

## §一 缺口（现状实测）

`route_round` 在票 accepted 后往 `_queue/pm_inbox/` 写一张验收摘要票，但**受理完成后从不归档**：

- `_queue/pm_inbox/` 现存 14 张历史票（DS-QA-349..353、DS-DEV-713..716…），全部早已结案；
- `run_round` 的 `pm_pending = len(iter_tickets(q.pm_inbox))` → 恒 14 → 每拍提醒「PM 有 14 件待验收」，**真待验收被淹掉**；
- PM-1656 的进度板只能在展示层自己过滤（板面过滤 ≠ 修了计数与提醒）。

## §二 判据 T20-1..T20-3

| # | 判据 | 要求 |
|---|---|---|
| T20-1 | 受理即归档 | `route_round` 对某票落 `accepted` 后，`pm_inbox/<tid>.md` 不再在 `pm_inbox` 顶层；移入 `pm_inbox/_accepted/`（**移不删**，留痕）；`pm_pending` 只计未受理的 |
| T20-2 | 幂等 | 同一票重复 route（T16 幂等语义）不重复移动、不报错、不丢票；`_accepted/` 已有同名文件时以最新覆盖或保留一份并留日志 |
| T20-3 | 不回归 | `test_dev716_seam_gates.py`、`test_dev715_t16_route_idempotency.py`、`test_dev362_auto_issue.py`、`scripts/test_dev361_unit.py` 全绿；`iter_tickets` 对 `pm_inbox` 不把 `_accepted/` 子目录当票 |

## §三 交付要求

- **patch 文件域白名单**：`scripts/queue_monitor.py`、新建 `orchestrator/v1/tests/test_dev720_pm_inbox_archive.py`。**禁碰** `scripts/queue_ticket.py`（另单在改）、`data/`、`虚拟团队/`、卡片、台账、索引。
- **交付件**：首行 `# 交付：DS-DEV-720 …`；三必答三字段；`## Evidence Matrix` 七列 E1–E5 实值。
- **交付落点**：`虚拟团队/流转/_queue/outbox/DS-DEV-720.1/` + `seal --tid DS-DEV-720 --role dev --repo-root /home/super/workbuddy/fusion-trade`。
- 零写库；C8 双树 `^FAILED|^ERROR` diff 为空；不 commit。

*PM · 2026-12-27 · PM-1661 · 派单 DS-DEV-720*
