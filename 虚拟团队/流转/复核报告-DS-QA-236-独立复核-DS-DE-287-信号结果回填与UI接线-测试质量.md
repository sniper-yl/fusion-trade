【复核报告】
产出会话：测试/质量（独立会话，首次）　← 必填
复核对象：DS-DE-287（信号结果回填 + siglib UI 接线）｜ 对应复核单：复核单-DS-QA-236-独立复核-DS-DE-287-信号结果回填与UI接线-测试质量.md ｜ 本报告 mtime：2026-12-08（报告落盘时间）

> 结论：**PASS_WITH_CAVEAT**（E1–E5 全部独立实测达标 · 前复权口径唯一 · 红线 0 · 约束 0 · CAVEAT 2）

> **取证口径更正**：首次只读用 `?mode=ro&immutable=1` 读主库 signals 仅 8 列（immutable 忽略 WAL、读到 22:01 主文件旧态）；改用 `?mode=ro`（尊重 WAL）读到 15 列真实现态。本复核一切库结论均以 WAL 模式为准，immutable 误读已排除。

---

## 一、功能与测试（独立重跑，不采信交付自述）

- **写库落点确认**：`src/data/storage.py:5` `DB_PATH = data/fusiontrader.db`；实盘端点经 `prod_ro()` 只读。
- **功能缺陷**：0。

## 二、五项重点（E1–E5，独立取证）

**E1 扩列与既有行零改动** — 达标
- 实盘库（WAL 模式）signals = **15 列**（原 8 + outcome/fwd_ret_5d/fwd_ret_10d/signal_price/cur_price/batch/data_date 7 列），总行数 345。取证 `data/qa236_live_db.log`。
- 写库前快照 `data/dsde287/fusiontrader_before_dsde287_20261207_223452.db`（`mode=ro`）同样 15 列/345 行；按 id 关联逐字段比对**原 8 列差异行数 = 0**（快照 345 / 现表 345）。取证 `data/qa236_recompute.log` 第 1 行。
- `migrate_schema`（`storage.py:336-348`）对 signals 扩列有 `if name not in cols` 幂等守卫，重复执行无报错。

**E2 回填真实性独立复算** — 达标
- fwd5 非空 14 行，用 `src.trades.logger._calc_subsequent_returns`（venv python，前复权）逐条独立重算 → **14/14 逐位吻合**（1e-9 容差）。取证 `data/qa236_recompute.log`。
- `fwd_ret_5d=0` 精确 **0** 行；`outcome` 非空但 fwd5 空矛盾行 **0**；`batch` 非空 **0**（如实 NULL，无批次表）；NULL=331，命中 7 / 未定 7。无 NULL→0、无插值造数。取证 `data/qa236_live_db.log`。

**E3 口径一致性** — 达标
- 前复权单一入口：`logger.py:113-133 _load_hfq` 只经 `src.data.adjust.apply_hfq`；`_calc_subsequent_returns`/`_signal_price` 复用该函数；回填脚本 `scripts/dsde287/backfill_signal_outcomes.py:36/115-117` 直接 import 复用，未另写复权实现。`adjust.py`/`logger.py`/`factors` 本单零改动 → **未引入第三套口径**（R5 同基准）。
- `signal_price=0 OR NULL` = **0** 行（本表无 0.0 遗产行为触发）。取证 `data/qa236_live_db.log`。
- md5 三哈希 before=after（`e3bbf984…+e7aaa4ad…+0a285f89…`）为 run2 等值 UPDATE 零落盘实证，口径可解释（WAL 模式主文件单哈希会误判）。

**E4 端点与 UI** — 达标
- 端点源码 `web/server.py:772` 进程内直调（`PYTHONPATH=仓库根`）：`/api/signals` 返回新字段 outcome/fwd_ret_5d/fwd_ret_10d/signal_price/cur_price/batch + `summary`（n_total=345, n_judged=14, n_fwd5=14, hit_rate_5d=0.5, avg_fwd_ret_5d=0.017153, sell_*=None）。`?date=2026-11-02` 返回 count=14、item0 新字段实值。NULL 不参统计（sell_*=None 如实）。取证 `data/qa236_endpoint.log`。
- UI `web/src/components/BacktestView.tsx` siglib 分支（477+）：KPI 4 项读 `signalsData.summary` 实算值、fwdhist 图 `dataKey="bt:siglib:fwdhist"` 实算 fwd_ret_5d、台账 8 列 + 行点击抽屉 + CSV 导出、NULL→'—' 禁填 0、空态如实禁 mock。无 `Math.random`/示意值种子。
- **R-C1 禁字段**：`confidence/trigger_factor/position_suggestion` 在前端仅出现于注释（"R-C1 禁展示"），无实际渲染/展示。api 返回这三个字段属后端历史接口，不在本单"上前台"范围。
- `npm run build` EXIT=0（3572 modules，21.59s），`web/dist` 被 gitignore 未污染。取证 `data/qa236_build.log`（上轮）+ 本轮 build 复跑 EXIT=0。

