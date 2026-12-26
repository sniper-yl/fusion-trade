# 结案评审：DS-DEV-361（#706）+ DS-QA-347（#711）· 自流转 v2 实施（常驻轮询唤醒）· PM

> **单**：DS-DEV-361（#706）｜**R11**：DS-QA-347（#711）
> **R11 报告**：`复核报告-DS-QA-347-独立复核-DS-DEV-361-M3-自流转v2实施-测试质量.md`（12,991 B / MD5 `0dea79c21ba62bba786862290633c6d9` / mtime 2026-12-26 12:36，结论 **PASS_WITH_CAVEAT**，C1–C11 全过）
> **R11 回执**：`_queue/outbox/DS-QA-347.1/DONE_DS-QA-347.md`（`stage: check` / `status: done`，12:37:15 盖章，12:38:02 accepted）
> **结论**：**PASS_WITH_CAVEAT 接受 → 结案**

---

## §一 三源核验

| 源 | 实测 |
|---|---|
| 索引 | #706 **待复核**（PM-1620 粗评 PASS_WITH_CAVEAT）｜#711 **已派发**（PM-1621 R11） |
| 台账 | DEV 交付（10:50）→ PM-1620 粗评 PASS_WITH_CAVEAT → PM-1621 派 R11 → QA-347 复核 REPORT（12:36）→ PM-1622 消 C-2 → 本回合结案 |
| 交付件 | 交付 11,162 B / `c8d59506c6e3f215067740f308fe042f`；patch 34,270 B / `44c3854aa811e1e0d522d433a5f5b13a`（7 文件 +439 −27）；DONE 251 B / `e2a4d8e5…` |

## §二 抽样亲核（PM 独立重跑，不采信 R11/开发自述）

| 项 | 命令 | 实测 | 判定 |
|---|---|---|---|
| patch 可应用 | `git archive HEAD \| tar -x -C /tmp/qa347_arch2` + `git apply --check` | **rc=0**；`git apply` **rc=0** | ✓ |
| 定向回归 | 应用后跑 5 个测试文件（含 `test_dev361_unit.py` 的 W7 端到端） | **131 passed in 21.80s** | ✓ |
| 全量回归 | `pytest -q`（`orchestrator/v1`，主仓） | **617 passed / 91 subtests / 0 failed**（R11 在干净 worktree 独立跑 526 / 89，均 0 failed，无新增失败） | ✓ |
| X6 占位符 | `grep -n '<你的角色>' scripts/queue_monitor.py` | **0 命中**；`msg_poll("qa")` 含 `claim --role qa` | ✓ |
| 端到端真跑 | 12:34 与 10:15 两次真单 | `poll_sent channel=zcode_oneshot` → `claim` 两次均成功（dev/qa 各一次） | ✓ |
| R11 数字复核 | R11 报告 C1–C11 逐条 | 与 PM 亲核一致（C2/C8 数字相符） | ✓ |

## §三 R11 CAVEAT 处置

| 编号 | 内容 | 处置 |
|---|---|---|
| R11 C-1 | 同角色多票在 30min 冷却窗口内只投一次，第 2 张票最长滞留约 30min（吞吐最坏 1 张/30min/角色） | **接受，不阻断结案**。属唤醒吞吐优化项，非坏件（票可 claim、attempt 不虚增、lease 过期体系兜底）。**转技术债登记**（本文件 §五 记入待立单清单，不在本单修）。 |
| 粗评 C-1 | 交付 §十.1 称 W7 端到端在 `orchestrator/v1/tests/`，实测在 `scripts/test_dev361_unit.py:415` | 文档笔误，交付功能与证据均有效，**不返工**。 |
| 粗评 C-2 | seal 在脏工作区跑 `git apply --check` 恒假阴性 | **已修（PM-1622）**：改为 `git archive HEAD` 归档校验；361 真 patch `(True, rc=0)`、坏 patch 负对照 `(False, rc=1)`、45 条相关单测全绿。 |
| 粗评 C-3 | 交付 E6「526 passed」系其自建副本数字，主仓为 617 | 两者均 0 failed，差异为测试集快照不同，**不构成回归**。 |
| R11 F-1/F-2 | 交付证据目录内有两份更旧的可疑日志（674 B / 1049 B），结果与复现一致，未发现伪造 | 仅记录，不处置。 |

## §四 结案动作

1. **patch 入主仓**：`git apply patch-DS-DEV-361-M3-自流转v2实施-开发.patch` → 7 文件
   （`orchestrator/v1/config/agents.yaml`、`orchestrator/v1/tests/test_adapters.py`、`test_dev357_fixes.py`、`test_done_stage_352.py`、`test_zcode_adapters.py`、`scripts/queue_monitor.py`、`scripts/test_dev361_unit.py`）。
   > 注：`scripts/queue_monitor.py` / `agents.yaml` / `test_dev361_unit.py` 当前工作区已含等价改动（PM-1619 热修复，经 PM 比对逐字节相同），应用后应为 0 新增差异。
2. **C-2 修复随批入库**：`scripts/queue_ticket.py`（PM-1622，clean HEAD 归档校验）。
3. **卡片**：DS-DEV-361 `pm-review` → `done`；DS-QA-347 `check` → `done`（同步索引）。
4. **索引**：#706 `待复核` → `结案`；#711 `已派发` → `结案`。
5. **台账**：追加本回合 PM-1624（结案评审）+ 变更流水两行。
6. **后续**：#710（DS-DEV-363）仍在 dev 执行中，不受本单结案影响；R11 C-1 进技术债待立单清单。

*PM · 2026-12-26 · PM-1624 · 结案评审 PASS_WITH_CAVEAT 接受*