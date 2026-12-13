# HOLD：DS-DEV-290（索引 #607）

- 时间：2026-12-09T10:28:35Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 复核通过(4) ≠ 台账证据级 5（末判回合：回合 PM-1225 · 2026-12-09 · DS-DEV-290 R11 DS-QA-255 PASS 核收（待复核·结案门=用户视）

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 607,
    "section": "DS",
    "status_raw": "**复核通过**",
    "status_word": "复核通过",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-DEV-290**（交互统一规范：统一个股详情抽屉（K线5页签）+ 热区规则 + 中文命名 + 设置参数说明，",
    "remark": "【PM-1220 立单·P0】外部顾问 2026-12-09 UI 验收结论（阶段版）：交互维度 6 个 P0 缺陷 + 系统性根因（缺全局统一个股详情抽屉 + 统一股票名热区规则，4 种形态并存）；用户裁定「立交互统一规范单，统一抽屉+K线+热区规则+命名」，A4 设置页参数名点击出说明纳入；前置：DS-DEV-087（#604）已结案（PM-1219 豁免视觉确认门），剩余交互缺陷转本单承接；范围：A类·统一个股详情抽屉（A1 Top20榜/A2 取消两级钻取/A3 四形态归一，复用 StockDetailDrawer+AppContext 禁另造）+ B类·中文命名（定时任务8/数据集16/参数列，技术ID退hover）+ C类·设置页参数说明（A4，运行时阈值可编辑、口径/策略常量只读红线）+ D类·交互健壮性（A6 点击稳定/A7 弹层三路径可关/A8 可点视觉提示）；判据 J1~J7 + 反例 R1~R6；R11 预取 DS-QA-255；结案预取 PM-1221；pre_dispatch 三源=新单立单【PM-1222 派发投递·执行中】开发承接（msg_b868b3b36c70），卡片 check→执行中，advance 投 PENDING + 登记 pending_at.dev【PM-1224 交付核收·PM-review】开发交付 DONE 落盘、advance dev→pm-review 收取回执归档、PM 实测 total=20 pass=20 fail=0（A/B/C/D 全过、086R 80/80、BUILD_EXIT=0、console0）；三点口径裁定（验证→回测验证改nav注册表/非个股明细统一Drawer/4阈值前端暂存）；已派 R11 DS-QA-255（复核单派单件落盘）投测试质量独立复核",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-DEV-290",
    "rounds_mentioning": 5,
    "evidence_level": 5,
    "judged_rounds": [
      {
        "round": "回合 PM-1220 · 2026-12-09 · DS-DEV-290 已派发交互统一规范（抽屉/热区/命名/设置说明）",
        "level": 1
      },
      {
        "round": "回合 PM-1221 · 2026-12-09 · DS-DEV-290 派单开发（已派发）",
        "level": 1
      },
      {
        "round": "回合 PM-1222 · 2026-12-09 · DS-DEV-290 执行中（开发承接·派发投递）",
        "level": 2
      },
      {
        "round": "回合 PM-1224 · 2026-12-09 · DS-DEV-290 交付核收（PM-review·派R11 DS-QA-255）",
        "level": 3
      },
      {
        "round": "回合 PM-1225 · 2026-12-09 · DS-DEV-290 R11 DS-QA-255 PASS 核收（待复核·结案门=用户视",
        "level": 5
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 PM-1220 · 2026-12-09 · DS-DEV-290 已派发交互统一规范（抽屉/热区/命名/设置说明）",
        "level": 1
      },
      {
        "round": "回合 PM-1221 · 2026-12-09 · DS-DEV-290 派单开发（已派发）",
        "level": 1
      },
      {
        "round": "回合 PM-1222 · 2026-12-09 · DS-DEV-290 执行中（开发承接·派发投递）",
        "level": 2
      },
      {
        "round": "回合 PM-1224 · 2026-12-09 · DS-DEV-290 交付核收（PM-review·派R11 DS-QA-255）",
        "level": 3
      },
      {
        "round": "回合 PM-1225 · 2026-12-09 · DS-DEV-290 R11 DS-QA-255 PASS 核收（待复核·结案门=用户视",
        "level": 5
      }
    ],
    "peak_level": 5,
    "last_judged_round": "回合 PM-1225 · 2026-12-09 · DS-DEV-290 R11 DS-QA-255 PASS 核收（待复核·结案门=用户视",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-DEV-290",
    "deliverables": [
      {
        "name": "交付-DS-DEV-290-交互统一规范-开发.md",
        "mtime": "2026-12-09T10:08:51Z",
        "epoch": 1796810931.2397106,
        "prefix": "交付-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-DS-QA-255-独立复核-DS-DEV-290-交互统一规范-测试质量.md",
        "mtime": "2026-12-09T10:26:38Z",
        "epoch": 1796811998.8186135,
        "qa_order": "DS-QA-255",
        "order_timing": "ok",
        "order_file": "派单-DS-QA-255-独立复核-DS-DEV-290-交互统一规范-测试质量.md"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
