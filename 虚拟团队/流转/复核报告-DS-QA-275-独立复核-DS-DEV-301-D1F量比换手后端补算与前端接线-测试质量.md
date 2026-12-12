# 复核报告：DS-QA-275 · 独立复核 DS-DEV-301（D1-F 量比+换手后端补算与前端接线）

**产出会话：测试/质量**（R11 复核报告唯一合法产出者）
**复核对象**：DS-DEV-301 / #625（D1-F）交付件 + `web/server.py` / `web/src/api.ts` / `web/src/components/WatchView.tsx`
**对应判据**：派单 `虚拟团队/流转/派单-DS-DEV-301-D1-F量比换手后端补算与前端接线-开发.md` §四 E1-E5 / R1-R3（handoff 正文给定；本单无独立复核单文件）；PM 粗评 19:08（仅参考，不采信）
**本报告 mtime**：2026-12-12 19:13 (+0800)，晚于粗评 19:08:18 / 交付 19:06:45 / 派单 18:59:05（R11.1 满足）
**独立性声明**：按 E1-E5/R1-R3 独立重跑，不采信开发/PM 自述；QA 自跑直接函数调用、DB 只读复算、build、curl，命令+输出落 `data/qa275/`；QA 未改代码/数据/台账、未 commit/push/add -A。

## 结论：**PASS_WITH_CAVEAT（放行，附 8788 未重启渲染未验之保留项）**

| 判据 | 结论 |
|---|---|
| E1 后端只读接口返回真实量比/换手；mode=ro+query_only；无写库 | 通过 |
| E2 量比=当日量/前5日均量，与 stock_daily.volume 复算一致 | 通过 |
| E3 换手=成交量/流通股本，与 daily_market_cap 复算一致；无流通股本显空态 | 通过 |
| E4 空态诚实（无行情/无流通股本）、diff 仅声明文件、R-C1 未破、其他 D1 区未改 | 通过 |
| E5 build/tsc 通过、后端三场景（有数据/无流通股/无行情）可复现 | 通过 |
| R1/R2/R3（不写库/不改因子选股信号/不扩大 D1 范围/不伪造） | 全拒（红线 0） |
| **8788 线上实渲染** | **UNVERIFIED（未重启，旧进程 pid 1576）** |

**一层结论**：E1-E5/R1-R3 全部达标。QA 直接函数调用（reload 当前源码，与 FastAPI 路由同一函数 `selection_metrics`）复跑三场景全过；QA 独立只读 SQL 逐位复算量比/换手与 API 样本吻合；新增行零写库、mode=ro+query_only 未破；前端 metrics 接线 null→`—` 空态、R-C1 三列未破；build 0、diff-check 0；改动限白名单 3 文件。

**二层结论（CAVEAT 核心）**：QA 独立 curl `http://127.0.0.1:8788/api/selection/metrics` 返回 `{"detail":"Not Found"}`——证实 8788 现存进程（pid 1576，12月11启动）为**旧代码、未重启**，新端点未在该进程路由中。故 **8788 线上渲染 UNVERIFIED**，按 handoff「如实标注不得以 PASS 代替」，本单不给纯 PASS，记 PASS_WITH_CAVEAT。功能证据来自直接函数同函数 + DB 只读复算 + build；临时 preview 烟测非 8788 生产页面。

**三层结论**：CAVEAT 属部署/环境验证缺口，非代码缺陷；解除条件=授权下重启/部署 8788 后线上渲染验收。QA 不代重启、不代签 close。

---

## 一、独立实证（QA 自跑命令与原样输出，落 `data/qa275/`）

### E1 三场景（直接函数调用，reload 当前源码）
```
$ .venv/bin/python -c "sys.path.insert(0,'web'); import server; server.selection_metrics(d)"
has_metrics=True
(default)    data_date=2026-12-11 asof=2026-12-10 items_n=30 status=未验证·仅供研究参考
  SAMPLE={"code":"sh.600410","trade_date":"2026-12-10","vol_ratio":0.923972,"turnover":33.366055}
2026-11-02  data_date=2026-11-02 asof=2026-11-02 items_n=2
  SAMPLE={"code":"sh.600000","trade_date":"2026-11-02","vol_ratio":1.594222,"turnover":0.349555}
2026-11-01  data_date=None asof=2026-10-30 items_n=0 status=未验证·仅供研究参考（无选股→空态不报错）
```

