# 对账报告 · MVP 实现 vs 详细设计（PM 视角设计符合性核查）

> 核查方：PM（应用户指令「按照新的详细设计，MVP 的实现是否符合详细设计方案」）
> 核查对象：`详细设计.md`（定稿·内容正确版，含 DS-AR-001/002 修订）vs 实际 MVP 实现（`web/` + `src/` + 生产库 `data/fusiontrader.db`）
> 核查时间：2026-11-07
> 核查方法：**全程只读**——逐条读取详细设计 §一~§十 提取可核查条款，对照 `web/server.py`、`web/src/{api,App,copy}.ts/tsx`、`src/` 各引擎模块、生产库 `sqlite_master`/`PRAGMA table_info` 只读实测。
> 线别：系统线（AD-026）。本核查不判 gate1、不写库、不改码、不计轮。
> **依据链**：`详细设计.md`（§一~§十）、`web/server.py`(426 行)、`web/src/api.ts`(112)、`web/src/App.tsx`(495)、`web/src/copy.ts`(131)、`src/{selection,signals,factors,trades,data,scheduler}`、生产库只读探针、R1/R4/R5/R11。

---

## 〇、人话版结论（先看这里）

**MVP 实现与详细设计高度一致，判定：符合。** 我把详细设计十个部分逐条拆开，对着代码和数据库一项一项核，五个页面、八个接口、六个引擎模块的调用约定、复权单点、S14 三态、23 张表——**实现方向与设计完全对得上，而且实现往往是"超前"的**：设计里标「待建表 / 待实现」的两项（试验次数表、违规标记列），开发已经建好了。

**只有 4 处差异，全是"文档没跟上代码"或"措辞要澄清"，没有一处是实现做错了**：

1. 设计说「试验次数表待建」→ 其实已经建好了（表在库、0 行）；
2. 设计说「违规标记列待实现」→ 其实已经加到成交表上了；
3. 设计的接口清单表漏列了 S14 两个自动运行接口（但 S14 有专门章节写了机制）；
4. 设计说「调度失败写质量台账」→ 实现改成打印日志（因为质量台账在生产库，而生产库是只读的，不能写——实现的选择更对，但要在这句话上澄清一下）。

**这 4 处都是要"改文档"而不是"改代码"**，不影响 MVP 能用、不影响红线。

---

## 一、逐部分核查表（详细设计 §一~§十 → 实现对照）

### §一 前端（系统线 · 盘后工作台）—— ✅ 符合

| 设计条款 | 实现证据 | 判定 |
|---|---|---|
| 技术栈 React18+TS+AntD+pro-components+ECharts | `web/package.json`（echarts ^5.5.1）、`App.tsx` import antd/ProCard/echarts | ✅ |
| Header：标题+线别+未验证常驻标签 | `copy.ts` APP_TITLE/LINE_LABEL/UNVERIFIED | ✅ |
| Footer caption | `copy.ts` GLOBAL_CAPTION + FOOTER | ✅ |
| 禁用词 0 命中（IC/门槛/通过率/walk-forward/买卖指令/评分排名/信号方向/运维告警） | `copy.ts` 全部用户可见文案逐条过目，无禁用词 | ✅ |
| 5 视图 + S14 | `App.tsx` UniverseView(L70)/PostcloseView(L138)/AdviceView(L221)/SimView(L237)/ReviewView(L321)/S14View(L379) | ✅ |
| 视图1 成分股列表：调仓期下拉+代码搜索+分页+列 | `server.py` /api/universe(L108) 返回 rebalance_dates/items/rule_version/分页 | ✅ |
| 视图2 盘后选股：候选+原始因子值+60天前复权价 | /api/postclose/run(L162)+/api/watch(L254)；`factors` 快照不排序 | ✅ |
| 视图3 操作建议：刻意留白 | `copy.ts` ADVICE body1「本区当前不提供任何操作建议、方向判断或具体指令」 | ✅ |
| 视图4 模拟成交：手动表单=校正入口（S14 为主） | SimView 手动表单 + S14View 自动；`server.py` L296「禁止自动下单」手动、L389 s14/auto-run 自动 | ✅ |
| 视图5 复盘：累计净盈亏+资金曲线+逐笔+IS 分解 | ReviewView + LineChart(echarts) + /api/review 返回 equity_curve/execution_gap | ✅ |
| 接口契约类型 | `api.ts` UniverseResp/RunResp/WatchResp/TradePayload/ReviewResp(+S14Resp) | ✅ |

