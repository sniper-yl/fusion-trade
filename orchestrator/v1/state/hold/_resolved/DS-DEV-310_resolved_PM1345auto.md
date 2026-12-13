# HOLD：DS-DEV-310（索引 #634）

- 时间：2026-12-13T11:18:48Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 结案(5) ≠ 台账证据级 4（末判回合：回合 QA-287 · 2026-12-13 · DS-QA-287 DS-DEV-310（板块资金流 TOP 接线与失实文案更正）独立复核）

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 634,
    "section": "DS",
    "status_raw": "**结案**",
    "status_word": "结案",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-DEV-310**（板块资金流 TOP 接线与失实文案更正：复用既有 /api/v2/sectorflow，删",
    "remark": "【PM-1339 返工立单】承接用户指令「1-4 立返工单」第 4 项：该卡 6 行恒空且 Note 写「库内无表」，而库内 `moneyflow_sector` 有 4,234 行；同页「板块资金流」视图已在用 `/api/v2/sectorflow`（按行业聚合个股主力净流入），本卡复用同源端点，保证同页两处数字一致。范围=仅 `DashboardView.tsx` 该卡；不改后端；`moneyflow_sector` 表的出口另立单，不在本单。注意 `api.ts` 类型声明字段名与后端实际返回不符，按实际字段取值。判据 E1~E6 + 反例 R1~R5；与 #628 / #631 / #633 共用 `DashboardView.tsx`，同一工作区须串行。证据同上 ④；R11 预取 DS-QA-285；收口预取 PM-1346；pre_dispatch 放行。【PM-1343 受理·执行角色标识改测试质量】已受理，卡片进 test 态、QA 待办已投，由测试/质量会话依派单 E 项独立复核（板块资金流 TOP）。 【PM-1345 补账结案】骨架证据闸门对本批存量交付件机械拒绝（缺 `## Evidence Matrix` 表头），结案结论承 PM-1343/1344 会话与 QA-281~290 报告（PASS），按用户点名动作A手动写回，详见台账 PM-1345。",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-DEV-310",
    "rounds_mentioning": 7,
    "evidence_level": 4,
    "judged_rounds": [
      {
        "round": "回合 PM-1339 · 2026-12-13 · DS-DEV-307，DS-DEV-308，DS-DEV-309，DS-DEV-310 ",
        "level": 1
      },
      {
        "round": "回合 DEV-079 · 2026-12-13 · DS-DEV-310 交付（板块资金流 TOP 接线与失实文案更正 · PASS_WIT",
        "level": 2
      },
      {
        "round": "回合 PM-1343 · 2026-12-13 · DS-DEV-304 待复核 · DS-DEV-305 待复核 · DS-DEV-306",
        "level": 3
      },
      {
        "round": "回合 QA-287 · 2026-12-13 · DS-QA-287 DS-DEV-310（板块资金流 TOP 接线与失实文案更正）独立复核",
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
        "round": "回合 DEV-079 · 2026-12-13 · DS-DEV-310 交付（板块资金流 TOP 接线与失实文案更正 · PASS_WIT",
        "level": 2,
        "rollback": false
      },
      {
        "round": "回合 PM-1343 · 2026-12-13 · DS-DEV-304 待复核 · DS-DEV-305 待复核 · DS-DEV-306",
        "level": 3,
        "rollback": false
      },
      {
        "round": "回合 QA-287 · 2026-12-13 · DS-QA-287 DS-DEV-310（板块资金流 TOP 接线与失实文案更正）独立复核",
        "level": 4,
        "rollback": false
      }
    ],
    "peak_level": 4,
    "last_judged_round": "回合 QA-287 · 2026-12-13 · DS-QA-287 DS-DEV-310（板块资金流 TOP 接线与失实文案更正）独立复核",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-DEV-310",
    "deliverables": [
      {
        "name": "交付-DS-DEV-310-板块资金流TOP接线与失实文案更正-开发.md",
        "mtime": "2026-12-12T20:01:04Z",
        "epoch": 1797105664.259685,
        "prefix": "交付-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-DS-QA-287-独立复核-DS-DEV-310-板块资金流TOP接线与失实文案更正-测试质量.md",
        "mtime": "2026-12-13T06:33:37Z",
        "epoch": 1797143617.3276553,
        "qa_order": "DS-QA-287",
        "order_timing": "no_order_file"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
