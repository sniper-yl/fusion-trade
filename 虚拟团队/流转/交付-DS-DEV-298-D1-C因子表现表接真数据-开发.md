# 交付：DS-DEV-298 · D1-C 因子表现表接真数据

## 任务对应
- 派单：`/home/super/workbuddy/fusion-trade/虚拟团队/流转/派单-DS-DEV-298-D1-C因子表现表接真数据-开发.md`
- 工作区：`/home/super/orca/workspaces/fusion-trade/hydroid`
- 任务性质：只读前端数据接线；系统线；无 QA 复核（按本任务范围）。
- 线别：系统线。

## 改了什么
1. `web/src/components/WatchView.tsx`
   - 「因子表现」8 列表 `dataSource=[]` → `factorValidationResults`。
   - 接 `/api/panorama`；`api.panorama` 实际 `GET /api/panorama?code=...`，不新增 backend endpoint。
   - `factorCode = state.selectedCode?.trim() || first watchlist code`；优先用户当前选中股票；无选中时仅在已有 watchlist 中选首个；不虚构代码。
   - `rawFactorValidationResults = panoramaData?.factor_validation_results ?? panoramaData?.factors ?? []`。
   - `factor_validation_results` 优先；当前已核实后端实际 emit `factors`（其 SQL source table 为 `factor_validation_results`），因此兼容 `factors`；**未改 backend 增加 key**。
   - array `factor_validation_results` / `factors` 直接渲染；object record 仅做 `{name,value}` 转换；`value`（IC）不显示；空 / 非 array / 非 object → `[]`；加载失败 → `null` → honest empty。
   - `factorName`：`factor` → `name` → `a`；实际 backend `name`=因子；不伪造因子名。
   - `rowKey`：`id` → `factor` → `name` → `a` → `k` → index；不再使用仅 `r.k`。
   - **表头 8 列保留：因子 / 类别 / IC均值 / ICIR / IC>0 占比 / 覆盖率 / 延迟 / 数据源。** 原表头为 `IC>0 占比`，已保持不变；不增删列、没有改其他列。
   - `onRow` click → `detail kind='factor'`，标题 `因子明细 · <因子名>`；表头与点击/抽屉交互结构保留。
   - 明细仅安全显示因子、已放行类别；IC均值 / ICIR = `DSH`；不读取 / 不输出 raw `value`, `ic`, `ic_mean`, `icir`, `icir_mean`, `ic_win_rate`, `ic_pos_rate`, `rankic`, `t_value`, `monotonicity`, `ic_decay` 等研究结论数值；也不泄露 raw `value`/`icir`。
2. **R-C1 字段处理**
   - `IC均值` render `() => DSH`（`—`）。
   - `ICIR` render `() => DSH`（`—`）。
   - `IC>0 占比` render `() => DSH`（`—`）；不读取 `ic_win_rate` / `ic_pos_rate`；不把 backend `passed`, `state`, `gates`, `corr_ok`, `monotonicity`, `ic_decay`, `n_samples`, `cross_section_periods`, `window_end`, `decision_date`, `holding_period`, `turnover_value`, `net`, `ic_recent`, `ic_6m` 冒充已放行显示字段。
   - `类别`：仅当 backend-approved `category` / `factor_category` / `type` / `b` 已提供时显示；当前 backend 不提供 → `—`。
   - `覆盖率`：仅当 backend-approved `coverage` / `coverage_rate` / `coverage_display` / `f` 已提供时显示；不用 `n_samples`, `cross_section_periods`, `min_period_n`, `ic_win_rate` 估算；当前 backend 不提供 → `—`。
   - `延迟`：仅当 backend-approved `lag`, `lag_days`, `delay`, `delay_days`, `stale_trading_days`, `g` 已提供时显示；当前 `/api/panorama` 有 `lag_sessions` 但不是该列的已放行字段，不擅自映射；当前列 `—`。本组件也没有读取 API response 顶层 `lag_sessions` 来填列。
   - `数据源`：仅当 backend-approved `source` / `data_source` / `h` 已提供时显示；当前 backend `factors` row 不提供，`factor_validation_results` raw DB `source` 不在 `/api/panorama` 暴露；当前 `—`。
   - `DSH='—'`；不 mock；不显示 `null/NaN/Infinity`；不把 `null` 转成 `0`。
   - `displayField` 只输出 string / finite number；不输出 object / boolean / bogus `[object Object]`；未填字段 `—`。
   - **仅接因子原始值 + backend-approved verification/validation display 字段；禁止 IC/ICIR 研究结论数值上前台。** `value`, `icir`, `ic`, `ic_mean`, `icir_mean`, `ic_win_rate`, `ic_pos_rate`, `value_display`, `ic_display`, `icir_display`, `ic_positive_display` 等 raw / research numeric fields 均不作为输出来源；未发明 backend-approved 字段名。

