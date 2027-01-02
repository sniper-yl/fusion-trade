# 方案：DS-DEV-755 · 备份方案优化防爆盘（设计单·先方案后实施）

> **单号** DS-DEV-755（索引 #807）｜**派单回合** PM-1849｜**性质** 只读设计，零执行、零实现
> **依据**：`虚拟团队/流转/派单-DS-DEV-755-备份方案优化防爆盘-设计-开发.md`、`虚拟团队/流转/盘点报告-DS-DEV-752-未分类旧备份判定-开发.md`（MD5 `71914e368508d45503504ff816b655b8`）、`scripts/backup_guard.py`、`scripts/disk_watch.py`、`scripts/weekly_backup_cleanup.py`、crontab 现状

## 〇、结论与总原则

结论：以「分档保留 + 80% 停非必要备份 + 每日爆盘日期预测 + 超期清最旧」四机制替换现有粗粒度兜底，**收敛为唯一删除入口 `backup_guard`**，保护名单前置且 52.4G 未分类旧备份仅列候选需用户确认。**本单只出方案，不改任何脚本、不删任何文件、不跑 `--apply`、不改 crontab。**

五条设计原则：
1. **唯一删除入口**：所有自动清理必须经 `backup_guard` 的分档计划与二次判定；`disk_watch`、`weekly_backup_cleanup`、每日 06:17 cron 只提交「清理请求」，不再各自实现删除。
2. **保护名单优先于容量压力**：红线三库、未结案单副本、在办流转件引用副本、里程碑快照、未分类项（用户确认前）在任何压力下都不进候选。
3. **默认 dry-run，执行需显式开关 + 留痕**：`--apply` 必须带二次判定与 `--round` 回合号。
4. **可用率优先的统一口径**：所有阈值折算到 `avail / total`，与 `backup_guard.free_gb` 同源；不再混用 `df` 的取整 `Use%`。
5. **不引入第三套清理口径**：沿用 `weekly_backup_cleanup` 管「无时间戳任务单备份」，分档选择器只管「带时间戳定时备份」，两者路径不相交。

## 一、现状容量基线（A1，只读实测；证据 E1–E7）

### 1.1 磁盘与备份尺寸

| 项 | 实测值 | 折算 | 证据 |
|---|---|---|---|
| 文件系统总量 | 843,832,025,088 B | 785.88 GiB | E1 |
| 已用 | 529,923,620,864 B | 493.53 GiB（df 显示 67%） | E1 |
| 可用 | 270,968,905,728 B → 270,756,429,824 B（盘面波动） | 252.36–252.1 GiB | E1 / E4 |
| 精确 `1 − avail/total` | 32.11% 可用 → 67.89% 已用 | 距 80% 停机线约 95 GiB | E1 |
| `data/backup_dsde264` | 28,135,940,278 B | 26.21 GiB（3 整库副本 + 2 元数据） | E2 / E5 |
| `data/backup_milestone` | 9,378,953,781 B | 8.73 GiB（PM-1833 里程碑快照） | E2 / E5 |
| 其它 `data/backup_*` | 10 个 0/32,768 B 的 `-wal`/`-shm` 同伴文件 | 约 0.3 MiB（孤儿同伴） | E2 |
| 红线三库 | `fusiontrader.db` 9,378,918,400 B；`store_str_minute_history.db` 104,071,122,944 B；`store_sys_realtime.db` 30,511,656,960 B | 合计约 137.4 GiB | E2 |

### 1.2 现有脚本与 crontab

