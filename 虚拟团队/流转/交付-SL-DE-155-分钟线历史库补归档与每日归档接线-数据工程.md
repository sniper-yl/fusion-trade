# 交付：SL-DE-155 · 分钟线历史库补归档与每日归档接线

> 第 4 次交付（attempt 4 · dev 段 · 返工单：受理 SL-485 粗评 FAIL）。
> 唯一权威派单：`虚拟团队/流转/派单-SL-DE-155-分钟线历史库补归档与每日归档接线-数据工程.md`
> 执行日期：2026-12-31 · 角色：数据工程（de）· 下列路径一律相对仓库根

## 三必答声明

- **数据口径声明**：本交付**已写入生产库** `data/store_str_minute_history.db`（表 `min_bar` + `sync_state`）。
  - 区间 **2026-11-10 ~ 2026-12-30 共 37 个交易日**（执行时实时库 `min_bar` 最新交易日 2026-12-30），实际写入 **59,483,987 行**（1m 49,569,688 + 5m 9,914,299）；写前目标区间重叠 **0 行**，净增 **59,483,987 行**。
  - `sync_state` 写后：`1m last_synced_date=2026-12-30 rows=49,569,688`、`5m last_synced_date=2026-12-30 rows=9,914,299`；写前（写前快照）`1m/5m last_synced_date=2026-11-09 rows=179,789,136 / 198,917,846`。
  - 源：**本地全量 `.lc1/.lc5`**（`source_choice=local_lc`，1m 文件 5597、5m 文件 5599）；实时库 `data/store_sys_realtime.db` 2026-12-30 仅 600 只 1m 代码的抽样残卷（低于 80% 全量阈值），故不采用实时库源。
  - 标签/字段常量：`vendor='tdx_local'`、`source='post_close'`、`level_tag='fact_retention'`（与 11-09 基线一致，**零第三套**）；`code` 带 `sh/sz/bj` 前缀、`market` 与之一致、`bar_time` 4 位 HHMM。
  - 未改 `adj_factor`、未引入任何复权口径；未 `VACUUM` / 全库 `PRAGMA integrity_check` / `DROP` / 重建 `min_bar` 或索引 / 全表 `COUNT(*)`；未改 `scripts/db_snapshot.py`、`scripts/backup_scope_check.py`。
  - 正式 `config/daily_chain.yaml` 只新增 `S3b_minute_archive` 一个步骤（+10 行），其它步骤未改。

- **指标来源声明**：本文所有数字均来自仓内实跑产物与真实命令输出，路径与 `mtime/size/MD5` 见文末 Evidence Matrix；A1 报告为**重建**（原因见 §三-A A1），重建说明写入报告 `rebuild_note` 字段；原始写前证据（快照 manifest、写前 sync_state 快照、写前切片快照 0 行）保留在 `虚拟团队/流转/_evidence/SL-DE-155/snapshots/`。无未查证、无手填数字。

- **未成交·未执行记录声明**：本单为历史分钟线数据归档，**不存在任何下单/成交/撤单**（无交易意图与交易动作）。未执行事项：全库 `COUNT(*)`、`PRAGMA integrity_check`、`VACUUM`、`DROP`、全表重建、实时库写操作、复权因子改动；**预期非零 rc 项**：R4① `db_snapshot.py` 拒写 `rc=2`、R4② `backup_scope_check.py` FAIL `rc=2`（均为期望拒绝证据，非失败）；R6 故障注入只使用临时 `--config` 副本 `/tmp/slde155_fi_config.yaml` 与临时告警文件，正式配置与正式告警文件未污染。

## 一、返工闭合对照（SL-485 粗评 FAIL → attempt 4）

