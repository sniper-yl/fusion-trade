# 复核报告：DS-QA-132 独立复核 DS-DE-218（fund_flow 日更链路修复 + 5 个交易日回补）

```
【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：DS-DE-218（索引 #451，交付 DE-205，2026-11-28 15:42）
对应复核单：复核单-DS-QA-132-独立复核-DS-DE-218-fundflow日更链路修复回补-测试质量.md（PM-685，15:47:25 签发）
本报告首次落盘：2026-11-28 16:01（mtime 16:00:58，晚于复核单，满足 R11 时序）
复核范围：复核单 §二 E1–E12 + §四 反例 R1–R5 + §五 红线 5 条
```

---

## 〇、结论摘要（先行）

**总评：FAIL（返工）。** 回补写库事实、边界与反例全部独立成立；但**「日更链路」按交付的 16:30 定时器装上后每个交易日必然 SKIP、且 `--resume` 残留 checkpoint 使次日必然半截日中止**——§2.2 主目标（可无人值守日更）未达成。**红线触碰 0 条**（5 条红线全过），数据面无需回滚、已写入 26083 行真实可用。

| 项 | 结果 | 分层 |
|---|---|---|
| E1 写库事实（MAX/每日行数/重复/主力 NULL） | **成立**，与交付逐项一致 | 事实 |
| E2 历史 1388/1390 为残缺血统 | **成立**（缺口 310–312 口径见 F6） | 事实 |
| E3 源可达 + 限流 + 断点续跑代码 | **成立**（单样本 http=200，120 行，最新 11-27） | 事实 |
| E4 半截日阈值 4701 | **成立**（代码 + 自测 + `int(5224*0.9)=4701`） | 事实 |
| E5 非交易日 SKIP | **成立**（我独立实跑 exit 0，零抓取零写入） | 事实 |
| E6 六步写库 + 异常 ROLLBACK | **成立**（代码路径 + 备份/副本/指纹/diff 物证齐全） | 事实 |
| E7 registry / 资产台账未动 | **成立**（`admission: pending`、`cover_end=2026-11-23`） | 事实 |
| E8 监控阈值未改 | **成立**（`git diff` 为空；`max_age_days: 3` 原样） | 事实 |
| E9 install 脚本仅增量 3 行 | **成立**（+3 行，0 删除） | 事实 |
| E10 单元只交付未启用 | **成立（未安装）**，但 unit 内 2 个键被 systemd 忽略（F3） | 事实 |
| E11 自测 8/8 | **成立**（EXIT=0），但 R4 断言为空转（F4） | 事实 |
| E12 交付自披露两项 | **成立**（派单 §2.2/§2.3 矛盾确属 PM-681 自身） | 事实 |
| **F1 日更日期判定与 16:30 调度冲突** | **致命缺陷**：每交易日 `is_trading_day(today)` 为 False → SKIP | 推断（证据链充分） |
| **F2 `--resume` + 全局 checkpoint** | **致命缺陷**：次日目标日 0 行 → 半截日 `return 2`，已复现 | 事实 |

---

## 一、A 三机械

### 1. mtime 时序

复核单 mtime `2026-11-28 15:47:25` → 交付件 `15:43:54` → 本报告首次落盘 `16:05` 之后。三者顺序满足「报告 > 复核单 > 交付件」。

### 2. 首屏署名

首屏已写「产出会话：测试/质量（独立会话，首次）」+ 复核对象 DS-DE-218 + 对应复核单 DS-QA-132；本报告仅由测试/质量产出，无 PM 代写（R11）。

### 3. 可复跑证据

- 只读库查询：`sqlite3.connect('file:data/fusiontrader.db?mode=ro', uri=True)` + `PRAGMA busy_timeout=30000`（本轮全部 DB 访问均为只读）；
- 端点探测：`/tmp/qa132_600000.json`；
- 日更 SKIP 复跑：临时 EVID `/tmp/qa132_skip_*`（未写仓库 `data/`）；
- checkpoint 复现：`/tmp/qa132_resume_*`；
- 交易日判定复现：`/tmp/qa132_td_*`；
- 自测复跑：`scripts/dsde218/test_daily_ingest.py`（EXIT=0）。