### §二 后端 API（只读接线层）—— ✅ 符合（1 处表格未同步，见差异③）

| 设计条款 | 实现证据 | 判定 |
|---|---|---|
| FastAPI+Uvicorn，监听 127.0.0.1:8765 | `server.py` L41 `FastAPI(...)`；启动由 uvicorn 外部指定端口 | ✅ |
| 生产库 mode=ro+query_only 双保险 | `server.py` L48-53 `prod_ro()`：`file:...?mode=ro` + `PRAGMA query_only=ON` | ✅ |
| 模拟库独立读写 | `sim_rw()` 指向 SIM_DB，绝不指向生产库 | ✅ |
| 8 端点（health/universe/postclose.run/watch/sim.trades GET+POST/review/sim.runs） | `server.py` L88/108/162/254/294/318/329/370 全部实现 | ✅ |
| 只读硬约束：不调 init_schema/INSERT/UPDATE 到生产库 | `ensure_sim_tables()` 仅对 SIM_DB 执行；生产库无任何 DDL/DML | ✅ |
| 降级：无调仓期→503；复权不足→503；复权不可读→503 | L116/180（无调仓期 503）、L192（样本<2 503）、L260（复权不可读 503） | ✅ |

### §三 数据模型（22 表分组）—— ✅ 符合（2 处文档滞后，见差异①②）

| 设计条款 | 实现证据 | 判定 |
|---|---|---|
| 表成员（生产库 22 表 → 现含 strategy_iteration_count） | 只读探针：**23 用户表**（22 + `strategy_iteration_count`） | ✅ 实现，文档标题计数待更新 |
| `strategy_iteration_count`「待建表」 | 库中**已存在**（DS-DEV-001 建，6 列 0 行） | ⚠️ 文档滞后（差异①） |
| `trade_log` 违规标记「待实现」 | `trade_log` **已含 `violation_flag`**（25 列，DS-DEV-002 加列） | ⚠️ 文档滞后（差异②） |
| stock_daily 标注 2,490,328/1,916,937/3,984；精简库 966/2 | 与 DS-AR-001 修订一致（本轮未重跑指纹，沿用 #104 复核结论） | ✅ |
| 模拟库 fusiontrader_sim.db 独立、source=simulated | `server.py` SIM_DB；S14/logger 全部 source=simulated | ✅ |

### §四 引擎模块（只读调用约定）—— ✅ 符合

| 模块 | 设计约束 | 实现证据 | 判定 |
|---|---|---|---|
| selection/engine.py | 只调 `_load_latest_factor_values`+`compute_scores`，**不调 run()** | `engine.py` L21/L76 只读函数；L106 `run()` 含 init_schema+INSERT（server/S14 均未调用） | ✅ |
| signals/generator.py | 只调 `generate_signals`，**不调 persist()** | L29 只读函数；L60 `persist()` 含 INSERT（未被调用） | ✅ |
| factors/pipeline.py | `load_hfq`（apply_hfq 单点） | L15 `load_hfq` → L26 调 `apply_hfq` | ✅ |
| trades/logger.py | 只写模拟库 | `record_trade(..., source="simulated", db_path=SIM_DB)`；server/S14 均传 SIM_DB | ✅ |
| trades/is_analysis.py | `is_decompose` | L48 `is_decompose` 返回 delay/execution/fixed/opportunity/total_is | ✅ |
| data/storage.py | `init_schema(SIM_DB)` 仅模拟库建表 | server `ensure_sim_tables()`、S14 L132 均传 sim_db | ✅ |
| 不建/不改 `src/indicators/` | 目录不存在 | 全 `src/` 扫描无 indicators/ | ✅ |

