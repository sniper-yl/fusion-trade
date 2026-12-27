# HOLD：DS-QA-350（索引 #715）

- 时间：2026-12-26T13:35:15Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 结案(5) ≠ 台账证据级 1（末判回合：回合 PM-1638 · 派单 DS-QA-350（#715 · 复核 713 第 3 次）（PM，2026-12-26 20:58））

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 715,
    "section": "DS",
    "status_raw": "**结案**",
    "status_word": "结案",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-QA-350**（PM 派·系统线 R11 独立复核 DS-DEV-713 第 3 次交付（C8 返工）：C1",
    "remark": "【PM-1638 派单】依据=PM-1637 粗评 PASS_WITH_CAVEAT；前序 DS-QA-349 FAIL（C8）留档；派单 `流转/派单-DS-QA-350-独立复核-DS-DEV-713-自流转机制缺陷修复-测试质量.md`。",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-QA-350",
    "rounds_mentioning": 2,
    "evidence_level": 1,
    "judged_rounds": [
      {
        "round": "回合 PM-1638 · 派单 DS-QA-350（#715 · 复核 713 第 3 次）（PM，2026-12-26 20:58）",
        "level": 1
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 PM-1638 · 派单 DS-QA-350（#715 · 复核 713 第 3 次）（PM，2026-12-26 20:58）",
        "level": 1,
        "rollback": false
      }
    ],
    "peak_level": 1,
    "last_judged_round": "回合 PM-1638 · 派单 DS-QA-350（#715 · 复核 713 第 3 次）（PM，2026-12-26 20:58）",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-QA-350",
    "deliverables": [
      {
        "name": "复核报告-DS-QA-350-独立复核-DS-DEV-713-自流转机制缺陷修复-测试质量.md",
        "mtime": "2026-12-26T13:35:10Z",
        "epoch": 1798292110.3073778,
        "prefix": "复核报告-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-DS-QA-350-独立复核-DS-DEV-713-自流转机制缺陷修复-测试质量.md",
        "mtime": "2026-12-26T13:35:10Z",
        "epoch": 1798292110.3073778,
        "qa_order": "DS-QA-350",
        "order_timing": "ok",
        "order_file": "派单-DS-QA-350-独立复核-DS-DEV-713-自流转机制缺陷修复-测试质量.md"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
