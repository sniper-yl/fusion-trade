# HOLD：DS-QA-336（索引 #687）

- 时间：2026-12-22T12:40:02Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 已派发(1) ≠ 台账证据级 4（末判回合：回合 QA-340 · 2026-12-22 · DS-QA-336 R11 独立复核 DS-DEV-355（bridge 出库 + 派单 ）

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 687,
    "section": "DS",
    "status_raw": "**已派发**",
    "status_word": "已派发",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-QA-336**（PM 派·系统线 R11 独立复核 DS-DEV-355：自流转收尾卫生 ① `state/",
    "remark": "【PM-1534 派单】复核对象 **#686 DS-DEV-355**（粗评 PM-1534 PASS，非独立复核）；预取号沿用派单 §十②（#683/#685 未物化，本单按 #687 物化）；交付件 `流转/交付-DS-DEV-355-…开发.md`（MD5 `c65b29f5…`）、patch `流转/patch-DS-DEV-355-…开发.patch`（1854 行 / 233,891B / MD5 `4cba5143…`，20 文件 = 17D+3M）、回执 `orchestrator/v1/state/receipts/DONE_DS-DEV-355_20261222101503.md`；判据 B1–B6 见派单件；台账 PM-1534。",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-QA-336",
    "rounds_mentioning": 7,
    "evidence_level": 4,
    "judged_rounds": [
      {
        "round": "回合 · PM-1534 · 2026-12-22 · DS-DEV-355（#686）待复核；受理检查 + 粗评 PASS；DS-QA-3",
        "level": 4
      },
      {
        "round": "回合 QA-340 · 2026-12-22 · DS-QA-336 R11 独立复核 DS-DEV-355（bridge 出库 + 派单 ",
        "level": 4
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 · PM-1534 · 2026-12-22 · DS-DEV-355（#686）待复核；受理检查 + 粗评 PASS；DS-QA-3",
        "level": 1,
        "rollback": false
      },
      {
        "round": "回合 QA-340 · 2026-12-22 · DS-QA-336 R11 独立复核 DS-DEV-355（bridge 出库 + 派单 ",
        "level": 4,
        "rollback": false
      }
    ],
    "peak_level": 4,
    "last_judged_round": "回合 QA-340 · 2026-12-22 · DS-QA-336 R11 独立复核 DS-DEV-355（bridge 出库 + 派单 ",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-QA-336",
    "deliverables": [],
    "reports": [
      {
        "name": "复核报告-DS-QA-336-独立复核-DS-DEV-355自流转收尾卫生-测试质量.md",
        "mtime": "2026-12-22T12:37:37Z",
        "epoch": 1797943057.338113,
        "qa_order": "DS-QA-336",
        "order_timing": "ok",
        "order_file": "派单-DS-QA-336-独立复核-DS-DEV-355自流转收尾卫生-测试质量.md"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
