# HOLD：SL-DEV-071（索引 #5105）

- 时间：2027-01-01T15:16:35Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 结案(5) ≠ 台账证据级 4（末判回合：回合 SL-504 · 2027-01-01 · SL-DEV-071（#5105）待复核（attempt 2 受理+粗评 PASS）；SL）

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 5105,
    "section": "SL",
    "status_raw": "**结案**",
    "status_word": "结案",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**SL-DEV-071**（策略线·C-1 zb_cnt_30d IS 检验执行（炸板轴 1 格；预注册冻结 SL2-",
    "remark": "守门人 2027-01-01 SL-501 预注册冻结并派发（预注册件 `预注册-C1-zb_cnt_30d冻结-守门人.md` + 名册 `附件-C1-zb_cnt_30d预注册名册-守门人.json`；C-1=zb_cnt_30d 1 格、m_cum=643 起算 + 组合层 84 格计入分母按 154 裁定披露 → m=728、α=0.05/728=6.868131868e-5；C-1 结案后再启 C-2，本次不派 C-2；派单件 `派单-SL-DEV-071-C1-zb_cnt_30d-IS检验执行-开发.md` 阻塞判据 6 条 A1–A6 + 非阻塞 R1–R3；建卡 `tasks/check/SL-DEV-071.json`、出票 `SL-DEV-071.1` 开发；R11 适用，粗评 PASS 后另取 `SL-QA-*` 号独立派发）；2027-01-01 SL-502 受理+粗评 PASS（守门人亲跑验收命令 15/15 全 rc=0，留痕 `_evidence/SL-502-SL-DEV-071-粗评亲跑/`；0/1 如实报告）→ 派 R11 SL-QA-170（#5106）；2027-01-01 SL-504 attempt 2 受理+粗评 PASS（亲跑 15/15 全 rc=0，留痕 `_evidence/SL-504-SL-DEV-071-粗评亲跑-尝试2/`；证据矩阵 E3 已修复复算一致）→ 派 R11 SL-QA-171（#5107）",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "SL-DEV-071",
    "rounds_mentioning": 5,
    "evidence_level": 4,
    "judged_rounds": [
      {
        "round": "回合 SL-501 · 2027-01-01 · C-1 预注册冻结（SL2-C1-01，m=643+84+1=728）；SL-DEV-07",
        "level": 1
      },
      {
        "round": "回合 SL-502 · 2027-01-01 · SL-DEV-071（#5105）受理+粗评 PASS；R11 SL-QA-170（#51",
        "level": 3
      },
      {
        "round": "回合 SL-503 · 2027-01-01 · SL-QA-170（#5106）复核通过（R11 FAIL 报告受理+审核）；SL-DEV",
        "level": 4
      },
      {
        "round": "回合 SL-504 · 2027-01-01 · SL-DEV-071（#5105）待复核（attempt 2 受理+粗评 PASS）；SL",
        "level": 4
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 SL-501 · 2027-01-01 · C-1 预注册冻结（SL2-C1-01，m=643+84+1=728）；SL-DEV-07",
        "level": 1,
        "rollback": false
      },
      {
        "round": "回合 SL-503 · 2027-01-01 · SL-QA-170（#5106）复核通过（R11 FAIL 报告受理+审核）；SL-DEV",
        "level": 2,
        "rollback": false
      },
      {
        "round": "回合 SL-504 · 2027-01-01 · SL-DEV-071（#5105）待复核（attempt 2 受理+粗评 PASS）；SL",
        "level": 4,
        "rollback": false
      }
    ],
    "peak_level": 4,
    "last_judged_round": "回合 SL-504 · 2027-01-01 · SL-DEV-071（#5105）待复核（attempt 2 受理+粗评 PASS）；SL",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "SL-DEV-071",
    "deliverables": [
      {
        "name": "复核报告-SL-QA-170-独立复核-SL-DEV-071-C1-zb_cnt_30d-IS检验执行-测试质量.md",
        "mtime": "2027-01-01T15:13:33Z",
        "epoch": 1798816413.2657788,
        "prefix": "复核报告-"
      },
      {
        "name": "复核报告-SL-QA-171-独立复核-SL-DEV-071-attempt2-测试质量.md",
        "mtime": "2027-01-01T15:13:33Z",
        "epoch": 1798816413.5607767,
        "prefix": "复核报告-"
      },
      {
        "name": "交付-SL-DEV-071-C1-zb_cnt_30d-IS检验执行-开发.md",
        "mtime": "2027-01-01T15:14:19Z",
        "epoch": 1798816459.981447,
        "prefix": "交付-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-SL-QA-170-独立复核-SL-DEV-071-C1-zb_cnt_30d-IS检验执行-测试质量.md",
        "mtime": "2027-01-01T15:13:33Z",
        "epoch": 1798816413.2657788,
        "qa_order": "SL-QA-170",
        "order_timing": "ok",
        "order_file": "派单-SL-QA-170-独立复核-SL-DEV-071-C1-zb_cnt_30d-IS检验执行-测试质量.md"
      },
      {
        "name": "复核报告-SL-QA-171-独立复核-SL-DEV-071-attempt2-测试质量.md",
        "mtime": "2027-01-01T15:13:33Z",
        "epoch": 1798816413.5607767,
        "qa_order": "SL-QA-171",
        "order_timing": "ok",
        "order_file": "派单-SL-QA-171-独立复核-SL-DEV-071-attempt2-C1-zb_cnt_30d-IS检验执行-测试质量.md"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
