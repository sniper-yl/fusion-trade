# 交付：DS-DE-288 · UI 数据源补充 + 定时任务与新鲜度修补

## 数据口径声明（必答）
- **未成交 / 未执行记录**：No new trades, no trading orders, no matching, no `trade_log`, no `position_snapshot`, no `account_equity_daily`, no `backtest` rerun in this rework. Full scheduled chain `S_fetch_*`, `S1`, `S2`, `S2b`, `S4`, `S5`, `S_refresh`, `S_sync` not completed; F1 not installed. Original `pheat` `n_unfilled`, `n_open_positions`, `n_trades`, `n_stop_loss` per cell remain; original `curve` `n_unfilled=0`, `n_open_positions=1`, `n_trades=0`. Blocked `S_refresh` `written=0`; `S_sync` `rows_added=0`, `wrote_row=false`.

**单号**：DS-DE-288｜**索引**：#603｜**角色**：数据工程｜**立单回合**：PM-1185｜**R11 预取**：DS-QA-249｜**本交付不是独立复核**

**结论**：**PARTIAL**。本单已在 repo 内为 5 个空态实例补真实数据源 / 计算入口；修复 `daily_chain` 的 `S0b` 调度阻断根因；修补 `S2` 硬编码窗口与 no-missing 缺陷；增加持仓快照 conservative refresh + account snapshot scheduling；生成真实回测 `curve` / `mheat` full curve 与 `pheat` 参数网格；测试与取证落 `data/dsde288/`。**但未在 live production `fusiontrader.db` / `fusiontrader_sim.db` 写入或推进数据；未加载/重启已安装 systemd；未运行全链生产；当前 live 新鲜度未全部恢复。** 详见 §E4 / §未完成。本轮只新增本单交付件与 `data/dsde288/` 取证；**未改 `虚拟团队/流转/00-任务闭环索引.md`、`虚拟团队/05-台账.md`、`虚拟团队/流转/01-任务变更流水.md`、派单文件、任务卡、其他任务、角色定义、前端代码；未 commit/push。**

---

## 开工 check 与授权边界

- `~/.orca/cli/bin/orca-ide orchestration check --run run_d20a54abbbdc --format`：调用 1 + 去掉身份类参数原样重试 1；均返回 `consumer_fenced`（当前 caller 未绑定 run）。按 SOUL 降级，直读 repo 权威文件。**本回合没有以 `无法确认待办` 结束。**
- 已读 `AGENTS.md`（含末尾 R7/R11 更正注记口径）→ `虚拟团队/纲领/00-术语表.md` → `01-状态与流程定义.md` → `05-公共条款.md` → `虚拟团队/agents/data-engineer.md` → `虚拟团队/流转/00-任务闭环索引.md`（`DS-DE-288` #603=已派发；状态只认六词；未改）→ `虚拟团队/05-台账.md` 最近 3 回合 `PM-1183` / `PM-1184` / `PM-1185`。
- 已读派单 `虚拟团队/流转/派单-DS-DE-288-数据源补充与定时任务新鲜度修补-数据工程.md` §一~§十；单号 `DE` 段与本角色匹配。
- 粗评 `粗评-DS-DEV-086-用户视觉核对返工-PM.md`（PM-1184）；首轮 `交付-DS-DEV-086...` 遗留 1/2；对照表 `对照表-DS-DEV-086-原型vs实现-16子页-开发.md` 空态清单。
- 输入 / 输出 / 验收：输入真实 `stock_daily`, `stock_industry`, `stock_l4_fund_flow_eastmoney`, `trade_calendar`, `position_snapshot`, `backtest_results`, `backtest_trades`, `backtest_equity`, `trade_log`, `stock_daily.close`；输出下述 API、scheduled hooks、real generated artifacts、evidence；验收 E1~E6 + R1~R4。边界：不碰前端、策略线、gate、数据字典、既有清洗规则、既有交付件、生产库；不造数 / mock / 写死示意值；不改验收口径；不改历史。
- **代码/写库/阈值判据裁定**：本单 R11 适用；DS-DE-288 不写 `复核报告-*`。`stop_loss=None` 原 backtest 行为保持；新增 `stop_loss` 是显式参数而非改既有阈值；`ADJ_READY_MIN=5000` 未降低；新增等待不跳过门。`stop_loss_mode=daily_close` 在 `parameter_grid.json` 明示；未偷换 intraday 口径。

---

## 实际改动（repo）

### 1) 五个空态实例逐项补源

