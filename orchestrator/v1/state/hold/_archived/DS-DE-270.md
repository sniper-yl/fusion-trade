# HOLD：DS-DE-270（索引 #555）

- 时间：2026-12-08T06:28:21Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 索引态倒退：当前 done（结案）vs 索引「复核通过」——视为漂移，停单

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 555,
    "section": "DS",
    "status_raw": "**复核通过**",
    "status_word": "复核通过",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-DE-270**（新浪 CSV 回补入库 11-30~12-04 + E2 对拍补做 + 影子链路线裁定 → ",
    "remark": "【PM-1007 状态同步】PM-1002 结案｜【PM-994 派】26,095 行 CSV（md5 已核）入库 source=sina、12-04 与 THS 去重并存、E2 对拍（11-27 东财×新浪）出升源量化依据、通达信路线周一复测后定案【PM-1140 状态回退】状态回退（PM-1140）：台账最高结论止于复核通过（QA-202/203），结案回合待批量收口",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-DE-270",
    "rounds_mentioning": 25,
    "evidence_level": 4,
    "judged_rounds": [
      {
        "round": "回合 PM-994 · 2026-12-05 · DS-DE-270 派发（新浪 CSV 回补+E2 对拍+路线裁定）",
        "level": 1
      },
      {
        "round": "回合 DE-280 · 2026-12-05 · DS-DE-270（新浪 CSV 回补入库 + E2 对拍补做 + 路线裁定登记）",
        "level": 2
      },
      {
        "round": "回合 PM-998 · 2026-12-05 · DS-DE-267 结案 + DS-DE-270 受理",
        "level": 5
      },
      {
        "round": "回合 PM-994 · 2026-12-05 · DS-DE-270 派发（新浪 CSV 回补+E2 对拍+路线裁定）",
        "level": 1
      },
      {
        "round": "回合 DE-280 · 2026-12-05 · DS-DE-270（新浪 CSV 回补入库 + E2 对拍补做 + 路线裁定登记）",
        "level": 2
      },
      {
        "round": "回合 PM-998 · 2026-12-05 · DS-DE-267 结案 + DS-DE-270 受理",
        "level": 5
      },
      {
        "round": "回合 QA-202 · 2026-12-05 · DS-QA-202 DS-DE-270（新浪 CSV 回补+E2 对拍）独立复核 PASS",
        "level": 4
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 PM-994 · 2026-12-05 · DS-DE-270 派发（新浪 CSV 回补+E2 对拍+路线裁定）",
        "level": 1
      },
      {
        "round": "回合 DE-280 · 2026-12-05 · DS-DE-270（新浪 CSV 回补入库 + E2 对拍补做 + 路线裁定登记）",
        "level": 2
      },
      {
        "round": "回合 PM-994 · 2026-12-05 · DS-DE-270 派发（新浪 CSV 回补+E2 对拍+路线裁定）",
        "level": 1
      },
      {
        "round": "回合 DE-280 · 2026-12-05 · DS-DE-270（新浪 CSV 回补入库 + E2 对拍补做 + 路线裁定登记）",
        "level": 2
      },
      {
        "round": "回合 QA-202 · 2026-12-05 · DS-QA-202 DS-DE-270（新浪 CSV 回补+E2 对拍）独立复核 PASS",
        "level": 4
      }
    ],
    "peak_level": 5,
    "last_judged_round": "回合 QA-202 · 2026-12-05 · DS-QA-202 DS-DE-270（新浪 CSV 回补+E2 对拍）独立复核 PASS",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-DE-270",
    "deliverables": [
      {
        "name": "交付-DS-DE-270-新浪CSV回补与E2对拍-数据工程.md",
        "mtime": "2026-12-05T09:45:13Z",
        "epoch": 1796463913.1111155,
        "prefix": "交付-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-DS-QA-202-独立复核-DS-DE-270-新浪CSV回补与E2对拍-测试质量.md",
        "mtime": "2026-12-05T09:43:52Z",
        "epoch": 1796463832.2278044,
        "qa_order": "DS-QA-202",
        "order_timing": "no_order_file"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
