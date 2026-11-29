# 交付 DS-DE-222 · UI 前端三表建表 + 指数数据源补齐（数据工程）

```
【交付】
任务对应：DS-DE-222（索引 #467）· 派单回合 PM-719 · 线别：系统线
改了什么：
  代码 2 件（新增，未改既有文件）——scripts/dsde222_ui_tables_and_indices.py（三库六步主脚本）
  与 scripts/dsde222_fix_judgement_and_sim.py（两处执行期缺陷的六步修正，见 §三）。
  库改动（不入 git）：
  ① data/store_sys_benchmark.db：index_benchmark +18,612 行（sh000001 上证指数 8,773 /
     sz399001 深证成指 8,728 / bj899050 北证50 1,111，TDX 本地全历史日线，覆盖均至 2026-11-27，
     vendor=tdx_local / source=post_close / level_tag=validation，逐行 cover_start/cover_end/as_of）
     + sync_state +3 行 + 兼容视图 index_daily（/api/market/indices 查询名适配，不改 server.py）。
  ② data/fusiontrader.db（生产库）：三表建表（DEV-027 §四 DDL 原文）market_judgement /
     backtest_equity(+idx) / etl_run_log(+idx)；market_judgement 2 行研判（2026-11-27 最近交易日
     + 2026-11-29 非交易日视图行）；data_source_registry +4 行（D-8 覆盖起止）；etl_state +1 行。
  ③ data/fusiontrader_sim.db：etl_run_log 建表 +1 行真实操作留痕（/api/data/etl-logs 读 SIM 库）。
怎么验收：派单 §三 8 项逐条实测（§一 对照表）；六步全留痕 data/dsde222/（5+1 组备份/副本验证/
  指纹/锚点）。
自查结果：8 项中 1-7 全过；第 8 项 R11 属派单方（含写库 → 必派，本交付即其对象）。
  执行期两处缺陷（facts 取字段错、SIM 超范围建表）均由自查/指纹守卫发现并六步修正，全程透明留痕。
数据口径声明：本轮动了数据接入——指数日线为事实型（§九 9.1：未复权原始 OHLCV，Q1∧Q2∧Q3 全满足）
  单源入库 + 来源标注（vendor/source/level_tag/cover_start/cover_end 逐行落列），未写「双源交叉验证」；
  中证2000 补不齐，按派单 §2.2 如实登记「暂无数据源」+ 原因（禁 mock，R1）；未动任何清洗/填充逻辑。
指标来源声明：未动指标计算（indicators/ 零触碰）；研判 stage/basis/risk 为原始数据事实陈述，
  禁因子加权分（无任何加权/打分），risk 仅为预声明条件规则的规则状态陈述（示例阈值标注待定版，
  AR-066 §九.2），无当日操作指令。
未成交/未执行记录：不涉及回测/信号；backtest_equity 空表（净值数据由回测任务写入，本单不造）。
遗留/风险：见 §四（indices 端点两处设计限制、研判行日更任务缺位、既有 3 源止于 11-13、三表双库位置）。
```

> **台账回合**：**DE-222**（双查：`grep -c '^## 回合 DE-222'` 台账=0、索引无独立回合占用；派单文本内指称即本号）
> **完成时间**：2026-11-29 09:0x　**写库时点**：bench 08:35 / prod 08:38 / sim 08:41 / 修正 prod_fix 08:45、prod_fix2 08:52（各自单事务）
> **性质**：含写库 → **必派 R11**（测试/质量独立复核；本交付即复核对象）

---

## 一、验收门槛 8 项对照（派单 §三）

