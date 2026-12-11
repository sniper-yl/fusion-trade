# 交付：DS-DEV-297 · D1-B 板块 5 日动量表接真数据

## 任务对应
- 派单：`/home/super/workbuddy/fusion-trade/虚拟团队/流转/派单-DS-DEV-297-D1-B板块5日动量表接真数据-开发.md`
- 工作区：`/home/super/orca/workspaces/fusion-trade/hydroid`
- 任务性质：只读前端数据接线；系统线；无 QA 复核（按本任务范围）。
- 线别：系统线。

## 改了什么
1. `web/src/components/DashboardView.tsx`
   - 「板块 5 日动量」4 列表原 DSH-only output → `quadItems`；复用 D1-A `/api/sector/quad` 返回，`quadItems=Array.isArray(quadData?.items) ? quadData.items : []`；不新增请求、不新增后端。
   - 表头保持原结构：`行业` / `5日` / `趋势` / `相位`；`行业`、`5日` 已接 `sorter`；`趋势`、`相位` 无 backend-approved 数据，显 `—`，不为空列伪造排序结果。
   - `行业`：`industry`（兼容 `name`），`txtSort(['industry','name'])`。
   - `5日`：`ret_5d` 小数 ×100%，渲染 `fmtPct`；仅在 `ret_5d` 缺失时从 `x_pct` / `x` percent 还原；不补造；numeric sorter；空值沉底；正负色 `chgColor`。
   - `趋势`、`相位`：后端 `/api/sector/quad` 未提供 backend-approved 数据，显 `—`；**不从 `fund_flow`、`ret_5d`、`x` 推导趋势、加速度、相位、斜率或分类。**
   - `fund_flow`：本单数据源包含该字段，组件保留真实 `fund_flow`；D1-B 表当前可显示列不另加列；D1-A 共享 `quadY` 将 `fund_flow_yi` / `y`（CNY_100m）或 `fund_flow`（CNY）/1e8 映射到资金流，不补造。
   - 删除旧 `板块指数无点位序列` 错误 `emptyText`；真实空数据时仅显示如实空态，不 mock。
   - 保留 `extra` 的 **`斜率=加速度`** 口径说明（只是既有说明，不渲染虚构斜率/加速度数值）。
   - `rowKey` 优先 `industry` / `name` / `k`，不再用 `r.k` 作为唯一源；渲染后端返回的真实 31 行业；当前实测 31 行。
2. `web/src/api.ts`
   - 复用 DS-DEV-296 新增 `api.sectorQuad()` 只读 `GET /api/sector/quad`；`ret_5d`, `fund_flow`, `x`, `x_pct`, `fund_flow_yi`, `y`, `industry`, `name` 等字段可读；不写库。

## 数据口径声明
- **本轮没有改动数据清洗、填充、采集、数据库或业务逻辑。** 仅前端展示映射 `ret_5d`（fraction）→ percent `fmtPct`；不把 `fund_flow` 当作 `ret_5d`，不把 CNY 与 CNY_100m 混用。
- `ret_5d` 来源为既有 `stock_daily` D/D-5 等权行业 5 日涨幅（后端 `ret_5d_weighting=equal_weight_by_stock`）；`fund_flow` 原始单位 CNY；`fund_flow_yi` / `y` 单位 CNY_100m；`x_pct` / `x` 单位 percent_5d；`x_unit`, `y_unit`, `fund_flow_unit` 以后端口径为准。
- `fund_flow` 不冒充 `趋势` 或 `相位`；不推导 `↗ 加速`、`主升`、slope、acceleration、phase 等分类/数值。
- 缺失、空串、非数、非有限数：显 `—`；不填 `0`；不以 mock / 示意值 / 历史硬编码填充。
- 数据只读；后端 `/api/sector/quad` `prod_ro()` `mode=ro`, `PRAGMA query_only=ON`；未改 `server.py`；无数据写入。
- `未验证 · 仅供研究参考`。

## 指标来源声明
- **本轮未改动指标计算；未改变盘后与实时同步；无指标来源变更。**
- `5日` 唯一取 `ret_5d`（fraction）；仅在其缺失时从 `x_pct` / `x`（percent_5d）还原显示；不重新计算收盘涨幅。
- `行业` 5 日涨幅来源 `stock_daily close D/D-5`；行业分类 `stock_industry.sw_l1`；资金流 `stock_l4_fund_flow_eastmoney.main_net_inflow`；后端聚合口径 `equal_weight_by_stock`。
- `趋势` / `相位` 无已放行指标来源，显 `—`；`斜率=加速度` 仅保留既有表头说明，不新增 slope / acceleration 指标实现。
- 当前真实只读源 `count=31`、`asof=2026-12-10`、`base_date=2026-12-03`、`fund_flow_asof=2026-12-10`；不把样本值 mock 进产品。

