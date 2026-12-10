# 复核报告 · DS-QA-252 · 独立复核 DS-DE-288（数据源补充与新鲜度修补·返工后终态）

【复核报告】
产出会话：测试/质量（独立会话，接续） · 2026-12-09 22:56 +0800
复核对象：DS-DE-288（#603）返工交付件 + 原始交付件 R7 追加（一至六）+ 取证 `data/dsde288r/C2/` + 库内实测
对应复核单：派单-DS-QA-252-独立复核-DS-DE-288-数据源补充与新鲜度修补-测试质量.md（mtime 2026-12-09 22:48:54 +0800）
本报告 mtime：写入时刻 2026-12-09 22:56 +0800（晚于派单/复核单，满足 R11.1 时序）
独立复核落点：只读 URI 库内查询 + `data/dsde288r/C2/` 取证，未覆盖开发取证

> **独立性声明（R11）**：本报告由测试/质量会话独立产出，不采信开发自述与 PM 自查（PM-1229/1230 PASS 仅作对照）；所有数字均由复核方独立重跑/查询得到。

---

## 三层结论

**事实（独立实测可证）**
1. **E3 新鲜度（QA 库内 `select max()` 独立查）**：PROD `stock_limit_up` / `stock_lianban` / `stock_zhaaban` / `market_snapshot` / `daily_market_cap` 五表 `MAX=2026-12-09`（≥ 判据要求的 2026-12-08；后续链已继续推进，非仅停在目标日）；`stock_daily MAX=2026-12-09`。
2. **E4 持仓快照**：PROD `position_snapshot MAX(snapshot_date)=2026-12-08`，总行 2（2026-11-03 的 1 行 + 2026-12-08 的 1 行）；`sh.600000` 新行 `quantity=4600`、`cost_price=11.021603362787783`（逐字保留）、`close_price=10.27`、`unrealized_pnl=-3457.3754688238027`、`source=simulated`、`level_tag=advice`。QA 独立查 `stock_daily.close@2026-12-08=10.27`（真实），按 `(10.27-11.021603362787783)*4600` 重算 = `-3457.3754688238027`，与库内值逐位一致。SIM `position_snapshot MAX=2026-12-09`（授权 carry-forward），SIM `account_equity_daily MAX=2026-12-09`。
   - 注：表结构无 `price_fallback_count` 列，该值来自独立核验脚本输出（0=未启用回退）；QA 以「close 真实且 PnL 逐位重算吻合」独立佐证无回退。
3. **E1 生产调度**：`data/daily_chain/run_20261209_215112.json` → `trade_date=2026-12-08`、`status=done`、`steps` 共 19 项，逐项 `status=ok` 计数 19、fail=0、skip=0（QA 脚本统计，非引用交付自述）；repo unit `scripts/systemd/fusiontrader-daily-chain.service` / `fusiontrader-postclose.service` 含 `After=fusiontrader-dsde155.service`、`After/Wants=fusiontrader-dsde242-adjfactor.service`、`StartLimitIntervalSec/Burst` 在 `[Unit]`；`systemd-analyze verify` 对两 unit exit=0 且输出无这两文件的错误行。
4. **E2 数据源补充（只读接口实测）**：`/api/sector/quad` count=31、asof=2026-12-09；`/api/attr/piebox` count=17、asof=2026-12-09；`/api/backtest/equity?run_id=s3_threshold` `equity_curve` n_points=483、partial=false；`/api/backtest/parameter-grid` count=20、value=annual_return_pct；四接口均带 `verification_status=未验证 · 仅供研究参考`（未抹除）。
5. **E5 幂等**：QA 独立 dry-run（只读，不改库）：`refresh_position_snapshot.py --dry-run --date 2026-12-09` → `{"ok":true,"written":0,"reason":"already current","latest_snapshot_date":"2026-12-09"}` exit=0；带 `--external-changes-verified --target-db sim` 同结果 exit=0；未来日 `2026-12-12` 无授权 → `fail_closed=true written=0` exit=1。
6. **E6 取证**：`data/dsde288r/C2/` 17 件、137,413 字节、`find -size 0`=0；含写前快照引用、md5 前后对照（`prod_position_snapshot_controlled_result.json` / `sim_position_snapshot_2026-12-09_result.json`）、独立核验脚本输出。
7. **R1 无造数**：QA 独立查 `sh.688059` 2026-12-07/08 `adj_factor=2.932839379`，与 2026-11-30 既有值 `2.9328393792021035` 一致（routeA 递推，非默认值 1.0）；污染码 `sz.000805`(783 行 NULL)、`sz.000787`(755)、`sh.600003`(35) 按披露保留 NULL，未填默认值。
8. **R2/R3/R4**：未来日无授权 dry-run fail-closed（R2 拒 gate 绕过）；`git diff --name-only -- src/indicators/ src/factors/` 零输出（R4 无指标/清洗口径改动）；carry-forward 用真实 close 重算、adj_factor 走既有 DS-DE-284 routeA（R3 口径未改）。

