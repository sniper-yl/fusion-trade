> **⛔ 已撤销 · 角色错配（守门人 SL-477，2026-12-31）**：本单误派「开发」；分钟线落库与定时挂载归 **数据工程**（先例 SL-DE-132/133）。开发已于 10:45 领票但**零产出**（outbox 空、无代码文件），票已撤出待办盘（`_state/withdrawn/SL-DEV-068.1.md`）、卡片已归档、HOLD/PENDING 已清；本文件留档不执行，`SL-DEV-068` 号作废不复用。改立 **SL-DE-155（#5098）** 归位数据工程。

---
conflict:
  writes_tables: ["min_bar", "sync_state"]
  reads_tables: ["min_bar", "sync_state", "trade_calendar"]
  external_source: "tdx"
  workspace_paths: ["scripts/archive_minute_history.py", "config/daily_chain.yaml", "tests/test_sldev068_minute_archive.py"]
  parallel_ok: false
---

# 派单：SL-DEV-068 · 分钟线历史库补归档与每日归档接线

> **单号**：SL-DEV-068
> **索引**：#5097
> **台账回合**：SL-476（立单派发）
> **派发角色**：策略线守门人　**承接角色**：开发（DEV，自流转票盘认领）
> **任务性质**：数据工程/开发（82G 历史库增量补归档 + 现有定时链接线与失败告警，含写库）
> **优先级**：P0（与自动出票 `SL-DEV-068.1` 票面一致）

## 📋 派单前置状态核实表（派单前必填）

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 白名单检查 | 查 `虚拟团队/白名单.md` | ☑ 否（SL-DEV-068 不在白名单） | 守门人 / 2026-12-31 |
| 读索引实行 | 读策略线任务表尾部（#5095/#5096） | #5095 SL-DEV-067「结案」、#5096 SL-QA-165「结案」，无同主题在办单；新增 #5097「已派发」 | 守门人 / 2026-12-31 |
| 读台账最新回合 | `tail 虚拟团队/05-台账.md` | 末 SL 回合 SL-475（SL-DEV-065/SL-QA-162 结案）；SL-476 查重 0 | 守门人 / 2026-12-31 |
| 读交付件/报告 mtime | 新单无历史交付件 | 不适用（新立） | 守门人 / 2026-12-31 |
| 三源一致性 | 索引/台账/库内实测 | ☑ 一致：新单三源皆空；库内现状实测见 §零 | 守门人 / 2026-12-31 |
| hm_map 专项 | 不涉及 hm_map | 不适用 | 守门人 / 2026-12-31 |

## §零 前置状态核实确认与立单实测证据

- ☑ 白名单检查通过（非白名单）。
- ☑ 索引实行已读，状态：#5096 及以前策略线任务均已结案/暂缓，当前待办票盘 inbox=0、claimed=0（`queue_ticket.py status` 实测）。
- ☑ 台账最新回合已读：SL-475；本单立单回合 SL-476。
- ☑ 三源一致性确认：☑ 一致（新单无交付件，索引与台账同步落 SL-476）。
- ☑ **取件指纹（G-4）**：以下为**立单依据实物**（规则文档与参考脚本/配置）机出 size/mtime/MD5（本单为新派开发单，尚无自身 outbox，严禁伪造 outbox 指纹）：

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `虚拟团队/流转/口径定稿-DS-AR-030-系统线实时库定位口径-架构.md` | 15221 | 1795704788 | `4c4e02b9b9f0e853f2ce9a55bb975555` |
| `scripts/parse_minute_store.py` | 5278 | 1795704788 | `f7bfadd8ca0884053539c018ad3edaee` |
| `scripts/dsde155/minute_update.py` | 13943 | 1796812292 | `0b1317900692ab47313152dca78d9d3e` |
| `config/daily_chain.yaml` | 12020 | 1797486213 | `02051023e84a955f8eb1fc2735efc5cf` |
| `scripts/db_snapshot.py` | 26527 | 1798563804 | `b531fd0c10409a0a8cf7d94653796a9b` |
| `scripts/backup_scope_check.py` | 8234 | 1798563784 | `6c0a1f78ad6a6e860d6944e6144bec9f` |
| `scripts/run_daily_chain.py` | 34617 | 1796817174 | `51a715854c1b4581a1ce9b8e6877ab7a` |

### 立单前只读实测事实（守门人亲核，作为本单设计输入；禁按文件名猜）

1. **历史库水位与结构**（`file:data/store_str_minute_history.db?mode=ro&immutable=1` 只读）：
   - `min_bar` 最大 `trade_date` = **`2026-11-09`**（`SELECT trade_date FROM min_bar ORDER BY trade_date DESC LIMIT 1` 实测）；`sync_state` 中 `1m`、`5m` 的 `last_synced_date` 均为 **`2026-11-09`**。
   - `min_bar` 共 16 列：`code, market, freq, trade_date, bar_time, open, high, low, close, amount, volume, ingested_at, source_file, vendor, source, level_tag`；**主键 PK = `(code, freq, trade_date, bar_time)`**（`market` 不在 PK 内）。索引仅有 PK autoindex、`idx_min_bar_trade_date`。
   - 既有行实测样本：`('sh000001', 'sh', '5m', '2026-11-09', '0935', ..., 'D:\\new_tdx\\vipdoc\\sh\\fzline\\sh000001.lc5', 'tdx_local', 'post_close', 'fact_retention')`——即 **`code` 带市场前缀、`bar_time` 为 `HHMM` 4 位、`vendor='tdx_local'`、`source='post_close'`、`level_tag='fact_retention'`**。注意：`level_tag` 生产实值是 `fact_retention`（不是 DS-AR-030 文档字面的 `validation`），**本单必须沿用同表既有实值 `fact_retention`，不得引入第三套标签**。
   - 日志模式：**WAL**（文件头字节 18–19 = `[2,2]`）。
