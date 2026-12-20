# 派单：DS-QA-323 · DS-DEV-345 状态单一来源阶段 1（沙箱修复+写回补齐）· R11 独立复核

> **单号**：DS-QA-323　**复核对象**：DS-DEV-345（索引 #672，状态「已派发」→ 本单派发后写回「待复核」）
> **派发角色**：PM（台账 PM-1477）　**承接角色**：测试/质量　**性质**：R11 独立复核（必派，粗评成立已签）
> **骨架卡**：DS-DEV-345 返工交付已落盘（DEV-094）；受理+粗评+派 R11 已按台账/索引/流水落账为权威。骨架卡停在 `check/hold=drift`（PENDING/DONE 在 dev 段而卡未进 dev 的写回缺口死锁 = DS-DEV-345 本单修复目标），不伪造卡片状态；R11 按本派单+台账+索引生效，QA 报告落 `虚拟团队/流转/` 即为交付。
> **独立性要求（R11）**：本报告须由**独立会话**产出，不采信开发/PM 自述；所有数字/结论均须复核方**独立重跑或构造探针**，附可复跑证据。

---

## §一 复核对象与基线

| 项 | 值 |
|---|---|
| 代码 | `orchestrator/v1/writeback.py`（`writeback_state` 泛化）、`orchestrator/v1/orchestrator.py`（`pending` 子命令）、`scripts/render_state_views.py`（新增） |
| 测试 | `test_writeback.py::WritebackState`（8 例，含 E16 沙箱断言）、`test_pending.py`（7 例）、`test_render_state_views.py`（6 例，import 顺序已修） |
| patch | `虚拟团队/流转/patch-DS-DEV-345-状态单一来源阶段1-返工.patch`（md5 `a941efa0…`） |
| 交付件 | `虚拟团队/流转/交付-DS-DEV-345-状态单一来源阶段1-返工-开发.md`（7151B，md5 `ee7b336e…`） |
| 基线 | `9c513b2`（交付时 HEAD）；返工依据 PM-1474/1475 |
| 权威事件日志 | `orchestrator/v1/state/history.jsonl`（**只读复核**，writeback_state 事件须恒为 0） |

## §二 复核判据（逐项独立重跑，给 Evidence Matrix）

1. **标准 pytest 全量**：`PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests -q` → 收集零 error、全量 passed（PM 实测 **361 passed / 14 subtests**）、0 失败。
2. **红线·测试不污染权威日志（最高优先级）**：跑全量测试**前后**真实 `history.jsonl` 的 `writeback_state[` 行数恒为 **0**、md5 不变（cron 运行时事件除外）；E16 断言单测（`test_e16_state_log_written_to_sandbox_only`）确实断言沙箱隔离。dev 清污 144 条假事件后现存 0 条。
3. **pytest 收集修复**：`test_render_state_views.py` 的 `sys.path.insert(0, scripts)` 在 `import render_state_views` **之前**（标准 pytest 命令下收集零 error）。
4. **render 影子对拍真实数据**：`PYTHONPATH=orchestrator/v1:scripts .venv/bin/python scripts/render_state_views.py --check` 对真实 history + 真实索引跑，输出真实 drift 清单（PM 实测 **56 行差异**），不复现「无漂移」假象；不写任何文件。
5. **patch==工作区**：`git apply --reverse --check` rc=0；patch MD5 登记=实件。
6. **能力补齐边界**：`writeback_state` 未接进 `sign`/`advance`/`create` 等生产触发路径（grep 证实）；`writeback_close` 生产调用点未改；**未解锁真实 #672 状态列**（§四 4.1 裁定=能力补齐，阶段 2 另单解锁）；未切读路径、未改纲领/三读/策略线表/DS-DEV-344 现场。
7. **红线核**：R1–R12 + R11.1（04-红线唯一源）；无 `git add .`/`-A`、无生产库复制、无分钟库全表扫。

## §三 产出与落点

- 复核报告：`虚拟团队/流转/复核报告-DS-QA-323-独立复核-DS-DEV-345-测试质量.md`（独立性声明 + Evidence Matrix + 结论 PASS/FAIL/PASS_WITH_CAVEAT）。
- 台账回合：顺延 QA 取号（查台账尾部实际水位）。
- 骨架回执：`sessions/test/DONE_DS-DEV-345.md`（mtime 晚于 test 段 PENDING 登记）。
- FAIL → 回边表「QA打回-回到执行中」；PASS → PM 结案评审。

## §四 执行约束

不修代码（缺陷写报告 FAIL/附注）；不改索引/流水/纲领；`state/history.jsonl` 只读；不碰 DS-DEV-344 现场；工作区=仓库根；禁 `git add .`/`-A`。

---

## §五 五要素提示词

```
📌 提示词（给 测试质量，DS-QA-323）：
① 身份：你是 FusionTrader 的 测试/质量
② 文件：虚拟团队/流转/派单-DS-QA-323-DS-DEV-345-状态单一来源阶段1-R11独立复核-测试质量.md
③ 性质：独立复核（R11）
④ 必读：AGENTS.md、纲领/00-术语表.md、纲领/01-状态与流程定义.md、纲领/04-红线与约束.md、纲领/05-公共条款.md §一/§四、纲领/06-协议格式.md §5、虚拟团队/agents/测试质量.md、索引 #672 行、台账 PM-1474/1475/1477 + DEV-094、交付件+patch+返工单-345
⑤ 交付：
   ⑤-1 工作区/分支/commit（基线）：PM 主仓工作区就地只读复核 · branch=master · 当前 HEAD（签批前重算）；345 待复核代码与 344 现场均只读
   ⑤-2 PM 主仓落点：虚拟团队/流转/复核报告-DS-QA-323-独立复核-DS-DEV-345-测试质量.md + 台账 QA 回合（顺延取号）
   ⑤-3 patch 路径 + MD5：不产 patch（纯复核）；须核 §二.5 patch==工作区 实测
   ⑤-4 「未导出到 PM 可读落点 = 未交付给 PM」
   ⑤-5 报告开头独立性声明；§二 判据 1–7 逐项独立重跑（禁采信 PM/dev 自述），Evidence Matrix 给命令+实测；结论 PASS/FAIL/PASS_WITH_CAVEAT
   ⑤-6 test 段 DONE 回执 sessions/test/DONE_DS-DEV-345.md，mtime 晚于 test 段 PENDING 登记
   ⑤-7 不改代码/索引/流水/纲领/data；history.jsonl 只读；禁 git add . / -A
注：执行范围以派单文件为限。FAIL 即停手报告，不代修。
```

---

**派单状态**：DS-QA-323 · 承接角色=测试质量 · 提示词已附 · 索引 #672 写回「待复核」（A 表 #6）· 骨架卡停 check/drift（本单修复目标，不伪造卡片状态）；R11 按派单+台账+索引生效。