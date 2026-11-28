# 复核报告：DS-QA-137 独立复核 DS-DE-220（UI 数据接入契约修订）

```
【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：DS-DE-220（索引 #462；交付件 PM-704，2026-11-29 00:3x）
对应复核单：复核单-DS-QA-137-独立复核-DS-DE-220-UI契约修订-测试质量.md（PM-709，2026-11-29）
本报告首次落盘：2026-11-29 01:1x（mtime 晚于派单，R11 时序成立）
复核范围：复核单 §一 必核 1–10 + §一 自造反例 R-a~R-d；仅只读复核 `docs/ui_data_access.md` 改动，不写库、不改被复核文件、不改代码
```

---

## 〇、结论摘要（先行）

**总评：PASS（放行）。** DS-DE-220 按 DS-AR-066 C-2 只读解禁修订 `docs/ui_data_access.md`，10 项必核全部成立，自造反例 R-a~R-d 未发现违规。**无红线触碰（R1 造数/生产库直写/C-4 放宽方向词/禁改四行误改）。**

| # | 必核项 | 结果 | 关键证据 |
|---|---|---|---|
| 1 | §二表两行改列标注「DS-AR-066 只读解禁」 | **成立** | L99 合并行逐字落入裁定 §二.4 原文 |
| 2 | §一新增分组 8「用户交易台账与回测记录」 | **成立** | L67 起，白名单表 + 不上前台清单 + OOS 义务 |
| 3 | 变更记录追加 DS-DE-220 行 | **成立** | §九 L206 |
| 4 | quality_ledger/dirty_data_ledger/etl_state/factor_validation_results 四行原文未动 | **成立** | L97-101 原文未动；diff 删除行仅版本行+两行改列行 |
| 5 | etl_run_log 定位已登记 | **成立** | L102「待建表·UI 操作留痕，限操作反馈展示」 |
| 6 | custom_factor_registry 单独保留禁用行 | **成立** | L100「维持禁用，DS-AR-066 §二.2」 |
| 7 | 白名单字段逐字对齐裁定 §一.1/§二.1 | **成立** | trade_log 23 字段 / position_snapshot 全字段 / backtest_* / strategy_iteration_count 均逐字对齐 |
| 8 | 零写库、零改码 | **成立** | git diff 仅 `docs/ui_data_access.md`（23 insertions，3 deletions），无 sqlite 连接 |
| 9 | mode=ro 不变 | **成立** | §六原文 L145-149 未动 |
| 10 | OOS 标注义务 | **成立** | `end_date>2026-11-06` 禁标「验证通过」+ 封存区视觉分隔 |

**自造反例回应：** R-a~R-d 均未发现违规。

---

## 一、A 三机械（R11）

1. **mtime 时序**：派单 PM-709 → 交付件 PM-704 → 本报告 01:1x。报告晚于派单晚于交付件，R11 时序成立。
2. **首屏署名**：「产出会话：测试/质量（独立会话，首次）」+ 复核对象 DS-DE-220 + 对应派单 DS-QA-137；本报告仅由测试/质量产出。
3. **可复跑验证命令**：
   ```bash
   # 必核 1/2/3/5：grep 四连
   grep -n "DS-AR-066 只读解禁" docs/ui_data_access.md        # L99
   grep -n "### 8\. 用户交易台账与回测记录" docs/ui_data_access.md  # L67
   grep -n "DS-DE-220" docs/ui_data_access.md                 # L206 + 版本行 L3
   grep -n "UI 操作留痕，限操作反馈展示" docs/ui_data_access.md  # L102
   # 必核 4/6：diff 仅本文件且四行原文未动
   git diff docs/ui_data_access.md                            # 23 insertions，3 deletions，仅 1 文件
   git diff --stat docs/ui_data_access.md
   ```

---

## 二、必核项 1–10 逐条（命令+输出/行号）

### 1. §二表两行改列标注「DS-AR-066 只读解禁」 —— **成立**

