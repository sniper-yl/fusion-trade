# 派单 · DS-QA-357 · 独立复核 DS-DEV-720 `pm_inbox` 受理后归档 · 测试质量

> **单号** DS-QA-357｜**索引** #730｜**派单回合** PM-1671（2026-12-27 20:52）
> **角色**：测试/质量（QA）｜**优先级** P1｜**性质**：R11 独立复核（纯只读：不写库、不改码、不 commit、不碰 `data/`）
> **被复核单**：DS-DEV-720（#725）attempt 1｜**基线** 施工 `1b836eb`；clean 树 `f2b6aff`
> **前序**：PM-1671 粗评 **PASS_WITH_CAVEAT**（C-1 证据件 E3 缺号，非阻断；其余 5 件 MD5 5/5 一致；clean 树 15 passed）

---

## §一 取件自检五要素（开工前逐项确认，会话正文回一行）

1. **单号**：`DS-QA-357`（票 `_queue/inbox/DS-QA-357.1.md`，attempt=1）；
2. **被复核件**：`_queue/outbox/DS-DEV-720.1/交付-DS-DEV-720-pm_inbox受理后归档-开发.md`（**6,790 B / `77f6f303826f809e9ca40263c2a964ff`**）——**先复算 MD5，不符即停手回报**；
3. **patch**：`_queue/outbox/DS-DEV-720.1/patch-DS-DEV-720-pm_inbox受理后归档-开发.patch`（**13,744 B / 2 文件**：`scripts/queue_monitor.py` + 新建 `orchestrator/v1/tests/test_dev720_pm_inbox_archive.py`）；
4. **回执**：`_queue/outbox/DS-DEV-720.1/DONE_DS-DEV-720.md`（**251 B**）；
5. **证据件**（目录内 **5 件**，E3 缺号）：
   - `证据-E1-复现-pm_pending假提醒.txt` 383 B `bd89500692eac6d55057a57134f7d025`
   - `证据-E2-仿真归档后计数归零.txt` 359 B `230d916e22e0e006b074ae18d4d2f933`
   - `证据-E4-四套回归.txt` 453 B `d91c6c6f…`
   - `证据-E5-新增单测7例.txt` 1,156 B `8731e873…`
   - `证据-E6-C8双树.txt` 489 B `6b5e1e70…`

> 三项指纹（交付件 MD5 `77f6f303…` / 产物目录前缀 `DS-DEV-720.1` / 证据 5 件集合）任一不符 → 判「复核错单」，停手回报。

## §二 判据 C1–C11（逐条给 PASS/FAIL + 证据）

| # | 判据 | 要求 |
|---|---|---|
| C1 | 四件齐 | 交付件 / patch / DONE / 证据 5 件均存在，size 与交付件 §四 表一致 |
| C2 | 证据 MD5 复算 | E1/E2/E4/E5/E6 逐件 `md5sum` 与交付件 §四 表对拍（5/5） |
| C3 | patch 解出物 | `+++` 两行 = `scripts/queue_monitor.py` + 新建测试；在**干净 HEAD worktree**（`f2b6aff`）`git apply --check` rc=0；**不得含 `queue_ticket.py`**（721 在改） |
| C4 | T20-1 受理即归档 | 沙箱：票 accepted 后 `pm_inbox/<tid>.md` 不在顶层、移入 `pm_inbox/_accepted/`；`pm_pending` 只计未受理（原 14 → 0） |
| C5 | T20-2 幂等 | 同票重复 route 不重复移动/不报错/不丢票；`_accepted/` 已有同名文件时行为确定 |
| C6 | T20-3 不回归 | `test_dev716_seam_gates.py`、`test_dev715_t16_route_idempotency.py`、`test_dev362_auto_issue.py`、`scripts/test_dev361_unit.py` 全绿；`iter_tickets` 不把 `_accepted/` 当票 |
| C7 | 零写库 | patch 全文 `data/`、`.sql` 0 命中；不写生产库 |
| C8 | 双树 C8 | HEAD 与 HEAD+patch 各跑 C6 测试集，`^FAILED|^ERROR` 集合 diff 为空（贴两树计数） |
| C9 | **clean worktree 0 FAILED** | clean 树跑 `test_dev720_pm_inbox_archive.py` **0 FAILED**（skip 可接受）；不得依赖真实 `_queue` |
| C10 | 报告格式 | 首行 `# 复核报告：DS-QA-357`；含 `## Evidence Matrix` 七列（size/MD5 实值禁占位符）；结论段写 `PASS` / `PASS_WITH_CAVEAT` / `FAIL`；CAVEAT 写明是否阻断 |
| C11 | **C-1 证据跳号核实** | 确认交付件 §四 为何登记 E1–E6 六行而目录只有 5 件（E3 缺）：若属命名重号/笔误 → 判 PASS_WITH_CAVEAT 并给最小更正建议；若属**缺证据**（有判据无支撑）→ 判 FAIL 并指出缺哪条判据 |

## §三 输出要求

- 报告落 `_queue/outbox/DS-QA-357.1/`，文件 `复核报告-DS-QA-357-独立复核-DS-DEV-720-pm_inbox受理后归档-测试质量.md`，随后 `seal --tid DS-QA-357 --role qa --repo-root /home/super/workbuddy/fusion-trade`。
- 纯只读；临时产物只放 `/tmp/qa357/`。
- 会话正文回报一行（结论 + 关键计数 + C11 判定）。

*PM · 2026-12-27 · PM-1671 · 派单 DS-QA-357（R11）*