| 入口 | 现状口径 | 问题 |
|---|---|---|
| `scripts/backup_guard.py` | `plan_cleanup` 每类只留最新 `keep_per_category=1` 份，超 `keep_days=7` 也进候选；`_TS_TAIL = _\d{8}(_\d{6})?(_\d{2})?$` 识别定时备份；`REDLINE_NAMES` 三库精确拒删；`_validate_victim` 删前复核路径/命名/红线/符号链接；默认 dry-run | 无日/周/月分档；历史价值档全被「只留最新 1 份」抹平；`cap_gb` 淘汰为总量硬截而非档龄 |
| `scripts/disk_watch.py` | 每 5 分钟；可用 <150G WARN、<100G CRIT；恒写 `data/disk_watch_alert.json`；WARN/CRIT 写 `data/guard_alerts.log`；`--apply` 且 CRIT 时直接调 `apply_cleanup` 清到 100G | 无 80% 停机线；无爆盘预测；与每日 06:17 cleanup 双入口可能重复删 |
| `scripts/weekly_backup_cleanup.py` | 无时间戳任务单备份：未结案全留、结案保留 7 天回滚窗口；删除须 `--apply --confirm <TOKEN> --confirm-token <TOKEN> --round <回合号>`；`--list` 附带打印定时备份 dry-run 摘要 | 规则合理，保留；仅需在摘要中改为指向新分档计划 |
| crontab `17 6 * * * backup_guard.py cleanup --cap-gb 100 --apply` | 每日 06:17 真删候选，无 `--round` 留痕、无删除前二次空间判定 | 与 disk_watch 双删风险；清理无台账留痕 |
| crontab `*/5 * * * * disk_watch.py` | 默认 dry-run，写状态文件 | 保留，增预测与停机判定 |
| crontab `30 10 * * 1 weekly_backup_cleanup.py --list`、 `0 9 * * 1 slde147_cron_run.py` | 周清单 / 周快照 | 周快照属「非必要整库备份」，纳入 80% 停机清单 |

> `backup_guard.py cleanup` dry-run 实测：保留 19 项 / 候选 0 项 / 未分类跳过 4 项，末行 `dry-run：未删除任何文件`（E3）；`disk_watch.py` 隔离状态文件到 `/tmp` 后 dry-run 实测 `可用 252.36G → OK`（E4），生产 `data/` 零写入（E7）。

## 二、A2 日/周/月分档保留方案

### 2.1 时间戳解析与归档规则

- **沿用现有识别面**：`scan_timed_backups` 递归扫描 `data/` 下 `backup_` / `replica_` / `freshness_` 前缀且主名符合 `_TS_TAIL`（`_YYYYMMDD`、`_YYYYMMDD_HHMMSS`、`_YYYYMMDD_HHMMSS_XX`）的 `.db` 文件与目录；同伴文件 `-wal` / `-shm` / `.manifest.json` 随主文件同组同进同退，孤儿同伴单独成组优先清。红线三库与符号链接永不进清单。
- **从主名提取归档时间戳 `ts`（优先精确，回退 mtime）**：
  1. 正则捕获 `_(\d{4})(\d{2})(\d{2})(?:_(\d{2})(\d{2})(\d{2}))?$`，组成 `date = YYYY-MM-DD`、`datetime`；无时分秒时取当日 `00:00:00`；
  2. 若文件名时间非法（如 2 月 30 日）或无法解析，回退 `mtime` 并标 `ts_source="mtime"`，记 WARN，不静默丢弃；
  3. **分档归属**：
     - **日档（daily）**：按 `date` 归日；同一 `category`（同目录 + 去时间戳族名）同日多份仅保留最新 1 份，其余为同日冗余候选；
     - **周档（weekly）**：按 ISO 周 `date.isocalendar()[:2]`（`(iso_year, iso_week)`）归并，**周一为周起点、跨年周归属 ISO 周所属年**；每周取该周内最新 1 份作为该周代表；
     - **月档（monthly）**：按 `YYYY-MM` 归并，每月取该月最新 1 份作为该月代表。
  - **档位角色**：同一条目可同时是日档/周档/月档代表；归档决策按「月代表 → 周代表 → 日代表 → 其余」优先级保底，即**先保月档代表、再保周档代表、再保日档代表**，其余为候选。这保证旧月份至少留 1 份月代表、旧周至少留 1 份周代表，不再被「每类最新 1 份」全删。