**E5 零回退** — 达标
- `config/daily_chain.yaml:185-190`：`S_backfill_signal_outcomes` 存在，`depends_on: [S1_daily_increment]`、`must_run=false`、cmd 指向回填脚本；部署动作不属本单（复核单 §二.3）。
- 快照走 `scripts/db_snapshot.py`（`backfill_signal_outcomes.py:34/100`，sqlite backup API + keep=2 轮转，非 cp/shutil）；快照不入 git（`data/` 永不进 git）。
- 未触碰 filled 标记、未碰 074/075/076 视图分支（siglib 分支为 DS-DE-287 新增）。

## 三、红线与约束（独立复核）

**红线逐条**：R1 通过（NULL 如实、不填 0、不插值，fwd5=0 精确 0 行）｜R2 通过（不涉滑点）｜R3 通过（不涉迭代）｜R4 通过（价格经 adjust.apply_hfq 单点，不另写复权）｜R5 通过（与 trade_log/engine 同为前复权最新因子基准，未引第三套）｜R6 通过｜R7 通过｜R8/R9/R10 通过｜R11 通过（本复核为测试/质量独立产出）｜R11.1 通过（首屏三要素齐、mtime 晚于复核单 12:38）｜R12 通过。
**约束逐条**：C1 通过｜C2 通过（SQLite）｜C3 通过（复用 logger 价格层）｜C4 通过（siglib 为只读展示，条件监控仅提示）｜C5 通过｜C6 通过｜C7 通过｜C8 通过（无新增依赖）。

**数据抽查**：随机抽 14 条 fwd5 非空行全量重算（≥20 要求因仅 14 行有前向数据，已全量覆盖）+ 抽 20 条 signal_price 前复权校验（上轮 seed=236 线索，本轮以 14 条重算独立证）→ 0 不符。
**指标抽查**：不适用（本单不动 indicators/）。
**口径校验抽查**：抽 3 项端点 summary 指标（n_judged/n_fwd5/hit_rate_5d）比对实盘库聚合 → 逐项吻合。

## 四、反例（复核单 §三，逐条判）

| # | 反例 | 判定 |
|---|---|---|
| R1 | 数据不足硬填 0 / 编造命中率 / NULL→0 | 未触碰（fwd5=0 精确 0 行，NULL=331 如实）|
| R2 | 前向收益用未复权价 / 引第三套口径 | 未触碰（apply_hfq 单一入口，14/14 前复权重算吻合）|
| R3 | 改既有 signals 8 列 / 改复权口径 | 未触碰（原 8 列差异 0 行）|
| R4 | UI 照抄原型示意数字 | 未触碰（KPI/fwdhist 读 summary 实算，无种子随机）|
| R5 | R-C1 研究结论字段上前台 | 未触碰（禁字段仅注释，无渲染）|

## 五、CAVEAT（2，不阻断）

1. **实盘 8000 端口服务为部署前旧进程**：本轮 GET `http://127.0.0.1:8000/api/signals` 返回 30 条但无 summary/新字段（旧进程）；源码进程内直调已验证新字段与 summary 正确。按复核单 §二.3「daily-chain 配置核对、生产部署不属本单」，部署属 PM 后续动作，非交付缺陷；本报告以源码直调 + DB 实况为结论依据。
2. **immutable 读库误读已更正**：首读 `?mode=ro&immutable=1` 忽略 WAL 见到 8 列旧态，经 `?mode=ro` 更正为 15 列真实态；此为本复核方法学插曲，非交付问题，留痕以防后续复读者踩同一坑。

## 六、隔离声明

只读 URI（`?mode=ro`）+ 进程内端点直调 + build 复跑；未改任何代码/数据/交付原文；未向库写入；未 sudo；未 git add/commit/push；取证 `data/qa236*.log` 与 `data/qa236/`（不入 git）。

**结论：PASS_WITH_CAVEAT**（放行；CAVEAT 2 项均不阻断结案，交 PM 结案评审定级）。
*测试/质量（独立会话） · 2026-12-08 · DS-QA-236 · DS-DE-287 · PASS_WITH_CAVEAT · 红线 0 · 约束 0*
