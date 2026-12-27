# 交付：DS-DEV-720 pm_inbox 受理后归档（修「PM 有 N 件待验收」假提醒）· 开发 · 第 1 次

> **单号** DS-DEV-720｜**索引** #725｜**票** `_queue/claimed/dev/DS-DEV-720.1.md`（attempt=1，stage=check）
> **角色** 开发（系统线）｜**优先级** P1｜**线**：系统线 DS
> **派单基线** `9cd2fd0`；施工时 HEAD = `1b836eb`（`scripts/queue_monitor.py` 与 `9cd2fd0` 逐字节一致；当前 HEAD `e37f804` 仅多一条台账提交，patch 已按 clean HEAD `git apply --check` rc=0）
> **结论**：T20-1 / T20-2 / T20-3 全部满足；E1–E6 实值见 §四。

## §一 三必答三字段

1. **数据口径声明**：本单不写库、不读行情、不改复权口径、不引入第三套复权；只动 `_queue/` 运行时目录（git 忽略）与 `scripts/queue_monitor.py`。
2. **指标来源声明**：无新增指标。归档判据只读 `_log/*.jsonl` 的 `kind=accepted` 事件（`_accepted_tids`）与 `pm_inbox` 顶层 `*.md`（`iter_tickets`）；机械体检复用 `queue_ticket.check_delivery`。
3. **未成交·未执行记录声明**：无交易动作。未执行项：真实 `_queue` 的 19 件历史摘要**未在本单执行归档**（交付只改代码，主仓工作树禁改；待受理后由值班员下一拍跑新代码自动清扫）。

## §二 改动清单

| # | 文件 | 改动 | 判据 |
|---|---|---|---|
| 1 | `scripts/queue_monitor.py` | 新增 `_archive_pm_inbox`（顶层摘要 → `_accepted/<tid>.md`，移不删、覆盖最新、落 `route_archive` 日志）、`_routed_attempt_any`（幂等先读顶层再读归档）、`_sweep_accepted_pm_inbox`（历史已受理摘要清扫）；`route_round` 开头清扫 + accepted 即归档 + rejected 同步归档；`prev_att` 改用 `_routed_attempt_any` | T20-1/T20-2 |
| 2 | `orchestrator/v1/tests/test_dev720_pm_inbox_archive.py`（新建） | 7 例：T20-1 新路由归档/历史清扫/dry_run 不动；T20-2 重复 route 不重复移动/新 attempt 覆盖归档/退件同步归档；T20-3 `iter_tickets` 不计 `_accepted/` | T20-1..T20-3 |

`queue_ticket.py`、`data/`、`虚拟团队/`、卡片、台账、索引：零改动。

## §三 判据结论

| # | 判据 | 结论 | 证据 |
|---|---|---|---|
| T20-1 | 受理即归档 | **满足**。`route_round` 落 `accepted` 后顶层 `<tid>.md` 不存在；原件移入 `pm_inbox/_accepted/<tid>.md`（移不删）；`pm_pending` 只计顶层未受理摘要。仿真队列 19 件历史摘要 → 顶层 0、`_accepted/` 19、`route_archive` 日志 19 | E2 |
| T20-2 | 幂等 | **满足**。同一 attempt 重复 route 跳过（`_routed_attempt_any` 从归档读到 attempt），不重复移动、不报错、不丢票；新 attempt 覆盖 `_accepted/` 同名文件（以最新为准）并再落一条 `route_archive`；退件分支同步归档旧摘要 | E5（`test_repeated_route_does_not_move_twice` / `test_newer_attempt_overwrites_archive` / `test_rejected_route_archives_existing_summary`） |
| T20-3 | 不回归 | **满足**。四套指定回归全绿：`test_dev716_seam_gates.py` + `test_dev715_t16_route_idempotency.py` + `test_dev362_auto_issue.py` = 29 passed；`scripts/test_dev361_unit.py` = 33 tests OK。`iter_tickets` 顶层 glob 不把 `_accepted/` 当票（新测 `test_iter_tickets_ignores_accepted_subdir` 通过） | E4、E5 |

