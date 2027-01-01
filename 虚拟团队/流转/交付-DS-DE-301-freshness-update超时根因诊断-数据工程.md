# 交付：DS-DE-301 · freshness-update 超时根因诊断 · 数据工程

结论：PASS（根因已确认：超时夜 freshness_update 在「整库 9.38GB 快照 + quick_check + 71 表 COUNT(*) 校验」阶段耗尽 2h 窗口，实际数据更新子进程几乎未展开；证据 E1/E2/E5/E7/E8/E9）

- 单号：DS-DE-301｜索引 #795｜派单回合 PM-1833｜承接角色：数据工程｜R11：必派
> **patch**：`虚拟团队/流转/patch-DS-DE-301-freshness-update超时根因诊断.patch`（22,028 B / MD5 4890a57785e9506593672b39304e1ff4）
- 基线 master@5f78804ec7b94eac8f778000e11d86f7175d5b96（会话开始 `git rev-parse HEAD` 原文，见 evidence/git_head.txt）。会话开始时工作区**不干净**：`git status --porcelain` 有 40+ 项预存改动（含 `scripts/freshness_update.py`、`scripts/backup_guard.py` 在 2027-01-02 00:13 前后的未提交修改，非本会话所为，本单未改任何源码）。
- 会话期间 HEAD 被并行 PM 提交推进到 2bdf063314b60c9eac0ab45191b82566738c68c0（E10 实测），本报告以开始基线 5f78804 为准并保留此事实。
- 只读自证：本会话零改源码/配置/cron/systemd/库；`data/fusiontrader.db` 与 `data/fusiontrader_sim.db` 的 size/mtime 前后一致（E10：9378918400 B / mtime 1798806803；225280 B / mtime 1798209798，与 evidence/db_stat_before.txt 一致）。

## 一、范围与方法

1. 采集 systemd 运行台账（journalctl 原文 ≥5 次运行）、unit/timer 配置与状态（E1/E2）。
2. 读取 `scripts/freshness_update.py`（852 行，`wc -l` 见 evidence/script_stats.txt）、`scripts/dsde227_derived_refresh.py`（117 行）、`scripts/de080_derive_limit_marks.py`（164 行）、`scripts/de080_ingest_limit_marks.py`（353 行）、`scripts/slde108_market_cap_incr.py`、`scripts/slde108_st_history_incr.py`、`scripts/db_snapshot.py`（534 行）、`scripts/backup_guard.py`（471 行），做静态调用链与耗时阶段定位。
3. 只读复算探针全部在 `/tmp` 副本上做（`data/fusiontrader.db` 9,378,918,400 B 复制到 /tmp，复制耗时 3:30.76，45 MB/s；探针结束已删除副本）；唯一对生产库的命令是默认**只读模式** `freshness_update.py --tables stock_lianban`（已核 `scripts/freshness_update.py:74` 的 `ro_connect` 使用 `mode=ro`，主流程无 auto-update 不进入写路径；见 §三.3 Probe D）。未运行 `--auto-update`，未运行 `--window-minutes`（该参数在本脚本不存在，见 §三.4）。

## 二、运行台账（A1，证据 E1/E2/E8）

journal 原文共 7 次运行（覆盖正常 3 次、超时 4 次；原文见 E1）：

| # | 触发 | 起止（journal） | 耗时 | Result | CPU | Memory peak | 依据 |
|---|---|---|---|---|---|---|---|
| 1 | 12-26 21:45 | 21:45:01→21:45:02 | ~1s | Finished | 0 | — | E1 |
| 2 | 12-27 21:45 | 21:45:01→21:45:02 | ~1s | Finished | ~0 | — | E1 |
| 3 | 12-29 03:30（补跑） | 03:30:03→05:30:03 | 2h00m | timeout | 24m29.6s | — | E1 |
| 4 | 12-29 21:45 | 21:45:00→21:59:26 | 14m25s | success | 3m36.0s | — | E1/E8 |
| 5 | 12-31 03:30（补跑） | 03:30:37→05:30:04 | 2h00m | timeout | 21m18.1s | — | E1/E8 |
| 6 | 12-31 21:45 | 21:45:17→23:45:17 | 2h00m | timeout | 16m35.9s | 13.8G | E1 |
| 7 | 2027-01-01 21:45 | 21:45:00→23:45:00 | 2h00m | timeout | 10m16.7s（616.716s） | 15.2G（16,367,869,952 B） | E1/E2 |

