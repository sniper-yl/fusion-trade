# HOLD：DS-DEV-353（索引 #682）

- 时间：2026-12-22T13:35:05Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 索引态倒退：当前 test-review（复核通过）vs 索引「待复核」——视为漂移，停单

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 682,
    "section": "DS",
    "status_raw": "**待复核**",
    "status_word": "待复核",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-DEV-353**（因子准入账务口径根治：O-1 is_latest/取数口径「消费侧唯一确定」+ 建表语句回",
    "remark": "【PM-1512 派单】守门人 AR-111《观察项登记-系统线O1O2O4待PM立项-守门人.md》§一 移交 PM 立项；📌 **口径分歧已按架构裁定收敛**：用户提示词写「唯一 latest 语义」，但 `裁定-DS-AR-064`（AR-068）§二 Q2 明确「不改 is_latest 唯一性约束、多行共存合法、不应强制每因子仅一行」→ 本单实现为「消费侧取数唯一确定」，A7 硬约束禁新增表内唯一；若用户要表内唯一须架构改判另单；PM 只读实测 F1–F11：建表缺 `level_tag/holding_period/window_end/decision_date` 4 列、registry 建表缺 `holding_period`、`is_latest=1` 676 行/26 因子（静态 69 行）、`passed=1`={040,144,171}、registry 仅 171@h5、pool_scale id=56 custom=0 且 caveat 含 not calibrated；O-4（gates/decay_note 硬编码）**本回合不立单**——待 `SL-AR-037`（#5034）裁定 + `SL-QA-131`（#5035）R11 PASS 后立 **DS-DE-298**（预取）；结案预取 PM-1513；派单文件 `流转/派单-DS-DEV-353-因子准入账务口径O1O2-is_latest与admitted判据-开发.md` **【PM-1517 建卡入管道】** 用户 2026-12-22 点名「给 353/354 补建卡，点着管道」→ `create --index-row 682 --task-id DS-DEV-353 --role DEV` 建卡（`tasks/inbox/`），advance 对齐索引「已派发」inbox→check、投 PENDING 至 `sessions/dev/`、hold=await_done；wakeup 于 2026-12-22T06:53:13Z 产出 `delivered`（stage=check/role=dev）——本单派单件落盘后 14h 内 `tasks/` 七目录全空、`wakeup.jsonl` 零投递，**建卡后 40s 内投递成功**；同一动作暴露的 SOP 缺口（派单模板无建卡步骤）→ 另立 DS-DEV-355（#686）补 SOP **【PM-1517 索引词 已派发→执行中】** 卡片已投递且 dev 侧已开工/已投指针 → 按「执行中」登记，使 `DONE_<单号>.md` 的 `stage: dev` 与卡片阶段一致（352 复合键 `(task_id, stage)` 下，卡片停在 `check` 而回执写 `stage: dev` 会被 fail-safe 判未完成而反复重投；DS-DEV-346 先例：`sync_from_index[执行中]` → `dev` → `stage_done[dev]`）。**【PM-1518 索引词 执行中→已派发 更正】** 回退 PM-1517 的超额声明：三读口径要求索引词级别**严格等于**台账证据级，而台账对 DS-DEV-353/354/355 的可判级回合仅 PM-1512/PM-1517（level 1=派单）——三源不一致（索引 2 ≠ 台账 1）导致 `advance` 三单全部 `write_hold(drift)` 停单。实测依据：DS-DEV-355 有 oneshot 实投（pid 3163430 在跑）属真开工，DS-DEV-353/354 仅有 `state/dispatch/dev/` 指针文件、dev 角色无常驻会话（`ps` 无 dev zcode_app）→ 尚未开工。处置：三行状态词先回退「已派发」解 drift、让 wakeup 恢复重投把 353/354 也拉起；待实测到 dev 侧开工后再由 PM 台账登记「执行中」（level 2）并同步索引与卡片，不提前声明。**【PM-1518 索引词 已派发→执行中 再登记（有据）】** drift 解除后 wakeup 于 2026-12-22T07:25:37Z 把 DS-DEV-353/354 也走 oneshot 实投（pid 3187198 / 3187212，`turn_state=accepted`），DS-DEV-355 已于 07:00:25Z oneshot 实投（pid 3163430）并已 07:15Z 交付（交付件 + `DONE_DS-DEV-355.md` 落盘）→ 三单均有 dev 侧开工实据，按「执行中」登记；台账 PM-1518 以 level 2 落据（三读等值口径下索引词与证据级一致），`advance` 对齐后三张卡 `check`→`dev`，回执 `stage: dev` 与卡片阶段一致。 **【PM-1519 R7 更正「真开工」+ dev 通道切换】** PM-1518 的「三单 oneshot 实投＝真开工」判据不足，已更正：三个 oneshot 进程墙钟 22/22/12min 而 CPU 仅 **2/2/3s**、`~/.zcode/cli/rollout/` 内**无任何骨架投递的模型请求**、日志仅内置任务噪声 → **从未发出过一次模型请求**；`state/dispatch/dev/` 只是 `fs_queue` **降级通道**留痕（353/354 指针 `created_at 06:53:13Z`），dev 无消费者读它 → **不是活队列**。用户 2026-12-22 裁定 dev 改走 **GUI 常驻会话单通道**（`state/agents_runtime.json` 的 `dev.zcode_app = sess_23a54d25-a62b-4779-a248-8b5d43e815c3`，该会话 rollout 含本单且仍在写）→ PM 已停 `3187198`/`3187212`/`3197534` 三个挂起进程（零产出、零写入），`config/agents.yaml` 的 `roles.dev.adapters` **临时只留 `fs_queue`**（恢复口径写在该块注释：三单结案后原样加回 `zcode_oneshot` + `zcode_app`，不改代码）。索引词维持「执行中」：353 的 patch 已由 GUI 会话产出（10 files changed, 567 insertions(+), 20 deletions(-)，`git apply --check` rc=0）。台账 PM-1519。  【PM-1532 R7】退工后旧 DONE 仍留在 `state/receipts/`，`done_receipt.stage_events` 复合键命中 → wakeup 每轮判「本阶段 DONE 已在案 → 不重投」（12-22 09:50:37Z 实证 `done_hits=DONE_DS-DEV-353.md`），**返工 PENDING 永不再催**；返工须 GUI 人工落新 DONE，旧件作废修复另单立项。",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-DEV-353",
    "rounds_mentioning": 23,
    "evidence_level": 3,
    "judged_rounds": [
      {
        "round": "回合 · PM-1512 · 2026-12-22 · 系统线 O-1/O-2 立项派发（DS-DEV-353）+ O-4 挂依赖不立单",
        "level": 1
      },
      {
        "round": "回合 · PM-1517 · 2026-12-22 · DS-DEV-353/354 补建卡入管道（自流转点着）+ DS-DEV-355 派",
        "level": 1
      },
      {
        "round": "回合 · PM-1518 · 2026-12-22 · 管道复位与开工登记：DS-DEV-353/354/355 执行中（三单 onesho",
        "level": 2
      },
      {
        "round": "回合 · PM-1535 · 2026-12-22 · DS-DEV-353 粗评 PASS（受理检查通过 + 派 R11 DS-QA-33",
        "level": 3
      },
      {
        "round": "回合 · PM-1536 · 2026-12-22 · DS-QA-334 立项派发（对 DS-DEV-353 的 R11 单 · O1O2",
        "level": 1
      },
      {
        "round": "回合 DEV-102 · 2026-12-22 · DS-DEV-314/353/355 三单交付收口（开发）",
        "level": 2
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 · PM-1512 · 2026-12-22 · 系统线 O-1/O-2 立项派发（DS-DEV-353）+ O-4 挂依赖不立单",
        "level": 1,
        "rollback": false
      },
      {
        "round": "回合 · PM-1518 · 2026-12-22 · 管道复位与开工登记：DS-DEV-353/354/355 执行中（三单 onesho",
        "level": 2,
        "rollback": false
      },
      {
        "round": "回合 · PM-1535 · 2026-12-22 · DS-DEV-353 粗评 PASS（受理检查通过 + 派 R11 DS-QA-33",
        "level": 3,
        "rollback": false
      },
      {
        "round": "回合 DEV-102 · 2026-12-22 · DS-DEV-314/353/355 三单交付收口（开发）",
        "level": 2,
        "rollback": false
      }
    ],
    "peak_level": 3,
    "last_judged_round": "回合 · PM-1535 · 2026-12-22 · DS-DEV-353 粗评 PASS（受理检查通过 + 派 R11 DS-QA-33",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-DEV-353",
    "deliverables": [
      {
        "name": "交付-DS-DEV-353-因子准入账务口径O1O2-is_latest与admitted判据-开发.md",
        "mtime": "2026-12-22T10:10:15Z",
        "epoch": 1797934215.9593434,
        "prefix": "交付-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-DS-QA-334-DS-DEV-353因子准入账务口径O1O2-测试质量.md",
        "mtime": "2026-12-22T13:14:29Z",
        "epoch": 1797945269.614714,
        "qa_order": "DS-QA-334",
        "order_timing": "ok",
        "order_file": "派单-DS-QA-334-DS-DEV-353因子准入账务口径O1O2-R11独立复核-测试质量.md"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
