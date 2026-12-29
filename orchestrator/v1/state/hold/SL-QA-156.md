# HOLD：SL-QA-156（索引 #5081）

- 时间：2026-12-29T03:56:02Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 结案(5) ≠ 台账证据级 1（末判回合：回合 SL-419 · 2026-12-29 · SL-QA-156 已派发（受理核出 Evidence Matrix MD5 列 5/5 ）

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 5081,
    "section": "SL",
    "status_raw": "**结案**",
    "status_word": "结案",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**SL-QA-156**（测试/质量·SL-DE-151 复权因子跳变与空值根因只读核查 独立复核 R11）",
    "remark": "守门人（本会话）2026-12-29 预取（随 #5078；独立派单件待主体交付并粗评放行后落盘，未唤醒）。R11 必核：只读零写库；170/159/154/5 码计数复算；方案 A/B 对比表与推荐理由；11 码根因逐码有据；未查证项不猜；证据七列与三必答。 ；2026-12-29 SL-417 随 #5078 粗评放行唤醒：派单件 `派单-SL-QA-156-独立复核-SL-DE-151-复权因子跳变与空值根因只读核查-测试质量.md`（4,964 B / MD5 `99ccf9daa13dbec22bc997c090bc45d1`）；票 inbox/SL-QA-156.1.md。 ；2026-12-29 10:50 R11 报告落盘 outbox/SL-QA-156.2/（6,556 B / `f08287a3b4b6644c574a93eb14a4fac4`）结论 PASS_WITH_CAVEAT；**受理核出 Evidence Matrix MD5 列 5/5 与实物不符**（列值误填粗评/交付/派单 MD5；实物 c550c0dc/ad63c645/7dc61873/3c7c7a3b/eac6af0f）→ 需补正重交（SL-419），补正后重走受理；#5078 维持待复核。",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "SL-QA-156",
    "rounds_mentioning": 4,
    "evidence_level": 1,
    "judged_rounds": [
      {
        "round": "回合 SL-417 · 2026-12-29 · SL-DE-151.2 受理检查 + 粗评 PASS_WITH_CAVEAT（放行 R11",
        "level": 3
      },
      {
        "round": "回合 SL-419 · 2026-12-29 · SL-QA-156 已派发（受理核出 Evidence Matrix MD5 列 5/5 ",
        "level": 4
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 SL-417 · 2026-12-29 · SL-DE-151.2 受理检查 + 粗评 PASS_WITH_CAVEAT（放行 R11",
        "level": 1,
        "rollback": false
      },
      {
        "round": "回合 SL-419 · 2026-12-29 · SL-QA-156 已派发（受理核出 Evidence Matrix MD5 列 5/5 ",
        "level": 1,
        "rollback": false
      }
    ],
    "peak_level": 4,
    "last_judged_round": "回合 SL-419 · 2026-12-29 · SL-QA-156 已派发（受理核出 Evidence Matrix MD5 列 5/5 ",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "SL-QA-156",
    "deliverables": [
      {
        "name": "复核报告-SL-QA-156-独立复核-SL-DE-151-复权因子跳变与空值根因只读核查-测试质量.md",
        "mtime": "2026-12-29T03:52:46Z",
        "epoch": 1798516366.9688485,
        "prefix": "复核报告-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-SL-QA-156-独立复核-SL-DE-151-复权因子跳变与空值根因只读核查-测试质量.md",
        "mtime": "2026-12-29T03:52:46Z",
        "epoch": 1798516366.9688485,
        "qa_order": "SL-QA-156",
        "order_timing": "ok",
        "order_file": "派单-SL-QA-156-独立复核-SL-DE-151-复权因子跳变与空值根因只读核查-测试质量.md"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
