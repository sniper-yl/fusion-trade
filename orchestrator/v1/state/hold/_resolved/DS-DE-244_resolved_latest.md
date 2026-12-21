# HOLD：DS-DE-244（索引 #505）

- 时间：2026-12-12T02:00:47Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 读② 台账无该单任何结论回合，索引却标「结案」（无依据）

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 505,
    "section": "DS",
    "status_raw": "**结案**",
    "status_word": "结案",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-DE-244**（PM 派·系统线 fund_flow 限流根治：S6 移出主链改独立长窗口 + 11-30/",
    "remark": "**新派单**（源端限流根治；不并入 #500，#500 验收第 3 条由本单结果决定）。单：`派单-DS-DE-244-fundflow限流根治-S6移出主链独立长窗口与两日缺口回补-数据工程.md`（PM 派，pre_dispatch EXIT=0；DS-DE 段前最大 243 取 244、台账号 **PM-823** 已 grep=0 自证并按 PM-804 先例入 PM 段、索引 #505 无命中；初稿误记 DE-245 已更正——该号后被数据工程 SL-DE-133 回合占用，取号偏差已消）。**根因（PM 实测）**：`rate_limit_log.txt` 163 条 RATE_LIMIT 连续 12:21–13:14、失败票号连续→IP 级持续限流；`run_20261201_132231.json` S6 `failed/-15/257.9s`；`checkpoint_20261130.json` 仅 25 票 ok（半截日 90% 门槛生效，DB 未写）；5,224 票×3s=4.4h 超主链窗口；fund_flow MAX=**11-27**，缺 **11-30、12-01 两交易日**（**11-28 为周六不在 trade_calendar**，前轮「三日缺口」系 PM 误判已更正）；单点 curl 实测 **HTTP=200/0.32s 含两缺口日行 → 源已恢复**。**备源结论（留痕不引入）**：`slde094_approx_fundflow.py` 文件头自禁入表（derived 不可作 admission/不可称双源）；DS-DE-092 证同花顺**结构性不可比**（零和 vs 非零和无共同字段）；PM-088 禁写双源交叉验证 → **维持东财单源，不换源不加源**。**五条**：R-1 S6 移出主链（清单驱动不改编排器核心）/ R-2 限流硬化（3s→5~8s+抖动、指数退避加 jitter、失败票续跑）/ R-3 `--target-dates 2026-11-30,2026-12-01` 补两日（**90% 半截日门槛禁放宽**）/ R-4 timer 单元文件+命令清单（**sudo 归用户**，错峰晚间/凌晨避开 12:00–16:00 高峰，`Persistent` 取值交用户确认）/ R-5 取证 `data/dsde244/`。**反例 4 条**：R1 非交易日 SKIP 零读写 / R2 <90% 中止写入 / R3 主链 steps 不含 S6 / R4 同 target-dates 重跑行数不增。**验收**：两日行数各落 **5,212~5,220**（对齐历史分布，池 5,224）+ fp_diff unexpected=[]。**§十 锁定**：协调线 / 结案编号 **PM-825**（PM-824 已锁 DS-DEV-042）/ `data/` 与 web/ 不入 git。**交付后必派 R11**。→台账 PM-823。**【PM 实测 23:11：交付件不存在，无法受理/粗评/派 R11】** 用户报「已完成」，实测不符：①`ls 虚拟团队/流转/",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-DE-244",
    "rounds_mentioning": 0,
    "evidence_level": null,
    "judged_rounds": [],
    "subject_rounds": [],
    "peak_level": null,
    "last_judged_round": null,
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-DE-244",
    "deliverables": [
      {
        "name": "交付-DS-DE-244-fundflow限流根治与两日缺口回补-数据工程.md",
        "mtime": "2026-12-01T15:12:38Z",
        "epoch": 1796137958.2115724,
        "prefix": "交付-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-DS-QA-200-独立复核-DS-DE-244-fundflow限流根治与两日缺口回补-测试质量.md",
        "mtime": "2026-12-05T05:05:50Z",
        "epoch": 1796447150.9409113,
        "qa_order": "DS-QA-200",
        "order_timing": "no_order_file"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
