# HOLD：SL-QA-173（索引 #5112）

- 时间：2027-01-01T21:56:48Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 结案(5) ≠ 台账证据级 1（末判回合：回合 SL-510 · 2027-01-02 · SL-DE-156（#5110）受理+粗评 PASS + SL-QA-173（#5112））

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 5112,
    "section": "SL",
    "status_raw": "**结案**",
    "status_word": "结案",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**SL-QA-173**（策略线·独立复核 SL-DE-156 SL-4 席位轴构造（R11：预注册 SL2-SL4-",
    "remark": "守门人 2027-01-02 SL-510 派 R11（SL-DE-156 受理+粗评 PASS 后另取号；`派单-SL-QA-173-…-测试质量.md` 6,094 B / MD5 `c5ccfeaa…`；判据 6 全阻塞 A1–A6 + 非阻塞 R1–R3；G-4 7/7、criteria/conflict/pre_dispatch 全 PASS；纯只读、不占 dev 通道；预取结案号 SL-511）",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "SL-QA-173",
    "rounds_mentioning": 1,
    "evidence_level": 1,
    "judged_rounds": [
      {
        "round": "回合 SL-510 · 2027-01-02 · SL-DE-156（#5110）受理+粗评 PASS + SL-QA-173（#5112）",
        "level": 3
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 SL-510 · 2027-01-02 · SL-DE-156（#5110）受理+粗评 PASS + SL-QA-173（#5112）",
        "level": 1,
        "rollback": false
      }
    ],
    "peak_level": 3,
    "last_judged_round": "回合 SL-510 · 2027-01-02 · SL-DE-156（#5110）受理+粗评 PASS + SL-QA-173（#5112）",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "SL-QA-173",
    "deliverables": [
      {
        "name": "复核报告-SL-QA-173-独立复核-SL-DE-156-SL4席位轴构造-测试质量.md",
        "mtime": "2027-01-01T21:40:23Z",
        "epoch": 1798839623.820459,
        "prefix": "复核报告-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-SL-QA-173-独立复核-SL-DE-156-SL4席位轴构造-测试质量.md",
        "mtime": "2027-01-01T21:40:23Z",
        "epoch": 1798839623.820459,
        "qa_order": "SL-QA-173",
        "order_timing": "ok",
        "order_file": "派单-SL-QA-173-独立复核-SL-DE-156-SL4席位轴构造-测试质量.md"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
