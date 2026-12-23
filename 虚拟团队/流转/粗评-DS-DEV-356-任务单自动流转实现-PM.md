# 粗评 · DS-DEV-356 · 任务单自动流转实现（F2/F3/F4/F7/F8 + L0–L4/熔断/告警/幂等）

> **单号**：DS-DEV-356｜**索引**：#694｜**评审人**：项目经理（兼产品）｜**落盘回合**：PM-1560
> **复核状态**：本件是 PM 自验粗评，**不是独立复核**；R11 已预取 **DS-QA-339（#695）**，本件不判 gate。
> **口径**：依 `纲领/05-公共条款.md` §四 真实性硬规则——每条结论绑 PM 自己跑出的命令/抽样，不采信交付自述。

## A. 流程/交付面（PM 必填）

| 项 | 结论 | PM 实际证据 |
|---|---|---|
| 交付是否齐全 | **是** | 交付件 27,196B md5 `ecc68a94…`；patch 125,494B md5 `8c788d66…`；回执 3,061B（mtime 12:46，front-matter `task_id/stage: dev/role: dev` 齐；已随 advance 归档 `state/receipts/DONE_DS-DEV-356.md`）；台账 DEV-106 交付回合在案 |
| 是否跑通（PM 亲自验） | 通过（内容侧） | ① patch 基线 `766a25d` 独立 worktree apply rc=0（上回合已验）；② **隔离副本**（`/tmp/wt356v1` = 工作区 `orchestrator/v1` 全量拷贝，`V1_ROOT` 文件相对派生→天然隔离）逐模块跑：`tests.test_dev356_auto_flow` OK、`test_claims_356` 14/14 OK、`test_levels_356` OK、`test_structure_gate_356` OK；`test_state_map` 3 ERROR 系 /tmp 副本无仓库根（读 `/虚拟团队/…` 文件缺失）的既存测试依赖，非本单范围，其余 12 例通过 |
| 红线初筛 | 未见触碰 | diff 域 = 6 源码 + 6 测试 + 1 yaml；零写库、零 `data/`；未动 `SL-*` 件；R3 不适用 |
| 架构/口径是否被绕过 | 否 | F8 已按用户拍板入文 `纲领/01 §二`（v2026-12-23.1 指纹登记）；levels 阈值与裁定 §十二 一致（L3=2700s / L4=7200s / 单卡 ≥6 次）；structure_gate 只判结构 |

## B. 六项实现亲核（E1–E9）

| 项 | 结论 | 证据 |
|---|---|---|
| E1 dev 链恢复 | ✓ | `agents.yaml` `roles.dev = [zcode_oneshot, zcode_app, fs_queue]` |
| E2 pointer_path | ✓ | `ensure_pending` 两段判据，PENDING front-matter 带 `pointer_path` → 派单文件 |
| E3 claims 认领 | ✓ | `claims.py` O_EXCL / TTL 7200s / 心跳续期 / 三态；`test_claims_356` 14/14 |
| E4 结构门 | ✓ | `structure_gate.py` 只判结构不判 PASS/FAIL；判据未配置即 dormant（warn 不退回） |
| E5 F8 单层判定 | ✓（隔离缺陷见 C-2） | `state_map` `pm-review`/`test-review`→`None`；advance 冲突取卡片；`纲领/01 §二` 已入文 |
| E6–E8 分级/熔断/幂等 | ✓ | `levels.py` L0–L4 + 三类熔断 + `escalations.jsonl` nonce 幂等；`test_levels_356` |
| E9 零越权/全量回归 | 部分采信 | 零越权 diff 域亲核一致；「528 全绿」为 dev 自述——PM 隔离复跑见 A 行，**不能**在主仓带真实卡的树上复跑（C-2） |

## C. 缺陷与 CAVEAT（必转 R11 必核项）