2. **实时库水位、残卷嫌疑与锁**（`data/store_sys_realtime.db`，journal bytes `[1,1]` = **legacy DELETE 回滚日志模式**，写事务期间排斥一切只读连接）：
   - `min_bar` 最大 `trade_date` = **`2026-12-30`**；`sync_state` 中 `1m`/`5m` 的 `last_synced_date` 均为 **NULL**（`dsde155` 走 `parse_minute_store.import_file` 不更新 `sync_state`）。
   - `data/dsde155/minute_status_check.json`（2026-12-31 06:30 生成）记录实时库 `min_bar` 最新交易日有界行数仅 **170,751 行**（而全市场 A 股 1m≈240 根/票 + 5m=48 根/票 × ~5200 票 ≈ **150 万行/日**），且 `config/dsde155/dsde155_update.yaml` `minute.policy: incremental_import`、`source.sample_files: 200`（`dsde155_main.py` 调用 `import_minute_incremental(cfg, out_dir, ts)` 未覆写 `sample_files`，默认取 yaml 的 200）→ **实时库 `min_bar` 自 2026-11-10 以来的数据高度疑似抽样/非全市场截面**。
   - 立单时实测：PID 828811 `dsde155_main.py --once`（09:32 启动，运行 1 小时+）持实时库写事务，守门人只读点查 `mode=ro` + `busy_timeout=8000` 报 `sqlite3.OperationalError: database is locked`。
3. **本地通达信文件源完整可用**：`/home/super/tdx_data/new_tdx/vipdoc/{sh,sz,bj}/{fzline,minline}` 下 `.lc5/.lc1` 文件数分别为 sh 4883/4880、sz 4431/4430、bj 365/365；`sh600000.lc5` 覆盖 `2025-01-02` 至 `2026-12-30`，`sh600000.lc1` 覆盖 `2026-07-13` 至 `2026-12-30`——**完整覆盖 2026-11-10 至最新交易日**，且与历史库 DS-DE-026 同源、可复用 `scripts/parse_minute_store.py` 的 `parse_lc_file`。
4. **`scripts/sync_minute_store.py --archive` 现有实现不可用且未接定时**（全仓 grep 无任何 timer/脚本调用它）：① SQL 引用实时库不存在的 `quote_ts` 列与历史库 INSERT 16 列中多出的 `quote_ts`（会直接 `OperationalError: no such column: quote_ts`）；② 只取 `today_str()`（跨午夜/非交易日错位）且只归档 `freq='1m'` 漏 5m；③ 代码目录硬编码 `D:\new_tdx\...`（Ubuntu 取 0 票）；④ 写历史库标签写死 `validation`（与历史库实值 `fact_retention` 冲突）。
5. **定时链与快照硬规则**：
   - `fusiontrader-daily-chain.timer`（21:00，`User=super`）运行 `.venv/bin/python scripts/run_daily_chain.py run --wait-stamp`，清单 `config/daily_chain.yaml`；`run_step_command` 子进程 `cwd=ROOT`、超时 3 小时、注入 `DS_DE_TRADE_DATE`；`S5_failure_alert`（`must_run: true`）的 `alert_step` 会对所有 `status == "failed"/"skipped"` 的步骤调 `send_alert`（`NOTIFY_CMD` 或兜底 `data/daily_chain/alerts.jsonl`）。
   - 本机 `sudo -n true` 需要密码（无免密 sudo）→ **不得要求改 `/etc/systemd/system/`**，接现有 `daily-chain` 即满足「接进现有定时链」。
   - 写库单快照硬规则（`DS-DEV-728`）：`scripts/backup_scope_check.py --write-op` 对 `mode=full` **一律 FAIL(rc=2)**，只准 `mode=table` 且 `manifest.tables` 与 `--declared` 集合完全一致。

## §一 任务目标

按 DS-AR-030「收盘后归档进历史库、两库各自保留标记、实时库不删数据」口径，完成 3 项目标（用户原话 3 条要求 + 立单实测风险硬化）：

1. **补归档 2026-11-10 至最新交易日**：
   - 新建独立脚本 **`scripts/archive_minute_history.py`**（不得以损坏的 `sync_minute_store.py --archive` 直接接定时或交付）。
   - 写库前先查两库重叠区间与实时库完整性，出重叠预查报告（目标日期序列、历史库各日已有存在性与有界计数/代码覆盖、实时库对应区间覆盖代码数/行数评估、预计写入行数、快照路径）。写入统一 **`INSERT OR REPLACE INTO min_bar`**（PK 幂等）。
   - **源选择裁定（防把抽样残卷归档成历史）**：阶段 0 必须先用只读有界方法核实实时库 `min_bar` 在目标区间是否为全市场截面（对照本地 `.lc1/.lc5` 当日全市场文件规模，不得为核查对 82G 库做全表 COUNT(*)）。**若实时库 `min_bar` 非全量（170,751 行/日强烈提示为抽样），数值源必须改用本地全量 `.lc1/.lc5`（`/home/super/tdx_data/new_tdx/vipdoc`，经 `scripts/parse_minute_store.parse_lc_file` 解析）进行归档**；若核实实时库确为全量且与本地源一致，方可按实时库归档（须在交付中给出全量证据）。无论选哪个源，写入历史库的标记必须与历史库同表既有口径一致（见 §三 A5），且不得把标签标成 `realtime/advice`。
