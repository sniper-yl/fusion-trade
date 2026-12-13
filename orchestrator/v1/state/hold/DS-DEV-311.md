# HOLD：DS-DEV-311（索引 #637）

- 时间：2026-12-13T11:18:48Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 结案(5) ≠ 台账证据级 1（末判回合：回合 PM-1341 · 2026-12-13 · DS-PM-002，DS-PM-003 立派并当回合执行结案（自动流转规则与打回回边表入）
- 读③ 索引「结案」但流转区无 交付-/裁定-/架构判定-DS-DEV-311*.md

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 637,
    "section": "DS",
    "status_raw": "**结案**",
    "status_word": "结案",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-DEV-311**（状态机骨架自动化·方案二：sign_gate `--back-to` 白名单——仅允许回边",
    "remark": "【PM-1340 暂缓登记·未派单】白名单内容取自纲领 01 §三 回边表，依赖 #636 定稿；立单派单前再跑 pre_dispatch_check。原草稿已封存（同上目录）。【PM-1341 派单】回边白名单与打回通道（方案二）。`sign --back-to` 只允许纲领回边表内的迁移，表外拒绝并返回 E001；为测试/质量开 test→dev 的打回通道；结案评审见阻断结论回边到 dev，缺报告 / 缺交付 / 缺证据则原地停单。在独立 worktree 开发、交付 patch；平台无关。R11 预取 DS-QA-286；收口预取 PM-1342。 【PM-1345 补账结案】骨架证据闸门对本批存量交付件机械拒绝（缺 `## Evidence Matrix` 表头），结案结论承 PM-1343/1344 会话与 QA-281~290 报告（PASS），按用户点名动作A手动写回，详见台账 PM-1345。",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-DEV-311",
    "rounds_mentioning": 3,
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
    "tid": "DS-DEV-311",
    "deliverables": [],
    "reports": [
      {
        "name": "复核报告-DS-QA-288-独立复核-DS-DEV-311-回边白名单与打回通道-测试质量.md",
        "mtime": "2026-12-13T07:28:21Z",
        "epoch": 1797146901.1388617,
        "qa_order": "DS-QA-288",
        "order_timing": "no_order_file"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
