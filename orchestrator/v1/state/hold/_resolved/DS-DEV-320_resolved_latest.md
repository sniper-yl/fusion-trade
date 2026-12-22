# HOLD：DS-DEV-320（索引 #648）

- 时间：2026-12-22T09:45:11Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 读② 台账无该单任何结论回合，索引却标「结案」（无依据）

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
    "rounds_mentioning": 0,
    "evidence_level": null,
    "judged_rounds": [],
    "subject_rounds": [],
    "peak_level": null,
    "last_judged_round": null,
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
