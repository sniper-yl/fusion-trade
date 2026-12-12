# 交付：DS-DEV-301

- 单号：DS-DEV-301（D1-F：量比+换手后端补算与前端接线）
- 角色：开发
- 日期：2026-12-12
- 派单：`虚拟团队/流转/派单-DS-DEV-301-D1-F量比换手后端补算与前端接线-开发.md`（PM-1327，#625，DS-QA-275 预取，PM-1328）
- 交付性质：代码 + 证据 + 本交付件落 PM 主仓 `虚拟团队/流转/`；**未提交/未推送/未 add**（开发无 commit/push 权限；仅 PM 逐文件 `git add` 并提交）。

## 1. 改动范围（白名单内）

仅改动派单 §二 白名单 3 个文件（另本交付件为新增交付文档）：

1. `web/server.py` — 新增只读 `GET /api/selection/metrics`（`selection_metrics(date="")`），只读 `prod_ro()`（`mode=ro` + `query_only`）。
2. `web/src/api.ts` — 新增 `SelectionMetricsItem`/`SelectionMetricsResp` 与 `api.selectionMetrics(date?)`（只读 GET）。
3. `web/src/components/WatchView.tsx` — top 区 `量比`、`换手` 两列由 DSH 改为读取 metrics 真实值；其余 13 列、cmp、factor、pos、attr、trade 不动。

未改动：`src/` 因子/选股/信号/交易逻辑、`data/` 任何库文件、`orchestrator/`、`scripts/`、`DashboardView.tsx`、`DataView.tsx`、`BacktestView.tsx`、`SettingsView.tsx`、`common/*`、`layout/*`、`views/sec-three`、`styles.css`、`selection_results` 契约。未执行 `git add/commit/push/merge/checkout/restore/reset`。

## 2. 实现口径（对应派单 §一）

- 数据源：仅 `stock_daily`（code,trade_date,volume,close,...）与 `daily_market_cap`（code,trade_date,circulating_mv,...）既有数据；不新增采集、不写库、不改选股/因子/信号逻辑。
- 量比：`当日成交量 / 前 5 个交易日均量`（至少 6 个交易日；前 5 个交易日按 `trade_date` 降序取前 5；均量<=0 或交易日不足 -> null）。
- 换手率：`当日成交量 / 流通股本 * 100%`；流通股本 = `daily_market_cap.circulating_mv / close`；任一缺失/<=0 -> null。
- 数据缺失（无行情/无前 5 日/无流通股本/无 close）如实 null，不补造、不报错；前端显示 `—`。
- 日期：`date` 参数为空时取最新 `trade_date`；指定 `date` 时取 `<= date` 的最近交易日；选股代码取 `selection_results` 中 `date(ts)=data_date`（或 `<= date` 的最近选股日）的 distinct code。`data_date` 为选股日，`asof_trade_date` 为实际行情交易日（存在 1 个交易日滞后）。
- `verification_status`：固定 `未验证 · 仅供研究参考`（`UNVERIFIED`），不宣称验收 PASS。

## 3. 数据口径声明

- 本单只读消费 `data/fusiontrader.db` 已有 `stock_daily` 与 `daily_market_cap`；不新增采集、不写库、不改选股/因子/信号逻辑。
- 量比/换手仅对 WatchView 模型批次表中 `selection_results` 对应代码计算；无行情/无前 5 日/无流通股本/无 close 一律 null，前端显示 `—`。
- `trade_date` 与 `data_date` 可能不同：选股日 `2026-12-11`，行情截止 `2026-12-10`（T-1），如实返回 `asof_trade_date`，不伪造当日行情。

## 4. 指标来源声明

| 字段/展示 | 来源 | 口径/说明 |
|---|---|---|
| vol_ratio（量比） | `stock_daily.volume` | 当日成交量 / 前 5 个交易日均量；至少 6 个交易日；缺失 -> null |
| turnover（换手） | `stock_daily.volume` + `daily_market_cap.circulating_mv` + `stock_daily.close` | 当日成交量 / (circulating_mv / close) * 100%；任一缺失 -> null |
| data_date | `selection_results.ts` (`date(ts)`) | 只读 SQL `MAX(date(ts))`（或 `<= date`） |
| asof_trade_date | `stock_daily.trade_date` | `MAX(trade_date)`（或 `<= date`） |
| code 列表 | `selection_results.code` | 按 `date(ts)` distinct code |

