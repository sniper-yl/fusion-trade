# HOLD：DS-DE-271（索引 #556）

- 时间：2026-12-08T06:28:21Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 索引态倒退：当前 done（结案）vs 索引「复核通过」——视为漂移，停单

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 556,
    "section": "DS",
    "status_raw": "**复核通过**",
    "status_word": "复核通过",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-DE-271**（东财 datacenter 主源切换 + 四日缺口回补 → 数据工程）",
    "remark": "【PM-1007 状态同步】PM-1002 结案｜【PM-995 派】push2his IP 级拉黑判死；datacenter-web RPT_DMSK_TS_FUNDFLOW 双出口可达+对拍精确一致；CSV 28,319 行入库 source=eastmoney_dc（北交所按 universe 过滤）；采集链改 DC 主→新浪备→THS 兜底；push2his 降级注释路径 · 【QA-203 复核通过】【PM-1140 状态回退】状态回退（PM-1140）：台账最高结论止于复核通过（QA-202/203），结案回合待批量收口",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-DE-271",
    "rounds_mentioning": 16,
    "evidence_level": 4,
    "judged_rounds": [
      {
        "round": "回合 PM-995 · 2026-12-05 · DS-DE-271 派发（DC 主源切换）",
        "level": 1
      },
      {
        "round": "回合 DE-281 · 2026-12-05 · DS-DE-271 交付（东财 datacenter 主源切换 + 四日缺口回补）",
        "level": 2
      },
      {
        "round": "回合 PM-995 · 2026-12-05 · DS-DE-271 派发（DC 主源切换）",
        "level": 1
      },
      {
        "round": "回合 DE-281 · 2026-12-05 · DS-DE-271 交付（东财 datacenter 主源切换 + 四日缺口回补）",
        "level": 2
      },
      {
        "round": "回合 QA-203 · 2026-12-05 · DS-QA-203 DS-DE-271（DC 主源切换+PK 迁移）独立复核 PASS_W",
        "level": 4
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 PM-995 · 2026-12-05 · DS-DE-271 派发（DC 主源切换）",
        "level": 1
      },
      {
        "round": "回合 DE-281 · 2026-12-05 · DS-DE-271 交付（东财 datacenter 主源切换 + 四日缺口回补）",
        "level": 2
      },
      {
        "round": "回合 PM-995 · 2026-12-05 · DS-DE-271 派发（DC 主源切换）",
        "level": 1
      },
      {
        "round": "回合 DE-281 · 2026-12-05 · DS-DE-271 交付（东财 datacenter 主源切换 + 四日缺口回补）",
        "level": 2
      },
      {
        "round": "回合 QA-203 · 2026-12-05 · DS-QA-203 DS-DE-271（DC 主源切换+PK 迁移）独立复核 PASS_W",
        "level": 4
      }
    ],
    "peak_level": 4,
    "last_judged_round": "回合 QA-203 · 2026-12-05 · DS-QA-203 DS-DE-271（DC 主源切换+PK 迁移）独立复核 PASS_W",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-DE-271",
    "deliverables": [
      {
        "name": "交付-DS-DE-271-东财datacenter主源切换与四日缺口回补-数据工程.md",
        "mtime": "2026-12-05T06:39:53Z",
        "epoch": 1796452793.481434,
        "prefix": "交付-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-DS-QA-203-独立复核-DS-DE-271-DC主源切换与PK迁移-测试质量.md",
        "mtime": "2026-12-05T07:10:18Z",
        "epoch": 1796454618.0553017,
        "qa_order": "DS-QA-203",
        "order_timing": "no_order_file"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