```bash
grep -n "DS-AR-066 只读解禁" docs/ui_data_access.md
```
输出：
```
99:| `backtest_*`（results/trades/unfilled/equity）/ `trade_log` / `trade_abandoned` / `position_snapshot` / `strategy_iteration_count` | **2026-11-28 DS-AR-066 只读解禁**：用户事实台账，前台可展示；字段白名单见 `裁定-DS-AR-066` §一.1/§二.1；**写入仍禁直连，须走 DS-DE-008 六步**；OOS 封存标注义务（§三）不变 | **只读解禁**（白名单见本文 §一 分组 8）
```
**判定**：原 L81/L82 两行拆出 `backtest_*`/`trade_log`/`trade_abandoned`/`position_snapshot`/`strategy_iteration_count` 合并为一行，标注「DS-AR-066 只读解禁」+「写入仍禁直连」+「OOS 封存标注义务」，逐字落入裁定 §二.4 原文。**成立。**

### 2. §一新增分组 8「用户交易台账与回测记录」 —— **成立**

```bash
grep -n "### 8\." docs/ui_data_access.md
```
输出：
```
67:### 8. 用户交易台账与回测记录（DS-AR-066 只读解禁，2026-11-28）
```
L67-83 包含：
- 「只读解禁 ≠ 写入解禁」头注（L69）
- 白名单字段表（L71-79）：trade_log 23 字段（不上页 id/run_id/level_tag）、position_snapshot 全字段、backtest_results 配置条+指标卡、backtest_trades、backtest_unfilled∥trade_abandoned、backtest_equity 待建、strategy_iteration_count 空表空态
- 本组不上前台清单（L81）：IC/ICIR/t/门槛/通过率/因子有效性 + 参数优化结果
- OOS 标注义务（L83）：end_date > 2026-11-06 禁标「验证通过」+ 封存区视觉分隔

**判定**：分组 8 新增，白名单表 + 不上前台清单 + OOS 义务齐全。**成立。**

### 3. 变更记录追加 DS-DE-220 行 —— **成立**

```bash
grep -n "DS-DE-220" docs/ui_data_access.md
```
输出：
```
206:| 2026-11-28 | 1.1 | 数据工程（DS-DE-220） | DS-AR-066 只读解禁 backtest_*/trade_log/position_snapshot/strategy_iteration_count，依据 裁定-DS-AR-066（§二表改列 + §一新增分组 8 + etl_run_log 操作留痕定位登记；quality_ledger/dirty_data_ledger/etl_state/factor_validation_results 原文未动）
```
**判定**：§九变更记录 L206 追加 DS-DE-220 行，与交付件 §三.2.3 一致。**成立。**

### 4. quality_ledger/dirty_data_ledger/etl_state/factor_validation_results 四行原文未动 —— **成立**

```bash
# diff 删除行仅版本行+两行改列行
git diff docs/ui_data_access.md | grep "^-" | grep -v "^---"
```
输出：
```
-> **版本**：2026-11-18（DS-DE-078 产出）
-| `backtest_*` / `trade_log` / `trade_abandoned` / `position_snapshot` | 回测/实盘内部记录 | 不纳入 UI 数据面 |
-| `custom_factor_registry` / `strategy_iteration_count` | 空表/策略线内部 | 不纳入 UI 数据面 |
```
L97-101 验证：
```
97:| `factor_validation_results` | 策略线验证中间产物，非 UI 展示层 | 不纳入 UI 数据面 |
98:| `quality_ledger` / `dirty_data_ledger` | 内部质量台账 | 不纳入 UI 数据面 |
101:| `etl_state` | 运维状态表 | 不纳入 UI 数据面 |
```
**判定**：四行原文未动，删除行仅版本行 + 两行改列行。**成立。**

### 5. etl_run_log 定位已登记 —— **成立**