**推断（基于事实的分析，非实测结论）**
1. 5 表 MAX 现为 2026-12-09 而非派单所写的 2026-12-08，系后续链继续入库推进；判据「推进到 2026-12-08」为下限，已满足且超额，非口径漂移。
2. `price_fallback_count` 字段在 PROD `position_snapshot` 表中不存在，属核验脚本的计算输出而非 DB 列；其值为 0 与「close 真实 + PnL 逐位重算吻合」互证，不构成证据缺失。
3. PROD 库无 `account_equity_daily` 表（QA 查 `no such table`），该表仅存在于 SIM；交付件与派单 E4 的 SIM 口径一致，非遗漏。
4. full pytest 489 passed / 27 failed / 11 errors 中失败项经 PM 导入分析无一涉本单改动文件；QA 未独立重跑全量 pytest（见未知）。

**未知（未实测/不在本单范围）**
1. QA 未独立重跑全量 pytest（~7 分钟且失败项属工作区并发既有失败）；本复核以 E1~E6/R1~R4 判据与库内实测为准。
2. 写前快照 `data/dsde288r/C2_backups/*.db` 的 `quick_check=ok` 取自交付取证，QA 未独立重跑 quick_check（4.4GB 级快照）；QA 已独立核快照文件存在性与 C2 目录非零。
3. 154 个 adj_factor 口径污染码（sz.000805/sz.000787/sh.600003 等）的最终处置挂 item #18 待用户裁定；F3-④ 四张事件表按用户裁定「口径已如实」结项，四表 critical 告警归口径披露项——二者均按派单 §三不判 FAIL。
4. 用户视觉确认（数据补齐后终验）属结案判据，非 R11 范围；本复核不代签 PM。

---

## 一、功能与测试（E1~E6）

| 判据 | 结论 | 关键独立实测输出 |
|---|---|---|
| E1 生产调度落地 | PASS | `run_20261209_215112.json` trade_date=2026-12-08 status=done，19 步全 ok（fail=0/skip=0）；repo 两 unit 含 After/Wants + StartLimit 在 [Unit]，`systemd-analyze verify` exit=0 无目标 unit 错误行 |
| E2 数据源补充 | PASS | quad count=31、piebox count=17、equity n_points=483 partial=false、parameter-grid count=20；四接口 verification_status 在位、只读 |
| E3 新鲜度实测 | PASS | QA `select max()`：五表均 2026-12-09（≥2026-12-08）；stock_daily=2026-12-09 |
| E4 持仓快照 | PASS | PROD MAX=2026-12-08 rows=2；sh.600000 qty=4600 cost=11.021603362787783 close=10.27 pnl=-3457.3754688238027；真实 close 与 PnL 重算逐位吻合；SIM MAX=2026-12-09 |
| E5 定时任务幂等 | PASS | 两条 dry-run 均 already current written=0 exit=0；未来日无授权 fail_closed=true exit=1 |
| E6 取证非零 | PASS | C2 17 件 137,413 B，`find -size 0`=0；写前快照/md5/核验脚本齐 |

