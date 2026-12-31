# 派单：SL-QA-166 · 独立复核 SL-DE-155 分钟线历史库补归档与每日归档接线 · 测试质量

> **单号**：SL-QA-166（#5100，策略线）｜**台账回合**：SL-489（本回合立单并派发）｜**立单时间**：2026-12-31
> **派发角色**：策略线守门人｜**承接角色**：测试/质量（QA，SL-QA-* 段，票 role=qa / stage=check）｜**优先级**：P0
> **性质**：R11 独立复核（**纯只读**：不写生产库、不改现役源码、不跑回测/OOS、不耗试验格/R3）
> **被复核单**：SL-DE-155（#5098，数据工程交付 `.4`，分钟线历史库补归档与每日归档接线）｜**守门人粗评**：PASS（`粗评-SL-DE-155-分钟线历史库补归档与每日归档接线-守门人.md`，SL-488）
> **R11 依据**：SL-DE-155 派单 §八「粗评 PASS 后另取 `SL-QA-*` 派 R11 独立复核（写库单必派 R11）」；用户 2026-12-31 18:18 批准恢复业务单（`虚拟团队/流转/业务单恢复批准-20261231.md`）：「恢复：155 派 R11，069 出返工票」。

```yaml
conflict:
  writes_tables: []
  reads_tables: ["min_bar", "sync_state"]
  external_source: "tdx"
  workspace_paths: [".worktrees/SL-QA-166"]
  parallel_ok: true
```

## §零 前置状态核实确认（守门人，2026-12-31 19:00 起）

| 项 | 结果 |
|---|---|
| 索引三源一致 | #5098 SL-DE-155 索引「待复核」/ 台账 SL-488 粗评 PASS / 交付 `.4` + 粗评件 + `_evidence/SL-DE-155/` 在流转根与 outbox `SL-DE-155.4` |
| 粗评 | PASS（SL-488；SL-489 补出粗评件并补签 r11） |
| 卡与票 | `sign r11` → 卡 `tasks/test/SL-DE-155.json`，`state/todo/R11_SL-DE-155.md`；本复核单另票 `SL-QA-166.1`（qa/check/P0/attempt=1） |
| 派单件前置机检 | `pre_dispatch_check.sh SL-QA-166` rc=0；`fingerprint_check.py verify-dispatch --tid SL-QA-166` G-4 5/5 |
| 台账水位 | 末回合 PM-1804 / SL-488；本回合 SL-489 |

## §一 取件自检五要素（开工前逐项确认，会话正文回一行）

1. **单号**：`SL-QA-166`（票 `_queue/inbox/SL-QA-166.1.md`，领票后核对 attempt）；
2. **角色**：QA（测试/质量），票 role=qa / stage=check；
3. **指针**：本文件；
4. **交付物目录**：`虚拟团队/流转/_queue/outbox/SL-QA-166.1/`（复核报告 + DONE + `_evidence/SL-QA-166/`）；
5. **盖章**：`seal`（机械体检 fail-closed）。

## §二 取件指纹（G-4，机出，禁止手抄）

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `虚拟团队/流转/派单-SL-DE-155-分钟线历史库补归档与每日归档接线-数据工程.md` | 39959 | 1798687189 | `44df6482e6e6b2aea5a0505d76342b63` |
| `虚拟团队/流转/粗评-SL-DE-155-分钟线历史库补归档与每日归档接线-守门人.md` | 5329 | 1798717995 | `cee30cbe6daac0b0cee89468e75e7a83` |
| `虚拟团队/流转/_queue/outbox/SL-DE-155.4/交付-SL-DE-155-分钟线历史库补归档与每日归档接线-数据工程.md` | 28854 | 1798710902 | `6d89131f711f28ef0b044a06ea69e889` |
| `虚拟团队/流转/_queue/outbox/SL-DE-155.4/patch-SL-DE-155-4.patch` | 43149 | 1798707693 | `6a95de325ee48b7fbdb610c3288f7f83` |
| `虚拟团队/流转/_queue/outbox/SL-DE-155.4/DONE_SL-DE-155.md` | 247 | 1798710936 | `e566b4c2c0ef5b9f47e02dc4d7921c1b` |

> 复核基线：主仓 clean HEAD + patch（`.worktrees/SL-QA-166` 独立复跑）。注意主仓工作区尚有未入库改动（SL-DE-155 三文件待结案提交 + SL-DEV-069 半成品），**不得以主仓工作区现值作为复核依据**。

## §三 写作用域

只读：不写生产库、不改源码、不写 `data/`、不跑回测/OOS；可建 `.worktrees/SL-QA-166` 独立复跑（基于 clean HEAD）；测试只可在 `tmp_path` 小型夹具库运行（严禁单测连接/写入 82G 生产库或 `data/store_sys_realtime.db`）。

- `data/store_str_minute_history.db`（82G，只追加不可重建）：只准只读 URI `file:data/store_str_minute_history.db?mode=ro&immutable=1` **按 `trade_date` 范围**查询（`WHERE trade_date BETWEEN ...` / `ORDER BY trade_date DESC LIMIT 1` / `sync_state` 按 freq 点查）；**禁全表 `COUNT(*)`、禁全表扫、禁 `PRAGMA integrity_check`、禁 `VACUUM`、禁 `DROP`/重建**。
- `data/store_sys_realtime.db`：只读 `mode=ro`（禁 `immutable=1`），只查不改、不删数据。