| # | SL-485 FAIL 点 | 本轮闭合 |
|---|---|---|
| 1 | A1 预查报告自相矛盾（est/actual 混写）、12:12 原报告 15:53 被单测 fixture 覆盖 | 根因 `do_precheck` 未隔离输出路径 → 已加 `out_dir` 参数（默认生产，单测传 `tmp_path`）；以**不可变写前证据**重建 `precheck_overlap.json`：est 59,645,184 / actual 59,483,987 / net 59,483,987，37 日 `overlap_days=[]`；`rebuild_note` 写明重建依据。pytest 9 绿且不再写生产路径 |
| 2 | Evidence Matrix 只列 E1–E5，缺 postcheck/run log/告警/快照 scope 行 | 本轮 Evidence Matrix 含 `解释器` 行 + 18 个 E 项，覆盖 A1–A8 与 R1–R6 的关键产物（postcheck.json、A7 正常/故障注入 run log、告警 JSONL、A8 scope/quick_check、R4 拒写输出、A2 复核、patch 校验） |
| 3 | A2 与 R1–R6 仅有测试名、无命令/输出/rc | A2 生产幂等第 2 跑（2165.1s，1,605,603 行不变、净增 0）+ 确定性 MD5 复核 100/100 一致；R1–R6 逐条给「构造命令 + 真实 stdout 摘录 + rc + 证据路径」（见 §三-B） |
| 4 | A7 两个单步分跑，非同批 | 本轮**同批一次** `--only-steps S3b_minute_archive,S4_health_report,S5_failure_alert`：`run_20261231_163102.json`（S3b ok rc=0 / S4 ok / S5 ok）；故障注入 `run_20261231_163116.json`（S3b failed rc=7 / S4 ok / S5 ok，告警 23 条含 21 critical 且含 S3b failed） |
| 5 | A8 夹具快照残留 `data/slde155/`（4 批 `.pytest_tmp`） | 已删除 4 批 fixture 快照（16 文件）；生产仅留 11:55:59 两份写前快照；测试隔离：`do_precheck(out_dir=tmp_path)`、`do_snapshot(out_dir=tmp_path)`、archive 单测 `require_snapshot=False` |

## 二、覆盖范围声明

- **已覆盖**：2026-11-10 ~ 2026-12-30（37 个交易日）× 频率 `1m`（每日 240 根/票）+ `5m`（每日 48 根/票）× 全市场本地源（1m 5597 个 `.lc1`、5m 5599 个 `.lc5`）。写入行数：1m **49,569,688**、5m **9,914,299**、合计 **59,483,987**。
- **未覆盖**：无（目标区间 37 个交易日全覆盖；11-09 及以前为既有基线，未重写）。`adj_factor` 行为未触碰，无复权口径变更。
- **时点口径**：写前 历史库 `MAX(trade_date)=2026-11-09`、实时库 `MAX(trade_date)=2026-12-30`（当日 1m 代码 600 只）；写后 历史库 `sync_state 1m/5m last_synced_date=2026-12-30` == 历史库 `MAX(trade_date)=2026-12-30` == 实时库 `MAX(trade_date)=2026-12-30`。
- **写入方式**：`INSERT OR REPLACE INTO min_bar`（PK `code,freq,trade_date,bar_time`，幂等；`ingested_at` 为审计时间戳，每次重跑按设计刷新）；未删除既有行、未重建表/索引。

## 三-A、正向门槛 A1–A8（逐项命令 + 真实输出 + rc）

### A1 补归档范围与重叠预查报告

- 命令：`.venv/bin/python data/slde155/rebuild_precheck.py` → **rc=0**；输出摘要：`target_count=37 hist_max_trade_date=2026-11-09 rt_max_trade_date=2026-12-30 rt_latest_day_codes=600 overlap_days=[] local_stock_files_1m=5597 local_stock_files_5m=5599 est_rows_total=59645184 actual_rows_total=59483987 net_new_rows=59483987 source_choice=local_lc`。
- 报告（JSON）：`虚拟团队/流转/_evidence/SL-DE-155/a1_precheck_overlap.json`，含 37 日逐日 `hist_has_per_day`（1m/5m 全为 0 = 写前无重叠，基于**写前切片快照** `snap_minbar_slice_20261231_115559.db` 实测 0 行）、`overlap_days=[]`、`source_choice_reason`、`est_rows_total=59,645,184`（1m 49,701,360 + 5m 9,943,824）、`actual_rows_total=59,483,987`（1m 49,569,688 + 5m 9,914,299）、`net_new_rows=59,483,987`。
- 说明：原 12:12 写前报告在 15:53 被单测 fixture 覆盖（根因已修：`do_precheck(out_dir=...)`）；本报告基于不可变写前证据重建：写前切片快照 0 行、写前 sync_state 快照 last=2026-11-09、实时库当前只读结果、本地源文件数、postcheck 实绩。报告**无全表 `COUNT(*)`**。
- 写前快照 manifest：`snap_minbar_slice_20261231_115559.db` bytes=16384 rows `{'min_bar': 0}`；`snap_sync_state_20261231_115559_20261231_115559.db` bytes=12288 rows `{'sync_state': 2}`。

### A2 幂等可重跑