2. **每日归档接进现有定时链 + 失败告警**：
   - 在 **`config/daily_chain.yaml`** 新增一步 `S3b_minute_archive`（`type: "command"`，`cmd` 以 **`.venv/bin/python scripts/archive_minute_history.py --daily ...`** 开头，禁裸 `python`/`python3`；建议 `depends_on: ["S1_daily_increment"]`；目标日优先对齐实时库 `min_bar` 最新交易日，但须满足 §三 A3 最新日期一致性与本地源完整性校验，非交易日按 `trade_calendar` 跳过不报错）。
   - 复用现有 `fusiontrader-daily-chain.timer`（21:00）触发，**不改 `/etc/systemd/system/`**；归档失败（`rc != 0`）由 `daily_chain` 既有 `S5_failure_alert` 告警（或等效已验证机制），告警落 `data/daily_chain/alerts.jsonl`（或 `NOTIFY_CMD` 配置的外部通道）。脚本须用文件锁（`flock` 或 `fcntl` 锁文件，路径放 `data/minute_archive/`）防同日重入并行写历史库，并对实时库/历史库写连接设置合理 `busy_timeout`（历史库 `timeout >= 120s`）；**禁 `immutable=1` 打开正在写入的实时库**（legacy 回滚日志模式下 `immutable=1` 会忽略热日志读到不一致页）。
   - 日常增量模式（`--daily`）须自动追平「上次已归档 `sync_state.last_synced_date` 的次一交易日」至「目标最新交易日」的缺口（而非只看自然日当天 `today_str()`），保证 11-10 断档模式不会复发。
3. **验收口径**（用户三条原样保留 + 可执行细化，详 §三-A）：
   - 历史库 `sync_state`（1m、5m）`last_synced_date` 最新日期与实时库 `min_bar` 最新交易日一致（立单时点两者目标均为 `2026-12-30`；同时等于历史库 `min_bar` 最大 `trade_date`）；
   - 抽 3 只票对拍行数（`sh600000` + 固定 seed=42 从全市场非指数代码抽 2 只，写入交付清单，不得挑选后即改）；
   - 实时库不删数据（本脚本对实时库零写、零 DELETE）。

## §二 前两次漏洞 → 本单针对性硬化

- **历史断档根因**：DS-AR-030 定了「收盘后归档」但从未接定时；`dsde155` `incremental_import` 配的是写**实时库**（`db_path: data/store_sys_realtime.db`），历史库停在 11-09；`sync_minute_store.py --archive` 本身有 4 处缺陷且零调用。→ 硬化：独立可测脚本 + `config/daily_chain.yaml` 显式 step + `--daily` 按 `last_synced_date` 补缺口。
- **抽样当全量 / 假闭环风险**：`sample_files: 200` 与最新日 170,751 行提示实时库可能是抽样残卷，若直接归档并推 `sync_state.last_synced_date` 会造成「日期到了但 98% 股票无数据」的假闭环。→ 硬化：源全量预核 + 反例 R5（单日截面完整度门禁，不完整拒推该日 `sync_state` 并告警）。
- **标签第三套 / 列结构错位**：历史库实值 `level_tag='fact_retention'`、`code` 带 `sh/sz/bj` 前缀、`bar_time='HHMM'`、PK 不含 `market`；`sync_minute_store.py` 误用 `quote_ts` 与 `validation`。→ 硬化：列映射与标签白名单固定并与 11-09 基线行逐字段断言（A5）。
- **实时库锁与 82G 大库误操作**：实时库为 DELETE 日志模式、正被长事务持锁；82G 历史库禁全表扫、禁重建。→ 硬化：只读 URI + 超时 + 按 `(trade_date, freq)` 分批事务提交 + `sync_state.rows` 禁止全表 `COUNT(*)` 重算 + 写前磁盘空间预检。
- **`sync_state.rows` 更新红线**：历史库 `sync_state` 现有 `rows`（5m=198,917,846）是历史累计统计值，若每跑一天就 `SELECT COUNT(*) FROM min_bar WHERE freq=?`（无 `trade_date` 条件）会对 82G 表做全表扫。→ 硬化：`sync_state.rows` 用「原值 + 本次净增行数（按写入前有界重叠预查精确差额）」维护，或明确只更新 `last_synced_date/updated_at/note` 并在交付声明口径；**严禁无日期条件的全表 COUNT(*)**。

## §二-B 备份范围（写库/快照单必填）

> 依据：写库单禁整库复制（`backup_scope_check.py --write-op` 对 `mode=full` 一律 FAIL）；但 82G 库 `min_bar` 若用 `db_snapshot.py --tables min_bar` 原样整表 `SELECT *` 复制约 82G，违背「只追加不重建、表级快照体积可控」初衷。本单采用 **`sync_state` 标准表级快照 + `min_bar` 受影响切片表级快照（独立快照库文件）**，零修改 `db_snapshot.py` / `backup_scope_check.py` 即可同时满足红线与机检 PASS。

