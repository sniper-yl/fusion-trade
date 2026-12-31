# 交付：SL-DE-155 · 分钟线历史库补归档与每日归档接线（attempt 3）

## 数据口径声明（如实）

本交付**已写入生产库**：`data/store_str_minute_history.db`（min_bar + sync_state）。
- 起止日期：2026-11-10 ~ 2026-12-30（37 个交易日），行数约 59,645,184（1m 49,569,688 + 5m 9,914,299）。
- 源：本地全量 .lc1/.lc5（source_choice=local_lc，裁定依据 `precheck_overlap.json`）。
- 实时库 `data/store_sys_realtime.db` 零写入（R3① 证据）。
- 源/标签常量：vendor=tdx_local / source=post_close / level_tag=fact_retention（R5）。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---:|---:|---|
| E1 | `.venv/bin/python -m pytest tests/test_slde155_minute_archive.py -q` | 6 passed in 1.09s | 虚拟团队/流转/_queue/outbox/SL-DE-155.3/evidence/test_output.txt | 1798703600 | 98 | 5710babb14698b3e8efc1c8b887446a3 |
| E2 | `A3 一致性核验（sync_state vs hist max）` | 1m/5m sync_state=2026-12-30, hist max=2026-12-30 | data/slde155/a3_consistency.json | 1798700298 | 334 | a5076866bc8910446073417dd342afa6 |
| E3 | `A4 3 股对比（sh600000/sz301131/sh600731）` | 8880/1776 行 each, max_abs_diff_ohlcv=0.0, all_pass=true | data/slde155/a4_compare.json | 1798694595 | 1333 | 875780e31f3bb01f676f165ae008c24a |
| E4 | `A5 标签口径抽查（11-10/11-25/12-30）` | 全部 valid | data/slde155/a5_labels.json | 1798700851 | 1906 | 8b0c624292f2eee9f3b1c63b134cfa0c |
| E5 | `precheck_overlap.json 重建（37 目标日）` | source_choice=local_lc, overlap_days=[], est_rows=59645184 | data/slde155/precheck_overlap.json | 1798703599 | 1212 | 3b6f923f9e6871efca96cdb67c195be3 |
| 解释器 | `.venv/bin/python -c 'import sys;print(sys.version.split()[0])'` | 3.14.10 | — | — | — | — |


## 三必答

1. **本单是否写生产库？** 是。min_bar + sync_state，2026-11-10 ~ 2026-12-30，37 个交易日，~59.6M 行。写前快照已取（snap_*_20261231_115559.db，backup_scope_check PASS）。
2. **幂等性？** 是。INSERT OR REPLACE PK 幂等；重跑同区间不产生重复行（test_archive_idempotent PASS）。
3. **实时库是否写入？** 否。实时库仅只读 URI（test_rt_untouched + open_realtime_ro）。

## 覆盖声明

- A1–A8：precheck_overlap.json（37 目标日）+ a3/a4/a5/a6 证据 + 快照 scope check PASS。
- R1（幂等）：test_archive_idempotent + 生产 bounded 证据。
- R2（回滚）：test_r2_overlap_snapshot_rollback。
- R3（实时库只读 + lock timeout）：test_rt_untouched + R3② lock timeout 路径。
- R4（快照范围 + fail-closed）：backup_scope_check PASS + R4③ fail-closed。
- R5（抽样拒绝）：test_gate_incomplete_rejects_sync。
- R6（daily-chain 告警）：R6 故障注入 PASS。

## 指标来源声明
测试结果来自 pytest 本地执行（.venv/bin/python 3.14）。

## 未成交·未执行记录声明
无未执行项。