- 命令：`.venv/bin/python data/slde155/run_a2_idempotent.py` → 对 **2026-11-10 单日**（写后 1,605,603 行）做第 2 次真实归档（11196 文件，16:30:50~17:08:01，**2165.1s**）。日志摘录：`[before] rows=1605603 sample=100 7.2s` … `[rerun] status=ok processed=11196 2165.1s`；结果 `before.rows=1605603`、`after.rows=1605603`、`net_new_rows=0`、`rows_consistent=true`、`rerun_status=ok`。
- 抽样 MD5 复核：首次运行结果 `md5_consistent=false` 系取样 SQL **未 `ORDER BY`**——重跑前后物理行序变化，两次 `random.sample` 抽到不同 100 个 PK 集合（100 个 key 全 diff），**非数据变化**；同 PK 逐字段比对仅 `ingested_at`（审计时间戳，MD5 口径排除）由 `2026-12-31T13:21:16` 刷新为 `2026-12-31T16:30:50`。已给 `run_a2_idempotent.py` 补 `ORDER BY code,freq,bar_time`，并以写前保护快照（`/tmp/slde155_a2_protect.db`，16:30:26，1,605,603 行）对当前库做确定性复核：
  - 命令：`.venv/bin/python data/slde155/a2_md5_recheck.py` → **rc=0**；输出 `before_rows=1605603 after_rows=1605603 rows_consistent=true net_new_rows=0 sample=100 seed=42 md5_consistent=true diff_keys=[]`（15 个业务字段：code,market,freq,trade_date,bar_time,open,high,low,close,amount,volume,source_file,vendor,source,level_tag；排除 ingested_at）。
  - 证据：`虚拟团队/流转/_evidence/SL-DE-155/a2_md5_recheck.json`；初始输出留档 `a2_idempotent_initial.json`；运行日志 `a2_run.log`。
- 单测同口径：`test_archive_idempotent` PASSED（pytest 9 passed rc=0）。

### A3 `sync_state` 最新日期一致

- 只读查询（`mode=ro` + `PRAGMA query_only=ON`，有界：`SELECT MAX(trade_date) FROM min_bar` 覆盖索引 + `WHERE trade_date=? AND freq=? LIMIT 1`；**无全表 COUNT**）：
  - `sync_state`：`[('1m','2026-12-30',49569688,'SL-DE-155 archive 2026-12-30'), ('5m','2026-12-30',9914299,'SL-DE-155 archive 2026-12-30')]`
  - `hist_max`：1m=`2026-12-30`、5m=`2026-12-30`；`rt_max_trade_date=2026-12-30`；`consistent=true`（rc=0，证据 `a3_consistency.json`）。
- 当日对照：`hist_latest_day_counts_from_postcheck` 1m=1,340,883 / 5m=268,179（`postcheck.json` day_stats[`2026-12-30`]）；`baseline 11-09` 标签 `(tdx_local,post_close,fact_retention)`。

### A4 抽 3 票行数与数值对拍

- 命令：`.venv/bin/python data/slde155/verify_compare.py` → **rc=0**；证据 `a4_compare.json` / `verify_picked_codes.json`。
- 抽样：`sh600000` + `random.Random(42).sample(sorted(全市场非指数 1m 代码), 2)` 得 `sz301131`、`sh600731`（`pick_method` 已记录）。
- 结果：3 票均 `1m hist_rows=src_rows=8880`（37日×240）、`5m hist=src=1776`（37日×48）、`max_abs_diff_ohlcv=0.0`（对拍字段 open/high/low/close/amount/volume 最大绝对差 0）、`only_in_hist_pk=0`、`only_in_src_pk=0`、`pass=true`。
- 实时库同期行数对照：`a4_rt_compare.txt`——3 票×2 频率 区间计数均 **0**（**实时库残卷对照值**：实时库 `min_bar` 仅 2026-12-30 当日 600 只 1m 残卷，非全量；有界查询 `WHERE code=? AND freq=? AND trade_date BETWEEN ? AND ?`，未做全表统计）。

### A5 标签与字段口径零第三套

