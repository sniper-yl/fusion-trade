# HOLD：DS-DEV-355（索引 #686）

- 时间：2026-12-22T12:40:03Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 待复核(3) ≠ 台账证据级 4（末判回合：回合 QA-340 · 2026-12-22 · DS-QA-336 R11 独立复核 DS-DEV-355（bridge 出库 + 派单 ）

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 686,
    "section": "DS",
    "status_raw": "**待复核**",
    "status_word": "待复核",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-DEV-355**（DSH 退场收尾卫生：① `orchestrator/v1/state/bridge/` ",
    "remark": "【PM-1517 派单】来源 = 用户 2026-12-22 点名「起草第 3+4 步的派单」（DSH 去除五步之第 3、4 步） + PM-1517 只读实测；**取号说明**：#683/#685 已预取 DS-QA-334/335（未物化）→ 本单取 #686，R11 预取 DS-QA-336（#687）；**PM 只读复核的代码事实**：`git ls-files state/bridge/` = 17（recon 14 + out 3），`heartbeat.json`/`watchdog_state.json` 已在 `.gitignore:43-44`；`orchestrator/v1/*.py`+`adapters/*` 对 `state/bridge` 零命中（无代码依赖）；`tests/test_m6_346.py:31-35` `LEAK_BRIDGE` 引用 3 个 bridge 路径 → **磁盘不得删**；桥仍在写（heartbeat `pid 36288`/`host dsh-windows`/`desired_cards 0`）→ 必须整目录 ignore 才能止血；`iter_tasks()` 只认 `tasks/*/*.json`、`dispatch_template.md` 无建卡步骤（grep 0）；`test_m6_346` 基线 14 passed/75 subtests；**硬约束**：只 `--cached` 不删磁盘、不动 `state/` 其他子目录（353/354 在管道中）、不改纲领区、不改业务代码与测试；结案预取 ≥PM-1518；派单文件 `流转/派单-DS-DEV-355-自流转收尾卫生bridge出库与派单SOP补建卡-开发.md` **【PM-1517 索引词 已派发→执行中】** 卡片已投递且 dev 侧已开工/已投指针 → 按「执行中」登记，使 `DONE_<单号>.md` 的 `stage: dev` 与卡片阶段一致（352 复合键 `(task_id, stage)` 下，卡片停在 `check` 而回执写 `stage: dev` 会被 fail-safe 判未完成而反复重投；DS-DEV-346 先例：`sync_from_index[执行中]` → `dev` → `stage_done[dev]`）。**【PM-1518 索引词 执行中→已派发 更正】** 回退 PM-1517 的超额声明：三读口径要求索引词级别**严格等于**台账证据级，而台账对 DS-DEV-353/354/355 的可判级回合仅 PM-1512/PM-1517（level 1=派单）——三源不一致（索引 2 ≠ 台账 1）导致 `advance` 三单全部 `write_hold(drift)` 停单。实测依据：DS-DEV-355 有 oneshot 实投（pid 3163430 在跑）属真开工，DS-DEV-353/354 仅有 `state/dispatch/dev/` 指针文件、dev 角色无常驻会话（`ps` 无 dev zcode_app）→ 尚未开工。处置：三行状态词先回退「已派发」解 drift、让 wakeup 恢复重投把 353/354 也拉起；待实测到 dev 侧开工后再由 PM 台账登记「执行中」（level 2）并同步索引与卡片，不提前声明。**【PM-1518 索引词 已派发→执行中 再登记（有据）】** drift 解除后 wakeup 于 2026-12-22T07:25:37Z 把 DS-DEV-353/354 也走 oneshot 实投（pid 3187198 / 3187212，`turn_state=accepted`），DS-DEV-355 已于 07:00:25Z oneshot 实投（pid 3163430）并已 07:15Z 交付（交付件 + `DONE_DS-DEV-355.md` 落盘）→ 三单均有 dev 侧开工实据，按「执行中」登记；台账 PM-1518 以 level 2 落据（三读等值口径下索引词与证据级一致），`advance` 对齐后三张卡 `check`→`dev`，回执 `stage: dev` 与卡片阶段一致。 **【PM-1519 R7 更正「真开工」+ dev 通道切换】** PM-1518 的「三单 oneshot 实投＝真开工」判据不足，已更正：三个 oneshot 进程墙钟 22/22/12min 而 CPU 仅 **2/2/3s**、`~/.zcode/cli/rollout/` 内**无任何骨架投递的模型请求**、日志仅内置任务噪声 → **从未发出过一次模型请求**；`state/dispatch/dev/` 只是 `fs_queue` **降级通道**留痕（353/354 指针 `created_at 06:53:13Z`），dev 无消费者读它 → **不是活队列**。用户 2026-12-22 裁定 dev 改走 **GUI 常驻会话单通道**（`state/agents_runtime.json` 的 `dev.zcode_app = sess_23a54d25-a62b-4779-a248-8b5d43e815c3`，该会话 rollout 含本单且仍在写）→ PM 已停 `3187198`/`3187212`/`3197534` 三个挂起进程（零产出、零写入），`config/agents.yaml` 的 `roles.dev.adapters` **临时只留 `fs_queue`**（恢复口径写在该块注释：三单结案后原样加回 `zcode_oneshot` + `zcode_app`，不改代码）。索引词维持「执行中」：353 的 patch 已由 GUI 会话产出（10 files changed, 567 insertions(+), 20 deletions(-)，`git apply --check` rc=0）。台账 PM-1519。  【PM-1532 R7】退工后旧 DONE 仍留在 `state/receipts/` → wakeup 判「DONE 已在案」不再催（12-22 09:50:37Z 实证 `done_hits=DONE_DS-DEV-355.md`）；返工须 GUI 人工落新 DONE。  【PM-1534】返工交付件（18:11 / 26,842B / MD5 `c65b29f5…`）+ patch（15:52 / 233,891B / MD5 `4cba5143…`）+ 新回执 `state/receipts/DONE_DS-DEV-355_20261222101503.md`（10:15:03Z 收取）三源一致；受理检查通过、粗评 PASS（`流转/粗评-DS-DEV-355-…PM.md`），已派 R11 DS-QA-336（#687）；索引状态「待复核」，等 R11 报告与结案评审。",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-DEV-355",
    "rounds_mentioning": 11,
    "evidence_level": 4,
    "judged_rounds": [
      {
        "round": "回合 · PM-1517 · 2026-12-22 · DS-DEV-353/354 补建卡入管道（自流转点着）+ DS-DEV-355 派",
        "level": 1
      },
      {
        "round": "回合 · PM-1518 · 2026-12-22 · 管道复位与开工登记：DS-DEV-353/354/355 执行中（三单 onesho",
        "level": 2
      },
      {
        "round": "回合 · PM-1534 · 2026-12-22 · DS-DEV-355（#686）待复核；受理检查 + 粗评 PASS；DS-QA-3",
        "level": 4
      },
      {
        "round": "回合 QA-340 · 2026-12-22 · DS-QA-336 R11 独立复核 DS-DEV-355（bridge 出库 + 派单 ",
        "level": 4
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 · PM-1517 · 2026-12-22 · DS-DEV-353/354 补建卡入管道（自流转点着）+ DS-DEV-355 派",
        "level": 1,
        "rollback": false
      },
      {
        "round": "回合 · PM-1518 · 2026-12-22 · 管道复位与开工登记：DS-DEV-353/354/355 执行中（三单 onesho",
        "level": 2,
        "rollback": false
      },
      {
        "round": "回合 · PM-1534 · 2026-12-22 · DS-DEV-355（#686）待复核；受理检查 + 粗评 PASS；DS-QA-3",
        "level": 3,
        "rollback": false
      },
      {
        "round": "回合 QA-340 · 2026-12-22 · DS-QA-336 R11 独立复核 DS-DEV-355（bridge 出库 + 派单 ",
        "level": 4,
        "rollback": false
      }
    ],
    "peak_level": 4,
    "last_judged_round": "回合 QA-340 · 2026-12-22 · DS-QA-336 R11 独立复核 DS-DEV-355（bridge 出库 + 派单 ",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-DEV-355",
    "deliverables": [
      {
        "name": "交付-DS-DEV-355-自流转收尾卫生bridge出库与派单SOP补建卡-开发.md",
        "mtime": "2026-12-22T10:11:58Z",
        "epoch": 1797934318.2476919,
        "prefix": "交付-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-DS-QA-336-独立复核-DS-DEV-355自流转收尾卫生-测试质量.md",
        "mtime": "2026-12-22T12:37:37Z",
        "epoch": 1797943057.338113,
        "qa_order": "DS-QA-336",
        "order_timing": "ok",
        "order_file": "派单-DS-QA-336-独立复核-DS-DEV-355自流转收尾卫生-测试质量.md"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