---

## 二、必验项 E1–E12（逐项独立取证）

### E1 写库事实（只读生产库）

```
MAX(trade_date) = 2026-11-27
2026-11-16 1389 / 11-17 1389 / 11-18 1389 / 11-19 1388 / 11-20 1388   ← 历史基线
2026-11-23 5212 / 11-24 5218 / 11-25 5215 / 11-26 5220 / 11-27 5218   ← 回补
主键重复组: 0
11-23 后 main_net_inflow IS NULL: 0
prod total = 192617；5 日合计 = 26083
```

双口径分项（`sh.60%` / `sh.68%` / `sz.00%` / `sz.30%`）：

```
11-23  1697 / 615 / 1490 / 1410
11-24  1698 / 616 / 1493 / 1411
11-25  1697 / 616 / 1492 / 1410
11-26  1700 / 616 / 1493 / 1411
11-27  1698 / 616 / 1493 / 1411
```

与交付 §4.1 表逐格一致。`data/fusiontrader.db` size=`4051439616`、mtime=`2026-11-28 15:41:55`，与交付 §4.3 一致。

**11-23 整日替换无旧票丢失（补验，复核单未列）**：把写前备份库 attach 只读后比对，旧 69 只在新 11-23 中缺失 **0** 只，抽查 5 只 close 完全相同（如 `sh.603721: 16.85 = 16.85`）。

### E2 历史批次是残缺血统

```
stock_meta status=1 & exchange in(sh,sz) = 5224（= 标的池）
stock_meta 沪主板 sh.60%            = 1700
历史（<=11-20）distinct code        = 1390（按 11-19/20 单日计为 1388）
沪主板缺口（1700 − 历史并集 1390）  = 310
沪主板缺口（1700 − 11-20 的 1388）  = 312（交付口径）
缺口样本含 sh.600000（浦发银行）
sh.600000 meta status=1；stock_daily close 10.55 = fund_flow close 10.55
sh.600004 8.09 = 8.09；sh.600006 4.59 = 4.59
```

「历史批次为残缺子集、新增数据与 `stock_daily` 一致」成立。交付写「312 只」是拿 11-20 单日 1388 作基准；若以历史并集 1390 计为 310 只。差异不影响结论（F6）。

### E3 源可达 + 限流 + 断点续跑

```
$ curl -s --noproxy '*' -m 15 "https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get?...secid=1.600000..."
http=200 size=14376
name=浦发银行 klines=120
last=2026-11-27,-17224280.0,28594128.0,-11369856.0,-2431850.0,-14792430.0,-2.04,3.39,-1.35,-0.29,-1.75,10.55,-1.59,...
```

- 字段映射正确：p[1]=主力，p[2..5]=小/中/大/超大，p[11]=close(10.55)、p[12]=pct_chg；且 `main = super + large`（−14792430 + −2431850 = −17224280）自洽。
- 代码：`curl --noproxy '*'`（L194-196）、`BACKOFF_SEQ=[2,4,8]`（L65）、`BATCH_SIZE=20`+批间 `sleep 3s`（L311-312）、checkpoint 每 25 票落盘（L306-308）、`--resume` 跳过 ok 票（L281-284）。
- 实测耗时 53min 与「5224 票 / 20 票一批 × 3s + 请求延迟」量级吻合。

### E4 半截日防护阈值

- `int(5224 × 0.90) = 4701`（`int(4701.6)`）；`half_day_check` 判据 `rows < threshold`（L517-521）。
- 独立复跑自测：pool=1000 时 950/900 放行、800 中止 → 边界语义正确（`<=` 与 `<` 无歧义）。

### E5 非交易日 SKIP（独立实跑，非采信交付）

```
$ python3 - <<'PY'  # 导入真实模块，仅把 EVID 指向 /tmp
[2026-11-28T15:57:44] 非交易日 2026-11-28 -> SKIP（零抓取零写入）
EXIT=0   落盘 skip_non_trading_day.json
```