配置（E2）：Service `Type=oneshot`、`TimeoutStartSec=2h`、`ExecStart=.venv/bin/python scripts/freshness_update.py --auto-update`、`Environment=FRESHNESS_MAX_DAILY_WRITES=3 FRESHNESS_OPERATOR=systemd`、`Nice=10`；Timer `OnCalendar=*-*-* 21:45:00`、`Persistent=true`、`AccuracySec=1min`；`UnitFileState=static`。最后一次状态：`Result=timeout`、`ExecMainExitTimestamp=23:45:00`、`code=killed`、`status=15/TERM`（E2）。

注：journal 2026-12-28～12-30 晚间无 21:45 记录，12-29/12-31 的 03:30 运行与 `Persistent=true` 的补跑行为一致（补跑原因属推断，见 §四.inferred）。

## 三、耗时构成与探针（A2，证据 E3–E9）

### 3.1 2027-01-01 超时夜时间线（由文件 mtime 与 manifest 直证）

| 时刻 | 事件 | 证据 |
|---|---|---|
| 21:45:00 | service 启动 | E1/E2 |
| 21:46:32 | 进入整库快照（快照名 ts=20270101_214632） | E9 |
| 21:49:22 | 9,378,918,400 B 快照写盘完成（170s，~55MB/s） | E9 |
| 21:49:22→23:37:38 | **校验阶段：quick_check + 71 表全量 COUNT(*)**，6496s（1h48m16s） | E7/E9 |
| 23:37:38 | manifest 落盘：mode=full、table_count=71、total_rows=55,497,278、rows_skipped=false、bytes=9,378,918,400 | E7 |
| 23:37:48 | `data/de080/limit_marks.pkl` 写入（de080_derive 仅 ~10s） | E9/E3 |
| 23:37:49→23:44:21 | de080_ingest 再次整库快照 9.38GB（392s） | E9 |
| 23:44:21→23:44:57 | 该快照校验/manifest 仅 36s（Page cache 热） | E9 |
| 23:45:00 | systemd `TimeoutStartSec=2h` 到期 SIGTERM，service 被终止；数据更新链未跑完 | E1/E2 |

对照：
- 12-31 03:30 运行：快照 03:31:06 起；子进程 `dsde227_derived_refresh.py --once` 仍在 04:05 后继续，最终 `freshness_audit.jsonl` 记录 `2026-12-31T05:07:30 rolled_back attempt 1 ... timed out after 3600 seconds`（E8），说明该次走到了 `run_controlled_command` 的 `timeout=3600`（`scripts/freshness_update.py:501`、`scripts/freshness_update.py:537`），随后 rollback restore（`scripts/db_snapshot.py:386`）又耗时；attempt 2 快照 05:13:15 起、05:30:04 被 systemd 2h 终止（E1/E8，快照名见 freshness_update.log）。
- 12-29 21:45 运行（14m25s success）：`freshness_audit.jsonl` 3 条 rolled_back，原因均为「整库模式必须显式声明 full_db_reason（写库单只准表级模式 snapshot_tables()）；拒绝生成整库快照」，ts=21:47:38 / 21:53:32 / 21:59:26（E8）——两次间隔 ~300s 即 `retry-backoff-seconds=300`（`scripts/freshness_update.py:809` 附近参数，默认 300s），3 次快速失败 + 2×300s 退避 + 快照/回滚 = 14m25s。该报错文本现已不在 scripts/ 中（`grep -rn` 无命中），与 DS-DEV-728 提交 `02043d50`（2026-12-30）放开 API 层拦截一致：放开后 12-31/01-01 不再快速失败，而是进入整库快照全量校验的重路径，暴露超时。

### 3.2 探针实测（全部 /tmp 副本或只读模式，E3–E6）