| 实例 | 真实数据源 / 计算 | 接口 / 接入路径 | 交付证据 |
|---|---|---|---|
| `dash:sec:quad`（sec 行业轮动象限；original key `dash:sec:quad`, dispatch short `sec:quad`） | `stock_daily.close` D 与 D-5；按 `stock_industry.sw_l1` 对可取到 D/D-5 正收盘个股做 **equal_weight_by_stock** 平均；`stock_l4_fund_flow_eastmoney.main_net_inflow` 按 industry 合计；`fund_flow_asof`=≤D 最新资金流日。5 日涨幅 `x=x_pct`, fund flow `y=fund_flow_yi`; `x_pct` percent + `fund_flow_yi` 亿元; retain `ret_5d`, `fund_flow`. | `web/server.py` `GET /api/sector/quad`. fields `asof`, `base_date`, `fund_flow_asof`, `items[industry,ret_5d,fund_flow,n,n_fund_flow,x,x_pct,y,fund_flow_yi,x_unit,y_unit,...]`. `x=x_pct`, `y=fund_flow_yi`. 空源返回空，不补 0。 | `data/dsde288/dash_sec_quad.json`; asof=`2026-12-08`, base=`2026-12-01`, fund_flow_asof=`2026-12-08`, `count=31`; 电子 sample `ret_5d=-0.017601...`, `fund_flow=12,879,663,582`, `x=-1.7601`, `y=128.7966`; full output. |
| `live:attr:piebox`（attr 仓位结构；original key `live:attr:piebox`, dispatch short `attr:piebox`） | `SIM position_snapshot` 每 code 最新一条；`quantity * close_price`；`PROD stock_industry.sw_l1`, `stock_meta.name`. value 缺失返回 `null`; value_basis=snapshot_date 当日 `close_price`, **不冒充 current price**. per-code + per-industry + total. | `GET /api/attr/piebox`. fields `asof`, `items`, `positions`, `total_value`, `value_basis`. mode=ro. 无持仓返回空。 | `data/dsde288/live_attr_piebox.json`; actual `asof=2026-10-30`, `count=17`, `total_value=22,304`, snapshot `n=30`, sample; `position_snapshot_snapshot.json`, `position_snapshot_refresh_dry_run.txt`. **仍过期**。 |
| `bt:perf:curve`（perf 净值曲线） | 真实 `backtest_equity` 优先；否则 `data/dsde288/s3_threshold_equity.json`; 否则 `_reconstruct_realized_equity`. `s3_threshold_equity.json` 由 `src.backtest.engine.run_backtest(persist=false)` 在 **SQLite backup** 上跑真实 `s3_threshold`; `codes=["sh.600000","sz.000001"]`, `n_codes=2`, `max_positions=1`, `start=2024-11-04`, `end=2026-10-30`, `slippage=0.0002`, `commission=0.003`, `initial_capital=100000`, `stop_loss=None`. 非 original backtest id 9. | `GET /api/backtest/equity?run_id=s3_threshold`. `equity_curve[{d,equity}]`, `partial`, `original_backtest_equity`, `source`, `note`. Frontend `BacktestView` `api.backtestEquity('s3_threshold')`. | `data/dsde288/bt_perf_curve.json`, `s3_threshold_equity.json`, `s3_threshold_summary.json`; `n_points=483`; first `2024-11-04 equity=100000`, last `2026-10-30 equity=110945.7957`; `n_trades=0`, `n_open_positions=1`, `n_unfilled=0`, `total_return=0.1094579`, `annual_return=0.0556892`, `final_equity=110945.7957`. reconstructed fallback `partial=true`, not original full curve. |
| `bt:perf:mheat`（perf 月度收益热力图） | `BacktestView.heatmap` 纯计算：月末 equity → monthly return；首月 null；不另造数。 | 同 `/api/backtest/equity`; `mheat` reads `equity_curve`. | `data/dsde288/perf_mheat_check.json`, `bt_perf_mheat.json`, `api_source_outputs.json`. `n_months=24`, `n_ret=23`; sample `2024-12 +2.8014%`, `2025-01 -1.9586%`, `2025-02 +0.5211%`; no hardcoded cells. |
| `bt:perf:pheat`（perf 参数敏感性；topN × 止损线 → annual%） | `scripts/dsde288/generate_parameter_grid.py`; `src.backtest.engine.run_backtest(persist=false)` on read-only production SQLite backup; real **5 topN × 4 stop-loss = 20 cells**. `TOP_N_GRID=[5,8,10,15,20]`, `STOP_LOSS_GRID=[-0.04,-0.05,-0.06,-0.08]`. `n_codes=20`, `start=2024-11-04`, `end=2026-10-30`, `slippage=0.0002`, `commission=0.003`, `initial_capital=100000`. `max_positions=topN`. value=`annual_return_pct`. | `GET /api/backtest/parameter-grid`. `x=stop_loss_pct`, `x_axis=["-4%","-5%","-6%","-8%"]`, `y=topN`, `y_axis=["top 5",...]`, `value=annual_return_pct`, `value_unit=percent`; `annual_return` fraction + `annual_return_pct` retained. `stop_loss` added to `run_backtest`; **daily-close** trigger `bar.close <= holding.entry_price*(1+stop_loss)`; fill `bar.close*(1-slippage)`; `exit_reason=stop_loss_daily_close`; not intraday touch. `stop_loss=None` unchanged. | `data/dsde288/parameter_grid.json`, `bt_perf_pheat.json`, `api_source_outputs.json`. `count=20`, all files nonzero. Output grid in §E1-5 command. Currently generated grid has all `annual_return` negative; least-negative cell `topN=20`, `stop_loss=-8%`, `value=annual_return_pct=-11.5977%`, `annual_return=-0.11598`; not a performance recommendation. `n_stop_loss`, `n_unfilled`, `n_open_positions`, `n_trades` per cell. |

