# 派单 DS-DE-220 · UI 数据接入契约修订（DS-AR-066 C-2 只读解禁）

| 项 | 值 |
|---|---|
| 单号 | **DS-DE-220** |
| 索引条目 | **#462**（PM 派单后回写主表） |
| 台账回合 | PM-704（本派单回合） |
| 派发角色 | PM（系统线） |
| 承接角色 | 数据工程 |
| 性质 | **新单**（文档契约修订，零写库、零改码） |
| 前置 | DS-AR-066 架构裁定（AR-071，已结案）§二.4 修订要求 |
| 派单前置核查 | 非白名单、无同主题在办、三源一致 ✅ |

---

## 一、背景

DS-AR-066 架构裁定 C-2「数据表解禁上页」：`trade_log`/`position_snapshot`/`backtest_*`/`strategy_iteration_count` **只读解禁**（用户事实台账，能验证），**写入仍禁直连、走 DS-DE-008 六步**。裁定 §二.4 给出 `docs/ui_data_access.md` 修订要求全文，本单执行该修订。

---

## 二、执行范围（限本节）

按 `裁定-DS-AR-066` §二.4 修订 `docs/ui_data_access.md`：

### 2.1 §二表修改

删除/拆出「`backtest_*` / `trade_log` / `trade_abandoned` / `position_snapshot`」与「`custom_factor_registry` / `strategy_iteration_count`」两行中的后半行，改列为：

> | `backtest_*`（results/trades/unfilled/equity）/ `trade_log` / `trade_abandoned` / `position_snapshot` / `strategy_iteration_count` | **2026-11-28 DS-AR-066 只读解禁**：用户事实台账，前台可展示；字段白名单见 `裁定-DS-AR-066` §一.1/§二.1；**写入仍禁直连，须走 DS-DE-008 六步**；OOS 封存标注义务（§三）不变 |

### 2.2 §一 新增分组

新增「8. 用户交易台账与回测记录（DS-AR-066 只读解禁）」分组，载明：
- 白名单字段（详见裁定 §一.1/§二.1）
- OOS 标注义务（`end_date > 2026-11-06` 禁标「验证通过」）

### 2.3 变更记录

追加一行：
> 2026-11-28 · 1.1 · 数据工程（DS-DE-220）· DS-AR-066 只读解禁 backtest_*/trade_log/position_snapshot/strategy_iteration_count，依据 裁定-DS-AR-066

### 2.4 原文保留

`quality_ledger`/`dirty_data_ledger`/`etl_state`/`factor_validation_results` 行**原文保留不动**。

### 2.5 顺带登记

登记 `etl_run_log`（待建表）定位：「UI 操作留痕，限操作反馈展示」（裁定 §三 C-3）。

---

## 三、验收门槛

| # | 判据 | 方法 |
|---|---|---|
| 1 | §二表两行已改列、标注「DS-AR-066 只读解禁」 | grep + 读表 |
| 2 | §一新增「8. 用户交易台账与回测记录」分组 | 读 §一 |
| 3 | 变更记录追加 DS-DE-220 行 | grep 变更记录 |
| 4 | `quality_ledger`/`dirty_data_ledger`/`etl_state`/`factor_validation_results` 原文未动 | diff |
| 5 | `etl_run_log` 定位已登记 | grep |
| 6 | 零写库、零改码 | git diff 仅 docs/ui_data_access.md |

---

## 四、禁止事项

1. **不改文档以外任何文件**：不写库、不改码、不改判据
2. **不删原文**：仅按裁定改列 + 追加，R7 追加不删改
3. **不碰 `factor_validation_results` 禁用**：研究结论维持禁用
4. **不碰策略线 gate / OOS**

---

## 五、产出物

1. **修订后 `docs/ui_data_access.md`**
2. **交付件**：`虚拟团队/流转/交付-DS-DE-220-UI契约修订-数据工程.md`（含 git diff 全文）
3. **台账回合**：DE 段自取号（DE-220）
4. 完成后回写索引文末变更记录（不改主表）

---

## 六、时点

- **2026-12-02 前**完成（给前端开发单留窗口）

---

## 七、参考

- `裁定-DS-AR-066-UI界面方案7项口径裁定-架构.md` §二.4（修订要求全文）
- `docs/ui_data_access.md`（当前版本）
- R11：本单属 C-2 解禁契约修订（红线相关变更），**完成后由 PM 合并派 R11**（架构 §八 复核行建议）