- **Probe A（de080_derive 阶段，/tmp 副本，`/usr/bin/time -v`）**：wall 12.41s，max RSS 254,820 KB；脚本自带分段：读 stock_daily 188,088 行 8.3s、阈值 8.6s、ST 标记 10.9s、总 12.4s（E3）。证明 45 天窗口窗口读+向量计算不是瓶颈（运行夜同一阶段 10s 量级，见 E9 23:37:38→23:37:48）。
- **Probe B（同 SQL 单日收敛 + 只读 URI，/tmp 副本）**：`file:/tmp/...?mode=ro`；45 天窗口 188,088 行 2.98s vs 单日 5,214 行 0.02s；进程 RSS 257MB 量级（E4）。SQL/CPU 占比极小，排除「读行情表算涨跌停导致超时」。
- **Probe C（快照 verify 两子阶段，/tmp 副本）**：`_quick_check`（`scripts/db_snapshot.py:109`）与 `_full_row_stats`（`scripts/db_snapshot.py:159`）各自 150s 上限实测均未在 150s 内返回（rc=124，E5），与 12-29 热缓存 ~1–2min、12-31 校验 ~22min、01-01 校验 1h48m 的量级一致（方差来自磁盘冷/热与随机 I/O 竞争）。
- **Probe D（默认只读检测，生产库只读）**：`/usr/bin/time -v .venv/bin/python scripts/freshness_update.py --tables stock_lianban`，wall 1.82s，RSS 28,160 KB，输出 `mode=read_only`、`stale: stock_lianban latest 2026-12-25 lag_days=4 critical`（E6）。检测阶段（单表）仅秒级，远非超时原因。

### 3.3 内存峰值定位（A2）

- 01-01 运行 `MemoryPeak=16,367,869,952 B`（15.24 GiB，E2），而全部探针进程 max RSS 仅 0.03–0.26 GB（E3/E4/E6）。
- 进程侧没有单一大数据结构：`de080_derive` 读 188,088 行（Pandas df 量级百 MB）；`freshness_update` 主进程本身不加载大数据。
- 因而 13.8G→15.2G 的峰值来源判断为 **systemd cgroup 记账的 Page cache**（9.38GB 快照写盘 + 9.38GB 源库/快照反复读取，累计贴合 13.8–15.2 GiB），非 Python 堆泄漏；该归因属【推断】（无法回看历史 cgroup memory.stat），但探针 RSS 与峰值量级差 ~100 倍为直接支撑（E2/E3/E4/E6）。

### 3.4 关于 `--window-minutes 3`

`scripts/freshness_update.py` 的 argparse（`scripts/freshness_update.py:800` 起）只有 `--config/--auto-update/--tables/.../--max-retries/--retry-backoff-seconds/--max-daily-writes`，**不存在 `--window-minutes`**（`grep -n "window-minutes" scripts/freshness_update.py` 无命中）。本单以等价的「单日收敛 + 只读 URI」探针替代（Probe B）。

## 四、根因结论（A3）

### confirmed（多源证据直证）

1. **超时直接原因 = 服务 2h 预算在写前整库快照校验阶段耗尽，而非数据更新计算。** 01-01 21:45:00 启动 → 21:46:32 开始 9.38GB 整库快照 → 21:49:22 写完 → 23:37:38 manifest 落盘（校验耗时 1h48m16s，mode=full、71 表、55,497,278 行）→ 23:37:48 才有第一个更新阶段产物 → 23:44:21 第二个 9.38GB 快照 → 23:45:00 被 `TimeoutStartSec=2h` SIGTERM 终止（E1/E2/E7/E9）。
2. **校验阶段内容 = `_quick_check` 全库扫描 + `_full_row_stats` 对 71 表逐表 `COUNT(*)`。** 代码路径：`scripts/db_snapshot.py:192` snapshot → `scripts/db_snapshot.py:236` `src.backup(dst)` → `scripts/db_snapshot.py:242` `_quick_check(dest_path)` → `scripts/db_snapshot.py:249` 只读连源库 → `scripts/db_snapshot.py:251` `_full_row_stats`；跳过阈值 `_ROW_STATS_SIZE_LIMIT = 10 * 1024 ** 3`（`scripts/db_snapshot.py:124`，10 GiB），本库 9,378,918,400 B 小于 10 GiB，未触发跳过（`scripts/db_snapshot.py:162`、E7 `rows_skipped=false`），故对 71 张表全部 `COUNT(*)`（55,497,278 行）。
3. **自动写路径使用的是整库快照而非表级快照。** 运行夜版本的 `freshness_update` 调用 `db_snapshot.snapshot(... keep=2, verify=True)`（HEAD 5f78804 版本；当前工作区在 2027-01-02 00:13 已被并行会话改为 `scripts/freshness_update.py:525` 的 `backup_guard.guard_backup(..., force_table=True)` 未提交版本，见 `git diff`，非本单改动）；夜间产物 manifest 明确 `mode=full`、`tables=71`（E7）。且链上每个写阶段各自再做整库快照：`scripts/de080_ingest_limit_marks.py:88`、`scripts/slde108_market_cap_incr.py:117`、`scripts/slde108_st_history_incr.py:103` 均调用 `db_snapshot.snapshot(DB, ..., keep=2)`，单次运行最多叠加 3–4 份 9.38GB 拷贝（E9 实测 23:37:49 还生成 9.38GB 的 backup_de080）。
4. **时间花在 I/O 等待而非 CPU。** 01-01 运行 CPU 616.7s / wall 7200s（8.6%），12-31 运行 995.9s / 7200s（13.8%）（E1/E2）；Probe A/B/D 计算均 ≤12.4s、RSS ≤257MB（E3/E4/E6）；表现为磁盘/Page cache 受限。
5. **12-29 21:45 的 14m25s 成功与后续超时是两种失败模式。** 12-29 21:45 3 次 attempt 均在秒级因「整库模式必须显式声明 full_db_reason」被拒后按 300s 退避（E8，`retry-backoff-seconds` 默认 300s，`scripts/freshness_update.py:809`）；12-30 DS-DEV-728（02043d50）放开 API 层拦截后，12-31/01-01 进入整库快照校验重路径并在 2h 处被 systemd 终止（E1/E8 与 git 提交历史）。
6. **13.8G→15.2G 与运行行为相关：** E1 记录 12-31 内存峰值 13.8G、01-01 15.2G；E2 精确值 16,367,869,952 B；进程 RSS 探针 ≤0.26GB（E2/E3/E4/E6）。