- **全区间有界聚合**（37 个交易日逐日 `WHERE trade_date=?` 聚合累加，非全表）：`a5_agg.json` → total=`59483987`；labels 分组=`{"tdx_local|post_close|fact_retention": 59483987}`；异常计数=`{"code_prefix": 0, "market": 0, "bar_time_len": 0, "nonpositive": 0, "ohlc_relation": 1}`；`zero_third_set=true`；对照 11-09 基线=`['tdx_local','post_close','fact_retention']`；逐日耗时合计 `1251.57`s。
- 抽样：`a5_labels.json`（3 个抽样日 × 1m/5m，`vendor/source/level_tag` 全等基线 `tdx_local/post_close/fact_retention`；code 前缀 `sh/sz/bj`、market 对应、bar_time 4 位）。
- OHLC 关系检查（聚合内，`high < max(open,close)` 或 `low > min(open,close)` 或四价 <= 0）：异常 **1 行**（59,483,987 行中 1 行，比例 1.7e-8；`bad_counts={"code_prefix": 0, "market": 0, "bar_time_len": 0, "nonpositive": 0, "ohlc_relation": 1}`）。按 A5「或如实报告源自身异常行数，禁造数插值」**如实报告**：未改该行、未插值、未造数；归档为原始搬运（本地 `.lc` 原值 → 历史库，未做 OHLC 修正）。该异常行在 96GB 表（PK 序物理排布、`trade_date` 范围聚合需约 20 分钟全量散读）上的逐日再定位因租约/系统 `dsde155` 备份抢盘未完成，未谎报为 0。

### A6 实时库零写入

- **静态**（`a6_realtime_readonly.txt`，`grep -nE` 实测）：`REALTIME_DB = PROJECT_ROOT / "data" / "store_sys_realtime.db"`（第 86 行）；唯一实时库连接 `rt = sqlite3.connect(f"file:{REALTIME_DB}?mode=ro", uri=True, timeout=60)` + `rt.execute("PRAGMA query_only=ON")`（第 226/227 行）；**无 `immutable=1`**；全部写语句只作用于历史库 `con`（`open_hist_write`，WAL + busy_timeout）。
- **动态**：R3① pytest PASS（`mode=ro`+`query_only=ON` 连接执行 `DELETE FROM min_bar WHERE 1=0`、`CREATE TABLE x(y INTEGER)` 均抛 `sqlite3.OperationalError`，源库无新表）；R3② pytest PASS（另一连接 `BEGIN EXCLUSIVE` 持锁，`archive_range(..., busy_timeout_ms=200)` 明确失败，不静默成功）；实时库区间计数 3 票=0（`a4_rt_compare.txt`）；`postcheck.json` 记录 `A6_realtime_zero_write: {"connection":"mode=ro + PRAGMA query_only=ON","write_stmts_to_realtime":0}`。

### A7 每日归档定时接线与失败告警实测

- 配置接线（`config/daily_chain.yaml` 第 102–109 行新增）：
  - `id: "S3b_minute_archive"`，`type: "command"`，`cmd: ".venv/bin/python scripts/slde155_archive_minute_history.py --daily"`，`depends_on` 保持链顺序（config diff 全文仅此 10 行新增）。
- **正常批（同批一次）**：`run_20261231_163102.json`（started 16:30:46，status=`done`）：`S3b_minute_archive status=ok returncode=0`、tail `[daily] 无缺口（sync_state 已最新）`；`S4_health_report status=ok`；`S5_failure_alert status=ok`（其 n_alerts=21 为既有其它表预警，非 S3b；无 S3b 告警）。
- **故障注入**：临时配置副本 `/tmp/slde155_fi_config.yaml` 把 S3b.cmd 改为 `.venv/bin/python -c 'import sys;sys.exit(7)'`、`notify.fallback_file` 指向 `/tmp/slde155_fi_alerts.jsonl`；`run_20261231_163116.json`：`S3b_minute_archive status=failed returncode=7`、`S4_health_report status=ok`、`S5_failure_alert status=ok`。
- 告警落盘（`a7_fault_inject_alerts.jsonl`）：23 条 = 21 critical + 2 warning；含 `{"ts":"2026-12-31T16:31:16","level":"critical","title":"[daily_chain] 步骤 FAILED","message":"S3b_minute_archive 状态=failed"}`。grep 实测：`grep -c '"level": "critical"'` → `21`（rc=0）；证据 `a7_fault_inject_evidence.txt`。

### A8 快照合规

- 写前快照（11:55:59，`out_dir=data/slde155/`）：
  - `snap_sync_state_20261231_115559_20261231_115559.db`：mode=table、tables=['sync_state']、bytes=12288、rows `{'sync_state': 2}`、source_db=生产历史库。
  - `snap_minbar_slice_20261231_115559.db`：mode=table、tables=['min_bar']、bytes=16384、rows `{'min_bar': 0}`、slice=`2026-11-10~latest (overlap=0, empty slice)`。
  - 两份 `PRAGMA quick_check` 均 `ok`（`a8_quick_check.txt`）。
- `backup_scope_check.py --write-op`（`a8_scope_check.txt`）：sync_state 快照 `verdict=PASS`（`table 模式，备份表 ['sync_state'] 与声明一致；bytes=12,288 rows={'sync_state': 2}`）rc=0；min_bar 切片 `verdict=PASS` bytes=16,384 rows={'min_bar': 0} rc=0。
- R4 反例另见 §三-B。

