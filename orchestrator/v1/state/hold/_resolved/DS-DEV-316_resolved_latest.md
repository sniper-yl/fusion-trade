# HOLD：DS-DEV-316（索引 #644）

- 时间：2026-12-13T15:37:04Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 索引态倒退：当前 done（结案）vs 索引「待复核」——视为漂移，停单

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 644,
    "section": "DS",
    "status_raw": "**待复核**",
    "status_word": "待复核",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-DEV-316**（自流转适配层 M1+M2：适配器契约基类 + null/fs_queue 兜底 + age",
    "remark": "【PM-1350 派单】承接用户「按照任务全自动流转闭环的设计方案.md，分解任务并落地实现」。设计 §4 M1+M2：新增 `adapters/{base,null,fs_queue}.py`、`config/agents.yaml`、配置加载；`orchestrator.py` 等核心六文件零改动。R11 预取 DS-QA-291。【PM-1351 受理+粗评 PASS】PM 亲跑（干净 worktree apply、41 新用例 OK、84 显式用例 OK、全量 49 仅基线既有失败、selfcheck/board=0、核心六文件 diff=0）；已派 R11 DS-QA-291；投递受阻（旧 QA 会话 proto.sessionNotFound、两次新建会话执行 failed 且空输出、最小复现同败 → 平台执行面故障），卡片停 test（await_done），待平台恢复重投。【PM-1351 补记·闸门预演】交付件 Evidence Matrix 不合 close 闸门（`## 四、Evidence Matrix` + 表头缺 E 项/输出摘要/产物路径/mtime；仿真修正后校验通过）→ 通道恢复后先返工交付件（不改代码）再重走 R11。结案预取因 PM-1351 被受理回合占用，重算为 **PM-1355**",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-DEV-316",
    "rounds_mentioning": 3,
    "evidence_level": 3,
    "judged_rounds": [
      {
        "round": "回合 PM-1350 · 2026-12-13 · 自流转适配层分解：DS-DEV-316 派单（M1+M2）",
        "level": 1
      },
      {
        "round": "回合 PM-1351 · 2026-12-13 · DS-DEV-316 粗评 PASS（受理+派 R11 DS-QA-291）",
        "level": 3
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 PM-1350 · 2026-12-13 · 自流转适配层分解：DS-DEV-316 派单（M1+M2）",
        "level": 1,
        "rollback": false
      },
      {
        "round": "回合 PM-1351 · 2026-12-13 · DS-DEV-316 粗评 PASS（受理+派 R11 DS-QA-291）",
        "level": 3,
        "rollback": false
      }
    ],
    "peak_level": 3,
    "last_judged_round": "回合 PM-1351 · 2026-12-13 · DS-DEV-316 粗评 PASS（受理+派 R11 DS-QA-291）",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-DEV-316",
    "deliverables": [
      {
        "name": "交付-DS-DEV-316-自流转适配层基础M1M2-开发.md",
        "mtime": "2026-12-13T15:21:48Z",
        "epoch": 1797175308.1305757,
        "prefix": "交付-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-DS-QA-291-独立复核-DS-DEV-316-自流转适配层基础M1M2-测试质量.md",
        "mtime": "2026-12-13T15:32:08Z",
        "epoch": 1797175928.628021,
        "qa_order": "DS-QA-291",
        "order_timing": "no_order_file"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
