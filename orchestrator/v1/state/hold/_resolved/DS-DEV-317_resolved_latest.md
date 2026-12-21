# HOLD：DS-DEV-317（索引 #645）

- 时间：2026-12-13T18:00:02Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 索引态倒退：当前 test-review（复核通过）vs 索引「待复核」——视为漂移，停单

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 645,
    "section": "DS",
    "status_raw": "**待复核**",
    "status_word": "待复核",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-DEV-317**（自流转适配层 M3：wakeup.py 唤醒器（hold 扫描/退避/escalation",
    "remark": "【PM-1350 暂缓登记】设计 §4 M3+M4。前置：DS-DEV-316 入库（需要 base.py 与配置加载）；316 结案后由 PM 转正派发。R11 预取 DS-QA-292；收口预取 PM-1352。【PM-1351 补记·范围裁定】用户 2026-12-13 指令：只按 §4.6 规格实现 wakeup.py，不做 orca 迁移、不读仓外脚本；M4 移出本单（orca 适配器需要时另立单），验收改按规格行为。【PM-1359 转正派发】前置 316 已结案（PM-1355）→ 暂缓转正；基线 c0b5b8d；R11 改预取 **DS-QA-296**、收口改预取 **PM-1360**；与 DS-DEV-318 文件无交集，并行派发。【PM-1360 粗评 PASS_WITH_CAVEAT + 派 R11】交付落盘（交付件 14171B + patch 37337B MD5 `cd2e67f3…` + data/dsdev317）；PM 亲跑干净 worktree：21/41 新用例全绿、显式套件 206 项稳定仅基线既有失败（L1）、核心六文件+adapters+proto diff=0、orchestrator.py 仅 cmd_board +10/-1、E5 board esc=N 亲测、平台 grep 零命中；C1 test_k5 偶发干扰（1/3，10 次未复现）、C2 两参数已加载未消费、C3 告警重复，均非阻断；R11 已派 DS-QA-296。【编号重算】粗评占用 PM-1360，结案收口顺延重算为 **PM-1362**（318 结案占 PM-1361，只增不复用）",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-DEV-317",
    "rounds_mentioning": 5,
    "evidence_level": 3,
    "judged_rounds": [
      {
        "round": "回合 PM-1359 · 2026-12-14 · DS-DEV-317 派单 + DS-DEV-318 派单（自流转适配层 M3 唤醒器 ",
        "level": 1
      },
      {
        "round": "回合 PM-1360 · 2026-12-14 · DS-DEV-317 粗评 PASS + 派 R11（自流转适配层 M3 唤醒器）",
        "level": 3
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 PM-1359 · 2026-12-14 · DS-DEV-317 派单 + DS-DEV-318 派单（自流转适配层 M3 唤醒器 ",
        "level": 1,
        "rollback": false
      },
      {
        "round": "回合 PM-1360 · 2026-12-14 · DS-DEV-317 粗评 PASS + 派 R11（自流转适配层 M3 唤醒器）",
        "level": 3,
        "rollback": false
      }
    ],
    "peak_level": 3,
    "last_judged_round": "回合 PM-1360 · 2026-12-14 · DS-DEV-317 粗评 PASS + 派 R11（自流转适配层 M3 唤醒器）",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-DEV-317",
    "deliverables": [
      {
        "name": "交付-DS-DEV-317-自流转适配层M3唤醒器-开发.md",
        "mtime": "2026-12-13T17:46:45Z",
        "epoch": 1797184005.3130872,
        "prefix": "交付-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-DS-QA-296-独立复核-DS-DEV-317-测试质量.md",
        "mtime": "2026-12-13T17:43:00Z",
        "epoch": 1797183780.0,
        "qa_order": "DS-QA-296",
        "order_timing": "ok",
        "order_file": "复核单-DS-QA-296-独立复核-DS-DEV-317-测试质量.md"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