## §四 必核项（C1–C10，逐条给 PASS/FAIL + 证据）

| # | 判据 | 方法 |
|---|---|---|
| C1 | 封章件形式与指纹独立复算 | `outbox/SL-DE-155.4/` 三件（交付 28854B / patch 43149B / DONE 247B）与 `_evidence/SL-DE-155/` 29 件（顶层 25 + snapshots 4）MD5 复算；DONE front-matter `stage`/role 与票面一致 |
| C2 | patch 对 clean HEAD 独立复跑 | `git worktree add .worktrees/SL-QA-166 HEAD` + `git apply --check 虚拟团队/流转/patch-SL-DE-155-4.patch` + `git apply` + `git diff --stat`（3 文件：`config/daily_chain.yaml` +9/-1、`scripts/slde155_archive_minute_history.py` 新增、`tests/test_slde155_minute_archive.py` 新增；无越界文件） |
| C3 | 交付件形式与 Evidence Matrix 独立复算 | `interpreter_version_check.py` PASS；Evidence Matrix 19 个 E 项路径/size/mtime/MD5 与实物逐行复算一致 + `解释器` 行 3.14.10；三必答声明在位；首行 `# 交付：SL-DE-155` |
| C4 | A1 补归档范围与重叠预查 | `a1_precheck_overlap.json`：target_count=37、est_rows_total=59,645,184、actual_rows_total=59,483,987、net_new_rows=59,483,987、hist_max=2026-11-09、rt_max=2026-12-30、overlap_days=[]、source_choice=local_lc；`out_dir` 隔离后测试不再写生产路径；生产库只读有界核：`sync_state` 1m/5m 值 + `min_bar` 目标区间 37 日（可抽 3 日有界行数）与 postcheck/交付件一致 |
| C5 | A2 幂等可重跑 | `a2_run.log`（2,165.1s、processed_files=11,196、before=after=1,605,603、net_new_rows=0）；`a2_md5_recheck.json`（100 PK、seed=42、md5_consistent=true、diff_keys=0）；`a2_idempotent_initial.json`（未排序取样 false 保留审计）说明口径；代码核对 `INSERT OR REPLACE` 与 PK `(code,freq,trade_date,bar_time)` 幂等；`pytest tests/test_slde155_minute_archive.py -q` 9 passed（worktree 独立复跑） |
| C6 | A3/A4/A5 数据与口径 | `a3_consistency.json`（1m/5m sync_state=2026-12-30==hist_max==rt_max，consistent=True）；`a4_compare.json`（sh600000/sz301131/sh600731：1m 8880 行、5m 1776 行、maxdiff=0、only_in=0）+ `a4_rt_compare.txt`（实时库残卷对照 0 行如实报告）；`a5_agg.json`（37 日 59,483,987 行，全 tdx_local/post_close/fact_retention，零第三套；bad_counts 0；OHLC 异常 1 行如实登记）+ `a5_labels.json`；可另抽 1–3 票/3 日只读核对 |
| C7 | A6 实时库零删改 | 静态读核 `scripts/slde155_archive_minute_history.py`：实时库连接 `mode=ro` + `PRAGMA query_only=ON`，无 `immutable=1` 读活库，对实时库无 INSERT/UPDATE/DELETE/REPLACE/DROP/VACUUM；`a6_realtime_readonly.txt` 与代码一致 |
| C8 | A7 定时接线与失败告警 | `config/daily_chain.yaml` `S3b_minute_archive`（type command、cmd `.venv/bin/python scripts/slde155_archive_minute_history.py --daily`、depends_on `["S1_daily_increment"]`）；`S4_health_report.depends_on` 含 S3b 且 S4/S5 `must_run: true`；YAML 解析合法；`run_20261231_163102.json`（S3b ok rc=0/S4 ok/S5 ok）与 `run_20261231_163116.json`（S3b failed rc=7/S4 ok/S5 ok，告警 23 条含 21 critical）与 `a7_*` 证据对账；**不得实跑会写生产历史库的 `--daily`**（可只用 tmp 副本或 pytest 覆盖） |
| C9 | A8 快照与 R1–R6 反例 | `backup_scope_check.py --snapshot <11:55 两份快照> --declared sync_state / min_bar --write-op` 复跑 PASS（rc=0），`PRAGMA quick_check=ok`；`data/slde155/` 仅余两份生产写前快照（无夹具 manifest 残留）；R1–R6 逐条核对交付件命令/输出/rc 与 `_evidence/SL-DE-155/` 对应（R4 `db_snapshot` rc=2、`backup_scope_check` FAIL rc=2、fail-closed 等）；82G 红线零触碰 |
| C10 | 独立性与结论 | 未采信 dev 自证；逐项给 PASS/FAIL + 证据；结论口径 PASS / PASS_WITH_CAVEAT（列 CAVEAT）/ FAIL（列阻塞项）；文末独立性声明 |

## §五 交付物与验收

- `复核报告-SL-QA-166-R11独立复核-SL-DE-155-分钟线历史库补归档与每日归档接线-测试质量.md`（含 C1–C10 逐条证据 + Evidence Matrix + 结论 + 独立性声明，首屏真独立署名）；
- `DONE_SL-QA-166.md` + `_evidence/SL-QA-166/`（证据落 outbox `SL-QA-166.1/` 并同批导出流转根 `虚拟团队/流转/`）；
- 结论口径：PASS / PASS_WITH_CAVEAT（列 CAVEAT）/ FAIL（列阻塞项）。
