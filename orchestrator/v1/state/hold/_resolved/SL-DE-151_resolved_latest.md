# HOLD：SL-DE-151（索引 #5078）

- 时间：2026-12-29T01:37:53Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 待复核(3) ≠ 台账证据级 1（末判回合：回合 SL-413 · 2026-12-29 · 派发 SL-DE-151（#5078）SL-DE-146 遗留只读核查 · 守门人）
- 读③ 索引「待复核」但流转区无 交付-/裁定-/架构判定-SL-DE-151*.md

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 5078,
    "section": "SL",
    "status_raw": "**待复核**",
    "status_word": "待复核",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**SL-DE-151**（策略线·SL-DE-146 遗留：复权因子异常跳变（159 行/154 码）与沪深空值（51",
    "remark": "守门人（本会话）2026-12-29 派单（用户「先把遗留问题派单解决」；SL-DE-146 结案评审 C3 遗留）：派单件 `派单-SL-DE-151-复权因子跳变与空值根因只读核查-数据工程.md`（12,505 B / MD5 `0052b9b6ad9055bb94c4b88b18503758`）；台账回合 SL-413；只读零写库零改码（方案 A/B 对比建议，裁定另回合）；R11 适用，预取 SL-QA-156（#5081）；票 `inbox/SL-DE-151.1.md`（de/check/P1/attempt=1）。 ；2026-12-29 08:40 交付（attempt-2）；SL-417 受理 9/9 + 粗评 PASS_WITH_CAVEAT（判据 8/8、反例 3/3，放行 R11 → SL-QA-156 已唤醒）；R11 进行中。",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "SL-DE-151",
    "rounds_mentioning": 3,
    "evidence_level": 1,
    "judged_rounds": [
      {
        "round": "回合 SL-413 · 2026-12-29 · 派发 SL-DE-151（#5078）SL-DE-146 遗留只读核查 · 守门人",
        "level": 1
      },
      {
        "round": "回合 SL-417 · 2026-12-29 · SL-DE-151.2 受理检查 + 粗评 PASS_WITH_CAVEAT（放行 R11",
        "level": 3
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 SL-413 · 2026-12-29 · 派发 SL-DE-151（#5078）SL-DE-146 遗留只读核查 · 守门人",
        "level": 1,
        "rollback": false
      }
    ],
    "peak_level": 3,
    "last_judged_round": "回合 SL-413 · 2026-12-29 · 派发 SL-DE-151（#5078）SL-DE-146 遗留只读核查 · 守门人",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "SL-DE-151",
    "deliverables": [],
    "reports": [],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
