# 粗评：DS-DEV-734 token 降本（一）上下文瘦身机制与试点工具 · PM

> #755｜DS-DEV-734｜2026-12-30｜PM 自查（受理+粗评，R11 另派）。被评件 `虚拟团队/流转/_queue/outbox/DS-DEV-734.2/`（交付 6,672 B/`cfe3d9e6…`、patch 43,485 B/`93f9b017…`、DONE `a3f735f0…`，G-4 3/3 PASS 机出）。attempt 1 被骨架 `off_state:inbox` 作废（审计留 `_state/void/`），本评 attempt 2 唯一有效稿。

```
【粗评审】
—— A. 流程/交付面（PM 必填） ——
是否交付齐全：是（交付+patch+DONE+证据 5 件+accepted_manifest，齐）
是否跑通（PM 亲自验）：通过（PM 在 `.worktrees/DS-DEV-734` 亲跑，见下方复跑记录）
红线初筛：未见（零写库、零改 data/、零改 config/、零改 dispatch_template/queue_ticket/queue_monitor/adapters——patch 7 文件全部在派单 §二 边界内）
产品定义是否被改动：否
架构/口径是否被绕过：否（复用 interpreter_version_check / fingerprint_check，未重写算法，C5 达标）
证据复现：可复现（E1–E5 逐条亲跑一致）
受理补正项：无（交付件形式五检全过，无缺项需受理人补）

—— B. 产品面（PM 以产品视角必填，缺一不可） ——
功能完整性：通过（C1–C6 逐项：五检 fail-closed、model_tier 三档、token 采集与 --gate 0.30、tester.md ≤1/3 且红线字面全留、复用不重写、28 测试全绿）
产品定义一致性：符合（token 降本是用户 2026-12-30 点名的系统线目标；试点口径与记录表模板已备，等试点单填数）
易用性/可用性：达标（三脚本 --help 可独立跑通、退出码语义明确 0/1/2、缺 usage 打印「无 usage 记录」不按 0 参与计算）
产品价值体现：达标（直接服务「单会话 token 降 30–50%」目标：启动词瘦身为后续每会话节省、form_precheck 杜绝形式退回整单重跑）
业界最佳实现对照：【适配】fail-closed 机检 + 指数门限比较（--gate）是机检常规形态；token 口径对齐 provider usage 字段（inputTokens/outputTokens/totalTokens）

—— 结论 ——
粗评结论：通过（可派 R11）
给下一轮指令：派 DS-QA-369 R11 独立复核（兼 token 降本试点单：改后 tester.md 启动词，改前基线取同角色同阶段历史 usage）
```

## PM 亲跑复现记录（主仓视角）

| 步 | 命令（`.worktrees/DS-DEV-734` 内） | 结果 |
|---|---|---|
| 1 | `.venv/bin/python scripts/form_precheck.py --delivery <734.2 交付> --patch <734.2 patch>` | 5/5 PASS，rc=0 |
| 2 | `context_budget_check.py --dispatch 派单-DS-DEV-734-…` | PASS model_tier=strong + 执行所需上下文节，rc=0 |
| 3 | `context_budget_check.py --ratio 0.33 --baseline 7421 --file 虚拟团队/agents/tester.md` | PASS 2021B ≤ 2448B；反跑主仓原 7421B 判 FAIL（口径自证） |
| 4 | `token_usage_report.py --oneshot-dir orchestrator/v1/state/oneshot` | 解析 DS-QA-341 13,933,374 in / DS-QA-343 2,956,007 in 等实值 |
| 5 | `-m pytest test_form_precheck.py test_context_budget_check.py test_token_usage_report.py -q` | **28 passed** |
| 6 | patch 7 文件逐一对派单 §二 边界 | 全在边界内（3 脚本新增 + 3 测试新增 + tester.md 修改），无越界 |

## 受理判定

受理通过（G-4 3/3、形式五检 5/5、边界零越界）。粗评通过，派 R11：`DS-QA-369`（测试质量，报告精确标题 `## Evidence Matrix`；复核判据 = 独立复跑 E1–E5 + C1–C7 对照 + patch 边界 + tester.md 红线字面）。

*PM · 2026-12-30 · 粗评-DS-DEV-734 · #755*
