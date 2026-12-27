# 粗评：DS-DEV-715 · T16 route 感知幂等收口 · PM

> **单号** DS-DEV-715｜**索引** #718｜**评审回合** PM-1650（2026-12-27 12:25）
> **交付件** `_queue/outbox/DS-DEV-715.1/交付-DS-DEV-715-T16-route感知幂等收口-开发.md`（6,927 B / `6334936330e4a910c38c6ac0be3d1149`）
> **patch** `patch-DS-DEV-715-T16-route感知幂等收口-开发.patch`（8,071 B / `4c2f3c1fcbb8d14b8675b8f3a63bf569`，**2 文件 / +148 −2**）
> **回执** `_queue/outbox/DS-DEV-715.1/DONE_DS-DEV-715.md`（00:41:07 seal / 00:42:04 accepted）
> **基线** `ad1e2c2`
> **结论**：**PASS_WITH_CAVEAT**

---

## §一 三源核验

| 源 | 实测 |
|---|---|
| 索引 | #718 **已派发**（PM-1649 派单） |
| 台账 | PM-1648 714 入库 → PM-1649 派单 #718 → 00:33:03 `auto_issue` → 00:34:43 `claim`（pid-303894）→ 00:42:04 `accepted` |
| 交付件 | 三件齐（交付 6,927 B / patch 8,071 B / DONE 255 B）；证据 `_evidence/DS-DEV-715/T16-{1..5}.md` 5 件 |

## §二 PM 亲跑复核

| # | 项目 | 结果 |
|---|---|---|
| 1 | 交付/patch MD5 重算 | `63349363…` / `4c2f3c1f…`，与 §六/§七 自述一致 |
| 2 | patch 解出物 | `git apply --numstat` = `scripts/queue_monitor.py +19 −2`、`orchestrator/v1/tests/test_dev715_t16_route_idempotency.py +129 −0`（新文件） |
| 3 | 仅 T16 增量 | `grep "^+" patch \| grep "_attempt_sealed\|release_sealed_claimant"` = **0**（仅 1 行上下文引用）；无 D-5、无 D-1~D-4 hunk |
| 4 | 干净树 apply | `/tmp/dev715r/`（`git archive HEAD=ad1e2c2`）：tree B `git apply --check` **rc=0** → apply rc=0 |
| 5 | 证据 E1–E5 | 5 件 MD5 逐件重算 = `0e3f3c22…`/`49f92bb0…`/`f5b40e46…`/`83af64a8…`/`916e217f…`，与矩阵 **5/5 相符** |
| 6 | **C8 双树全量回归** | tree A（HEAD `ad1e2c2`）`621 passed, 91 subtests`；tree B（HEAD+patch）`627 passed, 91 subtests`（+6 新测）；`^FAILED` diff **空** |
| 7 | 三必答/零越权 | 首行 `# 交付：`；零写库、`/tmp` 沙箱；不碰 `data/`、`虚拟团队/**`；K-1 grep 零命中 |

## §三 CAVEAT 与 PM 自做加固

| # | 事项 | 处置 |
|---|---|---|
| C-1 | **受理后交付件漂移**：`accepted` 记于 00:42:04，而交付件 mtime **00:43:20**（晚 76s）；`pm_inbox/DS-DEV-715.md` 记「机械检查：六项全过」，即受理版本与现文件不同（patch mtime 00:41:25、DONE 00:41:07 均早于 accepted，未漂移） | 不阻断：现文件与 patch/证据 5/5 一致且通过全部 8 项闸门；登记为**机制缺口**（受理后未冻结交付件，可能使受理证据 ≠ 结案证据），列入后续改进 |
| C-2 | **闸门假 FAIL 已修（PM-1650 自做）**：`scripts/queue_ticket.py::_check_matrix` 原只锚定首个「Evidence Matrix」出现处；本件 §一三必答第 2 条正文写了「见 §六 Evidence Matrix」，导致现行文件跑 `check_delivery` 报「Evidence Matrix 后无表格」→ 合法交付件会被误拒 | PM 已加固为**逐 occurrence 探测合规七列表头**，并加 4 条回归单测（`.venv/bin/python -m unittest discover -s orchestrator/v1/tests -p test_dev715_matrix_gate.py` → 4/4 OK）；加固后本件 `check_delivery` **8/8 OK**。同批入库（PM 自做，非开发交付件） |
| C-3 | 与 QA-351（C-5）合计两个闸门缺口：矩阵**列名/行**机检加固完成；矩阵**单元格值**（`(见下)`/`T02:xx` 类占位）仍无机检 | 登记后续改进（扩 `_placeholder_fails` / 矩阵值校验），本单不阻断 |

## §四 结论

**PASS_WITH_CAVEAT**：C-1~C-3 均非阻断。放行 R11 独立复核（**DS-QA-352 / #719**，纯只读）。

*PM · 2026-12-27 · PM-1650 · 粗评 PASS_WITH_CAVEAT*