# HOLD：DS-DEV-308（索引 #632）

- 时间：2026-12-13T11:18:47Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 结案(5) ≠ 台账证据级 4（末判回合：回合 QA-285 · 2026-12-13 · DS-QA-285 DS-DEV-308（因子表现表返工）独立复核 PASS（测试/质量））

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 632,
    "section": "DS",
    "status_raw": "**结案**",
    "status_word": "结案",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-DEV-308**（因子表现表返工：数据源改为按因子聚合的只读端点 + 研究结论列按裁决放开显示 + 口径照实",
    "remark": "【PM-1339 返工立单】承接用户指令「1-4 立返工单」第 2 项、索引 #622 的现网实查注记，以及用户同日裁决「UI 上的展示不影响策略线 gate 判定，可以放开」：#622 接线已在主仓，但 `WatchView.tsx` L90 取数条件在页面全新加载时为空、不发请求，现网整表空态；`/api/panorama` 按单只标的取数，不适配按因子排列的榜单。范围=`server.py` 新增 1 个只读端点（每因子最新一条截面口径记录，口径见派单 §一，参考 SQL 已由 PM 试跑）+ `api.ts` + `WatchView.tsx` 因子表现卡与明细抽屉。库内无按日序列（26 个因子的截面记录里仅 3 行有窗口日期），卡片「滚动 60 日」文案须照实改；列名列序不变。判据 E1~E7 + 反例 R1~R6；与 #628 / #629 共用 `WatchView.tsx` 不同区块，同一工作区须串行。证据同上 ②；R11 预取 DS-QA-283；收口预取 PM-1344；pre_dispatch 放行。【PM-1343 受理·执行角色标识改测试质量】已受理，卡片进 test 态、QA 待办已投，由测试/质量会话依派单 E 项独立复核（因子表现表返工，只读端点 /api/factors/performance）。 【PM-1345 补账结案】骨架证据闸门对本批存量交付件机械拒绝（缺 `## Evidence Matrix` 表头），结案结论承 PM-1343/1344 会话与 QA-281~290 报告（PASS），按用户点名动作A手动写回，详见台账 PM-1345。",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-DEV-308",
    "rounds_mentioning": 6,
    "evidence_level": 4,
    "judged_rounds": [
      {
        "round": "回合 PM-1339 · 2026-12-13 · DS-DEV-307，DS-DEV-308，DS-DEV-309，DS-DEV-310 ",
        "level": 1
      },
      {
        "round": "回合 DEV-077 · 2026-12-13 · DS-DEV-308 交付（因子表现表返工·按因子聚合 + 研究结论列放开 · PASS",
        "level": 2
      },
      {
        "round": "回合 PM-1343 · 2026-12-13 · DS-DEV-304 待复核 · DS-DEV-305 待复核 · DS-DEV-306",
        "level": 3
      },
      {
        "round": "回合 QA-285 · 2026-12-13 · DS-QA-285 DS-DEV-308（因子表现表返工）独立复核 PASS（测试/质量）",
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
        "round": "回合 DEV-077 · 2026-12-13 · DS-DEV-308 交付（因子表现表返工·按因子聚合 + 研究结论列放开 · PASS",
        "level": 2,
        "rollback": false
      },
      {
        "round": "回合 PM-1343 · 2026-12-13 · DS-DEV-304 待复核 · DS-DEV-305 待复核 · DS-DEV-306",
        "level": 3,
        "rollback": false
      },
      {
        "round": "回合 QA-285 · 2026-12-13 · DS-QA-285 DS-DEV-308（因子表现表返工）独立复核 PASS（测试/质量）",
        "level": 4,
        "rollback": false
      }
    ],
    "peak_level": 4,
    "last_judged_round": "回合 QA-285 · 2026-12-13 · DS-QA-285 DS-DEV-308（因子表现表返工）独立复核 PASS（测试/质量）",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-DEV-308",
    "deliverables": [
      {
        "name": "交付-DS-DEV-308-因子表现表返工-开发.md",
        "mtime": "2026-12-12T20:13:05Z",
        "epoch": 1797106385.9238677,
        "prefix": "交付-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-DS-QA-285-独立复核-DS-DEV-308-因子表现表返工-测试质量.md",
        "mtime": "2026-12-13T06:33:37Z",
        "epoch": 1797143617.1006641,
        "qa_order": "DS-QA-285",
        "order_timing": "no_order_file"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
