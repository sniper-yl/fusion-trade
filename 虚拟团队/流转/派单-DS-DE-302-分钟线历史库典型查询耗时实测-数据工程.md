```yaml
conflict:
  writes_tables: []
  reads_tables: ["min_bar", "sync_state"]
  external_source: ""
  workspace_paths: ["虚拟团队/流转/_queue/outbox/DS-DE-302.1/", "虚拟团队/流转/交付-DS-DE-302-", "虚拟团队/流转/实测报告-DS-DE-302-分钟线历史库典型查询耗时-数据工程.md"]
  parallel_ok: true
```

# 派单：DS-DE-302 · 分钟线历史库典型查询耗时实测（只读基线） · 数据工程

> **单号** DS-DE-302｜**索引** #796｜**派单回合** PM-1833（2027-01-02）｜**优先级** P2｜**R11**：必派（复核单号派复核时按实测最大号取）
> **来源**：准星顾问指令 `orchestrator/v1/state/role_inbox/pm/_done/顾问指令-子代理场景B双维护单实测-准星.md`（2027-01-02 用户批准；**子代理场景 B 实测 · 单 B**）
> **线别**：系统线（de 交付、PM 粗评/结案、qa R11）；**不碰策略线**。

## 📋 派单前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 白名单检查 | `grep DS-DE-302 虚拟团队/白名单.md` | 否（非白名单） | PM 2027-01-02 |
| 读索引实行 | `grep -n "DS-DE-302" 虚拟团队/流转/00-任务闭环索引.md` | 新立单；系统线无同主题在办单；SL-DE-155（策略线）已结案，遗留实测未做 | PM 2027-01-02 |
| 读台账最新回合 | `grep -oE "^## 回合 PM-[0-9]+" 虚拟团队/05-台账.md \| tail -1` | PM-1832（SL-DE-155 属策略线，本单不重复策略线流程） | PM 2027-01-02 |
| 现状实测 | `stat -c '%s %Y' data/store_str_minute_history.db`；`sqlite3 file:…?mode=ro&immutable=1` 读 `sync_state`/`min_bar` 样例 | 库 size=104,071,122,944 B（≈96.9 GiB）；`min_bar(code,market,freq,trade_date,bar_time,…)` PK=`(code,freq,trade_date,bar_time)`，另有 `idx_min_bar_trade_date(trade_date)`；`sync_state` 2026-12-30：1m 49,569,688 行 / 5m 9,914,299 行；样例 `sh000001/sh/5m/2026-07-06/0935` | PM 2027-01-02 |
| 拆库判据 | 顾问指令 §单 B | 「库>200G 或查询明显变慢」需实测基线；当前 96.9 GiB 距 200G 尚远，缺量化「明显变慢」阈值 | PM 2027-01-02 |
| 三源一致性 | 索引（无同主题单）↔ 台账（PM-1832）↔ 实测（schema/行数） | 一致 | PM 2027-01-02 |

## 一、背景与目标

SL-DE-155（分钟线历史库补归档与每日归档接线）结案后遗留：**典型查询耗时实测未做**——拆库再议条件为「库 >200G 或查询明显变慢」，两条都缺量化基线。本单用只读 URI 对 `data/store_str_minute_history.db` 跑代表性查询，给出每条耗时与行数，并对照拆库判据给结论与阈值建议。**零写库、禁整库复制、禁全表扫描式无界查询。**

库现状（PM 预采集）：size 104,071,122,944 B；`min_bar` 主键 `(code, freq, trade_date, bar_time)`，另有 `idx_min_bar_trade_date(trade_date)`；1m 单市场日约 4,957 万行。

## 二、任务范围

**做**：
1. 四类代表性查询（参数自定代表值，至少覆盖下列形态）：
   - Q1 单股单日 1m 计数+时间范围：`SELECT COUNT(*), MIN(bar_time), MAX(bar_time) FROM min_bar WHERE code=? AND freq='1m' AND trade_date=?`
   - Q2 单股 20 交易日区间计数：同形态加 `trade_date BETWEEN ? AND ?`
   - Q3 全市场单日计数：`SELECT COUNT(*) FROM min_bar WHERE trade_date=? AND freq='1m'`
   - Q4 多日按日聚合：`SELECT trade_date, COUNT(*) FROM min_bar WHERE trade_date BETWEEN ? AND ? GROUP BY trade_date`