## 三-B、反例门槛 R1–R6（命令 + 真实输出摘录 + rc）

### R1 幂等与重复补跑

- 构造/命令：`.venv/bin/python -m pytest tests/test_slde155_minute_archive.py -v` → `tests/test_slde155_minute_archive.py::test_archive_idempotent PASSED`；整文件 `9 passed in 1.39s`，**rc=0**。
- 生产实测：见 A2——`net_new_rows=0`、`rows_consistent=true`、`md5_consistent=true`（`a2_md5_recheck.json`）；若误用普通 `INSERT` 会 PK 冲突 `rc!=0`，实际 `rerun_status=ok`、`processed=11196`，走 `INSERT OR REPLACE` 幂等。

### R2 重叠覆盖与快照可回滚

- 构造/命令：`.venv/bin/python -m pytest tests/test_slde155_minute_archive.py -v -k r2_overlap_snapshot_rollback` → `1 passed` **rc=0**（`pytest_output.txt`）。
- 行为：tmp 库预置 11-10 `sh600000 0931 open=9.99` 旧值行 → `do_snapshot(..., out_dir=tmp)` 切片快照非空含旧值（断言 `[(9.99,)]`），且 `scripts/backup_scope_check.py --snapshot <切片> --declared min_bar --write-op` 子进程 `returncode==0`（PASS）→ 归档 REPLACE 后 `open=10.0` → 用切片快照 `backup()` 恢复后断言 `restored == 9.99`（旧值逐行还原）。

### R3 实时库只读与锁超时保护

- R3①：`.venv/bin/python -m pytest tests/test_slde155_minute_archive.py -v -k r3_realtime_readonly` → `1 passed` **rc=0**。测试以 `file:<rt>?mode=ro` + `PRAGMA query_only=ON` 连接执行 `DELETE FROM min_bar WHERE 1=0` 与 `CREATE TABLE x(y INTEGER)` → 均抛 `sqlite3.OperationalError`；断言 `sqlite_master` 无表 `x`（源库零变化）。
- R3②：`.venv/bin/python -m pytest tests/test_slde155_minute_archive.py -v -k r3_write_lock_timeout` → `1 passed` **rc=0**。另一连接对 tmp 历史库 `BEGIN EXCLUSIVE` 持锁，`M.archive_range(..., busy_timeout_ms=200)` 必须抛 `sqlite3.OperationalError`（locked/busy）或 `status != "ok"`；不得静默成功；测试后 `con.rollback()`/`close()`。CLI 亦提供 `--timeout-ms`（默认 120000，见 A6/脚本）。
- 代码：`open_hist_write(busy_timeout_ms)` 透传给 `sqlite3.connect(timeout=...)` 并 `PRAGMA busy_timeout={ms}`；实时库 DSN 用 `mode=ro`、无 `immutable=1`。

### R4 快照范围与 fail-closed

- R4① 命令：`.venv/bin/python scripts/db_snapshot.py --db data/store_str_minute_history.db --out-dir /tmp/slde155_r4 --prefix r4a_test` → 输出 `[db_snapshot] 拒绝：整库模式必须提供 --full-db-reason "<理由>"（写库单只准表级模式 --tables）`，**rc=2**。
- R4② 命令：`.venv/bin/python scripts/backup_scope_check.py --snapshot /tmp/slde155_r4/fake_full.db --declared min_bar --write-op --json` → `"verdict": "FAIL"`、reason `写库单 + full 模式：规格第 3 条「写库单禁止整库复制」，须改用表级模式 snapshot_tables()...`，**rc=2**。
- R4③ 命令：`.venv/bin/python -m pytest tests/test_slde155_minute_archive.py -v -k r4_snapshot_fail_closed` → `1 passed` **rc=0**。空快照目录下 `archive_range(..., require_snapshot=True, snap_dir=空目录)` 返回 `status="refuse_no_snapshot"`，目标区间写入 0 行。生产路径 `archive_range` 写前调用 `verify_write_snapshot`（manifest 存在 + 同 ts sync_state 快照存在 + quick_check ok），缺失/损坏即 fail-closed 拒写。

### R5 抽样残卷拒绝假闭环

