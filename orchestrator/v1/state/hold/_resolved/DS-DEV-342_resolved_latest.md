# HOLD：DS-DEV-342（索引 #668）

- 时间：2026-12-17T09:15:02Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 已派发(1) ≠ 台账证据级 2（末判回合：回合 DEV-090 · 2026-12-17 · DS-DEV-342 交付 · zcode_app 投递可靠性收尾（-32010 自动重）

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 668,
    "section": "DS",
    "status_raw": "**已派发**",
    "status_word": "已派发",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-DEV-342**（zcode_app 投递可靠性收尾：① `session/send` 返 -32010（p",
    "remark": "【PM-1448 派单】DS-DEV-341 闭环取证暴露两处宿主投递缺陷（PM-1445 台账 + PM-1447 提交 message 均留档）：① `-32010` 无自动重试（应 lifecycle restart 后重投一次）；② 同 input 二次 promoted 重复投递（应发送端 content 指纹幂等去重）。本单修 `orchestrator/v1/adapters/zcode_app.py` 发送路径，禁放宽 fail-closed gate、禁置假 accepted；R11 预取 DS-QA-319；派单 `流转/派单-DS-DEV-342-zcode_app投递幂等与32010自动重试-开发.md`",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-DEV-342",
    "rounds_mentioning": 3,
    "evidence_level": 2,
    "judged_rounds": [
      {
        "round": "回合 PM-1448 · 2026-12-17 · DS-DEV-342 派单（zcode_app 投递可靠性收尾，已派发）",
        "level": 1
      },
      {
        "round": "回合 DEV-090 · 2026-12-17 · DS-DEV-342 交付 · zcode_app 投递可靠性收尾（-32010 自动重",
        "level": 2
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 PM-1448 · 2026-12-17 · DS-DEV-342 派单（zcode_app 投递可靠性收尾，已派发）",
        "level": 1,
        "rollback": false
      },
      {
        "round": "回合 DEV-090 · 2026-12-17 · DS-DEV-342 交付 · zcode_app 投递可靠性收尾（-32010 自动重",
        "level": 2,
        "rollback": false
      }
    ],
    "peak_level": 2,
    "last_judged_round": "回合 DEV-090 · 2026-12-17 · DS-DEV-342 交付 · zcode_app 投递可靠性收尾（-32010 自动重",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-DEV-342",
    "deliverables": [
      {
        "name": "交付-DS-DEV-342-zcode_app投递幂等与32010自动重试-开发.md",
        "mtime": "2026-12-17T09:12:12Z",
        "epoch": 1797498732.440956,
        "prefix": "交付-"
      }
    ],
    "reports": [],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