2. 每类 **≥3 次运行**，报 中位数/min/max（秒，3 位小数）+ 返回行数 + `EXPLAIN QUERY PLAN`（索引命中说明）；同一进程内重复以摊薄缓存影响，另报「冷/热」差异（至少首轮与末轮）。
3. 结论：对照拆库判据给量化判断（当前 96.9 GiB 未触 200G；「明显变慢」给出可操作阈值建议，须由实测数据支撑）。
4. 查询清单 JSON 入交付件（SQL 原文、参数、超时设置、运行次数、耗时、行数、计划）。

**不做**：
- 不写库、不改库（`mode=ro&immutable=1`）；不整库复制；不 `SELECT *`/无界全表扫（每条查询必须带索引条件并设 ≤60s 超时）；不做 `integrity_check`/全表 COUNT。
- 不改代码/索引/台账/流水；不碰其他在办单 outbox/worktree；不跑生产写脚本。

## 三、验收判据

> **阻塞判据 6 条**（A1–A3 + R1–R3）；§三-B 反例 3 条对应 R1–R3。非阻塞判据不设。

### §三-A 正向判据

- **A1（阻塞）**：四类查询各 ≥3 次运行的中位数/min/max 耗时（秒，3 位小数）+ 行数 + `EXPLAIN QUERY PLAN` 结果以表格呈现，含冷热差异说明。
- **A2（阻塞）**：每条查询的索引命中说明落到具体索引名（`sqlite_autoindex_min_bar_1` 前缀 / `idx_min_bar_trade_date`）；至少给出 1 条「非前缀条件导致回退/全表扫倾向」的对照证据，证明耗时不只是缓存效应。
- **A3（阻塞）**：拆库判据结论量化——当前库 104,071,122,944 B 与 200G 门槛的差距、「明显变慢」的可操作阈值建议（单位：秒/类），并由 A1 数据支撑。

### §三-B 反例（验收时负面抽查，3 条）

- **R1（阻塞，反例）**：声称只读但实际写库/复制库 —— 抽查 `data/store_str_minute_history.db` 的 size/mtime/inode 前后一致、目录无新增 `-journal`/`-wal`；`lsof` 无写句柄；`git status` 无 `data/` 副本；证据中无全库 MD5（说明：100G 全扫与零扫描约束冲突，以 stat+目录+句柄为准）。
- **R2（阻塞，反例）**：越界改索引/台账/流水/他人 outbox/worktree，或碰 SL-* 文件 —— `git status --porcelain` 含上述文件即判。
- **R3（阻塞，反例）**：证据不可复核 —— 无 SQL 原文/参数/超时设置/原始输出、EXPLAIN 结果与命令对不上、Evidence Matrix 非 evidence_gen 生成或 E 行缺项，均判 FAIL。

### §三-C 分级表（供机器核对）

| 判据 | 级别 | 一句话 |
|---|---|---|
| A1 | 阻塞 | 四类查询 ≥3 次耗时（中位/min/max）+行数+执行计划表 |
| A2 | 阻塞 | 索引命中说明+非前缀回退对照证据 |
| A3 | 阻塞 | 拆库判据量化结论与「明显变慢」阈值建议 |
| R1 | 阻塞 | 零写库/零复制：stat+目录+句柄证据；超时保护在场 |
| R2 | 阻塞 | 不碰索引/台账/流水/他人 outbox；不碰 SL-* |
| R3 | 阻塞 | 查询清单与原始输出可复核、矩阵 evidence_gen 生成 |

## 四、验收命令清单（证据落 `_queue/outbox/DS-DE-302.<attempt>/_evidence/DS-DE-302/`）

