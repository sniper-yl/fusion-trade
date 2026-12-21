# HOLD：DS-DE-297（索引 #670）

- 时间：2026-12-18T12:40:01Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 索引态倒退：当前 test-review（复核通过）vs 索引「待复核」——视为漂移，停单

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 670,
    "section": "DS",
    "status_raw": "**待复核**",
    "status_word": "待复核",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-DE-297**（TDX 2026-12-18 数据链补齐：dsde155 --once 入库 2026-12",
    "remark": "【PM-1464 派单·用户 2026-12-18 直令】SL-330 越权 DS 派单已转回 PM；写库前快照 db_snapshot（main `backup_20261218_180526.db` / rt `backup_rt_20261218_180750.db`）；零脚本改动：dsde155 --once（R-1 5216 行、no_data 362、fp pass）→ dsde242 回补 12-18 adj_factor 5212 行（留 NULL 4：连续性闸门锚点缺失 sh.601399/sh.603183/sh.688130/sz.002305，不硬凑）；验收 A1–A4 全过（A1 12-18 行=5216；A2 非 NULL=5212；A3 h20 P3 mature；A4 config-sha 4e6e6c93… 未变 + --verify-manifest rc=0）；反例 B1–B3 全过（skipped no_new_data / ref<=0+gbbq 覆盖拒写 / skipped fwd_not_mature）；交付件 `流转/交付-DS-DE-297-TDX-20261218数据链补齐-数据工程.md`（Evidence Matrix E1–E14）；粗评 PASS（`粗评-DS-DE-297-PM.md`）→ 待复核；R11 派 **DS-QA-321**（`派单-DS-DE-297-R11-独立复核-测试质量.md`）",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-DE-297",
    "rounds_mentioning": 2,
    "evidence_level": 3,
    "judged_rounds": [
      {
        "round": "回合 PM-1464 · 2026-12-18 · DS-DE-297 TDX 2026-12-18 数据链补齐（dsde155 入库 → ",
        "level": 3
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 PM-1464 · 2026-12-18 · DS-DE-297 TDX 2026-12-18 数据链补齐（dsde155 入库 → ",
        "level": 3,
        "rollback": false
      }
    ],
    "peak_level": 3,
    "last_judged_round": "回合 PM-1464 · 2026-12-18 · DS-DE-297 TDX 2026-12-18 数据链补齐（dsde155 入库 → ",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-DE-297",
    "deliverables": [
      {
        "name": "交付-DS-DE-297-TDX-20261218数据链补齐-数据工程.md",
        "mtime": "2026-12-18T11:57:58Z",
        "epoch": 1797595078.8626747,
        "prefix": "交付-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-DS-QA-321-独立复核-DS-DE-297-测试质量.md",
        "mtime": "2026-12-18T12:21:35Z",
        "epoch": 1797596495.6253407,
        "qa_order": "DS-QA-321",
        "order_timing": "no_order_file"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