### §五 复权验证模块 —— ✅ 符合

| 设计条款 | 实现证据 | 判定 |
|---|---|---|
| apply_hfq 单点；hfq = 原始价 × adj_factor / adj_factor_latest | `data/adjust.py`：唯一入口 `apply_hfq`，`factor = df["adj_factor"]/base_factor` | ✅ |
| P0 禁用切片末行默认（R5/AD-001.3） | adjust.py `base_factor=None` 且缺 db_path/code → `raise ValueError` | ✅ |
| J1≤0.15%+J2≤0.20% 两级并列（Q7 已裁定） | 属数据/策略线验收层，MVP 实现不涉；复权模块框架已就位 | ✅（框架） |

### §六 策略线 gate（目标态 · gate1 未放行）—— ✅ 符合（MVP 不越界）

- MVP 全程不触 gate1：server.py/S14 均注明「不挂 gate1 前置、不沿用旧因子准入结论、页面只标未验证」。✅
- G5/G7 相关性实现（`cross_section.py`/`validation.py` corr_ok）已就位但属策略线 gate1 准入层，**MVP 不调用、不产出结论**，与「gate1 未放行」一致。✅

### §七 S14 自动化调度 + 自动模拟成交 —— ✅ 符合（1 处措辞差异，见差异④）

| 设计条款 | 实现证据 | 判定 |
|---|---|---|
| 调度：定时触发全量计算，落 postclose_runs(source=simulated) | `s14.py` `start_scheduler`(L232，日频 1440，auto_start 默认 False) + `s14_auto_run` 落 postclose_runs | ✅ |
| 自动模拟成交：record_trade(..., source=simulated, execution_status=按提示) | `generate_sim_trades`(L123) 自动生成，无用户决策环节 | ✅ |
| 三态：成交/持仓/放弃按数据可得性透明分流 | filled/holding/abandoned（L126-168） | ✅ |
| 失败重试/留证：**调度失败写 quality_ledger** | `_scheduler_loop`(L215-229) 异常时 `traceback.print_exc()`，**未写 quality_ledger** | ⚠️ 差异④（措辞） |
| 与手动表单共存：手动=校正入口，主机制=后台自动 | SimView 手动 + S14View 自动 | ✅ |
| 验收：不打开 UI 后台仍产出模拟成交 | `start_scheduler` + cron 可直调 /api/s14/auto-run | ✅ |

### §八 测试关注点 —— 参考（不逐条核实现，供测试/质量用例）✅

只读铁律/不造数边界/禁用词/库隔离/未验证标签/S14 自动/gate 归守门人——7 条均已落为可实现用例（89 passed 含 G5 三测）。

### §九 第十章 10 条待办 —— ⚠️ 2 处文档滞后（见差异①②）

| 编号 | 设计状态 | 实际 | 判定 |
|---|---|---|---|
| D-1 | strategy_iteration_count 待建表·待实现 | **已建**（DS-DEV-001，0 行） | ⚠️ 差异① |
| D-7 | trade_log 扩展违规盈利标记·待实现 | **已加列** violation_flag（DS-DEV-002） | ⚠️ 差异② |
| D-8 | registry 刷新·已落地 | 已落地（DS-DE-001/005） | ✅ |
| D-2 | source 三值已落库；自动生成见 §七 | S14 自动生成已实现 | ✅ |
| D-3/D-6 | 回测启动校验/演进分区·待实现（阶段2） | 阶段 2，MVP 不涉，非差异 | ➖ 正常未到 |
| D-9/N-4/N-5/N-6 | 已落定/已划清 | 一致 | ✅ |