- **未分类跳过**：无时间戳的 `backup_dsde264`、`backup_milestone`、`backup_before.db` 仍由 `skipped` 列出，交 `weekly_backup_cleanup` 既有规则与用户确认流程，分档选择器**绝不触碰**。

### 2.2 各档保留数量/窗口与理由

| 档 | 保留数量 | 窗口 | 单份上限（实测整库 8.73 GiB） | 理由 |
|---|---|---|---|---|
| 日档 daily | 7 份（最近 7 个自然日，按 `category` 组算） | 7 天 | ≤61.1 GiB | 对齐现有 `keep_days=7` 与 `weekly_backup_cleanup` 结案 7 天回滚窗口；覆盖 2–5 交易日短线回测/排障的回滚需求 |
| 周档 weekly | 4 份（最近 4 个 ISO 周代表，且超出日档窗口才需独立保留） | 28 天 | ≤34.9 GiB | 覆盖月度复盘与跨周问题定位；4 周足以支撑一次完整月度核对 |
| 月档 monthly | 3 份（最近 3 个自然月代表） | 约 90 天 | ≤26.2 GiB | 保留季度级历史锚点，避免长期趋势数据彻底断档 |
| 合计上限 | 14 份 | — | ≤122.2 GiB | 当前可用 252.36 GiB；留出约 130 GiB 给业务库增长与临时快照，且距 80% 停机线（可用 157.18 GiB）仍有余量 |

- 各档为**上限而非强制占满**：无对应周/月备份时不补造；同 `category` 同日多份仍按「最新 1 份」去重。
- 超窗口条目（日档 >7 天、周档 >4 周、月档 >3 月）自动进入按最旧优先的候选队列；若同时是更高价值档代表则按 2.1 优先级保留。
- 保留 `cap_gb` 作为**应急总封顶**（默认 150 GiB），仅在分档配额全部满足后仍超封顶时按「月→周→日、同档最旧优先」追加候选，不作为日常主判据。

### 2.3 与现有两脚本的衔接/替代关系（不双套并行冲突）

| 现有机制 | 处置 | 说明 |
|---|---|---|
| `backup_guard.plan_cleanup(keep_days, keep_per_category, cap_gb)` | **升级替代** | 保留函数名与返回结构（`keep`/`candidates`/`skipped`/`candidate_bytes`/`candidate_gb`），内部从「每类最新 1 份」改为「分档代表 + 窗口 + 最旧优先」；新增 `daily_keep=7, weekly_keep=4, monthly_keep=3` 参数，`keep_per_category` 退化为同日同族去重上限（默认 1），`cap_gb` 仅作应急封顶 |
| `backup_guard.apply_cleanup` | **保留并加固** | 作为唯一真删执行器，新增二次判定钩子（见 §4.3）与 `--round` 留痕；禁止绕过 `plan_cleanup` 直接删 |
| `weekly_backup_cleanup.py` | **保留、职责收窄** | 只管无时间戳任务单备份（未结案全留、结案 7 天窗口、在办引用跳过）；其 `--list` 中打印的定时备份摘要改为调用新 `plan_cleanup`，不再自己算候选；`--apply` 前须先确认分档计划无未决候选 |
| `disk_watch.py --apply` | **取消自删分支** | 不再直接调 `apply_cleanup`，改为请求 `cleanup_once(reason="disk_watch", ...)` 同一入口；避免与每日 06:17 cron 双删 |

### 2.4 保护名单（任何情况下不进候选）

