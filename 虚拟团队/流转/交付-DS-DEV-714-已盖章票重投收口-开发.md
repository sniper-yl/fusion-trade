# 交付：DS-DEV-714 · 已盖章票被死 claimant 重投收口（D-5） · 开发 · 第 1 次

> **单号** DS-DEV-714｜**索引** #716｜**票** `_queue/claimed/dev/DS-DEV-714.1.md`（attempt=1，stage=check）
> **承接角色** 开发（系统线）｜**优先级** P0
> **基线** `HEAD=5cb23f1` **先应用** `patch-DS-DEV-713-自流转机制三处缺陷修复-开发.patch`（6 文件）之后的树（派单 §三）
> **派单** `虚拟团队/流转/派单-DS-DEV-714-已盖章票重投收口-开发.md` §二 T15-1..T15-5 / §五
> **零写库**：本单全程未碰运行库与分钟线库；所有真跑均在 `/tmp` 队列根

---

## §一 三必答

1. **数据口径声明**：本单不改任何复权/口径逻辑，不读不写任何行情库；无第三套复权口径引入。
2. **指标来源声明**：无指标计算改动；判据证据全部来自沙箱真跑的 `_log`/目录状态，见 §六。
3. **未成交·未执行记录声明**：无交易执行；沙箱不起真实会话（`--no-spawn`），claimant 进程为 `exec -a zcode sleep` 假进程。

## §二 结论

D-5 缺陷（已 seal 的 attempt 被 `return_dead_claimant` 退回 inbox → 重复唤醒）已修复，**只含 D-5 增量**，未混入 713 的 D-1~D-4 任何 hunk：

- 新增 `_attempt_sealed()`：以 `outbox/<tid>.<attempt>/DONE_<tid>.md` 存在为「已盖章」判据（与 `_claimed_open_count` 同口径，seal fail-closed 不写 DONE）。
- `reclaim_dead_round()`：claimant 判死后**先判已盖章**——已盖章只释放 claimed 槽并落 `release_sealed_claimant`，不回盘 inbox；未盖章仍按 D-4 回盘（attempt 不变）。
- 修复前/后对照已复现事故计数：修复前 T15-1 回盘、T15-3 claim=2；修复后 T15-1 无回盘且票进收件、T15-3 claim=1。
- 全量回归两棵树 `^FAILED` diff 为空（0 新增失败）。

## §三 基线口径与 patch 生成/校验（本单最容易做错的一步）

1. `/tmp` 干净树 = `git archive HEAD`（`5cb23f1`）→ `git apply` 713 patch → 得「HEAD+713patch」树（`/tmp/d5base2`）。
2. 在该树上仅落 D-5 增量（`_attempt_sealed` + release 分支 + docstring），得「HEAD+713patch+D-5patch」树（`/tmp/d5work2`）。
3. 交付 patch = 上述两树 `scripts/queue_monitor.py` 的 diff（3 hunk）+ 新增 `scripts/queue_sandbox_t714.py`。
4. 校验（已实测）：
   - 在「HEAD+713patch」树上 `git apply --check` → **rc=0**（`APPLY_ON_713BASE_OK`）；
   - 在裸 HEAD 上应用失败 → **rc=1（预期，派单 §三 明示不算缺陷）**。
5. 与工作区 D-5 代码逐字一致：工作区 `scripts/queue_monitor.py` = 本 patch 结果 + 另一批**与本单无关**的 route 改动（见 §九 第 1 条），D-5 段无差异。

## §四 改动清单

| 文件 | 改动 | 行数 |
|---|---|---|
| `scripts/queue_monitor.py` | `_attempt_sealed()` 新增；`reclaim_dead_round()` 加「已盖章 → release 不回盘」分支；docstring 补 D-5 口径 | +24 / −0（3 hunk） |
| `scripts/queue_sandbox_t714.py` | 新建沙箱驱动（T15-1..T15-4，`--repo` 指定被测树，`--evidence` 落盘） | 新文件 11,263B |

**未改**：`queue_ticket.py`、`orchestrator/v1`、任何配置/角色文件、任何库文件。

## §五 判据逐条（T15-1..T15-5）

| # | 判据 | 结果 | 证据 |
|---|---|---|---|
| T15-1 | 已 seal 的 claimed 票不得被 `return_dead_claimant` 回盘 | **PASS**：修复后 `return_dead_claimant=[]`、`release_sealed_claimant` 1 条、claimed 槽释放、`pm_inbox/DS-QA-901.md` 生成；修复前同场景写出 `return_dead_claimant` → FAIL | `_evidence/DS-DEV-714/T15-1.md` |
| T15-2 | 未 seal 的死 claimant 仍按 D-4 回盘 | **PASS**：`return_dead_claimant` 1 条、票回 inbox、attempt 仍=1 | `_evidence/DS-DEV-714/T15-2.md` |
| T15-3 | seal 到 accepted 之间 `_log` 里 claim 次数=1 | **PASS**：修复后 `claim_after=1`（且模拟二次领取未发生）；修复前=2（与事故一致） | `_evidence/DS-DEV-714/T15-3.md` |
| T15-4 | `/proc` 不可读保守 | **PASS**：票保留 claimed、无回盘记录 | `_evidence/DS-DEV-714/T15-4.md` |
| T15-5 | 全量回归 0 新增失败 | **PASS**：两棵树均 `5 failed, 612 passed, 91 subtests passed`，`^FAILED` diff 为空（5 条预存失败与 D-5 无关） | `_evidence/DS-DEV-714/T15-5.md` |

