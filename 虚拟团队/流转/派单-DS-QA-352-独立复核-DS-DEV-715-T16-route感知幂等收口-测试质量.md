# 派单 · DS-QA-352 · 独立复核 DS-DEV-715 T16 route 感知幂等收口 · 测试质量

> **单号** DS-QA-352｜**索引** #719｜**派单回合** PM-1651（2026-12-27 12:28）
> **角色**：测试/质量（QA）｜**优先级** P1｜**性质**：R11 独立复核（纯只读：不写库、不改码、不 commit、不碰 `data/`）
> **被复核单**：DS-DEV-715（#718）attempt 1｜**基线** `ad1e2c2`
> **前序**：PM-1650 粗评 PASS_WITH_CAVEAT（C-1 受理后漂移、C-2 闸门假 FAIL 已 PM 自做加固、C-3 矩阵值占位缺口登记）

---

## §一 取件自检五要素（开工前逐项确认，会话正文回一行）

1. **单号**：`DS-QA-352`（票 `_queue/inbox/DS-QA-352.N.md`，领票后核对 attempt）；
2. **被复核件**：`虚拟团队/流转/交付-DS-DEV-715-T16-route感知幂等收口-开发.md`（6,927 B / MD5 `6334936330e4a910c38c6ac0be3d1149`）——**先复算 MD5，不符即停手回报**；
3. **patch**：`虚拟团队/流转/patch-DS-DEV-715-T16-route感知幂等收口-开发.patch`（8,071 B / MD5 `4c2f3c1fcbb8d14b8675b8f3a63bf569`，2 文件 / `queue_monitor.py +19 −2`、`tests/test_dev715_t16_route_idempotency.py +129 −0`）；
4. **派单原文**：`虚拟团队/流转/派单-DS-DEV-715-T16-route感知幂等收口-开发.md`（§二 T16-1..T16-5）；
5. **粗评**：`虚拟团队/流转/粗评-DS-DEV-715-T16-route感知幂等收口-PM.md`（PM-1650）。

## §二 复核判据（C1–C9）

| # | 判据 | 独立方法 |
|---|---|---|
| C1 | 交付件齐全（交付+patch+DONE+`_evidence/DS-DEV-715/T16-{1..5}.md`） | `ls`/`md5sum` 复算；E1–E5 与矩阵逐项比对（应为 `0e3f3c22…`/`49f92bb0…`/`f5b40e46…`/`83af64a8…`/`916e217f…`） |
| C2 | patch 仅 T16 增量 | 干净树 `git apply --numstat`；`grep "^+" patch \| grep "_attempt_sealed\|release_sealed_claimant"` = **0**（仅 1 行上下文）；无 D-1~D-5 hunk |
| C3 | clean HEAD apply | `git archive HEAD=ad1e2c2` 两棵树，B 树 `git apply --check` rc=0 → apply |
| C4 | T16-2 attempt 感知幂等真跑 | 独立复跑 `tests/test_dev715_t16_route_idempotency.py`（6 passed）：同 attempt 跳过 / attempt 递增重路由 |
| C5 | T16-3 既有 route 行为回归 | `pytest tests/test_dev360_fixes.py -q`（30 passed）+ 相关测试 |
| C6 | C8 双树全量回归 0 新增失败 | A=HEAD `621 passed`、B=HEAD+patch `627 passed`，`^FAILED` diff 空；另含 PM 自做 `test_dev715_matrix_gate.py` 4/4 |
| C7 | 零越权/零写库 | patch 仅 2 文件（1 代码 + 1 测试）；沙箱 `/tmp`；不碰 `data/`、`虚拟团队/**` |
| C8 | 受理闸门（加固后） | `scripts/queue_ticket.py::check_delivery` 复跑 **8/8 OK**；矩阵首现正文「Evidence Matrix」不再误判 |
| C9 | CAVEAT 核对 | C-1 交付件 mtime 00:43:20 > accepted 00:42:04（受理后编辑；现件与 patch/证据一致）；C-2 矩阵闸门已加固；C-3 矩阵**单元格值**机检仍缺 |

- **报告格式**：首行 `# 复核报告：DS-QA-352`；含 `## Evidence Matrix`（七列，size/MD5 实值禁占位符）；结论段写 `PASS` / `PASS_WITH_CAVEAT` / `FAIL`。
- 判 PASS_WITH_CAVEAT 时，**每条 CAVEAT 必须写明是否阻断结案**。

*PM · 2026-12-27 · PM-1651 · 派单 DS-QA-352（R11）*