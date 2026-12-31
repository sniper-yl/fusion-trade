# 复核报告：SL-QA-166 · R11 独立复核 SL-DE-155（分钟线历史库补归档与每日归档接线）

> **单号**：SL-QA-166（#5100，策略线）｜**台账回合**：SL-489 立单
> **被复核单**：SL-DE-155（#5098，数据工程交付 `.4`）
> **复核角色**：测试/质量（QA，SL-QA-*）
> **复核时间**：2026-12-31 20:05
> **结论**：**PASS_WITH_CAVEAT**（3 条非阻塞 CAVEAT，见 §四）
> **性质**：R11 独立复核（纯只读：不写生产库、不改现役源码、不跑回测/OOS、不耗试验格/R3）
> **复核基线**：主仓 clean HEAD `025663eb` + patch（`.worktrees/SL-QA-166` 独立复跑；不以主仓工作区现值作依据）

---

## §一 取件自检五要素

| # | 要素 | 确认 |
|---|------|------|
| 1 | 单号 | SL-QA-166，票 `_queue/claimed/qa/SL-QA-166.1.md`，attempt=1，role=qa / stage=check / P0 |
| 2 | 角色 | 测试/质量（QA） |
| 3 | 指针 | `虚拟团队/流转/派单-SL-QA-166-独立复核-SL-DE-155-分钟线历史库补归档与每日归档接线-测试质量.md` |
| 4 | 交付物目录 | `虚拟团队/流转/_queue/outbox/SL-QA-166.1/`（本报告 + `DONE_SL-QA-166.md` + `_evidence/SL-QA-166/`） |
| 5 | 盖章 | `queue_ticket.py seal`（机械体检 fail-closed） |

## §二 逐条核查（C1–C10）

### C1 封章件形式与指纹独立复算 — PASS

独立复算（`C1_fingerprint_verify.txt`）：

| 件 | size(B) | mtime | MD5 复算 | 期望 | 匹配 |
|---|---|---|---|---|---|
| 交付 `.4` | 28854 | 1798710902 | `6d89131f711f28ef0b044a06ea69e889` | 同 | ✓ |
| patch `.4` | 43149 | 1798707693 | `6a95de325ee48b7fbdb610c3288f7f83` | 同 | ✓ |
| DONE_SL-DE-155 | 247 | 1798710936 | `e566b4c2c0ef5b9f47e02dc4d7921c1b` | 同 | ✓ |
| 派单-SL-DE-155 | 39959 | 1798687189 | `44df6482e6e6b2aea5a0505d76342b63` | 同 | ✓ |
| 粗评-SL-DE-155 | 5329 | 1798717995 | `cee30cbe6daac0b0cee89468e75e7a83` | 同 | ✓ |

- `_evidence/SL-DE-155/` 实测 29 件（顶层 25 + `snapshots/` 4），与派单 §四 C1 口径一致；流转根与 outbox `.4/evidence/` `diff -rq` 全同（`IN_SYNC`）。
- DONE front-matter：`task_id/tid=SL-DE-155`、`role=de`、`stage=dev`、`attempt=4`、`status=done`，与票面一致。

**C1 通过**。

### C2 patch 对 clean HEAD 独立复跑 — PASS

- `git worktree add .worktrees/SL-QA-166 HEAD`（HEAD=`025663eb`）；
- `git apply --check 虚拟团队/流转/patch-SL-DE-155-4.patch` → rc=0；`git apply` 成功；
- `git diff --stat`：仅 `config/daily_chain.yaml` **+9/-1**；新增 `scripts/slde155_archive_minute_history.py`（643 行）、`tests/test_slde155_minute_archive.py`（298 行）；
- patch 仅含上述 3 文件，无越界文件（`C2_patch_apply.txt`）。

**C2 通过**。

### C3 交付件形式与 Evidence Matrix 独立复算 — PASS

