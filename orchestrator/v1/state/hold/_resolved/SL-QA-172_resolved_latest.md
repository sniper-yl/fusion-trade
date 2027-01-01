# HOLD：SL-QA-172（索引 #5109）

- 时间：2027-01-01T19:16:47Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 结案(5) ≠ 台账证据级 1（末判回合：回合 SL-507 · 2027-01-02 · SL-DEV-072（#5108）受理+粗评 PASS；R11 SL-QA-172（#51）

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 5109,
    "section": "SL",
    "status_raw": "**结案**",
    "status_word": "结案",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**SL-QA-172**（策略线·独立复核 SL-DEV-072 C-2 dzjy_inst_net_30d IS 检",
    "remark": "守门人 2027-01-02 SL-507 派 R11（SL-DEV-072 受理+粗评 PASS 后另取号；`派单-SL-QA-172-…-测试质量.md` 8,578 B / MD5 `24c0be92…`；判据 6 全阻塞 A1–A6 + 合规 B1–B4 + 非阻塞 R1–R3；G-4 8/8、criteria/conflict/pre_dispatch 全 PASS；纯只读、不占 dev 通道；票 SL-QA-172.1；预取结案号 SL-508）",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "SL-QA-172",
    "rounds_mentioning": 3,
    "evidence_level": 1,
    "judged_rounds": [
      {
        "round": "回合 SL-507 · 2027-01-02 · SL-DEV-072（#5108）受理+粗评 PASS；R11 SL-QA-172（#51",
        "level": 3
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 SL-507 · 2027-01-02 · SL-DEV-072（#5108）受理+粗评 PASS；R11 SL-QA-172（#51",
        "level": 1,
        "rollback": false
      }
    ],
    "peak_level": 3,
    "last_judged_round": "回合 SL-507 · 2027-01-02 · SL-DEV-072（#5108）受理+粗评 PASS；R11 SL-QA-172（#51",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "SL-QA-172",
    "deliverables": [
      {
        "name": "复核报告-SL-QA-172-独立复核-SL-DEV-072-C2-dzjy_inst_net_30d-IS检验执行-测试质量.md",
        "mtime": "2027-01-01T19:00:02Z",
        "epoch": 1798830002.8053377,
        "prefix": "复核报告-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-SL-QA-172-独立复核-SL-DEV-072-C2-dzjy_inst_net_30d-IS检验执行-测试质量.md",
        "mtime": "2027-01-01T19:00:02Z",
        "epoch": 1798830002.8053377,
        "qa_order": "SL-QA-172",
        "order_timing": "ok",
        "order_file": "派单-SL-QA-172-独立复核-SL-DEV-072-C2-dzjy_inst_net_30d-IS检验执行-测试质量.md"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
