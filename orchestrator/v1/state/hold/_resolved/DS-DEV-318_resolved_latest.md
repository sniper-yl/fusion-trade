# HOLD：DS-DEV-318（索引 #646）

- 时间：2026-12-22T09:45:11Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 读② 台账无该单任何结论回合，索引却标「结案」（无依据）

## 警告（不阻断）
- R11.1 元数据污染（非真实倒挂）：复核报告-DS-QA-297-独立复核-DS-DEV-318-测试质量.md mtime 早于 复核单-DS-QA-297-独立复核-DS-DEV-318-测试质量.md 系复核单 mtime 被工作区复原刷新所致（该 mtime 早于其首次入库 1797833730，并落在 reflog reset 时刻 1797743742 的 2s 邻域；报告首次入库 1797201986 且工作区 sha256 与入库 blob 一致） → 警告不 hold，报 PM 追核

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 646,
    "section": "DS",
    "status_raw": "**结案**",
    "status_word": "结案",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-DEV-318**（自流转适配层 M5：zcode_cli 迁移（proto 去代写 DONE）与 zcode",
    "remark": "【PM-1350 暂缓登记】设计 §4 M5。前置：DS-DEV-316 入库；与 DS-DEV-317 文件无交集，可并行。R11 预取 DS-QA-293；收口预取 PM-1353。【PM-1359 转正派发】前置 316 已结案（PM-1355）→ 暂缓转正；基线 c0b5b8d；R11 改预取 **DS-QA-297**、收口改预取 **PM-1361**；与 DS-DEV-317 并行。【PM-1361 受理检查+粗评 PASS_WITH_CAVEAT + 派 R11】交付落盘（交付件 19585B + patch 48098B MD5 `49a9ea74…` + data/dsdev318 19项）；PM 亲跑干净 worktree：patch 套用 rc=0、25/41/12 全绿、loader 真实类实例化与降级、核心六文件+proto+orchestrator.py 零改动、平台名/绝对路径/DONE 写路径静态零命中；C1 loader.py +34/-8(42行)超≤15约束为动态导入设计权衡、C2 真实投递E2E缺证、C3 真实审批方法名未查证、C4 基线既有失败，均非阻断；R11 已派 DS-QA-297",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-DEV-318",
    "rounds_mentioning": 0,
    "evidence_level": null,
    "judged_rounds": [],
    "subject_rounds": [],
    "peak_level": null,
    "last_judged_round": null,
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-DEV-318",
    "deliverables": [
      {
        "name": "交付-DS-DEV-318-自流转适配层M5-zcode适配器-开发.md",
        "mtime": "2026-12-15T08:42:35Z",
        "epoch": 1797324155.7294106,
        "prefix": "交付-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-DS-QA-297-独立复核-DS-DEV-318-测试质量.md",
        "mtime": "2026-12-13T22:36:38Z",
        "epoch": 1797201398.3101647,
        "qa_order": "DS-QA-297",
        "order_timing": "inverted",
        "order_file": "复核单-DS-QA-297-独立复核-DS-DEV-318-测试质量.md",
        "mtime_pollution": {
          "polluted": true,
          "error": null,
          "report_git_epoch": 1797201986,
          "report_sha256": "1b53cd134b950d9826d4355565e9bad3ce4ea68c46918195e1e50c0a2eaa37b3",
          "report_git_sha256": "1b53cd134b950d9826d4355565e9bad3ce4ea68c46918195e1e50c0a2eaa37b3",
          "report_sha_matches_git": true,
          "order_mtime_epoch": 1797743744,
          "order_first_add_epoch": 1797833730,
          "order_at_mtime_untracked": true,
          "reset_match": {
            "reset_epoch": 1797743742,
            "delta_seconds": 2
          }
        }
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
