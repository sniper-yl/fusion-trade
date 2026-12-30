# HOLD：SL-QA-164（索引 #5094）

- 时间：2026-12-30T12:33:18Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 已派发(1) ≠ 台账证据级 3（末判回合：回合 SL-460 · 2026-12-30 · SL-QA-164（#5094）派 R11 独立复核 SL-DEV-066（#5093）（）

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 5094,
    "section": "SL",
    "status_raw": "**已派发**",
    "status_word": "已派发",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**SL-QA-164**（策略线·独立复核 SL-DEV-066 SL3止血承接（SL-AR-043 口径契约修复），",
    "remark": "守门人 2026-12-30 SL-460 派 R11（SL-DEV-066 粗评 PASS 后另取 SL-QA-* 号）；`派单-SL-QA-164-独立复核-SL-DEV-066-SL3止血承接-SLAR043口径契约修复-测试质量.md`（10,189 B / MD5 `6bc19fd17d5f0eeddb84577bcba0b8bc`），G-4 5/5、pre_dispatch_check PASS；纯只读、不占 dev 通道（qa 票 SL-QA-164.1）；必核 10 项（C1 七项过滤与 caveat、B 5 条负向、生产只读核、patch 对 clean HEAD、写库门禁与 N5、评分集合、Web 三态、独立性声明）。",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "SL-QA-164",
    "rounds_mentioning": 1,
    "evidence_level": 3,
    "judged_rounds": [
      {
        "round": "回合 SL-460 · 2026-12-30 · SL-QA-164（#5094）派 R11 独立复核 SL-DEV-066（#5093）（",
        "level": 3
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 SL-460 · 2026-12-30 · SL-QA-164（#5094）派 R11 独立复核 SL-DEV-066（#5093）（",
        "level": 3,
        "rollback": false
      }
    ],
    "peak_level": 3,
    "last_judged_round": "回合 SL-460 · 2026-12-30 · SL-QA-164（#5094）派 R11 独立复核 SL-DEV-066（#5093）（",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "SL-QA-164",
    "deliverables": [],
    "reports": [],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