### inferred（推断，未直接实测）

1. 推断：校验阶段 1h48m 的主体是冷缓存下对 9.38GB 文件的随机页读取（`_quick_check` 全页校验 + 71 表 `COUNT(*)` 的 B-tree 遍历）；热缓存时同量级校验仅 36s（E9 23:44:21→23:44:57），12-29 晚热缓存 ~90–157s，12-31 校验 ~22min，波动与 I/O 冷热/竞争一致。Probe C 两子阶段各在 150s 上限内未完成（E5，并行跑互相争 I/O），未能拆出 quick_check 与 row_stats 的单独耗时。
2. 推断：13.8G→15.2G 峰值来自 cgroup Page cache 记账（系统 31GiB 内存），非进程堆增长；依据是探针 RSS 与峰值差 ~100 倍、无大数据结构（E2/E3/E4/E6）。
3. 推断：12-29 03:30 与 12-31 03:30 的补跑源于 Timer `Persistent=true` 而 21:45 主机未触发（journal 无 12-28/12-30 晚间条目，E1/E2）。
4. 推断：每 attempt 的 rollback restore（9.38GB）与多次 9.38GB 快照叠加进一步放大 I/O 队列与耗时（12-31 从 3600s 超时到 05:07:30 rollback 记账、12-29 03:30 到 04:45:29 记账，E8）。

## 五、修复建议（≥2，含预期效果/风险/可逆性）

1. **【配置级·立即·可逆】提高或拆分超时预算**：将 `fusiontrader-freshness-update.service` 的 `TimeoutStartSec` 由 2h 调至 4h，或把 `freshness_update` 的校验前置改为独立 service/step（避免占满一次 oneshot 窗口）。预期效果：当前 1h48m 校验 + 更新 + 回滚可在窗口内完成，不再被 SIGTERM 断在写库中途；风险：单次占用 9.38GB 快照与磁盘 I/O 时间更长，故障发现延迟；可逆性：改回 `TimeoutStartSec=2h` 即回退。支撑：E1/E2/E7/E9（不需改代码）。
2. **【代码级·建议另立单】自动写路径改用表级快照**：`freshness_update` 的 `run_controlled_command` 改走 `backup_guard.guard_backup(..., tables=[table], force_table=True)`（当前工作区已有并行未提交改动在做此点，需单独立单验证），并让 `de080_ingest`/`slde108_*` 的写前备份同样走 `snapshot_tables`。预期效果：单表快照从 9.38GB 降到该表数据量级，写前校验与回滚从小时级降到秒级，Page cache 峰值（15.2G）随之大幅下降；风险：回滚粒度变单表，需确认同事务其他表不变（已有 fingerprint 机制可兜底）；可逆性：改回 `db_snapshot.snapshot` 即回退。支撑：E7（mode=full/71 表）、E9、E3/E4。
3. **【代码级·建议另立单】校验策略降本**：`db_snapshot._full_row_stats` 对接近 10GiB 的库不做 71 表全量 `COUNT(*)`（降低阈值或改为抽样/跳过并记 manifest），`_quick_check` 改为可选或 `PRAGMA quick_check(1)` 局部校验。预期效果：校验阶段从 1h48m 量级降到分钟级以内，直接消除超时主因；风险：完整性校验强度下降，坏快照检出率降低（可用抽样+大小/MD5 复核补偿）；可逆性：恢复原 verify 参数即可。支撑：E5（>150s 未完成）、E7（55,497,278 行/71 表）、E4（单日 SQL 0.02s）。
4. **【配置级·可逆】避开 I/O 高峰**：把 Timer `OnCalendar` 从 21:45 提前/错峰，或前置「磁盘缓存预热/顺序读」步骤，减少与其他同步/备份任务竞争。预期效果：降低冷缓存随机 I/O 最坏耗时；风险：与其他作业窗口冲突，收益不稳定；可逆性：改回 21:45。支撑：E1/E2/E9（同库热缓存 36s vs 冷缓存 1h48m）。