## 数据口径声明
- **本轮没有改动数据清洗、填充、采集、数据库或业务逻辑；没有动过数据口径 / 指标计算；** 纯前端展示接线。
- `/api/panorama` `factors` / `factor_validation_results` row shape 以实际后端为准；不新增数据；不填 `—` 以外的估算。
- 因子验证 `value`=IC（R-C1 禁上前台）；`icir`=ICIR（R-C1 禁上前台）；`state`, `window_end`, `passed`, `gates`, `corr_ok`, `monotonicity`, `ic_decay`, `n_samples`, `cross_section_periods`, `min_period_n`, `holding_period`, `source` 等不因为 DB raw schema 存在而自动放行；仅 backend 明确暴露且放行的 display/source/coverage/lag/category 字段可显。
- `IC均值`、`ICIR`、`IC>0 占比` 强制 `—`；`IC均值` 不读 `value` / `ic`；`ICIR` 不读 `icir`；`IC>0 占比` 不读 `ic_win_rate`；无 backend-approved alternate display field 时不渲染数值。
- `类别`, `覆盖率`, `延迟`, `数据源` 当前无已放行 backend value → `—`；不由因子名 / IC / ICIR / passed / window_end / lag_sessions 推断。
- `未验证 · 仅供研究参考`；不新增研究结论；R-C1 优先。

## 指标来源声明
- **本轮未改动指标计算；未改变盘后与实时同步；无指标来源变更。**
- 已核实 `web/server.py::panorama(code)` 从 `factor_validation_results WHERE code=? AND is_latest=1 ORDER BY window_end DESC` 读取原始 `factor` / `ic` / `icir` / `ic_win_rate` 等；服务输出 `factors`：`name`, `value`(IC), `icir`, `state`, `window_end`. R-C1 阻止这些数值上前台。
- `factor_validation_results` schema 中已有字段不等于 `/api/panorama` 已放行；当前不改后端扩大返回或口径。
- 真实只读核验 `sh.600004`：`GET /api/panorama?code=sh.600004` `factors count=23`；rendered factor output 实际包含 `ma_5`, `ma_10`, `ma_20`, `macd_dif`, `rsi_14`, `boll_mid`, `vol_ratio`, `flow_proxy`, `limit_streak` 等因子名；所有当前 unsupported / IC / ICIR cells `—`。
- Browser test verified header `因子 / 类别 / IC均值 / ICIR / IC>0 占比 / 覆盖率 / 延迟 / 数据源`, 8 columns; click `ma_5`; drawer `因子明细 · ma_5`; `IC均值=—`, `ICIR=—`; no raw `value` / `icir` numeric research conclusion shown. Backend raw fields were checked only to verify non-display; source reads no write.
- Rendered check output:
```text
因子表现
滚动 60 日 · 候选池口径
因子	类别	IC均值	ICIR	IC>0 占比	覆盖率	延迟	数据源
ma_5	—	—	—	—	—	—	—
ma_10	—	—	—	—	—	—	—
...
```
- Click output:
```text
因子明细 · ma_5
因子 IC/ICIR/覆盖率等属研究结论指标（R-C1 禁上前台）；前端仅保留列结构，值如实 —。
因子
ma_5
类别
—
IC均值
—
ICIR
—
```
- Separate full rendered test output shows all `ma_5`, `ma_10`, `ma_20`, `ma_60`, `ma_bias_20`, `macd_dif`, `macd_dea`, `macd_hist`, `rsi_14`, `boll_mid`, `boll_upper`, `boll_lower`, `boll_width`, `boll_pctb`, `dollar_volume_proxy`, `amount_ma5`, `amount_ratio`, `vol_ma5`, `vol_ratio`, `flow_proxy`, `limit_up_flag`, `turnover_anomaly`, `limit_streak`; remaining cells `—`.