| 核查项 | 填写内容 | 判据 |
|---|---|---|
| **备份模式** | ☑ 表级（`sync_state` 用 `.venv/bin/python scripts/db_snapshot.py --db data/store_str_minute_history.db --tables sync_state --out-dir data/sldev068/backup --prefix sync_state_bak --keep 2`；`min_bar` 用切片表级快照，见下行） | **禁整库快照**；禁 `--tables min_bar` 不带切片过滤的全表复制 |
| **表清单** | `min_bar,sync_state`（历史库内实际被写的两张表；实时库零写不需快照） | 两份快照的 `manifest.tables` 分别精确等于 `["sync_state"]` 与 `["min_bar"]`，分别跑 `backup_scope_check.py --write-op --declared sync_state` 与 `--declared min_bar` 均 **PASS rc=0** |
| **`min_bar` 切片表级快照规格** | 用 `scripts/archive_minute_history.py` 内置函数生成独立快照 `.db`：① 从历史库 `sqlite_master` 原样取 `min_bar` 建表 DDL（含 PK）与显式索引 DDL；② 只插入 `trade_date BETWEEN :dmin AND :dmax` 且属于本次将被 REPLACE 的区间/代码范围的**写前既有旧行**（若重叠预查=0 行，则 `min_bar` 快照表为 0 行空表，manifest 记录 `"slice_where": "...", "pure_append_no_overwrite": true`）；③ 同目录写 `<快照名>.manifest.json`，至少含 `mode:"table"`, `tables:["min_bar"]`, `bytes`, `rows:{"min_bar": <实际灌入行数>}`, `full_db_reason:null`, `source_db`, `created_at`；④ 对切片快照跑 `PRAGMA quick_check`（快照文件很小，秒级）并断言 `rc/result=ok`；⑤ 切片快照也放 `data/sldev068/backup/` 同族轮转 `keep=2`（仅轮转而不得触碰任何其他前缀历史备份） | 粗评/复核用 `backup_scope_check.py --snapshot <min_bar切片快照.db> --declared min_bar --write-op` 必须 **PASS rc=0**，且断言非空时可用切片快照精确恢复被覆盖旧行 |
| **预估体积** | `sync_state` 快照 < 0.1 MB；`min_bar` 切片快照 = 重叠区间将被覆盖旧行体积（预期重叠=0 时 < 1 MB；若重叠>0 以实测重叠区间体积为准，须 << 1 GiB 并说明） | `bytes` 写进 manifest 与交付 Evidence Matrix |
| **轮转 keep** | 2（同目录、同族前缀正则精确匹配，禁误删他族备份） | 沿用 `db_snapshot.py` 轮转语义 |

> 粗评必跑核查命令（两条都要 PASS）：
> - `.venv/bin/python scripts/backup_scope_check.py --snapshot <sync_state快照.db> --declared sync_state --write-op`
> - `.venv/bin/python scripts/backup_scope_check.py --snapshot <min_bar切片快照.db> --declared min_bar --write-op`

## §三 验收门槛

### §三-A 正向门槛（A1–A8，全部满足才准交付）

- [ ] **A1 补归档范围与重叠预查报告**：完成 `2026-11-10` 至目标最新交易日（立单时 `2026-12-30`，以执行时实际可得的最新完整交易日为准并在交付写明）的全量补归档；交付附写前重叠预查报告 JSON/表（各交易日 H 是否已有、重叠代码数/行数有界统计、源选择结论【实时库全量 or 本地 `.lc1/.lc5` 全量】及证据、预计与实际写入行数、净增行数）。报告不含任何全表 `COUNT(*)`。
- [ ] **A2 幂等可重跑**：对同一补归档区间连跑第 2 次，历史库 `min_bar` 目标区间行数（有界 `WHERE trade_date BETWEEN ...`）与第 1 次后完全一致，净写入新 PK 行数=0（`INSERT OR REPLACE` 等值重写不增行），随机抽 100 个 PK 的全部字段 MD5 哈希两次一致。
- [ ] **A3 `sync_state` 最新日期一致**：只读查询历史库 `sync_state`（`freq IN ('1m','5m')`）的 `last_synced_date` == 历史库 `min_bar` 最大 `trade_date`（用 `ORDER BY trade_date DESC LIMIT 1` 有界取，禁全表 COUNT）== 实时库 `min_bar` 最新交易日（立单基准 `2026-12-30`；若因当日盘后实时库又进了新交易日而本地源尚未同步导致差异，须在同一拍复跑证明追平或明确给出非故障证据并由守门人裁定，默认按相等验收）。`sync_state` 更新过程未触发全表 `COUNT(*)`。
- [ ] **A4 抽 3 票行数与数值对拍**：`sh600000` + 固定 `seed=42` 随机抽取的 2 只沪深 A 股（非指数、非北交所优先可说明，抽中后固定写入交付清单）：在补归档区间内每个交易日（剔除经核实停牌/新股未上市日并附本地源无数据证明），历史库 1m 行数 == 数据源解析行数 == 240（常规完整交易日），5m 行数 == 48；每票随机抽 3 个交易日的 OHLCV/amount/volume 与数据源逐 bar 对拍最大绝对差为 0（浮点按源解析精度）。同时附上这 3 票在实时库 `min_bar` 的同期行数作对照列（若实时库缺行如实写「实时库残卷对照值」，不得篡改历史库数据去凑实时库残卷）。
- [ ] **A5 标签与字段口径零第三套**：补归档新增行抽查与全区间有界聚合验证：`code` 全部带 `sh/sz/bj` 市场前缀（与 11-09 基线格式一致）、`market` 为对应 `sh/sz/bj`、`bar_time` 格式与基线一致（`HHMM` 4 位或基线同格式）、`source` 与历史库 11-09 基线一致（`post_close`）、`level_tag` 与历史库 11-09 基线一致（`fact_retention`，**禁写 `advice` 或混入 `realtime` 标签**）、`vendor='tdx_local'`（或若源为实时库须给出明确映射理由且不得用 `realtime` 标识写入历史库——默认本地源故写 `tdx_local`）、OHLC 为正且 `high>=max(open,close)` / `low<=min(open,close)`（或如实报告源自身异常行数，禁造数插值）。
- [ ] **A6 实时库零删改**：归档脚本连接实时库一律 `sqlite3.connect("file:...?mode=ro", uri=True, timeout=...)` 且首条执行 `PRAGMA query_only=ON`（禁 `immutable=1` 用于活实时库）；代码静态检查无任何对实时库的 `INSERT/UPDATE/DELETE/REPLACE/DROP/VACUUM`；给出运行前后实时库 `min_bar` 在补归档区间的有界行数/抽样 PK 对拍（运行期间若有其他系统进程正常追加新交易日属正常，但归档脚本自身零写，须以审计/代码与 SQL trace 证明）。
- [ ] **A7 每日归档定时接线与失败告警实测**：
  - `config/daily_chain.yaml` 新增 `S3b_minute_archive`（`type: "command"`、`cmd` 用 `.venv/bin/python`、幂等、自动按缺口追平）；YAML 解析合法；`S4_health_report`、`S5_failure_alert` 原配置保持可运行（若把 `S3b_minute_archive` 加入 `S4_health_report.depends_on` 亦可，但 `S4`/`S5` 必须保持 `must_run: true`）。
  - 隔离实跑 `.venv/bin/python scripts/run_daily_chain.py run --only-steps S3b_minute_archive,S4_health_report,S5_failure_alert`（若 `--wait-stamp` 非必需则不带）→ rc=0，`run_log.steps.S3b_minute_archive.status == "ok"`，且当日已归档时重跑净增 0。
  - 故障注入实测告警（在临时 `--config` 副本里把 `S3b_minute_archive.cmd` 换成确定性非 0 退出的测试命令、把 `notify.fallback_file` 指向临时文件，跑 `--only-steps S3b_minute_archive,S4_health_report,S5_failure_alert`）→ `S3b` 状态 `failed`、`S4`/`S5` 仍执行（不阻塞）且临时告警文件中出现 `步骤 FAILED` / `S3b_minute_archive` 的 `critical` 告警 JSON。故障注入**只在临时配置副本**做，不得污染正式 `config/daily_chain.yaml` 或伪造告警。