### C-1 卡片丢失事故（已完整恢复，如实登记）
- **事实**：`tasks/check/DS-DEV-356.json`（untracked）于 **10:45:54**（cron 最后目击：⏸ 本单 + HOLD 5 张）至 **10:50:01**（下一 tick 已无本单、无任何报错行）之间被删除。
- **窗口内活跃方**：① wakeup cron 10:15:46 经 `zcode_oneshot` spawn「分身」开发会话 pid 4155260（交付件 §七 已如实登记；oneshot 日志 11:00:27 `Turn was cancelled` = dev 处置杀进程）；② GUI 开发会话同区实现中；③ PM-1559 回合（仅 AR-076 域动作，无本单触碰）。
- **判定**：无法从现存日志/交付件定影到具体删除命令（rollout 已裁剪、oneshot 无 artifacts）。**流程根因 = F2 dev 链恢复与实现施工期重叠，产生双执行会话**——与裁定 1②「恢复自动通道」在 claims（F4）落地前的窗口冲突。登记流程缺陷，**不判交付 FAIL**。
- **恢复实录**：`create`（inbox）→ 索引 694 已派发→执行中 → advance 对齐 `inbox→dev` → 首轮 `receipt_rejected`（重建卡无 `pending_at` 登记，v1bridge `pending_epoch is None` 拒收）→ 回执从 `tasks/rejected/` 移回（mtime 12:46 保持）+ 补 `pending_at["dev"]=02:15:46Z`（早于回执 mtime 04:46Z）→ advance 通过 `dev→pm-review`、回执归档 `state/receipts/`。恢复期产生的 `state/rejected_DS-DEV-356.json` 已删（非交付缺陷，如实登记于此）。

### C-2 测试隔离缺陷（PM 实证，必转 R11 修）
- `tests/test_dev356_auto_flow.py` E5：`TID = "DS-DEV-356"`（**真实单号**）+ Sandbox 只 `mock.patch safeio.V1_ROOT`，而 `orchestrator.TASKS` 在 **import 期**绑定 `V1_ROOT/"tasks"` → 在含真实卡的树里跑 E5，`cmd_advance(only=TID)` 会处理**真实卡片**（沙箱逃逸）。
- **PM 实测 A/B**：隔离副本**带真实卡** → `test_advance_conflict_takes_card_stage` / `test_advance_does_not_hold_on_internal_state` **2 FAIL**（`AssertionError: 3 == 3`，rc=3 hold）；**删掉副本卡片** → **0 FAIL**。dev 的 528 全绿是在无真实卡的干净 worktree 跑出来的，覆盖不到此路径。
- **要求**：QA-339 必核并给修法（合成 TID 或 mock `orchestrator.TASKS`）；**修复前禁在主仓工作区跑全套**。

### C-3 回执 stage 口径（登记，收尾定死）
- 本单回执 `stage: dev` 语义正确（355 同型：卡在执行中→dev 时回执 stage=dev）；但索引 694 派单后未翻「执行中」，卡滞留 check 至事故前。
- 与 AR-076 `rejected`（stage: done vs 期望 check）同型缺口 → 收尾时将「回执 stage = 卡片**当前** stage」写死进 PENDING 模板（`orchestrator.py:275-281` 现未写 stage 值指令）→ 转 DS-DEV-356 后续设计输入。

## D. 结论

内容侧 **PASS**，转 R11 独立复核 **DS-QA-339（#695）**。必核：E1–E9 全项、C-2 隔离缺陷修法与 A/B 复现、claims 并发语义（分身与本单争用同卡）、levels 阈值对裁定 §十二、structure_gate dormant 语义、F8 与 `纲领/01 §二` 一致性、零写库/零越权。

*PM · 2026-12-23 · PM-1560 · 粗评 DS-DEV-356 PASS（内容侧）· C-1 卡损事故已恢复如实登记 · C-2 测试隔离缺陷 A/B 实证 · C-3 回执口径待收尾*