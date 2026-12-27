# 粗评：DS-DEV-716 · 三处接缝/机检缺口修复（A/B/C） · PM

> **单号** DS-DEV-716｜**索引** #720｜**评审回合** PM-1654（2026-12-27 16:55）
> **交付件** `_queue/outbox/DS-DEV-716.1/交付-DS-DEV-716-开发.md`（5,256 B / `396374b2c9d8b29e1f484779527b7aed`）
> **patch** `patch-DS-DEV-716-1.patch`（29,016 B / `a9cdc14e27f9f7f858ae07f3809ac54c`，**5 文件 / +376 −147**）
> **回执** `_queue/outbox/DS-DEV-716.1/DONE_DS-DEV-716.md`（255 B / `26686ad96484a06d2de6161446812737`）
> **基线** `bd122c5`（并行会话 `13d824a`/`bd122c5` 之上增量；派单基线 `178a4ef`）
> **结论**：**PASS_WITH_CAVEAT**

---

## §一 三源核验

| 源 | 实测 |
|---|---|
| 索引 | #720 **已派发**（PM-1653 派单） |
| 台账 | PM-1653 派单 → DEV 72.2 完成 → `pm_inbox/DS-DEV-716.md` 待验收摘要（attempt=1，机械检查六项全过） |
| 交付件 | 三件齐（交付 5,256 B / patch 29,016 B / DONE 255 B）；`.accepted_manifest.json` 已写（A 生效）；证据 `_evidence/DS-DEV-716/T16-{1..5}.md` 5 件 |

## §二 PM 亲跑复核

| # | 项目 | 结果 |
|---|---|---|
| 1 | 交付/patch MD5 重算 | `396374b2…` / `a9cdc14e…` / `26686ad9…`，与 `.accepted_manifest.json` 及交付件自述一致 |
| 2 | patch 解出物 | `git apply --numstat` = `R11_DS-DEV-716.md 0/62`（删并行会话失真报告）、`test_dev715_matrix_gate.py +88 −3`、`test_dev716_seam_gates.py +183 −0`（新）、`queue_monitor.py +10 −6`、`queue_ticket.py +95 −76` |
| 3 | 仅 A/B/C 增量 | 新增行 grep `data/|fusiontrader.db|store_str_minute|SL-[A-Z]` = **0**；不碰 `虚拟团队/**`、不碰运行库 |
| 4 | 干净树 apply | `/tmp/dev716clean`（`git worktree add HEAD=bd122c5`）：`git apply --check` **rc=0** → apply rc=0 |
| 5 | 证据 E1–E5 | 5 件 MD5/size/mtime 逐件重算，与矩阵 **5/5 相符**（T16-1 `516eeba8…` / T16-2 `252a5ad6…` / T16-3 `422c2fde…` / T16-4 `074493d8…` / T16-5 `76e3d71c…`） |
| 6 | **C8 双树全量回归** | tree A（HEAD `bd122c5`）`536 passed, 89 subtests`；tree B（HEAD+patch）`552 passed, 89 subtests`（+16 新测）；`^FAILED`/`^ERROR` 两树均为 0 |
| 7 | 零写库 | `data/fusiontrader.db` mtime 仍 12-25 22:36、`store_str_minute_history.db` 仍 11-27 10:52（未变）；全部真跑在 `/tmp` 队列根 |
| 8 | 三必答/越权 | 首行 `# 交付：`；Evidence Matrix 七列齐全、size/MD5 实值；不碰 `data/`、`虚拟团队/**` |

## §三 CAVEAT 与 PM 自做处置

| # | 事项 | 处置 |
|---|---|---|
| C-1 | **并行会话两笔同单提交失真**：`13d824a`（A 缺 hashlib、C 校验空转、测试未同步）+ `bd122c5`（回执与台账回合内容失真）已在 HEAD，本次 dev 交付为其上的增量修复（删失真 `R11_DS-DEV-716.md`、补全 A/B/C 实现与测试） | 不阻断：增量 patch 已应用工作区且通过全部闸门；入库时同批点名带掉失真件 |
| C-2 | **B 接缝在已路由单上不触发**：`route_round` 对 `prev_att >= attempt` 幂等跳过，DS-DEV-716 摘要已存在 → accepted 分支未执行 → `orchestrator/v1/sessions/dev/DONE_DS-DEV-716.md` 缺失；PM 已用 `queue_ticket._write_session_done('dev','DS-DEV-716','check')` 补写（stage 取自出箱 DONE frontmatter） | 不阻断：B 代码对新路由单生效（单测 4/4）；历史已路由单缺失的 session DONE 由 PM 补写 |
| C-3 | 受理后交付件漂移（PM-1650 C-1 同族）：本轮 A 已冻结 `.accepted_manifest.json`（受理时刻 size/MD5/mtime），本次复算与清单一致 | 已缓解，不阻断 |

## §四 结论

**PASS_WITH_CAVEAT**：C-1~C-3 均非阻断。放行 R11 独立复核（**DS-QA-353 / #721**，纯只读）。

*PM · 2026-12-27 · PM-1654 · 粗评 PASS_WITH_CAVEAT*