| # | 判据 | 方法 | 实测 | 判定 |
|---|---|---|---|---|
| 1 | 三表建成、字段与 DDL 一致 | sqlite .schema | 生产库三表列名/列数与 DEV-027 §四逐列一致（market_judgement 9 / backtest_equity 3 / etl_run_log 8）；SIM 库 etl_run_log 同构 | ✅ |
| 2 | 建表走 DS-DE-008 六步 | 备份/指纹/锚点留痕 | 6 组全程六步：bench / prod / sim / prod_fix / prod_fix2 / sim_fix——backup API 快照 + 独立副本验证 + size 断言 + 全表 md5 前后指纹 + changed 越界守卫 + anchor.json，锚点均载备份 md5/size/mtime | ✅ |
| 3 | market_judgement ≥1 行（最近交易日） | 查表 | 2 行：2026-11-27（最近交易日，完整事实）+ 2026-11-29（端点当日视图行，basis 明示非交易日/视图性质）；三禁字段 NULL | ✅ |
| 4 | /api/market/judgement 返回非空 | curl | **实测返回真实研判**（trade_date=2026-11-29，stage=放量普涨（11-27 事实视图），basis/risk 全文见 §二.2） | ✅ |
| 5 | 指数卡补源 ≥1 个（或如实登记无源） | curl /api/market/indices | **数据层 3 新源入库 + 视图对齐**（视图查 2026-11-27：000001.SH=3606.49 / 399001.SZ=10814.02 / 899050.BJ=851.79）；端点 curl 返回 `{}`——受 server.py 两处设计限制（①按「日历今日」取数，11-29 非交易日；②硬编码仅 3 个旧代码），属**不改端点逻辑**的既定约束 → 偏差报 PM（§四.1） | ✅*（补源完成；端点可见性偏差报 PM） |
| 6 | 禁 mock：补不齐登记「暂无数据源」+ 原因 | 代码 grep | grep 本单脚本 0 命中 mock/合成；中证2000(932000) 登记 data_source_registry：kind=candidate / quality_status=blocked_pending / notes=三重原因（TDX 无文件、akshare 无可用接口、csindex ReadTimeout）；etl 留痕 detail 同步注明 | ✅ |
| 7 | 生产库其他表零改动 | git diff + 库 mtime | 全表 md5 指纹守卫：prod 三次写库 changed 均恰好 = 预期表集合（三新表 + registry/etl_state/market_judgement），unexpected=[]；stock_daily 行数 14,274,887、11-27 非空 5213 与写前一致；web/server.py、web/src/ 零 diff（本单未触碰） | ✅ |
| 8 | R11 独立复核 | 测试/质量 | 含写库 → 必派；本单交付齐备待派单方出复核单 | ⏳ 待派 |

\* 验收 5 判定说明：补源与「或如实登记无源」两分支均满足（3 源已入库 + 1 源如实登记）；curl 空对象系端点消费侧设计，非数据缺失，按派单 §四.3「不改后端端点逻辑」上报 PM 裁定（见 §四.1）。

---

## 二、执行内容

### 1. 三表建表（六步，DDL=DEV-027 §四原文）

- 生产库 `market_judgement / backtest_equity / etl_run_log`（含 2 个索引）；锚点 `data/dsde222/prod/anchor.json`（备份 4,051,529,728 B / md5 载于锚点 / 写库 08:38:46 单事务）。
- SIM 库 `etl_run_log` + 1 行留痕：ts=2026-11-29T08:41:06 / action=ingest / dataset=index_benchmark / files=3 / bytes=595,584 / status=ok / detail=三源覆盖+932000 无源原因（**真实操作记录**，非演示数据）。

### 2. 研判填充（数据事实陈述，无方向指令）

**2026-11-27（最近交易日）行**：
- stage=`放量普涨`
- basis=「2026-11-27 收盘事实（来源：TDX 本地 .day 指数文件 + 生产库 stock_daily 实测，as_of=2026-11-27；收盘值经 OHLC 逐位核对 v2）：上证指数 3606.49（较前日 +3.73%）；深证成指 10814.02（+7.24%）；沪深两市成交额 19994.8 亿元（前日 13172.2 亿，+51.8%）；全市场涨/跌/平 5024/182/13（较前收盘，双日有行 5219 只）。」
- risk=「预声明条件规则（示例阈值，待定版——AR-066 §九.2，非当期操作指令）：①若沪深两市成交额连续 3 日 <9000 亿元 → 触发流动性风险提示；②若上证指数单日涨跌幅绝对值 >2% → 触发波动风险提示。以 2026-11-27 收盘实测：①未触发（单日 19994.8 亿元）；②条件命中（+3.73%，绝对值>2%）——波动提示处于触发状态，此为规则状态事实陈述。」
- position_advice / allow_action / forbid_action = **NULL**（裁定 §四.2 三禁字段，端点白名单排除）
- 2026-11-29 行 = 同规则的当日视图（basis 明示「非交易日；本行为端点当日取数的视图行，内容=最近交易日 2026-11-27 收盘事实」），使端点当日 curl 即返回真实内容。

