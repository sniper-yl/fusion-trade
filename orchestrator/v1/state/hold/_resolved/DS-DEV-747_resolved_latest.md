# HOLD：DS-DEV-747（索引 #787）

- 时间：2027-01-01T13:15:03Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 复核通过(4) ≠ 台账证据级 3（末判回合：回合 PM-1823 · 2027-01-01 · DS-DEV-747（#787）待复核（索引补正） · DS-QA-390（#788）证）

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 787,
    "section": "DS",
    "status_raw": "**复核通过**",
    "status_word": "复核通过",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-DEV-747**（PM 派·系统线 常驻投递可行动性：`scripts/queue_monitor.py` ",
    "remark": "PM-1823 状态补正：attempt 4 粗评 PASS 并派 R11 DS-QA-390（#788）→ 待复核（原「执行中」未随 PM-1822 粗评同步）；PM-1816 派单（2027-01-01；来源顾问指针；`pre_dispatch_check` rc=0、G-4 无指纹表 SKIP、SYS-10 PASS）；阻塞 6 条 A1–A6 每条带可执行验收命令；与 DS-DEV-746/DS-QA-389 无共享文件 ；attempt 2 交付到账（outbox/DS-DEV-747.2 18:45 accepted），PM-1818 受理+粗评 FAIL（§十一 固定测试函数名 9 缺 8，阻塞 A1/A2/A4 验收命令 rc=5；A2 混合样本/无唤醒断言、A4 busy 留痕断言、R1–R3 反例测试缺失）→ 打回执行中，返工票 DS-DEV-747.3（P0 attempt=3）；PM-1819 判据更正（指针 `747判据纠正-hold非不可行动`）：hold≠不可行动，A1 收紧为仅 `user_pause` 或 `test-review` 结案评审阶段（pm_close_gate_manual/pm_step=close）排除，`pm-review` accept/review/r11 带 await_sign hold 必须进待办，新增阻塞 A7 命令 `-k test_t_a7_hold_scope`；attempt 3 交付到账（outbox/DS-DEV-747.3 19:09 accepted），PM-1820 受理+粗评 FAIL（A7 命令 rc=5 缺 `test_t_a7_hold_scope`；实现与 A1/A2/R1 测试仍按旧口径任意 hold 即排除、未落实 §十三）→ 打回执行中，返工票 DS-DEV-747.4（P0 attempt=4）；PM-1825 R11 报告 PASS（DS-QA-390，C1–C10/R1–R3 全过；PM 亲跑复核确认）",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-DEV-747",
    "rounds_mentioning": 9,
    "evidence_level": 3,
    "judged_rounds": [
      {
        "round": "回合 PM-1816 · 2027-01-01 · DS-DEV-747（#787）派单已派发（常驻投递可行动性） · PM",
        "level": 1
      },
      {
        "round": "回合 PM-1818 · 2027-01-01 · DS-DEV-747（#787）attempt 2 受理并粗评 FAIL 打回执行中（返",
        "level": 2
      },
      {
        "round": "回合 PM-1820 · 2027-01-01 · DS-DEV-747（#787）attempt 3 受理并粗评 FAIL 打回执行中（未",
        "level": 2
      },
      {
        "round": "回合 PM-1823 · 2027-01-01 · DS-DEV-747（#787）待复核（索引补正） · DS-QA-390（#788）证",
        "level": 5
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 PM-1816 · 2027-01-01 · DS-DEV-747（#787）派单已派发（常驻投递可行动性） · PM",
        "level": 1,
        "rollback": false
      },
      {
        "round": "回合 PM-1818 · 2027-01-01 · DS-DEV-747（#787）attempt 2 受理并粗评 FAIL 打回执行中（返",
        "level": 2,
        "rollback": true
      },
      {
        "round": "回合 PM-1820 · 2027-01-01 · DS-DEV-747（#787）attempt 3 受理并粗评 FAIL 打回执行中（未",
        "level": 2,
        "rollback": true
      },
      {
        "round": "回合 PM-1823 · 2027-01-01 · DS-DEV-747（#787）待复核（索引补正） · DS-QA-390（#788）证",
        "level": 3,
        "rollback": false
      }
    ],
    "peak_level": 5,
    "last_judged_round": "回合 PM-1823 · 2027-01-01 · DS-DEV-747（#787）待复核（索引补正） · DS-QA-390（#788）证",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-DEV-747",
    "deliverables": [
      {
        "name": "交付-DS-DEV-747-常驻投递可行动性-开发.md",
        "mtime": "2027-01-01T11:27:11Z",
        "epoch": 1798802831.355216,
        "prefix": "交付-"
      },
      {
        "name": "复核报告-DS-QA-390-R11独立复核-DS-DEV-747-常驻投递可行动性-返工3-测试质量.md",
        "mtime": "2027-01-01T12:57:41Z",
        "epoch": 1798808261.9833815,
        "prefix": "复核报告-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-DS-QA-390-R11独立复核-DS-DEV-747-常驻投递可行动性-返工3-测试质量.md",
        "mtime": "2027-01-01T12:57:41Z",
        "epoch": 1798808261.9833815,
        "qa_order": "DS-QA-390",
        "order_timing": "ok",
        "order_file": "派单-DS-QA-390-R11独立复核-DS-DEV-747-常驻投递可行动性-返工3-测试质量.md"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
