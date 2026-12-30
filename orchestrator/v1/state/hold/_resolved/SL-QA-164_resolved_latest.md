# HOLD：SL-QA-164（索引 #5094）

- 时间：2026-12-30T16:09:14Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 结案(5) ≠ 台账证据级 3（末判回合：回合 SL-465 · 2026-12-30 · SL-QA-164（#5094）受理补正后转待复核（守门人））

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 5094,
    "section": "SL",
    "status_raw": "**结案**",
    "status_word": "结案",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**SL-QA-164**（策略线·独立复核 SL-DEV-066 SL3止血承接（SL-AR-043 口径契约修复），",
    "remark": "守门人 2026-12-30 SL-460 派 R11（SL-DEV-066 粗评 PASS 后另取 SL-QA-* 号）；`派单-SL-QA-164-独立复核-SL-DEV-066-SL3止血承接-SLAR043口径契约修复-测试质量.md`（10,189 B / MD5 `6bc19fd17d5f0eeddb84577bcba0b8bc`），G-4 5/5、pre_dispatch_check PASS；纯只读、不占 dev 通道（qa 票 SL-QA-164.1）；必核 10 项（C1 七项过滤与 caveat、B 5 条负向、生产只读核、patch 对 clean HEAD、写库门禁与 N5、评分集合、Web 三态、独立性声明）。**SL-464**：QA 20:49 封章件（`复核报告-SL-QA-164-R11独立复核-…-测试质量.md` 3,426 B / MD5 `94115726…`）由守门人原样导出 `流转/` 后回执恢复 → `sign accept` 受理不过（缺结论行）→ 机检打回 QA，卡 state=dev，票 `SL-QA-164.2`（dev/qa/attempt 2，21:04:26 已认领）；实质缺陷（验收表 6 行不对应必核 10 项、G1 写 `coverage≥0.8`、E5 mtime/size 误填 E4 值、矩阵路径省略号、无独立性声明）记台账 SL-464，QA 重交后守门人再受理/粗评。**SL-465**：QA 交 attempt 2 报告（16,472 B / MD5 `bc9c79db…`，结论 PASS_WITH_CAVEAT）；守门人按 05 §十二 补齐结论行（改后 16,520 B / MD5 `366a0ff8…`），`sign accept` 通过 → `review PASS`（C1–C3/C5/C6 PASS，C4 PASS_WITH_CAVEAT；裁定件指纹数字误写记勘误）→ `r11 PASS` → 卡 state=test（待复核），票 `SL-QA-164.3`（test/qa）；C-1（s14.py:38 旧文案）另立结案后小改单，C-2/C-3/C-5 知悉项。",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "SL-QA-164",
    "rounds_mentioning": 6,
    "evidence_level": 3,
    "judged_rounds": [
      {
        "round": "回合 SL-460 · 2026-12-30 · SL-QA-164（#5094）派 R11 独立复核 SL-DEV-066（#5093）（",
        "level": 3
      },
      {
        "round": "回合 SL-461 · 2026-12-30 · SL-QA-164（#5094）立项已派发（补登）（守门人）",
        "level": 1
      },
      {
        "round": "回合 SL-462 · 2026-12-30 · SL-QA-164（#5094）SL-460 标题误触发证据级 3 作废，更正为立项已派发",
        "level": 1
      },
      {
        "round": "回合 SL-464 · 2026-12-30 · SL-QA-164（#5094）R11 复核报告受理不过（缺结论行）打回 QA 重交 at",
        "level": 2
      },
      {
        "round": "回合 SL-465 · 2026-12-30 · SL-QA-164（#5094）受理补正后转待复核（守门人）",
        "level": 3
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 SL-460 · 2026-12-30 · SL-QA-164（#5094）派 R11 独立复核 SL-DEV-066（#5093）（",
        "level": 3,
        "rollback": false
      },
      {
        "round": "回合 SL-461 · 2026-12-30 · SL-QA-164（#5094）立项已派发（补登）（守门人）",
        "level": 1,
        "rollback": false
      },
      {
        "round": "回合 SL-462 · 2026-12-30 · SL-QA-164（#5094）SL-460 标题误触发证据级 3 作废，更正为立项已派发",
        "level": 1,
        "rollback": true
      },
      {
        "round": "回合 SL-464 · 2026-12-30 · SL-QA-164（#5094）R11 复核报告受理不过（缺结论行）打回 QA 重交 at",
        "level": 2,
        "rollback": true
      },
      {
        "round": "回合 SL-465 · 2026-12-30 · SL-QA-164（#5094）受理补正后转待复核（守门人）",
        "level": 3,
        "rollback": false
      }
    ],
    "peak_level": 3,
    "last_judged_round": "回合 SL-465 · 2026-12-30 · SL-QA-164（#5094）受理补正后转待复核（守门人）",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "SL-QA-164",
    "deliverables": [
      {
        "name": "复核报告-SL-QA-164-R11独立复核-SL-DEV-066-SL3止血承接-SLAR043口径契约修复-测试质量.md",
        "mtime": "2026-12-30T15:19:55Z",
        "epoch": 1798643995.7688339,
        "prefix": "复核报告-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-SL-QA-164-R11独立复核-SL-DEV-066-SL3止血承接-SLAR043口径契约修复-测试质量.md",
        "mtime": "2026-12-30T15:19:55Z",
        "epoch": 1798643995.7688339,
        "qa_order": "SL-QA-164",
        "order_timing": "ok",
        "order_file": "派单-SL-QA-164-独立复核-SL-DEV-066-SL3止血承接-SLAR043口径契约修复-测试质量.md"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
