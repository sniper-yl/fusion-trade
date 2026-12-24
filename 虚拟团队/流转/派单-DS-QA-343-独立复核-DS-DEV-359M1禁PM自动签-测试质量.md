# 复核单：DS-QA-343 · R11 独立复核 DS-DEV-359 自流转维护小单（M1/F-5）

> **单号**：DS-QA-343｜**索引**：#703｜**派发回合**：PM-1598｜**派发角色**：PM
> **承接角色**：测试/质量｜**性质**：R11 独立复核（**纯文档/只读复核**：不写库、不改码、不 commit）
> **被复核单**：DS-DEV-359（#701）｜**交付件**：`交付-DS-DEV-359-自流转维护小单-开发.md`（MD5 `eb7fcef4e479`）+ `patch-DS-DEV-359-M1-F5-PM签字段零spawn-开发.patch`（MD5 `a13ed5eb83f6`）
> **独立性要求（R11）**：独立会话产出，不采信开发/PM 自述；所有数字独立重跑或独立探针，附可复跑命令与原始输出。
> **基线**：`f138601`（HEAD）

> ### ⚠️ 落盘硬要求（PM-1564 教训，自本单起写进派单头）
> 1. **开工第一件事**：先把报告骨架落盘 `虚拟团队/流转/复核报告-DS-QA-343-独立复核-DS-DEV-359M1禁PM自动签-测试质量.md`（首行 `# 复核报告：…`，`## §〇 结论` 写 `TBD`），**再开始跑探针**；
> 2. **每完成一项 C 判据就追加落盘一次**，禁止攒到最后一次性写；
> 3. **收尾三查后才允许回复**：①报告文件存在且非空；②`orchestrator/v1/sessions/qa/DONE_DS-QA-343.md` 已落（front-matter `stage: test`、`status: done`，**禁把 `done` 写到 `stage`**）；③§〇 结论已填（非 TBD）。
> 4. 报告必含 `## Evidence Matrix` 七列表格（E 项/命令/输出摘要/产物路径/mtime/size/MD5，**E1–E5 行首恰为 E1…E5**）；缺任一语义列机检即判不过（C-12 R7 前瞻规则）。

> ### 取件自检（五要素，缺一即停手回报）
> ① 派单件 = 本文件（`派单-DS-QA-343-…-测试质量.md`）；② 被复核交付件 = `交付-DS-DEV-359-…-开发.md`（MD5 须 = `eb7fcef4e479`）；③ 被复核 patch = `patch-DS-DEV-359-…-开发.patch`（MD5 须 = `a13ed5eb83f6`）；④ 判据条数 = 本文件 §二 的 C1–C10；⑤ 报告落点名 = 本文件头「落盘硬要求」第 1 条。**任一指纹指向邻单（340/341/342/344）即判错单，停手回报 PM。**

---

## §一 复核范围

- **只复核** DS-DEV-359 的 **M1/F-5（禁 pm 在 `pm-review`/`test-review` 被自动 spawn）** 及其测试。
- M2–M6 已移出至 DS-DEV-360（#704），**不在本单范围**。
- 复核对象：交付件 + patch 解出物 + 生产实据（`state/pm_inbox/`）。

## §二 判据（C1–C10，逐项独立探针）

| # | 判据 | 独立探针要求 |
|---|---|---|
| C1 | 三件齐 + MD5 + 可应用 | 交付件/patch 存在；MD5 与派单头一致；干净 worktree @ `f138601` `apply --check` rc=0 |
| C2 | **M1 四例行为契约** | 独立构造四例：①pm+`pm-review` ②pm+`test-review` ③非 pm 角色 ④非签字段 stage——直调 `wakeup.run()`，断言 ①② 零 adapter 投递 + `pm_inbox` 落盘 + `manual_sign_required`；③④ 正常投递 |
| C3 | 幂等 | 同拍重复跑 → 不重复写 `pm_inbox`、不重复记事件 |
| C4 | 不入 backoff / 不写 delivered | `state/wakeup.jsonl` 无 `delivered` 事件、无 `backoff`/`max_wakes` 递增 |
| C5 | **R3 不变式** | `wakeup.py` 内 `safeio.v1_write(` 唯一写点（count=1）；未新增因子试验、未消耗 R3 |
| C6 | 零越权 | patch 域 = `wakeup.py` + 3 个测试文件；未改 `scripts/`、`v1bridge.py`、`orchestrator.py`、`state_map.py` |
| C7 | **扩围定性复核** | patch 4 文件 vs 白名单 2：独立判定多出的 `test_wakeup.py`/`test_done_stage_352.py` 是否为**断言级**旧断言改写（非实现逻辑）——若是则同意 CAVEAT，若含实现逻辑则判 FAIL |
| C8 | 生产实据 | `state/pm_inbox/DS-QA-342.md`（654B）字段与本单实现一致；`DS-DEV-359.md`/`DS-DEV-360.md`（各 658B）为 M1 在生产 cron 的落盘实据 |
| C9 | 回归 | 定向 `pytest tests/test_dev359_fixes.py` 全过；`orchestrator/v1` 全量零回归（独立重跑并附输出） |
| C10 | 报告规范 | 本报告 Evidence Matrix 七列（E1–E5） |

## §三 输出

- 报告：`虚拟团队/流转/复核报告-DS-QA-343-独立复核-DS-DEV-359M1禁PM自动签-测试质量.md`
- 回执：`orchestrator/v1/sessions/qa/DONE_DS-QA-343.md`（`stage: test`、`status: done`）
- 结论：PASS / PASS_WITH_CAVEAT / FAIL（附 CAVEAT 逐条）

*PM · 2026-12-24 · PM-1598 · DS-QA-343 派单（R11）*