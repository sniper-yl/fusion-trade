# 交付：DS-DEV-300

- 单号：DS-DEV-300（D1-D：批次变动表接跨 batch 对比）
- 角色：开发（本会话）
- 日期：2026-12-12
- 派单：`虚拟团队/流转/派单-DS-DEV-300-D1-D批次变动表接跨batch对比-开发.md`（PM-1323/PM-1324，#624，DS-QA-274 预取，R11）
- 交付性质：代码 + 证据 + 本交付件落 PM 主仓 `虚拟团队/流转/`；**未提交/未推送/未 add**（开发无 commit/push 权限；仅 PM 逐文件 `git add` 并提交）。

## 1. 改动范围（白名单内）

仅改动派单 §二 白名单 3 个文件（另本交付件为新增交付文档）：

1. `web/server.py` — 新增只读 `GET /api/selection/compare`（`selection_compare(date="")`），只读 `prod_ro()`；不写库、不改选股/因子/信号逻辑。
2. `web/src/api.ts` — 新增 `SelectionCompareRow`/`SelectionCompareResp` 与 `api.selectionCompare(date?)`（只读 GET）。
3. `web/src/components/WatchView.tsx` — `cmp` 区接入 compare 真实数据：批次对比卡真实当前/对照批次+计数；新进/跌出 Top 榜真实差异；无对照/无差异诚实空态；`催化/主因` 保留 `—` 且注明无源。

未改动：`src/` 因子/选股/信号/交易逻辑、`data/` 任何库文件、`orchestrator/`、`scripts/`、`DashboardView.tsx`/`DataView.tsx`/`BacktestView.tsx`/`SettingsView.tsx`/`common/*`/`layout/*`/`views/sec-three`、后端除 `web/server.py` 外文件、`styles.css`、任何 DS-DEV-298 D1-C 因子表现逻辑。未执行 `git checkout/restore/reset/add/commit/push/merge`。

## 2. 实现口径（对应派单 §一）

- 数据源：仅 `selection_results`（已有库）+ `stock_meta` 取名称（同库只读）；无新增采集、无写库、无 schema 变更。
- 当前批次：`date` 参数为空时取 `MAX(date(ts))`；指定 `date` 时取该日 `MAX(date(ts))`（按日粒度）。
- 对照批次：`MAX(date(ts)) < current_date` 的最近前一有数据日；无则 `has_prev=false`，`prev_date/prev_batch/prev_count=null`，`entered/dropped=[]`，计数 0，诚实降级（不伪造）。
- 对比集合：按 `code` 去重（同日同 code 取 `MIN(rank)` 行；score/batch 用同 code 同日按 `rank ASC,id DESC LIMIT 1` 的相关子查询取值），避免旧日期重复行污染。
- 新进 Top 榜：当前有、上期无（`has_prev=true` 时才计算）；按本期 rank 升序取前 N=20；字段含 `code,name,rank,score,current_rank,current_score,prev_rank(null),prev_score(null)`。
- 跌出 Top 榜：上期有、当前无；按上期 rank 升序取前 N=20；字段含 `code,name,rank,score,prev_rank,prev_score,current_rank(null),current_score(null)`。
- 名称：`COALESCE(NULLIF(TRIM(m.name),''), s.code)`；前端也兜底显示 code。
- 催化/主因：库内无来源字段，本单不编造、不映射；前端固定显示 `—`，表头/extra 标注“催化/主因无源（—）”。排名迁移 slope 仍保持现状占位（不在本单范围）。
- `verification_status`：固定 `未验证 · 仅供研究参考`（`UNVERIFIED`），不宣称验收 PASS。

## 3. 数据口径声明

- 本单只读消费 `data/fusiontrader.db` 已有 `selection_results`（字段 `ts,batch,code,rank,score,...,source`）与 `stock_meta(code,name)`；不新增采集、不写库、不改选股/因子/信号逻辑。
- “当前/对照批次”按 `date(ts)` 日粒度选取：当前=最新（或指定）日期；对照=前一有数据日期；非“同日多 batch 全量对比”。
- `count/entered_count/dropped_count` 为该日按 code 去重后的真实计数；`entered/dropped` 返回前 20 条展示（按对应侧 rank 升序），count 为全量差异数。
- 无对照批次（`has_prev=false`）时：`prev_date/prev_batch/prev_count=null`，`entered/dropped=[]`，`entered_count/dropped_count=0`，前端显示 `—/无对照批次`；不把“仅一个批次”伪造成新进/跌出。
- `score=null` 保持 null（前端显示 `—`）；不把 null/空转成 0。排名缺失显示 `—`。
- 催化/主因无真实数据源字段：固定 `—`，不得编造。

