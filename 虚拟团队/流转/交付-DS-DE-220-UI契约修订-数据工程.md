# 交付：DS-DE-220 · UI 数据接入契约修订（DS-AR-066 C-2 只读解禁）（数据工程）

> **产出会话**：数据工程　**单号**：DS-DE-220（PM PM-704 派发，索引 #462）
> **台账回合**：DE-220（与单号对齐取号；落盘前 `grep -cE '^## 回合 DE-220'` = 0 自证 ✓）
> **线别**：系统线（DS-*，单号角色段 DE ✓ 公共条款 §八）
> **执行范围**：派单 §二 2.1~2.5 五个子项，逐项落地；§四 禁止事项全程遵守

---

## 【交付】

**任务对应**：DS-DE-220 —— 按 `裁定-DS-AR-066` §二.4 修订 `docs/ui_data_access.md`（C-2 只读解禁契约同步）

**线别**：系统线

**改了什么**：**仅 `docs/ui_data_access.md` 一个文件**（23 insertions / 3 deletions）。零写库、零改码、零脚本改动。改动明细：

| 派单子项 | 落点 | 内容 |
|---|---|---|
| 2.1 §二表改列 | 原 L81/L82 两行 | 拆出 `backtest_*`/`trade_log`/`trade_abandoned`/`position_snapshot`/`strategy_iteration_count` 合并为**一行只读解禁行**（裁定 §二.4 原文逐字落入）；`custom_factor_registry` 保留禁用行并注「维持禁用，DS-AR-066 §二.2」 |
| 2.2 §一新增分组 | `### 8. 用户交易台账与回测记录（DS-AR-066 只读解禁，2026-11-28）` | 白名单字段表（逐字自裁定 §一.1/§二.1 提取，含 trade_log 23 字段+不上页 3 内部元数据、position_snapshot 全字段、backtest_results 配置条+指标卡、backtest_trades、backtest_unfilled∥trade_abandoned、backtest_equity 待建、strategy_iteration_count 空表空态）；「只读解禁≠写入解禁」头注（mode=ro 不变 + 写入走 DS-DE-008 六步）；本组不上前台清单（IC/ICIR/t/门槛/通过率/因子有效性维持禁用 + 参数优化结果）；OOS 标注义务（end_date>2026-11-06 禁标「验证通过」+ 封存区视觉分隔） |
| 2.3 变更记录 | §九追加 1.1 行 | 「2026-11-28 · 1.1 · 数据工程（DS-DE-220）· DS-AR-066 只读解禁…依据 裁定-DS-AR-066」（按派单原文，裁定稿「待派单」依派单落为单号） |
| 2.4 原文保留 | — | `quality_ledger`/`dirty_data_ledger`/`etl_state`/`factor_validation_results` 四行**逐字未动**（diff 上下文可证，删除行仅版本行+两行改列行，见下方 diff 全文） |
| 2.5 etl_run_log 登记 | §二表新增一行 | 「**待建表**（DS-AR-066 §六：ts/action/dataset/mode/files/bytes/status/detail）· **UI 操作留痕，限操作反馈展示**（§三 C-3）：仅当次按钮执行的滚动日志+最近一次执行结果可在按钮操作区展示；不提供历史运维监控面板、不提供全量台账查询页」 |

附：版本行同步更新为「2026-11-28 · v1.1（DS-DE-078 首版 → DS-DE-220 修订）」，保留首版出处信息。

**怎么验收**（可复跑）：
```bash
# 验收1/2/3/5：grep 四连
grep -n "DS-AR-066 只读解禁" docs/ui_data_access.md        # L67 分组8 + L99 解禁行
grep -n "### 8\. 用户交易台账与回测记录" docs/ui_data_access.md
grep -n "DS-DE-220" docs/ui_data_access.md                 # 版本行 + 变更记录
grep -n "UI 操作留痕，限操作反馈展示" docs/ui_data_access.md  # etl_run_log 行
# 验收4/6：diff 仅本文件且四行原文未动
git diff docs/ui_data_access.md                            # 删除行仅版本行+两行改列行
git diff --stat docs/ui_data_access.md                     # 23 insertions, 3 deletions, 仅 1 文件
```

**自查结果**：派单 §三 验收门槛 6 项逐条实测**全过**（过程记录见下）；生产库零连接（本轮无任何 sqlite 连接）；未 commit/push。