## 5. 未成交未执行记录

- 本单未执行任何交易、未写库、未新增采集、未改因子/选股/信号/模拟盘/实盘逻辑。
- 未执行 `git add` / `git commit` / `git push` / `git merge` / `git checkout` / `git restore` / `git reset`。
- 未修改 `虚拟团队/流转/00-任务闭环索引.md`、`虚拟团队/05-台账.md`（PM 权限）。
- 未跑 DS-QA-275 正式复核（QA 角色）；未登记/未 close（PM）。

## 6. 取证（原始命令/输出）

### 6.1 环境/范围元信息

```text
=== HEAD ===
b890a0f
=== scoped status ===
 M web/server.py
 M web/src/api.ts
 M web/src/components/WatchView.tsx
=== scoped stat ===
 web/server.py                    | 83 ++++++++++++++++++++++++++++++++++++++++
 web/src/api.ts                   | 18 +++++++++
 web/src/components/WatchView.tsx |  6 ++-
 3 files changed, 105 insertions(+), 2 deletions(-)
=== scoped numstat ===
83	0	web/server.py
18	0	web/src/api.ts
4	2	web/src/components/WatchView.tsx
=== diff check ===
EXIT:0
=== md5sum ===
533cd8a5713c9c3a0911554220f55fa4  web/server.py
377cdc02a2f7fa4b38363d5bcc02f528  web/src/api.ts
161892ec77a24e9361af85b9620b3658  web/src/components/WatchView.tsx
=== size mtime ===
web/server.py 166107 2026-12-12 19:03:04.422437208 +0800
web/src/api.ts 28468 2026-12-12 19:03:13.958266607 +0800
web/src/components/WatchView.tsx 43200 2026-12-12 19:03:21.560131929 +0800
```

### 6.2 后端只读实测（函数调用/等价接口输出）

```text
=== py_compile ===
EXIT:0
=== metrics default ===
{"data_date": "2026-12-11", "asof_trade_date": "2026-12-10", "verification_status": "未验证 · 仅供研究参考"}
items_count= 30
sample= [{"code": "sh.600410", "trade_date": "2026-12-10", "vol_ratio": 0.923972, "turnover": 33.366055}, {"code": "sh.601579", "trade_date": "2026-12-10", "vol_ratio": 2.075919, "turnover": 17.186548}, {"code": "sh.603061", "trade_date": "2026-12-10", "vol_ratio": 1.67456, "turnover": 7.601221}]
null_vol= 0 null_turnover= 0
=== metrics 2026-11-02 ===
{"data_date": "2026-11-02", "asof_trade_date": "2026-11-02", "items": [{"code": "sh.600000", "trade_date": "2026-11-02", "vol_ratio": 1.594222, "turnover": 0.349555}, {"code": "sz.000001", "trade_date": "2026-11-02", "vol_ratio": 0.949345, "turnover": 0.821595}], "verification_status": "未验证 · 仅供研究参考"}
=== metrics no selection 2026-11-01 ===
{"data_date": null, "asof_trade_date": "2026-10-30", "items": [], "verification_status": "未验证 · 仅供研究参考"}
```

补充（空态/缺失场景）：
- 代码路径已处理：无行情（无 `stock_daily` 当日行）-> `vol_ratio=null`、`turnover=null`；交易日不足 6 -> `vol_ratio=null`；无流通股本/无 close -> `turnover=null`。
- in-memory 只读场景验证（不触碰生产库）：code `X` 有行情但最后一日无 `daily_market_cap` -> `turnover=null`；code `Y` 最后一日无 `stock_daily` -> `vol_ratio=null`、`turnover=null`。输出：
  `{"data_date":"2026-10-31","asof_trade_date":"2026-10-31","items":[{"code":"X","trade_date":"2026-10-31","vol_ratio":1.029412,"turnover":null},{"code":"Y","trade_date":"2026-10-31","vol_ratio":null,"turnover":null}],"verification_status":"未验证 · 仅供研究参考"}`
- `mode=ro` + `query_only`：`prod_ro()` 已建立（`PRAGMA query_only=ON`），本单未写库。

