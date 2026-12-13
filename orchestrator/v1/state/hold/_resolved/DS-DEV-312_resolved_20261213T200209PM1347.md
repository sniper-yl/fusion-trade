# HOLD：DS-DEV-312（索引 #638）

- 时间：2026-12-13T11:18:48Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 结案(5) ≠ 台账证据级 1（末判回合：回合 PM-1341 · 2026-12-13 · DS-PM-002，DS-PM-003 立派并当回合执行结案（自动流转规则与打回回边表入）
- 读③ 索引「结案」但流转区无 交付-/裁定-/架构判定-DS-DEV-312*.md

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 638,
    "section": "DS",
    "status_raw": "**结案**",
    "status_word": "结案",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-DEV-312**（状态机骨架自动化·方案三：打回触发时由 advance 自动把索引状态写回「执行中」→ 开",
    "remark": "【PM-1340 暂缓登记·未派单】与现行护栏相抵，须用户明确授权并同批改护栏后才能派：`orchestrator/v1/safeio.py` 把索引列入骨架禁写黑名单、`state_map.py`「骨架不持状态权、不写索引 / 台账 / 流水」、05 §三「系统线任务表只由 PM 修改」。哪些事件算打回依赖 #636。原草稿已封存（同上目录）。【PM-1341 派单】骨架写回索引状态与流水（方案三·扩大版）：用户已授权骨架持写入权、不持判定权。新增受审计的写回通道，按纲领 01 §三 A 表各时机与四种回边落盘；safeio / state_map 护栏同批修订；三读一核「骨架写回领先台账」降为提醒；修回执顺序缺陷、受控六词自检的正则误判、K5 单测间歇失败。须在 DS-DEV-311 合入后开始；在独立 worktree 开发；测试只用夹具；台账永不由骨架写。R11 预取 DS-QA-287；收口预取 PM-1343。 【PM-1345 补账结案】骨架证据闸门对本批存量交付件机械拒绝（缺 `## Evidence Matrix` 表头），结案结论承 PM-1343/1344 会话与 QA-281~290 报告（PASS），按用户点名动作A手动写回，详见台账 PM-1345。",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-DEV-312",
    "rounds_mentioning": 2,
    "evidence_level": 1,
    "judged_rounds": [
      {
        "round": "回合 PM-1340 · 2026-12-13 · DS-DEV-304 受理与粗评不过，退回执行中（未照派单 R7 更正注记） · DS-",
        "level": 2
      },
      {
        "round": "回合 PM-1341 · 2026-12-13 · DS-PM-002，DS-PM-003 立派并当回合执行结案（自动流转规则与打回回边表入",
        "level": 5
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 PM-1340 · 2026-12-13 · DS-DEV-304 受理与粗评不过，退回执行中（未照派单 R7 更正注记） · DS-",
        "level": 0,
        "rollback": true
      },
      {
        "round": "回合 PM-1341 · 2026-12-13 · DS-PM-002，DS-PM-003 立派并当回合执行结案（自动流转规则与打回回边表入",
        "level": 1,
        "rollback": false
      }
    ],
    "peak_level": 5,
    "last_judged_round": "回合 PM-1341 · 2026-12-13 · DS-PM-002，DS-PM-003 立派并当回合执行结案（自动流转规则与打回回边表入",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-DEV-312",
    "deliverables": [],
    "reports": [
      {
        "name": "复核报告-DS-QA-289-独立复核-DS-DEV-312-骨架写回索引状态与流水-测试质量.md",
        "mtime": "2026-12-13T07:28:49Z",
        "epoch": 1797146929.947917,
        "qa_order": "DS-QA-289",
        "order_timing": "no_order_file"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
