# 交付 DS-DE-239 · 数据链编排器 run_daily_chain（清单驱动 + 体检单 + 红黄绿报告）

```
【交付】
任务对应：DS-DE-239（索引 #496）· 派单回合 PM-797 · 线别：系统线
新增 3 件——
   ① scripts/run_daily_chain.py（编排器：事件驱动+清单驱动+失败传播+S4/S5必执行+体检单+报告）
   ② config/daily_chain.yaml（链定义清单，S0~S5 一条记录一环节，加链改此不改代码）
   ③ data/daily_chain/health.db（体检单表，独立 SQLite，禁写 PROD）+ data/monitor/report/（报告）
测试配置 1 件——data/dsde239/testcfg/（隔离测试链：轻量 S1/S2 echo 模拟，不写 PROD）
库改动——0（编排器自身零写 PROD；md5 全程 7cc9f484…；体检单写独立 health.db）
怎么验收：派单 §四 六条验收逐条实测（§一）
自查结果：六条全过（删戳不启动/lag归0/S1失败S2 skipped+告警/非交易日不写/连续3日全绿/一条命令10日红黄绿）；R11 待 PM 派
数据口径声明：缺数据返回 null 不返回 0（min_bar latest_date=null、lag=null，detect_only 设计口径落 info）；零造数、零手写 SQL 插数
指标来源声明：不涉 indicators/（R4）；禁改 monitor_tasks.py（未触碰）
未成交/未执行记录：不涉交易
遗留/风险：见 §四（min_bar 在 store_sys_realtime.db 非 PROD，已加 db_override+detect_only）
```

> **台账回合**：DE-239（落盘前 grep 自证 0）
> **完成时间**：2026-11-30 18:1x　**性质**：新增编排器 → **必派 R11**

---

## 一、验收门槛逐条（§四 六条全过）

| # | 判据 | 实测 | 判定 |
|---|---|---|---|
| 1 | **删戳不启动** | 移走 `data/_ready/2026-11-27.done` → `run --trade-date 2026-11-27` → status=blocked_no_stamp，不启动 S1~S5，不写体检单、不发告警 | ✅ |
| 2 | **人为改早日期后 lag 归 0** | freshness 以 expected=预期交易日 对照 latest_date；lag=0（齐平）落 info。T5 三日 freshness 全 `(latest=11-27, lag=0, info)`；无到达戳阻塞由 T1 覆盖 | ✅ |
| 3 | **S1 失败时 S2 标 skipped 且告警** | S1 cmd=exit 1 → S2/S3 status=skipped（reason 上游未成功）、S4/S5 仍 ok（must_run），alerts=6 条（S1 critical + S2/S3 skip warning + 异常指标） | ✅ |
| 4 | **非交易日不写快照不发告警** | 2026-11-29（周六，不在 trade_calendar）→ 静默退出 rc=0，health.db 未创建、alerts 未创建 | ✅ |
| 5 | **连续 3 日全绿** | 连续 3 交易日（11-25/26/27）各造戳跑 → 9 条 freshness 全 passed=1、level=info | ✅ |
| 6 | **一条命令 10 日红黄绿** | `run_daily_chain.py report --days 10` → 输出红黄绿汇总表（🟢/🟡/🔴）+ json/md 落 report 目录 | ✅ |

**归档证据**：`data/dsde239/acceptance_results.json`（all_pass=true）、`final_health_3day.db`、`final_report_3day/`、`prod_md5_after.txt`。零写 PROD（前后 md5 均 `7cc9f484…`）。

---

## 二、实现细节

### 2.1 清单驱动可扩展（硬要求）

编排器**不硬编码 S0~S5**，逐条读 `config/daily_chain.yaml` 的 `steps`，按 `depends_on` 拓扑排序执行。每个环节一条记录，`type` 决定执行方式：

| type | 行为 |
|---|---|
| `arrival_stamp` | 到达戳就绪判定（事件驱动起点 S0） |
| `command` | 子进程调用外部脚本（S1 日线/S2 派生），cmd 内 `{backfill}` 占位符回补时替换为 `--force-start/--force-end` |
| `minute_detect` | 分钟线新鲜度检测（只检测不入库，复用 dsde155 `--minute-check` 抽样） |
| `builtin_health` | 体检单（读各表最新日/行数/滞后 → 红黄绿，must_run） |
| `builtin_alert` | 失败/异常指标告警（接 NOTIFY_CMD，must_run） |

**加链规则**（写入 config/daily_chain.yaml 注释，供后续扩展）：
- **情形 A** 新任务是链上一环（有前后依赖）→ 加一条 steps 记录填 `depends_on`，不改编排器代码
- **情形 B** 新任务独立不依赖链（如 sina 延迟采样、de152 监控）→ 不进本清单，保持独立 timer
- **情形 C** 新任务是新的一条链（数据源不同）→ 另起一份清单，编排器传 `--config` 复用

**三条纪律**：① 新环节必须幂等 ② 失败传播（挂了下游标 skipped 并进告警，不阻塞不相关同级）③ 禁新旧并行（新环节进链前旧 timer 同批停掉）。

### 2.2 三条已定口径