### 6.3 前端构建/类型检查（真实输出）

```text
> fusiontrader-mvp@0.1.0 build
> tsc --noEmit && vite build

vite v5.4.21 building for production...
transforming...
✓ 3575 modules transformed.
rendering chunks...
computing gzip size...
dist/index.html                     0.41 kB │ gzip:   0.31 kB
dist/assets/index-zyhyE8xQ.css     18.57 kB │ gzip:   4.47 kB
dist/assets/index-BiguVwIt.js   2,320.44 kB │ gzip: 747.15 kB
✓ built in 22.00s
```

### 6.4 git diff（scoped）

```text
diff --git a/web/server.py b/web/server.py
index 49ec64f..ed948d6 100644
--- a/web/server.py
+++ b/web/server.py
@@ -901,10 +901,93 @@ def selection_compare(date: str = ""):
             "verification_status": UNVERIFIED,
         }
     finally:
         conn.close()
 
+@app.get("/api/selection/metrics")
+def selection_metrics(date: str = ""):
+    """DS-DEV-301 D1-F：选股结果 量比/换手 只读补算。
+
+    - 量比 = 当日成交量 / 前 5 个交易日均量（至少 6 个交易日）
+    - 换手率 = 当日成交量 / 流通股本 * 100%（流通股本 = daily_market_cap.circulating_mv / close）
+    - 只读 prod_ro() + query_only；不写库、不改选股/因子/信号逻辑
+    - 数据缺失（无行情/无前 5 日/无流通股本/无 close）如实 null，不补造、不报错
+    """
+    req = (date or "").strip()
+    conn = prod_ro()
+    try:
+        if req:
+            asof = conn.execute(
+                "SELECT MAX(trade_date) FROM stock_daily WHERE trade_date <= ?",
+                (req,),
+            ).fetchone()[0]
+            sel_date = conn.execute(
+                "SELECT MAX(date(ts)) FROM selection_results WHERE date(ts) <= ?",
+                (req,),
+            ).fetchone()[0]
+        else:
+            asof = conn.execute("SELECT MAX(trade_date) FROM stock_daily").fetchone()[0]
+            sel_date = conn.execute("SELECT MAX(date(ts)) FROM selection_results").fetchone()[0]
+
+        codes = []
+        if sel_date:
+            codes = [r[0] for r in conn.execute(
+                "SELECT DISTINCT code FROM selection_results WHERE date(ts)=?",
+                (sel_date,),
+            ).fetchall()]
+
+        items = []
+        for code in sorted(set(codes)):
+            trade_date = asof
+            vol_ratio = None
+            turnover = None
+            volume = None
+            circulating_mv = None
+            close = None
+            if asof:
+                row = conn.execute(
+                    "SELECT volume, close FROM stock_daily WHERE code=? AND trade_date=?",
+                    (code, asof),
+                ).fetchone()
+                if row is not None:
+                    volume = row["volume"]
+                    close = row["close"]
+                    prior = conn.execute(
+                        "SELECT volume FROM stock_daily WHERE code=? AND trade_date < ? ORDER BY trade_date DESC LIMIT 5",
+                        (code, asof),
+                    ).fetchall()
+                    if volume is not None and len(prior) >= 5:
+                        mean_vol = sum(float(r["volume"] or 0) for r in prior) / 5.0
+                        if mean_vol > 0:
+                            vol_ratio = round(float(volume) / mean_vol, 6)
+                    dmc = conn.execute(
+                        "SELECT circulating_mv FROM daily_market_cap WHERE code=? AND trade_date=?",
+                        (code, asof),
+                    ).fetchone()
+                    if dmc is not None:
+                        circulating_mv = dmc["circulating_mv"]
+                    if volume is not None and circulating_mv and close:
+                        shares = float(circulating_mv) / float(close)
+                        if shares > 0:
+                            turnover = round(float(volume) / shares * 100.0, 6)
+            items.append({
+                "code": code,
+                "trade_date": trade_date,
+                "vol_ratio": vol_ratio,
+                "turnover": turnover,
+            })
+
+        return {
+            "data_date": sel_date,
+            "asof_trade_date": asof,
+            "items": items,
+            "verification_status": UNVERIFIED,
+        }
+    finally:
+        conn.close()
+
+
 @app.get("/api/signals")
 def signals_api(date: str = ""):
     """个股信号（DS-DEV-034 R-B）：signals 只读。
 
     - 按 `date(ts)` 过滤（禁 `ts LIKE '%日期%'`）；`data_date` = MAX(date(ts))
diff --git a/web/src/api.ts b/web/src/api.ts
index a4f9496..39dcf4d 100644
--- a/web/src/api.ts
+++ b/web/src/api.ts
@@ -48,10 +48,25 @@ export type SelectionCompareResp = {
   entered: SelectionCompareRow[];
   dropped: SelectionCompareRow[];
   verification_status: string;
 };
 
+
+export type SelectionMetricsItem = {
+  code: string;
+  trade_date: string | null;
+  vol_ratio: number | null;
+  turnover: number | null;
+};
+
+export type SelectionMetricsResp = {
+  data_date: string | null;
+  asof_trade_date: string | null;
+  items: SelectionMetricsItem[];
+  verification_status: string;
+};
+
 export type UniverseResp = {
   rebalance_dates: string[];
   rebalance_date: string;
   distinct_included_total: number;
   period_included: number;
@@ -368,10 +383,13 @@ export const api = {
   selectionResults: (date: string = '') =>
     get<SelectionResultsResp>(`/api/selection/results?date=${encodeURIComponent(date)}`),
 
   selectionCompare: (date: string = '') =>
     get<SelectionCompareResp>(`/api/selection/compare?date=${encodeURIComponent(date)}`),
+
+  selectionMetrics: (date: string = '') =>
+    get<SelectionMetricsResp>(`/api/selection/metrics?date=${encodeURIComponent(date)}`),
 };
 
 export type ReviewResp = {
   n_trades: number;
   n_abandoned: number;
diff --git a/web/src/components/WatchView.tsx b/web/src/components/WatchView.tsx
index cbdab4e..f7dfb95 100644
--- a/web/src/components/WatchView.tsx
+++ b/web/src/components/WatchView.tsx
@@ -25,10 +25,11 @@ export const WatchView: React.FC = () => {
   const sub = state.activeSub;
 
   const [selection, setSelection] = useState<any>(null);
   const [signals, setSignals] = useState<any>(null);
   const [compare, setCompare] = useState<any>(null);
+  const [metrics, setMetrics] = useState<any>(null);
   const [equity, setEquity] = useState<any>(null);
   const [trades, setTrades] = useState<any[]>([]);
   const [review, setReview] = useState<any>(null);
   // D1-C：/api/panorama → factor_validation_results / factors（只读真实源；R-C1 禁上前台数值）
   const [panoramaData, setPanoramaData] = useState<any>(null);
@@ -61,10 +62,11 @@ export const WatchView: React.FC = () => {
 
   useEffect(() => {
     api.selectionResults().then((r) => {
       setSelection(r);
       loadNames((r.items ?? []).map((x: any) => x.code));
+      api.selectionMetrics(r?.data_date ?? '').then(setMetrics).catch(() => setMetrics(null));
     }).catch(() => {});
     api.signals().then((r) => {
       setSignals(r);
       loadNames((r.items ?? []).map((x: any) => x.code));
     }).catch(() => {});
@@ -207,12 +209,12 @@ export const WatchView: React.FC = () => {
               { title: '1日', key: 'd1', width: 64, render: () => DSH },
               { title: '3日', key: 'd3', width: 64, render: () => DSH },
               { title: '5日', key: 'd5', width: 72, render: (_: any, r: any) => { const s = sigByCode.get(r.code); return <span style={{ color: chgColor(s?.fwd_ret_5d) }}>{fmtPct(s?.fwd_ret_5d)}</span>; } },
               { title: '10日', key: 'd10', width: 72, render: (_: any, r: any) => { const s = sigByCode.get(r.code); return <span style={{ color: chgColor(s?.fwd_ret_10d) }}>{fmtPct(s?.fwd_ret_10d)}</span>; } },
               { title: '20日', key: 'd20', width: 64, render: () => DSH },
-              { title: '量比', key: 'lb', width: 64, render: () => DSH },
-              { title: '换手', key: 'to', width: 64, render: () => DSH },
+              { title: '量比', key: 'lb', width: 64, render: (_: any, r: any) => { const m = (metrics?.items ?? []).find((x: any) => x.code === r.code); return m?.vol_ratio == null ? DSH : Number(m.vol_ratio).toFixed(2); } },
+              { title: '换手', key: 'to', width: 64, render: (_: any, r: any) => { const m = (metrics?.items ?? []).find((x: any) => x.code === r.code); return m?.turnover == null ? DSH : `${Number(m.turnover).toFixed(2)}%`; } },
             ]}
           />
           <Note text="前向收益 = 信号发出后真实区间收益（缺失显示 —，不填 0）。叠加列 = 已入库的新闻/资金流/龙虎榜数据标注候选。" />
         </Card>
       </>
```