## 4. 指标来源声明

| 字段/展示 | 来源 | 口径/说明 |
|---|---|---|
| current_date/prev_date | `selection_results.ts` (`date(ts)`) | 只读 SQL `MAX(date(ts))` |
| current_batch/prev_batch | `selection_results.batch` | 同日同 code 取 `rank ASC,id DESC LIMIT 1` 对应 batch |
| code/rank/score | `selection_results.code/rank/score` | 按 code 去重：`MIN(rank)`；score 取同 code 同日 rank 最小行（`rank ASC,id DESC`）并 `round(...,6)` |
| name | `stock_meta.name` | 只读 join；空名回退 code |
| entered/dropped | selection_results 当前日/对照日集合差 | 新进=本期有上期无；跌出=上期有本期无；前20按对应 rank 升序 |
| 催化/主因 | 无源 | 固定 `—`（明确无源，不伪造） |
| 排名迁移 slope | 无源/本单不做 | 保持现状占位，不宣称已接通 |

## 5. 未成交未执行记录

- 本单未执行任何交易、未写库、未新增采集、未改因子/选股/信号/模拟盘/实盘逻辑。
- 未执行 `git add` / `git commit` / `git push` / `git merge` / `git checkout` / `git restore` / `git reset`。
- 未重启 8788（现存 8788 为旧进程，非本次代码）；未对 8788 做渲染验收。渲染验证使用临时本地 preview+临时后端（见证据）。
- 未修改 `虚拟团队/流转/00-任务闭环索引.md`、`虚拟团队/05-台账.md`（PM 权限）。
- 未跑 DS-QA-274 正式复核（QA 角色）；未登记/未 close（PM）。

## 6. 取证（原始命令/输出）

### 6.1 环境/范围元信息

```text
=== pwd ===
/home/super/workbuddy/fusion-trade
=== HEAD ===
0129e46
=== git status (scoped) ===
 M web/server.py
 M web/src/api.ts
 M web/src/components/WatchView.tsx
=== diff stat ===
 web/server.py                    | 123 +++++++++++++++++++++++++++++++++++++++
 web/src/api.ts                   |  29 +++++++++
 web/src/components/WatchView.tsx |  56 ++++++++++--------
 3 files changed, 184 insertions(+), 24 deletions(-)
=== diff numstat ===
123	0	web/server.py
29	0	web/src/api.ts
32	24	web/src/components/WatchView.tsx
=== diff check ===
EXIT:0
=== md5sum ===
369974c65cd86c0eef407272a54a432e  web/server.py
1e116ddc2f89ce1b1319d3dd619854ce  web/src/api.ts
a82a8a455003552ff63f0dfdd9e16f4b  web/src/components/WatchView.tsx
=== size mtime ===
web/server.py 162682 2026-12-12 17:20:50.643329456 +0800
web/src/api.ts 28025 2026-12-12 16:55:32.204983640 +0800
web/src/components/WatchView.tsx 42744 2026-12-12 16:59:59.554030492 +0800
```

### 6.2 SQLite 只读实查（selection_results）

```text
=== sqlite proof latest5 ===
[["2026-12-11", 30, 30, "S3-20261211204752", "S3-20261211204752"], ["2026-12-10", 30, 30, "S3-20261210212117", "S3-20261210212117"], ["2026-12-09", 30, 30, "S3-20261209220121", "S3-20261209220121"], ["2026-12-08", 30, 30, "S3-20261208213024", "S3-20261208213024"], ["2026-12-07", 30, 30, "S3-20261207205448", "S3-20261207205448"]]
=== selection_compare fields/shape ===
keys= ['current_date', 'current_batch', 'prev_date', 'prev_batch', 'has_prev', 'current_count', 'prev_count', 'entered_count', 'dropped_count', 'entered', 'dropped', 'verification_status']
current_date= 2026-12-11 prev_date= 2026-12-10 has_prev= True
prev_count= 30 current_count= 30 entered_count= 0 dropped_count= 0
verification_status= 未验证 · 仅供研究参考
```