### E2/E3 QA 独立 DB 复算（mode=ro + query_only=1）
```
QA_RECOMPUTE  sh.600410 2026-12-10 vol=365857024 prior5=[316364192,371784224,453525408,423320000,414812960] vol_ratio=0.923972
QA_RECOMPUTE  circulating_mv=30515447027.89 close=27.83 turnover=33.366055
  API_SAMPLE vol_ratio=0.923972 turnover=33.366055 → 逐位吻合
QA_RECOMPUTE2 sh.601579 vol_ratio=2.075919 turnover=17.186548
  API=2.075919/17.186548 → 逐位吻合
QUERY_ONLY=1
```
量比=当日量/前5日均量、换手=成交量/(circulating_mv/close)×100%，两样本逐位复现，无造数。

### 8788 线上实渲染核对（UNVERIFIED）
```
$ curl -s http://127.0.0.1:8788/api/selection/metrics → {"detail":"Not Found"}
$ ps aux | grep uvicorn.*8788 → pid 1576  .venv/bin/uvicorn web.server:app --host 0.0.0.0 --port 8788  启动于 12月11
```
证实 8788 未重启（旧进程），metrics 端点未生效；开发交付件自述「未重启 8788、渲染为临时 preview 烟测」经 QA 独立 curl 坐实。

### E4 前端/范围/R-C1
```
$ git diff HEAD --numstat -- web/server.py web/src/api.ts web/src/components/WatchView.tsx
  → 83 0 / 18 0 / 4 2  （白名单 3 文件内）
$ 新增行 grep -iE 'INSERT|UPDATE |DELETE |to_sql|create table' → 零命中（无写库）
$ grep 'mode=ro' web/server.py → prod_ro() 双保险（R1 未破）
$ R-C1 三列 render:()=>DSH 计数=3（IC均值/ICIR/IC>0占比，未破）
$ 前端接线：WatchView L67 api.selectionMetrics().then(setMetrics)；L214/L215 量比/换手 m?.vol_ratio==null?DSH:... / m?.turnover==null?DSH:...%（null→—空态）
```

### E5 build / diff-check / 交付件
```
$ cd web && npm run build → BUILD_EXIT=0，✓ built in 23.08s（仅既有 chunk>500KB warning）
$ git diff --check → DIFFCHECK_EXIT=0，size=0
$ 交付件首行：# 交付：DS-DEV-301；三必答 grep '^## 3/4/5' = 3
```

---

## 二、登记项 / 观察（不阻断）

1. **8788 未重启 = CAVEAT（已在结论标注）**：线上 pid 1576 为旧代码，`/api/selection/metrics` 返回 Not Found；8788 实渲染 UNVERIFIED，不得以 PASS 代替。解除需授权重启/部署后 QA/PM 再验。
2. **临时渲染烟测非生产**：交付件 §6.5 的临时 preview+后端渲染证明数据绑定，非 8788 生产页面，QA 不据此判 8788 已验。
3. **数据 1 日滞后**：`data_date`=选股日、`asof_trade_date`=实际行情交易日（12-11 选股→12-10 行情），交付件已声明、接口如实返回两字段，非缺陷。
4. **pre-existing 脏工作区**：orchestrator/state/tasks 等未提交变更为他人/前序单，本单仅负责白名单 3 文件，未触碰、未回退。

## 三、边界声明

QA 未改代码/数据/交付/纲领/台账/索引，未 commit/push、未 `git add . -A`，未重启 8788，未代签 PM close。本报告结论 PASS_WITH_CAVEAT 供 PM 结案评审对照；8788 渲染验收须 PM 在授权下另行安排。

*测试/质量 · 2026-12-12 · DS-QA-275 · DS-DEV-301 R11 独立复核 PASS_WITH_CAVEAT*
