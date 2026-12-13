# HOLD：DS-DEV-307（索引 #631）

- 时间：2026-12-13T11:18:47Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 结案(5) ≠ 台账证据级 4（末判回合：回合 QA-284 · 2026-12-13 · DS-QA-284 DS-DEV-307（板块 5 日动量表落地主仓）独立复核 PASS（）

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 631,
    "section": "DS",
    "status_raw": "**结案**",
    "status_word": "结案",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-DEV-307**（DS-DEV-297 补件：看板「板块 5 日动量」表落地主仓——接既有 /api/sec",
    "remark": "【PM-1339 返工立单】承接用户指令「1-4 立返工单」第 1 项与索引 #621 的现网实查注记：#621 登记结案，但该表代码从未落进主仓（HEAD L546-560 仍 `dataSource={[]}`、四列恒空），结案批提交 `9cdc661` 漏了该 hunk；`流转/DS-DEV-296-297-298.patch` L175-199 有现成改动可对照。范围=仅 `DashboardView.tsx` 该卡；不改后端；「趋势」「相位」后端未提供保持「—」不补造。判据 E1~E7 + 反例 R1~R5；与 #628 / #633 / #634 共用 `DashboardView.tsx` 不同区块，同一工作区须串行。证据 `流转/取证-PM-1338-现网留白实查-PM.md` ①；R11 预取 DS-QA-282；收口预取 PM-1343；pre_dispatch 放行。【PM-1340】交付件与台账 DEV-076 已到，**待 PM 受理**（本回合未亲跑，不作结论）。【PM-1343 受理·执行角色标识改测试质量】已受理，卡片进 test 态、QA 待办已投，由测试/质量会话依派单 E 项独立复核（板块 5 日动量表落地）。 【PM-1345 补账结案】骨架证据闸门对本批存量交付件机械拒绝（缺 `## Evidence Matrix` 表头），结案结论承 PM-1343/1344 会话与 QA-281~290 报告（PASS），按用户点名动作A手动写回，详见台账 PM-1345。",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-DEV-307",
    "rounds_mentioning": 5,
    "evidence_level": 4,
    "judged_rounds": [
      {
        "round": "回合 PM-1339 · 2026-12-13 · DS-DEV-307，DS-DEV-308，DS-DEV-309，DS-DEV-310 ",
        "level": 1
      },
      {
        "round": "回合 DEV-076 · 2026-12-13 · DS-DEV-307 交付（DS-DEV-297 补件·板块5日动量表落地主仓 · PA",
        "level": 2
      },
      {
        "round": "回合 PM-1340 · 2026-12-13 · DS-DEV-304 受理与粗评不过，退回执行中（未照派单 R7 更正注记） · DS-",
        "level": 2
      },
      {
        "round": "回合 PM-1343 · 2026-12-13 · DS-DEV-304 待复核 · DS-DEV-305 待复核 · DS-DEV-306",
        "level": 3
      },
      {
        "round": "回合 QA-284 · 2026-12-13 · DS-QA-284 DS-DEV-307（板块 5 日动量表落地主仓）独立复核 PASS（",
        "level": 4
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 PM-1339 · 2026-12-13 · DS-DEV-307，DS-DEV-308，DS-DEV-309，DS-DEV-310 ",
        "level": 1,
        "rollback": false
      },
      {
        "round": "回合 DEV-076 · 2026-12-13 · DS-DEV-307 交付（DS-DEV-297 补件·板块5日动量表落地主仓 · PA",
        "level": 2,
        "rollback": false
      },
      {
        "round": "回合 PM-1340 · 2026-12-13 · DS-DEV-304 受理与粗评不过，退回执行中（未照派单 R7 更正注记） · DS-",
        "level": 2,
        "rollback": true
      },
      {
        "round": "回合 PM-1343 · 2026-12-13 · DS-DEV-304 待复核 · DS-DEV-305 待复核 · DS-DEV-306",
        "level": 3,
        "rollback": false
      },
      {
        "round": "回合 QA-284 · 2026-12-13 · DS-QA-284 DS-DEV-307（板块 5 日动量表落地主仓）独立复核 PASS（",
        "level": 4,
        "rollback": false
      }
    ],
    "peak_level": 4,
    "last_judged_round": "回合 QA-284 · 2026-12-13 · DS-QA-284 DS-DEV-307（板块 5 日动量表落地主仓）独立复核 PASS（",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-DEV-307",
    "deliverables": [
      {
        "name": "交付-DS-DEV-307-DS-DEV-297补件-板块5日动量表落地主仓-开发.md",
        "mtime": "2026-12-12T19:35:47Z",
        "epoch": 1797104147.3840127,
        "prefix": "交付-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-DS-QA-284-独立复核-DS-DEV-307-板块5日动量表落地主仓-测试质量.md",
        "mtime": "2026-12-13T06:33:36Z",
        "epoch": 1797143616.9906683,
        "qa_order": "DS-QA-284",
        "order_timing": "no_order_file"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