- [ ] **A8 快照合规与红线自证**：两份表级快照（`sync_state` 标准表级快照 + `min_bar` 切片表级快照）均通过 §二-B 两条 `backup_scope_check.py --write-op`（rc=0）与快照 `quick_check=ok`；全过程零整库复制、零 `shutil.copy2`/`cp` 复制 82G 库、零 `VACUUM`、零 `integrity_check`、零 `DROP`/重建表或索引；所有单元测试仅在 `tmp_path` 小型夹具库上运行，**测试代码不得连接或写入 82G 生产库**。

### §三-B 反例门槛（R1–R6，不得少于 3 条；须给出命令 + 真实输出 + rc）

| # | 反例输入（怎么造） | 期望行为（必须拒绝/告警/不落脏盘） |
|---|---|---|
| R1 | **幂等与重复补跑**：对已归档区间完整重跑第 2 次（生产只读核对或 `tmp_path` 全量模拟均可，交付同时给 A2 生产有界证据） | 第二次无净增行（目标区间行数前后相等）、无 PK 重复（PK 约束保证）、抽样哈希不变；若实现错误用了 `INSERT` 非 `REPLACE` 会因 PK 冲突报错 `rc != 0`（脚本自身必须走 `INSERT OR REPLACE` 正常 `rc=0` 幂等） |
| R2 | **重叠覆盖与快照可回滚**：在 `tmp_path` 测试库预置某日若干「旧值行」（与未来源值不同），执行归档 | 重叠行被 `INSERT OR REPLACE` 正确更新为新值、PK 行数不膨胀；写前生成的 `min_bar` 切片快照非空且内含这些旧值行，`backup_scope_check.py --write-op` 对该快照 PASS；用切片快照恢复测试库后旧值逐行还原一致 |
| R3 | **实时库只读与锁超时保护**：① 用归档脚本内部打开实时库的连接尝试执行 `DELETE FROM min_bar WHERE 1=0` 或 `CREATE TABLE`；② 在 `tmp_path` 用另一连接对模拟源库 `BEGIN EXCLUSIVE` 持锁不释放，令归档 `--timeout` 参数（须支持测试用短超时参数）以短超时运行 | ① `mode=ro` + `PRAGMA query_only=ON` 抛 `sqlite3.OperationalError`（readonly / query_only）且源库零变化；② 归档脚本在超时后**明确非 0 退出并写错误原因**，绝不强杀持锁进程、绝不部分提交后静默推 `sync_state`、绝不使用 `immutable=1` 绕过锁；测试后清理测试锁文件与临时库 |
| R4 | **快照范围红线**：① 调 `scripts/db_snapshot.py --db ...` 不带 `--tables` 且不带 `--full-db-reason`；② 构造 `manifest.mode="full"` 的假快照 JSON 跑 `backup_scope_check.py --snapshot ... --declared min_bar,sync_state --write-op`；③ 归档脚本在缺少有效写前快照（路径不存在或 `quick_check` 失败）时尝试真实写历史库 | ① `db_snapshot` `rc=2` 拒绝；② `backup_scope_check.py` 输出 `FAIL` 且 `rc=2`；③ 归档脚本 fail-closed `rc != 0` 且拒绝写入任何历史库行 |
| R5 | **抽样残卷拒绝假闭环**：在 `tmp_path` 测试夹具构造某交易日数据源代码覆盖率远低于正常全市场（如仅 200 只/正常约 5200 只，且非休市），跑归档 | 该日**拒绝作为完整日推进 `sync_state.last_synced_date`**（fail-closed 停在该日前一日并返回非 0 或显式异常状态 + 告警日志），不得只插 200 只残卷就把 `sync_state` 推到该日；交付说明正常交易日最低完整度判据（如按本地可用 `.lc` 文件数 vs 预期股票池比例阈值，参数化可配、默认值写明）及停牌潮不误判的口径 |
| R6 | **daily-chain 失败告警真实触发**：临时 `--config` 副本令 `S3b_minute_archive` 命令返回非 0（如 `.venv/bin/python -c 'import sys;sys.exit(7)'`），`fallback_file` 指临时文件，跑 `--only-steps S3b_minute_archive,S4_health_report,S5_failure_alert` | 运行结果 JSON 中 `S3b_minute_archive.status="failed"`、`returncode` 非 0，`S4_health_report` 与 `S5_failure_alert` 均执行，临时告警 JSONL 含针对 `S3b_minute_archive` 的 `critical` 记录（`grep` 实测输出 + rc=0） |

