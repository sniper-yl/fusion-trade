---
task_id: DS-DEV-360
stage: dev
role: dev
status: done
created_at: 2026-12-24T17:05:00Z
done_at: 2026-12-24T17:05:00Z
---

# DONE · DS-DEV-360 · 自流转维护批次二（M2–M6 + C-12/C-13/C-14/C-15）· 开发

> **单号**：DS-DEV-360　**索引**：#704　**台账回合**：DEV-113
> **承接角色**：开发（系统线）　**派发角色**：PM（PM-1594 派发 / PM-1596 本单提交）
> **基线**：`e135dd5`（HEAD）。**白名单禁改**：`orchestrator/v1/wakeup.py`（#701 DS-DEV-359 M1，在办中）
> **R11**：另出 DS-QA-344（#705），本单不代判

## 交付物

| # | 文件 | 内容 |
|---|------|------|
| M2 | `scripts/data_copy_sweep.py`（新） | 4 权威路径：N=2/只删超期/未被引用/dry-run 默认/顶层主库绝不碰；4/4 selftest |
| M3 | `orchestrator/v1/v1bridge.py` | C-11 阶段映射选 B：`stage_carryover` 按「曾处阶段」收取（用 `sm.SKELETON_STATES` 替不存在的 `sm.STATE_ORDER`，修复 AttributeError） |
| M4 | K-1 禁改路径 | `seal` 已有实现，核验+补测，不重写 |
| M5 | `scripts/queue_ticket.py` | `cmd_expire` 租约校验：未到期拒绝（exit≠0、不动票）；到期/缺失/坏值→回盘（坏值留痕 lease_unknown）；`--force` 强回盘（留痕 force_expire） |
| M6 | `scripts/queue_monitor.py` | `expire_round` 的 `timed_out` 流水行独立落盘（dry-run 同落） |
| C-12 | `orchestrator/v1/orchestrator.py` | `validate_evidence_matrix` 表头同义集合（_EVIDENCE_COLUMN_SYNONYMS），仍要求 E1–E5 且缺语义列不过 |
| C-13 | `orchestrator/v1/orchestrator.py` + `scripts/close_release.py` | `_find_deliverable` 支持 `accept_prefixes(role)` 角色分流（QA 认 交付-/复核报告-；其余只认 交付-） |
| C-14 | `orchestrator/v1/orchestrator.py` | `validate_deliverable_head` 首行角色分流（QA 认 # 复核报告/# 交付；其余只认 # 交付；AR 另认 # 裁定） |
| C-15 | `scripts/queue_monitor.py` | `route_round` 缺 `repo_root` → skipped + exit 2（cron 可感知，不判 failed） |

**测试**：`orchestrator/v1/tests/test_dev360_fixes.py`（30 例，M2/M3/M4/M5/M6/C-12–C-15 全覆盖）全绿；全库 511 用例零回归。

**交付四件套**：① 交付件 `虚拟团队/流转/交付-DS-DEV-360-自流转维护批次二-开发.md`（四道机检全过：sign_gate / validate_deliverable_head / validate_evidence_matrix / structure_gate）；② patch `虚拟团队/流转/patch-DS-DEV-360-自流转维护批次二-开发.patch`（7 文件，基线 `e135dd5`，`git apply --check` rc=0，干净 worktree 解出物 MD5=工作区 7/7 MATCH）；③ 本回执（stage=dev，受 M3 允许「曾处阶段」收取）；④ 台账 DEV-113 回合（本单另起）。

## 三必答

### 数据口径声明
- 骨架代码维护单，不产生行情/因子/收益数据。
- 交付物：代码 diff + pytest 输出 + 沙箱运行时产物。
- 沙箱：`tempfile` 隔离，真实 `tasks/`/`虚拟团队/流转/`/`data/` 零写入（M2 仅在 /tmp 验，不对真实 data 跑 --apply）。

### 指标来源声明
- 测试：`orchestrator/v1` 下 `pytest`（pytest.ini `--basetemp=.pytest_tmp`）；命令/输出见 Evidence Matrix E2。
- 运行时行为：直调真实函数（`stage_carryover`/`cmd_expire`/`route_round`/`validate_evidence_matrix`/`validate_deliverable_head`），临时沙箱验证。
- 无外部数据源、无行情数据依赖。

### 未成交·未执行记录声明
- 未成交：本单无任何交易/委托/下单行为；无回测收益、无实盘准入含义。
- 未执行：未改 `wakeup.py`（#701 在办）；未动 `data/` 顶层主库；未改纲领正文；未判 gate；未写复核报告；未改索引/台账既有结论。

---

## 验收摘要

- M2：4/4 权威路径（N=2/只删超期/未被引用/dry-run/顶层主库不碰）selftest 全过，沙箱 5 副本场景符合派单。
- M3：`stage_carryover` ①卡 dev/回执 check → True（曾处）；②卡 dev/回执 test（从未处过）→ False（仍拒收）；③卡 dev/回执 dev → True。`sm.STATE_ORDER` AttributeError 根除（改用 `sm.SKELETON_STATES`）。
- M4：K-1 禁改路径只补测（30 例覆盖）。
- M5：未到期 ticket 拒绝 + exit≠0；到期回盘；`--force` 强回盘留痕；坏值留痕 lease_unknown。
- M6：`timed_out` 流水行独立落盘（dry-run 同落）；`route_round` 缺 `repo_root` → skipped + exit 2（C-15 实证）。
- C-12：同义表头可通过，缺任一语义列不过（30 例）。
- C-13：QA 认 交付-/复核报告-；DEV/PM/AR 只认 交付-（30 例）。
- C-14：QA 首行 # 复核报告/# 交付 均过；DE/PM 只认 # 交付；AR 认 # 裁定（30 例）。
- C-15：`route_round(repo_root=None)` → skipped + exit 2（30 例）。

**结论**：M2–M6 + C-12/C-13/C-14/C-15 全部实现并验证通过，四道机检全过，30/30 测试全绿，补丁 `git apply --check` rc=0 且解出物 MD5=工作区 7/7 MATCH。
