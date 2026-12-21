# HOLD：DS-DEV-340（索引 #666）

- 时间：2026-12-17T06:00:18Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 结案(5) ≠ 台账证据级 4（末判回合：回合 PM-1436 · 2026-12-17 · DS-DEV-340 复核通过（QA-317 复核 PASS））

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 666,
    "section": "DS",
    "status_raw": "**结案**",
    "status_word": "结案",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-DEV-340**（wakeup 角色路由修复：`resolve_role` 仅按卡片状态目录 STATE_R",
    "remark": "【PM-1432 派单】用户 2026-12-17 点名「没见到一例从派单到结案完整闭环的自动流转」；PM 实测定位：DS-DE-296 卡片 `role=DE`、`advance` 已正确写 `sessions/de/PENDING_DS-DE-296.md`，但 `wakeup.jsonl` 中 22 条 DS-DE-296 投递全为 `role=dev`、零 `role=de`，DE 会话从未被真实唤醒；根因=`wakeup.resolve_role` 用 `STATE_ROLE[card_state]` 忽略卡片 `role`，与 `v1bridge.expected_role` 分歧；修复=`check/dev` 阶段取卡片 `role` 小写（DE→de、AR→ar、QA→qa、DEV→dev），`test`→qa、`pm-review/test-review`→pm 不变；补回归测试 `test_role_routed_from_card_role_not_state_dir`；R11 预取 DS-QA-317；派单 `流转/派单-DS-DEV-340-wakeup角色路由按卡片role解析-开发.md`；【PM-1432】骨架 create → advance → wakeup 实测投递 de/dev 角色 【PM-1433 恢复+同步（本会话）：12:24 误 checkout 回退两行后按 hold 快照与台账重建；索引 status 由 已派发 改为 执行中，与台账证据级 2（DEV-088 \"交付\"）对齐；drift hold 解除，三读 ok】 【PM-1435 收口：QA-317 复核 PASS；来源如实标注——dev 自动执行有效，QA 阶段报告系 PM 代整理（pointer_for stage-blind 致 QA 会话只收到 dev 派单并拒绝）；索引 待复核→复核通过，与台账证据级 4 对齐；真全自动闭环仍待新单验证】",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-DEV-340",
    "rounds_mentioning": 8,
    "evidence_level": 4,
    "judged_rounds": [
      {
        "round": "回合 PM-1432",
        "level": 1
      },
      {
        "round": "回合 DEV-088 · 2026-12-17 · DS-DEV-340 交付 · wakeup 角色路由修复（按卡片 role 解析）",
        "level": 2
      },
      {
        "round": "回合 PM-1434 · 2026-12-17 · DS-DEV-340 PM 受理/粗评/派 R11（待复核）",
        "level": 3
      },
      {
        "round": "回合 PM-1435 · 2026-12-17 · DS-DEV-340 QA-317 结论收口（来源如实标注）",
        "level": 4
      },
      {
        "round": "回合 PM-1436 · 2026-12-17 · DS-DEV-340 复核通过（QA-317 复核 PASS）",
        "level": 4
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 PM-1432",
        "level": 1,
        "rollback": false
      },
      {
        "round": "回合 DEV-088 · 2026-12-17 · DS-DEV-340 交付 · wakeup 角色路由修复（按卡片 role 解析）",
        "level": 2,
        "rollback": false
      },
      {
        "round": "回合 PM-1434 · 2026-12-17 · DS-DEV-340 PM 受理/粗评/派 R11（待复核）",
        "level": 3,
        "rollback": false
      },
      {
        "round": "回合 PM-1435 · 2026-12-17 · DS-DEV-340 QA-317 结论收口（来源如实标注）",
        "level": 4,
        "rollback": false
      },
      {
        "round": "回合 PM-1436 · 2026-12-17 · DS-DEV-340 复核通过（QA-317 复核 PASS）",
        "level": 4,
        "rollback": false
      }
    ],
    "peak_level": 4,
    "last_judged_round": "回合 PM-1436 · 2026-12-17 · DS-DEV-340 复核通过（QA-317 复核 PASS）",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-DEV-340",
    "deliverables": [
      {
        "name": "交付-DS-DEV-340-wakeup角色路由按卡片role解析-开发.md",
        "mtime": "2026-12-17T05:45:08Z",
        "epoch": 1797486308.1305418,
        "prefix": "交付-"
      },
      {
        "name": "交付-DS-DEV-340-wakeup角色路由修复-开发.md",
        "mtime": "2026-12-17T05:56:54Z",
        "epoch": 1797487014.5167837,
        "prefix": "交付-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-DS-QA-317-独立复核-DS-DEV-340-测试质量.md",
        "mtime": "2026-12-17T05:53:35Z",
        "epoch": 1797486815.560303,
        "qa_order": "DS-QA-317",
        "order_timing": "no_order_file"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