**数据口径声明**：本轮未动任何数据清洗/填充逻辑、未连生产库（纯文档修订），R1 不涉及。
**指标来源声明**：本轮未动任何指标计算，不涉盘后/实时管线，R4 不涉及。
**未成交/未执行记录**：不涉及回测/信号/交易执行，无未成交记录。

---

## 验收门槛逐条记录（派单 §三）

| # | 判据 | 实测 |
|---|---|---|
| 1 | §二表两行已改列、标注「DS-AR-066 只读解禁」 | ✅ L99 解禁行（裁定 §二.4 引文逐字）；`grep` 命中 |
| 2 | §一新增「8. 用户交易台账与回测记录」分组 | ✅ L67 起，白名单表 + 不上前台清单 + OOS 义务 |
| 3 | 变更记录追加 DS-DE-220 行 | ✅ §九 1.1 行 |
| 4 | 四行原文未动 | ✅ diff 删除行仅版本行+两行改列行；保留行零 `-` 触碰 |
| 5 | etl_run_log 定位已登记 | ✅ §二表新行（待建 + 操作留痕限操作反馈） |
| 6 | 零写库、零改码 | ✅ git diff 仅 `docs/ui_data_access.md`；无 sqlite 连接、无 src/web/scripts 改动 |

---

## git diff 全文（`git diff docs/ui_data_access.md`，HEAD 362f00e → f56ae2c）

