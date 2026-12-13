# HOLD：DS-DEV-306（索引 #630）

- 时间：2026-12-13T11:18:47Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 结案(5) ≠ 台账证据级 4（末判回合：回合 QA-283 · 2026-12-13 · DS-QA-283 DS-DEV-306（参数敏感性热力图前端接线）独立复核 PASS（测）

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 630,
    "section": "DS",
    "status_raw": "**结案**",
    "status_word": "结案",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-DEV-306**（参数敏感性热力图 pheat 前端接线：消费既有 /api/backtest/parame",
    "remark": "【PM-1338 立单·已派发】PM 现状梳理亲验发现：#614 DS-DE-293 已补参数扫描端点（20 格真实网格），线上 `bt:perf:pheat` 仍空态（等 6s+滚动仍 data-empty=1），空态文案仍写「当前无端点」与事实不符。根因=契约不匹配：前端 `BacktestView.tsx` L189 读 `config.param_scan`（期望 topN/stop/annual），后端从未提供；后端独立端点字段为 top_n/stop_loss_pct/annual_return_pct，前端从不请求，`api.ts` 无对应方法；另前端轴向（x=topN,y=止损）与原型相反。范围=仅 `api.ts` + `BacktestView.tsx` pheat 区；只读消费、`server.py` 零 diff、禁造数、如实标注「未验证·仅供研究参考」与 caveat、原型示意值零出现。判据 E1~E7（20 格逐格比对+点击切片）+ 反例 R1~R5；R11 预取 DS-QA-280；结案预取 PM-1341；pre_dispatch 放行 【PM-1340】交付件与台账 DEV-075 已到，**待 PM 受理**（本回合未亲跑，不作结论）。【PM-1343 受理·执行角色标识改测试质量】已受理，卡片进 test 态、QA 待办已投，由测试/质量会话依派单 E 项独立复核（参数敏感性热力图接线）。 【PM-1345 补账结案】骨架证据闸门对本批存量交付件机械拒绝（缺 `## Evidence Matrix` 表头），结案结论承 PM-1343/1344 会话与 QA-281~290 报告（PASS），按用户点名动作A手动写回，详见台账 PM-1345。",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-DEV-306",
    "rounds_mentioning": 5,
    "evidence_level": 4,
    "judged_rounds": [
      {
        "round": "回合 PM-1338 · 2026-12-13 · DS-DEV-304，DS-DEV-305，DS-DEV-306 派单（D1-J 重写 ",
        "level": 1
      },
      {
        "round": "回合 DEV-075 · 2026-12-13 · DS-DEV-306 交付（参数敏感性热力图前端接线 · PASS）",
        "level": 2
      },
      {
        "round": "回合 PM-1340 · 2026-12-13 · DS-DEV-304 受理与粗评不过，退回执行中（未照派单 R7 更正注记） · DS-",
        "level": 2
      },
      {
        "round": "回合 PM-1343 · 2026-12-13 · DS-DEV-304 待复核 · DS-DEV-305 待复核 · DS-DEV-306",
        "level": 3
      },
      {
        "round": "回合 QA-283 · 2026-12-13 · DS-QA-283 DS-DEV-306（参数敏感性热力图前端接线）独立复核 PASS（测",
        "level": 4
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 PM-1338 · 2026-12-13 · DS-DEV-304，DS-DEV-305，DS-DEV-306 派单（D1-J 重写 ",
        "level": 1,
        "rollback": true
      },
      {
        "round": "回合 DEV-075 · 2026-12-13 · DS-DEV-306 交付（参数敏感性热力图前端接线 · PASS）",
        "level": 2,
        "rollback": false
      },
      {
        "round": "回合 PM-1340 · 2026-12-13 · DS-DEV-304 受理与粗评不过，退回执行中（未照派单 R7 更正注记） · DS-",
        "level": 2,
        "rollback": true
      },
      {
        "round": "回合 PM-1343 · 2026-12-13 · DS-DEV-304 待复核 · DS-DEV-305 待复核 · DS-DEV-306",
        "level": 3,
        "rollback": false
      },
      {
        "round": "回合 QA-283 · 2026-12-13 · DS-QA-283 DS-DEV-306（参数敏感性热力图前端接线）独立复核 PASS（测",
        "level": 4,
        "rollback": false
      }
    ],
    "peak_level": 4,
    "last_judged_round": "回合 QA-283 · 2026-12-13 · DS-QA-283 DS-DEV-306（参数敏感性热力图前端接线）独立复核 PASS（测",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-DEV-306",
    "deliverables": [
      {
        "name": "交付-DS-DEV-306-参数敏感性热力图前端接线-开发.md",
        "mtime": "2026-12-13T01:25:51Z",
        "epoch": 1797125151.1307278,
        "prefix": "交付-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-DS-QA-283-独立复核-DS-DEV-306-参数敏感性热力图前端接线-测试质量.md",
        "mtime": "2026-12-13T06:33:36Z",
        "epoch": 1797143616.874673,
        "qa_order": "DS-QA-283",
        "order_timing": "no_order_file"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