```bash
# 1) 只读 schema 快照
.venv/bin/python - <<'PY' > _evidence/DS-DE-302/schema.txt
import sqlite3
con = sqlite3.connect("file:data/store_str_minute_history.db?mode=ro&immutable=1", uri=True)
print(con.execute("SELECT sql FROM sqlite_master WHERE name='min_bar'").fetchone()[0])
print(con.execute("PRAGMA index_list(min_bar)").fetchall())
print(con.execute("SELECT * FROM sync_state").fetchall())
con.close()
PY
# 2) 计时探针（示例骨架；每条查询 signal.alarm(60) 超时保护）
#    输出：查询清单 JSON + 运行记录 CSV，含 EXPLAIN QUERY PLAN
# 3) 零写库自证
stat -c '%n %s %Y %i' data/store_str_minute_history.db > _evidence/DS-DE-302/db_stat.txt
ls -la data/ | grep -E 'store_str_minute_history' > _evidence/DS-DE-302/db_dir.txt
lsof data/store_str_minute_history.db > _evidence/DS-DE-302/lsof.txt 2>&1 || true
git status --porcelain > _evidence/DS-DE-302/git_status.txt
```

## 五、交付要求

- 交付件 `交付-DS-DE-302-分钟线历史库典型查询耗时实测-数据工程.md` 放 `虚拟团队/流转/_queue/outbox/DS-DE-302.<attempt>/`，首行 `# 交付：DS-DE-302 · …`，正文含：查询清单、耗时表、执行计划、拆库判据结论、`## 发现`、三答。
- 证据矩阵：`## Evidence Matrix` 由 `evidence_gen.py` 生成（解释器行 `3.14.10`；E1–E5 七列齐全），`evidence_precheck` rc=0 后 seal。
- **patch**：本单零代码改动，patch 为「新增 1 个实测报告文档」的纯文档 diff：`patch-DS-DE-302-分钟线历史库典型查询耗时实测.patch`，新增文件 `虚拟团队/流转/实测报告-DS-DE-302-分钟线历史库典型查询耗时-数据工程.md`（内容=交付件正文，首行 `# 实测报告：DS-DE-302 · …`）；不得含任何代码/DB/配置改动；`git apply --check` 必须通过。
- 不写 DONE 文件（seal 自动写）。

## 六、提示词五要素（派单状态：单号 DS-DE-302 ｜ 承接角色 数据工程 ｜ 提示词已附）

1. **任务**：按本派单完成分钟线历史库典型查询耗时实测（只读），交付件+证据矩阵+纯文档 patch。
2. **产出**：`交付-DS-DE-302-…-数据工程.md`、`patch-DS-DE-302-….patch`、`_evidence/DS-DE-302/*`。
3. **约束**：禁写库/禁复制/禁无界全表扫；每查询 ≤60s 超时；禁碰索引/台账/流水/SL-*。
4. **验收**：§三 A1–A3、R1–R3 六条阻塞判据。
5. **单号/回合**：DS-DE-302 / 派单回合 PM-1833。

## 七、边界

- 分钟线库只读 URI（`file:…?mode=ro&immutable=1`），按查询带界；禁 `count(*)` 全表、禁 `integrity_check`。
- 不碰生产主库写入、不碰策略线文件；发现范围外缺陷写交付件 `## 发现`，不顺手修。

## 八、Git 结案提交锁定四字段

- 单号 `DS-DE-302`｜索引 `#796`｜派单回合 `PM-1833`｜结案回合以实际为准。
- de 只交付不提交；PM 逐文件点名提交（禁 `git add .`/`-A`）。

*PM 派单 · 2027-01-02 · PM-1833 · DS-DE-302*


## 场景 B 执行指令（准星紧急修正 2027-01-02；PM-1833 已补记台账与复核）
- 本单与 DS-DE-301 为子代理场景 B 双票：de 主进程须同时 claim 两票，一票一子代理并行执行（原生 Agent 或 `python3 scripts/subagent_dispatch.py --role de --ticket DS-DE-301 --ticket DS-DE-302`），子代理只执行不 claim/seal/改台账/提交；主进程回收核验后逐票代 seal 提交派单人，交付留痕并行时间窗与代 seal 记录。
- conflict 块 workspace_paths 已由同目录修正为各自 outbox/交付件不相交路径（原同为虚拟团队/流转/ 致 queue_monitor 判冲突、批唤醒未触发）。
- PM-1833 复核（2027-01-02）：`conflict_check pair` 两单无冲突（rc=0）；`queue_monitor --dry-run` 中 DS-DE-302 进入 `would_poll`（不再判 conflict）；workspace_paths 另补实测报告文档路径。