## 六、发现（范围外，仅记录不处置）

1. 范围外观察：`data/fusiontrader.db` 已达 9,378,918,400 B（接近 10 GiB 阈值 `scripts/db_snapshot.py:124`），后续若跨过 10 GiB，`rows_skipped` 将变为 true，校验耗时可能骤降但行数校验被跳过。
2. 范围外观察：本会话开始时工作区已有大量未提交改动，且 `scripts/freshness_update.py`、`scripts/backup_guard.py` 存在 2027-01-02 00:13 前后的并行改动（`git diff` 见 `force_table=True` 方向）；本单**未验证、未修改**这些改动，建议由 PM 在对应单内完成验证与入库。
3. 范围外观察：journal 无 2026-12-30 晚间 21:45 运行记录（与派单预采集「12-30 数秒完成」不一致），本单以 journal 原文为准（E1）。

## 七、三必答

数据口径声明：本报告只读取现有 systemd/journal 状态、台账产物与写前快照 manifest（`data/dsde289a/backups/freshness_stock_lianban_20270101_214632.db.manifest.json`，mode=full、71 表、55,497,278 行）；探针在 `/tmp` 副本上执行（复制耗时 3:30.76，之后已删除），未修改 `data/fusiontrader.db`、`data/fusiontrader_sim.db` 或任何 data/ 文件；生产库仅以只读 URI 或默认只读模式访问（`scripts/freshness_update.py:74` mode=ro）。

指标来源声明：运行次数/耗时/CPU/内存峰值来自 `journalctl -u fusiontrader-freshness-update.service` 原文与 `systemctl show` 属性（E1/E2）；快照大小/时间/mtime 来自备份目录文件 stat 与 manifest（E7/E9）；脚本耗时与内存来自 `/usr/bin/time -v` 实跑（E3/E4/E6）；失败原因/重试来自 `data/dsde289a/freshness_audit.jsonl`（E8）。

未成交·未执行记录声明：本单为只读诊断，未执行任何写库、未运行 `freshness_update.py --auto-update`、未改任何代码/systemd/cron/库、未做任何交易/下单操作；探针 A/B 在 `/tmp` 副本完成后已删除；无未成交或未执行的交易记录。

## Evidence Matrix

