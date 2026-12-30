```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["虚拟团队/流转/_queue/outbox/DS-DEV-735.2", ".worktrees/DS-DEV-735", "/tmp/qa_735*"]
  parallel_ok: true
```

# 派单：DS-QA-373 · R11 独立复核 DS-DEV-735（#759）骨架三缺陷治本 · 测试质量

> **单号** DS-QA-373｜**索引** #764｜**派单回合** PM-1771（2026-12-30）
> **承接角色**：测试质量（R11 独立复核，只读）｜**优先级** P1｜**model_tier**：`strong`
> **被复核单**：DS-DEV-735（#759）· attempt 2 交付（outbox `DS-DEV-735.2`，已 seal；PM 粗评通过 PM-1771）

## §零 前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 被复核单状态 | 索引 #759 | 已派发 → 待复核（PM-1771，粗评通过） | PM 2026-12-30 |
| 交付件 | `_queue/outbox/DS-DEV-735.2/` | 交付件 9,416B、patch 31,036B（6 文件）、DONE 255B、evidence/ 齐 | PM 2026-12-30 |
| 施工 worktree | `.worktrees/DS-DEV-735` | detached `1d812ba0`（派单基线）；6 件实算指纹与交付表一致 6/6 | PM 2026-12-30 |
| patch 可应用 | `git archive 1d812ba0` 临时树 `git apply --check` | APPLY_OK | PM 2026-12-30 |
| 新单测 | worktree `pytest test_receipt_recovery.py test_conclusion_line.py test_r11_exempt_source.py -q` | 13 passed, 14 subtests passed | PM 2026-12-30 |
| 全量回归 | worktree `pytest orchestrator/v1/tests -q` | 761 passed, 2 skipped, 111 subtests passed（103s） | PM 2026-12-30 |
| 主仓现状 | 主仓有 733.2 在途改动（`scripts/queue_*.py`），735 patch 未应用 | 复核以 worktree + outbox 为准 | PM 2026-12-30 |

## §一 取件指纹

| 文件 | size(B) | MD5 |
|---|---|---|
| `.worktrees/DS-DEV-735/orchestrator/v1/v1bridge.py` | 20623 | `9e1096b1934030ae9c1f7994aa6426dc` |
| `.worktrees/DS-DEV-735/orchestrator/v1/sign_gate.py` | 16729 | `31e9f3cb80ec6f5cf96fa61823f807ba` |
| `.worktrees/DS-DEV-735/orchestrator/v1/orchestrator.py` | 76139 | `d3f98074400453eb8f4f6770008cd9f5` |
| `.worktrees/DS-DEV-735/orchestrator/v1/tests/test_receipt_recovery.py` | 8075 | `26c16e64ed34d302fca2001d02035273` |
| `.worktrees/DS-DEV-735/orchestrator/v1/tests/test_conclusion_line.py` | 2567 | `01569e486da3bdd66d1d00b68fb169e0` |
| `.worktrees/DS-DEV-735/orchestrator/v1/tests/test_r11_exempt_source.py` | 6688 | `057c7f3af7ee3892343bb779ab8a13a4` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-735.2/交付-DS-DEV-735-骨架三缺陷治本-开发.md` | 9416 | `37418b867ade526a9bf92f83d1aefc65` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-735.2/patch-DS-DEV-735-骨架三缺陷治本.patch` | 31036 | `84783e741adb90ccde7e07185a316859` |
| `虚拟团队/流转/粗评-DS-DEV-735-骨架三缺陷治本-PM.md` | 2668 | `859e23c9cc0d5756433c9871583bb3e8` |

## §二 复核判据（C1–C6 + R1–R5，独立复算）

1. **C1 回执恢复**：`advance` 重新扫 `state/rejected_<tid>.json`，交付件已就位且 front-matter `task_id/role/stage` 一致 → 逐字节恢复到 `sessions/<role>/DONE_<tid>.md`、仍过 C-6、打印 `♻ 回执恢复（原拒收 at=…，交付件已就位）` + history；不改写内容。
2. **C2 结论行**：允许引用块/列表前缀（`>`/`-`/`*`/`+` 及组合）与行首空白，行首锚定；输出行号与原文；正例 5 类 + 反例「本节结论如下」不识别。
3. **C3 免复核来源**：只认本单派单显式声明（`r11: exempt` / `R11 豁免：是`），不扫索引/台账/历史自由文本；无声明 → R11 适用（fail-closed）；732 场景复现。
4. **C4 多交付件**：打印全部候选并按 mtime 最新取件（或显式列出被忽略候选）；不删不合并。
5. **C5 零回归**：`orchestrator/v1/tests/` 全量绿（含 `test_dev356_auto_flow.py`/`test_dev360_fixes.py`/`test_dev357_fixes.py`/`test_accept_routing_079.py` 与新增三组）。
6. **C6 形式**：Evidence Matrix 七列 + `解释器` 行 `3.14.10`；三必答齐全。
7. **R1–R5**：只改 `orchestrator/v1/` 三文件 + 三测试件（`scripts/queue_*.py` 零改动）；不碰 `data/`、票格式、判据阈值、流程顺序；提交只点名本单文件。

## §三 纪律

- R11 只读；报告标题须精确 `## Evidence Matrix`，含 `解释器` 行 `3.14.10`；三必答齐全；结论 `PASS` / `PASS_WITH_CAVEAT` / `FAIL`。
- 不采信开发/PM 自述，全部命令独立实跑落盘留证；在 `.worktrees/DS-DEV-735` 或 `/tmp/qa_735*` 沙箱复算，结案同批清理；禁写库、禁改 `data/`、禁改主仓、禁代签。
- 五步流程：受理检查 → PM 粗评 → R11 独立复核 → 结案评审 → 结案/闭环 → git 逐文件点名提交。
