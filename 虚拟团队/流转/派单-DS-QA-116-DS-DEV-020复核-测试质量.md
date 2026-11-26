# 派单：DS-QA-116 · 独立复核 DS-DEV-020 监控盲区修复

> **单号**：DS-QA-116　**索引**：#432　**台账回合**：QA-116（测试/质量真独立会话自取）
> **派发角色**：PM　**承接角色**：**测试/质量（真独立会话，非代跑、非子代理）**
> **任务性质**：R11 独立复核　**立单时间**：2026-11-26　**优先级**：P1

---

## §一 复核对象

**被复核**：DS-DEV-020（L2 dsde116 判据加"样本日==今天"）
**交付件**：`虚拟团队/流转/交付-DS-DEV-020-监控盲区修复-开发.md`（09:44）
**改动**：`scripts/monitor_tasks.py`（+12 行，仅 `_dsde116` 区）、新增 `scripts/monitor_tasks_selftest_dev020.py`（6 用例）

## §二 复核点（独立复算，不采信交付件与 PM 粗评）

| # | 点 | 方法 | 标准 |
|---|---|---|---|
| C-1 | diff 范围 | `git diff HEAD scripts/monitor_tasks.py`（注意基线含 PM-586 已提交态）逐 hunk 核 | 仅 `_dsde116` 区，心跳/新鲜度等 6 类零触碰 |
| C-2 | 新判据逻辑 | 细读：交易日 && >09:31 && sample_date≠今天 → critical `l2:dsde116_stale`；确认 files 空路径在判据前早退、sample_date 解析失败（''≠今天）落 critical 合理 | 逻辑与派单 §一 一致、无旁路 |
| C-3 | 单测复跑 | `python -I scripts/monitor_tasks_selftest_dev020.py` | EXIT=0、6/6 |
| C-4 | 回归 | `python -I scripts/monitor_tasks_selftest.py` | 45/45 EXIT=0 |
| C-5 | **真实环境自证** | 今天即断链日：实跑 `--once --task l2_business_metrics` | 报 `l2:dsde116_stale` CRITICAL（显示 🔇 属 R-5 去重、jsonl 内 level=critical 即通过）；其余 4 项不误报 |
| C-6 | 不误报面 | mock 非交易日/未到 09:31/样本日=今天 三态（C-3 单测已含，可补抽测） | 全不触发 stale |
| C-7 | 零越权 | mode=ro、无新依赖、不碰 dsde20x 在办文件、不改索引主表 | 全守 |

## §三 R11 三机械

报告 mtime > 本复核单 > 交付件；首屏「测试/质量真独立会话」署名；取证 `data/dsqa116/independent_verification_summary.md` 可复跑。

## §四 已知留痕项（非阻断，核你复算是否认同）

采样点硬编码 09:31 + `_is_trading_day` 节假日误判面（派单口径明确不加交易日历）——交付件遗留 1 已登记，节假日 stale 误报理论存在；测试给"接受/建议增强"意见即可，不构成本单 FAIL。

## §五 结论分档

PASS / PASS_WITH_CAVEAT / FAIL（任一硬点不过退回）。交付后 PM 亲验采信 → DS-DEV-020 结案。

## §六 边界

全程只读、禁改代码/交付件、禁起子代理、索引仅文末追加。交付物：`复核报告-DS-QA-116-独立复核-DS-DEV-020监控盲区修复-测试质量.md` + `data/dsqa116/`。

---

*PM 派单 · 2026-11-26 · DS-QA-116*