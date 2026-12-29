# HOLD：SL-DE-152（索引 #5079）

- 时间：2026-12-29T04:35:04Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 待复核(3) ≠ 台账证据级 4（末判回合：回合 SL-421 · 2026-12-29 · SL-DE-152（#5079）受理 + 粗评 PASS_WITH_CAVEAT 放行 R）

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 5079,
    "section": "SL",
    "status_raw": "**待复核**",
    "status_word": "待复核",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**SL-DE-152**（策略线·SL-DE-149 遗留：stock_st_history sz.000078 ST",
    "remark": "守门人（本会话）2026-12-29 派单（用户「先把遗留问题派单解决」；SL-DE-149 结案评审 CAVEAT-1 / QA-152 §四 ①）：派单件 `派单-SL-DE-152-ST历史缺口与可交易性重算-数据工程.md`（11,721 B / MD5 `73cb30574146b2ef98cdae33ce43c58d`）；台账回合 SL-414；写库单（写前 db_snapshot，禁改 stock_daily/trade_calendar）；R11 适用，预取 SL-QA-157（#5082）；票 `inbox/SL-DE-152.1.md`（de/check/P1/attempt=1）。 ；2026-12-29 11:15 交付 seal（attempt-2，outbox/SL-DE-152.2：交付 17,032 B / `caae80052de2074ca83d0dcac72e1097`、patch 29,048 B / `5faf57db4637de645e358ead1f2395a5`）；流转根已同步；SL-420 advance 收 DONE → pm-review（受理检查签字待下回合粗评一并做）；SL-QA-157（#5082）待粗评放行后唤醒。",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "SL-DE-152",
    "rounds_mentioning": 7,
    "evidence_level": 4,
    "judged_rounds": [
      {
        "round": "回合 SL-414 · 2026-12-29 · 派发 SL-DE-152（#5079）SL-DE-149 ST 遗留写库单 · 守门人",
        "level": 1
      },
      {
        "round": "回合 SL-420 · 2026-12-29 · SL-QA-156 结案（补正后 PASS_WITH_CAVEAT）+ SL-QA-158",
        "level": 5
      },
      {
        "round": "回合 SL-421 · 2026-12-29 · SL-DE-152（#5079）受理 + 粗评 PASS_WITH_CAVEAT 放行 R",
        "level": 4
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 SL-414 · 2026-12-29 · 派发 SL-DE-152（#5079）SL-DE-149 ST 遗留写库单 · 守门人",
        "level": 1,
        "rollback": false
      },
      {
        "round": "回合 SL-420 · 2026-12-29 · SL-QA-156 结案（补正后 PASS_WITH_CAVEAT）+ SL-QA-158",
        "level": 2,
        "rollback": false
      },
      {
        "round": "回合 SL-421 · 2026-12-29 · SL-DE-152（#5079）受理 + 粗评 PASS_WITH_CAVEAT 放行 R",
        "level": 4,
        "rollback": false
      }
    ],
    "peak_level": 5,
    "last_judged_round": "回合 SL-421 · 2026-12-29 · SL-DE-152（#5079）受理 + 粗评 PASS_WITH_CAVEAT 放行 R",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "SL-DE-152",
    "deliverables": [
      {
        "name": "交付-SL-DE-152-ST历史缺口与可交易性重算-数据工程.md",
        "mtime": "2026-12-29T03:55:21Z",
        "epoch": 1798516521.5608459,
        "prefix": "交付-"
      }
    ],
    "reports": [],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
