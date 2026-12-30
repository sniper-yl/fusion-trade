# HOLD：SL-QA-163（索引 #5092）

- 时间：2026-12-30T08:15:05Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 待复核(3) ≠ 台账证据级 1（末判回合：回合 SL-450 · 2026-12-30 · SL-AR-043 粗评 PASS 进待复核、SL-QA-163 立项已派发（守门人））

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 5092,
    "section": "SL",
    "status_raw": "**待复核**",
    "status_word": "待复核",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**SL-QA-163**（测试/质量·独立复核 SL-AR-043 SL3 止血二次补交不达标止损与口径裁定，R11）",
    "remark": "守门人 2026-12-30 SL-450 派单（R11 适用：判据/门槛实质裁定；粗评 PASS 后另取号，非沿用 #5090）；`派单-SL-QA-163-独立复核-SL-AR-043-SL3止血二次补交不达标止损与口径裁定-测试质量.md`（9,064 B / MD5 `d0a9b061467dbc3969e2d88d3814b7bc`），G-4 6/6 PASS、SYS-10 conflict PASS、pre_dispatch_check PASS；纯只读复核（不写库/不改码/不耗试验格），必核 9 条含 E 表指纹复算、闸 3 事实链抽验、生产只读核查、五重过滤契约自洽、键名与写库契约、与 SL-AR-042 衔接、承接路径与独立性声明；票 SL-QA-163.1（qa/check/P0）。 【SL-451 复核报告到账·待复核】QA 15:20 一次 seal 交付 `复核报告-SL-QA-163-独立复核-SL-AR-043-SL3止血二次补交不达标止损与口径裁定-测试质量.md`（9,073 B / MD5 `5baf483f4f1349fe03affd473db581ec`，晚于派单）；首次 advance 因报告仅在 outbox 未导出致 rejected_no_artifact，报告导出至流转根后原样重投已盖章回执（MD5 同源）收下并归档回执；受理/粗评/R11 签毕进结案评审，结论 PASS_WITH_CAVEAT（8 项必核全过，caveat=因子库未准入预期中间态 D-9）。",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "SL-QA-163",
    "rounds_mentioning": 1,
    "evidence_level": 1,
    "judged_rounds": [
      {
        "round": "回合 SL-450 · 2026-12-30 · SL-AR-043 粗评 PASS 进待复核、SL-QA-163 立项已派发（守门人）",
        "level": 3
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 SL-450 · 2026-12-30 · SL-AR-043 粗评 PASS 进待复核、SL-QA-163 立项已派发（守门人）",
        "level": 1,
        "rollback": false
      }
    ],
    "peak_level": 3,
    "last_judged_round": "回合 SL-450 · 2026-12-30 · SL-AR-043 粗评 PASS 进待复核、SL-QA-163 立项已派发（守门人）",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "SL-QA-163",
    "deliverables": [
      {
        "name": "复核报告-SL-QA-163-独立复核-SL-AR-043-SL3止血二次补交不达标止损与口径裁定-测试质量.md",
        "mtime": "2026-12-30T07:19:38Z",
        "epoch": 1798615178.8362877,
        "prefix": "复核报告-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-SL-QA-163-独立复核-SL-AR-043-SL3止血二次补交不达标止损与口径裁定-测试质量.md",
        "mtime": "2026-12-30T07:19:38Z",
        "epoch": 1798615178.8362877,
        "qa_order": "SL-QA-163",
        "order_timing": "ok",
        "order_file": "派单-SL-QA-163-独立复核-SL-AR-043-SL3止血二次补交不达标止损与口径裁定-测试质量.md"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
