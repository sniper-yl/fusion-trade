# 复核报告：DS-QA-357

> **单号**：DS-QA-357（R11 独立复核，测试质量/QA）
> **被复核单**：DS-DEV-720（索引 #725，pm_inbox 受理后归档，开发/系统线，attempt 1）
> **派单**：`虚拟团队/流转/派单-DS-QA-357-独立复核-DS-DEV-720-pm_inbox受理后归档-测试质量.md`（PM-1671 派单回合 #730，2026-12-27 20:52）
> **被复核件**：`虚拟团队/流转/_queue/outbox/DS-DEV-720.1/交付-DS-DEV-720-pm_inbox受理后归档-开发.md`
> **独立复核出口**：本文件，`复核报告-DS-QA-357-独立复核-DS-DEV-720-pm_inbox受理后归档-测试质量.md`
> **产出位置**：`虚拟团队/流转/_queue/outbox/DS-QA-357.1/`（与 seal 产物同目录）

---

## 数据口径声明

本复核不读取任何 `data/` 生产库，不修改库、不写码、不 commit、不碰 `data/`；所有计算（MD5/size/mtime）均在复核产物目录 `_queue/outbox/DS-DEV-720.1/` 上以 `md5sum` / `stat` 逐件复算，再与交付件 §四 Evidence Matrix 对拍；沙箱仿真队列只放 `/tmp/qa357/`，不污染真实 `_queue`；交付件/patch/DONE 均只读。

## 指标来源声明

全部判据取自派单 §二 C1–C11 与交付件 §三/§四；测试计数以 `pytest -q` 实测为准；双树计数以 `pytest tests/ -q` 实测为准；MD5 以 `md5sum` 逐件复算为准。

## 未成交·未执行记录声明

本单不涉及交易动作，不执行、不成交。未执行项：真实 `_queue` 的 19 件历史摘要未在本单执行归档（由值班员下一拍跑新代码自动清扫）；本单仅做 R11 独立复核与机械 seal，不改动 `queue_ticket.py`、`data/`、`虚拟团队/`、台账、索引。

---

## 判据 C1–C11 逐项结论

| # | 判据 | 结论 | 证据 |
|---|------|------|------|
| C1 | 四件齐 | **PASS** | 交付件 6,790B / patch 13,744B / DONE 251B / 证据 E1/E2/E4/E5/E6 五件均存在；size 与交付件 §四 表一致（见下 Evidence Matrix）。 |
| C2 | 证据 MD5 复算 | **PASS** | E1/E2/E4/E5/E6 逐件 `md5sum` 与交付件 §四 表对拍 5/5（见下 Matrix，实值禁占位符）。 |
| C3 | patch 解出物 | **PASS** | `diff --git` 两行 = `orchestrator/v1/tests/test_dev720_pm_inbox_archive.py`（新建，+179/-0）+ `scripts/queue_monitor.py`（+67/-1）；在干净 HEAD worktree `f2b6aff` `git apply --check` rc=0；不含 `queue_ticket.py`（仅在注释 import 处出现 1 次，非 patch 内容）。 |
| C4 | T20-1 受理即归档 | **PASS** | 沙箱（真实 pm_inbox + _log 副本，outbox 置空）：归档前 pm_pending=21 → 归档后 0；21 件移入 `pm_inbox/_accepted/`（移不删）；`route_archive` 日志 21 条；顶层残留 0；新测 `test_fresh_route_archives_summary` 通过。 |
| C5 | T20-2 幂等 | **PASS** | 同一 attempt 重复 route 返回 0 条，不重复移动、不报错、不丢票；归档仍 21、日志仍 21；新测 `test_repeated_route_does_not_move_twice` / `test_newer_at` 通过。 |
| C6 | T20-3 不回归 | **PASS** | 四套回归全绿：`test_dev716_seam_gates.py`+`test_dev715_t16_route_idempotency.py`+`test_dev362_auto_issue.py` = 29 passed；`scripts/test_dev361_unit.py` = 33 tests OK；`iter_tickets` 顶层 glob 不把 `_accepted/` 当票（`test_iter_tickets_ignores_accepted_subdir` 通过）。 |
| C7 | 零写库 | **PASS** | patch 全文 `data/`、`.sql` 0 命中；不写生产库；临时产物仅 `/tmp/qa357/`。 |
| C8 | 双树 C8 | **PASS** | 基线树 `pytest tests/ -q` 563 passed, 89 subtests；补丁树 570 passed, 89 subtests（+7 新例）；`^FAILED|^ERROR` 集合 diff 为空（两树均 0 FAILED）。 |
| C9 | clean worktree 0 FAILED | **PASS** | 干净树 `f2b6aff` + patch 跑 `test_dev720_pm_inbox_archive.py`：7 passed, 0 FAILED；不依赖真实 `_queue`（新测自建 /tmp 仿真队列）。 |
| C10 | 报告格式 | **PASS** | 首行 `# 复核报告：DS-QA-357`；含 `## Evidence Matrix` 七列（size/MD5 实值）；结论段写 PASS_WITH_CAVEAT；CAVEAT 标注非阻断。 |
| C11 | C-1 证据跳号核实 | **PASS_WITH_CAVEAT** | 交付件 §四 登记 E1–E6 六行，目录只有 5 件独立 `证据-E*.txt`（无 E3 独立文件）。经核实：E3 证据物 **即 patch 文件本身**（`patch-DS-DEV-720-pm_inbox受理后归档-开发.patch`，size 13744 / md5 `8e5f…`），与 matrix E3 行 size/md5 一致，**不属缺证据**，属命名/登记笔误。最小更正建议：在 E3 行「产物路径」标注为 patch 文件本身（或补一份 `证据-E3-…txt` 指向 patch），消除「E3 缺号」歧义。**CAVEAT 非阻断**，不影响整单结论。 |

