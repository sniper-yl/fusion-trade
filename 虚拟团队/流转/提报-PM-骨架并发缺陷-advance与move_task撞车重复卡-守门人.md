# 提报：骨架并发缺陷 · advance 与 move_task 撞车生成重复卡（HOLD 类型被覆盖同源）· 守门人转 PM

> 策略线守门人｜2026-12-30｜台账 SL-454｜用户指令「一个缺陷同步给 PM」。本文是跨线提报，不是派单、受理或授权改系统线代码。下列时间为北京时间；`_queue/` 相对 `虚拟团队/流转/`。

## 一、缺陷（一条根因，两种表现）

**根因**：`orchestrator/v1/orchestrator.py` 的 `advance` 与 `move_task` 之间没有互斥。`advance` 先用 `iter_tasks()`（`:91` 定义，`:435` 在循环前一次读全量）把卡片读进内存，随后按内存里的 `task["state"]` 原位写回（`:447` `save_task(task, task["state"], in_place=True)`）；若并行会话在此期间已用 `move_task` 把该卡迁到别的态目录，`advance` 会把**旧状态的卡写回原目录**，形成同一单号两张卡（重复卡）。此后 `iter_tasks()` 两张卡都读，残留卡按旧态继续触发闸门 HOLD，并可能被再次写回。

**同源表现**：`advance` 每次重算 HOLD 并覆盖写 `state/hold/<tid>.md`（`:451`/`:532`/`:542` 均 `idempotent=True`），不保留既有 HOLD 类型。裁定或人工设定的 HOLD（如 `arch_escalation`）会被刷成 `await_sign`，裁定要求的「停在该态」语义丢失。

## 二、实证（SL-DEV-065 / #5089）

| 时间 | 实证 |
|---|---|
| 08:20:57Z | cron `advance` 把 `state/hold/SL-DEV-065.md` 的 `arch_escalation` 覆盖为 `await_sign`（当日第二次；第一次已由守门人 `write_hold` 复位并提交 `a33bde69`）。 |
| 08:50:04Z | `state/history.jsonl` 记 `index_view_hint`（card_state `pm-review`、index_word 暂缓）+ `gate_hold` `await_sign`/`accept`——本轮 advance 已读到 pm-review 卡。 |
| 08:50:27Z | 守门人执行 `move_task("SL-DEV-065","inbox","gk_pause_SL-453")`：`tasks/pm-review/SL-DEV-065.json` 被迁走，生成 `tasks/inbox/SL-DEV-065.json`（3,249 B，含 `gk_pause_SL-453` 事件）。 |
| 08:50:28Z | 同一轮 cron `advance` 把内存里的旧卡原位写回：`tasks/pm-review/SL-DEV-065.json` 重新出现（2,956 B，历史止于 `stage_done[dev]`，无 `gk_pause_SL-453`）→ 同号两卡。 |
| 08:50:28Z 后 | `hold_resolved` 之后紧接再次 `gate_hold` `await_sign`（残留卡触发）；`advance --only SL-DEV-065` 报「pm-review/accept 未签字 → 拒绝推进（hold=await_sign + 报警）」。 |
| 16:52Z | 守门人把重复卡归档 `orchestrator/v1/tasks/archive/SL-DEV-065_20261230165217_dup_pm-review_gk_pause_SL-453.json`，保留 inbox 卡；复跑 `advance --only SL-DEV-065` rc=0、无 HOLD、三读一致（idx 暂缓 0 = ledger 0）。 |

## 三、请 PM 治本（系统线）

1. **写回前校验归属**：`save_task` 写回前重读磁盘卡并核对（同目录存在性 + `state`/`mtime` 一致），已被迁走则放弃写回并记事件；或在 `advance` 全循环持文件锁（含 `move_task`/`sign`），两者共用一把锁。
2. **重复卡自检**：启动自检扫同 `task_id` 多目录 → 报警停手，不静默覆盖（本轮若无人工发现，残留卡会让暂缓单持续产生 `await_sign` 报警）。
3. **HOLD 合并**：同一单已有更严重类型（`arch_escalation`）时 `write_hold` 不降级覆盖，改为追加原因/保留原 `kind`；避免裁定态被 cron 刷掉。

## 四、影响范围与守门人侧规避

- 影响：任何跨态迁移（守门人 `sign`/`move_task`、PM 打回）撞上 5 分钟 cron `advance` 都可能产生重复卡；`state/hold/*.md` 类型不可信。
- 规避：守门人已把迁卡动作避开 :00/:05/:10 等 5 分钟整点，迁卡后立即复跑 `advance --only <tid>` 并核对 `tasks/*/<tid>.json` 唯一；HOLD 类型以 `history.jsonl` 与裁定件为准，不单看 `state/hold/<tid>.md`。

## 五、本次已落盘

- 提报件：本文（`虚拟团队/流转/提报-PM-骨架并发缺陷-advance与move_task撞车重复卡-守门人.md`）
- 台账：回合 SL-454；索引 #5089 备注已含「cron 覆盖 HOLD 类型」；SL-453 已记本轮撞车与归档。
- 未做：未改 `orchestrator/` 任何代码、未动系统线卡片与状态列、未改 `state/hold` 除本单外的任何文件。

 *守门人 · 2026-12-30 · SL-454*