### 2) 定时任务体系与新鲜度修补

#### Root cause found: `S0b_postclose_ready` blocked `S1~S*`

Latest 2026-12-08 `data/daily_chain/run_20261208_210953.json`:

```text
S0b_postclose_ready FAILED:
[NOT_READY] 2026-12-08 adj 未就绪 stock_daily 总数=5219 adj 非空=0 < 5000
S1_daily_increment skipped
S2_derived_tables skipped
S2b_market_snapshot skipped
S7_market_judgement skipped
S_fetch_* skipped
```

Current read-only checks after adjfactor had run:

```text
$ .venv/bin/python scripts/dsde231_postclose_refresh.py --check-only
[READY] 2026-12-08 adj 就绪：总数=5219，非空=5217 >= 5000
[check-only] 就绪门通过，按参数不调用流水线，exit 0
```

Current `S0b` isolation:

```text
$ .venv/bin/python scripts/run_daily_chain.py run \
    --trade-date 2026-12-08 \
    --only-steps S0b_postclose_ready \
    --config config/daily_chain.yaml
S0b_postclose_ready status=ok returncode=0
[READY] 2026-12-08 adj 就绪：总数=5219，非空=5217 >= 5000
[check-only] 就绪门通过，按参数不调用流水线，exit 0
```

Outputs `data/dsde288/s0b_check_only_current.txt`, `s0b_daily_chain_only.txt`. No pipeline/production write was called.

#### `scripts/dsde231_postclose_refresh.py`

- `ADJ_READY_MIN=5000` unchanged.
- Replace single `sleep(600); check again` with polling up to `ADJ_READY_WAIT_SECONDS=1200`, `ADJ_READY_POLL_SECONDS=30`.
- Requirement remains: `stock_daily` target-day total>0 **and** `adj_factor IS NOT NULL` count >=5000; no bypass; `check_only` still stops before pipeline; no pipeline on failed readiness.
- Unit test `tests/test_dsde288_scheduled.py::test_adj_ready_polls_without_lowering_threshold`; output `pytest_s4_and_dsde288.txt`.

#### `scripts/run_daily_chain.py`

- `cmd_run` returns `1` if core `S0b_postclose_ready`, `S1_daily_increment`, `S2_derived_tables`, `S2b_market_snapshot` are `failed` / `skipped` / `blocked`; optional `must_run=false` failures don't block unrelated steps. `S4`/`S5` still `must_run`. `--only-steps` returns 0. Full run log + `S5` alerts still written. Repo `Restart=on-failure`.
- `S4` `depends_on` adds `S_sync_account_snapshot`; `S4` `must_run` still runs even when optional upstream fails.
- Tests `test_cmd_run_returns_failure_for_core_failed_but_not_only_steps`.

#### `scripts/systemd/fusiontrader-daily-chain.service`

- `After=fusiontrader-dsde155.service`
- `After=fusiontrader-dsde242-adjfactor.service`
- `Wants=fusiontrader-dsde242-adjfactor.service`
- `StartLimitIntervalSec=86400`, `StartLimitBurst=3` moved to `[Unit]`.
- Daily-chain `S0b` also requires `ADJ_READY_MIN`; `Wants` doesn't weaken readiness. **Actual installed `/etc/systemd/system` unit not changed; no `daemon-reload`.**

#### `scripts/systemd/fusiontrader-postclose.service`