<!-- evidence_gen:v1 rows=10 fp=65dd5521c5a19a1c44c8999cf00ee29b -->

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | journalctl -u fusiontrader-freshness-update.service -S "2026-12-26 00:00" --no-pager -o short-iso | [journal] rc=0，0.0s，首行：2026-12-26T21:45:01+08:00 super-VM systemd[1]: Starting fusiontrader-freshness-update.service - FusionTrader DS-DE-289-A | 虚拟团队/流转/_queue/outbox/DS-DE-301.1/evidence/E1_journalctl.log | 1798824385 | 5467 | 56365aa73dfdec71086ec8ac0836e85f |
| E2 | systemctl cat fusiontrader-freshness-update.service fusiontrader-freshness-update.timer && systemctl show fusiontrader-freshness-update.service -p ExecMainStartTimestamp,ExecMainExitTimestamp,Result,InactiveExitTimestamp,ActiveState,SubState,UnitFileState,TimeoutStartUSec,Type,ExecStart,Environment,MemoryPeak,CPUUsageNSec | [systemd] rc=0，0.0s，首行：# /etc/systemd/system/fusiontrader-freshness-update.service | 虚拟团队/流转/_queue/outbox/DS-DE-301.1/evidence/E2_systemd.txt | 1798824385 | 2473 | 8d0e8f9554fa998194f67a1bfc42205a |
| E3 | cat "虚拟团队/流转/_queue/outbox/DS-DE-301.1/evidence/probeA_de080_derive.txt" | [probeA] rc=0，0.0s，首行：[DS-DE-080] 读取 stock_daily + stock_st_period... | 虚拟团队/流转/_queue/outbox/DS-DE-301.1/evidence/E3_probeA_de080_derive.txt | 1798824385 | 1855 | 35cf3e7b115b4587ed205de15f3ff623 |
| E4 | cat "虚拟团队/流转/_queue/outbox/DS-DE-301.1/evidence/probeB_single_day.txt" | [probeB] rc=0，0.0s，首行：45d rows=188088 elapsed=2.98s | 虚拟团队/流转/_queue/outbox/DS-DE-301.1/evidence/E4_probeB_single_day.txt | 1798824385 | 964 | 8be4cfba49db01183e8d96ca377151cf |
| E5 | cat "虚拟团队/流转/_queue/outbox/DS-DE-301.1/evidence/probeC_quickcheck.txt" "虚拟团队/流转/_queue/outbox/DS-DE-301.1/evidence/probeC_rowstats.txt" | [probeC] rc=0，0.0s，首行：start quick_check on 9.38GB copy | 虚拟团队/流转/_queue/outbox/DS-DE-301.1/evidence/E5_probeC_verify_cap.txt | 1798824385 | 286 | 8733754da171d9082a07e1fd7509a587 |
| E6 | cat "虚拟团队/流转/_queue/outbox/DS-DE-301.1/evidence/probeD_readonly_detect.txt" | [probeD] rc=0，0.0s，首行：{ | 虚拟团队/流转/_queue/outbox/DS-DE-301.1/evidence/E6_probeD_readonly_detect.txt | 1798824385 | 1545 | 56f1ca0656f7bdfcdd4a4ba6843b4bca |
| E7 | cat "虚拟团队/流转/_queue/outbox/DS-DE-301.1/evidence/freshness_manifest_20270101.json" | [manifest] rc=0，0.0s，首行：{ | 虚拟团队/流转/_queue/outbox/DS-DE-301.1/evidence/E7_manifest.txt | 1798824385 | 2606 | 3d440454aeb3c258201dbaaebd80a34c |
| E8 | cat data/dsde289a/freshness_audit.jsonl | [audit] rc=0，0.0s，首行：{"ts": "2026-12-09T15:13:13", "table_name": "position_snapshot", "rows_inserted": 0, "md5_before": null, "md5_after": nu | 虚拟团队/流转/_queue/outbox/DS-DE-301.1/evidence/E8_audit.txt | 1798824385 | 11909 | db83cd170d159b187f493bb165f0eb34 |
| E9 | ls -la --full-time data/dsde289a/backups/ data/de080/limit_marks.pkl data/de080/backup_de080_20270101_233749.db data/de080/fingerprint_after_de080_20261231_035557.json | [mtimes] rc=0，0.0s，首行：-rwxr-xr-x 1 super super 9378918400 2027-01-01 23:44:21.421469827 +0800 data/de080/backup_de080_20270101_233749.db | 虚拟团队/流转/_queue/outbox/DS-DE-301.1/evidence/E9_mtimes.txt | 1798824385 | 1218 | ced05c1b775b42411e6c4f5dd2e57b4f |
| E10 | stat -c '%n %s %Y' data/fusiontrader.db data/fusiontrader_sim.db && git rev-parse HEAD && git status --porcelain -- scripts/freshness_update.py scripts/backup_guard.py scripts/db_snapshot.py | [dbstat] rc=0，0.0s，首行：data/fusiontrader.db 9378918400 1798806803 | 虚拟团队/流转/_queue/outbox/DS-DE-301.1/evidence/E10_dbstat_head.txt | 1798824386 | 413 | 7483f3e484fe735498e1306b5126147b |
| 解释器 | `.venv/bin/python -V` | 3.14.10 | 虚拟团队/流转/_queue/outbox/DS-DE-301.1/evidence/E10_dbstat_head.txt | 1798824386 | 413 | 7483f3e484fe735498e1306b5126147b |