## §四 结论分档

- **PASS**：A1–A8 全过、R1–R6 全有真实运行证据且 `rc` 符合预期（预期失败的反例以「按预期被拒绝的退出码/异常」为通过，主命令证据 rc=0；脚本自检须区分）。
- **PASS_WITH_CAVEAT**：仅非阻断性附注（须守门人裁定采纳；涉及 A3 日期不一致、A5 标签漂移、R5 残卷未拦截、R6 告警未落盘的一律不得归 CAVEAT 放行）。
- **FAIL**：任一 A 硬门槛或 R 反例未过，或触碰 82G 红线（全表扫/整库复制/重建/`VACUUM`/删实时库数据/第三套复权或标签口径）。

## §五 执行约束

- 🐍 **Python 解释器硬约束**：一切 Python 调用写 **`.venv/bin/python`**（含 `daily_chain.yaml` 新增 `cmd`、测试子进程调用、证据矩阵命令），禁裸 `python3`/`python`（既有未改行除外）；禁升级/改动系统 Python。
- 📊 **Evidence Matrix 七列与 `解释器` 行**：交付件精确二级标题 `## Evidence Matrix`，七列表头（编号 / 实跑命令 / 实际输出摘要 / 仓根相对路径 / mtime 秒 / 字节 / MD5，列名格式须满足 `three_read` / seal 机检——参照 `scripts/` 现行 seal 表头规则，写完后自查 seal 格式校验），表内强制含：
  `| 解释器 | .venv/bin/python -c 'import sys;print(sys.version.split()[0])' | 3.14.10（须 3.14.x） | — | — | — | — |`
  交付前跑 `.venv/bin/python scripts/interpreter_version_check.py <交付件路径>` PASS。
- **82G 历史库红线（违反即返工 + 红线追责）**：
  - `data/store_str_minute_history.db` **只追加/幂等更新区间行，禁重建**；禁无 `trade_date` 或 PK 前缀条件约束的全表 `COUNT(*)` / 全表扫；禁 `PRAGMA integrity_check` 全库（快照小文件只准 `quick_check`）；禁 `VACUUM`；禁 `DROP` 或重建 `min_bar`/索引；禁 `shutil.copy2`/`cp` 复制 82G 库文件。
  - 历史库保持原 journal_mode（WAL）不动；写入按 `(trade_date, freq)` 分批事务提交（禁止跨 36 天一个超大事务把 `-wal` 撑爆磁盘），每批 commit 后检查剩余磁盘空间；写前预估「新增字节 + 至少 2×WAL 峰值余量」，可用空间不足则拒绝执行并告警（当前 `/` 可用约 300G）。
  - 禁改动其他在办任务的 `data/` 工作副本（AGENTS.md §二.6）；本单数据产物统一放 **`data/sldev068/`**（快照放 `data/sldev068/backup/`），`data/` 一律不进 git。
- **并发与进程约束**：不杀 `dsde155` 或任何系统进程、不停/改任何 systemd timer；与 `dsde155` 长写锁共存时，历史库连接 `timeout>=120`、实时库读取尽量放在 dsde155 写窗外或用短查询分批读（若实时库持锁超时，归档脚本读实时库失败应明确报错告警，不可卡死或读脏页）。归档脚本自身加 `fcntl.flock` 文件锁防并发重入。
- **复权口径**：本单为原始分钟 OHLCV 搬运归档，不涉及复权因子计算，**禁止顺手改 `adj_factor` 或引入任何复权口径**（AGENTS.md 红线 11）。
- **测试隔离**：`tests/test_sldev068_minute_archive.py` 只用 `tmp_path` 构造小库与临时小文件，严禁单测直接写 `data/store_str_minute_history.db` 或 `data/store_sys_realtime.db`。提交前实跑 `.venv/bin/python -m pytest tests/test_sldev068_minute_archive.py -q`（rc=0）及既有分钟解析相关回归（若有受影响面须列出并实跑，附真实输出与覆盖范围声明，不得只写「N/N 通过」）。

## §六 交付物与取证

1. **交付件**：主仓 `虚拟团队/流转/交付-SL-DEV-068-分钟线历史库补归档与每日归档接线-开发.md`（首行 `# 交付：SL-DEV-068 · 分钟线历史库补归档与每日归档接线`），首屏含三必答声明（数据口径声明 / 指标来源声明 / 未成交·未执行记录声明）。正文必须给出：
   - 源选择结论与阶段 0 实时库完整性核查实测数据；
   - A1–A8 逐项结论与真实输出、R1–R6 逐条「构造命令 + 实际 stdout/stderr 摘录（含 rc）+ 期望拒绝/告警证据」（遵循 05 §六：只有结论文字无实际输出、或 rc 非 0 无正当说明者证据无效）；
   - 覆盖范围声明（覆盖了哪些交易日/频率/标的，未覆盖哪些及原因）；
   - `sync_state` 更新口径、`level_tag/source/vendor` 标签值、3 只对拍股票代码清单与逐日行数表；
   - 回滚指引（如何用 `sync_state` 快照恢复 `sync_state` + 如何用 `min_bar` 切片快照恢复重叠旧行，或纯追加区间按 `trade_date` 精确 DELETE 的回滚 SQL，须说明 DELETE 回滚仅限本单新增区间且不触碰 11-09 及更早数据）；
   - `## Evidence Matrix`（含 `解释器` 行，每行给真实路径/mtime/字节/MD5）。