### 6.5 渲染烟测（临时 preview + 临时后端）

- 方式：`vite preview --host 127.0.0.1 --port 4176`（构建产物）+ 临时 uvicorn `127.0.0.1:8792`（含本次后端改动）；Playwright 路由拦截 `/api/**` 到 8792。
- 结果：WatchView top 表 `量比`/`换手` 两列由 DSH 变为真实值；样本行：`茂莱光学 sh.688502 ... 0.96 5.83%`、`常山北明 sz.000158 ... 1.19 26.50%`；其余 13 列保持原样（多列为 DSH，未改动）。
- 证据截图：`/tmp/opencode/ds-dev-301/rendered-top.png`（临时环境截图；非 8788 生产进程页面）。
- 限制：未重启/未验证 8788（8788 为既有进程，旧代码）；未做原型逐页同视口截图对照。此项标记 UNVERIFIED。

## 7. 验收判据自检（开发自检，非 QA/PM 裁定）

- E1：PASS（代码/实测）。后端只读接口返回真实量比/换手；`mode=ro`+`query_only`；默认 30 条，`null_vol=0/null_turnover=0`（当前数据）；空态 null 路径已验证。
- E2：PASS（代码+临时渲染烟测）。WatchView top `量比`/`换手` 两列接真实值；缺失显示 `—`。正式 UI 验收以 PM/QA 为准。
- E3：PASS（代码自检）。数据缺失不抛错、不补 0；无流通股本/无行情场景返回 null。
- E4：PASS。`npm run build`（含 `tsc --noEmit`）通过，原始输出已贴。
- E5：PASS（范围自检）。仅 3 个白名单文件变更；未触达 `src/`、`data/`、`orchestrator/`、`scripts/`、其他 views/common/layout/backend；其余 13 列不动。
- R11：适用；本交付供 QA 出 DS-QA-275 独立复核，PM 不写复核报告。

