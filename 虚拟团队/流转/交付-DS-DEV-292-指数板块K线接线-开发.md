# 交付：DS-DEV-292 · 指数/板块 K 线接口与分行点击 Drawer 接线

任务对应：DS-DEV-292（索引 #612）· 派单 PM-1240 · R11 预取 DS-QA-262 · 结案预取 PM-1243
线别：系统线（后端只读接口 + 前端图表接线）
基线：DS-DEV-291 最终构建之上增量；未回退 086R/087/290/291 成果。

## 一、改动文件（git 工作区未提交）

| 文件 | 改动 |
|---|---|
| `web/server.py` | 新增 `INDEX_K_MAP`、`/api/indicator/index_K`（只读 store_sys_benchmark.index_benchmark）、`/api/sector/K`（只读 zs_index 元数据 + 显式未采集状态） |
| `web/src/api.ts` | 新增 `indexKline(code, limit)`、`sectorKline({code,name,limit})` |
| `web/src/components/DashboardView.tsx` | 指数卡点击→拉 index_K 并在既有详情抽屉内渲染 K 线（复用 TradingChart）+ 日 K 明细表（点行切价格/成交量）；板块热力节点点击→板块详情抽屉（未采集模板）；加载态稳定骨架 |
| `web/src/styles.css` | 新增 `.ft-chart-skeleton` 稳定骨架动画（替代整页全灰） |
| `web/evidence_292_kline.mjs`（新增） | E1~E5 取证脚本 |

## 二、接口

- `GET /api/indicator/index_K?code=000300.SH&limit=180`
  - code 支持展示码（000001.SH/399001.SZ/899050.BJ/000300.SH/000905.SH/000852.SH/csi932000）与库内码（sh000001/sz399001/bj899050/csi932000），映射表 `INDEX_K_MAP`。
  - 返回 `items[]`（trade_date/open/high/low/close/volume）、`name/as_of/vendor`；未知码 200 + `items=[]` + reason（不造数）。
  - 只读 `file:data/store_sys_benchmark.db?mode=ro` + `PRAGMA query_only=ON`；分页 `LIMIT` 上限 1000。
- `GET /api/sector/K?code=880081`（或 `name=`）
  - 返回 `status: "not_collected"`、`items: []`、`message`（含「本周数据非空心」模板）、`meta`（zs_index 块元数据：block_code/block_name/source_tag/snapshot_date）。
  - 不做假线、不填点值；UI 以警告模板呈现缺口去向。

## 三、前端行为

- 指数卡（看板›市场总览 7 张）：点击 → 既有详情抽屉一次打开；抽屉内：收盘/涨跌幅/数据日期/换手率（—）+ TradingChart 日 K（本地基准库）+ 日 K 明细表（日期/开/高/低/收/成交量）；点表行切换上方「选中日期/价格(收)/成交量」；主力资金/换手率无字段显「—」。
- 板块热力（看板›板块与自选 treemap）：点节点 → 板块详情抽屉一次打开；抽屉内：尚未开始采集 Tag + caption + 板块/块代码/元数据快照/数据源 + 「本周数据非空心」占位（明确不画空图、不填 0）。
- 加载中：图区显示 `.ft-chart-skeleton` 稳定骨架，避免整页全灰。
- 复用：K 线用既有 `TradingChart`（StockDetailDrawer 同款），未新增任何 K 线/指数/板块专用抽屉组件。

## 四、验收自测