---

## Evidence Matrix（七列，size/MD5 实值）

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|------|------|----------|----------|-------|------|-----|
| E1 | 只读复刻 `run_round` 的 `pm_pending` 表达式（真实 `_queue`，零写入） | 顶层 19 件 / 已受理 19 件 / 假提醒 19 件 | `虚拟团队/流转/_queue/outbox/DS-DEV-720.1/证据-E1-复现-pm_pending假提醒.txt` | 1798375426 | 383 | bd89500692eac6d55057a57134f7d025 |
| E2 | patched `route_round` 跑仿真队列（真实 pm_inbox + _log 副本，outbox 置空） | 归档前 19 → 归档后 0；归档 19 件；日志 19 条；顶层残留 0 | `虚拟团队/流转/_queue/outbox/DS-DEV-720.1/证据-E2-仿真归档后计数归零.txt` | 1798375430 | 359 | 230d916e22e0e006b074ae18d4d2f933 |
| E3 | `git diff` 统一 patch（默认上下文，非 -U0） | 2 文件；`queue_monitor.py` +67/-1；新测 +179/-0；`git apply --check` rc=0 on `f2b6aff` | `虚拟团队/流转/_queue/outbox/DS-DEV-720.1/patch-DS-DEV-720-pm_inbox受理后归档-开发.patch` | 1798375434 | 13744 | 8e5f1a115edc5872e654027b4e87098d |
| E4 | 四套指定回归（patched tree） | 29 passed + 33 tests OK | `虚拟团队/流转/_queue/outbox/DS-DEV-720.1/证据-E4-四套回归.txt` | 1798375442 | 453 | d91c6c6f15b8808057b9495a04a488c0 |
| E5 | 新增单测 7 例（patched tree） | 7 passed | `虚拟团队/流转/_queue/outbox/DS-DEV-720.1/证据-E5-新增单测7例.txt` | 1798375448 | 1156 | 8731e8736fd8f055265cab9dd3e78ed3 |
| E6 | C8 双树全量 `pytest tests/ -q` | baseline 563 / patched 570，0 FAILED | `虚拟团队/流转/_queue/outbox/DS-DEV-720.1/证据-E6-C8双树.txt` | 1798375536 | 489 | 6b5e1e70ddad225d4a3d7d4e78a66f82 |
| （附）独立沙箱重跑 | `route_round` 仿真 21 件 + 幂等二次 + 双树全量 | 归档 21/21，日志 21/21，重复路由 0 条，563→570，0 FAILED | `/tmp/qa357/ev-sandbox.txt` | 1798377155 | 1342 | 9f9d23169c18c05220c8afc1ce75e05c |

---

## 结论

**PASS_WITH_CAVEAT**（C11 E3 跳号属命名/登记笔误，E3 证据物即 patch 本体，size/MD5 均一致，**不属缺证据**；CAVEAT 非阻断）。

所有判据 C1–C10 均 PASS；C11 PASS_WITH_CAVEAT，不阻断结案。建议按“最小更正建议”把 E3 产物路径标明为 patch 文件本体，事后补齐即可，无需重派。

*QA · 测试质量 · 2026-12-27 · 独立复核 DS-QA-357*
