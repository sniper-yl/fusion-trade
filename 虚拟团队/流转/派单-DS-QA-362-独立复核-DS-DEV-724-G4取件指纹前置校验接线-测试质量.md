# 派单 · DS-QA-362 · R11 独立复核 DS-DEV-724 G-4 取件指纹前置校验接线 · 测试质量

> **单号** DS-QA-362｜**索引** #739｜**派单回合** PM-1703（2026-12-29）
> **承接角色**：测试/质量（R11 独立复核，报告唯一产出者）｜**优先级** P1
> **被复核单**：DS-DEV-724（#738）｜**派单源**：`派单-DS-DEV-724-G4取件指纹前置校验接线-开发.md`
> **基线**：master `d003ea7` + PM-1703 施工（4 文件），复核以现工作区/提交件为准，禁止采信自述

## §一 复核对象（4 件）

| 件 | size(B) | MD5 |
|---|---|---|
| `scripts/fingerprint_check.py` | 8527 | `131acaad791f853f9c915889c9f32395` |
| `scripts/queue_ticket.py` | 61530 | `8c9bb04b192b869ceaba7370188fdcac` |
| `scripts/pre_dispatch_check.sh` | 5132 | `2e82cf2dc6236af7593d4eb06928674d` |
| `orchestrator/v1/tests/test_dev724_g4_issue_gate.py` | 6938 | `cc6e1cdc1832e008070b761a3641e1c3` |

## §二 必核项 C1–C9（逐条给实跑命令与输出摘要）

| # | 判据 | 复核方式（独立重跑，不引用交付自述） |
|---|---|---|
| C1 | 历史派单表行全对 | `python3 scripts/fingerprint_check.py verify-dispatch --tid DS-DEV-722` → exit 0 |
| C2 | 不符即拒 | 在 `/tmp` 自造派单：单独改 MD5 / 单独改 size / 删实物 三例，各 exit 1 且输出对症类别 |
| C3 | 无表行/无派单 SKIP | 自造无表行派单、以及 `--tid DS-DEV-999` 不存在的单 → exit 0 + `SKIP` |
| C4 | 发票拒发 | 沙箱 `--queue-root` + 错指纹派单 → `issue` rc=2、`inbox/` 无票、stderr 含 `G-4` |
| C5 | 一致放行 | 同上改正确指纹 → rc=0、票落盘、`_log/<date>.jsonl` 的 issue 行含 `fingerprint` |
| C6 | 豁免入口 | `--skip-fingerprint` → rc=0 且 stdout 含 `SKIP` |
| C7 | 预检接线 | `bash -n scripts/pre_dispatch_check.sh` rc=0；实跑 `echo n \| ./scripts/pre_dispatch_check.sh DS-DEV-722` 可见【G-4】段且全 ✓ |
| C8 | 回归 | `cd orchestrator/v1 && ../../.venv/bin/python -m pytest tests -q` → 0 failed（施工时 663 passed / 97 subtests） |
| C9 | 边界 | `git diff` 确认未改 `_check_patch`/`_check_matrix`/K-1 判域与 `data/` |

## §三 红线提示

- **R11 不得代写**：报告须由测试/质量会话独立产出，PM 已做的 11 例单测只作参考，不构成复核结论。
- 复核发现不符即判 FAIL 并点名行号，不做「建议性通过」。
- 报告落 `_queue/outbox/DS-QA-362.1/`（四件齐：交付/证据/复核报告/DONE），证据用实跑日志，禁只贴结论。

## §四 交付要求

- 报告命名：`复核报告-DS-QA-362-R11独立复核-DS-DEV-724-G4取件指纹前置校验接线-测试质量.md`
- 结论三态：PASS / PASS_WITH_CAVEAT（须逐条列非阻断理由）/ FAIL
