# 派单 · DS-DEV-716 · 三处接缝/机检缺口修复（A/B/C）· 开发

> **单号** DS-DEV-716｜**索引** #720｜**派单回合** PM-1653（2026-12-27 14:05）
> **角色**：开发（DEV）｜**优先级** P1｜**线**：系统线 DS
> **基线** `178a4ef`（DS-DEV-715 结案批次入库）
> **依据**：PM-1650 C-1 受理后交付件漂移；PM-1652 C-3 总结的 3 处缺口。

---

## §一 缺口清单

1. **A 受理时冻结清单**：`check_delivery` 全部通过时，在 outbox 目录写 `.accepted_manifest.json`（含交付件+patch 的 size/MD5/mtime）。
2. **B monitor accepted 补接缝**：`scripts/queue_monitor.py` route_round 在 accepted（`all_ok`）后，若 `orchestrator/v1/sessions/<role>/DONE_<单号>.md` 缺失，调用 `queue_ticket._write_session_done(role, tid, stage)` 补写。
3. **C 矩阵单元格值机检**：`queue_ticket._check_matrix` 对 E1–E5 行的 mtime/size/MD5 校验：非占位符（括号占位/见下/见log/tbd/xx:xx）、size 为整数、MD5 为 32 位 hex。

## §二 判据 T16-1..T16-3

| # | 判据 | 要求 |
|---|---|---|
| T16-1 | 矩阵闸门不误杀合法交付件 | 正文提及「Evidence Matrix」不导致假 FAIL；旧报告（N/A 等）仍可过 |
| T16-2 | 矩阵单元格值校验 | 缺失/占位（`(见下)`/`T02:xx`/`(probe log)`）→ FAIL；size 非整数 → FAIL；MD5 非 32hex → FAIL；真值 → OK |
| T16-3 | accepted 冻结 manifest | 714 交付件+patch 的 size/MD5/mtime 写入 `.accepted_manifest.json`，后续粗评可比对漂移 |

## §三 交付

1. 修正后的 `scripts/queue_ticket.py`（`_check_matrix` 加值校验 + `_artifact_manifest`）；
2. 补 `orchestrator/v1/tests/test_dev715_matrix_gate.py`（矩阵值校验用例）；
3. `scripts/queue_monitor.py`（route_round accepted 补 DONE 接缝）；
4. 文档/台账/索引/卡片。

*PM · 2026-12-27 · PM-1653 · 派单 DS-DEV-716*