2. **patch 与证据**：同批导出主仓 `虚拟团队/流转/SL-DEV-068.patch`（含 3 个交付文件的 git diff，新增文件须以 `git add -N` 或等价方式纳入 patch，保证对干净基线 `git apply --check` 通过；**patch 字节数必须 > 0**）及 `_evidence/SL-DEV-068/`（E0–E*：重叠预查 JSON、sync_state 前后值、3 票对拍表、备份 `backup_scope_check` 输出、pytest 输出、daily-chain 正常与故障注入 run JSON 与告警 JSONL 摘录、标签聚合检查输出），全部放主仓并写清相对路径。
3. **outbox 封章**：仅原认领者将交付件副本、`SL-DEV-068.patch`、证据目录与 `DONE_SL-DEV-068.md`（front-matter：`task_id: SL-DEV-068`、`stage` = 票面 stage 实值【如 `dev` 或 `check`，以实际认领票为准】、`role: dev`、`status: done`，回执投递规则同时遵守模板 §十一④）放入 `虚拟团队/流转/_queue/outbox/SL-DEV-068.<attempt>/`，运行 `.venv/bin/python scripts/queue_ticket.py seal --tid SL-DEV-068 --stage <票面 stage>` 封章。**严禁手写 `DONE_` 文件在 seal 前放 `sessions/` 触发 monitor 抢跑**；只跑 seal。若 seal 因纯形式项被机械退回，按 05 §十二 由受理人补齐、或由认领者修正格式后按规则重封（实质证据不重跑洗数）。
4. 交付件首行与证据矩阵须通过 `sign` 结案前 `preclose` 检查；代码改动是否 `git add -N` 仅用于生成 patch，正式 `git commit` 由守门人在结案通过后统一执行（§七）。

## §七 零越权边界

- 代码/配置交付文件**严格只有 §十④ 的 3 个路径**；不得修改 `scripts/dsde155/*`、`config/dsde155/dsde155_update.yaml`、`scripts/sync_minute_store.py`、`scripts/db_snapshot.py`、`scripts/backup_scope_check.py`、`scripts/parse_minute_store.py`、`scripts/run_daily_chain.py`（若核实必须改其中任何文件才能实现，立即停手报守门人裁定扩边界，不擅自扩）。
- 除 `data/store_str_minute_history.db` 的 `min_bar` 目标区间与 `sync_state` 外，**不写任何库**（尤其不写 `store_sys_realtime.db`、`fusiontrader.db`，不改 registry）。实时库只读、不删一行数据。
- 不得改台账、索引、流水、他单派单/交付/复核文件；不得代签、不得伪造复核报告（R11 由粗评 PASS 后守门人另派 `SL-QA-*`）；不得 `git add .` / `git add -A`、不得 `git commit` / `git push`；不得改 `/etc/systemd/` 或重启系统 timer；阶段 1 不放行、gate 不放行。

## §八 后续流程

开发认领执行 → 自测与分段（见 §十五）→ seal 交付 → 守门人受理 + 粗评（亲跑 G-4 指纹核对、`backup_scope_check.py --write-op`、抽 3 票只读复核与 82G 红线审查；形式缺项按 05 §十二 就地补正登记）→ 粗评 PASS 后另取 `SL-QA-*` 派 R11 独立复核（写库单必派 R11）→ 复核 PASS → 守门人结案评审（`sign close` 前清理本单 worktree、确认交付件/复核报告/源码全部按 §十④ 入库）→ 结案后按 §十五 之外日常观察首个 21:00 `daily-chain` 自然触发结果（如需观察跨日结果，在结案件中登记观察责任人与时点，不影响工程验收结案）。

## §九 依据与业界对照

- 用户 2026-12-30 指令原文：「请立单：分钟线历史库补归档与每日归档接线。背景：按 DS-AR-030 口径收盘后当日分钟线应归档进 store_str_minute_history.db，但归档未接定时，历史库停在 2026-11-09，11-10 至今只在实时库。要求：1）补归档 2026-11-10 至最新交易日，补前查两库重叠区间防重复，INSERT OR REPLACE 幂等；2）每日归档接进现有定时链（dsde155 或 daily-chain 之后），失败告警；3）验收：历史库 sync_state 最新日期与实时库 min_bar 最新交易日一致，抽 3 只票对拍行数，实时库不删数据。红线：82G 历史库只追加不重建，写前按备份策略做表级快照。五步照常。」
- `虚拟团队/流转/口径定稿-DS-AR-030-系统线实时库定位口径-架构.md`（§二/§三/§四：实时库只存当日短窗口、历史归历史库、两库标记不混淆）。
- 业界惯例（先检索/共识对齐）：实时短窗口库（hot）与历史验证库（warm/cold）分层架构下，收盘后 ETL 按**交易日水位（watermark = `sync_state.last_synced_date`）增量追平 + 主键幂等 upsert + 单日完整度门禁 + 写前快照**，优于按自然日盲跑；对超 10 亿行大表，备份采用「元数据小表整表快照 + 事实大表受影响分区切片快照 + 精确回滚脚本」，符合备份范围最小化与 RPO 可恢复原则（不牺牲可用性去整表复制 82G）。

## §十 Git 结案提交锁定（派单时预填，结案人不再改）

### ① 归属线（结案提交走哪条线）
| 项 | 内容 |
|---|---|
| 线别 | ☐ 协调线（结案人=PM）　☑ 策略线（结案人=守门人）　☐ 跨线待用户裁 |
| 判定依据 | 用户直接向策略线守门人下达立单指令并指定「五步照常」，单号 `SL-DEV-068` 属策略线 5xxx 段，守门人派单、粗评、派 R11 并结案；因触及系统线共享配置 `config/daily_chain.yaml` 与 `dsde155` 数据面，立单时以双通道跨会话消息同步 PM 知悉协调 |
| 若跨线待裁 | 不适用（线别已锁定策略线） |