## 8. 冲突 / 风险 / 未验证

- 仓库存在大量与本单无关的 pre-existing dirty/untracked 变更（见全局 `git status`，未触碰）。本次仅对 3 个白名单文件负责；交付证据使用 scoped diff。
- 8788 线上进程（旧代码）未重启，故**未在 8788 做最终渲染验收**（UNVERIFIED）。PM/QA 若需 8788 验收，需在授权下重启/部署；本单未执行。
- 渲染烟测为临时 preview+临时后端+Playwright 路由拦截，证明渲染路径与数据绑定；非 8788 实盘页面截图。
- `daily_market_cap` 与 `stock_daily` 日期对齐：当前数据下所有 30 条均有流通股本与行情，null 路径通过 in-memory 只读场景验证，未在生产库中出现 null 样本。
- 未执行 DS-QA-275、未 PM 验收、未入库。

## 9. 回滚点

- 代码回滚（仅本单范围，需 PM 授权）：`web/server.py`、`web/src/api.ts`、`web/src/components/WatchView.tsx` 中 DS-DEV-301 变更块；本单无 DB/数据变更，无迁移回滚。
- 本交付件可由 PM 按流程处理；开发不自行回滚他人未提交改动。

## 10. 请求 PM 动作（不代办）

1. PM 按 R11 安排 QA 出 `复核报告-DS-QA-275-*.md`（独立复核）。
2. PM 在 8788/目标环境按需验收渲染（本单未重启 8788）。
3. PM 验收通过后逐文件 `git add` 本单 3 个代码文件 + 本交付件（如需）并提交/推送；开发不执行。
4. PM 更新索引/台账/验收结论（PM 权限）。