- 首行 `# 交付：SL-DE-155 · 分钟线历史库补归档与每日归档接线` 在位；
- 三必答声明三个字段名（`数据口径声明` / `指标来源声明` / `未成交·未执行记录声明`）字面在位；
- `interpreter_version_check.py <交付>` → `VERDICT: PASS - 解释器行版本 3.14.10（3.14.x）`，rc=0；
- Evidence Matrix 实有 **22 个 E 项（E1–E22）** + `解释器` 行；逐行复算产物路径存在、size、mtime、MD5 全部一致（`E_rows: 22 bad: 0`，`C3_matrix_verify.txt`）。

**C3 通过**（CAVEAT-2 见 §四：交付正文称「18 个 E 项」与实际 22 行不一致，属文案计数笔误）。

### C4 A1 补归档范围与重叠预查 — PASS

- `a1_precheck_overlap.json` 关键字段独立读取：`target_count=37`、`est_rows_total=59,645,184`、`actual_rows_total=59,483,987`、`net_new_rows=59,483,987`、`hist_max_trade_date=2026-11-09`、`rt_max_trade_date=2026-12-30`、`rt_latest_day_codes=600`、`overlap_days=[]`、`source_choice=local_lc`、`local_stock_files_1m=5597`、`local_stock_files_5m=5599`；含 `rebuild_note` 说明基于不可变写前证据重建。
- 生产库只读有界核（`mode=ro&immutable=1`，`C4_a1_and_db_check.txt`）：
  - `sync_state`：`1m 2026-12-30 rows=49,569,688`、`5m 2026-12-30 rows=9,914,299`；
  - `MAX(trade_date)=2026-12-30`；
  - 抽 3 日有界行数（`WHERE trade_date=? GROUP BY freq`，走 `idx_min_bar_trade_date`）：
    - 2026-11-10：1m=1,337,760 / 5m=267,843
    - 2026-11-25：1m=1,339,923 / 5m=267,987
    - 2026-12-30：1m=1,340,883 / 5m=268,179
    三日均与 `postcheck.json` 的 `day_stats` 逐项一致；
  - `postcheck.json` 37 日汇总 `sum1m=49,569,688`、`sum5m=9,914,299`、合计 `59,483,987`，`gate` 37 日 `pass` 全 True。
- 未做全表 `COUNT(*)`；查询全部按 `trade_date` 有界。

**C4 通过**。

### C5 A2 幂等可重跑 — PASS

- `a2_run.log`：`[rerun] status=ok processed=11196 2165.1s`，`before/after rows=1,605,603`、`net_new_rows=0`、`rows_consistent=true`；
- `a2_md5_recheck.json`：`sample=100 seed=42 md5_consistent=true diff_keys=[]`，15 业务字段（排除 `ingested_at`），`sample_sql` 带 `ORDER BY code,freq,bar_time`；
- `a2_idempotent_initial.json` 保留初次 `md5_consistent=false` 审计原样，说明根因（取样 SQL 未排序），未改写；
- 代码核对：`INSERT OR REPLACE INTO min_bar`（PK `code,freq,trade_date,bar_time`），`sync_state` 用 `INSERT OR REPLACE`；幂等成立；
- 单测独立复跑：主仓 `.venv/bin/python -m pytest tests/test_slde155_minute_archive.py -q` → **9 passed**；worktree `.worktrees/SL-QA-166` → **8 passed, 1 failed**（`test_r2_overlap_snapshot_rollback` 硬编码 `PROJECT_ROOT/.venv/bin/python`，worktree 无 `.venv` 导致 `FileNotFoundError`），见 CAVEAT-1。

**C5 通过**（带 CAVEAT-1）。

### C6 A3/A4/A5 数据与口径 — PASS

