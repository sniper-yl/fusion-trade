---
task_id: DS-DEV-352
stage: dev
role: dev
created_at: 2026-12-22T03:10:00Z
done_at: 2026-12-22T03:42:00Z
---

# DONE · DS-DEV-352 · DONE 阶段盲判据根治 + `zcode_oneshot` 推 dev/de/pm

> **单号**：DS-DEV-352　**索引**：#680　**台账回合**：DEV-101
> **承接角色**：开发（本会话）　**R11**：预取 DS-QA-333（dev 不代判）
> **基线**：HEAD `b929502`（独立 worktree `/tmp/dsdev352_wt`）

## 一、改了什么（只动派单允许面）

- **新增 `orchestrator/v1/done_receipt.py`（201 行）——唯一判据实现**：
  - `done_landed(task_id, stage, role=None, root=None, observations=None) -> bool`：`(单号, 阶段)` 复合键；
  - `stage_events(...)`（done/hits/unattributed 可观测结果）、`other_stage_hits(...)`（别阶段回执只告警）；
  - 判据优先级：frontmatter `stage:` → 存量时戳归档件（`_YYYYMMDDhhmmss` → `test`）→ 否则 `unattributed` 判**未完成**（fail-safe）；
  - `stage is None` → 判未完成；不按文件名含单号/任务号前缀/目录名猜阶段。
- **`orchestrator/v1/wakeup.py`**：`_done_landed(task_id, role, stage=None)` 委托 `done_receipt.done_landed`；调用点 3 处（`clear_on_progress` 传 `stg`；**投递前** 新增 composite 判定 `channel="(stage-composite)"`、`continue` 不重投；投递后 `completed` 分支改用 `stage_events`，新增 `done_stage/done_hits`）。
- **`orchestrator/v1/adapters/zcode_oneshot.py`**：`_done_exists(task_id, role, stage=None)` 委托同一实现；`_deliver` 开头 `stage_events` + `other_stage_hits` 告警串入 detail（`_note_obs`）。
- **`orchestrator/v1/config/agents.yaml`**：`zcode_oneshot` 前置到 **pm / dev / de** 链首；qa 保持；ar/guardian/supervisor 未动；兜底顺序不变（8 行 diff）。
- **测试**：新增 `orchestrator/v1/tests/test_done_stage_352.py`（14 例：A1–A5 + R1–R5 + 存量兼容）；既有 5 个测试文件夹具补 `stage:` / 期望链同步（详见交付件 §六 如实登记）。

## 二、验收（§三-A / §三-B / §三-C）

- **A1** 两处调用方共用 `done_receipt.done_landed`（`wakeup.py:396-405` / `zcode_oneshot.py:87-96`），`test_a1_both_callers_agree` 逐一致。
- **A2** DS-DEV-351 场景复现：dev 回执在案 → test 首次投递**必须 spawn**（`*__test.json` 新状态文件），`skipped_duplicate` 空。
- **A3** 存量 149 个 DONE 文件扫描：无一份产生假「已完成」；37 份无 stage 且不可归属 → 判未完成 + 可观测告警；`unattributed` 串落 `warnings` / `DeliveryResult.detail`。
- **A4** 链终态：pm/dev/qa = `oneshot → zcode_app → orca_cli → fs_queue`；de = `oneshot → zcode_app → fs_queue`；ar/guardian/supervisor 原样；`test_a4_agents_yaml_chain_heads` 断言通过。
- **A5** 沙箱 e2e（同单 `DS-DEV-352-A5`）：dev → test → pm-review 三段独立 spawn（各一份 `state/oneshot/<tid>__<stage>.json`）+ 独立 DONE，`wakeup.jsonl` 三段均有 `delivered`（role=dev/qa/pm，stage=dev/test/pm-review），`skipped_duplicate=[]`。
- **A6** M6 24h 观测方案（判据命令 + 采集字段 `event/task_id/stage/role/channel/turn_state/done_file/done_stage/done_hits/warnings` + PASS/回滚判读口径）+ A5 证据 → 见交付件 §二-A6；真实 24h 判定留 PM 结案后观察期。
- **R1–R5** 全过：R1 无 `skipped_duplicate`；R2 legacy 判未完成并重投 + 观测；R3 存活进程不重 spawn（状态快照 before==after）；R4 墙钟 killpg + 重 spawn 计 n；R5 本阶段回执在案 → completed 不重投（`sessions/<role>/` 同判）。
- **§三-C** 全量 `pytest orchestrator/v1/tests/`（`env -i` 亲跑）：**409 passed, 6 failed, 84 subtests**；基线 `a4bb169` **395 passed, 6 failed, 84 subtests**，6 项失败为同一组 `test_m6_346.py::LiveWriteExclusion`（实盘 cron 活写 `state/zcode_app/*`，基线同有，非本单回归）。点名的四文件 **54 passed**。
- **patch 双向**：`git apply --check --cached` rc=0（基线）/ `-R --check` rc=0（改动后）。

## 三、如实登记（详见交付件 §六）

1. 既有测试夹具补 `stage:`（5 文件）——复合键判据下「裸 DONE 无 stage」属无阶段证据 → fail-safe 判未完成（**预期行为变化**，非回归）；`test_zcode_adapters.py` / `test_adapters.py` 两处链首期望表同步。
2. `clear_on_progress` 调用点 `stg` 缺省 → 判未完成（fail-safe，episode 不解除）。
3. `unattributed` 观测串格式已在 `done_receipt.py` 写明；37/149 存量文件属此类。
4. 未在 `state/receipts/` 做任何伪造落盘；沙箱全部 `safeio.V1_ROOT` monkeypatch 或 `/tmp`。

## 四、交付物

- `虚拟团队/流转/交付-DS-DEV-352-DONE阶段盲根治与oneshot推广-开发.md`（328 行，MD5 `5e6285371d0293adf98fa3bc2a202b21`）
- `虚拟团队/流转/patch-DS-DEV-352-DONE阶段盲根治与oneshot推广-开发.patch`（1022 行，MD5 `bfaed4f26e6d1605197082fd654be590`）
- 本件 `orchestrator/v1/state/receipts/DONE_DS-DEV-352.md`（`stage: dev`）

**承诺**：未 `git add` / `git commit`；未改索引状态/行号；未判 gate；未代签 R11（DS-QA-333 待派）；未修 D2/D3/D4；未推 ar/guardian/supervisor；未动 `data/` 与分钟线库。

*开发（本会话） · 2026-12-22 · DEV-101 · DS-DEV-352 交付 · 转 PM 受理 + DS-QA-333 独立复核（R11）*