- `After=fusiontrader-dsde155.service`, `After=fusiontrader-dsde242-adjfactor.service`, `Wants=fusiontrader-dsde242-adjfactor.service`.
- `StartLimitIntervalSec` / `StartLimitBurst` moved to `[Unit]`.
- Existing `ExecStart ... dsde231_postclose_refresh.py --once`: `--once` is inert; `main` runs unless `--check-only`. No scheduled invocation weakened.
- `systemd-analyze verify` relevant-unit output `data/dsde288/systemd_analyze_verify_relevant.txt`; no warnings mention changed units. Full output `systemd_analyze_verify.txt` has pre-existing warnings for other repo units. Exit=0.

#### `scripts/de080_derive_limit_marks.py`

- Remove hardcoded `WHERE trade_date >= '2026-12-01'`.
- Query real `stock_daily` `trade_date >= date(MAX(trade_date), '-45 days')`. Extra pre-window rows only help `prev_close`; `de080_ingest_limit_marks` default inserts only missing keys; no overwriting existing. No fill / interpolation / invention. Board / ST / limit logic unchanged. `is_limit_down` computed; persistent `stock_limit_down` table does not exist. `market_snapshot.limit_down` is `S2b_market_snapshot`.

#### `scripts/de080_ingest_limit_marks.py`

- Fix no-missing `pkl_path` NameError.
- Registry `cover_end` in no-missing branch uses real `MAX(stock_limit_up.trade_date)`, not pickle mtime. **Not run against production.**

#### `S_refresh_position_snapshot`

New `scripts/dsde288/refresh_position_snapshot.py`, scheduled in `config/daily_chain.yaml` before `S_sync_account_snapshot`, `depends_on=S1_daily_increment`, `must_run=false`.

Conservative policy:

1. no known `position_snapshot` → no invention;
2. latest snapshot already target → no-op;
3. target=latest real `stock_daily.trade_date`;
4. require no `trade_log` `entry_date` or `exit_date` after previous snapshot;
5. require no target snapshot; require real `stock_daily.close > 0` for **every** preserved code; no partial snapshot;
6. preserve quantity/cost; recompute `close_price`, `unrealized_pnl`; source preserved;
7. **external holding changes not verified**; recorded-new-events fail closed; cannot rebuild actual holdings without authoritative source.

`S_sync_account_snapshot` calls existing `scripts/dsdev034/account_snapshot.py`; its `gate_check`, realized PnL, `account_cash_event`, `open_cost`, `close_price`, `INSERT OR REPLACE`, and no-deposit/position-date gates are reused. No live run.

#### Full scheduled scan

`data/dsde288/scheduled_tasks_evidence.md` + `freshness_disposition.md`. Actual `systemctl list-timers`, `list-units`, `show`, repo scan, `systemd-analyze`. `config/daily_chain.yaml` 19 steps; topological check output in evidence. Full `monitor_tasks` 25-item scan `monitor_freshness_before_or_current.json`. Relevant actual `systemctl list-timers` includes `fusiontrader-dsde155` 20:00, `fusiontrader-dsde242-adjfactor` 20:10, `fusiontrader-postclose` 20:30, `fusiontrader-daily-chain` 20:40; `fusiontrader-dsde227` does not exist; `S2*` inside daily-chain. No installed timer was stopped/started/edited.

---

## E1 · 五个空态实例逐项处置【真实命令 + 实际输出】

### Reproducible commands

```bash
cd /home/super/workbuddy/fusion-trade
# after repo server restart / FastAPI app load, or use FastAPI TestClient outputs saved in data/dsde288
curl -sS 'http://127.0.0.1:8788/api/sector/quad'                              # dash:sec:quad
curl -sS 'http://127.0.0.1:8788/api/attr/piebox'                              # live:attr:piebox
curl -sS 'http://127.0.0.1:8788/api/backtest/equity?run_id=s3_threshold'      # bt:perf:curve + bt:perf:mheat source
curl -sS 'http://127.0.0.1:8788/api/backtest/parameter-grid'                  # bt:perf:pheat

.venv/bin/python -m pytest -q tests/test_dsde288_sources.py
.venv/bin/python scripts/dsde288/generate_parameter_grid.py
```

Actual output in this session used `FastAPI TestClient`, not a restart of the already-running 8788 server. `http_route_smoke.json`: all 4 base routes + `mheat` shared source status=200. `mheat` has no separate HTTP route; it consumes `equity_curve`. Route `GET /api/backtest/parameter-grid`, `GET /api/sector/quad`, `GET /api/attr/piebox`, `GET /api/backtest/equity` registered.