## 未成交未执行记录
- **未成交未执行记录：无。** 本单不涉及回测、交易信号触发、订单、撮合、买卖、持仓、资金划转；没有信号触发但未成交 / 未执行的交易。
- 未成交表格内容不是“漏单”或“执行失败”；无交易结论。
- 无数据清洗 / 采集 / 补数 / 写库；无 commit / push；无 QA / R11 独立复核产出；无 subagent。

## 验证
完整命令、输出、范围见 `data/dsdev297/EVIDENCE.md`；原始共享日志见 `data/dsdev297/npm-ci-output.log`、`build-output.log`、`tsc-output.log`、`test-discovery-output.log`。

- `npm ci`：成功；既有 npm audit（2 moderate / 4 high）；无 audit fix。
- `npm run build`：成功；`tsc --noEmit && vite build` + Vite；仅既有 chunk-size warnings。
- `npx tsc --noEmit`：成功，无输出。
- `git diff --check`：成功，无输出。
- 无 `test` / `lint` script/config；无 `*.test.*` / `*.spec.*`；仅运行可用检查。
- Runtime `node /tmp/opencode/dsdev297-sort-test.cjs`（真实 `/api/sector/quad`，只读）：
```text
rendered row count 31
headers [ '行业', '5日', '趋势', '相位' ]
industry asc [ '传媒', '-2.95%', '—', '—' ]
industry desc [ '综合', '-2.14%', '—', '—' ]
5d asc [ '电子', '-3.94%', '—', '—' ]
5d desc [ '食品饮料', '+5.11%', '—', '—' ]
斜率 marker true
forbidden marker false
```
  - `industry asc` / `industry desc`、`5d asc` / `5d desc` 实测排序；`行业` / `5日` sorter 已接；`趋势` / `相位` 无数据，不补造排序值。
  - `rendered row count 31`；真实 31 行业。
  - 实际 rendered output 示例 `电子 -3.94% — —`、`食品饮料 +5.11% — —`、`机械设备 -2.17% — —`。
- 旧 `板块指数无点位序列` absent；`斜率=加速度` present；无 mock；无业务逻辑改动；无写库。

## 遗留 / 风险
- `趋势`、`相位` 后端未提供已放行字段，显 `—`；不得从 `fund_flow` / `ret_5d` 推导。
- `fund_flow` 已接入共享真实数据；当前 4 列无专门资金流列；不新增第 5 列、不改变既有结构。
- 原 prototype `库内无` / `板块指数无点位序列` 等旧空态不作为产品数据；只移除本单目标旧错误空态，不 sweep 其他 `库内无*`。
- `npm ci` existing vulnerabilities；Vite chunk warning；无依赖升级。
- 无独立 QA；无 commit / push；用户禁止。

## Scope inclusions
- `web/src/components/DashboardView.tsx`
- `web/src/api.ts`（shared read-only `sectorQuad`，与 DS-DEV-296 同改）
- `虚拟团队/流转/交付-DS-DEV-297-D1-B板块5日动量表接真数据-开发.md`
- `data/dsdev297/**` evidence only；不写生产数据

## Scope exclusions
- backend `web/server.py`；DB；production data；schema；migrations；cleaning/filling；指标计算；采集；mock；业务逻辑
- `.bak*`；`data/` 既有/生产；credentials；strategy line；`web/tmp`；`D:/`；unrelated workspace；unrelated changes
- no revert；no `git add .` / `git add -A`；no commit；no push；no QA review；no subagents

## Changed files
- `web/src/components/DashboardView.tsx`
- `web/src/api.ts`
- `虚拟团队/流转/交付-DS-DEV-297-D1-B板块5日动量表接真数据-开发.md`
- `data/dsdev297/**` evidence（ignored `data/`; not committed）

## Blockers
- 无实现 blocker。
- `趋势` / `相位` 无后端已放行数据，按红线显 `—`；需后端/架构另行放行字段才能展示，当前禁止补造。
- `fund_flow` 已在返回数据中但不能当作 `趋势` / `相位`；无第二套业务逻辑。
- No data write；no commit / push；no QA review。
