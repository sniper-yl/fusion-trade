# HOLD：DS-DEV-293（索引 #613）

- 时间：2026-12-10T10:05:04Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 结案(5) ≠ 台账证据级 4（末判回合：回合 PM-1259 · 2026-12-10 · DS-DEV-293/#613 R11 复核通过（DS-QA-263 PASS））

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 613,
    "section": "DS",
    "status_raw": "**结案**",
    "status_word": "结案",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-DEV-293**（KPI下钻+分布样本风险视图：KPIdrill-down+分布图交互筛选→开发，P1）",
    "remark": "**PM-1257 维持打回**（PM-1248受理不过，reason已补录）：dev 待重落 DONE 回执，PM 再走 accept→review→r11（R11 预取 DS-QA-263） 【PM-1240 立单·PM-1244 结案预取】KPI卡点击→组合/个股下钻；分布图点选联动详情/空降级+提示；依赖#614采样；R11适用预取DS-QA-263；派单件 流转/派单-DS-DEV-293-KPI下钻与分布样本风险视图-开发.md │**PM-1248 受理签字尝试**：受理检查不过——交付件缺三必答字段（数据口径声明/指标来源声明/未成交），按 §三 E5 打回开发补三必答后重交（同 DS-DEV-291/292 先例）；交付件主体自测 E1/E2/E4/E5 PASS、E3 成分切换诚实标注未实现待澄清，属交付件格式补全不涉返工代码│**PM-1258 R11 已派**：开发 17:04 重落合规 DONE（回执 state/receipts/DONE_DS-DEV-293_20261210090502.md，done_inbox 09:05:02Z 已消费）→ 受理签核通过 → 粗评 PASS（E1/E2/E4/E5 证据齐备；PM 只读复算 up=993、>5%=141、空集 total=0、prev 缺失剔除 1 只，与交付件自测一致；prod_ro mode=ro+query_only 只读成立）→ 派 R11 DS-QA-263（派单件 流转/派单-DS-QA-263-独立复核-DS-DEV-293-KPI下钻与分布样本风险视图-测试质量.md），任务卡 test，等 QA 报告；E3 按派单件 §八 判据澄清：共享过滤参数达成，成分切换/横线视图判据原文不可考（顾问原文与原型/源码均无对应条目）→ 本单不臆测实现、记遗留挂账，不阻塞本单结案 │",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-DEV-293",
    "rounds_mentioning": 7,
    "evidence_level": 4,
    "judged_rounds": [
      {
        "round": "回合 PM-1240 · 2026-12-10 · 全量核查立项派发·五单已派发受理确认（#610/#611/#612/#613/#614）",
        "level": 1
      },
      {
        "round": "回合 PM-1246 · 2026-12-10 · DS-DEV-291/#611 执行中·契约口径先决(positions留空待#610)",
        "level": 2
      },
      {
        "round": "回合 PM-1248 · 2026-12-10 · #610 DS-DE-292 结案（误派 R11 撤回+根因修）+ #613 DS-DE",
        "level": 5
      },
      {
        "round": "回合 PM-1257 · 2026-12-10 · DS-DEV-291/292 派 R11 + DS-DEV-293 维持打回（等待重落 ",
        "level": 3
      },
      {
        "round": "回合 PM-1258 · 2026-12-10 · DS-DEV-293/#613 派 R11 DS-QA-263·DS-DEV-291/#",
        "level": 3
      },
      {
        "round": "回合 QA-253 · 2026-12-10 · DS-QA-263 DS-DEV-293（KPI下钻与分布样本风险视图）R11 独立复核 ",
        "level": 4
      },
      {
        "round": "回合 PM-1259 · 2026-12-10 · DS-DEV-293/#613 R11 复核通过（DS-QA-263 PASS）",
        "level": 4
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 PM-1240 · 2026-12-10 · 全量核查立项派发·五单已派发受理确认（#610/#611/#612/#613/#614）",
        "level": 1
      },
      {
        "round": "回合 PM-1246 · 2026-12-10 · DS-DEV-291/#611 执行中·契约口径先决(positions留空待#610)",
        "level": 2
      },
      {
        "round": "回合 PM-1258 · 2026-12-10 · DS-DEV-293/#613 派 R11 DS-QA-263·DS-DEV-291/#",
        "level": 3
      },
      {
        "round": "回合 QA-253 · 2026-12-10 · DS-QA-263 DS-DEV-293（KPI下钻与分布样本风险视图）R11 独立复核 ",
        "level": 4
      },
      {
        "round": "回合 PM-1259 · 2026-12-10 · DS-DEV-293/#613 R11 复核通过（DS-QA-263 PASS）",
        "level": 4
      }
    ],
    "peak_level": 5,
    "last_judged_round": "回合 PM-1259 · 2026-12-10 · DS-DEV-293/#613 R11 复核通过（DS-QA-263 PASS）",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-DEV-293",
    "deliverables": [
      {
        "name": "交付-DS-DEV-293-KPI下钻与分布样本风险视图-开发.md",
        "mtime": "2026-12-10T09:03:49Z",
        "epoch": 1796893429.7079742,
        "prefix": "交付-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-DS-QA-263-独立复核-DS-DEV-293-KPI下钻与分布样本风险视图-测试质量.md",
        "mtime": "2026-12-10T09:43:15Z",
        "epoch": 1796895795.4658003,
        "qa_order": "DS-QA-263",
        "order_timing": "ok",
        "order_file": "派单-DS-QA-263-独立复核-DS-DEV-293-KPI下钻与分布样本风险视图-测试质量.md"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