1. **红线三库**（`REDLINE_NAMES` 精确文件名匹配）：`store_str_minute_history.db`、`fusiontrader.db`、`store_sys_realtime.db`，及其同伴文件；任何目录、任何压力下不删。
2. **未结案单副本**：来源单在 `00-任务闭环索引.md` 状态列非「结案/暂缓」的备份（复用 `weekly_backup_cleanup.load_task_status` / `cited_by_open_task` 的判据）；在办任务流转件引用（`交付-`/`裁定-`/`复核报告-` 等）的备份同样跳过。
3. **里程碑快照**：`data/backup_milestone`（PM-1833），用户确认前全留。
4. **未分类旧备份**：DS-DEV-752 盘点 4 项（约 52.4 GiB），用户确认前**设计上不得自动删**。
5. **符号链接 / 越界路径**：`_validate_victim` 既有复核保留并前置到计划阶段（dry-run 即标出保护原因）。
6. **删除安全线**：任何删除不得使预计可用低于 `total × 25%`（当前约 196.47 GiB）。

### 2.5 目标文件/函数/参数清单（最小改动面）

| 文件 | 目标函数/参数 | 改动摘要 |
|---|---|---|
| `scripts/backup_guard.py` | 新增 `parse_backup_ts(name)`、`archive_bucket(ts)`、`classify_tiers(entries, daily_keep, weekly_keep, monthly_keep, now)` | 纯函数：解析时间戳、归 ISO 周/月、选档位代表 |
| `scripts/backup_guard.py` | `plan_cleanup` 增参 `daily_keep=7, weekly_keep=4, monthly_keep=3, protected=frozenset()` | 按档位代表与窗口生成 `keep`/`candidates`；结果增 `tier` 字段与 `protected` 列表 |
| `scripts/backup_guard.py` | `apply_cleanup` 增 `min_free_gb`、`round_id`、`protected`；新增 `cleanup_once(reason, apply, ...)` | 唯一删除入口 + 二次判定 + 统一留痕 |
| `scripts/backup_guard.py` | `_print_plan` / `main("cleanup")` | 增 `--daily-keep/--weekly-keep/--monthly-keep/--round/--reason`；默认 dry-run，`--apply` 才执行 |
| `scripts/disk_watch.py` | `run` / `main` | 移除直删分支，改调 `cleanup_once`；增 80% 停机判定与预测字段 |
| `scripts/weekly_backup_cleanup.py` | `main --list` 摘要段 | 摘要改调新 `plan_cleanup`，文案更新 |
| `orchestrator/v1/tests/` | 新增 `test_dev755_backup_tiers.py` 等 | 档位归属、ISO 跨年周、保护名单、二次判定单测（全沙箱） |
| crontab（**后续实施单经 PM 批准**） | 每日 `17 6` cleanup 行 | 追加 `--round <自动回合号>` 与安全线参数；不改触发时刻 |

**回滚方式**：三脚本均为独立文件、无数据库 schema 变更；每实施单提交前保留 `git show HEAD:scripts/<file>` 作回滚基线，回滚即用 `git revert <单号提交>` 或恢复上一版脚本 + 恢复原 crontab 单行；分档参数可通过 CLI 显式回退到 `daily_keep=999, weekly_keep=0, monthly_keep=0` 等效旧口径（只留最新 1 份 + 7 天窗口），无需回滚代码即可止血。

### 2.6 dry-run 默认与 `--apply` 语义

- 默认（无 `--apply`）：只扫描、分类、打印分档清单与候选，返回 plan JSON；**不删、不写 `data/`、不写日志**。
- `--apply`：必须同时满足 ①`--round <台账回合号>`（与 weekly 口径一致）；②二次判定全过（§4.3）；③候选非空；任一不满足则拒绝执行并打印原因（rc≠0）。
- 执行后向 `data/guard_alerts.log`（经 `_net_guard.alert`）写一条 WARN 留痕，格式含 `round` / `reason` / `tier` / 删除项路径 / 释放字节。

## 三、A3 告警停机 + 爆盘预测 + 超期清最旧

### 3.1 超 80% 告警并停非必要备份

