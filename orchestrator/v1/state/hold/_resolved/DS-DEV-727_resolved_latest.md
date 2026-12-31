# HOLD：DS-DEV-727（索引 #744）

- 时间：2026-12-31T03:45:58Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 三源不一致：索引级 结案(5) ≠ 台账证据级 3（末判回合：回合 PM-1786 · 2026-12-30 · DS-DEV-740 粗评 PASS 转待复核 · DS-DEV-727 粗评 PASS）

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 744,
    "section": "DS",
    "status_raw": "**结案**",
    "status_word": "结案",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-DEV-727**（PM 派·系统线 CodeBuddy 唤醒通道 qa 灰度：新增 `adapters/co",
    "remark": "【PM-1713 派单】用户指示按《顾问规格-CodeBuddy唤醒通道灰度-qa先行-MUSE.md》；C1–C5；qa 连续 3 张真实单观察期后再报扩围。改动面 `orchestrator/v1/adapters/` + `orchestrator/v1/config/agents.yaml` qa 段；conflict_check 与 725/726 逐对 OK，可并行，SYS-9/10 顺序不变。【PM-1722 退件】`.2` E4 回归不实 + 3 项真实回归，已补发 `.3`。【PM-1725 粗评 FAIL】`.3` 代码修复与机械项全过（基线 3F/700P vs 打 patch 3F/714P，失败集同基线；E8 去专名零豁免；A4/E7 期望随灰度更新；导出已补齐），但 C1/C2/C3/C5 真实 qa 唤醒验收 NOT_MET（queue_monitor 硬编码 zcode、wakeup 停用、无 CODEBUDDY_BIN、无真实 qa 票），属架构边界阻塞；不派 R11、不结案，转「暂缓」待用户裁定 A/B/C。【PM-1777 受理+粗评签字】`.3` 交付齐全受理通过；粗评 FAIL 按 PM-1725 口径不推翻（review FAIL 签字，卡回 dev 补验）。【PM-1778】731（#749）已结案入库（`ae5eeb43`+`c9c64fee` 在 HEAD），C1/C2/C3/C5 阻塞解除；§二 指纹按 WT 实物刷新并补 §二-补 attempt 4；补发 `.5` 票（stage=dev, attempt=5；`.4` 因 stage=check 离态被 DS-DEV-362 骨架 auto-void）对 731-wired HEAD（`db4395e3`）重测 C1–C5 → 执行中。 【PM-1786 受理+粗评 PASS】交付 `.5` seal 22:26；patch 基线 `db4395e3` git apply rc=0；隔离 worktree 复跑 89 passed；粗评 `粗评-DS-DEV-727-CodeBuddy唤醒通道qa灰度-PM.md`；R11 单 DS-QA-378（#771）已派。",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-DEV-727",
    "rounds_mentioning": 12,
    "evidence_level": 3,
    "judged_rounds": [
      {
        "round": "回合 PM-1713 · CodeBuddy 唤醒通道 qa 灰度新开发单（PM，2026-12-29）",
        "level": 1
      },
      {
        "round": "回合 PM-1725 · 2026-12-29 · DS-DEV-727打回·暂缓待裁定（粗评 FAIL，代码修复全过，C1/C2/C3/C",
        "level": 0
      },
      {
        "round": "回合 PM-1778 · 2026-12-30 · DS-DEV-727 补验复跑 attempt 4 派发（执行中）",
        "level": 2
      },
      {
        "round": "回合 PM-1779 · 2026-12-30 · DS-DEV-727 重发 dev 票 DS-DEV-727.5（执行中）",
        "level": 2
      },
      {
        "round": "回合 PM-1786 · 2026-12-30 · DS-DEV-740 粗评 PASS 转待复核 · DS-DEV-727 粗评 PASS",
        "level": 4
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 PM-1713 · CodeBuddy 唤醒通道 qa 灰度新开发单（PM，2026-12-29）",
        "level": 1,
        "rollback": false
      },
      {
        "round": "回合 PM-1725 · 2026-12-29 · DS-DEV-727打回·暂缓待裁定（粗评 FAIL，代码修复全过，C1/C2/C3/C",
        "level": 0,
        "rollback": true
      },
      {
        "round": "回合 PM-1778 · 2026-12-30 · DS-DEV-727 补验复跑 attempt 4 派发（执行中）",
        "level": 2,
        "rollback": false
      },
      {
        "round": "回合 PM-1779 · 2026-12-30 · DS-DEV-727 重发 dev 票 DS-DEV-727.5（执行中）",
        "level": 2,
        "rollback": false
      },
      {
        "round": "回合 PM-1786 · 2026-12-30 · DS-DEV-740 粗评 PASS 转待复核 · DS-DEV-727 粗评 PASS",
        "level": 3,
        "rollback": false
      }
    ],
    "peak_level": 4,
    "last_judged_round": "回合 PM-1786 · 2026-12-30 · DS-DEV-740 粗评 PASS 转待复核 · DS-DEV-727 粗评 PASS",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-DEV-727",
    "deliverables": [
      {
        "name": "交付-DS-DEV-727-CodeBuddy唤醒通道qa灰度-开发.md",
        "mtime": "2026-12-31T03:43:54Z",
        "epoch": 1798688634.5590115,
        "prefix": "交付-"
      },
      {
        "name": "复核报告-DS-QA-378-R11独立复核-DS-DEV-727-CodeBuddy唤醒通道qa灰度-测试质量.md",
        "mtime": "2026-12-31T03:45:15Z",
        "epoch": 1798688715.3239808,
        "prefix": "复核报告-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-DS-QA-378-R11独立复核-DS-DEV-727-CodeBuddy唤醒通道qa灰度-测试质量.md",
        "mtime": "2026-12-31T03:45:15Z",
        "epoch": 1798688715.3239808,
        "qa_order": "DS-QA-378",
        "order_timing": "ok",
        "order_file": "派单-DS-QA-378-R11独立复核-DS-DEV-727-CodeBuddy唤醒通道qa灰度-测试质量.md"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