## 未成交未执行记录
- **未成交未执行记录：无。** 本单不涉及回测、信号、交易执行、订单、撮合、持仓、资金；没有信号触发但未成交 / 未执行的交易；没有“未成交”业务记录要补。
- 因子显示 `—` 不是交易未成交，而是 R-C1 / backend field not provided；不混淆 `未验证`、`未通过`、`暂不可用`、`已验证` 与交易状态。
- No data write；no backend；no production DB; no commit / push；no QA review；no subagent。

## 验证
完整命令、输出、范围见 `data/dsdev298/EVIDENCE.md`；原始共享日志见 `data/dsdev298/npm-ci-output.log`、`build-output.log`、`tsc-output.log`、`test-discovery-output.log`。

- `npm ci`: success; existing audit output 2 moderate / 4 high; no audit fix.
- `npm run build`: success; no type error; Vite build; existing chunk-size warnings only.
- `npx tsc --noEmit`: success; no output.
- `git diff --check`: success; no output.
- No `test` / `lint`; no test/spec files; no ESLint; no QA.
- Scans: no added IC/ICIR numeric output; no raw `value`, `icir`, `ic`, `ic_mean`, `icir_mean`, `ic_win_rate`, `ic_pos_rate`; no `render: () => DSH` replaced with invented value; no `mock`; no backend edit; no `.bak*`; no `web/tmp`; no `D:/`; no credentials; no strategy line; no unrelated workspace; no revert; no sweep; no commit / push.

## 遗留 / 风险
- R-C1 restricts IC/ICIR (and IC>0 research conclusion) numeric output; those cells remain `—`. Requirement does not permit a workaround by rendering `value`, `icir`, `ic_win_rate`, or deriving values.
- Backend-approved `类别`, `覆盖率`, `延迟`, `数据源`, `IC>0 占比`, `IC均值`, `ICIR`, backend `factor_validation_results` top-level key etc. not currently exposed; components show `—`; cannot add backend under this task.
- Current backend sends `factors`, not `factor_validation_results`, while source table is `factor_validation_results`; frontend accepts both response keys without backend change.
- `source` in DB raw `factor_validation_results` is not necessarily `/api/panorama` output; no inference.
- `IC>0 占比` header punctuation matches original repo header and was not renamed.
- `factorCode` falls back to first existing watchlist only when `state.selectedCode` empty; no synthetic code; no data write.
- No independent QA / R11 output; no commit/push per user; no QA review.
- Existing `npm ci` vulnerabilities and Vite chunk warnings; not introduced by this change; not remediated.
- `DSH` cells in unsupported D1-C fields are honest, not “no data collection attempted” claims; source simply does not expose approved fields.

## Scope inclusions
- `web/src/components/WatchView.tsx`
- `web/src/api.ts` if needed—**no change required** for D1-C because `api.panorama(code)` already exists.
- `虚拟团队/流转/交付-DS-DEV-298-D1-C因子表现表接真数据-开发.md`
- `data/dsdev298/**` evidence only

## Scope exclusions
- `web/src/components/DashboardView.tsx` for DS-DEV-298 (shared checks only; not changed by this task)
- backend `web/server.py`; `factor_validation_results` schema; `PanoramaResp` backend contract; no DB; no production data; no `sim_rw`; no `prod_rw`; no `mock`
- `.bak*`; `data/` existing/production; `web/tmp`; `D:/`; credentials; strategy line; unrelated workspace; `.gitignore`; unrelated history/closed reports; unrelated placeholders
- no business-logic changes; no data cleaning/filling; no collection; no instrument changes; no revert; no `git add .` / `git add -A`; no commit; no push; no QA review; no subagents

## Changed files
- `web/src/components/WatchView.tsx`
- `虚拟团队/流转/交付-DS-DEV-298-D1-C因子表现表接真数据-开发.md`
- `data/dsdev298/**` evidence（ignored `data/`; not committed）
- `web/src/api.ts` unchanged for this task (existing `api.panorama`; shared `sectorQuad` from DS-DEV-296/297 not required by D1-C)
- `web/src/components/DashboardView.tsx` not changed by D1-C itself

## Blockers
- No D1-C implementation blocker.
- Fields listed above are not backend-approved / not returned; show `—`; require backend contract expansion in a separately authorized task.
- No IC/ICIR numeric output allowed; do not bypass R-C1.
- No data write; no backend change; no QA review; no commit / push.