- **百分比口径取舍**：采用 `used_pct = (1 − avail / total) × 100%`（等价于 `avail ≤ total × (1 − p)`），而非 `df` 的 `Use%`。理由：①`df` 的 Use% 基于 `used/(used+avail)` 且显示取整（实测 67% 对应精确 67.89%），对 80% 边界会有约 0.5–1.5% 取整误差；②`backup_guard.free_gb` / `disk_watch` 已用绝对可用 GiB 判据，统一用 `1 − avail/total` 可与现有 150G/100G 线无缝折算、单调可比。
- **阈值与迟滞**（以当前 total 785.88 GiB 折算）：

| 等级 | 触发（可用 GiB / 已用占比） | 动作 | 解除 |
|---|---|---|---|
| OK | avail > 157.18（<80%） | 正常 | — |
| PAUSE_80（启停迟滞） | avail ≤ 157.18（≥80%） | 停非必要备份 + 告警 | 需 avail ≥ 196.47（≤75% 已用）且连续 2 轮（10 分钟） |
| WARN_85 | avail ≤ 117.88（≥85%） | 维持停机 + 提升告警等级 + 提示人工介入 | 同上 |
| CRIT_90 | avail ≤ 78.59（≥90%）**或** avail < 100G（兼容旧 CRIT 线） | 维持停机 + 触发超期清最旧（§3.3） | 同上 |

- 兼容旧参数：`--warn-gb` 默认由固定 150G 改为 `min(150, total × 0.20)`（当前 150G 更严，沿用 150G 即约 80.9% 已用；若用户要求严格 80% 则取 157G），`--crit-gb` 保持 100G；`--pause-pct` 默认 80、`--resume-pct` 默认 75，可覆盖。告警通道仍复用 `data/guard_alerts.log` + `NOTIFY_CMD`（`_net_guard.alert`），等级变化或距上次 ≥3600s 才重报，防 5 分钟刷屏。
- **停机清单（具体 cron/任务入口）**：
  - **停**：`17 6 * * * backup_guard.py cleanup --cap-gb 100 --apply`（改为只在 OK 且非 PAUSE 时执行）、`backup_guard.py backup` 的整库模式（未给 `--tables` 的 `full-db` 分支）、`0 9 * * 1 slde147_cron_run.py` 周快照整库复制、任何新派整库副本类任务的写前门禁（由 `check_space` 统一拒批）、`weekly_backup_cleanup.py --apply`（人工触发也须先过停机门禁）。
  - **绝不停**：`*/5 advance_cron.sh`（三读/自流转推进）、`* * * * * queue_monitor.py`（待办盘与租约）、常驻会话心跳（`orchestrator/v1/state/codebuddy_oneshot/*.heartbeat`）、`* * * * * live_status.py`（实时状态板）、`*/5 disk_watch.py` 监控与告警出口、`guard_alerts.log` / `_net_guard`、`40 8 * * * legacy_auto_issue_cron.sh`（轻量建单）、红线库保护与 `backup_guard` 只读判定逻辑。
- **告警落盘**：复用 `data/disk_watch_alert.json`，增字段 `usage_pct`、`pause_level`、`paused`、`paused_since`、`paused_tasks[]`、`resume_condition`、`prediction`（见 §3.2）；`data/guard_alerts.log` 记等级变化行；`NOTIFY_CMD` 若配置则推送。
- **恢复条件**：①可用 ≥ `total × 25%`（当前约 196.47 GiB）；②连续 2 轮（10 分钟）满足；③无 CRIT 级告警未处理 → 自动解除 `paused`，写 INFO 恢复行并更新 `disk_watch_alert.json`；人工紧急恢复须 PM 明确指令并带 `--round` 留痕。

### 3.2 每日爆盘日期预测