### ② 预取编号（结案 commit 用的编号）
| 项 | 内容 |
|---|---|
| 本线当前最大号 | SL-475（`grep '^## 回合 SL-'` 实测最大号；立单派发回合占 SL-476） |
| 预取结案编号 | `SL-477`（结案评审回合号；若结案前台账已出现 SL-477 或更高号，按「只增不复用」重取当前最大+1 并在结案件注明漂移） |
| 锁定时点 | 2026-12-31（SL-476 立单派发时锁定） |

### ③ 结案判据（验收通过的硬条件，可勾选 pass 清单）
- [ ] 判据 1：A1–A5 全过——补归档完成、重叠预查有据、两次幂等零净增、`sync_state` 1m/5m `last_synced_date` 与历史库 `min_bar` 最大日及实时库 `min_bar` 最新交易日一致（或按 A3 非故障证据经守门人裁定）、抽 3 票逐日行数/数值对拍吻合、标签口径无第三套（对应 §三 A1–A5）。
- [ ] 判据 2：A6–A8 全过——实时库零删改（`mode=ro`+`query_only=ON`，禁 `immutable=1` 读活库）、daily-chain `S3b_minute_archive` 隔离实跑 ok 且故障注入产生 `critical` 告警且 `S4/S5` 不被阻塞、两份表级/切片表级快照 `backup_scope_check.py --write-op` 均 PASS（对应 §三 A6–A8）。
- [ ] 判据 3：R1–R6 反例全部有真实命令输出与预期 rc 证据，`interpreter_version_check.py` PASS，82G 红线零触碰。
- [ ] 独立复核/对拍：`SL-QA-*` R11 独立复核报告 **PASS**（写库单必派 R11）　状态：☐ 通过 / ☐ 不适用
- **结案判定**：☐ 全部通过 → 结案放行提交　☐ 未通过 → 不结案，退回/返工

### ④ 交付物文件边界（结案 commit 时**只 add 这些**，禁 `add .` / `add -A`）
> 除下表 3 个代码/配置文件外，结案 commit 另由守门人按惯例一并提交流转治理文件（台账/索引/流水/本单派单、粗评、交付、复核报告、patch 等文档件）；代码与配置**仅限下表 3 个文件**。

| # | 文件/路径 | 性质（新增/修改/删除） | 归属确认 |
|---|---|---|---|
| 1 | `scripts/archive_minute_history.py` | 新增 | ☑ 属本单 |
| 2 | `config/daily_chain.yaml` | 修改（仅新增 `S3b_minute_archive` step 及必要的 `S4_health_report.depends_on` 追加，不动既有 step 逻辑） | ☑ 属本单 |
| 3 | `tests/test_sldev068_minute_archive.py` | 新增 | ☑ 属本单 |

> **边界声明**：结案代码提交仅覆盖上表 3 文件；`data/sldev068/`、快照与证据目录不入 git；工作区其他未结案改动一律不纳入 commit。

## §十五 长单分段封章与续跑计划（预计执行墙钟 > 1 小时适用）

补归档跨约 36 个交易日、涉及全市场 1m+5m（数千万至上亿行级解析与写盘），预期超过单会话舒适时长，按模板 §十五 执行 **3 段**（分段是续跑保护，非鼓励拖延；每段产出落 `data/sldev068/` 持久目录，重进会话先读交付件 `§进度` 与 resume 指针）：

1. **段 1/3：脚本实现 + 单测 + 阶段 0 只读预查/全量核查 + 快照实现**
   - 产出：`scripts/archive_minute_history.py` 主体、`tests/test_sldev068_minute_archive.py` 全绿、`data/sldev068/precheck_overlap.json`（重叠预查 + 实时库全量核查结论 + 源选择 + 磁盘预估）。
   - 封章点：段自测通过后落 `DONE_SL-DEV-068.p1.md`（`segment: 1/3`, `status: partial`）并 `queue_ticket.py seal --tid SL-DEV-068 --stage <票面 stage>`（若 seal 工具对 partial 分段有固定参数约定，按工具现行支持方式执行；若工具不支持部分封章而只支持终封，则保留段证据文件与 resume 指针于 `data/sldev068/resume_state.json` 续跑，**严禁为了分段而提前交终态 DONE 票**——此以不触发 monitor 误收为最高优先）。
2. **段 2/3：执行 2026-11-10 至最新交易日补归档 + A1–A6/A8 实测取证**
   - 产出：写前 `sync_state` 快照与 `min_bar` 切片快照（`backup_scope_check` PASS）→ 分批幂等补归档 → A2 二次幂等复跑 → A3/A4/A5/A6 只读对拍与标签核查 JSON（`data/sldev068/postcheck.json`）。若段 2 中途被杀，重进后根据 `sync_state` 与逐日已完成清单从未完成交易日继续（天然断点续跑），不重做已完成日或重跑也靠 `INSERT OR REPLACE` 幂等收敛。
3. **段 3/3：daily-chain 接线 + R1–R6 反例全套取证 + 交付件/patch/outbox 终封**
   - 产出：`config/daily_chain.yaml` 更新、隔离 `--only-steps` 正常与故障注入实跑、反例 R1–R6 证据落 `_evidence/SL-DEV-068/`、完整交付件（首行/三必答/覆盖声明/`## Evidence Matrix` 含 `解释器` 行）+ 非空 `SL-DEV-068.patch` + `outbox/SL-DEV-068.<attempt>/` 终封 `seal`。

---

*策略线守门人 派单 · 2026-12-31 · SL-DEV-068（#5097，台账 SL-476）*