```diff
diff --git a/docs/ui_data_access.md b/docs/ui_data_access.md
index 362f00e..f56ae2c 100644
--- a/docs/ui_data_access.md
+++ b/docs/ui_data_access.md
@@ -1,6 +1,6 @@
 # FusionTrader UI 数据接入规范文档
 
-> **版本**：2026-11-18（DS-DE-078 产出）
+> **版本**：2026-11-28 · v1.1（DS-DE-078 首版 2026-11-18 → DS-DE-220 修订，变更记录见 §九）
 > **库**：`data/fusiontrader.db`（生产库，**仅允许 `mode=ro` 只读连接**）
 > **说明**：本文档列出 UI/看板可直接读取的数据面、禁用字段、分页索引建议与只读账号建议。凡标注「不可用」的表/字段，**不得在 UI 展示**，亦不得在前端做降级兜底。
 
@@ -64,6 +64,24 @@
 | `signals` | 14 | `ts, code, signal_type, confidence, trigger_factor, position_suggestion, source` | 信号触发记录 | 仅演示数据，`source=post_close` |
 | `selection_results` | 16 | `ts, batch, code, rank, score, factor_contributions, factor_library_status, source` | 选股排序结果 | 仅演示数据 |
 
+### 8. 用户交易台账与回测记录（DS-AR-066 只读解禁，2026-11-28）
+
+> **只读解禁 ≠ 写入解禁**：本组各表前台可展示（用户事实台账，能独立验证），读取仍走 `mode=ro`（§六不变）；**写入禁直连**，任何写通道一律走 DS-DE-008 六步管道（DS-AR-066 §二.3 不变量 2、§五.1）。端点返回字段以本组白名单为准，白名单外字段（含内部元数据）端点白名单排除。
+
+| 表 | 行数（2026-11-28 实测口径） | 展示字段白名单（端点只准返回这些） | 依据 |
+|---|---|---|---|
+| `trade_log` | 18 | code, direction, signal_date, entry_date, exit_date, entry_price, exit_price, planned_price, actual_price, quantity, position_value, execution_status, stop_loss, target_price, setup_tag, decision_basis, r_result, cost, mae, mfe, violation_flag, source, created_at（前端自算：holding_days, return_pct）。**不上页：id, run_id, level_tag（内部元数据）** | 裁定 §二.1 |
+| `position_snapshot` | 1 | code, quantity, cost_price, close_price, unrealized_pnl, snapshot_date（全字段） | 裁定 §二.1 |
+| `backtest_results` | — | 回测配置条：strategy, params, start_date, end_date, initial_capital, slippage, commission；指标卡：total_return, annual_return, max_drawdown, sharpe, win_rate, n_trades（+n_unfilled） | 裁定 §一.1 |
+| `backtest_trades` | — | code, direction, entry_date, exit_date, entry_price, exit_price, shares, pnl, return, mae, mfe, holding_days, exit_reason | 裁定 §一.1 |
+| `backtest_unfilled` / `trade_abandoned` | — | unfilled: signal_date, signal_type, reason；abandoned: reason_abandoned, subsequent_return_5d, subsequent_return_10d, opportunity_cost | 裁定 §一.1 |
+| `backtest_equity` | 待建 | run_id, d, equity | 裁定 §二.1 |
+| `strategy_iteration_count` | 0（空表→前端空态） | strategy, factor_name, iteration, ts, note | 裁定 §二.1 |
+
+**本组不上前台（研究结论，端点白名单排除）**：IC / ICIR / t / 门槛 / 通过率 / 因子有效性（`factor_validation_results` 维持禁用）；**参数优化结果**（敏感性热力图/最优参数，`backtest_param_sweep` 若建仅供后台验证视图）（裁定 §一.2）。
+
+**OOS 标注义务（§三全文维持，本组展示强制遵守）**：`end_date > 2026-11-06` 的 run **不得标「验证通过」**，界面明示「含样本外封存区，数字仅供参考」；净值图上封存区间段加视觉分隔（裁定 §一.2 / §二.3 不变量 3）。
+
 ---
 
 ## 二、不可用 / 受限数据面（**严禁在 UI 展示**）
@@ -78,9 +96,10 @@
 | `baostock` core 源 | `declared_unverified`（未实测验证） | 标注「不可用」 |
 | `factor_validation_results` | 策略线验证中间产物，非 UI 展示层 | 不纳入 UI 数据面 |
 | `quality_ledger` / `dirty_data_ledger` | 内部质量台账 | 不纳入 UI 数据面 |
-| `backtest_*` / `trade_log` / `trade_abandoned` / `position_snapshot` | 回测/实盘内部记录 | 不纳入 UI 数据面 |
-| `custom_factor_registry` / `strategy_iteration_count` | 空表/策略线内部 | 不纳入 UI 数据面 |
+| `backtest_*`（results/trades/unfilled/equity）/ `trade_log` / `trade_abandoned` / `position_snapshot` / `strategy_iteration_count` | **2026-11-28 DS-AR-066 只读解禁**：用户事实台账，前台可展示；字段白名单见 `裁定-DS-AR-066` §一.1/§二.1；**写入仍禁直连，须走 DS-DE-008 六步**；OOS 封存标注义务（§三）不变 | **只读解禁**（白名单见本文 §一 分组 8） |
+| `custom_factor_registry` | 空表/策略线内部 | 不纳入 UI 数据面（维持禁用，DS-AR-066 §二.2） |
 | `etl_state` | 运维状态表 | 不纳入 UI 数据面 |
+| `etl_run_log` | **待建表**（DS-AR-066 §六：ts/action/dataset/mode/files/bytes/status/detail） | **UI 操作留痕，限操作反馈展示**（DS-AR-066 §三 C-3）：仅「当次按钮执行的滚动日志 + 最近一次执行结果」可在按钮操作区展示；不提供历史运维监控面板、不提供全量台账查询页 |
 
 ---
 
@@ -184,6 +203,7 @@ WHERE b.snapshot_date = '2026-11-11' AND m.status = '正常';
 | 日期 | 版本 | 变更人 | 说明 |
 |---|---|---|---|
 | 2026-11-18 | 1.0 | 数据工程 (DS-DE-078) | 首版产出，基于 `data_source_registry` 27 行准入状态与派单边界 |
+| 2026-11-28 | 1.1 | 数据工程（DS-DE-220） | DS-AR-066 只读解禁 backtest_*/trade_log/position_snapshot/strategy_iteration_count，依据 裁定-DS-AR-066（§二表改列 + §一新增分组 8 + etl_run_log 操作留痕定位登记；quality_ledger/dirty_data_ledger/etl_state/factor_validation_results 原文未动） |
 
 ---
```

## 碰到什么

无阻塞。两处执行口径说明：① 裁定 §二.4 变更记录行原文写「数据工程（待派单）」，派单 2.3 已落单号 → 按派单写「（DS-DE-220）」；② 裁定改列行未含 `custom_factor_registry`（§二.2 明其维持禁用）→ 拆出后单独保留禁用行并注记，防后续读者误把两表一并当解禁。

## 下一步建议

R11 由 PM 合并派（本单属 C-2 红线相关变更，派单 §七/裁定 §八.复核行）：测试可按验收门槛 6 项复跑 + 白名单字段逐字比对裁定 §一.1/§二.1。

## 遗留/风险

- 未 commit/push（结案由 PM 统一提交，公共条款 §二）。
- 索引主表状态行归 PM 回写；本回合以台账 DE-220 为准。
- 无其他遗留。

---

*数据工程 · 2026-11-29 · DS-DE-220 交付（台账 DE-220）· 仅改 docs/ui_data_access.md（23+/3-）· 验收 6 项全过 · 零写库零改码*