- **输入指标与取数**：
  1. `df -B1` 的 `total` / `avail`（B → GiB），每 5 分钟轮次已有 `logs/disk_watch.log` 与 `data/disk_watch_alert.json`（含 `ts`、`free_gb`），无需新增采集进程；
  2. 每日净增（毛增长）：取最近 7 个自然日同一采样时刻（例如每日 06:00）的 `avail`，将期间 `removed`/`freed_gb` 清理释放量加回，得到不受清理动作污染的毛增长；备份增量由 `plan_cleanup` 的 `entries` 按 `mtime` 归日累加 `size`，与 `avail` 差值交叉校验（差值 = 备份增量 + 业务库增长 − 清理释放）。
- **公式（线性外推，可解释、无模型依赖）**：
  - `net_gb[d] = (avail[d-1] − avail[d]) + freed_gb[d]`（日毛增长，d=最近 7 日）
  - `daily_net_gb = mean(net_gb[d])`（亦记 7 日首尾差法 `((avail[T−7] − avail[T]) + Σfreed_gb) / 7` 作对照）
  - `days_to_full = avail_now / daily_net_gb`（`daily_net_gb ≤ 0` 时不报日期，标 `no_growth`）
  - `eta_date = today + floor(days_to_full)`（自然日，UTC+8）
  - **置信说明**：记 `sample_days`、`stddev/net_gb`（变异系数 CV）；`sample_days < 3` 或 `CV > 0.5` 或 `daily_net_gb ≤ 0` → `confidence="low"`，仅报趋势不报确定日期；否则 `confidence="medium"`（7 日线性样本，长假期/批量回补会失真，须人工复核）。
- **输出位置**：`data/disk_watch_alert.json` 增 `prediction` 对象（`as_of`、`daily_net_gb`、`backup_increment_gb`、`days_to_full`、`eta_date`、`confidence`、`sample_days`、`cv`、`cleaned_days_excluded`），每日 06:20 由 `disk_watch` 5 分钟循环中的「当日首次跨过 06:20」触发一次计算（不新增 cron 条目），并追加一行到 `logs/disk_watch.log`。
- **预警触发条件**：`days_to_full ≤ 14` → INFO 提示；`≤ 7` → WARN「预计 ≤7 天爆盘」并提前进入分档超期清理评估；`≤ 3` → CRIT 并联动 §3.1 停机门禁复核。

### 3.3 超期自动清最旧

- **清哪些**：`plan_cleanup` 产出的 `candidates`（超出日/周/月档配额或超窗口的定时备份，含孤儿同伴文件）。保护名单内一项都不进候选。
- **按档顺序**：先清**最低价值档**——月档超期 → 周档超期 → 日档超期 → 同日同族冗余；同档内按 `mtime` 从最旧到最新，与现有 `cand.sort(key=mtime)` 一致。紧急空间回收（`max_free_target_gb`）也必须遵循此顺序，不得「先删最新」。
- **默认 dry-run，`--apply` 前置二次判定**（五项全过才允许删，任一失败即拒删并告警）：
  1. **红线复核**：逐文件重跑 `_validate_victim`（`REDLINE_NAMES` 精确匹配 + 同伴名 + 非符号链接 + 在 `root` 内 + 命名合规）；
  2. **路径复核**：`p.resolve().relative_to(root.resolve())` 且不在 `protected` 集合、不被在办任务流转件引用；
  3. **剩余空间复核**：模拟删除后 `avail_now + Σcandidate_size ≥ total × 25%`；且单次释放总量 ≤ `max(缺口, 0) × 1.5`（防过度清理）；
  4. **保护名单复核**：重新读取索引/在办单状态，防止规划到执行之间状态变化（例如某单从「结案」回到「执行中」）；
  5. **门禁复核**：当前非 PAUSE/WARN 停机态（CRIT 应急清理由 `disk_watch` 走同一入口并带 `reason="disk_watch_crit"` 单独标记）。