补充（实查）：`selection_results` 列含 `id,ts,batch,code,rank,score,factor_contributions,factor_library_status,source`；`stock_meta` 中相关 code 无空名、无缺失 code（本次只读查询结果：name null/空=0，codes without stock_meta=0）。2026-11-02 同日存在多 batch（历史），接口按 date 粒度并按 code 去重。

### 6.3 `/api/selection/compare` 实测（真实函数调用/等价接口输出）

```text
=== py_compile ===
EXIT:0
=== selection_compare default ===
{"current_date": "2026-12-11", "current_batch": "S3-20261211204752", "prev_date": "2026-12-10", "prev_batch": "S3-20261210212117", "has_prev": true, "current_count": 30, "prev_count": 30, "entered_count": 0, "dropped_count": 0, "verification_status": "未验证 · 仅供研究参考"}
=== selection_compare 2026-12-10 ===
{"current_date": "2026-12-10", "current_batch": "S3-20261210212117", "prev_date": "2026-12-09", "prev_batch": "S3-20261209220121", "has_prev": true, "current_count": 30, "prev_count": 30, "entered_count": 8, "dropped_count": 8, "verification_status": "未验证 · 仅供研究参考"}
entered_sample= [{"code": "sz.000721", "name": "西安饮食", "rank": 16, "score": 2.551841, "current_rank": 16, "current_score": 2.551841, "prev_rank": null, "prev_score": null}, {"code": "sz.301611", "name": "珂玛科技", "rank": 19, "score": 2.281303, "current_rank": 19, "current_score": 2.281303, "prev_rank": null, "prev_score": null}]
dropped_sample= [{"code": "sh.600059", "name": "古越龙山", "rank": 7, "score": 3.009112, "prev_rank": 7, "prev_score": 3.009112, "current_rank": null, "current_score": null}, {"code": "sz.000521", "name": "长虹美菱", "rank": 9, "score": 2.83125, "prev_rank": 9, "prev_score": 2.83125, "current_rank": null, "current_score": null}]
=== selection_compare 2026-11-02 single batch ===
{"current_date": "2026-11-02", "current_batch": "S3-20261102171019", "prev_date": null, "prev_batch": null, "has_prev": false, "current_count": 2, "prev_count": null, "entered_count": 0, "dropped_count": 0, "entered": [], "dropped": [], "verification_status": "未验证 · 仅供研究参考"}
=== sqlite proof ===
/bin/bash: 行 28: sqlite3: 未找到命令
```

说明：以上为在仓库 `.venv` 下直接调用 `web.server.selection_compare()` 的真实输出（与 FastAPI 路由同一函数）；同时用临时 uvicorn(127.0.0.1:8791) 做了 HTTP GET 实测，返回与下列一致（已在会话中执行并留存 /tmp 证据后关闭临时进程）。

HTTP GET（临时 uvicorn 127.0.0.1:8791，已关闭）：

`GET /api/selection/compare`：
```json
{
    "current_date": "2026-12-11",
    "current_batch": "S3-20261211204752",
    "prev_date": "2026-12-10",
    "prev_batch": "S3-20261210212117",
    "has_prev": true,
    "current_count": 30,
    "prev_count": 30,
    "entered_count": 0,
    "dropped_count": 0,
    "entered": [],
    "dropped": [],
    "verification_status": "未验证 · 仅供研究参考"
}
```

`GET /api/selection/compare?date=2026-12-10`（前2条样本）：
```json
{
    "current_date": "2026-12-10",
    "current_batch": "S3-20261210212117",
    "prev_date": "2026-12-09",
    "prev_batch": "S3-20261209220121",
    "has_prev": true,
    "current_count": 30,
    "prev_count": 30,
    "entered_count": 8,
    "dropped_count": 8,
    "entered": [
        {
            "code": "sz.000721",
            "name": "西安饮食",
            "rank": 16,
            "score": 2.551841,
            "current_rank": 16,
            "current_score": 2.551841,
            "prev_rank": null,
            "prev_score": null
        },
        {
            "code": "sz.301611",
            "name": "珂玛科技",
            "rank": 19,
            "score": 2.281303,
            "current_rank": 19,
            "current_score": 2.281303,
            "prev_rank": null,
            "prev_score": null
        }
    ],
    "dropped": [
        {
            "code": "sh.600059",
            "name": "古越龙山",
            "rank": 7,
            "score": 3.009112,
            "prev_rank": 7,
            "prev_score": 3.009112,
            "current_rank": null,
            "current_score": null
        },
        {
            "code": "sz.000521",
            "name": "长虹美菱",
            "rank": 9,
            "score": 2.83125,
            "prev_rank": 9,
            "prev_score": 2.83125,
            "current_rank": null,
            "current_score": null
        }
    ],
    "verification_status": "未验证 · 仅供研究参考"
}
```