| 判据 | 结果 | 证据 |
|---|---|---|
| E1 指数接口 + 交互 | PASS | index_K 200，count=10（limit=10）/180 行表格；指数卡点击抽屉 canvas=1；点行切价格/成交量 |
| E2 板块接口 + 模板 | PASS | sector/K 200、status=not_collected、count=0；点热力节点抽屉可见；「尚未开始采集」「本周数据非空心」在位 |
| E3 复用组件 | PASS | 无新增 Kline/IndexDrawer/SectorDrawer 组件；TradingChart 复用；接口字段一致 |
| E4 缺失不填空 | PASS | 板块抽屉 canvas=0（不画假线）；换手率/主力资金/块代码缺失均「—」 |
| E5 build/console | PASS | `npm run build` EXIT=0；console/pageerror=0；086R 二级菜单 80/80 OK、BAD=0 |
| 取证 | PASS | `data/dsdev292/`：build.log、interaction.log/json（12/12）、readonly_check.log、verify_086r.log、E1/E2 截图 |

脚本：`node evidence_292_kline.mjs ../data/dsdev292` → `SUMMARY total=12 pass=12 fail=0`。

## 五、三必答声明

数据口径声明：（本轮是否动过数据清洗/填充逻辑？动了什么、是否打标记）
未动数据清洗/填充逻辑，未写库、未改任何数据集、未造数。`index_K` 只读 `file:data/store_sys_benchmark.db?mode=ro` + `PRAGMA query_only=ON`（读 `store_sys_benchmark.index_benchmark` 既有序列）；`sector/K` 只读 `zs_index` 块元数据（mode=ro）；PROD `mode=ro` 未触碰。只读指纹 `data/dsdev292/readonly_check.log`：store_sys_benchmark `b00b05fe…`、PROD `848a6647…` 未变、未写。缺失字段显「—」，板块未采集显式 `not_collected`，未填 0、未做假线。

指标来源声明：（本轮是否动过指标计算？盘后与实时是否已同步？是否走 indicators/）
未动既有指标计算、未新增指标口径、未改盘后/实时口径，未走 `indicators/`。K 线 `open/high/low/close/volume` 与板块点位呈现均为本地库既有序列的呈现层渲染（`TradingChart` 复用，StockDetailDrawer 同款）；板块未采集显式 `not_collected` 不造点值；指数数据源标注 vendor + `as_of`；未读实时源（派单禁止实时接口）。K 线 VOL 子图未 push 成交量 series（既有实现，DS-DEV-062 注记），成交量以明细表列呈现，未改组件行为。

未成交/未执行记录：（涉及回测或信号时，是否有信号触发但未成交；逐条列出，不假设成交）
本单为接口与图表接线，不产生信号、不执行交易、不回测撮合；无「信号触发但未成交」记录、无信号未执行记录，无记录可逐条列出，未假设成交。板块缺数据以 `not_collected` + 占位模板如实呈现，未补数。

## 六、口径与遗留

1. **板块数据缺口**：zs_index 只有块元数据（604 行），点位/成交序列无表；按派单以「尚未开始采集」模板呈现，接口结构已就位，数据入库后无需改前端。
2. **板块元数据按名匹配可能落空**：treemap 节点为行业名（申万一级），zs_index 的 block_name 为通达信概念块名（如「轮动特性」），故抽屉内块代码/快照可能显「—」（实测「电力设备」未命中）。未跨表猜映射。
3. **换手率/主力资金**：index_benchmark 无字段，如实「—」；不读实时源（派单禁止实时接口）。
4. **K 线成交量**：TradingChart 的 VOL 子图未 push 成交量 series（既有实现，DS-DEV-062 注记），成交量以明细表列呈现，未改组件行为。
5. **数据精度**：页面 caption/覆盖说明未夸大；指数数据源标注 vendor（sina）与 as_of。

## 七、边界

- 未写库、未改数据；只读 store_sys_benchmark 与 PROD（mode=ro）；未 commit/push；未改台账/索引/流水/角色文件。
- 服务已重启加载新后端与 dist（8788 HTTP 200）。

## 八、台账取号自证

`grep "^## 回合 DEV-" 虚拟团队/05-台账.md` 末条 DEV-072（DS-DEV-076）→ 本单应取 **DEV-073**（由 PM 登记，开发不写；291 若先登记则顺延）。

产出会话：开发（本会话） · 2026-12-10
