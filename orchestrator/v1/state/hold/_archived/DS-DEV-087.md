# HOLD：DS-DEV-087（索引 #604）

- 时间：2026-12-09T09:30:08Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 待复核(3) ≠ 台账证据级 4（末判回合：回合 PM-1199 · 2026-12-09 · DS-DEV-087 待复核（R11 PASS 核收，等用户视觉确认））

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 604,
    "section": "DS",
    "status_raw": "**待复核**",
    "status_word": "待复核",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-DEV-087**（UI 交互对齐原型：行点击→个股抽屉（4处表+3处弹窗内）+ 抽屉 5 页签（K线+模型分",
    "remark": "【PM-1191 立单·P0】用户「确保所有页面都和原型一致」的交互维度兑现（PM-1190 交互逐页实测新发现缺陷）；缺陷实证：sec自选盯盘8行真实数据(茂莱光学sh.688502等)行hasClickHandler但点击后drawerCount=0/anyOverlay=[]静默失效、全局24个Table仅1个有onRow(BacktestView信号台账setSelectedSignal非抽屉)、DashboardView:414文案承诺「行点击→个股抽屉」但未接StockDetailDrawer→文案与行为不一致；范围：A类7处行点击→抽屉(sec自选L393/pos持仓L464/perf最近成交L555/siglib台账L577+弹窗内L871/893/935)+B类13处点击行看XX(L353~646)+C类抽屉5页签(L697)+D类文案-行为一致；复用既有 StockDetailDrawer+AppContext(selectedCode/drawerOpen/drawerTab) 禁新造抽屉；禁过度实现（原型未规定不加点击）；缺失「—」不填0；判据 J1~J6（含真实点击断言，结构抽取仅辅助）+ 反例 R1~R5；R11 预取 DS-QA-251；结案预取 PM-1192；pre_dispatch 三源=新单立单【PM-1192 状态改执行中（advance 登记 pending_at）】【PM-1194 advance check→dev 登记投递】【PM-1195 交付件核收 PASS_WITH_CAVEAT（PM自查）】交付件 `流转/交付-DS-DEV-087-UI交互对齐原型-开发.md`（13:17，6,974 B）；取证 `data/dsdev087/` 29 件 3,287,706 B，`find -size 0`=0；实测 interaction total=29 pass=27 fail=2（仅 A2 当前持仓/A3 最近成交无数据行）；今日信号 8 行行点击→抽屉 5 页签全可切换；信号台账 9 行→抽屉；涨停池/交易记录/分年度/定时任务/质检/新鲜度行点击均弹窗；nav 80 行 OK rows=1 bad=[] 80/80；BUILD_EXIT=0；console/pageerror=0。J1~J6 全过（A1/A2/A3+5 处 B 类无数据行已登记，数据侧裁定 watchlist 0 行→A1b 今日信号修复、sim 全平仓→A2/A3 onRow 已接数据到位即生效）；2 CAVEAT 不阻断（A2/A3 无数据行，onRow 已接）。【PM-1196 advance dev→pm-review】DONE_DS-DEV-087.md 落盘（05:34:24Z，v1bridge.validate ok=True），orchestrator advance 收取回执归档 state/receipts/。已派 R11 DS-QA-251【PM-1198 R11 DS-QA-251 PASS】测试质量 bot 独立复核 J1~J6 全过、反例 R1~R5 全过、红线 0 触碰、2 CAVEAT 不阻断（A2/A3 无数据行）；独立复跑 build EXIT=0、interaction 29 pass=27 fail=2(A2,A3) console=0、nav 80 OK/0 BAD；报告 13:52:35 > 派单 13:40:25 时序成立【PM-1199 R11 PASS 核收】PM 核收 R11 报告，等用户逐页视觉确认 8788 说「一致」→ PM 签字 close → 结案（PM-1192）",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-DEV-087",
    "rounds_mentioning": 12,
    "evidence_level": 4,
    "judged_rounds": [
      {
        "round": "回合 PM-1191 · 2026-12-09 · DS-DEV-087 立单派发（UI 交互对齐原型：行点击→个股抽屉 + 抽屉 5 页签",
        "level": 1
      },
      {
        "round": "回合 PM-1194 · 2026-12-09 · DS-DEV-087 执行中（advance check→dev 登记投递）",
        "level": 2
      },
      {
        "round": "回合 PM-1195 · 2026-12-09 · DS-DEV-087 交付件核收 PASS_WITH_CAVEAT（PM自查）",
        "level": 2
      },
      {
        "round": "回合 PM-1197 · 2026-12-09 · DS-DEV-087 待复核（派 R11 DS-QA-251）",
        "level": 3
      },
      {
        "round": "回合 PM-1198 · 2026-12-09 · DS-DEV-087 复核通过（R11 DS-QA-251 PASS）",
        "level": 4
      },
      {
        "round": "回合 PM-1199 · 2026-12-09 · DS-DEV-087 待复核（R11 PASS 核收，等用户视觉确认）",
        "level": 4
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 PM-1191 · 2026-12-09 · DS-DEV-087 立单派发（UI 交互对齐原型：行点击→个股抽屉 + 抽屉 5 页签",
        "level": 1
      },
      {
        "round": "回合 PM-1194 · 2026-12-09 · DS-DEV-087 执行中（advance check→dev 登记投递）",
        "level": 2
      },
      {
        "round": "回合 PM-1195 · 2026-12-09 · DS-DEV-087 交付件核收 PASS_WITH_CAVEAT（PM自查）",
        "level": 2
      },
      {
        "round": "回合 PM-1197 · 2026-12-09 · DS-DEV-087 待复核（派 R11 DS-QA-251）",
        "level": 3
      },
      {
        "round": "回合 PM-1198 · 2026-12-09 · DS-DEV-087 复核通过（R11 DS-QA-251 PASS）",
        "level": 4
      },
      {
        "round": "回合 PM-1199 · 2026-12-09 · DS-DEV-087 待复核（R11 PASS 核收，等用户视觉确认）",
        "level": 4
      }
    ],
    "peak_level": 4,
    "last_judged_round": "回合 PM-1199 · 2026-12-09 · DS-DEV-087 待复核（R11 PASS 核收，等用户视觉确认）",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-DEV-087",
    "deliverables": [
      {
        "name": "交付-DS-DEV-087-UI交互对齐原型-开发.md",
        "mtime": "2026-12-09T05:17:35Z",
        "epoch": 1796793455.6523979,
        "prefix": "交付-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-DS-QA-251-独立复核-DS-DEV-087-UI交互对齐原型-测试质量.md",
        "mtime": "2026-12-09T05:52:35Z",
        "epoch": 1796795555.8792696,
        "qa_order": "DS-QA-251",
        "order_timing": "ok",
        "order_file": "派单-DS-QA-251-独立复核-DS-DEV-087-UI交互对齐原型-测试质量.md"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