- `a3_consistency.json`：`sync_state 1m/5m last_synced_date=2026-12-30 == hist_max=2026-12-30 == rt_max_trade_date=2026-12-30`，`consistent=true`（生产库只读复核 `sync_state` 与 `MAX(trade_date)` 一致）；
- `a4_compare.json`：3 票（sh600000/sz301131/sh600731）1m 8880 行、5m 1776 行、`max_abs_diff_ohlcv=0.0`、`only_in_hist_pk=0`、`only_in_src_pk=0`、`all_pass=true`；`a4_rt_compare.txt` 如实记实时库残卷 3 票区间计数 0；
- `a5_agg.json`：37 日 `total=59,483,987`，标签分组仅 `tdx_local|post_close|fact_retention`，`zero_third_set=true`；`bad_counts` 仅 `ohlc_relation=1`；`a5_labels.json` 抽样 3 日标签与 11-09 基线一致；
- OHLC 异常 1 行（`bj899601` 1m 2026-12-30 1500：high=low=1318.6899 < close=1318.6999）经生产库只读复核存在，与 `a5_bad_ohlc_rows.json` 一致；按派单「如实报告源自身异常行数，禁造数插值」未改动。

**C6 通过**。

### C7 A6 实时库零删改 — PASS

静态读核 `.worktrees/SL-QA-166/scripts/slde155_archive_minute_history.py`（`C7_static_readonly.txt`）：

- 实时库唯一连接：`rt = sqlite3.connect(f"file:{REALTIME_DB}?mode=ro", uri=True, timeout=60)` + `PRAGMA query_only=ON`（L226/L227）；无 `immutable=1` 读活库；
- 全部写语句（`INSERT OR REPLACE` 历史库 min_bar/sync_state、切片快照临时库 `INSERT`）均不作用于实时库；对实时库无 `INSERT/UPDATE/DELETE/REPLACE/DROP/VACUUM`；
- `a6_realtime_readonly.txt` 与代码一致；`postcheck.json` 记 `A6_realtime_zero_write.write_stmts_to_realtime=0`。

**C7 通过**。

### C8 A7 定时接线与失败告警 — PASS

- `config/daily_chain.yaml` YAML 解析合法（20 steps）；`S3b_minute_archive`：`type=command`、`cmd=".venv/bin/python scripts/slde155_archive_minute_history.py --daily"`、`depends_on=["S1_daily_increment"]`；
- `S4_health_report.depends_on` 含 `S3b_minute_archive` 且 `must_run=true`；`S5_failure_alert.must_run=true`；
- `a7_daily_chain_run.json`：`S3b ok rc=0 / S4 ok / S5 ok`；
- `a7_fault_inject_run.json`：`S3b failed rc=7 / S4 ok / S5 ok`；`a7_fault_inject_alerts.jsonl` 23 行，`"level": "critical"` 21 条，含 `S3b_minute_archive 状态=failed`（ts 2026-12-31T16:31:16）；
- 未实跑会写生产历史库的 `--daily`；独立复核仅读证据与解析 YAML（`C8_yaml_and_a7.txt`）。

**C8 通过**（CAVEAT-2 附注：交付正文称「仅此 10 行新增」，实测 diff 为 +9/-1）。

### C9 A8 快照与 R1–R6 反例 — PASS

- 独立复跑 `backup_scope_check.py --snapshot <11:55 两份快照> --declared sync_state / min_bar --write-op`：两份均 `verdict=PASS`、`mode=table`、rc=0（sync_state 12288B rows=2；min_bar 16384B rows=0）；
- 两份快照 `PRAGMA quick_check` 均 `ok`；
- `data/slde155/` 中生产写前快照仅 11:55:59 两份（含 manifest），无 `.pytest_tmp` 夹具快照残留（目录另含本单工作证据脚本/JSON，属交付 §五如实说明范围）；
- R4 独立复跑：`db_snapshot.py` 整库模式缺 `--full-db-reason` → 拒绝 rc=2（输出同交付）；`backup_scope_check.py` 对 full 模式/无 manifest 快照 → `FAIL` rc=2（fail-closed）；
- R1/R2/R3/R5/R6 与交付 §三-B 的构造/输出/rc 对照，证据文件 `pytest_output.txt`、`a2_md5_recheck.json`、`a7_fault_inject_*` 均在位一致；
- 82G 红线：本复核仅用只读 URI 按 `trade_date` 有界查询（单日 GROUP BY 走 `idx_min_bar_trade_date`），无全表 `COUNT(*)`、无 `PRAGMA integrity_check`、无 `VACUUM`、无 `DROP`（`C9_snapshot_scope_r4.txt`）。

