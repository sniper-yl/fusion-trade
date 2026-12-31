# HOLD：DS-QA-379（索引 #772）

- 时间：2026-12-31T03:46:22Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 结案(5) ≠ 台账证据级 2（末判回合：回合 PM-1793 · 2026-12-31 · DS-QA-379 返工说明补入派单 §十二（重做）· DS-QA-378 重做已领票（）

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 772,
    "section": "DS",
    "status_raw": "**结案**",
    "status_word": "结案",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-QA-379**（PM 派·系统线 R11 独立复核 DS-DEV-739（#768）骨架并发缺陷治本（adv",
    "remark": "【PM-1789 派单】被复核单 DS-DEV-739（#768）attempt 1（outbox `DS-DEV-739.1`，seal 00:44）；PM 受理+粗评 PASS（PM-1789）；复核基线 `953a4c45` + patch（worktree `.worktrees/DS-DEV-739-R11`）；G-4 14/14 PASS；SYS-10 PASS；派单文件 `派单-DS-QA-379-R11独立复核-DS-DEV-739-骨架并发缺陷治本-测试质量.md`；票 `DS-QA-379.1` 落 inbox（P1，stage=check）；提示词已附（测试质量）。【PM-1791 打回重做】受理闸门拒收（R11 报告缺『结论』无法判 PASS/FAIL）→ 卡片回 `dev`；【PM-1792】索引状态滞后补推「执行中」，清骨架 hold=drift。【PM-1793 返工说明】5 项返工要求（结论字段 / E5 inline 全量口径 / Evidence Matrix 实测数字 / 粗评陈述 / 文件名）已写入派单 §十二；活票 DS-QA-379.9（inbox，attempt 9）；QA 须按 §十二 重做后重交。",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-QA-379",
    "rounds_mentioning": 4,
    "evidence_level": 2,
    "judged_rounds": [
      {
        "round": "回合 PM-1790 · 2026-12-31 · DS-DEV-739 粗评 PASS 转待复核 · DS-QA-379 已派发（PM）",
        "level": 3
      },
      {
        "round": "回合 PM-1791 · 2026-12-31 · DS-QA-378 打回重做 · DS-QA-379 打回重做（PM）",
        "level": 2
      },
      {
        "round": "回合 PM-1793 · 2026-12-31 · DS-QA-379 返工说明补入派单 §十二（重做）· DS-QA-378 重做已领票（",
        "level": 2
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 PM-1790 · 2026-12-31 · DS-DEV-739 粗评 PASS 转待复核 · DS-QA-379 已派发（PM）",
        "level": 1,
        "rollback": false
      },
      {
        "round": "回合 PM-1791 · 2026-12-31 · DS-QA-378 打回重做 · DS-QA-379 打回重做（PM）",
        "level": 2,
        "rollback": false
      },
      {
        "round": "回合 PM-1793 · 2026-12-31 · DS-QA-379 返工说明补入派单 §十二（重做）· DS-QA-378 重做已领票（",
        "level": 2,
        "rollback": false
      }
    ],
    "peak_level": 3,
    "last_judged_round": "回合 PM-1793 · 2026-12-31 · DS-QA-379 返工说明补入派单 §十二（重做）· DS-QA-378 重做已领票（",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-QA-379",
    "deliverables": [
      {
        "name": "复核报告-DS-QA-379-R11独立复核-DS-DEV-739-骨架并发缺陷治本-测试质量.md",
        "mtime": "2026-12-31T03:32:04Z",
        "epoch": 1798687924.5859475,
        "prefix": "复核报告-"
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
