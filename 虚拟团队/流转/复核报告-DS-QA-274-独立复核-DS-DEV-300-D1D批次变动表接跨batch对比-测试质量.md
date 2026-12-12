# 复核报告：DS-QA-274 · 独立复核 DS-DEV-300（D1-D 批次变动表接跨 batch 对比）

**产出会话：测试/质量**（R11 复核报告唯一合法产出者）
**复核对象**：DS-DEV-300 / #624（Path C 试点 D1-D）交付件 + `web/server.py` / `web/src/api.ts` / `web/src/components/WatchView.tsx`
**对应复核单**：`虚拟团队/流转/复核单-DS-QA-274-独立复核-DS-DEV-300-D1D批次变动表接跨batch对比-测试质量.md`（mtime 2026-12-12 17:39:14）
**本报告 mtime**：2026-12-12 17:44 (+0800)，晚于复核单 17:39:14 / 交付 17:31:44 / 派单 16:25:52（R11.1 满足）
**独立性声明**：按复核单 E1~E5/R1~R3 独立重跑，不采信开发/PM 自述；QA 自跑直接函数调用、只读 SQL、build、curl，命令+输出落 `data/qa274/`；QA 未改代码/数据/台账、未 commit/push/add -A。

## 结论：**PASS_WITH_CAVEAT（放行，附 8788 未重启渲染未验之保留项）**

| 判据 | 结论 |
|---|---|
| E1 compare 只读真实对比 + 默认 latest/prev + has_prev=false 降级 | 通过 |
| E2 新进/跌出 Top 榜真实差异；催化/主因 `—` 且无源说明 | 通过 |
| E3 批次对比卡真实日期/batch/计数；无「对照批次未运行」硬编码 | 通过 |
| E4 build/tsc 通过、无新依赖、改动仅白名单 3 文件 | 通过 |
| E5 交付件落 PM 主仓、首行合规、三必答齐 | 通过 |
| R1 不写库/不改 data/不改因子选股信号 | 通过 |
| R2 不声称催化/主因有源 | 通过 |
| R3 不扩大 D1-E~H / slope 重做 | 通过 |
| **8788 线上实渲染** | **UNVERIFIED（未重启，旧进程 pid 1576）** |

**一层结论**：E1~E5/R1~R3 全部达标。QA 直接函数调用（reload 当前源码，与 FastAPI 路由同一函数）复跑 compare 三场景全过；QA 独立只读 SQL 复算 entered/dropped 与 DB 逐项吻合；前端催化/主因 `render:()=>DSH` + 无源说明在位；旧硬编码「对照批次未运行」已删；build 0、diff-check 0；改动限白名单 3 文件、新增行零写库。

**二层结论（CAVEAT 核心）**：QA 独立 curl `http://127.0.0.1:8788/api/selection/compare` 三场景均返回 `{"detail":"Not Found"}`——证实 8788 现存进程（pid 1576，12月11启动）为**旧代码、未重启**，新端点不在该进程路由中。故 **8788 线上渲染 UNVERIFIED**，按复核单 QA 要求第3条「若未验标 UNVERIFIED，不得写 PASS 代替」，本单不给纯 PASS，记 PASS_WITH_CAVEAT。功能证据来自直接函数调用（与路由同函数）+ DB 只读复算 + build 通过；临时 preview/后端渲染烟测为开发环境证据，非 8788 生产页面。

**三层结论**：该 CAVEAT 属部署/环境验证缺口，非代码缺陷；解除条件=授权下重启/部署 8788 后做线上渲染验收。QA 不代重启、不代签 close。

---

## 一、独立实证（QA 自跑命令与原样输出，落 `data/qa274/`）

### E1 compare 三场景（直接函数调用，reload 当前源码）
```
$ .venv/bin/python -c "sys.path.insert(0,'web'); import server; server.selection_compare(d)"
PROD_DB= .../data/fusiontrader.db   has_compare=True
(default)  current=2026-12-11 S3-20261211204752 prev=2026-12-10 has_prev=True cur_n=30 prev_n=30 enter=0 drop=0 status=未验证·仅供研究参考
2026-12-10 current=2026-12-10 S3-20261210212117 prev=2026-12-09 has_prev=True cur_n=30 prev_n=30 enter=8 drop=8
  ENTER_SAMPLE=[('sz.000721','西安饮食',16),('sz.301611','珂玛科技',19),('sz.300859','西域旅游',21)]
  DROP_SAMPLE =[('sh.600059','古越龙山',7),('sz.000521','长虹美菱',9),('sz.002456','欧菲光',15)]
2026-11-02 current=2026-11-02 S3-20261102171019 prev=None has_prev=False cur_n=2 prev_n=None enter=0 drop=0 entered=[] dropped=[]
```