今日 11-28 为周六，走默认日更分支即 SKIP，零网络、零写入。（说明：直接跑仓库脚本会覆盖 `data/dsde218/skip_non_trading_day.json`，故我把 EVID 重定向到 `/tmp`，未污染交付取证。）

### E6 六步写库完整性

- ①`stage_backup`（sqlite backup API，L368-387）；②`stage_replica`（在副本上 DELETE+INSERT 并校验范围行数/distinct/主力勾稽，未过 `sys.exit(2)`，L390-449）；③`stage_main` 单事务 `BEGIN IMMEDIATE` → 逐日 DELETE → `INSERT OR REPLACE` → `COMMIT`，异常 `ROLLBACK` 并落 `main_write_error_dsde218.json`（L452-498）；④`_range_fingerprint` 只按 trade_date 计数（L354-365）；⑤逐日 diff（L501-513）；⑥仅写数据行、不动 registry（L602-603）。
- 物证独立核对：写前备份库 total=**166603**、11-23=**69**、11-24~27 无行；副本库 total=**192617**、逐日 5212/5218/5215/5220/5218；生产库 total=192617、5 日 26083；`BACKUP_MD5.txt` 与备份文件名/大小一致。
- **残余风险（F7）**：`stage_main` 事务内算出 `n_in_range` 后只打日志、未与 `len(records)` 比对（L482-499），短写不会被拦；`_table_md5`（全表扫描实现，L340-351）成死代码未删。

### E7 registry / 资产台账未动

```
DA-STR-08 | cover 2026-05-11~2026-11-23 | quality_status='admission: pending'
notes 仍为「166603 行 / 1390 票 …」
```

资产台账 `data/底座-数据资产台账.json` mtime 仍为 `2026-11-23 15:49`（早于本单）。`git status` 无台账类文件改动。

### E8 阈值 + 去重状态

- `git diff --stat -- config/monitor_tasks.yaml` → **空**；
- `config/monitor_tasks.yaml`：`max_age_days: 3`、`warning_hours_overdue: 12` 原样（mtime `2026-11-28 00:19:58`，早于本单）；
- 去重状态：`data/monitor/alert_state/alert_state_data_freshness_check_table_stock_l4_fund_flow_eastmoney.json` mtime `15:34`，是 15:34/15:40 监控跑的**正常写入**（非清空、非篡改）。复核单 E8 表述「去重状态文件未落盘」不准确：只要跑 monitor 就必然写 state；本单实际行为正确（F8-澄清，不算缺陷）。

### E9 install_all_units.sh 仅增量

```
git diff -- scripts/systemd/install_all_units.sh
+  fusiontrader-fundflow-daily.timer
+  fusiontrader-fundflow-daily.service
-  ... dsde213/refresh_calendar; do
+  ... dsde213/refresh_calendar slde094_daily_ingest; do
```

共 **3 处新增、0 处删除**；既有 8 条 timer、de152-monitor、既有 precheck 条目全部保留。`./scripts/systemd/install_all_units.sh --check` → 全部 `[OK]`，`EXIT=0`。

### E10 单元只交付未启用

```
$ systemctl is-enabled fusiontrader-fundflow-daily.timer
Failed to get unit file state ...: No such file or directory
$ systemctl is-active ...
inactive
$ ls /etc/systemd/system/fusiontrader-fundflow-daily.*
没有那个文件或目录
```

`systemctl list-timers --all` 中无 fundflow（其余 8 个既有 timer 在跑），安装器未被执行。

**但** `systemd-analyze verify` 报：

```
fusiontrader-fundflow-daily.service:19: Unknown key name 'StartLimitIntervalSec' in section 'Service', ignoring.
```

即「1h 窗口内失败 3 次即停」不生效（F3）。

### E11 反例自测独立复跑

```
$ .venv/bin/python -B scripts/dsde218/test_daily_ingest.py
R1 缺值NULL: PASS / R1-real 源不可达零写入: PASS / R2 半截日中止: PASS
R3 幂等upsert: PASS / R4 非交易日SKIP: PASS / R5 主力勾稽: PASS
R2-real 半截日不写库: PASS / R5-real 写库异常回滚: PASS
总计: 全绿 PASS  EXIT=0
```

