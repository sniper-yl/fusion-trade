# HOLD：DS-DEV-314（索引 #641）

- 时间：2026-12-22T13:35:04Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 索引态倒退：当前 test-review（复核通过）vs 索引「待复核」——视为漂移，停单

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 641,
    "section": "DS",
    "status_raw": "**待复核**",
    "status_word": "待复核",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-DEV-314**（信号台账展示放开两列（confidence / trigger_factor）与全景页边界",
    "remark": "【PM-1342 立单·暂缓】用户拍板「展示放开」取②：只放开信号台账的 `confidence`、`trigger_factor` 两列，`position_suggestion` 属操作建议，继续不展示；同批改 `copy.ts` 全景页边界文案（去掉「不展示 IC/门槛/通过率等研究结论」一句）。代码事实：`web/src/api.ts` 第 325 行注释与第 334 行类型、`BacktestView.tsx` 第 451 行起的信号台账 8 列、`copy.ts` 第 303 行。涉及的三个文件 DS-DEV-304~310 有未入库改动，**待其入库后派发**。2026-12-13 更新：304~310 已随 7cb374e（PM-1345）入库，**前置已满足，待用户点名派发** 【PM-1508 派单】前置 304~310 已入库（7cb374e）；pre_dispatch_check rc=0；派单 `流转/派单-DS-DEV-314-信号台账放开两列与全景页文案-开发.md`；R11 预取 DS-QA-332，结案预取 PM-1509；基线 9a74087 【PM-1516 提示词补发·空转纠正】PM-1508 只落派单文件、未在会话正文附五要素提示词，落盘后约 14h 零任务卡/零回执/零交付/`wakeup.jsonl` 零投递（违反 AGENTS §二-9）→ PM-1516 补发提示词（场景 B），本单自此才真正进入执行；基线按 `1244466` 读；结案预取 ~~PM-1509~~ → **≥PM-1517**；R11 仍为 DS-QA-332  【PM-1532 R7】dev 链只剩 `fs_queue`（设计上无消费者，PM-1519/1532）→ **本单不会自动执行**；卡片 `check`/`await_done`，只能 GUI 人工落 DONE（dev 线实测 delivered 55 / turn_killed 291 / **0 次成功执行**）。 【PM-1533 粗评 PASS → R11 DS-QA-332 已派发】交付件 18:30:31（9093B）+ patch MD5 `138de33c…`（3212B/48 行）；PM 独立复跑 `tsc --noEmit` rc=0 / `vite build --outDir /tmp/pm314_verify` rc=0，产物 `index-BvC9ndmI.js` 2,349,557B 与交付件**同哈希**；§三-A/B/C 全过、`web/dist/` 未触碰；粗评件 `流转/粗评-DS-DEV-314-信号台账放开两列与全景页文案-PM.md`。结案预取按实际水位 **≥PM-1534**（交付件原写 ≥PM-1520，已按派单 R7 注记校正）。",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-DEV-314",
    "rounds_mentioning": 14,
    "evidence_level": 3,
    "judged_rounds": [
      {
        "round": "回合 · PM-1516 · 2026-12-22 · DS-DEV-314 提示词补发（派单空转纠正）+ 预取号更正",
        "level": 1
      },
      {
        "round": "回合 · PM-1533 · 2026-12-22 · DS-DEV-314 粗评 PASS · DS-QA-332 派单（索引 #690「",
        "level": 3
      },
      {
        "round": "回合 QA-338 · 2026-12-22 · DS-QA-332 R11 独立复核 DS-DEV-314（信号台账放开 confiden",
        "level": 3
      },
      {
        "round": "回合 QA-339 · 2026-12-22 · DS-QA-332 R11 独立复核 DS-DEV-314（信号台账放开 confiden",
        "level": 3
      },
      {
        "round": "回合 DEV-102 · 2026-12-22 · DS-DEV-314/353/355 三单交付收口（开发）",
        "level": 2
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 · PM-1516 · 2026-12-22 · DS-DEV-314 提示词补发（派单空转纠正）+ 预取号更正",
        "level": 1,
        "rollback": false
      },
      {
        "round": "回合 · PM-1533 · 2026-12-22 · DS-DEV-314 粗评 PASS · DS-QA-332 派单（索引 #690「",
        "level": 3,
        "rollback": false
      },
      {
        "round": "回合 QA-338 · 2026-12-22 · DS-QA-332 R11 独立复核 DS-DEV-314（信号台账放开 confiden",
        "level": 3,
        "rollback": false
      },
      {
        "round": "回合 QA-339 · 2026-12-22 · DS-QA-332 R11 独立复核 DS-DEV-314（信号台账放开 confiden",
        "level": 3,
        "rollback": false
      },
      {
        "round": "回合 DEV-102 · 2026-12-22 · DS-DEV-314/353/355 三单交付收口（开发）",
        "level": 2,
        "rollback": false
      }
    ],
    "peak_level": 3,
    "last_judged_round": "回合 QA-339 · 2026-12-22 · DS-QA-332 R11 独立复核 DS-DEV-314（信号台账放开 confiden",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-DEV-314",
    "deliverables": [
      {
        "name": "交付-DS-DEV-314-信号台账放开两列与全景页文案-开发.md",
        "mtime": "2026-12-22T10:30:31Z",
        "epoch": 1797935431.8888903,
        "prefix": "交付-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-DS-QA-332-DS-DEV-314信号台账展示放开-测试质量-更正版.md",
        "mtime": "2026-12-22T12:31:30Z",
        "epoch": 1797942690.6843717,
        "qa_order": "DS-QA-332",
        "order_timing": "ok",
        "order_file": "派单-DS-QA-332-独立复核-DS-DEV-314信号台账展示放开-测试质量.md"
      },
      {
        "name": "复核报告-DS-QA-332-DS-DEV-314信号台账展示放开-测试质量.md",
        "mtime": "2026-12-22T11:45:26Z",
        "epoch": 1797939926.611532,
        "qa_order": "DS-QA-332",
        "order_timing": "ok",
        "order_file": "派单-DS-QA-332-独立复核-DS-DEV-314信号台账展示放开-测试质量.md"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
