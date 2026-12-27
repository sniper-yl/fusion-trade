# 派单 · DS-QA-354 · 独立复核 DS-DEV-717 接缝 B 收口（`repo_root` 透传）· 测试质量

> **单号** DS-QA-354｜**索引** #727｜**派单回合** PM-1663（2026-12-27 19:30）
> **角色**：测试/质量（QA）｜**优先级** P1｜**性质**：R11 独立复核（纯只读：不写库、不改码、不 commit、不碰 `data/`）
> **被复核单**：DS-DEV-717（#722）attempt 1｜**基线** 派单 `8b4ae60`；施工 HEAD `f2e68bb`
> **前序**：PM-1663 粗评 PASS_WITH_CAVEAT（C-1 派单措辞致 K-1 假 FAIL / C-2 证据目录在白名单外）

---

## §一 取件自检五要素（开工前逐项确认，会话正文回一行）

1. **单号**：`DS-QA-354`（票 `_queue/inbox/DS-QA-354.1.md`，领票后核对 attempt=1）；
2. **被复核件**：`_queue/outbox/DS-DEV-717.1/交付-DS-DEV-717-接缝B收口-repo-root透传-开发.md`（4,530 B / MD5 `fea9d3fedfca0a6d5c8060ac141525a5`）——**先复算 MD5，不符即停手回报**；
3. **patch**：`_queue/outbox/DS-DEV-717.1/patch-DS-DEV-717-接缝B收口-repo-root透传-开发.patch`（9,232 B / MD5 `df32516059755510a25884ce3422e3e9`）；
4. **回执**：`_queue/outbox/DS-DEV-717.1/DONE_DS-DEV-717.md`（251 B / MD5 `52df5cacaa990a2ec1b62d442ebd4afe`）；
5. **证据件**：`虚拟团队/流转/_evidence/DS-DEV-717/E1..E5*.txt`（5 件 / 6,254 B）——逐件复算 MD5 与交付件 §四 表对拍。

> 三项指纹（派单件 MD5 / 交付件 MD5 / 产物目录前缀 `DS-DEV-717.1`）任一指向别单 → 判「复核错单」，停手回报。

## §二 判据 C1–C9（逐条给 PASS/FAIL + 证据）

| # | 判据 | 要求 |
|---|---|---|
| C1 | 四件齐 | 交付件 / patch / DONE 回执 / 证据 5 件均存在，size 与交付件表一致 |
| C2 | 证据 MD5 复算 | E1–E5 逐件 `md5sum` 与交付件 §四 表逐行对拍（5/5） |
| C3 | patch 解出物 | `+++` 三行 = `scripts/queue_monitor.py`、`scripts/queue_ticket.py`、新建 `orchestrator/v1/tests/test_dev717_repo_root_done.py`；在**干净 HEAD worktree**（`f2e68bb`）`git apply --check` rc=0 |
| C4 | T17-1 monitor 透传 | 自造沙箱：`run_round(queue_root, repo_root=X)` + accepted 票 → `X/orchestrator/v1/sessions/<role>/DONE_<tid>.md` 存在；**主仓同名路径未被写** |
| C5 | T17-2 seal 透传 | `seal --repo-root X` 写 X；`--repo-root` 缺省时仍写 `V1_ROOT`（行为不变） |
| C6 | T17-3 不回归 | `test_dev716_seam_gates.py`、`scripts/test_dev361_unit.py` 全绿；「已存在不覆盖」语义不变 |
| C7 | 零写库 | patch 全文 `data/` 命中 0；无 SQL/写库调用 |
| C8 | 双树 C8 | HEAD 与 HEAD+patch 各跑 C6 测试集，`^FAILED|^ERROR` 集合 diff 为空（贴两树计数） |
| C9 | 报告格式 | 首行 `# 复核报告：DS-QA-354`；含 `## Evidence Matrix` 七列（size/MD5 实值禁占位符）；结论段写 `PASS` / `PASS_WITH_CAVEAT` / `FAIL`；判 PASS_WITH_CAVEAT 时每条 CAVEAT 写明是否阻断结案 |

## §三 输出要求

- 报告落 `_queue/outbox/DS-QA-354.1/`，文件 `复核报告-DS-QA-354-独立复核-DS-DEV-717-接缝B收口-repo-root透传-测试质量.md`，随后 `seal --tid DS-QA-354 --role qa --repo-root /home/super/workbuddy/fusion-trade`。
- 纯只读：不写库、不改码、不 commit、不碰 `data/`；临时产物只放 `/tmp/qa354/`。
- 会话正文回报一行（结论 + 关键计数）。

*PM · 2026-12-27 · PM-1663 · 派单 DS-QA-354（R11）*
