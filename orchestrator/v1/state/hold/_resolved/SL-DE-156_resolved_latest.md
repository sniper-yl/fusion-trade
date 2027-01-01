# HOLD：SL-DE-156（索引 #5110）

- 时间：2027-01-01T21:56:40Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 结案(5) ≠ 台账证据级 1（末判回合：回合 SL-509 · 2027-01-02 · SL-NEXT-SL4 批准派发：SL-DE-156（#5110）SL-4 席位轴构造 +）

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 5110,
    "section": "SL",
    "status_raw": "**结案**",
    "status_word": "结案",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**SL-DE-156**（策略线·SL-4 龙虎榜席位轴构造（批次 SL2-SL4-01：145 回补席位史 2005",
    "remark": "守门人 2027-01-02 SL-509 派发（用户批准 SL-NEXT-SL4、前置 SL-DEV-072 已结案 SL-508；预注册冻结件 `预注册-SL4-lhb席位轴冻结-守门人.md` 10,471 B / MD5 `f8e2c316…` + 名册 `附件-SL4-lhb席位轴预注册名册-守门人.json` 2,000 B / MD5 `566d9c56…`；派单件 `派单-SL-DE-156-SL4席位轴构造-数据工程.md` 11,789 B / MD5 `df941a3b…`；criteria 6/6、conflict、pre_dispatch 全 PASS；A1–A6 全阻塞 + 非阻塞 R1–R3；零写库；R11 适用、受理粗评后另取 SL-QA 号；交付后 SL-DEV-073 接管线执行）",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "SL-DE-156",
    "rounds_mentioning": 2,
    "evidence_level": 1,
    "judged_rounds": [
      {
        "round": "回合 SL-509 · 2027-01-02 · SL-NEXT-SL4 批准派发：SL-DE-156（#5110）SL-4 席位轴构造 +",
        "level": 1
      },
      {
        "round": "回合 SL-510 · 2027-01-02 · SL-DE-156（#5110）受理+粗评 PASS + SL-QA-173（#5112）",
        "level": 3
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 SL-509 · 2027-01-02 · SL-NEXT-SL4 批准派发：SL-DE-156（#5110）SL-4 席位轴构造 +",
        "level": 1,
        "rollback": false
      }
    ],
    "peak_level": 3,
    "last_judged_round": "回合 SL-509 · 2027-01-02 · SL-NEXT-SL4 批准派发：SL-DE-156（#5110）SL-4 席位轴构造 +",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "SL-DE-156",
    "deliverables": [
      {
        "name": "交付-SL-DE-156-SL4席位轴构造-数据工程.md",
        "mtime": "2027-01-01T20:57:34Z",
        "epoch": 1798837054.2554176,
        "prefix": "交付-"
      },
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