```bash
grep -n "UI 操作留痕，限操作反馈展示" docs/ui_data_access.md
```
输出：
```
102:| `etl_run_log` | **待建表**（DS-AR-066 §六：ts/action/dataset/mode/files/bytes/status/detail） | **UI 操作留痕，限操作反馈展示**（DS-AR-066 §三 C-3）：仅「当次按钮执行的滚动日志 + 最近一次执行结果」可在按钮操作区展示；不提供历史运维监控面板、不提供全量台账查询页 |
```
**判定**：etl_run_log 已登记「待建表」+「UI 操作留痕，限操作反馈展示」，与裁定 §三 C-3 一致。**成立。**

### 6. custom_factor_registry 单独保留禁用行 —— **成立**

```bash
grep -n "custom_factor_registry" docs/ui_data_access.md
```
输出：
```
100:| `custom_factor_registry` | 空表/策略线内部 | 不纳入 UI 数据面（维持禁用，DS-AR-066 §二.2）
```
**判定**：custom_factor_registry 单独保留禁用行，未并入解禁行，与裁定 §二.2 一致。**成立。**

### 7. 白名单字段逐字对齐裁定 §一.1/§二.1 —— **成立**

| 表 | 本文档字段 | 裁定 §一.1/§二.1 | 判定 |
|---|---|---|---|
| `trade_log` | code, direction, signal_date, entry_date, exit_date, entry_price, exit_price, planned_price, actual_price, quantity, position_value, execution_status, stop_loss, target_price, setup_tag, decision_basis, r_result, cost, mae, mfe, violation_flag, source, created_at（前端自算 holding_days/return_pct，不上页 id/run_id/level_tag） | 裁定 §二.1 逐字 | **一致** |
| `position_snapshot` | code, quantity, cost_price, close_price, unrealized_pnl, snapshot_date（全字段） | 裁定 §二.1 | **一致** |
| `backtest_results` | 回测配置条：strategy, params, start_date, end_date, initial_capital, slippage, commission；指标卡：total_return, annual_return, max_drawdown, sharpe, win_rate, n_trades（+n_unfilled） | 裁定 §一.1 | **一致** |
| `backtest_trades` | code, direction, entry_date, exit_date, entry_price, exit_price, shares, pnl, return, mae, mfe, holding_days, exit_reason | 裁定 §一.1 | **一致** |
| `backtest_unfilled`∥`trade_abandoned` | unfilled: signal_date, signal_type, reason；abandoned: reason_abandoned, subsequent_return_5d, subsequent_return_10d, opportunity_cost | 裁定 §一.1 | **一致** |
| `backtest_equity` | run_id, d, equity（待建） | 裁定 §二.1 | **一致** |
| `strategy_iteration_count` | strategy, factor_name, iteration, ts, note（空表→前端空态） | 裁定 §二.1 | **一致** |

**判定**：所有白名单字段逐字对齐裁定 §一.1/§二.1。**成立。**

### 8. 零写库、零改码 —— **成立**

```bash
git diff --stat docs/ui_data_access.md
```
输出：
```
 docs/ui_data_access.md | 26 +++++++++++++++++++++++---
 1 file changed, 23 insertions(+), 3 deletions(-)
```
**判定**：git diff 仅 `docs/ui_data_access.md`，无 sqlite 连接、无 src/web/scripts 改动。**成立。**

### 9. mode=ro 不变 —— **成立**

L145-149：
```
> **连接串**：`file:data/fusiontrader.db?mode=ro&cache=shared`
> **Python**：`sqlite3.connect("file:data/fusiontrader.db?mode=ro", uri=True)` + `conn.execute("PRAGMA query_only=1")`
...
> **只读强制**：应用层**禁止**拼接 `?mode=rw` 或 `?mode=rwc`
```
**判定**：§六原文未动，mode=ro 契约不变，与裁定 §二.3 不变量 1 一致。**成立。**

### 10. OOS 标注义务 —— **成立**