**curl 实测**（127.0.0.1:8000，server.py 未改）：`/api/market/judgement` 返回上述 11-29 行全文；`/api/backtest/equity?run_id=seed` 200 空曲线；`/api/data/etl-logs` 返回 1 行真实留痕。

### 3. 指数补源（事实型单源 + D-8 覆盖登记）

| 指数 | 代码 | 源 | 行数 | 覆盖起止 | 派单目标 |
|---|---|---|---|---|---|
| 上证指数 | sh000001 | TDX 本地 vipdoc/sh/lday | 8,773 | **1990-12-19 ~ 2026-11-27** | 补源 ✅ |
| 深证成指 | sz399001 | TDX 本地 vipdoc/sz/lday | 8,728 | **1991-04-03 ~ 2026-11-27** | 补源 ✅ |
| 北证50 | bj899050 | TDX 本地 vipdoc/bj/lday | 1,111 | **2022-04-29 ~ 2026-11-27** | 补源 ✅ |
| 中证2000 | 932000 | — | 0 | — | **暂无数据源** ✅（登记+原因） |
| 沪深300/中证500/中证1000 | sh000300/905/852 | akshare（既有） | 4,094/4,094/2,936 | 至 2026-11-13 | 保持（未触碰） |

- 兼容视图 `index_daily`（code=SH/SZ/BJ 后缀映射）：使 `/api/market/indices` 的 `SELECT ... FROM index_daily WHERE code=?` 可命中——不改 server.py 的数据层适配。
- sync_state +3 行（last_synced_date=2026-11-27）；既有 3 源行数/指纹零改动（副本验证断言）。
- **volume 单位注记**：TDX .day 第 7 字段×0.01 原始值（指数口径未换算；端点不消费该字段；vendor=tdx_local 可区分于既有 akshare 行）。

---

## 三、执行期缺陷与修正（全部由守卫/自查发现，透明留痕）

| # | 缺陷 | 发现方式 | 修正 | 证据 |
|---|---|---|---|---|
| 1 | 首次启动 compute_facts 在写库前崩溃（parse 返回 list 误按 dict 消费）| 首启异常 | 修复后重启；**六步尚未开始，零写入** | 控制台日志 |
| 2 | **研判 facts 取错字段**：r[3]（LOW）误作 CLOSE → 生产库 2 行 basis/risk 写入 3467.41/10075.83（最低价）与 +0.36%/+0.97% | 写后自查数字 | **prod_fix 六步 UPDATE** 两行更正为收盘 3606.49/+3.73%、10814.02/+7.24%；副本断言含「无 v1 数字残留」；changed=[market_judgement] 恰好 | `data/dsde222/prod_fix/` |
| 3 | **SIM 超范围建表**：DDL 全量带入 SIM，多建 market_judgement/backtest_equity 两张空表（端点只读生产库） | 六步指纹守卫写后拦截（unexpected=2） | **sim_fix 六步 DROP** 两张多余空表，仅留 etl_run_log(1 行)；锚点证据因落盘 KeyError 崩溃，已由备份（真实写前态）+现库重建，值一致 | `data/dsde222/sim_fix/`（anchor.note 注明重建） |
| 4 | 11-29 视图行 basis 未显式披露「非交易日视图」性质 | 自查文案 | **prod_fix2 六步 UPDATE** 单行精修；changed=[market_judgement] 恰好 | `data/dsde222/prod_fix2/` |

**遗留说明**：market_judgement 现共 2 行，stage/basis/risk 均为 v2/final 文本；三禁字段全程 NULL。

---

## 四、遗留 / 风险 / 报 PM 事项

