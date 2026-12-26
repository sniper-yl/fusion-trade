# 粗评：DS-DEV-713 · 自流转机制三处缺陷修复（+D-4）· 第 3 次交付（C8 返工）· PM

> **单号** DS-DEV-713｜**索引** #713｜**评审回合** PM-1637（2026-12-26）
> **交付件** `虚拟团队/流转/交付-DS-DEV-713-自流转机制三处缺陷修复-开发.md`（17,833 B / MD5 `08a4e075bcd2811fc5d75cfaec598e8d`）
> **patch** `虚拟团队/流转/patch-DS-DEV-713-自流转机制三处缺陷修复-开发.patch`（53,664 B / MD5 `941c132f54b2088160483284833b80d5`，**6 文件**）
> **回执** `虚拟团队/流转/_queue/outbox/DS-DEV-713.3/DONE_DS-DEV-713.md`（`stage: dev` / `status: done`，17:42:07 seal，18:44:04 accepted）
> **基线** `5cb23f1`
> **结论**：**PASS_WITH_CAVEAT**

---

## §一 三源核验

| 源 | 实测 |
|---|---|
| 索引 | #713 **执行中**（PM-1636 R11 FAIL 退回返工） |
| 台账 | PM-1636 R11 FAIL + 退回 → attempt 3 交付（17:42 seal）→ 本回合粗评 |
| 交付件 | 交付 17,833 B / `08a4e075…`；patch 53,664 B / `941c132f…`（6 文件，含 `test_r11_exempt_channel_083.py`）；DONE 251 B |

## §二 PM 抽样亲核（独立重跑）

| 项 | 命令 | 实测 | 判定 |
|---|---|---|---|
| 受理检查 | `sign_gate.validate_deliverable(text, role="DEV")` | `(True, [])` | ✓ |
| 证据矩阵 | `validate_evidence_matrix(路径)` | `(True, [])` | ✓ |
| patch 落 HEAD | `git archive HEAD` ×2 → `git apply --check` | **rc=0**（6 文件：`orchestrator.py`、`test_r11_exempt_channel_083.py`、`queue_monitor.py`、`queue_ticket.py`、`test_dev361_unit.py` + 新文件 `queue_sandbox_t713.py`） | ✓ |
| **C8 双树** | 干净树 HEAD vs HEAD+patch 各跑 `pytest orchestrator/v1 -q` | **HEAD 617 passed / 0 failed；HEAD+patch 617 passed / 0 failed**（PM 亲跑，80s/80s） | ✓ **C8 阻断项已消** |
| 单测 | `pytest scripts/test_dev361_unit.py -q` | 33 passed（attempt 2 实测，未改该域断言） | ✓ |
| 证据件 | `ls _evidence/DS-DEV-713/` | T1–T14 全 PASS（T14-c8-rework 记录本次 C8 修复） | ✓ |
| 交付范围 | patch 文件域 | 未含 `sign_gate.py`/`test_sign_gate.py`（PM-1633 自做，不属本单） | ✓ |

## §三 CAVEAT

| 编号 | 内容 | 处置 |
|---|---|---|
| C-1 | 工作区 `scripts/queue_monitor.py` 在 18:43 被加入 **D-5 修复**（`release_sealed_claimant`，22 行），**不在 attempt 3 patch 内**；`_evidence/DS-DEV-713/T15.md` 仍是「骨架（待真跑填充）」 | **不在本单范围**：D-5 是 attempt 3 seal 后暴露的新缺陷（17:44:01 已盖章票被 `return_dead_claimant` 重投 → 重复唤醒）。另立 **DS-DEV-714** 收口（含 T15 真跑证据 + 独立 patch）。**提交时必须分离**：713 的提交不得带入 D-5 的 `queue_monitor.py` 改动。 |
| C-2 | T14 提到全量失败集含 14 行旧脚本环境红（`scripts/dsde214` / `dsde218`），干净 HEAD 同失败 | 非本单引入，不阻断；`^FAILED` diff 为空。 |
| C-3 | 卡片 `hold=await_sign`（PM 尚未签 accept） | 本回合粗评后按流程签 accept → 派 R11。 |

## §四 后续动作

1. 放行新 R11（**DS-QA-350 / #715**，勿复用 DS-QA-349——其 FAIL 结论留档）。
2. R11 通过后结案 #713/#714；同批点名 add：713 patch 6 文件 + PM-1633 的 `sign_gate.py`/`test_sign_gate.py` + 文档/台账/索引/卡片。
3. D-5 由 **DS-DEV-714（#716）** 单独交付，不并入本单。

*PM · 2026-12-26 · PM-1637 · 粗评 PASS_WITH_CAVEAT*