**C9 通过**。

### C10 独立性与结论 — PASS

- 未采信 dev 自证：全部 5 件指纹、Evidence Matrix 22 项、patch 应用、pytest、YAML 解析、快照 scope/quick_check、R4 反例均在本会话独立复算/复跑；
- 生产库复核为只读有界查询（3 日行数、sync_state、MAX、异常行）；
- 逐项给 PASS/FAIL + 证据；结论 `PASS_WITH_CAVEAT`（见 §四）；文末独立性声明。

**C10 通过**。

## §三 三必答

- **数据口径声明**：本复核为只读核查。被复核单已向生产库 `data/store_str_minute_history.db`（`min_bar` + `sync_state`）写入 2026-11-10~2026-12-30 共 37 个交易日 59,483,987 行，标签 `tdx_local/post_close/fact_retention` 与 11-09 基线一致，零第三套复权口径；本复核自身未写任何库、未改任何数据。
- **指标来源声明**：本报告所有数字来自本会话实跑输出与仓内实跑产物（见 Evidence Matrix 与 `_evidence/SL-QA-166/`）；生产库仅 `mode=ro&immutable=1` 按 `trade_date` 有界查询；无手填数字。
- **未成交·未执行记录声明**：本复核纯只读，无下单/成交/撤单，无写库、无改码、无回测/OOS、未耗试验格/R3；未执行全表 `COUNT(*)`、`PRAGMA integrity_check`、`VACUUM`、`DROP`、重建、实时库写操作。

## §四 CAVEAT（非阻塞，供结案参考）

1. **CAVEAT-1（测试可移植性）**：`tests/test_slde155_minute_archive.py:224` 硬编码 `M.PROJECT_ROOT / ".venv/bin/python"`。独立 worktree（无 `.venv`）复跑为 8 passed / 1 failed（`test_r2_overlap_snapshot_rollback` 抛 `FileNotFoundError`）；主仓复跑 9 passed。属测试环境假设，不影响归档逻辑与数据结论。
2. **CAVEAT-2（交付文案计数笔误）**：交付 §一 写「含解释器行 + 18 个 E 项」，实际 Evidence Matrix 为 22 个 E 项（E1–E22，全部复算一致）；三必答/§三-A 称配置「+10 行新增」，实际 diff 为 +9/-1（派单 C2 口径即 +9/-1）。无实质影响。
3. **CAVEAT-3（源数据残留异常行）**：A5 如实报告 1 行 OHLC 关系异常（`bj899601` 1m 2026-12-30 1500，high=low<close），经生产库只读复核确认存在；按派单「禁造数插值」未改动，属源数据质量残留提示。

## §五 结论

SL-DE-155（分钟线历史库补归档与每日归档接线）交付 `.4` 经 R11 独立复核：**PASS_WITH_CAVEAT**。
C1–C10 全部通过；3 条 CAVEAT 均非阻塞，不改变数据正确性与写库合规结论。

---

## 独立性声明

本复核由测试/质量（QA）角色独立执行，未参与 SL-DE-155 的设计、实现或数据写入；所有指纹、证据、测试、配置与数据库只读核查均在本会话独立复算/复跑，未采信交付方自证；未修改任何现役源码、生产库数据或证据原件。

---