- 构造/命令：`.venv/bin/python -m pytest tests/test_slde155_minute_archive.py -v -k gate_incomplete_rejects_sync` → `1 passed` **rc=0**。11-10 仅 1/3 票有数据 → `gate["2026-11-10"]["pass"] is False`、`res["status"]=="gate_failed"`、`res["gate_failed_days"]==["2026-11-10"]`；`update_sync_state` 遇失败即 `break`，sync_state 停在失败日前一通过日（该日前无通过日 → 保持 11-09 原值，不推 11-10）；`main` 对 `gate_failed` 打印 `[GATE] ... 拒推 sync_state` 并返回 **rc=1**。
- 判据（默认写明）：`CROSS_SECTION_THRESHOLD = 0.60`；分母 = 本地可用 `.lc` 文件数（1m 5597 / 5m 5599）；单日有数据代码数 ≥ 分母 × 阈值才判 pass。停牌潮容忍：正常日约 5574/5597 ≈ 99.6%，阈值留约 40% 缓冲，且分母为本地实际文件数（未上市无文件不拉低）；**参数化可配**：CLI `--min-coverage`（默认 0.60）、`archive_range(cross_section_threshold=...)`。告警日志：`[GATE] 日期 截面不足: 1m=当日代码数/文件数 5m=当日代码数/文件数 → 拒推 sync_state`。

### R6 daily-chain 失败告警真实触发

- 构造：`.venv/bin/python data/slde155/fault_inject_test.py`（临时 `--config` 副本，S3b.cmd 改为 `.venv/bin/python -c 'import sys;sys.exit(7)'`，fallback_file 指向临时 JSONL）。
- 实测：`run_20261231_163116.json`：`S3b_minute_archive status=failed returncode=7`、`S4_health_report status=ok`、`S5_failure_alert status=ok`；告警 JSONL 共 23 条，其中 `"level": "critical"` 共 **21** 条（grep -c 实测 rc=0），含两条 `S3b_minute_archive 状态=failed`（ts `2026-12-31T16:31:16`）。证据：`a7_fault_inject_alerts.jsonl`、`a7_fault_inject_run.json`、`a7_fault_inject_evidence.txt`。

## 四、`sync_state` 更新口径与回滚

- 更新口径（`update_sync_state`）：按 `--daily` / `--archive` 的目标日序列，顺序取 `gate[d]["pass"]` 的最后一日为 `last_ok`；一旦某日 fail 即 `break`（其后不再推）；main 对 `last_ok_1m/5m` 执行 `INSERT OR REPLACE INTO sync_state(freq,last_synced_date,rows,note,updated_at)`（PK `freq`，幂等）；`rows` 为 ≤ `last_ok` 的目标日行数之和。`gate_failed` 时 main 返回 1（不越过失败日）。
- 回滚：写前快照在 `虚拟团队/流转/_evidence/SL-DE-155/snapshots/`（sync_state 2 行可整表恢复；min_bar 切片 0 行）。如需撤回归档（须守门人/用户裁定，本单不擅自执行）：以有界 `DELETE FROM min_bar WHERE trade_date BETWEEN '2026-11-10' AND '2026-12-30'` 清理本单新增区间（有界、非全表），或由切片快照恢复；重跑同区间不产生净增行（幂等）。
- 锁：`scripts/slde155_archive_minute_history.py` 使用 `ArchiveLock`（`fcntl.flock` 于 `data/minute_archive/archive.lock`）防并发重入；历史库写连接 `WAL + synchronous=NORMAL + busy_timeout>=120s`。

## 五、遗留与如实说明

