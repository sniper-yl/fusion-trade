# HOLD：SL-QA-171（索引 #5107）

- 时间：2027-01-01T15:16:39Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 结案(5) ≠ 台账证据级 1（末判回合：回合 SL-504 · 2027-01-01 · SL-DEV-071（#5105）待复核（attempt 2 受理+粗评 PASS）；SL）

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 5107,
    "section": "SL",
    "status_raw": "**结案**",
    "status_word": "结案",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**SL-QA-171**（策略线·独立复核 SL-DEV-071 attempt 2（R11 二次复核：C-1 zb_",
    "remark": "守门人 2027-01-01 SL-504 attempt 2 粗评 PASS 后另取号派发（R11，被复核 SL-DEV-071 #5105）；`派单-SL-QA-171-独立复核-SL-DEV-071-attempt2-C1-zb_cnt_30d-IS检验执行-测试质量.md`（前置核实+conflict 块+取件指纹表；检查全过）；票 `SL-QA-171.1` 测试/质量；纯只读，禁覆写 outbox 证据",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "SL-QA-171",
    "rounds_mentioning": 2,
    "evidence_level": 1,
    "judged_rounds": [
      {
        "round": "回合 SL-504 · 2027-01-01 · SL-DEV-071（#5105）待复核（attempt 2 受理+粗评 PASS）；SL",
        "level": 4
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 SL-504 · 2027-01-01 · SL-DEV-071（#5105）待复核（attempt 2 受理+粗评 PASS）；SL",
        "level": 1,
        "rollback": false
      }
    ],
    "peak_level": 4,
    "last_judged_round": "回合 SL-504 · 2027-01-01 · SL-DEV-071（#5105）待复核（attempt 2 受理+粗评 PASS）；SL",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "SL-QA-171",
    "deliverables": [
      {
        "name": "复核报告-SL-QA-171-独立复核-SL-DEV-071-attempt2-测试质量.md",
        "mtime": "2027-01-01T15:13:33Z",
        "epoch": 1798816413.5607767,
        "prefix": "复核报告-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-SL-QA-171-独立复核-SL-DEV-071-attempt2-测试质量.md",
        "mtime": "2027-01-01T15:13:33Z",
        "epoch": 1798816413.5607767,
        "qa_order": "SL-QA-171",
        "order_timing": "ok",
        "order_file": "派单-SL-QA-171-独立复核-SL-DEV-071-attempt2-C1-zb_cnt_30d-IS检验执行-测试质量.md"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
