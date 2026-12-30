# PM 粗评 · DS-DEV-735 · 骨架三缺陷治本（回执滞留 / 结论行识别 / 免复核来源）

> **性质**：PM 粗评，**非独立复核**（R11 由 DS-QA-373 承接）。
> **粗评人**：PM｜**粗评时间**：2026-12-30｜**回合**：PM-1771
> **对象**：`_queue/outbox/DS-DEV-735.2/`（交付件 9,416B、patch 31,036B（6 文件）、`DONE_DS-DEV-735.md` 255B、evidence/）
> **派单依据**：`派单-DS-DEV-735-回执恢复与结论行识别及免复核来源三缺陷治本-开发.md`（#759）

## 一、粗评方法

只读核对 + 在独立 worktree `.worktrees/DS-DEV-735`（detached `1d812ba0`，派单基线）实跑，不碰主仓（主仓有 733.2 在途改动）。

## 二、核对项

| # | 项 | PM 核对结果 |
|---|---|---|
| 1 | 交付物齐全 | 交付件 + patch（6 文件）+ DONE + evidence 齐，封章在位 |
| 2 | patch 可干净应用 | `git archive 1d812ba0` 临时树 `git apply --check` → **APPLY_OK** |
| 3 | 六件实算指纹 | worktree 实测与交付 Evidence Matrix 6/6 一致：`v1bridge.py` 20623B `9e1096b1…`、`sign_gate.py` 16729B `31e9f3cb…`、`orchestrator.py` 76139B `d3f98074…`、`test_receipt_recovery.py` 8075B `26c16e64…`、`test_conclusion_line.py` 2567B `01569e48…`、`test_r11_exempt_source.py` 6688B `057c7f3a…` |
| 4 | 新单测实跑 | `PYTHONPATH=orchestrator/v1:. pytest test_receipt_recovery.py test_conclusion_line.py test_r11_exempt_source.py -q` → **13 passed, 14 subtests passed** |
| 5 | 全量回归实跑 | `pytest orchestrator/v1/tests -q` → **761 passed, 2 skipped, 111 subtests passed**（103s），与交付自述一致 |
| 6 | C1–C6 / R1–R5 | 交付判据对照表逐项有证据；D1 回执恢复仍过 C-6 判据、D2 结论行行首锚定+引用块识别、D3 免复核只认派单显式声明（`r11: exempt`/`R11 豁免：是`）、D5 多候选取 mtime 最新并打印全部候选 |
| 7 | 边界 | 只改 `orchestrator/v1/` 三文件 + 三测试件；不碰 `scripts/queue_*.py`（733.2 在途）、`data/`、票格式；施工只在 worktree |

## 三、备注（非实质）

- 交付件 §结论 行写「待 PM 粗评 / R11 DS-QA-372」——735 的 R11 是 **DS-QA-373**（DS-QA-372 已用于 737 的 R11），属笔误，不影响内容，R11 按本单派单 `派单-DS-QA-373-...` 为准。
- 交付件自述「6 文件」；patch 实际含 6 个 diff（3 源码 + 3 测试），一致。

## 四、结论

**粗评通过**，转 R11 独立复核（DS-QA-373，#764）。R11 重点核：D1 恢复路径不破坏 C-6 落盘闸门与字节不变；D2 正反例；D3 不扫自由文本；D5 多候选取 mtime 最新；全量回归绿。
