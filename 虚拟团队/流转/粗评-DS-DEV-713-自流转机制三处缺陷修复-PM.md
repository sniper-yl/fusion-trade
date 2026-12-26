# 粗评：DS-DEV-713 · 自流转机制三处缺陷修复（+D-4）· 第 2 次交付 · PM

> **单号** DS-DEV-713｜**索引** #713｜**评审回合** PM-1634（2026-12-26）
> **交付件** `虚拟团队/流转/交付-DS-DEV-713-自流转机制三处缺陷修复-开发.md`（15,419 B / MD5 `4e0436ea4097455caf98135001ff32c6`）
> **patch** `虚拟团队/流转/patch-DS-DEV-713-自流转机制三处缺陷修复-开发.patch`（51,671 B / MD5 `0ef5b8a7557fb748711648c69ada8cd2`，5 文件 / +872 −15）
> **回执** `虚拟团队/流转/_queue/outbox/DS-DEV-713.2/DONE_DS-DEV-713.md`（`stage: check` / `status: done`，15:29:09 盖章，15:29:23 accepted）
> **基线** `5cb23f1`（master HEAD）
> **结论**：**PASS_WITH_CAVEAT**

---

## §一 三源核验

| 源 | 实测 |
|---|---|
| 索引 | #713 **已派发**（PM-1630 派单；PM-1632 R7 追加 D-4 未改状态） |
| 台账 | PM-1630 派单 → PM-1632 attempt 1 超时中断 + R7 + D-4 → PM-1633 占位闸门（同期）→ 本回合粗评 |
| 交付件 | 交付 15,419 B / `4e0436ea…`；patch 51,671 B / `0ef5b8a7…`；DONE 255 B（attempt 2） |

## §二 PM 抽样亲核（独立重跑，不采信开发自述）

| 项 | 命令 | 实测 | 判定 |
|---|---|---|---|
| 受理检查 | `sign_gate.validate_deliverable(text, role="DEV")` | `(True, [])`（含 PM-1633 新增占位闸门，17 处占位已清零） | ✓ |
| 证据矩阵 | `validate_evidence_matrix(路径)` | `(True, [])`（字面 `## Evidence Matrix` + 七列） | ✓ |
| patch 落 HEAD | `git archive HEAD` → `git apply --check` | **rc=0**（clean HEAD 归档；5 文件：`orchestrator.py`/`queue_monitor.py`/`queue_ticket.py`/`test_dev361_unit.py` + 新文件 `queue_sandbox_t713.py`） | ✓ |
| 单测（361 域） | `pytest scripts/test_dev361_unit.py -q` | **33 passed**（含 D-1 冷却穿透断言） | ✓ |
| 全量回归 | `pytest orchestrator/v1 -q` | **621 passed / 91 subtests / 0 failed**（含 PM-1633 新增 4 测） | ✓ |
| 证据件齐 | `ls _evidence/DS-DEV-713/` | **13 件**（T1–T13），逐件含 `PASS` | ✓ |
| D-4 风暴不复现 | `_log` 里 `return_dead_claimant` 时间序列 | 6 次全在 **15:12–15:17**（修复前），**15:17:27 后零新事件**；当前 session pid-226487 存活 | ✓ |
| 契约未破坏 | `grep poll_role / ensure_pending` | `poll_role` 签名未变；`ensure_pending` 仅加关键字 `bridge: bool = True`（旧调用语义不变） | ✓ |

## §三 CAVEAT

| 编号 | 内容 | 处置 |
|---|---|---|
| C-1 | 流转区 patch 旧副本（47,434 B / 15:16:27）与 outbox 终稿（51,671 B / 15:28:38）不同；交付件写的 MD5 对应 outbox 终稿 | **PM 已用 outbox 终稿覆盖流转区**（现两份 MD5 均 `0ef5b8a7…`）。非交付缺陷，属归档时序，登记备查。 |
| C-2 | attempt 1 撞 `ROLE_TIMEOUT=3600s` 未 seal（WIP 被 attempt 2 接续） | D-4 已覆盖死 claimant 场景；**超时本身（3600s 偏短）另记技术债**，不在本单扩范围。 |
| C-3 | D-4 在修复前真实引发 6 次票回盘 + 6 个 oneshot 堆积（T12 事故复盘） | 开发已在同文件域修复（`_session_claimant`），且有 T12 证据 + 15:17:27 后零复发实证。**R11 须独立复核该修复不是「只对当前场景有效」**。 |
| C-4 | 交付件头写「§三 T1–T10 / §四 E1–E8」，实际证据扩到 T11–T13（回归/claimant 修复/兼容） | 属超交（多交不多交少），不阻断；R11 可据 T11–T13 加验。 |

## §四 后续动作

1. 放行 R11 独立复核（另派单 `DS-QA-349` / #714）。
2. R11 通过后结案：patch 5 文件入主仓 + PM-1633 的 `sign_gate.py`/`test_sign_gate.py` 随批入库 → #713 结案。
3. 结案后评估 SL 线接入自流转链（守门人待新方案稳定后再切换，见 HANDOFF §13）。

*PM · 2026-12-26 · PM-1634 · 粗评 PASS_WITH_CAVEAT*