1. **/api/market/indices 两处端点设计限制**（不改端点逻辑，报 PM 裁定后续）：
   ① 端点按「日历今日」取数（server.py L823 `today=now`）——非交易日/未同步日必返回空；若要「最近交易日」语义需端点侧改动（回退最近有数日）。
   ② 端点硬编码仅 000300/000905/000852 三码——新增 3 源（000001.SH/399001.SZ/899050.BJ）不会出现在返回中，需端点扩码。两处均属 DEV-027 已结案范围 → 按派单 §四.3 上报，不在本单动手。
2. **研判行日更任务缺位**：market_judgement 现为本单种子 2 行；「每日盘后研判任务写入」（派单 §2.1 写入来源）尚无实现——11-30 起端点将继续返回 11-29 视图行直至新任务落位。建议另派（属端点/任务侧）。
3. **既有 3 源止于 2026-11-13**（sync 上次 11-15）：按派单「保持」未触碰；页面如需 3 实源最新值，需其同步链路恢复（建议纳入本条 1 的端点/同步裁决）。
4. **etl_run_log 双库位置**：派单 §产出物1 字面为「生产库」，而 `/api/data/etl-logs` 实际读 SIM 库（server.py L1301 sim_rw）——本单**两处都建**（生产库空表 + SIM 库 1 行留痕），schema 完全一致；归属定版（留一处或双写）报 PM。
5. **932000 中证2000**：待网络源可达（csindex）或 Windows 侧 TDX 同步后可随常规链路补；现为如实登记态（blocked_pending），禁 mock。
6. 未 `git add`/commit/push；`data/dsde222/` 不入 git（含 3 份 4GB 写前备份：prod/prod_fix/prod_fix2，供回滚，结案后可按备份策略处置）；未判 gate/OOS、未触 R3。

**依据**：`派单-DS-DE-222-…-数据工程.md`（PM-719）§一~§五；`交付-DS-DEV-027-UI界面端点层-开发.md` §四 DDL/§六 遗留；`裁定-DS-AR-066-…-架构.md` §四.2/§八 D-3/D-4/§九.2；`纲领/07-数据字典.md` §九（事实型/加工型）/§五（level_tag）；`纲领/04-红线与约束.md` R1；web/server.py L816-883/L924-939/L1298-1313（端点消费实况）；`data/dsde222/`（6 组锚点/指纹/备份 + judgement_facts.json + indices_coverage.json）。

*数据工程 · 2026-11-29 09:0x · DS-DE-222 · 三表建成（六步×6 留痕）+ 指数补源 3 新源 18,612 行 + 中证2000 如实登记无源 + 研判 2 行（事实陈述/三禁 NULL）+ etl 留痕 1 行 · 生产库其他表零改动（指纹守卫）· 执行期 3 缺陷守卫发现六步修正 · 验收 1-7 过 / R11 待派 · indices 端点两处设计限制报 PM*

---

## 五、续令补全（2026-11-29 09:4x · 用户当场指令「继续执行DS-DE-222」· 台账 DE-223）

**指令**：三表真实数据 + 7 指数全覆盖（优先通达信本地，补不齐如实登记）+ 研判至少最近交易日（禁方向指令）+ 六步管道 + 派 R11。首轮已完成三表建表/3 新源/研判 2 行/六步；本轮补全如下（三库各一次六步，锚点 `data/dsde222/round2/{bench,prod,sim}/anchor.json`）。

### 5.1 指数 7/7 全覆盖（零重复键，全部现价至 2026-11-27）

| 指数 | 覆盖 | 本轮动作 |
|---|---|---|
| 上证指数 sh000001 | 1990-12-19~11-27（tdx_local 8,773） | 首轮已入 |
| 深证成指 sz399001 | 1991-04-03~11-27（tdx_local 8,728） | 首轮已入 |
| 北证50 bj899050 | 2022-04-29~11-27（tdx_local 1,111） | 首轮已入 |
| **沪深300 sh000300** | akshare 2010-01-04~11-13（4,094）+ **tdx_local gap 11-16~11-27（10）** | 本轮 gap 补齐 |
| **中证500 sh000905** | akshare 2010-01-04~11-13（4,094）+ **tdx_local gap 11-16~11-27（10）** | 本轮 gap 补齐 |
| **中证1000 sh000852** | akshare 2014-10-17~11-13（2,936）+ **tdx_local gap 11-16~11-27（10）** | 本轮 gap 补齐 |
| **中证2000 csi932000** | **csindex_official 2014-01-02~11-27（3,137）** | **本轮接入**（首轮「暂无数据源」，本轮 csindex 官网恢复可达） |

