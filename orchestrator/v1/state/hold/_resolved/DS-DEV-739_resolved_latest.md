# HOLD：DS-DEV-739（索引 #768）

- 时间：2026-12-31T03:46:01Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 结案(5) ≠ 台账证据级 3（末判回合：回合 PM-1790 · 2026-12-31 · DS-DEV-739 粗评 PASS 转待复核 · DS-QA-379 已派发（PM））

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 768,
    "section": "DS",
    "status_raw": "**结案**",
    "status_word": "结案",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-DEV-739**（PM 派·系统线 骨架并发缺陷治本：advance 与 move_task 无互斥致同单号",
    "remark": "【PM-1781 派单】来源=策略线守门人 SL-454 跨线提报 `提报-PM-骨架并发缺陷-advance与move_task撞车重复卡-守门人.md`（台账 SL-454）；实证 SL-DEV-065（#5089）08:20/08:50Z 重复卡 + HOLD 覆盖、16:52Z 归档；PM 独立复核确认（`iter_tasks` :91 快照 / `save_task` :104-114 in_place / `move_task` :117 跨态 / `write_hold` :164-185 异 kind 降级覆盖）；G-4 PASS 1/1、SYS-10 PASS、pre_dispatch_check PASS；票 `DS-DEV-739.1` 落 inbox（P1，stage=check）；提示词已附（开发）。 【PM-1790 受理+粗评 PASS】PM 受理（`sign accept`）→ 粗评 PASS（`粗评-DS-DEV-739-骨架并发缺陷治本-PM.md`）→ r11 派 R11 单 DS-QA-379（#772）；PM 隔离 worktree 复跑 r1–r4 与 E1–E8 一致，相关回归 54 passed，全量 3 failed 为基线既有 g4 用例（无新增回归）。",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-DEV-739",
    "rounds_mentioning": 5,
    "evidence_level": 3,
    "judged_rounds": [
      {
        "round": "回合 PM-1781 · 2026-12-30 · 核处 SL-454 提报 → 立项派单 DS-DEV-739（骨架并发缺陷治本）（PM）",
        "level": 1
      },
      {
        "round": "回合 PM-1790 · 2026-12-31 · DS-DEV-739 粗评 PASS 转待复核 · DS-QA-379 已派发（PM）",
        "level": 3
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 PM-1781 · 2026-12-30 · 核处 SL-454 提报 → 立项派单 DS-DEV-739（骨架并发缺陷治本）（PM）",
        "level": 1,
        "rollback": false
      },
      {
        "round": "回合 PM-1790 · 2026-12-31 · DS-DEV-739 粗评 PASS 转待复核 · DS-QA-379 已派发（PM）",
        "level": 3,
        "rollback": false
      }
    ],
    "peak_level": 3,
    "last_judged_round": "回合 PM-1790 · 2026-12-31 · DS-DEV-739 粗评 PASS 转待复核 · DS-QA-379 已派发（PM）",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-DEV-739",
    "deliverables": [
      {
        "name": "复核报告-DS-QA-379-R11独立复核-DS-DEV-739-骨架并发缺陷治本-测试质量.md",
        "mtime": "2026-12-31T03:32:04Z",
        "epoch": 1798687924.5859475,
        "prefix": "复核报告-"
      },
      {
        "name": "交付-DS-DEV-739-骨架并发缺陷治本-开发.md",
        "mtime": "2026-12-31T03:43:54Z",
        "epoch": 1798688634.5580113,
        "prefix": "交付-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-DS-QA-379-R11独立复核-DS-DEV-739-骨架并发缺陷治本-测试质量.md",
        "mtime": "2026-12-31T03:32:04Z",
        "epoch": 1798687924.5859475,
        "qa_order": "DS-QA-379",
        "order_timing": "ok",
        "order_file": "派单-DS-QA-379-R11独立复核-DS-DEV-739-骨架并发缺陷治本-测试质量.md"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
