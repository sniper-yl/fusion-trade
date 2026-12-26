# 派单 · DS-DEV-713 · 自流转机制三处缺陷修复 · 开发

> **单号** DS-DEV-713｜**索引** #713｜**派单回合** PM-1630（2026-12-26）
> **角色**：开发（DEV）｜**优先级** P0｜**线**：系统线 DS
> **基线**：本单派出时的 master HEAD（开发开工时先 `git log --oneline -1` 记录实际基线）
> **依据**：PM-1628/PM-1629 两单真跑实测 + R11 DS-QA-347 C-1 观察项

---

## §一 背景（为什么是 P0）

自流转链路 2026-12-26 已实际跑通（DS-DEV-363 / DS-QA-348 两单从派单→唤醒→领票→交付→R11→结案全程无人工贴提示词），
但真跑暴露三处机制缺陷，会在「多单并发 / 复核单 / 票重投」三种场景下**静默降低吞吐或白起会话**。
三处都在 `scripts/queue_monitor.py` 与 `orchestrator/v1/orchestrator.py` 的现有逻辑内，不需要新架构。

## §二 三处缺陷与验收判据

### D-1 同角色冷却窗口内第 2 张票只能等下一个窗口（吞吐上限 1 票/30min/角色）

- **现象**：`POLL_COOLDOWN_DEFAULT = 1800`，同角色一轮唤醒后 30 分钟内不再唤醒。
  若同角色 inbox 有 2 张票，第 2 张要等约 30 分钟才能被叫醒（R11 DS-QA-347 C-1 实测：第 2 张票窗口内不发消息）。
- **要求**：冷却只应防「**同角色重复打扰**」，不应防「**该角色确实还有未领的票**」。
  允许的最小改动：唤醒前检查该角色 inbox 是否仍有票且本轮未领取（即 `inbox_count > 0`），
  则本轮照常投；否则按原冷却跳过。**不得**简单把 1800 调小（那是把问题挪到别处）。
- **须防的坏结果**：角色干活慢（票还在 inbox 但会话正在跑）→ 不能被反复唤醒堆积进程。
  处置建议：以「该角色存在已领（claimed）未 seal 的票」为「正在干活」判据，此时不重复唤醒。
- **验收**：
  - T1 同角色 2 张票：第 1 张唤醒领取后，第 2 张在**下一轮 cron（≤1 分钟）**内被唤醒，不需等 1800s。
  - T2 同角色 1 张票已 claim 未 seal：下一轮 cron **不**再唤醒（不白起）。
  - T3 单票场景行为与现状完全一致（回归）。

### D-2 QA 承接的 R11 单不应再走 `r11` 子步（会自派第二张 R11 票）

- **现象**：PM 在 `pm-review` 态签 `r11` 时，若该卡本身就是 QA 单（`role=QA` / `line` 段为 QA），
  会 `自动出票 DS-QA-xxx.2 (stage=test)` 并改卡片态为 `test`。实测 DS-QA-348 13:54 触发，
  该票被唤醒并被 QA 领取后才被作废（白起一个会话）。
- **要求**：`sign --step r11` 对**QA 单**应识别「本卡即 R11 单」，不派第二张票，
  只把卡片推进到 `test`（等 QA 报告）或在报告已到账时直接进 `pm-review`。
- **验收**：
  - T4 QA 卡在 `pm-review` 签 `r11`：**不**新增 `DS-QA-xxx.N+1` 票；`_queue/_log` 无对应 `auto_issue`。
  - T5 非 QA 卡（DEV/DE）签 `r11` 行为不变（仍派出 R11 票，回归）。

### D-3 票重投/作废前应先认卡片态，避免「先唤醒后作废」

- **现象**：`queue_ticket return` 把票重投成新 attempt 后，同一 tick 内 `advance` 因卡片 `done` 将其 `void(off_state:done)`；
  但重投瞬间已写入 inbox，monitor 采到并唤起了角色（pid 211732 白起）。
- **要求**：`return` / `expire` / 重投路径在写 inbox 前先查卡片当前态；卡片已 `done` 或索引已「结案」→ 直接落 `_state/void/`
  并写明 `void_reason=off_state:<state>`，**不**入 inbox、不触发唤醒。
- **验收**：
  - T6 对已 `done` 的卡片 `return` 一张票：票直接出现在 `_state/void/`，`inbox/` 为空，`_log` 无 `poll_sent`。
  - T7 对 `test`/`dev` 态卡片 `return`：仍按原语义重投 inbox（回归）。

## §三 文件域与禁区

- **可改**：`scripts/queue_monitor.py`、`scripts/queue_ticket.py`、`orchestrator/v1/orchestrator.py`、对应单测文件。
- **禁改**：`虚拟团队/**`（文档/台账/索引由 PM 维护）、`data/**`、`orchestrator/v1/config/agents.yaml`（通道链序已定，动它需另立单）。
- **禁做**：`git add .` / `git add -A`；`git checkout -- scripts/queue_monitor.py`（本文件刚合入 v2 oneshot 链，冲掉即回退到坏版本——**这是本单最容易犯的错**）。
- **努写库**：本单零写库，不碰 `data/*.db`。

## §四 交付物（缺一即判未交齐）

1. `虚拟团队/流转/交付-DS-DEV-713-自流转机制三处缺陷修复-开发.md`，首行 `# 交付：DS-DEV-713`，
   含三必答（数据口径声明 / 指标来源声明 / 未成交）+ `## Evidence Matrix`（七列 E1…）。
2. `虚拟团队/流转/patch-DS-DEV-713-自流转机制三处缺陷修复-开发.patch`（对基线可 `git apply --check` rc=0）。
3. 诊断产物落 `虚拟团队/流转/_evidence/DS-DEV-713/`（T1–T7 逐条输出）。
4. `DONE_DS-DEV-713.md`（`stage` 写卡片当前阶段）。

## §五 必答与硬规矩

- **T1–T7 必须真跑**，不是单测符号；单测可以写，但每条须有真跑输出（沙箱 `--queue-root /tmp/...` 即可，禁动正式票盘）。
- **防回归**：改完须跑 `python -m pytest orchestrator/v1 -q`，贴出通过数；**新增失败必须为 0**（失败集与基线 diff 为空）。
- **不得改签名/语义**：`poll_role(role, q, repo_root, *, content=None)`、`queue_ticket` 子命令参数保持兼容；若必须改，交付件单列「兼容性影响」。
- **遇歧义先检索再裁决**（纲领 05 §九）；检索无果标「未查证·待核」并附证据链。
- 发现本派单本身有错（判据不可达、口径冲突），**停在交付件 §九 写明并回报**，不得自作主张改判据。

## §六 取件自检五要素（开工前逐项确认并在会话正文回一行）

1. **单号**：`DS-DEV-713`，票 `_queue/inbox/DS-DEV-713.N.md`（领票后核对 attempt 数）；
2. **文件域**：仅 §三 可改清单内文件；开工前 `git status` 记录既有改动，确认无他单未提交痕迹被误带；
3. **基线**：`git log --oneline -1` 的实际 sha，写进交付件；
4. **判据**：§二 D-1/D-2/D-3 各自 T1–T7，逐条对应证据；
5. **交付路径**：`虚拟团队/流转/_queue/outbox/DS-DEV-713.<attempt>/` → seal。

*PM · 2026-12-26 · PM-1630 · 派单 DS-DEV-713*