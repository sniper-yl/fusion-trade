# 回填交付 · SL-AR-024 · sz.002623 两行 carry-forward 补因子 · 数据工程

**承接方**：数据工程（真独立会话，未起子代理）
**单号**：SL-AR-024（回填小单，依据架构裁定 AR-066）· 取证目录 `data/slde241/`（批次 `20261124_180546`）
**交付时间**：2026-11-24 18:1x
**性质**：执行回填——按 SL-AR-024 §二 选 C，把 sz.002623 的 11-20、11-23 两行 adj_factor 从 NULL 补为 carry-forward 真值，闭合缺口登记
**红线遵守**：只改这 2 行 + 2 条登记；不造其它数；不跑 OOS 判定；不消耗一次性判定权；不改因子逻辑；不批量回填；写库走 DS-DE-008 六步 + AR-063 新判据

---

## §零 人话版结论（决策用）

**架构裁定要补的 2 天复权因子已补齐：sz.002623 的 11-20、11-23 从「有行情但因子为空」变成「因子=1.120101」，整票在严格校验下不再被拒绝入池。补的不是假数——架构已用库内除权事件表查实这两天没有除权，因子本就该沿用前值。**

- 改了什么：仅 `stock_daily` 这 2 行的 `adj_factor`（NULL→1.120100670590974）+ `source` 标 `carry_forward_no_event`（供审计识别），共 2 行；另把 quality_ledger 原来的 2 条缺口登记标为已闭合。**没有动其它任何数。**
- 证据链：写库前后指纹核对干净——改数据的表只动了 stock_daily，改登记的表只动了 quality_ledger，没有任何意外变更。
- 过程小插曲：第一次写库时另一个任务恰好在给 `factor_validation_results` 加列，污染了指纹；发现后已把 2 行回滚原状、等环境稳定后重做，最终证据干净。全过程没有留下错误数据。
- **OOS 判定权没动**：本单只补数据、不跑样本外判定，判定仍归架构重跑 SL-AR-006-OOS-FULL 时行使。

---

## §一 执行内容（裁定 §二 逐条对齐）

### 1.1 回填值（阶段 A，仅 stock_daily）

| 项 | 值 |
|---|---|
| 目标 | `sz.002623` × {`2026-11-20`, `2026-11-23`}，共 **2 行**（不多不少）|
| `adj_factor` | NULL → **1.120100670590974**（carry-forward，= 11-02~11-19 九天恒定基线 = 10-30 累计真值）|
| `source` | `post_close` → **`carry_forward_no_event`**（裁定 §二.4 要求的审计标记）|
| 幂等守卫 | `WHERE ... AND adj_factor IS NULL`（重跑不重复改）|
| 其它字段 | `filled`=0、OHLCV 等均未动 |

写后实测：`sz.002623` 全票 `adj_factor IS NULL` 行数 = **0**，`load_hfq` 全历史非空校验可整票通过。

### 1.2 登记闭合（阶段 B，仅 quality_ledger）

quality_ledger 2 条 `slde241_oos_adj_gap_has_quote`（id 637/638，11-20/11-23）已闭合：
- `resolved`: 0 → **1**
- `detail`: 追加 `CLOSED by SL-AR-024 (2026-11-24): adj_factor carried forward to 1.120100670590974, source=carry_forward_no_event; ... OOS judgment right untouched, exercised at SL-AR-006-OOS-FULL rerun.`

### 1.3 无除权证据随行（裁定 §二.3 要求的复跑件）

事件表查证 SQL 复跑件落 `data/slde241/ar024_xdxr_evidence_20261124_180546.json`，实测结果：

| 核验项 | 实测 | 结论 |
|---|---|---|
| 事件表最新 `ex_date` | 2026-11-27 | 覆盖争议窗口，非陈旧表 |
| 002623 全史最后除权 | 2026-06-04 | 无 11 月除权 |
| 002623 在 2026-10-01 后事件数 | 0 | 两日无除权（carry-forward 前提成立）|
| 11-20 当日全市场除权事件数 | 12 | 争议日全市场事件在册，排除「漏记该票」|
| close 连续性 | 11-19=17.23 → 11-20=16.88（-2.03%）→ 11-23=18.57（+10.01%）| 无除权缺口形态 |

---

## §二 写库合规（DS-DE-008 六步 + AR-063）

**两阶段各自独立取证**，互不污染——这是本单的关键设计：核心回填的指纹只证明 stock_daily 变化，登记闭合的指纹只证明 quality_ledger 变化。

| 步骤 | 阶段 A（回填）| 阶段 B（登记闭合）|
|---|---|---|
| ① 备份 | `backup_sldear024_20261124_180546.db`（4.04GB，checkpoint 后完整快照）| 同一备份（同一次 commit）|
| ② 副本验证 | ✅ 目标 2 行 NULL、ledger 2 条在位 | 同左 |
| ③ 主库写 | UPDATE 2 行（adj+source）| UPDATE 2 条（resolved+detail）|
| ④ fp_before/after 同进程 | ✅ 全库表级 + stock_daily 数据级（66.6s/62.3s）| ✅（74.8s/126.5s）|
| ⑤ fp_diff | **`changed=[stock_daily]`、`unexpected=[]`、`pass=true`** | **`changed=[quality_ledger]`、`unexpected=[]`、`pass=true`** |
| ⑥ 新锚点留痕 | `11d1213b8a54`（stock_daily 指纹，仅留痕非硬门）| 见 commit_result |

