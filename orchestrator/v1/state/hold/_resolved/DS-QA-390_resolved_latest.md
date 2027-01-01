# HOLD：DS-QA-390（索引 #788）

- 时间：2027-01-01T13:16:28Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 结案(5) ≠ 台账证据级 1（末判回合：回合 PM-1823 · 2027-01-01 · DS-DEV-747（#787）待复核（索引补正） · DS-QA-390（#788）证）

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 788,
    "section": "DS",
    "status_raw": "**结案**",
    "status_word": "结案",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-QA-390**（PM 派·系统线 R11 独立复核 DS-DEV-747（#787）常驻投递可行动性 att",
    "remark": "PM-1822 受理+粗评 PASS（亲跑 10 固定名全 rc=0、全文件 11 passed、A5 3 failed 同基线）后派发（2027-01-01）；派单件 派单-DS-QA-390-R11独立复核-DS-DEV-747-常驻投递可行动性-返工3-测试质量.md；2027-01-01 20:2x 补登记索引行对齐 drift（原 PM 写回未完成）；判据注记：结案签字归属新规（05 §十五.10）已改 close 卡可行动，R11 按新规核；PM-1825 受理+粗评 PASS_WITH_CAVEAT（报告 17,716 B / MD5 e1bea5ff，C1–C10/R1–R3 全过；PM 亲跑 E1–E7：patch 复算/10 固定名/11 passed/A5 同 3 既有失败/A6 §十五 零写入；caveat：C10 描述「15 行/E1–E14」实际 13 行、C8 pm_items 随 PM 卡态变化）",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-QA-390",
    "rounds_mentioning": 3,
    "evidence_level": 1,
    "judged_rounds": [
      {
        "round": "回合 PM-1823 · 2027-01-01 · DS-DEV-747（#787）待复核（索引补正） · DS-QA-390（#788）证",
        "level": 5
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 PM-1823 · 2027-01-01 · DS-DEV-747（#787）待复核（索引补正） · DS-QA-390（#788）证",
        "level": 1,
        "rollback": true
      }
    ],
    "peak_level": 5,
    "last_judged_round": "回合 PM-1823 · 2027-01-01 · DS-DEV-747（#787）待复核（索引补正） · DS-QA-390（#788）证",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-QA-390",
    "deliverables": [
      {
        "name": "复核报告-DS-QA-390-R11独立复核-DS-DEV-747-常驻投递可行动性-返工3-测试质量.md",
        "mtime": "2027-01-01T12:57:41Z",
        "epoch": 1798808261.9833815,
        "prefix": "复核报告-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-DS-QA-390-R11独立复核-DS-DEV-747-常驻投递可行动性-返工3-测试质量.md",
        "mtime": "2027-01-01T12:57:41Z",
        "epoch": 1798808261.9833815,
        "qa_order": "DS-QA-390",
        "order_timing": "ok",
        "order_file": "派单-DS-QA-390-R11独立复核-DS-DEV-747-常驻投递可行动性-返工3-测试质量.md"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