- **A2 初次 md5_consistent=false 的如实说明**：已在上文 A2 交代根因（取样 SQL 无 ORDER BY）、修正（脚本补 `ORDER BY`）与复核（`a2_md5_recheck.py` 100/100 一致）；`a2_idempotent_initial.json` 原样留档，不改写。
- **17:32 再次尝试重跑故障注入**时受同时段系统 `dsde155_main.py --once` 备份进程抢盘影响，S4 健康检查等待超过 200s 被 timeout 终止（无有效输出，已删 0 字节临时文件）；**未重写/未替代** 16:31 成功落盘证据（`run_20261231_163116.json` + 告警 JSONL）。系统进程 `dsde155` 未被杀/未改。
- 实时库 `data/store_sys_realtime.db` 为 30GB 活库，本次只做只读 MAX(trade_date)、按 trade_date 的 LIMIT 1/有界抽样查询，**未做全表 COUNT**；3 票区间计数为 0（残卷对照值）。
- `data/slde155/` 保留本单工作证据（两份写前快照及 JSON/TXT 证据）；`/tmp` 下临时副本（`/tmp/slde155_a2_protect.db` 等）将在结案同批删除。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | `.venv/bin/python -c "import sys;print(sys.version)"` | 3.14.10（须 3.14.x） | — | — | — | — |
| E1 | `.venv/bin/python -m pytest tests/test_slde155_minute_archive.py -v` | 9 passed in 1.39s rc=0; idempotent/gate/r2/r3-readonly/r3-lock/r4-fail-closed all PASSED | `虚拟团队/流转/_evidence/SL-DE-155/pytest_output.txt` | 1798707673 | 1168 | 7b5030999947532b1b874a2900a21819 |
| E2 | `.venv/bin/python data/slde155/rebuild_precheck.py` | target_count=37 overlap_days=[] est_rows_total=59645184 actual_rows_total=59483987 net_new_rows=59483987 source_choice=local_lc rc=0 | `虚拟团队/流转/_evidence/SL-DE-155/a1_precheck_overlap.json` | 1798705678 | 4478 | ee670e06254ce218d14eadf60e0df2af |
| E3 | `.venv/bin/python data/slde155/a2_md5_recheck.py` | before_rows=1605603 after_rows=1605603 net_new_rows=0 sample=100 seed=42 md5_consistent=true diff_keys=0 rc=0 | `虚拟团队/流转/_evidence/SL-DE-155/a2_md5_recheck.json` | 1798708416 | 1671 | 3ce233881985cabc8e81a64371d43d02 |
| E4 | `.venv/bin/python data/slde155/a3_check.py` | sync_state_1m=2026-12-30 sync_state_5m=2026-12-30 hist_max=2026-12-30 rt_max=2026-12-30 consistent=True rc=0 | `虚拟团队/流转/_evidence/SL-DE-155/a3_consistency.json` | 1798709521 | 618 | 266890569f66e0f86a0f3be43867fe4a |
| E5 | `.venv/bin/python data/slde155/verify_compare.py` | sh600000 sz301131 sh600731 1m rows=8880 5m rows=1776 maxdiff=0 only_in=0 pass=true rc=0 | `虚拟团队/流转/_evidence/SL-DE-155/a4_compare.json` | 1798694595 | 1333 | 875780e31f3bb01f676f165ae008c24a |
| E6 | `.venv/bin/python -u -c "import sys; sys.path.insert(0,'data/slde155'); import final_verify_a3a5a6 as M; M.a5()"` | 37days total=59483987 groups tdx_local/post_close/fact_retention bad_counts code_prefix=0 market=0 bar_time_len=0 nonpositive=0 ohlc_relation=1 zero_third_set=true elapsed=1251.57s rc=0 | `虚拟团队/流转/_evidence/SL-DE-155/a5_agg.json` | 1798710788 | 1375 | eb72702c6d74e2caf021fbd602732cd7 |
| E7 | `cat 虚拟团队/流转/_evidence/SL-DE-155/a5_labels.json` | baseline tdx_local/post_close/fact_retention; samples 3 days same labels; rc=0 | `虚拟团队/流转/_evidence/SL-DE-155/a5_labels.json` | 1798700851 | 1906 | 8b0c624292f2eee9f3b1c63b134cfa0c |
| E8 | `grep -n "query_only" scripts/slde155_archive_minute_history.py` | rt connection mode=ro + PRAGMA query_only=ON; no immutable=1; writes only to history con; rc=0 | `虚拟团队/流转/_evidence/SL-DE-155/a6_realtime_readonly.txt` | 1798709826 | 1566 | 1bbecd53ad93d1b6f31582583579d754 |
| E9 | `cat 虚拟团队/流转/_evidence/SL-DE-155/a4_rt_compare.txt` | rt 3 codes 1m/5m range rows all 0 残卷对照值; rc=0 | `虚拟团队/流转/_evidence/SL-DE-155/a4_rt_compare.txt` | 1798706914 | 400 | 8cfd683d54c073b52eee7f8201d137a5 |
| E10 | `.venv/bin/python scripts/run_daily_chain.py run --only-steps S3b_minute_archive,S4_health_report,S5_failure_alert` | status=done S3b=ok rc=0 S4=ok S5=ok; only-steps same batch; run_20261231_163102 | `虚拟团队/流转/_evidence/SL-DE-155/a7_daily_chain_run.json` | 1798705862 | 23089 | f112ee63b7acfea43663496fdd2e4042 |
| E11 | `.venv/bin/python data/slde155/fault_inject_test.py` | status=done S3b=failed rc=7 S4=ok S5=ok; fault inject temp config; run_20261231_163116 | `虚拟团队/流转/_evidence/SL-DE-155/a7_fault_inject_run.json` | 1798705876 | 23817 | ec6b1f46d260de5ed5ba46d2d1e1058f |
| E12 | `grep -c '"level": "critical"' 虚拟团队/流转/_evidence/SL-DE-155/a7_fault_inject_alerts.jsonl` | 21 rc=0; 23 alerts total; includes S3b_minute_archive status=failed | `虚拟团队/流转/_evidence/SL-DE-155/a7_fault_inject_alerts.jsonl` | 1798705879 | 4695 | c4b6d451932150d2e00040f844b663f4 |
| E13 | `cat 虚拟团队/流转/_evidence/SL-DE-155/a7_fault_inject_evidence.txt` | grep critical=21 rc=0; S3b failed rc=7; S4 ok; S5 ok | `虚拟团队/流转/_evidence/SL-DE-155/a7_fault_inject_evidence.txt` | 1798709778 | 711 | a3fef237af6af4ecd726109d610db47e |
| E14 | `.venv/bin/python scripts/backup_scope_check.py --snapshot data/slde155/snap_sync_state_20261231_115559_20261231_115559.db --declared sync_state --write-op --json` | sync_state PASS bytes=12288 rows=2; min_bar PASS bytes=16384 rows=0; rc=0 | `虚拟团队/流转/_evidence/SL-DE-155/a8_scope_check.txt` | 1798706883 | 1200 | 54a5e097bbb2c094d60af16ceeb2e53e |
| E15 | `cat 虚拟团队/流转/_evidence/SL-DE-155/a8_quick_check.txt` | both snapshots PRAGMA quick_check=ok rc=0 | `虚拟团队/流转/_evidence/SL-DE-155/a8_quick_check.txt` | 1798706886 | 146 | 43b5df1d1d6fa957c52668434b67a35e |
| E16 | `cat 虚拟团队/流转/_evidence/SL-DE-155/postcheck.json` | status=ok processed_files=11196 days=37 sum1m=49569688 sum5m=9914299 gate_all_pass=true rc=0 | `虚拟团队/流转/_evidence/SL-DE-155/postcheck.json` | 1798700918 | 14804 | 7df82536ceb68fc8658d77703a6a9add |
| E17 | `.venv/bin/python scripts/db_snapshot.py --db data/store_str_minute_history.db --out-dir /tmp/slde155_r4 --prefix r4a_test` | db_snapshot refuse full mode missing --full-db-reason; rc=2 | `虚拟团队/流转/_evidence/SL-DE-155/r4_db_snapshot_refuse.txt` | 1798707060 | 247 | ae68656a872ea2bc3e1d41382be412a9 |
| E18 | `.venv/bin/python scripts/backup_scope_check.py --snapshot /tmp/slde155_r4/fake_full.db --declared min_bar --write-op --json` | verdict=FAIL write-op + full mode; rc=2 | `虚拟团队/流转/_evidence/SL-DE-155/r4_full_scope_reject.txt` | 1798706887 | 627 | dd710859b617ea817baa1684ddd0c7c6 |
| E19 | `.venv/bin/python data/slde155/run_a2_idempotent.py` | before=1605603 after=1605603 net_new_rows=0 processed=11196 rerun_status=ok 2165.1s; rc=0 | `虚拟团队/流转/_evidence/SL-DE-155/a2_run.log` | 1798708338 | 3554 | bd04fc5b940c2a9851056b6d4b40fe04 |
| E20 | `cat 虚拟团队/流转/_evidence/SL-DE-155/a2_idempotent_initial.json` | initial md5_consistent=false due to unsorted sampling; retained for audit; rc=0 | `虚拟团队/流转/_evidence/SL-DE-155/a2_idempotent_initial.json` | 1798708081 | 2803 | ba84d7ccdc89454e29be150a563d4746 |
| E21 | `cp 虚拟团队/流转/SL-DE-155.patch /tmp/slde155_ck3/ && cd /tmp/slde155_ck3 && git apply --check SL-DE-155.patch` | clean-HEAD apply-check rc=0 | `虚拟团队/流转/_evidence/SL-DE-155/patch_apply_check.txt` | 1798709339 | 426 | 4add1eb907e76003a1f4f175a5bdf1c9 |
| E22 | `git diff HEAD -- config/daily_chain.yaml scripts/slde155_archive_minute_history.py tests/test_slde155_minute_archive.py > 虚拟团队/流转/SL-DE-155.patch` | 3 files +950/-1 43149B; new files included; clean HEAD apply-check rc=0 | `虚拟团队/流转/SL-DE-155.patch` | 1798707693 | 43149 | 6a95de325ee48b7fbdb610c3288f7f83 |