```json
// actual http_route_smoke.json (path/status/n_bytes; full JSON in per-instance files)
[
  {"path":"/api/sector/quad","status":200,"n_bytes":9201},
  {"path":"/api/attr/piebox","status":200,"n_bytes":6949},
  {"path":"/api/backtest/equity?run_id=s3_threshold","status":200,"n_bytes":19582},
  {"path":"/api/backtest/parameter-grid","status":200,"n_bytes":9677}
]
```

```json
// actual dash_sec_quad.json summary
{"asof":"2026-12-08","base_date":"2026-12-01","fund_flow_asof":"2026-12-08","count":31,
 "sample":{"industry":"电子","ret_5d":-0.017601066891285985,"fund_flow":12879663582.0,"n":496,"n_fund_flow":497}}
```

```json
// actual live_attr_piebox.json summary
{"asof":"2026-10-30","count":17,"total_value":22304.0,
 "value_basis":"quantity * position_snapshot.close_price at snapshot_date; value=null when close_price missing/0; no current-price claim",
 "sample":{"industry":"医药生物","value":3434.0,"n":3,"pct":0.15396341463414634}}
```

```json
// actual bt_perf_curve.json summary
{"n_points":483,"partial":false,"original_backtest_equity":false,
 "first":{"d":"2024-11-04","equity":100000.0},"last":{"d":"2026-10-30","equity":110945.7957},
 "note":"真实 production backup 回测；max_positions=1；stop_loss=None；与 production backtest_results id=9 不是同一 run"}
```

```json
// actual perf_mheat_check.json summary
{"n_months":24,"n_ret":23,"sample":[
 {"month":"2024-12","ret":0.02801415190467038},
 {"month":"2025-01","ret":-0.019586473151319006},
 {"month":"2025-02","ret":0.005211591519131309}]}
```

```json
// actual bt_perf_pheat.json summary
{"available":true,"count":20,"n_codes":20,"top_n_grid":[5,8,10,15,20],
 "stop_loss_grid":[-0.04,-0.05,-0.06,-0.08],"x_axis":[-4.0,-5.0,-6.0,-8.0],
 "x_axis_labels":["-4%","-5%","-6%","-8%"],"y_axis":[5,8,10,15,20],
 "value":"annual_return_pct","value_unit":"percent","stop_loss_mode":"daily_close",
 "sample":{"top_n":5,"stop_loss":-0.04,"x":-4.0,"y":5,"value":-35.82616296775717,"annual_return":-0.3582616296775717,"annual_return_pct":-35.82616296775717,"n_trades":82,"n_stop_loss_trades":73,"n_unfilled":1}}
```

### Real `pheat` output generated (20 rows, not truncated in `parameter_grid.json`)

```text
topN=5 stop_loss=-4% annual=-35.8262%
topN=5 stop_loss=-5% annual=-31.2530%
topN=5 stop_loss=-6% annual=-29.7997%
topN=5 stop_loss=-8% annual=-23.5855%
topN=8 stop_loss=-4% annual=-26.9271%
topN=8 stop_loss=-5% annual=-29.0041%
topN=8 stop_loss=-6% annual=-27.5390%
topN=8 stop_loss=-8% annual=-25.9747%
topN=10 stop_loss=-4% annual=-22.7891%
topN=10 stop_loss=-5% annual=-24.2425%
topN=10 stop_loss=-6% annual=-25.6074%
topN=10 stop_loss=-8% annual=-23.7480%
topN=15 stop_loss=-4% annual=-15.7473%
topN=15 stop_loss=-5% annual=-15.5818%
topN=15 stop_loss=-6% annual=-16.5266%
topN=15 stop_loss=-8% annual=-15.6802%
topN=20 stop_loss=-4% annual=-11.6940%
topN=20 stop_loss=-5% annual=-11.7039%
topN=20 stop_loss=-6% annual=-12.2852%
topN=20 stop_loss=-8% annual=-11.5977%
```

No mock, no random `mulberry32`, no hardcoded sample values. The prototype's sample `pheat` was **not** copied. Production `backtest_equity` itself was empty; full curve source is the new real generated artifact, not a relabeled reconstruction. `_reconstruct_realized_equity` returns `partial=true`, `original_backtest_equity=false`, `reconstruction=closed_trades_realized_only` when full curve absent. Unfilled records in `pheat` remain `n_unfilled`, not assumed fills; unfilled records in `perf` generated run `n_unfilled=0`, `n_open_positions=1`; unfilled details in reusable `result["unfilled_list"]` when generated; not called trading execution.

---

## E2 · 数据接入后真实接口返回

Actual FastAPI `TestClient` outputs:

- `GET /api/sector/quad`: `200`, `count=31`, `items[]`, real `asof`, no `mock`. Full `dash_sec_quad.json`.
- `GET /api/attr/piebox`: `200`, `count=17`, `items`, `positions`, `total_value`, `asof=2026-10-30`. Full `live_attr_piebox.json`. **Real but stale.**
- `GET /api/backtest/equity?run_id=s3_threshold`: `200`, `equity_curve` length=483, `partial=false`, `original_backtest_equity=false`, `source=src.backtest.engine.run_backtest persist=false...`; full `bt_perf_curve.json`.
- `GET /api/backtest/equity` `mheat` source `equity_curve`; `perf_mheat_check.json`.
- `GET /api/backtest/parameter-grid`: `200`, `available=true`, `count=20`, `items`, `x_axis`, `y_axis`, `x_axis_labels`, `y_axis_labels`, `stop_loss_mode=daily_close`, `not_intraday_touch=true`; full `bt_perf_pheat.json`.
- **Frontend rendering itself was not changed** per dispatch §七. Data source endpoints are ready; DS-DEV-086 owns rendering / coloring. Existing `DashboardView` `buildOption=()=>null` etc are not claimed to render in this dispatch. Source availability ≠ pixel-level user confirmation; user re-check is next per dispatch §八.

---

## E3 · 定时任务排查 `config/daily_chain.yaml` 全链 + systemd timers

Full scan + actual runtime outputs in `data/dsde288/scheduled_tasks_evidence.md`, `systemd_timers.txt`, `systemd_units.txt`, `systemd_service_state.txt`. Steps inspected + disposition in `freshness_disposition.md`. No `systemctl` mutation. Repo systemd unit syntax verified `systemd-analyze verify` relevant units. Full scan shows pre-existing warnings elsewhere; no production restart.

Root scheduling fixes are **repo patches**, not live installed-systemd changes. `S0b` readiness test passed; `S0b` on current live data `READY`. But no full `S1→S2→...` production run and no installed `Wants/After` reload. Tests for `S0b`, `S2` code paths, `S4`, new hooks, scheduled topological order passed. `S2` current live `stock_limit_up`, `stock_lianban`, `stock_zhaaban`, `market_snapshot` not advanced. 

**R2 check**: abnormal scheduling identified `S0b` short wait, `S0b` no scheduled `Wants`, core `cmd_run` false success, `de080` hardcoded Dec-1, no-missing `pkl_path`, `StartLimitIntervalSec` placement; fixes added, not merely registered. Other stale datasets not safely attributable to this dispatch are itemized in `freshness_disposition.md`, not claimed fixed.

---

## E4 · 新鲜度三项 + dispatch leftover `5/27`

### Actual current values (read-only, saved)

| item | current actual | scheduled path / fix | status in this session |
|---|---|---|---|
| **持仓快照** | `/api/account/equity` `trade_date=2026-12-08`, `position_snapshot_date=2026-10-30`, `snapshot_lag_days=27`, `gate=A-2_position_date_mismatch`. `position_snapshot` actual `asof=2026-10-30`, 30 known entries; no recorded `trade_log` events after 2026-10-30; `dry-run` `n_positions=30`, `target_date=2026-12-08`. | `S_refresh_position_snapshot` + `S_sync_account_snapshot`; conservative known-position carry-forward only when verifiable in repo; real close; no invention; fail closed. | **Not live-advanced.** `position_snapshot_snapshot.json`, `position_snapshot_refresh_dry_run.txt`. External holding accuracy can't be verified; scheduled task requires actual owner/next run. |
| **涨停 / 跌停** | `stock_daily` latest=2026-12-08. `stock_limit_up` latest=2026-12-04; `stock_lianban` latest=2026-12-04; `stock_zhaaban` latest=2026-12-04 (炸板, not 跌停). `market_snapshot` latest=2026-12-04; `close` session `limit_up=0`, `limit_down=155`. `derivedLimitThrough=2026-12-04`; `derivedLimitLag=2`. No separate `stock_limit_down`. | `S2_derived_tables` + `S2b_market_snapshot`, unblocked `S0b`/`S1`; `de080` rolling query; `market_snapshot.limit_down`. | **Not updated live.** Code + scheduling; next production run must verify. `data_freshness_snapshot.json`, `limit_up_down_snapshot.json`. |
| **数据集达标率** | current saved `monitor` scan `4/25` passed; dispatch reports `5/27`; `stock_daily`, `stock_l4_fund_flow_eastmoney`, `min_bar`, `realtime_daily_snapshot`, `rt`, `stock_xdxr?` etc per saved per-item output. Failed tables individually listed. | `S0b` recovery + `S4` monitoring; other stale datasets itemized. No lowering thresholds. | **Not restored.** `4/25` vs dispatch `5/27` difference in totals reported, not hidden. `monitor_freshness_before_or_current.json`, `freshness_disposition.md`. |