- **删除留痕**：每次 `--apply` 生成一条统一格式日志（写 `data/guard_alerts.log` 与 `logs/backup_guard_cleanup.log`）：`[backup_guard] round=<回合号> reason=<dry_run|cron|disk_watch_crit> tier=<档位> removed=<N> freed_gb=<X> avail_after=<Y> items=[...]`；同时保留 plan JSON 快照到 `logs/backup_guard_plan_<YYYYMMDD>.json`，供 PM 核对与回滚取证。
- **与 `disk_watch --apply` 的关系（合并，不分工双删）**：`disk_watch` 在 CRIT 时**不再**调用 `bg.apply_cleanup`，而是调用 `bg.cleanup_once(reason="disk_watch_crit", max_free_target_gb=crit_gb)`；每日 06:17 cron 同样调用 `cleanup_once(reason="daily", --round <回合号>)`。删除状态机唯一，避免「06:17 删一轮、06:18 disk_watch 又删一轮」。

### 3.4 52.4G 未分类旧备份候选处置清单（**需用户确认，设计上不得自动删**）

判据源：`虚拟团队/流转/盘点报告-DS-DEV-752-未分类旧备份判定-开发.md`（MD5 `71914e368508d45503504ff816b655b8`；E5 实测一致）。四项目前均在 `backup_guard` 的「未分类跳过 4 项」中，分档方案把它们全部放进 `protected` 集合。

| # | 路径 | 字节 / 折算 | 来源单号 / 状态 | 建议（仅候选，须用户确认） |
|---|---|---|---|---|
| 1 | `data/backup_dsde264` | 28,135,940,278 B / 26.21 GiB | DS-DE-264（#548，结案） | 3 副本 mtime 12-30/31，7 天窗口到期约 2027-01-06/07；到期后用户确认再删；其中 12-31 副本与里程碑快照逐字节相同（MD5 `cf04045bb9b029969adee61affca4a11`），可二选一保留 |
| 2 | `data/backup_milestone` | 9,378,953,781 B / 8.73 GiB | 非任务单（PM-1833 里程碑快照） | 处置权在 PM；若认定需独立命名留存则全留，否则与 #1 同值副本去重（需用户明确确认） |
| 3 | `data/dsde242/main_b5213_20261231_213033/backup_before.db` | 9,378,932,026 B / 8.73 GiB | DS-DE-242（#502，结案） | 2027-01-07 到期；与 #1 12-31 副本 tail32 不同，非重复，独立计数；到期后用户确认再删 |
| 4 | `data/dsde242/main_b5214_20261230_223121/backup_before.db` | 9,378,030,977 B / 8.73 GiB | DS-DE-242（#502，结案） | 2027-01-06 到期；size/head32/tail32 均不同，非重复；到期后用户确认再删 |

**用户确认后的执行单拆分建议**：不并入本设计或任何自动清理单，另派「DS-DEV-75X 未分类旧备份用户确认后处置」单，输入为用户书面确认的保留/删除清单（逐路径），执行前做 MD5 复核 + `--round` 留痕，执行后回报净释放量。

## 四、实施拆分建议（R3，按单功能串行，每单 ≤6 阻塞判据）