8/8 复现。但 R4 用例（`test_daily_ingest.py` L101-108）只断言 `is_trading_day(...) is not None`，该断言恒真、**未覆盖 SKIP 分支**（F4）；我用 E5 的真实路径补证成立。另：自测会把 `half_day_error.json` 写进生产取证目录 `data/dsde218/`（F5）。

### E12 交付自披露缺陷

1. 「写库进程用修前版本、做过一次全表 `COUNT(*)`」：`backfill_run.log` 15:31:31 确留 `③ 主库写入完成，全表 rows=192617`，与披露一致；当前代码 `stage_main` 已改用 `_range_fingerprint`（L459/L501），不再全表计数。**成立**。
2. 「§2.3 每日 1380–1395 判据不成立」：核对 `派单-DS-DE-218` 原文，§2.2 写「全市场 A 股」、§2.3 写「每日行数应落在 1380–1395」——矛盾确在 PM-681 派单自身，非数据工程越权。**成立**。

---

## 三、反例 R1–R5（独立复跑 + 补证）

| # | 交付自测 | 我的独立结论 |
|---|---|---|
| R1 源不可达 | PASS（注入空响应 → 3 次退避 → 0 记录，库 69 行不变） | 代码路径成立（L211-222）；`_num` 缺值→None 无填充 |
| R2 半截日 | PASS（50 行 < 4701 → 中止，行数不变） | 阈值/分支成立 |
| R3 幂等 | PASS（真实库 26083 行原样重写，逐日零变化） | 生产库 `fingerprint_before` 与 `after` 逐日相同（15:41:53 vs 15:41:55） |
| R4 非交易日 | 自测为空转；交付另称 14:35 实跑 SKIP | **我独立实跑 SKIP 成立**（E5） |
| R5 写库异常 | PASS（注入 `OperationalError` → ROLLBACK，行数不变） | 代码 ROLLBACK 分支（L486-497）成立 |

---

## 四、红线与约束（逐条）

**红线 R1–R12 + R11.1：**

- **R1 造数**：符合。缺值 `_num`→NULL、无插值/填充；312/310 只新增票 close 与 `stock_daily` 逐一一致（抽查 3 只 0 偏差，交付称 312/312 全一致）。
- **R2 滑点**：不适用（本单无回测）。
- **R3 跳步/样本外**：不适用（系统线数据工程，无策略阶段）。
- **R4 指标双管线**：不适用（未碰 `indicators/`，无指标计算）。
- **R5 口径对齐**：不适用（单管线日频入库；表内 `source=eastmoney`/`vendor=eastmoney` 标记齐全）。
- **R6 预注册/试验次数**：不适用（无因子/回测）。
- **R7 无实测不采信**：**部分成立、附证据缺口**。回补有实测物证；但「日更链路可用」无交易日实跑证据，且代码路径实为不可用（F1/F2）——按功能缺陷计，不另记红线触碰（交付已自披露「12-01 起 timer 实际触发」为未覆盖）。
- **R8 计划字段**：不适用（无交易计划）。
- **R9 IS 分解**：不适用。
- **R10 模拟盘**：不适用。
- **R11 复核独立**：符合。本报告由测试/质量独立产出，未采信 PM 粗评结论（PM 所列 8 项我均独立重跑）。
- **R11.1 索引同步**：不适用本角色（索引/台账状态回写属 PM；本回合只在台账追加 QA 记录）。
- **R12 编号前缀**：符合。本单为系统线 `DS-###`，无 `SL-` 产物混用。

**约束 C1–C8：**

- C1 技术栈：符合（Python + sqlite3 + curl，无新框架）。
- C2 存储口径：符合（只写 `data/fusiontrader.db` SQLite）。
- C3 指标模块：不适用（未涉及指标）。
- C4 可见性分层：不适用。
- C5 IS 前置：不适用。
- C6 迭代上限：不适用。
- C7 批次/来源标签：符合（`source`/`vendor` 落列；半截日、非交易日、失败均显式落日志，未静默）。
- C8 规范外依赖：符合（仅标准库 + 系统 curl，未装包）。

**红线触碰：0 条。**