## §四 Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | 只读复刻 `run_round` 的 `pm_pending` 表达式（真实 `_queue`，零写入） | 顶层 19 件 / 已受理 19 件 / 假提醒 19 件 | 虚拟团队/流转/_queue/outbox/DS-DEV-720.1/证据-E1-复现-pm_pending假提醒.txt | 1798375426 | 383 | bd89500692eac6d55057a57134f7d025 |
| E2 | patched `route_round` 跑仿真队列（真实 pm_inbox + _log 副本，outbox 置空） | 归档前 19 → 归档后 0；归档 19 件；日志 19 条；顶层残留 0 | 虚拟团队/流转/_queue/outbox/DS-DEV-720.1/证据-E2-仿真归档后计数归零.txt | 1798375430 | 359 | 230d916e22e0e006b074ae18d4d2f933 |
| E3 | `git diff` 统一 patch（默认上下文，非 -U0） | 2 文件；`queue_monitor.py` +67/-1；新测 +179/-0 | 虚拟团队/流转/_queue/outbox/DS-DEV-720.1/patch-DS-DEV-720-pm_inbox受理后归档-开发.patch | 1798375434 | 13744 | 8e5f1a115edc5872e654027b4e87098d |
| E4 | 四套指定回归（patched tree `/tmp/dsdev720`） | 29 passed + 33 tests OK | 虚拟团队/流转/_queue/outbox/DS-DEV-720.1/证据-E4-四套回归.txt | 1798375442 | 453 | d91c6c6f15b8808057b9495a04a488c0 |
| E5 | 新增单测 7 例（patched tree） | 7 passed | 虚拟团队/流转/_queue/outbox/DS-DEV-720.1/证据-E5-新增单测7例.txt | 1798375448 | 1156 | 8731e8736fd8f055265cab9dd3e78ed3 |
| E6 | C8 双树全量 `pytest tests/ -q`（baseline 563 / patched 570） | `^FAILED|^ERROR` diff 为空 | 虚拟团队/流转/_queue/outbox/DS-DEV-720.1/证据-E6-C8双树.txt | 1798375536 | 489 | 6b5e1e70ddad225d4a3d7d4e78a66f82 |

## §五 自测 2 例（ticket 指定）

1. **受理即归档（T20-1）**：`test_fresh_route_archives_summary` —— 沙箱出 `DS-DEV-980.1` 的 DONE，跑 `route_round`；断言顶层 `pm_inbox/DS-DEV-980.md` 不存在、`_accepted/DS-DEV-980.md` 存在且含 `attempt=1`、`_routed_attempt_any` 返回 1、`route_archive` 日志 1 条。实跑 PASS（E5）。
2. **幂等（T20-2）**：`test_repeated_route_does_not_move_twice` —— 同一 attempt 再跑 `route_round`；断言返回空、归档件内容不变、`route_archive` 日志仍 1 条（不重复移动/不报错/不丢票）。实跑 PASS（E5）。

## §六 工作区影响

- 主仓 `/home/super/workbuddy/fusion-trade` 工作树：**未改**任何代码/文档（只在 `_queue/outbox/DS-DEV-720.1/` 落交付件；`_queue/` 为 git 忽略）。
- 施工副本：`/tmp/dsdev720`（HEAD `1b836eb`，已改）；C8 基线副本 `/tmp/dsdev720_base`（HEAD `e37f804`，未改）；仿真队列 `/tmp/dsdev720_sim`。三者均在 `/tmp`，不进 git。
- 零写库；未 commit；未动 `scripts/queue_ticket.py`。
- 运行期行为：新代码下一拍 `route_round` 会先把 19 件历史已受理摘要移入 `_accepted/`，再正常路由；`pm_pending` 归零，提醒不再出现假计数。已受理摘要保留在 `_accepted/` 可审计。

## §七 未执行项与风险

- 真实 `_queue` 的历史摘要未在本单清扫（见 §一 未执行项）；PM 受理并应用 patch 后由值班员下一拍自动完成。
- 手工预置、`_log` 无 accepted 佐证的摘要不归档（保守，避免误归档）；真实链路路由落 `accepted` 时必写日志，不受影响。
- 无 DB/行情/复权改动，无回测口径风险。

*开发 · 2026-12-27 · DS-DEV-720 attempt 1 · 基线 `1b836eb`*