`GET /api/selection/compare?date=2026-11-02`（单批次诚实降级）：
```json
{
    "current_date": "2026-11-02",
    "current_batch": "S3-20261102171019",
    "prev_date": null,
    "prev_batch": null,
    "has_prev": false,
    "current_count": 2,
    "prev_count": null,
    "entered_count": 0,
    "dropped_count": 0,
    "entered": [],
    "dropped": [],
    "verification_status": "未验证 · 仅供研究参考"
}
```

### 6.4 前端构建/类型检查（真实输出）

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
dist/assets/index-Dz3XezuC.js   2,319.93 kB │ gzip: 747.00 kB

(!) Some chunks are larger than 500 kB after minification. Consider:
- Using dynamic import() to code-split the application
- Use build.rollupOptions.output.manualChunks to improve chunking: https://rollupjs.org/configuration-options/#output-manualchunks
- Adjust chunk size limit for this warning via build.chunkSizeWarningLimit.
✓ built in 19.68s
```

### 6.5 git diff（scoped）

```text
diff --git a/web/server.py b/web/server.py
index 9e4d74c..49ec64f 100644
--- a/web/server.py
+++ b/web/server.py
@@ -778,10 +778,133 @@ def selection_results(date: str = ""):
         }
     finally:
         conn.close()
 
 