---

## 五、功能缺陷（与红线分列）

### F1（致命）日更日期判定与 16:30 调度冲突 → 每交易日必然 SKIP

- 代码：日更分支先 `is_trading_day(datetime.date.today())`，实现是「`stock_daily` 是否有今日行」（L172-179、L550-558）；`latest` 亦取 `MAX(stock_daily)`（L163-169、L559-564）。
- 事实：`stock_daily` 的 11-27 行是 **11-28 00:16** 才入库（`data/dsde155/rows_cache_20261127_20261127.json` 等 mtime `2026-11-28 00:16`）；11-27 20:00 那次 `dsde155` 日志明确「库内最新=2026-11-26 … 跳过」。系统级 `fusiontrader-dsde155.timer` 的 `OnCalendar=*-*-* 20:00:00` 是唯一日线入库调度，无任何 16:30 前的 stock_daily 写入者（`systemctl list-timers --all` + `/etc/systemd/system/*.timer` 全查）。
- 推断（证据链充分）：周一 12-01 16:30 触发时 `stock_daily` 无 12-01 行 → `is_trading_day('2026-12-01')=False` → 直接 SKIP（exit 0，零写入），且此后每个交易日重复。**从装上第一天起，日更永不产出，监控 3 日后回到 CRITICAL。**
- 复现：临时库只有 11-27 行时，`is_trading_day('2026-12-01')=False`、`get_latest_trade_date()='2026-11-27'`。

### F2（致命）`--resume` + 全局 checkpoint 无日期维度 → 次日半截日中止

- 服务固定 `ExecStart=... --resume`（`fusiontrader-fundflow-daily.service` L13）；checkpoint 固定落 `data/dsde218/checkpoint.json`，内容为 `code -> {status:'ok', records:[目标日行]}`，**不含批次日期，且跨运行永不清空**（L51、L264-268、L281-284、L314）。
- 复现（真实模块 + 临时 checkpoint，2 票池）：

```
[2026-11-28T15:56:54] 续跑: 已完成 2 票
universe=2 ok=2 fail=0 total_records=2 by_date={'2026-12-01': {'rows': 0, 'distinct_code': 0}}
half_day_check(2026-12-01) = True -> 主流程 return 2，不写库
```

- 即：只要残留一份 checkpoint（当前就有 13MB、5224 票全 ok），次日目标日取回 0 行 → 判半截日 → `return 2`，**永不写库**；systemd 再重试也同样失败。必须由 F1 修复后叠加修此项，否则日更仍不可用。

### F3（中）StartLimit\* 放错 section → 「失败 3 次即停」不生效

`service` L19-20 把 `StartLimitIntervalSec` / `StartLimitBurst` 写在 `[Service]`，systemd 249 报 `Unknown key name ... ignoring`。实际生效的是默认 10s 窗口；而 `RestartSec=300` 远大于窗口，计数每次清零 → **失败会无限重试（每 5 分钟）**，与交付「失败共执行 3 次」不符。修法：两键移到 `[Unit]`，再 `systemd-analyze verify` 复验 0 警告。

### F4（低）R4 自测为空转

`test_daily_ingest.py` L101-108 仅 `assert D.is_trading_day("2026-11-23") is not None`（恒真），未断言 SKIP 分支、未调 `main()`。建议改为临时库注入「今日无 stock_daily 行」并断言 `main()` 返回 0 且不产生写库调用。

### F5（低）自测污染生产取证目录

`test_r2_real_write_aborted` 未重定向 `D.EVID`，把 `half_day_error.json` 写入仓库 `data/dsde218/`（我复跑后 mtime 由 15:46 变为 15:57）。建议测试内一并重定向 EVID/RAW_DIR。

### F6（低）缺口口径 312 vs 310

交付以 11-19/20 的 1388 为基准得 312；历史并集实为 1390（11-16~18 各有 1389，含 2 只后续未再出现），对应缺口 310。结论不变，建议交付件注明基准日。

### F7（低）写库短写未校验 + 死代码

`stage_main` 的 `n_in_range` 未与 `len(records)` 比对（L482-499）；`_table_md5`（全表 md5 实现）已无调用方仍保留（L340-351）。建议加一致性断言、删除死代码。

