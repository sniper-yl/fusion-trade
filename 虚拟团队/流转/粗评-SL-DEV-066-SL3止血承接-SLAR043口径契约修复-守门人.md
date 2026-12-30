# 粗评：SL-DEV-066 · SL3止血承接（SL-AR-043 口径契约修复）· 守门人

> 策略线守门人｜2026-12-30｜台账 SL-459｜单号 SL-DEV-066（索引 #5093）｜结论 **PASS**（C1–C6 全满足、B 类 5 条负向全拦住、E 表七列机出齐全、三必答齐全）。

## 一、封章件与受理（2026-12-30 18:21 seal）

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `虚拟团队/流转/交付-SL-DEV-066-SL3止血承接-SLAR043口径契约修复-开发.md` | 14,973 | 1798626097 | `e12cc4e8691e7f2bb860d94e4972bf5c` |
| `虚拟团队/流转/SL-DEV-066.patch` | 78,087 | 1798626073 | `07044be9680d695a3d0abb804fedc0d4` |
| `outbox/SL-DEV-066.1/DONE_SL-DEV-066.md` | 255 | 1798626119 | `0c937401728725eb30f4423aca43417e` |

- 交付件首行 `# 交付：SL-DEV-066 · SL3止血承接（SL-AR-043 口径契约修复）`；三必答齐（数据口径声明 / 指标来源声明 / 未成交·未执行记录声明）；Evidence Matrix 七列 + 解释器行 `3.14.10`；E0–E6 七件与 7 件补充证据 size/mtime/MD5 逐一核对 **14/14 一致**。
- patch 对 clean HEAD `a33bde69`（派单 §五 基线）`git apply --check` **通过**（无 fuzz/无 offset 冲突）；应用后 13 文件（10 改 + 3 新），与派单 `workspace_paths` 完全一致（C6）。
- 签 `accept` 于 12:14:47Z；交付测试 3 文件 48 passed。

## 二、独立复测（守门人亲跑，非复用交付测试）

隔离夹具（`src.data.storage.init_schema` 新建临时库，不碰生产库）逐条复测，脚本结果：

| 项 | 复测 | 结果 |
|---|---|---|
| B1 不传 `as_of`（仅登记名 `limit_streak`） | `_factor_status_map(db, as_of=None)` → `{"limit_streak":"pending"}`；`compute_scores` → `(empty, pending)`；`run()` → `rows_written=0, batch=None`，`selection_results`/`signals` 均 0 行 | **拦住**（F1 不复现） |
| B2 异号 `ic=0.0361/rankic=-0.0011` | `{"rsi_14":"pending"}`（不取绝对值、不翻转） | **拦住**（F2 不复现） |
| B3 `res` 仅 `label="admitted"` 正对照 | `gate_and_generate` 返回 1 条；`label="pending"` 返回 0；缺 `factor_status` 返回 0 | **不误杀**（F3 不复现） |
| B4 `engine.__main__` 出口文案 | 代码 `:402` 无条件 `print("verification_status:", UNVERIFIED_TEXT)`；E2-1/E2-2/E2-3 stdout 均含精确文本「未校准，仅供研究」 | **通过**（F4 不复现） |
| B5 全 `pending`/`no_valid_data` 不补零 | 全 pending 时 `compute_scores` 空表 + 0 行；全 NaN 行 `score=NaN`、`no_valid_data` 不进 `selected` | **通过** |
| C1 七项 SQL 硬过滤逐项破坏 | `is_latest=0` / `code='TIMESERIES'` / `evaluation_method='CALIBRATED_POOL'` / `holding_period='h20'` / `level_tag='B1_ROLLING'` / `window_end=NULL` → 全部 `no_valid_data`；`window_end > as_of` → `pending`；合规行 → `admitted` | **通过** |
| C1 caveat 允许清单 | 最新 caveat `"not calibrated"` → 全 `pending`；`"calibrated_ok"` → `admitted` | **通过** |
| C2 状态键统一 `"label"` | 运行时 `level_tag` 用法 0 处（仅 SQL 过滤与注释）；`run()` 返回 `"label"`；`generator.__main__` 读 `res["label"]` + 行 `factor_status` | **通过** |
| C3 `pipeline --as-of` 缺省 | 输出「as_of: 缺失 … → fail-closed，不写 signals / selection_results」，rc=1；`--as-of` 缺省由 `universe_snapshot` 最新 `rebalance_date` 派生，无则 fail-closed | **通过** |
| C3 N5 重入 | 同日同 `(code, signal_type)` 重复 `persist` → `signals` 仍 1 行 | **通过** |
| C4 Web 三态 + 旧记录只读 | 三态 JSON 均带 `verification_status: 未校准，仅供研究`；旧记录只 `SELECT`、未改写；`copy.ts`/`WatchView` 文案一致；截图 E4 已看 | **通过** |
| C5 有效评分集合零叠权 | `FACTOR_META` 23 项 = keep 12 + `exclude_level` 10（`ma_20`/`boll_mid` 等水平量）+ `exclude_dup` 1（`turnover_anomaly`）；`select_scoring_factors(["ma_20","boll_mid",…])` 剔水平量/重复组 | **通过** |
| C6 文件范围 | 13 文件，与 `workspace_paths` 一致 | **通过** |

## 三、生产现状只读核对（`file:...?mode=ro&immutable=1`）

- 五重过滤 23 行，`window_end IS NULL` **23/23**；`universe_snapshot` 最新 `rebalance_date='2026-11-20'`；登记名仅 `gtja191_171`；最新 `factor_pool_scale.caveat` 含 `IC method not calibrated…` → 未精确放行。
- 结论：生产终态下 `as_of` 派生到 2026-11-20、caveat 阻断、`window_end` 全 NULL → 全 `pending`/`no_valid_data` → **0 信号、写 0 行**，与裁定 A 层「生产终态全 pending / 0 信号」一致，符合 fail-closed。

## 四、非阻断备注

- 我侧 `engine.__main__` CLI 探针因夹具无 `stock_daily`（`load_hfq` 报 `no data for sh.600000`）rc=1，未复现 stdout；代码 `:402` 打印为无条件语句 + E2 三组 stdout 已含精确文本，判为夹具限制而非缺陷。
- 交付件 `data/` 未进 git、无写库副作用（守门人未执行任何写库动作）。

## 五、结论与下一步

- **粗评 PASS** → 签 `review --verdict pass`；索引 #5093 执行中 → **待复核**。
- 下一步：另取 `SL-QA-*` 号派 R11 独立复核（必核：C1 七项过滤与 caveat、B 5 条负向、生产只读复算、patch 对 clean HEAD 可应用、13 文件范围）。

 *守门人 · 2026-12-30 · SL-459*
