# HOLD：SL-DEV-072（索引 #5108）

- 时间：2027-01-01T19:10:06Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 待复核(3) ≠ 台账证据级 1（末判回合：回合 SL-506 · 2027-01-02 · C-2 预注册冻结与 SL-DEV-072 派单（守门人））

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 5108,
    "section": "SL",
    "status_raw": "**待复核**",
    "status_word": "待复核",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**SL-DEV-072**（策略线·C-2 dzjy_inst_net_30d IS 检验执行（批次 SL2-C2-0",
    "remark": "守门人 2027-01-02 SL-506 立单派发（用户批准 SL-NEXT-C2；预注册冻结件 `预注册-C2-dzjy_inst_net_30d冻结-守门人.md` 11,248 B / MD5 `fd60d789…` + 名册 2,015 B / MD5 `04052a73…`；派单件 `派单-SL-DEV-072-C2-dzjy_inst_net_30d-IS检验执行-开发.md` 17,806 B / MD5 `7947b864…`；判据 6 全阻塞 A1–A6 + 非阻塞 R1–R3；G-4 9/9、criteria/conflict/pre_dispatch 全 PASS；R11 适用不预取；预取结案号 SL-507；票 SL-DEV-072.2（stage=check，attempt=2，骨架自动出票））",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "SL-DEV-072",
    "rounds_mentioning": 4,
    "evidence_level": 1,
    "judged_rounds": [
      {
        "round": "回合 SL-506 · 2027-01-02 · C-2 预注册冻结与 SL-DEV-072 派单（守门人）",
        "level": 1
      },
      {
        "round": "回合 SL-507 · 2027-01-02 · SL-DEV-072（#5108）受理+粗评 PASS；R11 SL-QA-172（#51",
        "level": 3
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 SL-506 · 2027-01-02 · C-2 预注册冻结与 SL-DEV-072 派单（守门人）",
        "level": 1,
        "rollback": false
      }
    ],
    "peak_level": 3,
    "last_judged_round": "回合 SL-506 · 2027-01-02 · C-2 预注册冻结与 SL-DEV-072 派单（守门人）",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "SL-DEV-072",
    "deliverables": [
      {
        "name": "交付-SL-DEV-072-C2-dzjy_inst_net_30d-IS检验执行-开发.md",
        "mtime": "2027-01-01T17:08:52Z",
        "epoch": 1798823332.347917,
        "prefix": "交付-"
      },
      {
        "name": "复核报告-SL-QA-172-独立复核-SL-DEV-072-C2-dzjy_inst_net_30d-IS检验执行-测试质量.md",
        "mtime": "2027-01-01T19:00:02Z",
        "epoch": 1798830002.8053377,
        "prefix": "复核报告-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-SL-QA-172-独立复核-SL-DEV-072-C2-dzjy_inst_net_30d-IS检验执行-测试质量.md",
        "mtime": "2027-01-01T19:00:02Z",
        "epoch": 1798830002.8053377,
        "qa_order": "SL-QA-172",
        "order_timing": "ok",
        "order_file": "派单-SL-QA-172-独立复核-SL-DEV-072-C2-dzjy_inst_net_30d-IS检验执行-测试质量.md"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