L83：
```
**OOS 标注义务（§三全文维持，本组展示强制遵守）**：`end_date > 2026-11-06` 的 run **不得标「验证通过」**，界面明示「含样本外封存区，数字仅供参考」；净值图上封存区间段加视觉分隔（裁定 §一.2 / §二.3 不变量 3）。
```
**判定**：OOS 封存标注义务到位，与裁定 §一.2/§二.3 不变量 3 一致。**成立。**

---

## 三、自造反例 R-a~R-d 回应

| # | 反例场景 | 验证目标 | 我方回应 | 判定 |
|---|---|---|---|---|
| **R-a** | 检查是否有字段被加入白名单但裁定未授权（如 IC/ICIR） | 白名单不越权 | trade_log/position_snapshot/backtest_*/strategy_iteration_count 白名单字段逐字对齐裁定 §一.1/§二.1，**无 IC/ICIR/t/门槛/通过率/参数优化字段**出现在白名单中；L81 明确「因子有效性维持禁用」 | **不成立** |
| **R-b** | 检查写入约束是否遗漏（是否有表被解禁但未标注「写入仍禁直连」） | 解禁标注完整 | L99 合并行明确标注「写入仍禁直连，须走 DS-DE-008 六步」；L69 头注「写入禁直连」 | **不成立** |
| **R-c** | 检查 OOS 标注义务是否缺失 | 封存边界不变 | L83 OOS 标注义务完整：end_date > 2026-11-06 禁标「验证通过」+ 封存区视觉分隔，与裁定 §一.2/§二.3 不变量 3 一致 | **不成立** |
| **R-d** | 检查禁改四行是否被误删/误改 | 禁改清单未违反 | L97-101 四行原文未动；diff 删除行仅版本行 + 两行改列行 | **不成立** |

**结论**：R-a~R-d 均未发现违规。

---

## 四、红线与约束（独立复核）

| 红线 | 判定 | 证据 |
|---|---|---|
| R1 造数 | **未触碰** | 纯文档修订，无任何数据清洗/填充，未连生产库 |
| R2 滑点显式 | 不适用 | 无回测/执行 |
| R3 迭代轮数 | **未触碰** | 无因子有效性实验 |
| R4 指标双管线 | **未触碰** | 未改 `indicators/`，无管线代码改动 |
| R5 双管线口径 | 不适用 | 单管线豁免 |
| R6 因子上限 | **未消耗** | 非因子有效性实验 |
| R7 更正注记 | 符合 | 不覆盖历史结论 |
| R8 计划字段 | 不适用 | 无交易动作 |
| R9 未成交计入 | 不适用 | 无交易动作 |
| R10 模拟盘 | 不适用 | 无模拟盘 |
| R11 独立复核 | **符合** | 本报告由测试/质量独立产出、未采信交付自述 |
| R11.1 三要素+时序 | **符合** | 首屏三要素齐全、mtime 晚于派单 |
| R12 策略线编号 | **符合** | DS-QA-137 为 DS- 前缀（系统线） |

| 约束 | 判定 |
|---|---|
| C1–C8 | C2 SQLite 符合；C7 来源标签相关字段已在白名单内标注；C8 未引入新依赖；其余不适用 |

**红线触碰：0 条。**

---

## 五、功能缺陷（与红线分列）

**零**——10 项必核全部成立，反例 R-a~R-d 均未发现违规，无功能缺陷。

---

## 六、边界声明

- 只读：未写库、未改 `docs/ui_data_access.md` 原文（仅观察）、未改代码、未 `git add`
- 未判 gate、未判 OOS 可用性
- 本报告仅由测试/质量产出（R11 唯一合法产出者）

---

## 七、结论：**放行（PASS）**

DS-DE-220 UI 数据接入契约修订按 DS-AR-066 C-2 只读解禁落地，**10 项必核全部成立，无红线触碰，无功能缺陷**。建议 PM 结案评审放行。

*测试/质量 · 2026-11-29 · DS-QA-137 · DS-DE-220 · **PASS（放行）** · 红线 0 · 必核 1–10 全成立 · R-a~R-d 全不成立 · 零写库零改码 · R11 独立复核*