# PM 粗评 · DS-DEV-725 · SYS-9 模型健康熔断（attempt 4 · R7 整改重交）

> **性质**：PM 粗评，**非独立复核**（R11 由 DS-QA-363 承接）。
> **粗评人**：PM｜**粗评时间**：2026-12-30｜**回合**：PM-1772
> **对象**：`_queue/outbox/DS-DEV-725.4/`（交付件 9,942B / `d9926d7c…`、patch 10,356B / `d5093a66…`、`DONE_DS-DEV-725.md` 255B、evidence/ 6 件）
> **派单依据**：`派单-DS-DEV-725-SYS9模型健康熔断-开发.md`（含 R7 更正注记 PM-1710，优先于前文）；#740

## 一、粗评方法

只读核对 + 在独立 worktree `.worktrees/DS-DEV-725`（detached `bfa37576`）实跑；主仓残留与并行在途现场未碰。

## 二、核对项

| # | 项 | PM 核对结果 |
|---|---|---|
| 1 | 交付物齐全 | 交付件 + patch（2 文件：`scripts/model_health.py` +133/−9 级、`test_sys9_model_health.py` +133）+ DONE + evidence 齐，封章在位 |
| 2 | patch 可干净应用 | `git archive bfa37576` 临时树 `git apply --check` → **APPLY_OK** |
| 3 | 四件基线 4/4 | worktree 基线四件与派单 §二 一致（`model_health.py` 17739B `502a3fb4…`、`model_health.yaml` 1126B `0a78a61d…`、`queue_monitor.py` 56915B `0c19978a…`、`test_sys9_model_health.py` 10329B `c2a0ff62…`） |
| 4 | 修改后指纹 | `model_health.py` 18179B `194b697a…`、`test_sys9_model_health.py` 17033B `42e43d6f…`（`config`/`queue_monitor` 未改，与交付 C1 表一致） |
| 5 | R7 回归实跑 | `PYTHONPATH=scripts:. pytest orchestrator/v1/tests/test_sys9_model_health.py -q` → **29 passed**（含 7 条 `test_r7_*`：已认领但本轮命中错误签名记死、无签名认领不误杀、单次轮询只计一次、连续 2 次死亡熔断+alarm、半开探针命中签名重新计时、半开干净认领恢复、默认关零行为变化） |
| 6 | 全量回归实跑 | `PYTHONPATH=scripts:orchestrator/v1:. pytest orchestrator/v1/tests -q` → **711 passed, 2 skipped, 97 subtests**（91.7s）；交付 E3-A 的 707/3 failed 系缺 G-4 实盘夹具，已如实列明 |
| 7 | 边界 | 只动 `scripts/model_health.py` + 单测两件；`config/model_health.yaml` 未改（`enabled=false` 默认关）、`scripts/queue_monitor.py` 未改（4 处接线沿用基线）；主仓 `.2` 残留未碰；实盘 `alarm.jsonl` 已被回归运行写入，PM 粗评后已 `git checkout --` 恢复 worktree 基线 |

## 三、结论

**粗评通过**，转 R11 独立复核（**DS-QA-363**，#742，暂缓 → 唤醒）。R11 重点核：R7 双条件（无认领超窗 **或** 本轮日志命中错误签名均记死，已认领不遮蔽）；C1–C9 逐条；默认关零行为变化；`alarm.jsonl` 格式兼容；全量回归绿。