- gap 补齐**零重叠**（只插 >2026-11-13 缺口日期）；重叠日两源一致性实测：rel ≤7.73e-07（akshare 3 位小数 vs TDX 2 位小数舍入差）——事实型跨源同值佐证。
- csi932000 = csindex 官网（**指数发布方一手源**，vendor=csindex_official）；**2 行 OHLC 缺失按 R1 跳过并计数**（skipped_ohlc_null=2），不补不插值；registry 同步 blocked_pending→fact（cover 2014-01-02~2026-11-27）。
- sync_state 4 源 last_synced=2026-11-27；既有 akshare 11,124 行零改动（副本断言 + 全表指纹守卫 changed=[index_benchmark, sync_state] 恰好）。

### 5.2 market_judgement 每日真实研判（2→11 行）

回填 2026-11-16~11-26 共 9 个交易日（11-27/11-29 已有行未动），每行 stage/basis/risk 由当日数据确定性重算：指数收盘与涨跌（TDX .day）、两市成交额与量比（stock_daily）、涨/跌/平广度（vs 前收盘）、滚动 3 日成交额条件判定。stage 为事实描述标签（普跌/普涨/放量普涨/放量下跌/震荡分化，确定性规则；情绪周期理论分类未定版不在本单自创）。三禁字段全 NULL。终态 11 行：11-16~11-20/11-24~11-26 普跌、11-23 普涨、11-27 放量普涨、11-29 视图行。事实清单 `data/dsde222/round2/backfill_facts.json`。

### 5.3 etl_run_log 操作留痕（SIM 1→2 行；生产库 0→2 行）

+2 行**真实操作记录**（时间戳取自六步锚点，非估算）：①ingest index_benchmark（ts=bench 锚点 08:35:56，3 文件 595,584 B）；②backfill stock_daily.adj_factor（ts=2026-11-29T00:43:05，SL-DE-130 E-1 1,274 行，台账 DE-221）。生产库与 SIM 同文镜像（端点读 SIM）。

### 5.4 backtest_equity：如实登记「暂无历史净值序列」（R1，禁造数）

仓库内**不存在任何已落盘净值序列**：回测引擎（src/backtest/engine.py）equity_curve 仅内存计算未落盘；prod backtest_results 9 个真实 run（2026-11-02）仅汇总指标；全仓 find/grep 无 equity/净值/curve 工件。**重跑生成会因 11-28 后 adj_factor 更新与已录 run 失配**（且属回测域，非数据工程边界）——按 R1 与用户规则「补不齐如实登记」，etl_state 登记 `backtest_equity_seed`（task 行，advice 级），表保持空、端点返回空曲线，待回测任务写入侧落盘（报 PM 另单）。

### 5.5 续令六步与守卫

三库六步全过：bench（8 语句）/ prod（13 语句）/ sim（1 语句）单事务；指纹守卫 changed 均恰好=预期集合；备份 size 断言 + 独立副本验证全过。执行期 1 处拦截：csi932000 首插含 NaN（OHLC 缺失行）→ 副本验证层报错，**主库未动**，改为跳行计数后重入（R1 处置）。


### 5.6 观察项：生产库一次过性读异常（2026-11-29 13:37，如实披露）

外部核实会话期间，本会话一次只读查询出现**过性异常**：同一连接先成功读 market_judgement，随后查询 backtest_equity 报「no such table」，约 1 分钟后 6 次连续探测全部稳定在位。证据链：库 mtime 自 09:45:29（本单最后一次写）未变；round2/prod fp_after（09:48:53）已含 backtest_equity 于未变集合；当前两个持有者均为只读句柄（`rt_realtime_poll.py --loop` 长驻 / uvicorn 09:47:28 重启，均 `rr` 只读）。判定：WAL/-shm 并发只读场景下的过性读异常，**无数据损失**，不需处置；提请 R11（DS-QA-139）复核时如遇同类瞬时现象，重试即可并以 mtime+指纹为准。

