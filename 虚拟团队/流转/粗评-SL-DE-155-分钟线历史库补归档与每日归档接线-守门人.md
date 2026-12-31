# 粗评：SL-DE-155 · 分钟线历史库补归档与每日归档接线 · 守门人

> 策略线守门人｜2026-12-31｜台账 SL-488（SL-489 补出本件并补签 r11）｜单号 SL-DE-155（索引 #5098）｜交付 `.4` 结论 **PASS**（A1–A8 全过、R1–R6 逐条有真实命令+输出+rc、Evidence Matrix 19 个 E 项 MD5 22/22 一致）。R11 另派 `SL-QA-166`（#5100）独立复核。

## 一、封章件与受理（outbox `SL-DE-155.4`，2026-12-31 17:55 seal）

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `虚拟团队/流转/派单-SL-DE-155-分钟线历史库补归档与每日归档接线-数据工程.md` | 39959 | 1798687189 | `44df6482e6e6b2aea5a0505d76342b63` |
| `虚拟团队/流转/_queue/outbox/SL-DE-155.4/交付-SL-DE-155-分钟线历史库补归档与每日归档接线-数据工程.md` | 28854 | 1798710902 | `6d89131f711f28ef0b044a06ea69e889` |
| `虚拟团队/流转/_queue/outbox/SL-DE-155.4/patch-SL-DE-155-4.patch` | 43149 | 1798707693 | `6a95de325ee48b7fbdb610c3288f7f83` |
| `虚拟团队/流转/_queue/outbox/SL-DE-155.4/DONE_SL-DE-155.md` | 247 | 1798710936 | `e566b4c2c0ef5b9f47e02dc4d7921c1b` |

- 第 2 次（`.2`）与第 3 次（`.3`）均粗评 FAIL 打回（SL-482 / SL-485）；本次为第 4 次（attempt=4），按 SL-485 四点 FAIL 逐项闭合。
- `_evidence/SL-DE-155/` 29 件齐全（顶层 25 件 + snapshots 4 件：a1–a8、r4、postcheck、pytest_output 等）＋ 主仓 `data/slde155/` 证据在位。
- 形式项：`interpreter_version_check.py` PASS（`.venv/bin/python` 3.14.10）；Evidence Matrix 含 19 个 E 项 + `解释器` 行，逐行 MD5 复核 22/22 一致；三必答声明齐全。

## 二、独立复测（守门人亲跑）

| 检查 | 方法 | 结果 |
|---|---|---|
| 解释器 | `.venv/bin/python scripts/interpreter_version_check.py 虚拟团队/流转/交付-SL-DE-155-分钟线历史库补归档与每日归档接线-数据工程.md` | PASS（3.14.10） |
| 单测 | `.venv/bin/python -m pytest tests/test_slde155_minute_archive.py -q`（证据 E1：`pytest_output.txt`） | 9 passed，rc=0；`do_precheck`/`do_snapshot` 已加 `out_dir` 隔离，测试不再写生产路径 |
| A1 预查重建 | `虚拟团队/流转/_evidence/SL-DE-155/a1_precheck_overlap.json`（E2） | target_count=37、est_rows_total=59,645,184、actual_rows_total=59,483,987、net_new_rows=59,483,987、hist_max=2026-11-09、overlap_days=[]、source_choice=local_lc；不再被夹具覆盖 |
| A2 幂等 | `_evidence/SL-DE-155/a2_run.log`（E19）+ `a2_md5_recheck.json`（E3） | 第 2 跑 2,165.1s、processed_files=11,196、before=after=1,605,603、net_new_rows=0；100 PK（seed=42）MD5 复核 md5_consistent=true、diff_keys=0（`a2_idempotent_initial.json` 未排序取样 false 保留审计） |
| A3 水位一致 | `_evidence/SL-DE-155/a3_consistency.json`（E4） | sync_state 1m/5m last_synced_date=2026-12-30 == hist_max=2026-12-30 == rt_max=2026-12-30，consistent=True |
| A4 3 票对拍 | `_evidence/SL-DE-155/a4_compare.json`（E5）+ `a4_rt_compare.txt`（E9） | sh600000 / sz301131 / sh600731：1m 8,880 行、5m 1,776 行、maxdiff=0、only_in=0；实时库同期 0 行（残卷对照值，如实报告） |
| A5 标签零第三套 | `_evidence/SL-DE-155/a5_agg.json`（E6）+ `a5_labels.json`（E7） | 37 日合计 59,483,987 行，全为 tdx_local/post_close/fact_retention；code_prefix/market/bar_time_len/nonpositive 均 0；OHLC 关系异常 1 行如实报告未造数 |
| A6 实时库只读 | `_evidence/SL-DE-155/a6_realtime_readonly.txt`（E8） | `mode=ro` + `PRAGMA query_only=ON`，无 `immutable=1`，仅写历史库连接 |
| A7 定时接线与告警 | `run_20261231_163102.json`（E10）+ 故障注入 `run_20261231_163116.json`（E11）+ `a7_fault_inject_alerts.jsonl`（E12） | 同批 `--only-steps S3b_minute_archive,S4_health_report,S5_failure_alert`：正常批 S3b ok rc=0 / S4 ok / S5 ok；故障注入 S3b failed rc=7 / S4 ok / S5 ok，告警 23 条含 21 critical |
| A8 快照合规 | `_evidence/SL-DE-155/a8_scope_check.txt`（E14）+ `a8_quick_check.txt`（E15） | `backup_scope_check.py --write-op` 两份均 PASS（sync_state 2 行 / min_bar 切片快照 0 行空表），quick_check=ok；12:15–12:17 夹具 manifest/快照已清，仅余 11:55 两份生产写前快照 |
| R1–R6 | 交付件 §三-B + `_evidence/SL-DE-155/` 逐条命令/输出/rc | 全部按预期拦截/告警（R1 幂等重跑 rc=0、R2 重叠快照回滚、R3 只读+锁超时、R4 db_snapshot rc=2 / backup_scope_check FAIL rc=2 / fail-closed、R5 残卷拒推 sync_state、R6 故障注入 critical 告警），无遗漏 |
| 范围 | `patch-SL-DE-155-4.patch`（3 文件） | `config/daily_chain.yaml` +9/-1、`scripts/slde155_archive_minute_history.py`（新增）、`tests/test_slde155_minute_archive.py`（新增），无越界文件 |

## 三、结论

**PASS**。SL-485 四点 FAIL 全部闭合（A1 预查重建不被覆盖、Evidence Matrix 19 E 项逐项行、A2/R1–R6 真实命令+输出+rc、A7 同批 S3b/S4/S5 正常与故障注入双跑、夹具快照清理）。粗评通过后按 R11 另取 `SL-QA-166`（#5100）派 QA 独立复核。按 SL-486 暂停口径本回合（SL-488）不签 r11；2026-12-31 18:18 用户批准恢复（`业务单恢复批准-20261231.md`）后，由 SL-489 补签 r11 并派 R11。