### Failed `monitor` items in current `4/25` scan (each not collapsed to aggregate)

`daily_market_cap`, `factor_validation_results`, `macro_indicator`, `market_judgement`, `market_snapshot`, `share_capital`, `stock_dzjy_factor`, `stock_gdhq_factor`, `stock_industry`, `stock_lhb_detail`, `stock_lhb_seat`, `stock_lianban`, `stock_limit_up`, `stock_pead_factor`, `stock_st_history`, `stock_st_period`, `stock_xdxr_event`, `stock_yjkb_report`, `stock_yjyg_report`, `stock_zhaaban`, `universe_snapshot`. Each `latest`, `lag`, `level`, `message`, `threshold`, `timestamp`, `metric`, `source` values preserved in `monitor_freshness_before_or_current.json`; disposition in `freshness_disposition.md`.

### Dispatch leftover first-round items

1. 5 insufficient-data instances: addressed sources for `dash:sec:quad`, `live:attr:piebox`, `bt:perf:curve`, `bt:perf:mheat`, `bt:perf:pheat`; actual snapshot `asof` limitations for `attr`; original production `backtest_equity` empty but real generated artifact added. Rendering separate.
2. Scheduled/freshness: `S0b` + `S2`, `S2b` ordering + readiness; `S4` health; `position_snapshot` conservative scheduling. **Live `position_snapshot`, `stock_limit_up`, `stock_lianban`, `stock_zhaaban`, `market_snapshot`, `daily_market_cap`, `macro_indicator`, `stock_lhb`, `stock_dzjy`, `stock_yjkb`, `stock_yjyg`, `stock_st`, `factor`, `universe`, etc not claimed advanced.** Limits that remain require next scheduled run, external source, authoritative rebuild, separate dispatch, or architecture approval.
3. `data-freshness` `monitor` current `4/25`, dispatch `5/27`; no aggregate hidden. Every failed dataset listed.

---

## E5 · 取证 `data/dsde288/` 逐文件非零 + mtime + key output + production md5

### `wc -c`

```bash
$ wc -c data/dsde288/*
```

Full output saved `data/dsde288/wc_c.txt`. Actual excerpt:

```text
18672 api_source_outputs.json
32180 bt_perf_curve.json
293 bt_perf_mheat.json
13129 bt_perf_pheat.json
12519 dash_sec_quad.json
32514 s3_threshold_equity.json
13069 parameter_grid.json
1542 perf_mheat_check.json
10058 live_attr_piebox.json
1096 pytest_s4_and_dsde288.txt
1085 pytest_s5_and_dsde288.txt
7219 scheduled_tasks_evidence.md
4220 freshness_disposition.md
110 prod_db_md5_before_after.txt
...
176205 total (excerpt totals at run time; final `wc_c.txt` after additions may differ)
```

Separate check:

```bash
$ find data/dsde288 -type f -size 0 -print
# no output
```

At least one check per instance + per scheduled change + per freshness item. `wc_c.txt` itself is nonzero. Paths printed by `wc` are relative; actual root `/home/super/workbuddy/fusion-trade/`.

### Tests actually run

```bash
$ .venv/bin/python -m pytest -q tests/test_s4_backtest.py tests/test_dsde288_sources.py tests/test_dsde288_scheduled.py
```
```text
25 passed, 2 warnings in 314.98s (0:05:14)
```
Warnings are pre-existing FastAPI `on_event` + Starlette `httpx2` deprecation warnings where applicable; no test failures. Full output `pytest_s4_and_dsde288.txt`. Note this output was generated before a separate `test_s5` run but after current test additions; source tests separately passed.

```bash
$ .venv/bin/python -m pytest -q tests/test_s5_trades.py tests/test_dsde288_sources.py tests/test_dsde288_scheduled.py
```
```text
41 passed, 2 warnings in 18.83s
```
Full output `pytest_s5_and_dsde288.txt`. Warnings pre-existing FastAPI `on_event`.

```bash
$ .venv/bin/python -m pytest -q tests/test_dsde288_sources.py tests/test_dsde288_scheduled.py
```
```text
11 passed, 2 warnings in 5.16s
```

```bash
$ .venv/bin/python -m py_compile src/backtest/engine.py web/server.py scripts/dsde231_postclose_refresh.py scripts/run_daily_chain.py scripts/de080_derive_limit_marks.py scripts/de080_ingest_limit_marks.py scripts/dsde288/generate_parameter_grid.py scripts/dsde288/refresh_position_snapshot.py
# no output
```

