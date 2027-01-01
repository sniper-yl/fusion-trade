# HOLD：DS-QA-391（索引 #790）

- 时间：2027-01-01T13:33:32Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 已派发(1) ≠ 台账证据级 3（末判回合：回合 PM-1826 · 2027-01-01 · DS-DEV-748（#789）受理+粗评 PASS → 派 R11 DS-QA-391）

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 790,
    "section": "DS",
    "status_raw": "**已派发**",
    "status_word": "已派发",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-QA-391**（PM 派·系统线 R11 独立复核 DS-DEV-748（#789）QA 执行超时/心跳窗口",
    "remark": "PM-1826 派单（2027-01-01；`pre_dispatch_check` rc=0、G-4 5/5 PASS、判据机检通过）；复核基线 `5dabc49e` + patch，独立 worktree `.worktrees/DS-DEV-748-R11`（PM 实测 6+26 passed）；R11 适用被复核单 DS-DEV-748（#789）；C2 双基线注记（现 HEAD 两文件已被 e4445aab 提前入库）；FAIL 回边出返工票 .2",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-QA-391",
    "rounds_mentioning": 1,
    "evidence_level": 3,
    "judged_rounds": [
      {
        "round": "回合 PM-1826 · 2027-01-01 · DS-DEV-748（#789）受理+粗评 PASS → 派 R11 DS-QA-391",
        "level": 3
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 PM-1826 · 2027-01-01 · DS-DEV-748（#789）受理+粗评 PASS → 派 R11 DS-QA-391",
        "level": 3,
        "rollback": false
      }
    ],
    "peak_level": 3,
    "last_judged_round": "回合 PM-1826 · 2027-01-01 · DS-DEV-748（#789）受理+粗评 PASS → 派 R11 DS-QA-391",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-QA-391",
    "deliverables": [],
    "reports": [],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