### F8（澄清，非缺陷）E8「去重状态未落盘」

跑 `monitor --once` 必然写 `alert_state_*.json`（15:34 的 fundflow state 即此），属正常「告警自愈/解析」记录；交付「未清空去重状态」成立。

---

## 六、分层结论

**已确认事实**：5 日 26083 行、每日 5212–5220、主键重复 0、主力 NULL 0、11-23 由 69 整日替换且旧票 0 丢失、备份/副本/指纹/diff 物证齐全、registry/台账/阈值/既有 timer 零改动、单元未安装、自测 8/8、SKIP 与回滚可复现、`--resume` 残留 checkpoint 必然中止（已实测）。

**合理推断（证据充分）**：按交付的 16:30 定时器安装后，因 `is_trading_day(today)` 依赖尚未入库的 `stock_daily` 当日行，日更在每个交易日都会 SKIP；`stock_daily` 当日行实际到达时间为 20:00（且 11-27 案例延至次日 00:16）。

**未知**：(a) TDX 本地数据在个别交易日是否可能早于 16:30 就绪（本单无该先例，未证伪 F1）；(b) 历史 1388/1390 子集的成因（`data/slde094/raw/` 无留存，交付已如实列为未知）；(c) 在真实交易日 16:30 的端到端行为（当前非交易日，无法实跑，需返工后按 F1/F2 的模拟用例或 12-01 首个交易日验证）。

---

## 七、返工要求（返工后复验范围）

| # | 必改 | 验收 |
|---|---|---|
| P-1 | 交易日判定改用 `trade_calendar`（`scripts/dsde213/refresh_calendar.py` 产物）或 `trade_dates` JSON，不得依赖 `stock_daily` 当日行；目标日改为「最近一个已收盘交易日（T 或 T-1）」，与 16:30 调度自洽 | 临时库/模拟日期下，交易日 16:30 能取到目标日并写库；非交易日仍 SKIP |
| P-2 | checkpoint 按目标日分文件（`checkpoint_<date>.json`）或运行开始即清；服务不得无条件 `--resume`（仅手工恢复用） | 连续两日模拟：第 2 日可取到第 2 日数据、不触发半截日 |
| P-3 | `StartLimitIntervalSec`/`StartLimitBurst` 移入 `[Unit]` | `systemd-analyze verify` 0 警告 |
| P-4 | 补 R4/SKIP 真实断言；自测 EVID 重定向 `/tmp`；`stage_main` 加 `n_in_range == len(records)` 断言；删 `_table_md5` | 自测全绿且生产取证目录 mtime 不变 |

**复验范围（下一轮只查这些，不重做 E1/E2/E6/E7/E8/E9）**：P-1、P-2 的模拟用例 + P-3 verify 输出 + P-4 自测。回补数据与边界已确认，**无需回滚、无需重写库**。

---

## 八、边界声明

- 只读：未改仓库源文件/交付件/配置，未写库（全部 `mode=ro`），未装包，未启停 systemd，未 `git add/commit/push`；
- 未运行 `monitor_tasks.py --once`（会写去重 state，避免扰动线上状态）；监控结论以只读查库（MAX=11-27、5 日完整）+ 配置 diff 为空 + 交付日志三方交叉确认；
- 未执行安装器 install/enable/start；`--check` 属只读自检，已复跑；
- 临时产物：`/tmp/qa132_*`、`/tmp/qa132_resume_*`、`/tmp/qa132_td_*`、`/tmp/qa132_600000.json`；
- 因复跑交付自测，`data/dsde218/half_day_error.json` mtime 被更新为 15:57（内容与交付自测同型，非生产事件；已在 F5 记录）。

*测试/质量 · 2026-11-28 16:01 · QA-124 · DS-QA-132 · **FAIL（返工）** · 红线 0 · 回补/边界全过 · 致命缺陷 F1（16:30 前 stock_daily 无当日行→必然 SKIP）+ F2（--resume 残留 checkpoint→次日半截日中止） · 复验仅需 P-1~P-4*