## Evidence Matrix
| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | `.venv/bin/python -V` | 3.14.10 | `虚拟团队/流转/_queue/outbox/SL-QA-166.1/_evidence/SL-QA-166/E0_interpreter.txt` | 1798718583 | 42 | b5289f2a2e2fb45b89ffbd7079b0c91a |
| E1 | `md5sum 虚拟团队/流转/_queue/outbox/SL-DE-155.4/* ; diff -rq 虚拟团队/流转/_evidence/SL-DE-155 虚拟团队/流转/_queue/outbox/SL-DE-155.4/evidence` | 5/5 MD5 匹配；evidence 29 件；IN_SYNC rc=0 | `虚拟团队/流转/_queue/outbox/SL-QA-166.1/_evidence/SL-QA-166/C1_fingerprint_verify.txt` | 1798718656 | 1090 | a16fedeb0fd8ea75a1ae851eaea57549 |
| E2 | `git worktree add .worktrees/SL-QA-166 HEAD; git apply --check 虚拟团队/流转/patch-SL-DE-155-4.patch; git apply 虚拟团队/流转/patch-SL-DE-155-4.patch; git diff --stat` | apply rc=0；3 文件，yaml +9/-1，新增 643+298 行 | `虚拟团队/流转/_queue/outbox/SL-QA-166.1/_evidence/SL-QA-166/C2_patch_apply.txt` | 1798718656 | 563 | 3e55839196158cb2820e996cad85c2bc |
| E3 | `.venv/bin/python scripts/interpreter_version_check.py 虚拟团队/流转/_queue/outbox/SL-DE-155.4/交付-SL-DE-155-分钟线历史库补归档与每日归档接线-数据工程.md` | VERDICT PASS，3.14.10 rc=0 | `虚拟团队/流转/_queue/outbox/SL-QA-166.1/_evidence/SL-QA-166/C3_interpreter_check.txt` | 1798718583 | 125 | add93923a0c09db54c31cc923b4d5250 |
| E4 | `.venv/bin/python -c "import hashlib,os,pathlib; ..."  # Evidence Matrix 逐行复算与三必答字段检查` | E_rows=22 bad=0；三字段齐；首行正确 rc=0 | `虚拟团队/流转/_queue/outbox/SL-QA-166.1/_evidence/SL-QA-166/C3_matrix_verify.txt` | 1798718656 | 249 | 60c82c46361014f694b8b7268502ffa0 |
| E5 | `.venv/bin/python -c "import json,sqlite3; ..."  # a1 字段读取与生产库只读有界查询` | 37 日/59,483,987 行；3 日行数与 postcheck 一致；异常行存在 rc=0 | `虚拟团队/流转/_queue/outbox/SL-QA-166.1/_evidence/SL-QA-166/C4_a1_and_db_check.txt` | 1798718656 | 1138 | 38adc25ee60fd733ee2e4f55e5be28ac |
| E6 | `.venv/bin/python -m pytest tests/test_slde155_minute_archive.py -q` | 主仓 9 passed rc=0；worktree 8 passed 1 failed（.venv 缺失，CAVEAT-1） | `虚拟团队/流转/_queue/outbox/SL-QA-166.1/_evidence/SL-QA-166/C5_pytest.txt` | 1798718656 | 549 | b9d015f1534d4c08b61f537803cff489 |
| E7 | `grep -n "query_only" scripts/slde155_archive_minute_history.py ; grep -n "INSERT" scripts/slde155_archive_minute_history.py` | rt mode=ro+query_only=ON；无 immutable；写仅历史库/快照 rc=0 | `虚拟团队/流转/_queue/outbox/SL-QA-166.1/_evidence/SL-QA-166/C7_static_readonly.txt` | 1798718656 | 1384 | 929a8af2f9f0d39c2a09e4d8a71f913d |
| E8 | `.venv/bin/python -c "import yaml,json; ..."  # YAML 解析与 A7 运行 JSON/告警统计` | S3b/S4/S5 字段合规；ok/failed rc=7；critical=21 rc=0 | `虚拟团队/流转/_queue/outbox/SL-QA-166.1/_evidence/SL-QA-166/C8_yaml_and_a7.txt` | 1798718656 | 1081 | b81e00e1362deccc4290107b1e5ddb8b |
| E9 | `.venv/bin/python scripts/backup_scope_check.py --snapshot 虚拟团队/流转/_evidence/SL-DE-155/snapshots/snap_sync_state_20261231_115559_20261231_115559.db --declared sync_state --write-op --json` | 两快照 PASS rc=0；quick_check ok；R4 fail-closed（预期拒绝，见 C9） | `虚拟团队/流转/_queue/outbox/SL-QA-166.1/_evidence/SL-QA-166/C9_snapshot_scope_r4.txt` | 1798718656 | 1016 | 7976b7104290fa1150c655e9c5b7b3b9 |