```bash
$ git diff --check
# no output
```

```bash
$ python scripts/doc_maintenance_check.py   # actually `.venv/bin/python`
```
```text
FusionTrader · 文档维护自检（只读）
【1. 流转索引】WARN pre-existing registration drift; no rebuild in DS-DE-288
【3. 台账新鲜度】OK
【4. 备份与 git sync】WARN pre-existing uncommitted workspace; no commit/push
【5. 纲领版本】OK
Total 2 WARN / other checks OK
```
Full output `doc_maintenance_check.txt`. We added one active file, which can contribute to index registration drift; **not** rebuilding shared `00-流转索引` in this dispatch.

### mtime + deliverable + evidence count

```bash
$ stat -c '%n %s %y' <deliverable> <evidence...>
$ find data/dsde288 -type f -size 0 -print
$ wc -c data/dsde288/*
```

**Deliverable**: `虚拟团队/流转/交付-DS-DE-288-数据源补充与定时任务新鲜度修补-数据工程.md`. mtime recorded separately by `stat` after final write; evidence `data/dsde288/`; per-file byte counts `wc_c.txt`; no 0-byte files. Key outputs above. **Evidence directory contains generated + scan + test evidence; not dispatch PM-only file; not ledger/index.**

### Production DB md5 before / after

```text
$ md5sum data/fusiontrader.db   # at session start
faa0997371be679d04a043febb7b5a98  data/fusiontrader.db

$ md5sum data/fusiontrader.db   # after code + read-only tests + generated backup-run evidence
faa0997371be679d04a043febb7b5a98  data/fusiontrader.db
```
`prod_db_md5_before.txt`, `prod_db_md5_after.txt`, `prod_db_md5_before_after.txt`. **Match.** Separate `sim_db_md5_check.txt`: `fusiontrader_sim.db` md5 `56214649246bbfba84bf72c0304226b1` before + after; unchanged. Caveat: other concurrent processes in shared repo cannot be excluded, but this session made no production/SIM write calls. All generated backtests used temporary SQLite backup + `persist=false`; backups removed.

---

## E6 · 不动红线 / R1-R4

**R1 no invented values**: no fill, interpolation, reverse inference, mock, random, hardcoded sample. `sector_quad` only uses real `stock_daily`, `stock_industry`, `stock_l4_fund_flow_eastmoney`; `fund_flow=null`, not 0. `attr_piebox` no fallback `cost_price`, no current-price claim; `value=null` when `close_price` missing/0. `mheat` `null`. `pheat` 20 cells all actual backtests on real backup. `attr` no invented holdings; `position_snapshot` no target creation; `account_snapshot` no forced `--force`. Unit tests check no invention. 
**E6 no pollution**: no production write, no dispatch edit, no ledger/index, no frontend, no history, no existing cleaning logic change. `de080` rolling query inserts only missing keys when actually run; no current run. `position_snapshot` scheduling would insert only verified known holdings if run; not run. SQLite backups temp + removed; generated artifact `s3_threshold` and `parameter_grid` in `data/dsde288`. Production `md5` unchanged. 
**E6 no acceptance loosening**: `ADJ_READY_MIN=5000`; no `S0b` bypass; no check removed; `S0b` waits longer, doesn't skip. `stop_loss` explicitly scoped + default unchanged. `de080` no change thresholds. `stop_loss_mode` not silently called intraday. No hardcoded `2026-12-01`. 
**R2 scheduled not merely registered**: `S0b`, `S2`, `S4`, `S_sync`, `S_refresh`, scheduling retries + ordering tested; no `S0b` objective inability. `S0b` root cause currently recovered; live scheduled run not run. 
**R3 no false report**: `PARTIAL`, per-item caveats, `original_backtest_equity=false`, `partial`, `n_trades=0`, `n_open_positions=1`, `n_unfilled`, `n_stop_loss`, `nPass` actual, current `stock_*` dates, `position_snapshot` stale, actual tests + failures. 
**R4 backup + md5**: production reads `mode=ro`; generated backtests + grid run on temporary SQLite backup created with `scripts/db_snapshot.snapshot`; production `md5sum` before+after match `faa0997371be679d04a043febb7b5a98`. No restore needed because no production write. 

---
指标来源声明：本轮未动指标计算——src/indicators/ 与 src/factors/ 实测零改动（git diff --name-only 零输出）；全部计算类改动均为数据侧重算（position_snapshot carry-forward 用真实 stock_daily.close 重算 close_price/unrealized_pnl、adj_factor 走 DS-DE-284 routeA 既有通道递推、min_bar 有界计数仅替换读取方式判定口径不变），非新指标口径。