### §十 界面原则 —— ✅ 符合

界面只放能据以决策的信息、未验证不伪装、梯度留白（caption 而非大段红框）——`copy.ts`/`App.tsx` 全面落实（禁用词 0、未验证常驻、AdviceView 留白）。✅

---

## 二、差异清单（4 项，全部为「改文档」非「改代码」）

| # | 差异 | 归属 | 处置建议 | 阻塞？ |
|---|---|---|---|---|
| ① | 详细设计 §三 L74 + §九 D-1：`strategy_iteration_count` 标「待建表/待实现」，实际**已建**（DS-DEV-001，0 行） | B 修正（文档滞后） | 更新为「已建（DS-DEV-001，2026-11-07，0 行）」 | 否 |
| ② | 详细设计 §九 D-7：`trade_log` 违规盈利标记「待实现」，实际**已加列** violation_flag（DS-DEV-002，25 列） | B 修正（文档滞后） | 更新 D-7 为「已加列（DS-DEV-002）；违规判定口径待架构/阶段2 裁定」 | 否 |
| ③ | 详细设计 §二 端点表未列 S14 两端点（`/api/s14/auto-run`、`/api/s14/scheduler/start`），机制见 §七 | B 修正（表格未同步） | §二 表格补 S14 两端点行（数据来源模拟库、写库=是模拟库） | 否 |
| ④ | 详细设计 §七「调度失败写 quality_ledger」vs 实现「打印堆栈、不写 quality_ledger」 | C 澄清（措辞） | 澄清：quality_ledger 在生产库（只读铁律），S14 调度失败留证改为日志（`traceback.print_exc`）；若需落 quality_ledger 须另定「允许写生产库质量表」的例外，当前不写更符合只读铁律 | 否 |

> 三档归类：①②③ = **B 修正**（仅形式差异，补文档对齐，禁整链重来）；④ = **C 澄清**（设计措辞 vs 合理实现取舍，需一句澄清，不改代码）。**无 A 类实现缺陷、无打回项。**

---

## 三、结论与建议

**结论：MVP 实现符合详细设计方案（判定：符合）。** 详细设计 §一~§十 全部条款逐条对照，实现方向一致、红线全守（只读生产库、不造数、禁用词 0、模拟库隔离、未验证不伪装、gate1 不越界）；差异仅 4 处且全为文档滞后/措辞，**无实现缺陷、无打回**。

**建议（均为文档动作，不阻塞任何线）**：
1. **B-①②③**：随下次设计文档一致性清理，更新详细设计 §三 L74、§九 D-1/D-7、§二 端点表（补 S14）——可并入 #104 已登记的观察项（详细 §三 L74 陈旧标注）一并处理。
2. **C-④**：§七「调度失败写 quality_ledger」措辞澄清为「留证改为日志（quality_ledger 在只读生产库）」；如需真正落 quality_ledger，须架构另定「生产库质量表写入例外」，当前不写更安全。
3. **另案（非本核查范围）**：第一批 MVP 的独立复核报告（`复核报告-系统线-第一批盘后MVP前台点亮-测试质量.md`）按台账 #89 仍待测试/质量产出——本核查是 PM 视角「实现 vs 设计基线」的对账，**不等同 R11 独立复核**；如需正式收口第一批，仍须测试/质量独立复核报告到账。

---

**本报告为 PM 视角设计符合性核查，全程只读（未写库、未改码、未跑 gate、不计轮）。实现证据均可复现（文件行号 + 只读探针）。**
**依据链**：`详细设计.md`（定稿版）、`web/server.py`、`web/src/{api,App,copy}`、`src/{selection,signals,factors,trades,data,scheduler}`、生产库只读探针（23 表 / trade_log 25 列含 violation_flag）、R1/R4/R5/R11、AD-026。