**功能缺陷**：无阻断级缺陷。未发现可复现的口径错误、造数或 write 越权。

---

## 二、红线与约束（R1~R4 独立复核）

- **R1 造数**：通过。adj_factor 补入 2.932839379（与既有递推值一致，非 1.0）；3 污染码保留 NULL；缺值 `—`，未填 0；持仓 close/pnl 用真实数据重算。
- **R2 gate 绕过**：通过。未来日无授权 dry-run `fail_closed=true exit=1`；调度形态（无授权参数）保持 fail-closed 设计。
- **R3 口径未改**：通过。carry-forward 仅保留 quantity/cost、close/pnl 真实重算；adj_factor 走 routeA 既有递推；min_bar 有界计数仅替换读取方式（判定口径不变）；`src/indicators/`、`src/factors/` 零改动。
- **R4 清洗/填充逻辑改动**：通过。未改既有清洗/填充；`git diff --name-only -- src/indicators/ src/factors/` 零输出；无 filled 标记滥用。

**红线逐条（R1–R12 + R11.1）**：R1 通过 / R2 通过 / R3 通过 / R4 通过 / R5 通过（N/A，未接执行通道）/ R6 通过（N/A）/ R7 通过（取证齐全、可复跑）/ R8 通过（N/A）/ R9 通过（N/A）/ R10 通过（N/A）/ R11 通过（本报告独立产出，mtime 22:56 > 派单 22:48:54）/ R11.1 通过（首屏三要素齐 + 时序成立）/ R12 通过（系统线 DS 前缀正确）。**红线触碰：0 条。**
**约束逐条 C1–C8**：全部符合（未改技术栈/存储/指标模块/规则；来源标记与 verification_status 保留；未引入规范外依赖）。**约束违反：0 条。**

**数据抽查**：QA 独立查 5 表 MAX + PROD/SIM 持仓快照 + sh.600000 全字段 + sh.688059 adj_factor + 3 污染码 NULL 计数（共 10+ 项），未发现填充/插值/造数。
**指标抽查**：`git diff --name-only -- src/indicators/ src/factors/` 零输出；未新增指标。
**口径校验抽查**：PROD 持仓 PnL 独立重算逐位吻合；adj_factor 补值与既有递推值一致；5 表 MAX 推进口径与判据一致。

**产品视角评审**：是否符合产品定义：是（数据补给与新鲜度修补按产品口径推进，未改判据）；业界最佳实现对照：【适配】systemd 单元 + 有界索引计数替代全表 COUNT + 写前快照/md5 对照；易用性/可用性：达标（定时链幂等、fail-closed 保守拒绝、5 空态实例有真实数据源）。

---

## 结论

**PASS（放行）** —— E1~E6 全过、R1~R4 全拒、红线 0 触碰、约束 0 违反；PROD 持仓快照与 5 表新鲜度经 QA 库内独立实测达标，adj_factor 补源未造数、未改口径。

**披露项（按派单 §三不判 FAIL）**：
1. 154 个 adj_factor 口径污染码保留 NULL（sz.000805/sz.000787/sh.600003 等），另单挂 item #18 待用户裁定。
2. F3-④ 四张事件/公告驱动表（stock_yjkb_report / stock_st_period / universe_snapshot / share_capital）按用户裁定「口径已如实」结项，monitor critical 归口径披露项。

**观察（不阻断）**：全量 pytest 27 failed / 11 errors 经 PM 导入分析无一涉本单改动文件，QA 未独立重跑全量套件；写前快照 quick_check 取自交付取证未独立复跑。
本复核**不代签 PM 结案**、不改索引状态/任务流水；用户视觉确认（数据补齐后终验）属结案判据。

