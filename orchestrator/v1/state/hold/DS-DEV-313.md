# HOLD：DS-DEV-313（索引 #640）

- 时间：2026-12-13T11:18:48Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 结案(5) ≠ 台账证据级 1（末判回合：回合 PM-1342 · 2026-12-13 · 六项待拍板事项落地（用户「采纳你的建议」）：文档单当回合执行 · DS-DEV-313 ）
- 读③ 索引「结案」但流转区无 交付-/裁定-/架构判定-DS-DEV-313*.md

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 640,
    "section": "DS",
    "status_raw": "**结案**",
    "status_word": "结案",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-DEV-313**（心跳入库：仓库内新增平台无关的心跳入口，各平台定时器指向它；同批删派单前置检查脚本里的旧目",
    "remark": "【PM-1342 派单】承接用户「采纳你的建议」（平台松耦合方案六项全做，心跳入库最先）。入口只做一件事：调一次 `advance`；单实例、日志按大小轮转、退出码透传、按自身位置定位仓库、无写死路径、不发通知。同批删 `scripts/pre_dispatch_check.sh` 第 12 行未使用的旧目录引用（白名单规则文件本体按用户决定留在原处，不挪不改）。在独立 worktree 开发、交付 patch；与 DS-DEV-311 / 312 无文件交集，可并行。R11 预取 DS-QA-288；收口预取 PM-1344。合入后由用户把定时器改指仓库内入口。 【PM-1345 补账结案】骨架证据闸门对本批存量交付件机械拒绝（缺 `## Evidence Matrix` 表头），结案结论承 PM-1343/1344 会话与 QA-281~290 报告（PASS），按用户点名动作A手动写回，详见台账 PM-1345。",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-DEV-313",
    "rounds_mentioning": 2,
    "evidence_level": 1,
    "judged_rounds": [
      {
        "round": "回合 PM-1342 · 2026-12-13 · 六项待拍板事项落地（用户「采纳你的建议」）：文档单当回合执行 · DS-DEV-313 ",
        "level": 1
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 PM-1342 · 2026-12-13 · 六项待拍板事项落地（用户「采纳你的建议」）：文档单当回合执行 · DS-DEV-313 ",
        "level": 1,
        "rollback": false
      }
    ],
    "peak_level": 1,
    "last_judged_round": "回合 PM-1342 · 2026-12-13 · 六项待拍板事项落地（用户「采纳你的建议」）：文档单当回合执行 · DS-DEV-313 ",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-DEV-313",
    "deliverables": [],
    "reports": [
      {
        "name": "复核报告-DS-QA-290-独立复核-DS-DEV-313-心跳入库与前置检查去旧目录引用-测试质量.md",
        "mtime": "2026-12-13T07:30:35Z",
        "epoch": 1797147035.8520648,
        "qa_order": "DS-QA-290",
        "order_timing": "no_order_file"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
