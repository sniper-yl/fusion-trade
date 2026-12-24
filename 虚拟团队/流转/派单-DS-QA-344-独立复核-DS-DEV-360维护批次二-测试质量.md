# 复核单：DS-QA-344 · R11 独立复核 DS-DEV-360 自流转维护批次二

> **单号**：DS-QA-344｜**索引**：#705｜**派发回合**：PM-1598｜**派发角色**：PM
> **承接角色**：测试/质量｜**性质**：R11 独立复核（**纯文档/只读复核**：不写库、不改码、不 commit）
> **被复核单**：DS-DEV-360（#704）｜**交付件**：`交付-DS-DEV-360-自流转维护批次二-开发.md`（MD5 `5da6672afb90`）+ `patch-DS-DEV-360-自流转维护批次二-开发.patch`（MD5 `48a9574d61d8`，7 文件）
> **独立性要求（R11）**：独立会话产出，不采信开发/PM 自述；所有数字独立重跑或独立探针，附可复跑命令与原始输出。
> **基线**：`e135dd5`（交付基线；代码已入 HEAD，`git apply -R --check` rc=0 即「工作区 == 已应用态」）

> ### ⚠️ 落盘硬要求（PM-1564 教训，自本单起写进派单头）
> 1. **开工第一件事**：先把报告骨架落盘 `虚拟团队/流转/复核报告-DS-QA-344-独立复核-DS-DEV-360维护批次二-测试质量.md`（首行 `# 复核报告：…`，`## §〇 结论` 写 `TBD`），**再开始跑探针**；
> 2. **每完成一项 C 判据就追加落盘一次**，禁止攒到最后一次性写；
> 3. **收尾三查后才允许回复**：①报告文件存在且非空；②`orchestrator/v1/sessions/qa/DONE_DS-QA-344.md` 已落（front-matter `stage: test`、`status: done`，**禁把 `done` 写到 `stage`**）；③§〇 结论已填（非 TBD）。
> 4. 报告必含 `## Evidence Matrix` 七列表格（E 项/命令/输出摘要/产物路径/mtime/size/MD5，**E1–E5 行首恰为 E1…E5**）；缺任一语义列机检即判不过（C-12 R7 前瞻规则）。

> ### 取件自检（五要素，缺一即停手回报）
> ① 派单件 = 本文件（`派单-DS-QA-344-…-测试质量.md`）；② 被复核交付件 = `交付-DS-DEV-360-…-开发.md`（MD5 须 = `5da6672afb90`）；③ 被复核 patch = `patch-DS-DEV-360-…-开发.patch`（MD5 须 = `48a9574d61d8`）；④ 判据条数 = 本文件 §二 的 C1–C11；⑤ 报告落点名 = 本文件头「落盘硬要求」第 1 条。**任一指纹指向邻单（340/341/342/343）即判错单，停手回报 PM。**

---

## §一 复核范围

- **只复核** DS-DEV-360 的 **M2–M6 + C-11/C-13/C-14/C-15**（7 文件）。
- M1 属 DS-DEV-359（#701，另由 DS-QA-343 复核），**不在本单范围**。
- 复核对象：交付件 + patch 解出物 + HEAD 代码。

## §二 判据（C1–C11，逐项独立探针）

| # | 判据 | 独立探针要求 |
|---|---|---|
| C1 | 三件齐 + MD5 + 工作区一致性 | 交付件/patch 存在；MD5 与派单头一致；7 个 patch 文件全部 `git cat-file -e HEAD:<p>`；`git apply -R --check` rc=0 |
| C2 | **M2 data_copy_sweep** | `KEEP_N=2` / `KEEP_DAYS_DEFAULT=7` / dry-run 默认 / 顶层主库（`fusiontrader.db`、`store_str_minute_history.db`）排除 / 未引用才删——独立构造沙箱目录验证四特征 |
| C3 | **M3 + C-11 stage_carryover** | 「曾处阶段」语义：卡 dev + 回执 check → True；回执 test（从未处过）→ False；未来阶段 → False |
| C4 | **M4 K-1 禁改路径** | `safeio.FORBIDDEN_PATHS` 守卫在位；本单只补测（`test_dev360_fixes.py` M4 段），无重写 |
| C5 | **M5 lease 校验** | `queue_ticket expire`：未到期拒绝（rc≠0）+ `--force` 强回盘 + 坏值 `lease_unknown` 留痕 |
| C6 | **M6 + C-15 monitor** | `queue_monitor` 缺 `repo_root` fail-fast；`timed_out` 流水独立落盘 |
| C7 | **C-12 证据矩阵同义词（按 R7 更正后判据）** | ①七列样例 → `validate_evidence_matrix` = `(True, [])`；②缺任一语义列（如 MD5）→ `(False, ['证据矩阵表头缺列：MD5'])`；③**不得**用旧 5 列报告作判据（原判据已由 R7 作废） |
| C8 | **C-13 preclose 找件** | `close_release._find_deliverable` 走 `accept_prefixes(role)` 单一源（QA 段认 `复核报告-`），未另立口径 |
| C9 | **C-14 首行校验** | `validate_deliverable_head`：`复核报告-*` 首行认 `# 复核报告：<tid>`（与交付件口径分离） |
| C10 | **零越界** | patch 未碰 `wakeup.py`（M1 属 #701）、未判 gate、未写库、未碰 `data/`、未消耗 R3 |
| C11 | 回归 | 定向 `pytest tests/test_dev360_fixes.py` 全过；`orchestrator/v1` 全量零回归（独立重跑并附输出） |

## §三 输出

- 报告：`虚拟团队/流转/复核报告-DS-QA-344-独立复核-DS-DEV-360维护批次二-测试质量.md`
- 回执：`orchestrator/v1/sessions/qa/DONE_DS-QA-344.md`（`stage: test`、`status: done`）
- 结论：PASS / PASS_WITH_CAVEAT / FAIL（附 CAVEAT 逐条）

*PM · 2026-12-24 · PM-1598 · DS-QA-344 派单（R11）*