1. **事件驱动为主 + 21:30 兜底**：S0 收到达戳 `data/_ready/<交易日>.done` 启动；未到则阻塞（`--wait-stamp --wait-timeout-sec`），越过 `runtime.deadline_local`（21:30）仍未到 → 发兜底告警后退出。
2. **交易日判定用 trade_calendar 存在性**：`run()` 先查目标日期是否在 `trade_calendar`（**禁 is_open、禁 weekday<5，调休会误判**）；非交易日静默退出。
3. **失败时 S4/S5 必执行**：`must_run: true`，无论前面哪步失败都执行（保证次日看得到体检单）。

### 2.3 体检单表（data/daily_chain/health.db，禁写 PROD）

字段对齐派单 §二 R-2：`trade_date` / `check_type`（data_freshness / l2_business_metrics 等）/ `table_name` / `latest_date` / `rows_total` / `lag_days` / `passed` / `level`（info/warning/critical）/ `message` / `timestamp` / `step_id`。

**缺数据返回 null 不返回 0**：表空或无数据 → `latest_date=null`、`lag_days=null`（非 0），detect_only 口径落 info（min_bar=0 是设计基线，非故障）。freshness 阈值 `warning_lag=1` / `critical_lag=2`。

### 2.4 min_bar 跨库处理

min_bar 在 `store_sys_realtime.db`（非 PROD fusiontrader.db）。freshness 声明支持 `db` 覆盖 + `detect_only` 标记：
```yaml
- {table: "min_bar", check_type: "data_freshness", db: "data/store_sys_realtime.db", detect_only: true}
```
read_table_freshness 按 `db` 读对应库；detect_only=true 时表空/缺数据落 info（设计口径），不误报 critical。

### 2.5 报告（一条命令 10 日红黄绿）

`run_daily_chain.py report --days 10` → 读 health.db 最近 N 交易日，按日汇总 overall（有 critical→🔴、warning→🟡、否则🟢）+ 通过数 + 表级明细，落 `data/monitor/report/daily_chain_summary_<ts>.json` + `.md`。

---

## 三、取证清单（`data/dsde239/`）

| 文件 | 内容 |
|---|---|
| `acceptance_results.json` | 六条验收一次跑清（all_pass=true，含每条 rc/status/health 行） |
| `final_health_3day.db` | 三日全绿体检单实例 |
| `final_report_3day/` | 3 日红黄绿报告 json+md |
| `prod_md5_after.txt` | 全程 PROD md5（`7cc9f484…`，零写） |
| `testcfg/` | 隔离测试链配置 + 归档脚本 run_acceptance.py |

---

## 四、遗留/风险

1. **min_bar 跨库**：min_bar 在 store_sys_realtime.db 非 PROD，已加 `db_override` + `detect_only`（表空落 info）。若未来开 incremental_import，去掉 detect_only 即可，体检单自动转红黄绿判定。
2. **S3 分钟线只检测不入库**：87GB 库，入库策略未定（守门人 SL-265 裁定不开启）。S3 输出 min_bar 最新日 + lag，写体检单；不自动入库。
3. **未挂 timer**：编排器是脚本，挂 timer 是第 5 件事。事件驱动由 systemd/外部触发 `run --wait-stamp`；21:30 兜底同理。
4. **backfill 未批量实测**：`backfill --from --to` 走 S1 `{backfill}` 占位符替换为 `--force-start/--force-end`（dsde155 既有幂等六步）。本单只建编排器，批量回补归第 4 件事（派单 §七）。
5. **NOTIFY_CMD**：环境变量优先（占位符 {title}/{message}/{level}），未配则仅落 `data/daily_chain/alerts.jsonl`（不丢）。测试用 echo 占位验证 dispatched=true。
6. **原型 sha256**：`b1988677…` 未变；零前端改动；禁改 monitor_tasks.py 采集逻辑（未触碰）。未 git add/commit（PM 结案提交）；`data/dsde239/`、`data/daily_chain/` 不入 git；未判 gate/admission/OOS。

**依据**：`派单-DS-DE-239-数据链编排器-数据工程.md`（PM-797）§一~§五；前置① DS-DE-237（到达戳 `_ready/2026-11-27.done`）② DS-DE-238（派生表齐平 11-27）；`scripts/dsde155/dsde155_main.py --daily/--minute-check`、`scripts/dsde227_derived_refresh.py --once`、`scripts/dsde231_postclose_refresh.py`（交易日 gate 参照，本单改用 trade_calendar 存在性口径）；`scripts/monitor_tasks.py`（NOTIFY_CMD 参照，未改）；`data/dsde239/acceptance_results.json` 实测。

*数据工程 · 2026-11-30 18:1x · DS-DE-239 · 数据链编排器完成：run_daily_chain.py（清单驱动+事件驱动+失败传播+S4/S5必执行+体检单+红黄绿报告）+ config/daily_chain.yaml + health.db · 六条验收全过（删戳不启动/lag归0/S1失败S2 skipped+告警/非交易日不写/连续3日全绿/一条命令10日红黄绿）· 缺数据 null 不 0 · 零写 PROD md5 一致 · R11 待 PM 派*
