# HOLD：DS-DEV-080（索引 #596）

- 时间：2026-12-12T02:03:10Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 读② 台账无该单任何结论回合，索引却标「结案」（无依据）

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 596,
    "section": "DS",
    "status_raw": "**结案**",
    "status_word": "结案",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-DEV-080**（v1 单测状态目录隔离修复：test_done_guard `TestCollectFlo",
    "remark": "【PM-1136 立单·P0】偏差实证（PM 只读实测）：HEAD 02115b9 含 receipts 13 份 + done_inbox 13 份 + sessions PENDING 38 份，工作区全部 ` D` 且四目录不存在（`find . -name DONE_*` 零命中）；根因 `test_done_guard.py` L112-130 清理目标写错为 `V1_ROOT` 子路径、`safeio.py` L18 `V1_ROOT=Path(__file__).resolve().parent` 硬编码无注入点；三文件与 HEAD 一致→缺陷系 DS-DEV-052 时代既有遗留，非 DS-DEV-077 引入。不可逆损害：12:40:21 归档的 DONE_DS-AR-071 / DONE_DS-DEV-077 两份回执（未提交）已丢失，凭据现仅存 history.jsonl stage_done 事件 + hold/_resolved。PM 止损：`git restore --source=HEAD --worktree -- state/receipts state/done_inbox` 原样恢复 13+13（仅恢复已提交内容，PM 零生成/零改写，不违代写红线）；未恢复 sessions 陈旧 PENDING。pre_dispatch EXIT=0；派单 `派单-DS-DEV-080-v1单测状态目录隔离修复-开发.md`；§三 验收 J1 跑测试前后 git status diff=0 / J2 receipts+done_inbox 仍 13/13 且 md5 一致 / J3 目录不被删 / J4 既有用例不减且全绿 / J5 负向自证反例；§五 禁改台账/索引/流水/justified_exceptions.json/state_map.py，禁动任何真实状态文件，生产判定逻辑零改动；**上线前临时约定**：任何会话不得在仓库内跑 test_done_guard 或整套 v1 单测（须副本内跑）；R11 预取 DS-QA-242；结案预取 PM-1137；【PM-1141 执行中推进】交付件《交付-DS-DEV-080-v1单测状态目录隔离修复-开发.md》+ 取证 data/dsdev080/（before/after md5、status_before/after、j5_j1_summary）已落盘，但**DONE 回执未落盘**，任务卡仍 check，待开发补件；【PM-1146 粗评 PASS + 派 R11】PM /tmp 沙箱独立复跑 48+12+16 测全绿、实盘 receipts/inbox md5 不变；R11 DS-QA-242 已派（复核单落盘、todo 卡落盘、PENDING 投 QA）；【PM-1137 复核通过】R11 DS-QA-242 PASS_WITH_CAVEAT：沙箱 12/12+3/3 全过、E1 实盘三时点零差异、E2 HEAD 旧版沙箱负向复现（非引用日志）、E5 生产 safeio/v1bridge 零改；CAVEAT 沙箱模块路径属环境准备非代码缺陷；【结案回合 PM-1137】结案评审通过（对照 R11 报告，PM 签字 close）",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-DEV-080",
    "rounds_mentioning": 0,
    "evidence_level": null,
    "judged_rounds": [],
    "subject_rounds": [],
    "peak_level": null,
    "last_judged_round": null,
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-DEV-080",
    "deliverables": [
      {
        "name": "交付-DS-DEV-080-v1单测状态目录隔离修复-开发.md",
        "mtime": "2026-12-08T05:35:18Z",
        "epoch": 1796708118.9714758,
        "prefix": "交付-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-DS-QA-242-独立复核-DS-DEV-080-v1单测状态目录隔离修复-测试质量.md",
        "mtime": "2026-12-08T06:08:29Z",
        "epoch": 1796710109.3412488,
        "qa_order": "DS-QA-242",
        "order_timing": "ok",
        "order_file": "复核单-DS-QA-242-独立复核-DS-DEV-080-v1单测状态目录隔离修复-测试质量.md"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
