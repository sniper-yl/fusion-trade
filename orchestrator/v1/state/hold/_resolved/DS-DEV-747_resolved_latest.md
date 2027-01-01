# HOLD：DS-DEV-747（索引 #787）

- 时间：2027-01-01T10:58:13Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 执行中(2) ≠ 台账证据级 1（末判回合：回合 PM-1816 · 2027-01-01 · DS-DEV-747（#787）派单已派发（常驻投递可行动性） · PM）

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 787,
    "section": "DS",
    "status_raw": "**执行中**",
    "status_word": "执行中",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-DEV-747**（PM 派·系统线 常驻投递可行动性：`scripts/queue_monitor.py` ",
    "remark": "PM-1816 派单（2027-01-01；来源顾问指针；`pre_dispatch_check` rc=0、G-4 无指纹表 SKIP、SYS-10 PASS）；阻塞 6 条 A1–A6 每条带可执行验收命令；与 DS-DEV-746/DS-QA-389 无共享文件 ；attempt 2 交付到账（outbox/DS-DEV-747.2 18:45 accepted），PM-1818 受理+粗评 FAIL（§十一 固定测试函数名 9 缺 8，阻塞 A1/A2/A4 验收命令 rc=5；A2 混合样本/无唤醒断言、A4 busy 留痕断言、R1–R3 反例测试缺失）→ 打回执行中，返工票 DS-DEV-747.3（P0 attempt=3）",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-DEV-747",
    "rounds_mentioning": 2,
    "evidence_level": 1,
    "judged_rounds": [
      {
        "round": "回合 PM-1816 · 2027-01-01 · DS-DEV-747（#787）派单已派发（常驻投递可行动性） · PM",
        "level": 1
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 PM-1816 · 2027-01-01 · DS-DEV-747（#787）派单已派发（常驻投递可行动性） · PM",
        "level": 1,
        "rollback": false
      }
    ],
    "peak_level": 1,
    "last_judged_round": "回合 PM-1816 · 2027-01-01 · DS-DEV-747（#787）派单已派发（常驻投递可行动性） · PM",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-DEV-747",
    "deliverables": [
      {
        "name": "交付-DS-DEV-747-常驻投递可行动性-开发.md",
        "mtime": "2027-01-01T10:44:44Z",
        "epoch": 1798800284.2334406,
        "prefix": "交付-"
      }
    ],
    "reports": [],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