+
+@app.get("/api/selection/compare")
+def selection_compare(date: str = ""):
+    """DS-DEV-300 D1-D：跨 batch 选股结果对比（只读）。
+
+    - current = 指定 date(ts) 或库内最新 date(ts)
+    - prev = current 之前最近一个有 selection_results 的 date(ts)
+    - 只读 prod_ro()；无写库；不改选股/因子/信号逻辑
+    - 仅 1 个批次：has_prev=false，prev_* 为 null，entered/dropped 为空（诚实降级）
+    - 催化/主因库无源字段：不返回伪造值（前端固定显示 —）
+    """
+    req = (date or "").strip()
+    conn = prod_ro()
+    try:
+        if req:
+            current_date = conn.execute(
+                "SELECT MAX(date(ts)) FROM selection_results WHERE date(ts)=?",
+                (req,),
+            ).fetchone()[0]
+        else:
+            current_date = conn.execute("SELECT MAX(date(ts)) FROM selection_results").fetchone()[0]
+
+        prev_date = None
+        if current_date:
+            prev_date = conn.execute(
+                "SELECT MAX(date(ts)) FROM selection_results WHERE date(ts) < ?",
+                (current_date,),
+            ).fetchone()[0]
+
+        def _rows_for(d):
+            if not d:
+                return [], None
+            rows = conn.execute(
+                """SELECT s.code, MIN(s.rank) AS rank,
+                          (SELECT s2.score FROM selection_results s2
+                            WHERE date(s2.ts)=? AND s2.code=s.code
+                            ORDER BY s2.rank ASC, s2.id DESC LIMIT 1) AS score,
+                          (SELECT s2.batch FROM selection_results s2
+                            WHERE date(s2.ts)=? AND s2.code=s.code
+                            ORDER BY s2.rank ASC, s2.id DESC LIMIT 1) AS batch,
+                          COALESCE(NULLIF(TRIM(m.name), ''), s.code) AS name
+                     FROM selection_results s
+                     LEFT JOIN stock_meta m ON m.code = s.code
+                    WHERE date(s.ts)=?
+                    GROUP BY s.code
+                    ORDER BY rank ASC""",
+                (d, d, d),
+            ).fetchall()
+            batch_val = None
+            if rows:
+                batch_val = rows[0][3]
+            else:
+                r = conn.execute(
+                    "SELECT batch FROM selection_results WHERE date(ts)=? ORDER BY rank ASC, id DESC LIMIT 1",
+                    (d,),
+                ).fetchone()
+                batch_val = r[0] if r else None
+            items = []
+            for r in rows:
+                items.append({
+                    "code": r[0],
+                    "name": r[4],
+                    "rank": r[1],
+                    "score": None if r[2] is None else round(float(r[2]), 6),
+                    "batch": r[3],
+                })
+            return items, batch_val
+
+        cur_items, current_batch = _rows_for(current_date)
+        prev_items, prev_batch = _rows_for(prev_date)
+
+        prev_map = {it["code"]: it for it in prev_items}
+        cur_map = {it["code"]: it for it in cur_items}
+
+        entered = []
+        dropped = []
+        if prev_date is not None:
+            for it in cur_items:
+                if it["code"] not in prev_map:
+                    entered.append({
+                        "code": it["code"],
+                        "name": it["name"],
+                        "rank": it["rank"],
+                        "score": it["score"],
+                        "current_rank": it["rank"],
+                        "current_score": it["score"],
+                        "prev_rank": None,
+                        "prev_score": None,
+                    })
+            for it in prev_items:
+                if it["code"] not in cur_map:
+                    dropped.append({
+                        "code": it["code"],
+                        "name": it["name"],
+                        "rank": it["rank"],
+                        "score": it["score"],
+                        "prev_rank": it["rank"],
+                        "prev_score": it["score"],
+                        "current_rank": None,
+                        "current_score": None,
+                    })
+        entered_count = len(entered)
+        dropped_count = len(dropped)
+        entered = sorted(entered, key=lambda x: (x["current_rank"] is None, x["current_rank"] if x["current_rank"] is not None else 10**9))[:20]
+        dropped = sorted(dropped, key=lambda x: (x["prev_rank"] is None, x["prev_rank"] if x["prev_rank"] is not None else 10**9))[:20]
+
+        return {
+            "current_date": current_date,
+            "current_batch": current_batch,
+            "prev_date": prev_date,
+            "prev_batch": prev_batch,
+            "has_prev": prev_date is not None,
+            "current_count": len(cur_items),
+            "prev_count": len(prev_items) if prev_date is not None else None,
+            "entered_count": entered_count,
+            "dropped_count": dropped_count,
+            "entered": entered,
+            "dropped": dropped,
+            "verification_status": UNVERIFIED,
+        }
+    finally:
+        conn.close()
+
 @app.get("/api/signals")
 def signals_api(date: str = ""):
     """个股信号（DS-DEV-034 R-B）：signals 只读。
 
     - 按 `date(ts)` 过滤（禁 `ts LIKE '%日期%'`）；`data_date` = MAX(date(ts))
diff --git a/web/src/api.ts b/web/src/api.ts
index 894892b..a4f9496 100644
--- a/web/src/api.ts
+++ b/web/src/api.ts
@@ -22,10 +22,36 @@ export type SelectionResultsResp = {
   count: number;
   items: SelectionResultItem[];
   verification_status: string;
 };
 
+export type SelectionCompareRow = {
+  code: string;
+  name: string | null;
+  rank?: number | null;
+  score?: number | null;
+  current_rank?: number | null;
+  current_score?: number | null;
+  prev_rank?: number | null;
+  prev_score?: number | null;
+};
+
+export type SelectionCompareResp = {
+  current_date: string | null;
+  current_batch: string | null;
+  prev_date: string | null;
+  prev_batch: string | null;
+  has_prev: boolean;
+  current_count: number;
+  prev_count: number | null;
+  entered_count: number;
+  dropped_count: number;
+  entered: SelectionCompareRow[];
+  dropped: SelectionCompareRow[];
+  verification_status: string;
+};
+
 export type UniverseResp = {
   rebalance_dates: string[];
   rebalance_date: string;
   distinct_included_total: number;
   period_included: number;
@@ -339,10 +365,13 @@ export const api = {
   // R-A (DS-DEV-030 续令②)：标的搜索（stock_meta 代码+名称模糊）
   search: (q: string) => get<SearchResp>(`/api/search?q=${encodeURIComponent(q)}`),
   // DS-DEV-035 返工 B-1：选股结果 + 日期维度（data_date / data_date_lag）
   selectionResults: (date: string = '') =>
     get<SelectionResultsResp>(`/api/selection/results?date=${encodeURIComponent(date)}`),
+
+  selectionCompare: (date: string = '') =>
+    get<SelectionCompareResp>(`/api/selection/compare?date=${encodeURIComponent(date)}`),
 };
 
 export type ReviewResp = {
   n_trades: number;
   n_abandoned: number;
diff --git a/web/src/components/WatchView.tsx b/web/src/components/WatchView.tsx
index a8685da..cbdab4e 100644
--- a/web/src/components/WatchView.tsx
+++ b/web/src/components/WatchView.tsx
@@ -24,10 +24,11 @@ export const WatchView: React.FC = () => {
   const { state, dispatch } = useApp();
   const sub = state.activeSub;
 
   const [selection, setSelection] = useState<any>(null);
   const [signals, setSignals] = useState<any>(null);
+  const [compare, setCompare] = useState<any>(null);
   const [equity, setEquity] = useState<any>(null);
   const [trades, setTrades] = useState<any[]>([]);
   const [review, setReview] = useState<any>(null);
   // D1-C：/api/panorama → factor_validation_results / factors（只读真实源；R-C1 禁上前台数值）
   const [panoramaData, setPanoramaData] = useState<any>(null);
@@ -65,10 +66,15 @@ export const WatchView: React.FC = () => {
     }).catch(() => {});
     api.signals().then((r) => {
       setSignals(r);
       loadNames((r.items ?? []).map((x: any) => x.code));
     }).catch(() => {});
+    api.selectionCompare().then((r) => {
+      setCompare(r);
+      const codes = [...(r.entered ?? []).map((x: any) => x.code), ...(r.dropped ?? []).map((x: any) => x.code)];
+      loadNames(codes);
+    }).catch(() => setCompare(null));
     api.accountEquity().then(setEquity).catch(() => setEquity(null));
     api.trades().then((t) => {
       setTrades(t.items);
       setSimTrades(t.items);
       dispatch({ type: 'SET_TRADES', trades: t.items });
@@ -234,46 +240,48 @@ export const WatchView: React.FC = () => {
       return DSH;
     };
     return (
     <>
       <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 'calc(8px * var(--density))', marginBottom: 'calc(8px * var(--density))' }}>
-        {/* 批次对比（sg：当前批次实值；对照批次无第二个 run → 其余如实 —） */}
-        <Card size="small" title="批次对比" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>对照批次未运行</span>}>
+        {/* 批次对比（真实跨 batch 对比；无对照批次诚实 —） */}
+        <Card size="small" title="批次对比" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>{compare?.has_prev ? '当前 / 对照批次' : '无对照批次'}</span>}>
           <SgGrid cols={2} items={[
-            { k: '当前批次', v: selection?.data_date ?? DSH },
-            { k: '对照批次', v: DSH },
-            { k: '候选池', v: selection?.count ?? DSH },
-            { k: '新进 / 跌出', v: DSH },
+            { k: '当前批次', v: [compare?.current_date, compare?.current_batch].filter((x: any) => typeof x === 'string' && x.trim() !== '').join(' · ') || DSH },
+            { k: '对照批次', v: compare?.has_prev ? ([compare?.prev_date, compare?.prev_batch].filter((x: any) => typeof x === 'string' && x.trim() !== '').join(' · ') || DSH) : DSH },
+            { k: '候选池', v: compare?.current_count ?? DSH },
+            { k: '新进 / 跌出', v: compare?.has_prev ? `${compare?.entered_count ?? DSH} / ${compare?.dropped_count ?? DSH}` : DSH },
           ]} />
         </Card>
 
-        {/* 新进 Top 榜 4 列（双批次对照无源如实空表） */}
-        <Card size="small" title="新进 Top 榜" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>点击行看个股</span>}>
+        {/* 新进 Top 榜 4 列：本期有、上期无；催化/主因无源说明，显 — */}
+        <Card size="small" title="新进 Top 榜" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>点击行看个股 · 催化/主因无源（—）</span>}>
           <Table
-            rowKey={(r: any) => r.k} size="small" bordered pagination={false}             dataSource={[]}
-            onRow={(r: any) => ({ onClick: () => openStock(r.code ?? r.a), style: { cursor: 'pointer' } })}
-            locale={{ emptyText: '需两批次对照（仅一个批次在库）——如实空态' }}
+            rowKey={(r: any) => r.code} size="small" bordered pagination={false}
+            dataSource={Array.isArray(compare?.entered) ? compare.entered : []}
+            onRow={(r: any) => ({ onClick: () => openStock(r.code), style: { cursor: 'pointer' } })}
+            locale={{ emptyText: compare?.has_prev ? '当前/对照批次无新进差异——如实空态' : '需两批次对照（仅一个批次在库）——如实空态' }}
             columns={[
-              { title: '代码/名称', dataIndex: 'a', render: () => DSH },
-              { title: '本期分', dataIndex: 'b', render: () => DSH },
-              { title: '上期排名', dataIndex: 'c', render: () => DSH },
-              { title: '催化', dataIndex: 'd', render: () => DSH },
+              { title: '代码/名称', dataIndex: 'a', render: (_: any, r: any) => (typeof r?.name === 'string' && r.name.trim() !== '') ? r.name : ((typeof r?.code === 'string' && r.code.trim() !== '') ? r.code : DSH) },
+              { title: '本期分', dataIndex: 'b', render: (_: any, r: any) => r?.current_score === null || r?.current_score === undefined ? DSH : r.current_score },
+              { title: '上期排名', dataIndex: 'c', render: (_: any, r: any) => r?.prev_rank === null || r?.prev_rank === undefined ? DSH : r.prev_rank },
+              { title: '催化', dataIndex: 'd', render: () => DSH },   // 催化无源：不伪造
             ]}
           />
         </Card>
 
-        {/* 跌出 Top 榜 4 列 */}
-        <Card size="small" title="跌出 Top 榜" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>点击行看个股</span>}>
+        {/* 跌出 Top 榜 4 列：上期有、本期无；催化/主因无源说明，显 — */}
+        <Card size="small" title="跌出 Top 榜" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>点击行看个股 · 催化/主因无源（—）</span>}>
           <Table
-            rowKey={(r: any) => r.k} size="small" bordered pagination={false}             dataSource={[]}
-            onRow={(r: any) => ({ onClick: () => openStock(r.code ?? r.a), style: { cursor: 'pointer' } })}
-            locale={{ emptyText: '需两批次对照（仅一个批次在库）——如实空态' }}
+            rowKey={(r: any) => r.code} size="small" bordered pagination={false}
+            dataSource={Array.isArray(compare?.dropped) ? compare.dropped : []}
+            onRow={(r: any) => ({ onClick: () => openStock(r.code), style: { cursor: 'pointer' } })}
+            locale={{ emptyText: compare?.has_prev ? '当前/对照批次无跌出差异——如实空态' : '需两批次对照（仅一个批次在库）——如实空态' }}
             columns={[
-              { title: '代码/名称', dataIndex: 'a', render: () => DSH },
-              { title: '上期分', dataIndex: 'b', render: () => DSH },
-              { title: '本期排名', dataIndex: 'c', render: () => DSH },
-              { title: '主因', dataIndex: 'd', render: () => DSH },
+              { title: '代码/名称', dataIndex: 'a', render: (_: any, r: any) => (typeof r?.name === 'string' && r.name.trim() !== '') ? r.name : ((typeof r?.code === 'string' && r.code.trim() !== '') ? r.code : DSH) },
+              { title: '上期分', dataIndex: 'b', render: (_: any, r: any) => r?.prev_score === null || r?.prev_score === undefined ? DSH : r.prev_score },
+              { title: '本期排名', dataIndex: 'c', render: (_: any, r: any) => r?.current_rank === null || r?.current_rank === undefined ? DSH : r.current_rank },
+              { title: '主因', dataIndex: 'd', render: () => DSH },   // 主因无源：不伪造
             ]}
           />
         </Card>
       </div>
```

### 6.6 渲染烟测（临时 preview + 临时后端，非 8788）

- 方式：`vite preview --host 127.0.0.1 --port 4175`（构建产物）+ 临时 uvicorn `127.0.0.1:8790`（含本次后端改动）；Playwright 路由拦截 `/api/**` 到 8790，并将 `/api/selection/compare` 固定带 `date=2026-12-10` 以验证“有新进/跌出差异”渲染。
- 结果（程序化抽取）：
  - compare 卡：`当前批次 2026-12-10 · S3-20261210212117` / `对照批次 2026-12-09 · S3-20261209220121` / `候选池 30` / `新进 / 跌出 8 / 8`，extra=`当前 / 对照批次`。
  - 新进 Top 榜表头：`代码/名称 / 本期分 / 上期排名 / 催化`；首行样本 `西安饮食 / 2.551841 / — / —`（8 行，dsh_cells=16，符合上期排名+催化两列为 —）。
  - 跌出 Top 榜表头：`代码/名称 / 上期分 / 本期排名 / 主因`；首行样本 `古越龙山 / 3.009112 / — / —`（8 行，dsh_cells=16，符合本期排名+主因两列为 —）。
- 证据截图：`/tmp/opencode/ds-dev-300/rendered-cmp-nonempty.png`（临时环境截图；非 8788 生产进程页面）。
- 限制：未重启/未验证 8788（8788 为既有进程，旧代码）；未做原型逐页同视口截图对照（本单只读 UI 小范围，且 8788 未重启）。此项标记 UNVERIFIED。

## 7. 验收判据自检（开发自检，非 QA/PM 裁定）

- E1：PASS（代码/实测）。`/api/selection/compare` 只读返回真实对比；默认 latest=2026-12-11、prev=2026-12-10；date=2026-12-10 返回 8/8 差异；date=2026-11-02 单批次 `has_prev=false`、prev_* null、prev_count null、entered/dropped 空。
- E2：PASS（代码+临时渲染烟测）。新进/跌出表展示真实差异；`催化/主因` 固定 `—` 且 extra/注释注明无源。正式 UI 验收以 PM/QA 为准。
- E3：PASS（代码+临时渲染烟测）。批次对比卡显示真实日期/batch/计数；无对照显示 `无对照批次` 与 `—`；不再有“对照批次未运行”硬编码。
- E4：PASS。`npm run build`（含 `tsc --noEmit`）通过，原始输出已贴。
- E5：PASS（范围自检）。仅 3 个白名单文件变更；未触达 `src/`、`data/`、`orchestrator/`、`scripts/`、其他 views/common/layout/backend。
- R1/R2/R3：PASS（代码约束）。不伪造催化/主因；无对照批次诚实降级；不改 DS-DEV-298 已接通因子表现与既有 top/pos/attr/trade。
- R11：适用；本交付供 QA 出 DS-QA-274 独立复核，PM 不写复核报告。

## 8. 冲突 / 风险 / 未验证

- 仓库存在大量与本单无关的 pre-existing dirty/untracked 变更（见全局 `git status`，未触碰）。本次仅对 3 个白名单文件负责；交付证据使用 scoped diff。
- 8788 线上进程（pid 1576，旧代码）未重启，故**未在 8788 做最终渲染验收**（UNVERIFIED）。PM/QA 若需 8788 验收，需在授权下重启/部署；本单未执行。
- 渲染烟测为临时 preview+临时后端+Playwright 路由拦截，证明渲染路径与数据绑定；非 8788 实盘页面截图。
- 2026-12-11 vs 2026-12-10 实际 entered/dropped 为 0（真实差异为空）——已如实空态展示；2026-12-10 vs 2026-12-09 有 8/8 差异用于证明非空渲染。
- `prev_count` 在无对照批次时返回 `null`（前端显示 `—`）；这是诚实降级，不是伪造 0。
- 未执行 DS-QA-274、未 PM 验收、未入库。

## 9. 回滚点

- 代码回滚（仅本单范围，需 PM 授权）：`web/server.py`、`web/src/api.ts`、`web/src/components/WatchView.tsx` 中 DS-DEV-300 变更块；本单无 DB/数据变更，无迁移回滚。
- 本交付件可由 PM 按流程处理；开发不自行回滚他人未提交改动。

## 10. 请求 PM 动作（不代办）

1. PM 按 R11 安排 QA 出 `复核报告-DS-QA-274-*.md`（独立复核）。
2. PM 在 8788/目标环境按需验收渲染（本单未重启 8788）。
3. PM 验收通过后逐文件 `git add` 本单 3 个代码文件 + 本交付件（如需）并提交/推送；开发不执行。
4. PM 更新索引/台账/验收结论（PM 权限）。