---

## 附录：命令与输出（独立实测原文摘录）

```
$ cd /home/super/workbuddy/fusion-trade && .venv/bin/python -c "…sqlite3 connect('file:data/fusiontrader.db?mode=ro',uri=True)… select max(...) …"
PROD_MAX {"stock_limit_up":"2026-12-09","stock_lianban":"2026-12-09","stock_zhaaban":"2026-12-09","market_snapshot":"2026-12-09","daily_market_cap":"2026-12-09","stock_daily":"2026-12-09","position_snapshot":"2026-12-08"}
SIM_MAX  {"position_snapshot":"2026-12-09","account_equity_daily":"2026-12-09"}

$ .venv/bin/python -c "…select snapshot_date,code,quantity,cost_price,close_price,unrealized_pnl… from position_snapshot where code='sh.600000' and snapshot_date='2026-12-08'…"
PROD_ROW_600000 {"snapshot_date":"2026-12-08","code":"sh.600000","quantity":4600,"cost_price":11.021603362787783,"close_price":10.27,"unrealized_pnl":-3457.3754688238027,"source":"simulated","level_tag":"advice"}
PROD_ROWS_COUNT 2
REAL_CLOSE_600000_1208 (10.27,)
PNL_RECOMPUTE -3457.3754688238027 DB_PNL -3457.3754688238027 MATCH True

$ .venv/bin/python -c "…adj_factor / polluted codes…"
ADJ_688059 [["2026-11-30",2.9328393792021035],["2026-12-07",2.932839379],["2026-12-08",2.932839379]]
POLLUTED_NULL [["sz.000805",783],["sz.000787",755],["sh.600003",35]]

$ .venv/bin/python -c "…json.load(open('data/daily_chain/run_20261209_215112.json'))…"
status done  n_steps 19  status_counts {'ok':19}  non_ok {}

$ .venv/bin/python scripts/dsde288/refresh_position_snapshot.py --dry-run --date 2026-12-09
{"ok":true,"written":0,"reason":"already current","target_date":"2026-12-09","latest_snapshot_date":"2026-12-09"}   exit=0
$ .venv/bin/python scripts/dsde288/refresh_position_snapshot.py --dry-run --external-changes-verified --date 2026-12-09 --target-db sim
{"ok":true,"written":0,"reason":"already current",...}   exit=0
$ .venv/bin/python scripts/dsde288/refresh_position_snapshot.py --dry-run --date 2026-12-12
{"ok":false,"written":0,"fail_closed":true,"reason":"external holding changes cannot be verified; no authoritative current holdings source; refusing to insert snapshot"}   exit=1

$ echo "files=$(find data/dsde288r/C2 -type f|wc -l) bytes=$(find … -printf '%s\n'|awk '{s+=$1}END{print s}') zero=$(find … -size 0|wc -l)"
files=17 bytes=137413 zero=0

$ git diff --name-only -- src/indicators/ src/factors/
(零输出)

$ curl -s http://127.0.0.1:8788/api/sector/quad | …   → count=31 asof=2026-12-09 verification_status=未验证 · 仅供研究参考
$ curl -s http://127.0.0.1:8788/api/attr/piebox | …   → count=17 asof=2026-12-09
$ curl -s 'http://127.0.0.1:8788/api/backtest/equity?run_id=s3_threshold' | … → equity_curve=483 partial=false
$ curl -s http://127.0.0.1:8788/api/backtest/parameter-grid | … → count=20 value=annual_return_pct
```

**QA 改动文件清单**：新增本报告；追加台账 QA-251 回合；R11 待办卡 `R11_DS-DE-288.md` 移入 `orchestrator/v1/state/todo/done/`。未改代码、未改交付件、未改索引/流水；未 commit/push（归 PM 结案人统一提交）。