### E1 QA 独立 SQL 复算 entered/dropped（只读 mode=ro + query_only=1）
```
DB_1210 cur_n=30 prev_n=30 entered=8 dropped=8
ENTER_CODES=['sh.688372','sh.688692','sz.000721','sz.002354','sz.002579']
DROP_CODES =['sh.600059','sh.600255','sh.600467','sh.603009','sz.000521']
PREV_OF_1102=None   N_1102_CODES=2   QUERY_ONLY=1
```
与接口 `entered_count=8/dropped_count=8` 及样本 code 集合逐项吻合；无对照批次为真实无前序日期（`date<2026-11-02` 无行），非伪造。

### 8788 线上实渲染核对（UNVERIFIED）
```
$ curl -s http://127.0.0.1:8788/api/selection/compare           → {"detail":"Not Found"}
$ curl -s '.../api/selection/compare?date=2026-12-10'           → {"detail":"Not Found"}
$ curl -s '.../api/selection/compare?date=2026-11-02'           → {"detail":"Not Found"}
$ ps aux | grep uvicorn.*8788  → pid 1576  .venv/bin/uvicorn web.server:app --host 0.0.0.0 --port 8788  启动于 12月11
```
证实 8788 未重启（旧进程），compare 端点未在该进程生效；开发交付件 §8/§6.6 自述「未重启 8788、渲染为临时 preview 烟测」经 QA 独立 curl 坐实。

### E2/E3 前端源码核对
```
$ grep -n '催化\|主因\|无源' web/src/components/WatchView.tsx
  → L256/L272 extra「催化/主因无源（—）」；L266 {催化,render:()=>DSH}；L282 {主因,render:()=>DSH}
  → E2 催化/主因固定 — + 无源说明在位（R2 通过）
$ grep -c '对照批次未运行' web/src/components/WatchView.tsx → 0 （旧硬编码已删，E3 通过）
$ grep -c '当前 / 对照批次\|无对照批次' web/src/components/WatchView.tsx >0（按 has_prev 真实切换）
```

### E4 build / diff-check
```
$ cd web && npm run build  → BUILD_EXIT=0，✓ built in 20.56s（仅既有 chunk>500KB warning）
$ git diff --check         → DIFFCHECK_EXIT=0，size=0
$ git diff HEAD --numstat -- web/server.py web/src/api.ts web/src/components/WatchView.tsx
  → 123 0 / 29 0 / 32 24 （白名单 3 文件内）
$ 新增行 grep -iE 'INSERT|UPDATE |DELETE |to_sql|create table' → 零命中（R1 无写库）
$ git status --short -- src/ data/  → 无本单相关改动（orchestrator/state/tasks 的 M 为 pre-existing 编排状态，非本单）
```

### E5 交付件
```
首行：# 交付：DS-DEV-300
三必答 grep '^## 3/4/5' = 3（数据口径声明 / 指标来源声明 / 未成交未执行记录）
```

---

## 二、登记项 / 观察（不阻断）

1. **8788 未重启 = CAVEAT（已在结论标注）**：线上进程 pid 1576 为旧代码，`/api/selection/compare` 返回 Not Found；8788 实渲染 UNVERIFIED，不得以 PASS 代替。解除需授权重启/部署后 QA/PM 再验。
2. **临时渲染烟测非生产**：交付件 §6.6 的 Playwright+临时 preview(4175)+临时后端(8790) 截图证明渲染路径与数据绑定，但非 8788 生产页面，QA 不据此判 8788 已验。
3. **pre-existing 脏工作区**：仓库大量 orchestrator/state/tasks 等未提交变更为他人/前序单工作，本单仅负责白名单 3 文件，未触碰、未回退。
4. **2026-12-11 vs 12-10 真实 entered/dropped=0**：接口如实返回空差异、前端如实空态；8/8 差异用于 12-10 vs 12-09 非空证明——均为真实数据，无造数。

## 三、边界声明

QA 未改代码/数据/交付/纲领/台账/索引，未 commit/push、未 `git add . -A`，未重启 8788，未代签 PM close。本报告结论 PASS_WITH_CAVEAT 供 PM 结案评审对照；8788 渲染验收须 PM 在授权下另行安排。

*测试/质量 · 2026-12-12 · DS-QA-274 · DS-DEV-300 R11 独立复核 PASS_WITH_CAVEAT*
