# HOLD：DS-DE-287（索引 #590）

- 时间：2026-12-08T05:43:23Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 索引态倒退：当前 done（结案）vs 索引「复核通过」——视为漂移，停单

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 590,
    "section": "DS",
    "status_raw": "**复核通过**",
    "status_word": "复核通过",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-DE-287**（信号结果回填 + siglib UI 接线：signals 表扩列+存量 315 条前向收益",
    "remark": "【PM-1117 立单·P1】用户 2026-12-07 裁决「075 PASS 结案 + 另立数据层回填单」；075 粗评 R7 注记 B 层（原型前向收益口径 vs signals 表 8 列无回填列，数据口径冲突）的落地承接；范围=signals 扩列（outcome/fwd_ret_5d/fwd_ret_10d/signal_price/cur_price/batch/data_date，仅扩列不改既有 8 列不动复权口径）+ 存量 315 条前复权回填（数据不足 NULL 不造数）+ siglib 接原型 bt:siglib 图/pill 条/命中率实算；写库前 db_snapshot.py；R-C1 研究结论字段不上前台；与 075 并行（075 按派单范围结案，本单兑现 siglib 原型对齐）；R11 预取 DS-QA-236；结案预取 PM-1118；pre_dispatch 三源=新单立单；【2026-12-08 三读补推】台账 DE-297 交付落盘（交付件 mtime 22:48 晚于派单 16:43），索引已派发→待复核；R11 DS-QA-236 未派（本单写库+代码，R11 适用，不享免 R11 豁免）；【PM-1134 补 R11 链】粗评 PASS 落盘 + 复核单 DS-QA-236 补落 + R11 todo 卡补落（任务卡经索引对齐进 test，sign 链补全），待 QA 独立复核报告；【PM-1142 复核通过】R11 DS-QA-236 独立复核 PASS_WITH_CAVEAT（复核报告 mtime 13:25 晚于复核单）：E1~E5 全达标、WAL 实盘 signals 15 列/345 行、fwd5 非空 14 行独立重算 14/14 吻合、矛盾行 0、build EXIT=0、R-C1 禁字段未上前台；CAVEAT①8000 端口服务为部署前旧进程（源码直调已验，部署属 PM 后续动作、不属本单）②immutable 读库忽略 WAL 的误读已更正",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-DE-287",
    "rounds_mentioning": 6,
    "evidence_level": 4,
    "judged_rounds": [
      {
        "round": "回合 DE-297 · 2026-12-07 · DS-DE-287 交付（信号结果回填 + siglib UI 接线 · PM-1117 ",
        "level": 2
      },
      {
        "round": "回合 PM-1124 · 2026-12-08 · 三读加「免 R11 豁免」注记 + DS-DE-287 索引状态补推（已派发→待复核）",
        "level": 3
      },
      {
        "round": "回合 PM-1134 · 2026-12-08 · DS-DE-287 R11 链补全（粗评 PASS + 复核单 DS-QA-236 补派",
        "level": 3
      },
      {
        "round": "回合 QA-239 · 2026-12-08 · DS-QA-239(复核单号)/DS-QA-236 DS-DE-287（信号结果回填+UI",
        "level": 4
      },
      {
        "round": "回合 PM-1142 · 2026-12-08 · DS-DEV-077 / DS-DE-287 R11 复核通过登记（对照两份独立复核报告",
        "level": 4
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 DE-297 · 2026-12-07 · DS-DE-287 交付（信号结果回填 + siglib UI 接线 · PM-1117 ",
        "level": 2
      },
      {
        "round": "回合 PM-1124 · 2026-12-08 · 三读加「免 R11 豁免」注记 + DS-DE-287 索引状态补推（已派发→待复核）",
        "level": 3
      },
      {
        "round": "回合 PM-1134 · 2026-12-08 · DS-DE-287 R11 链补全（粗评 PASS + 复核单 DS-QA-236 补派",
        "level": 3
      },
      {
        "round": "回合 QA-239 · 2026-12-08 · DS-QA-239(复核单号)/DS-QA-236 DS-DE-287（信号结果回填+UI",
        "level": 4
      },
      {
        "round": "回合 PM-1142 · 2026-12-08 · DS-DEV-077 / DS-DE-287 R11 复核通过登记（对照两份独立复核报告",
        "level": 4
      }
    ],
    "peak_level": 4,
    "last_judged_round": "回合 PM-1142 · 2026-12-08 · DS-DEV-077 / DS-DE-287 R11 复核通过登记（对照两份独立复核报告",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-DE-287",
    "deliverables": [
      {
        "name": "交付-DS-DE-287-信号结果回填与UI接线-数据工程.md",
        "mtime": "2026-12-07T14:48:20Z",
        "epoch": 1796654900.6548128,
        "prefix": "交付-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-DS-QA-236-独立复核-DS-DE-287-信号结果回填与UI接线-测试质量.md",
        "mtime": "2026-12-08T05:25:42Z",
        "epoch": 1796707542.303188,
        "qa_order": "DS-QA-236",
        "order_timing": "ok",
        "order_file": "复核单-DS-QA-236-独立复核-DS-DE-287-信号结果回填与UI接线-测试质量.md"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
