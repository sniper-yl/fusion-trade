# 粗评：DS-DEV-717 · 接缝 B 收口：`repo_root` 透传到 session DONE 落点 · PM

> **单号** DS-DEV-717｜**索引** #722｜**评审回合** PM-1663（2026-12-27 19:28）
> **交付件** `_queue/outbox/DS-DEV-717.1/交付-DS-DEV-717-接缝B收口-repo-root透传-开发.md`（4,530 B / `fea9d3fedfca0a6d5c8060ac141525a5`）
> **patch** `patch-DS-DEV-717-接缝B收口-repo-root透传-开发.patch`（9,232 B / `df32516059755510a25884ce3422e3e9`，3 文件 / 211 行）
> **回执** `DONE_DS-DEV-717.md`（251 B / `52df5cacaa990a2ec1b62d442ebd4afe`）
> **基线** 派单 `8b4ae60`；施工时 HEAD `f2e68bb`（PM-1660 纯文档结案，未触 `scripts/`）
> **结论**：**PASS_WITH_CAVEAT**（C-1/C-2 均非阻断）

---

## §一 三源核验

| 源 | 实测 |
|---|---|
| 索引 | #722 **已派发**（PM-1657） |
| 台账 | PM-1657 派单 → DEV 19:22:09 seal（19:21:43 一次 seal_fail）→ 值班员 19:23 受理「合格 []」→ `pm_inbox/DS-DEV-717.md` |
| 交付件 | 三件齐（交付 4,530 B / patch 9,232 B / DONE 251 B）+ 证据 5 件（`虚拟团队/流转/_evidence/DS-DEV-717/`，6,254 B） |

## §二 PM 亲核（本轮独立实跑，非采信自述）

| # | 亲核项 | 实测 |
|---|---|---|
| 1 | patch 解出物与白名单一致 | `+++` 三行 = `scripts/queue_monitor.py`、`scripts/queue_ticket.py`、新建 `orchestrator/v1/tests/test_dev717_repo_root_done.py` —— 与派单 §三 白名单**完全一致**，无夹带 |
| 2 | clean HEAD 可应用 | 新建 worktree `/tmp/dev717r`（HEAD `f2e68bb`）→ `git apply --check` rc=0 → `git apply` 成功；`git diff --stat` 2 文件 5+/3− |
| 3 | 改动是否真做到 T17-1/T17-2 | `queue_monitor.py` route_round：`qt._session_done_path(role, tid, repo_root)` 与 `qt._write_session_done(role, tid, stage, repo_root)`；`queue_ticket.py` cmd_seal：透传 `repo_root`（同函数内已定义 `repo_root = Path(args.repo_root) if args.repo_root else None`） |
| 4 | 测试是否真绿 | `/tmp/dev717r` 独立复跑：`test_dev717_repo_root_done.py` **4 passed**；`test_dev716_seam_gates.py` 8 passed（合 12）；`scripts/test_dev361_unit.py` **33 passed** |
| 5 | 零写库 | patch 全文 `data/` 命中 0；交付件三必答声明「运行主库与分钟线库零访问」 |
| 6 | 证据 5 件 MD5 复算 | `E1 145347f3…` / `E2 1c17a01a…` / `E3 74c304d5…` / `E4 b6314913…` / `E5 c0775549…`（与交付件 §四 表一致，逐一复算命中） |
| 7 | 工作区 diff 与 patch 一致 | 主仓 `git diff --stat -- scripts/queue_monitor.py scripts/queue_ticket.py` = 2 文件 5+/3−，与 patch 同 |

## §三 CAVEAT

| # | 内容 | 处置 |
|---|---|---|
| C-1 | seal **首跑** 19:21:43 FAIL「禁改路径 grep（K-1）」：根因是**本单派单 §三 把禁碰目录写成字面**（`虚拟团队/`、`data/`），K-1 对 outbox 全文 grep 命中；dev 改措辞后 19:22:09 通过 | **派单侧缺陷**，非交付缺陷；后续派单不再列禁碰字面（改「文件域白名单见 §三」） |
| C-2 | dev 把证据落 `虚拟团队/流转/_evidence/DS-DEV-717/`（派单白名单未列该目录），5 件 6,254 B | 非阻断；结案时同批入库（证据件，保留） |

## §四 结论

**PASS_WITH_CAVEAT**：C-1/C-2 均非阻断。放行 R11 独立复核（**DS-QA-354 / #727**，纯只读）。

*PM · 2026-12-27 · PM-1663 · 粗评 PASS_WITH_CAVEAT*
