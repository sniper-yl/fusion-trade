```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["虚拟团队/流转/_queue/outbox/DS-DEV-733.2", "虚拟团队/流转/_evidence/PM-1777-733-R11", "虚拟团队/流转/粗评-DS-DEV-733-CodeBuddy唤醒三件套修复-attempt2-PM.md", ".worktrees/DS-DEV-733-R11"]
  parallel_ok: true
```

# 派单：DS-QA-376 · R11 独立复核 DS-DEV-733（#752）CodeBuddy 唤醒三件套修复 attempt 2 · 测试质量

> **单号** DS-QA-376｜**索引** #767｜**派单回合** PM-1777（2026-12-30）
> **承接角色**：测试质量（R11 独立复核，只读）｜**优先级** P1｜**model_tier**：`standard`
> **被复核单**：DS-DEV-733（#752）· attempt 2 交付（outbox `DS-DEV-733.2`，seal 14:22:47；PM 粗评通过 PM-1777，`粗评-DS-DEV-733-CodeBuddy唤醒三件套修复-attempt2-PM.md`）
> **前置**：733 尝试 1（.1）已被 PM-1747 整改（主仓 model 残留类退件回退）→ attempt 2 重交（14:22 seal），R11 适用
> **来源**：`顾问规格` CodeBuddy 唤醒三件套（心跳/退避/单飞/会话清理）+ 派单 §三 C1–C6 + R1–R5 + §十六 观察项（PM-1763）

## §零 前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 被复核单状态 | 索引 #752 + `sign --id DS-DEV-733 --who pm --step` 历史 | PM 粗评 PASS（PM-1777）→ 已 r11 派发 → test（等 QA 报告） | PM 2026-12-30 |
| 施工基线 | `git log -1 a3056591` | `a3056591`（SL-447）；主仓 HEAD 后续 26 提交未触碰三文件 | PM 2026-12-30 |
| 独立 worktree 状态 | `git -C .worktrees/DS-DEV-733-R11 status --short` | 已应用 patch（无未提交丢失）；patch 后 3 文件 md5 与 main 仓 in-flight 指纹逐一相符 | PM 2026-12-30 |
| 解释器 | `.venv/bin/python -c 'import sys;print(sys.version.split()[0])'` | `3.14.10` | PM 2026-12-30 |

## §一 复核范围与判据

对 `_queue/outbox/DS-DEV-733.2/`（交付件/patch/DONE/evidence 6 件）与 worktree `.worktrees/DS-DEV-733-R11`（patch 应用后）独立重跑：

1. **C1–C6 实质重跑**：`pytest orchestrator/v1/tests/test_codebuddy_wakeup_hardening.py`（预期 27 passed）+ `orchestrator/v1/tests/` 整体（对照干净基线 a3056591 同命令失败集）。
2. **§十六 观察项（重点）**：心跳超时会话**提前回收租约**——`_lease_active`/`probe_claimant` 联合判活是否在会话进程消失时（心跳超时、租约未满）能提前判死（非等满 LEASE_TTL）；用 733 派单 §十六 场景实跑。
3. **C5 机制级重放**：沙箱 qa 单飞/退避/归档（`C5-QA-1` 等）可独立复现（沙箱即可，非要求生产）。
4. **形式项**：Evidence Matrix 七列表头 + `解释器` 行 3.14.10；E0–E5 行 mtime/size/md5 与 outbox 实物逐一对；三必答齐全。
5. **基线差异处理**：施工基线 `a3056591` 落后现 master 26 提交，但后续提交未触碰三文件——R11 须以 `git show HEAD:scripts/queue_monitor.py` 等复核 HEAD 基线，**禁止**以 dirty worktree 指纹替代。

**结论口径**：R11 报告 `复核报告-DS-QA-376-R11独立复核-DS-DEV-733-测试质量.md`；PASS_WITH_CAVEAT 可结案、FAIL 打回 attempt 3。C5 沙箱/机制级不得以「非生产流量」单独作 FAIL（须实质重跑成立才行，违反则报告）。

## §二 取件指纹（G-4，R11 认领前 `verify-dispatch --tid DS-QA-376` 应 11/11）

| 路径 | size | md5 |
|---|---|---|
| `.worktrees/DS-DEV-733-R11/scripts/queue_monitor.py` | 80962 | `f111f9845bc375b04e02bd09ee5e0d26` |
| `.worktrees/DS-DEV-733-R11/scripts/queue_ticket.py` | 64347 | `4b59dc0760ea6846debd4ed115495669` |
| `.worktrees/DS-DEV-733-R11/orchestrator/v1/tests/test_codebuddy_wakeup_hardening.py` | 19700 | `dae3fbb52ff33f13448224a156ab23a7` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-733.2/交付-DS-DEV-733-CodeBuddy唤醒三件套修复-开发.md` | 9390 | `4b4bdedccd5772f0066c3d7ee1ce9b1d` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-733.2/patch-DS-DEV-733-CodeBuddy唤醒三件套修复.patch` | 53066 | `36faa938ac5a894bc645d0d6d2b3a390` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-733.2/DONE_DS-DEV-733.md` | 255 | `4d11b3f0cd4a0c2ec0a0554dbeb82945` |
| `虚拟团队/流转/粗评-DS-DEV-733-CodeBuddy唤醒三件套修复-attempt2-PM.md` | 4783 | `92957b3f029071a76b5a46527e928d36` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-733.2/evidence/E0_interpreter.txt` | 8 | `2222cf36cadc328f8669289d2cc6a3ea` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-733.2/evidence/E1_hardening_pytest.txt` | 99 | `3ca34737a4cc6b63c9aa34d8fe56b7d2` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-733.2/evidence/E2_dev361_baseline.txt` | 793 | `10cd8a51cdcb0d581a8eab583819f358` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-733.2/evidence/E3_patch_apply.txt` | 84 | `405f6b38eed8c01d023500f2b0741f3d` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-733.2/evidence/E4_c5_evidence.txt` | 351 | `c6d04f358847eb154e28f6436b9e9e0f` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-733.2/evidence/E5_full_regression.txt` | 209 | `3112494c553c61373853772fffaddbb6` |

> **§二 特别提示**：E2 头行含「clean HEAD a3056591 baseline … 6 failed, 27 passed」——T5/T7 属预存主动读数（host-mode 依赖），非 733 引入；E5 为打 patch 后全量（3 失败 = g4 环境性，与干净基线逐条相同）。R11 复核时以独立重跑为准，不以本文数字替代实跑。