备份/取证文件（批次 `20261124_180546`）：
- `ar024_backfill_plan_*.json`（执行计划+目标行+证据）
- `ar024_xdxr_evidence_*.json`（无除权复跑件）
- `ar024_A_fp_{before,after,diff}_*.json`、`ar024_B_fp_{before,after,diff}_*.json`（两阶段指纹）
- `ar024_commit_result_*.json`（总结果：`all_pass=true`、`no_other_table_written=true`）
- `ar024_commit.log`（完整六步执行日志）

### 2.1 并发写库污染的完整处置（如实记录）

**现象**：首次 commit（批次 `180050`）阶段 A 写入成功，但 fp_diff 报 `unexpected=[factor_validation_results]`。
**根因**：另在途任务 `scripts/dsdev016/add_window_end_column.py --fp-after`（18:02:15 启动）对 `factor_validation_results` 做 `ALTER TABLE ADD COLUMN window_end`（28 列），恰好落入本单指纹窗口。经查该进程命令行 + 列数 27→28 + md5 前后比对坐实，非本单所为（本单脚本只写 stock_daily / quality_ledger）。
**处置**：① 立即停止；② 用 `data/slde241/slde241_ar024_rollback.py` 把阶段 A 已写的 2 行**精确回滚**为 NULL/post_close（2 行，校验通过）；③ 确认 dsdev016 结束、fvr 28 列 md5 连续 10s 稳定、实时轮询写独立库（不在本库 49 表内）；④ 中止批次中间文件归档到 `data/slde241/ar024_aborted_180050/`（不删历史）；⑤ 环境稳定后重跑完整 commit，两阶段 `unexpected=[]`。
**结果**：最终库内无残留错误数据，全过程零造数、零越权。

---

## §三 验收对照

| 项 | 结论 | 证据 |
|---|---|---|
| 2 行 adj_factor = 基线、source 标注 | ✅ | 独立只读终检：11-20/11-23 均 1.120100670590974 / carry_forward_no_event |
| 仅改 2 行、不批量 | ✅ | 阶段 A UPDATE rowcount=2；`AND adj_factor IS NULL` 守卫 |
| fp_diff 仅目标表、unexpected=[] | ✅ | 阶段 A/B 两阶段 diff 均 pass=true |
| quality_ledger 2 条闭合 | ✅ | resolved=1 + CLOSED 注记；阶段 B diff 仅 quality_ledger |
| 无除权证据随行 | ✅ | ar024_xdxr_evidence_*.json + §一.3 表 |
| 零越权（不判 OOS / 不改因子逻辑 / 不触判定权）| ✅ | 全程未跑 OOS、未改 src/factors、未写 sample-out 结果 |
| 六步留痕 + 备份 | ✅ | 4.04GB 备份 + checkpoint 副本验证 + 全批次取证 |

---

## §四 交接与边界

1. **本单不构成 OOS 判定**：sz.002623 两日因子已补齐、缺口登记已闭合，但**样本外判定权未被消耗**——仍由架构重跑 SL-AR-006-OOS-FULL 时行使。本单只是把输入数据修干净。
2. **OOS-FULL 重跑报告**：按 SL-AR-024 §三子问②锁定口径，报告须附「剔除票清单」（真停牌/退市如 sh.600185/600567/688798），sz.002623 不在剔除之列。
3. **泛化规则**：未来「窗口内有行情但因子缺失」按 SL-AR-024 §三 R-缺票处置规则处置（查事件表→无除权 carry-forward / 有除权按事件算 / 无法确证不补+登记），标 source 走六步。本单是该规则首例执行。
4. **并发教训**：本库存在多会话并发写库（dsdev016）。后续任何 AR-063 指纹单，建议先确认无其它在途写库进程，或在证据中如实标注并发变更。

---

## §五 依据

- `裁定-SL-AR-024-sz002623缺票处置口径裁定-架构.md`（AR-066，选 C + 执行口径 §二）
- `交付-SL-DE-126-C-4票基线更正与脚本修复-数据工程.md`（六步 + AR-063 先例）
- `虚拟团队/01-红线与约束.md` R1（不造数，PM-222 适用边界注记）/ R5（source 标记）/ R7（实测证据）/ R11（不越权）
- AR-063 写库新判据（fp_diff 仅目标表、unexpected 一票否决、同进程取证）
- 库内实测：`stock_daily` / `quality_ledger` / `stock_xdxr_event` 全程 mode=ro 只读复跑

---

*数据工程回填交付 · 2026-11-24 18:1x · SL-AR-024 · 台账 DE-191 · sz.002623 两行 adj_factor NULL→1.120100670590974（source=carry_forward_no_event）+ 2 条 ledger 闭合 · 六步+AR-063 两阶段指纹 unexpected=[] · 并发污染已回滚重做 · 不造数·不判 OOS·不触判定权*