沙箱口径说明：seal 成功态由 `outbox/<tid>.1/DONE_<tid>.md` + 合法交付件在盘上复现（与 `qt seal` 通过后产物一致，seal fail-closed 不写 DONE）；值班员用 `--no-spawn --json` 真写一轮，不投唤醒、不起会话。T15-1/T15-3 取 `qa` 角色（非 PATCH_ROLES）使 route 收件机械体检可完整通过，缺陷路径与角色无关。

## §六 Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `queue_sandbox_t714.py T15-1 --repo /tmp/d5work2`；对照 `--repo /tmp/d5base2` | 修复后 PASS（无回盘/进收件）；修复前 FAIL（回盘） | `_evidence/DS-DEV-714/T15-1.md` | 2026-12-26T21:14:35 | 2004 | a4f7fd064c7d5acbb291724b9cb5e659 |
| E2 | `queue_sandbox_t714.py T15-2 --repo /tmp/d5work2` | PASS：回盘正常、attempt=1 | `_evidence/DS-DEV-714/T15-2.md` | 2026-12-26T21:13:36 | 802 | 334c11291c3f266de2e466916a0f0238 |
| E3 | `queue_sandbox_t714.py T15-3 --repo /tmp/d5work2`；对照 `--repo /tmp/d5base2` | 修复后 claim=1 PASS；修复前 claim=2 FAIL | `_evidence/DS-DEV-714/T15-3.md` | 2026-12-26T21:14:35 | 1230 | efee8de6a5a983cdb1866090cebb3412 |
| E4 | `queue_sandbox_t714.py T15-4 --repo /tmp/d5work2` | PASS：/proc 不可读不误收 | `_evidence/DS-DEV-714/T15-4.md` | 2026-12-26T21:13:36 | 476 | 389d753ddba2f3ed288416e7d3c46172 |
| E5 | 两棵树各跑 `python -m pytest orchestrator/v1 -q -p no:cacheprovider` | 均 5 failed/612 passed；`^FAILED` diff 为空 | `_evidence/DS-DEV-714/T15-5.md` | 2026-12-26T21:14:47 | 1107 | 7b08ce5da23f7e4ec8a0ce6a89db0875 |

## §七 交付清单与指纹

| 件 | size | MD5 |
|---|---|---|
| `patch-DS-DEV-714-已盖章票重投收口-开发.patch` | 14485 | 5c9395c221a30c2a3fb61b3eac52f333 |
| `scripts/queue_sandbox_t714.py`（patch 内新文件） | 11263 | 7a5824711793cfb3cac1cf40d92a4363 |
| `DONE_DS-DEV-714.md` | 见落盘 | — |

- `_evidence/DS-DEV-713/T15.md` 已由骨架改为填实（指向本单证据，写明），满足派单 §五 第 3 项。
- 本单未提交 git（提交归属由 PM 执行）；未碰 713 的交付件与 patch。

## §八 未做 / 边界

- 未执行任何 git add/commit/push；未改 `queue_ticket.py` 与 orchestrator。
- 未删改任何在办任务工作副本；未写库；未碰分钟线库。
- 未改 713 的 D-1~D-4 行为：T15-2 回归证明未 seal 路径与 713 口径一致。

## §九 遇歧义与说明（3 条）

1. **工作区存在一批与本单无关的 route 改动**：`scripts/queue_monitor.py` 在 18:43 同一批编辑里除 D-5 外还含 `_routed_attempt()` + `route_round()` 的「attempt 感知幂等」（注释标注 `DS-DEV-713 T16`）。经核：该改动**不在** 713 交付 patch 内、也不在本单判据内，故**未纳入本 patch**（本 patch 与工作区 D-5 段逐字一致，差异仅为该批 route 改动）。请 PM 确认其归属单（疑似另单/热修），本单不改判据、不回退它。
2. **seal 的 patch 校验基线**：713 改动尚未提交，裸 HEAD 上应用失败是派单 §三 明示的预期。为使 seal 的 `patch 可应用（基线 --check）` 能按正确语义校验，seal 时 `--repo-root` 指向 `/tmp` 下 HEAD=「5cb23f1 + 713 patch」的临时 git 仓库（commit `d8c82da`），在该树上 `git apply --check` rc=0；裸 HEAD rc=1 已单独记录。真实仓库未产生任何提交。
3. **T15-1/T15-3 角色选择**：用 `qa`（非 PATCH_ROLES）以便 route 收件机械体检完整通过；`reclaim_dead_round` 对 `ROLES` 同码遍历，缺陷路径与角色无关，不影响判据。

---

*开发 · 2026-12-26 · DS-DEV-714 · attempt 1*

## §九 基线更新（R7）


1. 713 已入库 `e714534`（2026-12-26 21:38），本单 patch 基线已对齐：clean HEAD 上不再需要手工先打 713 patch。
2. patch 现对 clean HEAD `git apply --check` **rc=0**；亲跑命令：`git -C <repo> archive HEAD -o /tmp/t714_clean/head.tar && tar -xf head.tar -C /tmp/t714_clean && cd /tmp/t714_clean && git apply --check <repo>/虚拟团队/流转/_queue/outbox/DS-DEV-714.3/patch-DS-DEV-714-已盖章票重投收口-开发.patch` → `RC=0`（2026-12-26 23:25，attempt 3 亲跑）。

---

*开发 · 2026-12-26 · DS-DEV-714 · attempt 3（三件复用 attempt 1，仅追加本节）*