| 建议单号 | 单名 | 改动文件 | 验收要点（≤6） |
|---|---|---|---|
| 实施单 1 | 定时备份日/周/月分档选择器 | `scripts/backup_guard.py`（`plan_cleanup` 等）+ 新测试 | A1 时间戳/ISO 跨年周归属；A2 日 7/周 4/月 3 数值与代表优先级；A3 保护名单（红线三库/未结案/在办引用/未分类）dry-run 零候选；A4 默认 dry-run 零删；A5 既有 dry-run 输出兼容；A6 沙箱单测全绿 |
| 实施单 2 | 80% 停机与告警联动 | `scripts/backup_guard.py`（`check_space`）、`scripts/disk_watch.py` | A1 百分比口径与迟滞；A2 停机清单（具体 cron 入口）与绝不停清单；A3 恢复条件连续 2 轮；A4 `disk_watch_alert.json` 增字段；A5 `NOTIFY_CMD` 通道复用；A6 沙箱模拟 80%/85%/90%/恢复四态 |
| 实施单 3 | 每日爆盘日期预测 | `scripts/disk_watch.py` + 新测试 | A1 7 日净增/备份增量取数；A2 公式与低置信兜底；A3 `prediction` 字段与每日一次触发；A4 ≤7 天告警；A5 清理释放加回防负斜率；A6 沙箱样例全绿 |
| 实施单 4 | 超期清最旧统一入口与二次判定 | `scripts/backup_guard.py`（`cleanup_once`/`apply_cleanup`）、`scripts/disk_watch.py`、`scripts/weekly_backup_cleanup.py`（摘要）、crontab 06:17 行（PM 批准） | A1 月→周→日最旧顺序；A2 五项二次判定；A3 `--round` 留痕与 plan 快照；A4 取消 disk_watch 直删分支；A5 dry-run 默认；A6 沙箱模拟拒绝删除用例 |
| 实施单 5（**条件触发**） | 未分类 52.4G 旧备份确认后处置 | 仅按用户书面清单执行，不改脚本 | A1 用户确认清单逐路径；A2 MD5 复核；A3 `--round` 留痕；A4 净释放量回报；A5 保护名单未确认项零触碰 |

前置关系：单 1 → 单 4（4 依赖 1 的分档计划）；单 2 与单 3 可并行但均须在单 4 前完成；单 5 仅在用户确认后另派，**不随前四单自动执行**。

## 五、风险与回滚

| 风险 | 缓解 | 回滚 |
|---|---|---|
| 分档代表误保低价值副本、超期未清 | 档位优先级「月→周→日」+ 7/4/3 上限 + 150G 应急封顶；dry-run 清单先经 PM 核对 | 参数回退等效旧口径；代码 `git revert` |
| 双入口重复删 | 唯一删除入口 `cleanup_once`，`disk_watch` 与 06:17 cron 收敛 | 恢复旧 crontab 单行与旧 `disk_watch` 分支 |
| 删除恰好撞上在办单状态变化 | `--apply` 前重读索引/在办引用 + 保护名单复核 | 留痕 plan 快照 + 备份清单可审计；已删不可恢复，故默认 dry-run + 25% 安全线 |
| 80% 停机误伤自流转心跳 | 绝不停清单明确排除 advance / queue_monitor / heartbeat / live_status / disk_watch | `--pause-pct` 参数可临时抬高解除停机 |
| 预测受批量回补/清理跳变失真 | 清理释放加回、CV > 0.5 标 low、不报确定日期 | 仅告警字段，不驱动自动删除 |

## 六、三必答

- **数据口径声明**：容量基线全部来自只读命令 `df -B1 /home/super/workbuddy/fusion-trade`、`du -sb data/backup_*`、`stat` 与 crontab 只读查看；未分类 4 项以 `虚拟团队/流转/盘点报告-DS-DEV-752-未分类旧备份判定-开发.md`（MD5 `71914e368508d45503504ff816b655b8`）为唯一判据源；`disk_watch.py` 取证用 `--alert-file /tmp/dev755_disk_watch_state.json --log-file /tmp/dev755_disk_watch_alert.log` 隔离，生产 `data/` 零写入。
- **指标来源声明**：785.88 GiB / 252.36 GiB / 67.89% / 80% 对应 157.18 GiB 等数字由 E1 `df -B1` 实测字节换算；备份尺寸来自 E2；dry-run 输出与未分类跳过 4 项来自 E3/E4/E5；crontab 入口来自 E6；零删零改自证来自 E7。
- **未成交·未执行记录声明**：本单为只读设计单，无交易/回测/下单行为；未执行任何 `--apply`、未删/改任何文件、未改 `scripts/`、未改 crontab、未写库、未 `git add`/`commit`/`push`、未碰策略线与 `config/approved_next_steps.json`；仅写 §二交付物列明的方案文档与 outbox 证据。

*设计交付 · DS-DEV-755 · 2027-01-02*
