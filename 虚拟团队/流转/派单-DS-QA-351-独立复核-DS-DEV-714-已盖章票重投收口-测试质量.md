# 派单 · DS-QA-351 · 独立复核 DS-DEV-714 已盖章票被死 claimant 重投收口（D-5）· 测试质量

> **单号** DS-QA-351｜**索引** #717｜**派单回合** PM-1645（2026-12-27 00:10）
> **角色**：测试/质量（QA）｜**优先级** P1｜**性质**：R11 独立复核（纯只读：不写库、不改码、不 commit、不碰 `data/`）
> **被复核单**：DS-DEV-714（#716）attempt 3｜**基线** `e714534`（713 已入库，D-5 patch 可直接对 clean HEAD apply）
> **前序**：attempt 1 拒收（基线时机）→ attempt 2 假交付（派单副本）→ attempt 3 复用 attempt 1 产物 + §九 R7 基线更新；PM-1644 粗评 PASS_WITH_CAVEAT（C-1~C-4 非阻断）

---

## §一 取件自检五要素（开工前逐项确认，会话正文回一行）

1. **单号**：`DS-QA-351`（票 `_queue/inbox/DS-QA-351.N.md`，领票后核对 attempt）；
2. **被复核件**：`虚拟团队/流转/_queue/outbox/DS-DEV-714.3/交付-DS-DEV-714-已盖章票重投收口-开发.md`（8,679 B / MD5 `c168a0f6e16c7371a6dfe17dd16d2e8b`）——**先复算 MD5，不符即停手回报**；
3. **patch**：`虚拟团队/流转/_queue/outbox/DS-DEV-714.3/patch-DS-DEV-714-已盖章票重投收口-开发.patch`（14,485 B / MD5 `5c9395c221a30c2a3fb61b3eac52f333`，**2 文件**：`scripts/queue_monitor.py +29 −0`、`scripts/queue_sandbox_t714.py +276 −0` 新文件）；
4. **派单原文**：`虚拟团队/流转/派单-DS-DEV-714-已盖章票重投收口-开发.md`（§二 T15-1..T15-5 + §八 attempt 3 口径）；
5. **粗评**：`虚拟团队/流转/粗评-DS-DEV-714-已盖章票重投收口-PM.md`（PM-1644；C-1~C-4）。

## §二 复核判据（C1–C13 类，逐项独立探针）

| # | 判据 | 独立方法 |
|---|---|---|
| C1 | 交付件齐全：交付+patch+DONE+`_evidence/DS-DEV-714/T15-{1..5}.md` 5 件 | `ls`/`md5sum` 复算，禁采信交付件自述；交付件与 DONE 首行/字面机检 |
| C2 | patch 仅 D-5 增量：不含 `_routed_attempt`、不含 713 的 D-1~D-4 hunk | `grep -c _routed_attempt`（=0）；`git apply --numstat`；对照 713 patch hunk 范围 |
| C3 | patch 可应用：clean HEAD 树 `git archive HEAD` → `git apply --check` rc=0 → `git apply`；解出物 `queue_sandbox_t714.py` MD5 = `7a5824711793cfb3cac1cf40d92a4363` | 自建 /tmp 干净树，**两棵**（见 C8） |
| C4 | 证据 E1–E5 逐件 MD5 = 交付件矩阵 | 复算 5 件 |
| C5 | T15-1..T15-5 逐条独立重跑（沙箱 `queue_sandbox_t714.py`，`/tmp` 队列根，真写不投唤醒） | 每条给修复后/修复前对照或 `_log` 计数；T15-3 断言 `claim` 次数=1 |
| C6 | C8 双树全量回归 0 新增失败 | `git archive HEAD` 两棵：A=HEAD、B=HEAD+patch；`env -u FT_ZCODE_MODE .venv/bin/python -m pytest orchestrator/v1 -q`；`grep -E "^(FAILED\|ERROR)"` diff 为空 |
| C7 | 零越权/零写库/不碰 `data/`、`虚拟团队/**`、不 commit | patch 文件域 + 交付件自述 + `/tmp` 队列根（`queue_root` 指向 /tmp 或沙箱）核对 |
| C8 | 受理闸门：首行 `# 交付：`、Evidence Matrix 七列 `E 项/命令/输出摘要/产物路径/mtime/size/MD5`、三必答三字段、patch apply | `check_delivery`（scripts/queue_ticket.py）复跑 |
| C9 | 粗评 C-1（§四 行数 +24 vs numstat +29）核对 | 以 numstat 为准，登记差异是否属实（不因自述行数错误判 FAIL，除非 patch 内容不符） |

- **报告格式**：首行 `# 复核报告：DS-QA-351`；含 `## Evidence Matrix`（七列）；结论段写 `PASS` / `PASS_WITH_CAVEAT` / `FAIL`。
- 判 PASS_WITH_CAVEAT 时，**每条 CAVEAT 必须写明是否阻断结案**。
- 遇歧义先检索再裁决；查不到标「未查证·待核」附证据链。

*PM · 2026-12-27 · PM-1645 · 派单 DS-QA-351（R11）*