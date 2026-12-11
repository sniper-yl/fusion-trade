# 交付：DS-DEV-296 · D1-A 行业轮动象限接真数据

## 任务对应
- 派单：`/home/super/workbuddy/fusion-trade/虚拟团队/流转/派单-DS-DEV-296-D1-A行业轮动象限接真数据-开发.md`
- 工作区：`/home/super/orca/workspaces/fusion-trade/hydroid`
- 任务性质：只读前端数据接线；系统线；无 QA 复核（按派单/本任务范围）。
- 线别：系统线。

## 改了什么
1. `web/src/components/DashboardView.tsx`
   - 「行业轮动象限」从 `buildOption={() => null}` 改为消费 `/api/sector/quad` 的 `items[]`。
   - 横轴为 5 日涨幅：优先 `x_pct` / `x`（百分数）；缺失时仅将 `ret_5d`（小数）×100 映射为百分数。
   - 纵轴为资金流（亿）：优先 `fund_flow_yi` / `y`（CNY_100m）；缺失时将 `fund_flow`（CNY）/1e8；不补 0。
   - 行业名优先 `industry`，兼容 `name`；只渲染可取得行业、x、y 的真实点位；不编造。
   - 渲染后端返回的全部有效行业点位；当前真实只读源返回 `count=31`，实测 31 个点位。
   - `onChartReady` + `chart.on('click', ...)`；点击点位打开 `detail kind='quad'` 明细。
   - 删除 D1-A 旧 `库内无` 错误空态；保留仅对真实空数据出现的如实空态。
   - 其他页面中的 `库内无*` 历史说明未改动，不属于本单。
2. `web/src/api.ts`
   - 新增只读 `api.sectorQuad()`：`GET /api/sector/quad`；不新增后端接口、不改业务逻辑。

## 数据口径声明
- **本轮没有改动数据清洗、填充、采集、数据库或业务逻辑。** 前端仅做展示映射与单位/百分数换算。
- `ret_5d` 为小数涨幅；`x_pct` / `x` 为 5 日涨幅百分数；`fund_flow` 单位 CNY；`fund_flow_yi` / `y` 单位 CNY_100m（亿）；`fund_flow_unit=CNY`、`x_unit=percent_5d`、`y_unit=CNY_100m` 为后端口径。
- 后端已提供 `x_pct`、`x`、`fund_flow_yi`、`y` 时优先用后端值，不重新计算行业涨幅或资金流；仅在对应字段缺失时做等价展示换算。
- 缺失、空串、非数、非有限数、行业名缺失：不填 0、不 mock；点位无法作图时不进入散点，明细可显 `—`。
- 后端 `/api/sector/quad` 使用 `prod_ro()` 只读连接；未改 `server.py`；无新增采集；无数据写入。
- `未验证 · 仅供研究参考`；不新增结论。

## 指标来源声明
- **本轮未改动指标计算；未改变盘后与实时同步；无指标来源变更。**
- 数据来源 = 既有 `/api/sector/quad`。后端来源注记：`stock_daily close D/D-5 + stock_industry.sw_l1 + stock_l4_fund_flow_eastmoney.main_net_inflow`。
- 5 日涨幅来源 `stock_daily` D/D-5（等权按股票，后端 `ret_5d_weighting=equal_weight_by_stock`）；行业 `stock_industry.sw_l1`；资金流 `stock_l4_fund_flow_eastmoney.main_net_inflow`。
- 实际只读核验：`asof=2026-12-10`、`base_date=2026-12-03`、`fund_flow_asof=2026-12-10`、`count=31`；不把这些样本值作为产品 mock。

## 未成交未执行记录
- **未成交未执行记录：无。** 本单只接前端只读数据，不涉及回测、信号触发、买卖下单、订单、持仓、撮合或交易；没有“信号触发但未成交 / 未执行”的交易记录。
- 未执行任何数据清理、采集、补数、写库、生产数据改动；无 commit / push；无 QA 派单或复核报告。

## 验证
统一命令与完整输出见 `data/dsdev296/EVIDENCE.md`；原始日志见 `data/dsdev296/npm-ci-output.log`、`build-output.log`、`tsc-output.log`、`test-discovery-output.log`。

- `npm ci`：成功；报告既有 npm audit 项（2 moderate / 4 high），未运行 `npm audit fix`。
- `npm run build`：成功（`tsc --noEmit && vite build` + Vite）；仅既有大 chunk warning。
- `npx tsc --noEmit`：成功，无输出。
- `git diff --check`：成功，无输出。
- 测试/检查发现：`web/package.json` 仅 `dev` / `build` / `preview`；web 无 `test`、无 `lint` script/config；无 `*.test.*` / `*.spec.*` / test dirs；按可用检查运行。
- repo root 另有 `pytest.ini` 与 `tests/test_*.py`（Python），但这是本次前端单的非目标；环境未安装 `pytest`（`No module named pytest`），未安装依赖、未运行或声称运行 Python test suite。根目录 / web 均无 ESLint config。原始输出 `data/dsdev296/repo-test-discovery-output.log`。
- Runtime（Playwright，真实 `/api/sector/quad`，只读）：
  - `node /tmp/opencode/dsdev296-scatter-click-scan.cjs`
  - rendered scatter + canvas；点击命中 `行业轮动象限 · 电子`；明细含真实 `5日涨幅=-3.94%`、`资金流（亿）=+106.86`、`资金流（元）=10686111201.00`、`参与个股数=496`、`资金流覆盖数=497`。
  - 当前真实 API 31 行业；点击事件已实际触发并读取明细。
- 旧文案检查：D1-A 旧 `库内无` 空态已删除；`板块指数无点位序列` 全文件无；其他历史 `库内无*` 不改。
- R-C1 / 无 mock / 只读 scan 通过；未使用 subagent。

## 遗留 / 风险
- 后端 `/api/sector/quad` 未提供 `趋势`、`相位`；D1-B 对应项显 `—`，不补造（属 DS-DEV-297）。
- 若真实 API 返回不完整点位，该点位不作图；不以 `0` 或示意值填充。
- `npm ci` 报告既有 dependency vulnerabilities；按本单只读前端范围未改依赖；Vite chunk-size warning 未处理。
- 未做独立 QA / R11 复核；未 commit / push。

## Scope inclusions
- `web/src/components/DashboardView.tsx`
- `web/src/api.ts`
- `虚拟团队/流转/交付-DS-DEV-296-D1-A行业轮动象限接真数据-开发.md`
- `data/dsdev296/**`（evidence only; repo `data/` ignored；不写生产数据）

## Scope exclusions
- `web/src/components/WatchView.tsx`（本单不改；D1-C 独立）
- `web/server.py` / backend；DB / `data/fusiontrader.db`；任何 production data；schema；指标计算；采集；mock；业务逻辑
- `.bak*`；`data/` 既有/生产；credentials；strategy line（`SL-*` / `虚拟团队/agents` 策略线等）；`web/tmp`；`D:/`；unrelated workspace
- 不 sweep pre-existing changes；不 revert；不 `git add .` / `git add -A`；不 commit；不 push；不 QA review

## Changed files
- `web/src/api.ts`
- `web/src/components/DashboardView.tsx`
- `虚拟团队/流转/交付-DS-DEV-296-D1-A行业轮动象限接真数据-开发.md`
- `data/dsdev296/**` evidence（ignored data; not git committed）

## Blockers
- 无实现 blocker。
- 后端未提供 `趋势` / `相位`；不得无源补造（D1-B）。
- No data write；no commit / push（用户明确要求）。
