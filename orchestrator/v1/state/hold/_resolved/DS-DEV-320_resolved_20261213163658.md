# HOLD：DS-DEV-320（索引 #648）

- 时间：2026-12-13T16:36:24Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 结案(5) ≠ 台账证据级 4（末判回合：回合 QA-295 · 2026-12-14 · DS-QA-295 DS-DEV-320（骨架 sign close 写回索引状态与流水））

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 648,
    "section": "DS",
    "status_raw": "**结案**",
    "status_word": "结案",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-DEV-320**（骨架 sign close 写回索引状态与流水：close 成功后按行写回状态列「结案」+",
    "remark": "【PM-1356 派单】修复 DS-DEV-316 结案实测缺口：`sign --step close` 成功 move_task(done) 后未写回索引 #644（仍「待复核」），`advance` 报索引态倒退 drift hold，PM 手工补正（台账 PM-1355）。根因：`orchestrator.py` close 分支无写回调用；`safeio.py` L50–57 白名单已放开但无调用方。范围：新增 `writeback.py`（行级状态写回+流水追加、原子、幂等、SL 拒绝）+ close 分支接线 + 单测；禁碰 safeio/核心六文件/proto/纲领/台账/真实索引流水。R11 预取 DS-QA-295；收口预取 PM-1357",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-DEV-320",
    "rounds_mentioning": 3,
    "evidence_level": 4,
    "judged_rounds": [
      {
        "round": "回合 PM-1356 · 2026-12-13 · DS-DEV-320 派单（骨架 sign close 写回索引状态与流水）",
        "level": 1
      },
      {
        "round": "回合 PM-1357 · 2026-12-14 · DS-DEV-320 粗评 PASS + 派 R11（骨架 sign close 写回索",
        "level": 3
      },
      {
        "round": "回合 QA-295 · 2026-12-14 · DS-QA-295 DS-DEV-320（骨架 sign close 写回索引状态与流水）",
        "level": 4
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 PM-1356 · 2026-12-13 · DS-DEV-320 派单（骨架 sign close 写回索引状态与流水）",
        "level": 1,
        "rollback": false
      },
      {
        "round": "回合 PM-1357 · 2026-12-14 · DS-DEV-320 粗评 PASS + 派 R11（骨架 sign close 写回索",
        "level": 3,
        "rollback": false
      },
      {
        "round": "回合 QA-295 · 2026-12-14 · DS-QA-295 DS-DEV-320（骨架 sign close 写回索引状态与流水）",
        "level": 4,
        "rollback": false
      }
    ],
    "peak_level": 4,
    "last_judged_round": "回合 QA-295 · 2026-12-14 · DS-QA-295 DS-DEV-320（骨架 sign close 写回索引状态与流水）",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-DEV-320",
    "deliverables": [
      {
        "name": "交付-DS-DEV-320-骨架sign-close写回索引状态与流水-开发.md",
        "mtime": "2026-12-13T16:04:59Z",
        "epoch": 1797177899.8867068,
        "prefix": "交付-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-DS-QA-295-独立复核-DS-DEV-320-骨架sign-close写回索引状态与流水-测试质量.md",
        "mtime": "2026-12-13T16:33:53Z",
        "epoch": 1797179633.9402637,
        "qa_order": "DS-QA-295",
        "order_timing": "ok",
        "order_file": "复核单-DS-QA-295-独立复核-DS-DEV-320-骨架sign-close写回索引状态与流水-测试质量.md"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
