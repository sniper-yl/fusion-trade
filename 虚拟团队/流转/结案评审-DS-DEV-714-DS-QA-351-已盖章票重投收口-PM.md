# 结案评审：DS-DEV-714（#716）+ DS-QA-351（#717）· 已盖章票被死 claimant 重投收口（D-5）· PM

> **单**：DS-DEV-714（#716）｜**R11**：DS-QA-351（#717）
> **R11 报告**：`复核报告-DS-QA-351-独立复核-DS-DEV-714-已盖章票重投收口-测试质量.md`（8,608 B / MD5 `aca540f56982fb6740cf44d682f0331f`，结论 **PASS_WITH_CAVEAT 13/13**）
> **R11 回执**：`_queue/outbox/DS-QA-351.1/DONE_DS-QA-351.md`（00:24:01 seal / 00:24:01 accepted）
> **交付件**：8,679 B / `c168a0f6e16c7371a6dfe17dd16d2e8b`｜**patch**：14,485 B / `5c9395c221a30c2a3fb61b3eac52f333`（2 文件 / +305 −0）
> **基线** `e714534`
> **结论**：**PASS 接受 → 结案**

---

## §一 三源核验

| 源 | 实测 |
|---|---|
| 索引 | #716 **待复核**（PM-1644 粗评 PASS_WITH_CAVEAT）｜#717 **已派发**（PM-1645 R11） |
| 台账 | PM-1639 派单 → PM-1642 attempt 2 → PM-1643 attempt 3 → PM-1644 粗评 → PM-1645 派 R11 |
| 交付件 | `_queue/outbox/DS-DEV-714.3/` 三件齐（交付 8,679 B / patch 14,485 B / DONE 255 B）；证据 E1–E5 在 `_evidence/DS-DEV-714/` |
| R11 报告 | 8,608 B / `aca540f5…`，结论 **PASS_WITH_CAVEAT**（13/13，C1–C8 + C13 独立重跑） |

## §二 R11 结论要点（QA-351 独立重跑）

| # | 判据 | QA 结论 |
|---|---|---|
| C1 | 交付件齐全 | PASS（三件齐 + 证据 5 件） |
| C2 | patch 仅 D-5 增量 | PASS（`_routed_attempt` 0 命中） |
| C3 | patch clean HEAD apply | PASS（rc=0，sandbox `7a582471…`） |
| C4 | 证据 E1–E5 MD5 | PASS（5/5） |
| C5 | T15-1..T15-5 独立重跑 | PASS（沙箱真写，claim 计数=1） |
| C6 | C8 双树回归 | PASS（双树同构、`^FAILED` diff 空） |
| C7 | 零越权/零写库 | PASS |
| C8 | 受理闸门 | PASS（`check_delivery`） |
| C13 | 粗评 C-1 行数核对 | PASS（numstat +29/−0 为准） |

## §三 PM 抽样亲核（本会话独立复算，未采信 R11 自述）

| 项 | 实测 |
|---|---|
| patch clean-HEAD apply | `/tmp/dev714r/`（`git archive HEAD=e714534`）：`git apply --check` **rc=0** → apply rc=0；sandbox 解出 MD5 `7a5824711793cfb3cac1cf40d92a4363` |
| 仅 D-5 | `grep -c _routed_attempt` = **0**；`--numstat` = `queue_monitor.py +29 −0` / `queue_sandbox_t714.py +276 −0` |
| 证据 MD5 | `_evidence/DS-DEV-714/T15-{1..5}.md` 5/5 与交付件矩阵一致（`a4f7fd06…`/`334c1129…`/`efee8de6…`/`389d753d…`/`7b08ce5d…`） |
| C8 双树 | tree A（HEAD）`621 passed, 91 subtests`；tree B（HEAD+patch）`621 passed, 91 subtests`；`^FAILED` diff **空** |
| 闸门 | attempt 3 产物 `check_delivery` **8/8 OK** |

## §四 CAVEAT 逐条处置

| # | 事项 | 处置 |
|---|---|---|
| C-1 | 交付件 §四 行数自述 `+24/−0` vs numstat `+29/−0` | 不阻断；以 numstat 为准，留档 |
| C-2 | dev 沙箱 T15-5 报 `5 failed/612 passed`，本会话/QA 亲跑 621/0 | 不阻断；两树失败集同构，差异源于基线演进与运行件 |
| C-3 | 工作区 `queue_monitor.py` 另含**未归属** T16 route 改动（`_routed_attempt`+`route_round` attempt 感知幂等，注释标 `DS-DEV-713 T16`，18:43 同批落盘，不在 713/714 patch 内） | 不阻断本单；**单独立 DS-DEV-715（#718）暂缓**，714 提交后派单 |
| C-4 | attempt 1 拒收（基线时机）、attempt 2 假交付（派单副本） | 均非 D-5 修复本身问题；attempt 2 判废，票入 `bad/` |
| C-5 | QA-351 报告矩阵 E1/E3/E4/E5 的 size/MD5 用 `(见下)`/`(probe log)`/`(见 log)` 占位、mtime 写 `T02:xx`，`/tmp/qa351` 已清理 → 不可复取 | 不阻断结案（C1–C4/C6 已由 PM 独立复算）；登记**门禁缺口**：`check_delivery` 只查矩阵列名不查值，`sign_gate._placeholder_fails` 不识别 `(见下)`/`T02:xx` 类占位；列入后续改进 |

## §五 结案动作

1. 索引 #716 / #717 → **结案**；
2. 卡片：DS-DEV-714 → done（`pm_close_by_index`）；DS-QA-351 → done（索引 sync 收口，QA 卡不走 `sign close`）；
3. **提交仅 D-5 增量**：`git apply --cached` 714 patch（`queue_monitor.py` 3 hunk）+ 点名 add `scripts/queue_sandbox_t714.py` + 文档/台账/索引/卡片/HANDOFF；
4. **排除 T16**：工作区 `queue_monitor.py` 的 `_routed_attempt` 段不入库（留 #718）；
5. 清理：`/tmp/dev714r` 临时树、`/tmp/qa351` 已清。

*PM · 2026-12-27 · PM-1647 · 结案评审 PASS 接受*