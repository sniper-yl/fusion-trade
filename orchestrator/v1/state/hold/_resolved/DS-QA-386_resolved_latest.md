# HOLD：DS-QA-386（索引 #782）

- 时间：2027-01-01T07:05:04Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 复核通过(4) ≠ 台账证据级 1（末判回合：回合 PM-1808 · 2027-01-01 · DS-DE-300（#781）返工 .2 受理并粗评 PASS 派 R11；DS-QA-）

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 782,
    "section": "DS",
    "status_raw": "**复核通过**",
    "status_word": "复核通过",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-QA-386**（PM 派·系统线 R11 独立复核 DS-DE-300 交易日历休市日判定修复（返工 `.2",
    "remark": "PM-1808 派单（2027-01-01；`pre_dispatch_check` rc=0、G-4 5/5 PASS、SYS-10 PASS）；复核基线 `40fb0a11` + patch，独立 worktree `.worktrees/DS-DE-300-R11`；必核 C1–C10 + R1–R6；R11 适用被复核单 DS-DE-300（#781）",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-QA-386",
    "rounds_mentioning": 4,
    "evidence_level": 1,
    "judged_rounds": [
      {
        "round": "回合 PM-1808 · 2027-01-01 · DS-DE-300（#781）返工 .2 受理并粗评 PASS 派 R11；DS-QA-",
        "level": 3
      },
      {
        "round": "回合 PM-1809 · 2027-01-01 · DS-DE-300（#781）R11 FAIL 打回执行中（返工票 .3 P0）；DS-",
        "level": 2
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 PM-1808 · 2027-01-01 · DS-DE-300（#781）返工 .2 受理并粗评 PASS 派 R11；DS-QA-",
        "level": 1,
        "rollback": false
      }
    ],
    "peak_level": 3,
    "last_judged_round": "回合 PM-1808 · 2027-01-01 · DS-DE-300（#781）返工 .2 受理并粗评 PASS 派 R11；DS-QA-",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-QA-386",
    "deliverables": [
      {
        "name": "复核报告-DS-QA-386-R11独立复核-DS-DE-300-交易日历休市日判定修复-测试质量.md",
        "mtime": "2027-01-01T06:28:25Z",
        "epoch": 1798784905.229533,
        "prefix": "复核报告-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-DS-QA-386-R11独立复核-DS-DE-300-交易日历休市日判定修复-测试质量.md",
        "mtime": "2027-01-01T06:28:25Z",
        "epoch": 1798784905.229533,
        "qa_order": "DS-QA-386",
        "order_timing": "ok",
        "order_file": "派单-DS-QA-386-R11独立复核-DS-DE-300-交易日历休市日判定修复-测试质量.md"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
