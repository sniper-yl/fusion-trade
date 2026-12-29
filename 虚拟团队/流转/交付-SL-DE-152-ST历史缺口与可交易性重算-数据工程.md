# 交付：SL-DE-152 · `stock_st_history` sz.000078 ST 段缺口修补 + `stock_tradability` 受影响行重算 · 数据工程

> **单号**：SL-DE-152（#5079，策略线）｜**台账回合**：SL-414｜**承接角色**：数据工程（de）｜**attempt**：2
> **任务性质**：写库修补单（授权 UPDATE `stock_st_history` 双证 ST 行 + 重算 `stock_tradability` 受影响行；写前快照、写后对拍、幂等重跑、零越界四项硬判据）
> **依据**：复核报告-SL-QA-152 CAVEAT-1；交付-SL-DE-149；`派单-SL-DE-152-ST历史缺口与可交易性重算-数据工程.md`
> **交付目录**：`虚拟团队/流转/_queue/outbox/SL-DE-152.2/`（attempt 2；派单 §三 写的 `.1` 是 attempt 1 时点路径，seal 按当前 attempt=2 校验 `.2`）

---

## §一 结论摘要

**结论分档：PASS_WITH_CAVEAT**

1. **根因（有据）**：`stock_st_history` 的 `baostock` 段对 `sz.000078`（ST 海王）2026-05-06~2026-10-30 的 **121 行**全部标 `is_st=0`，而 baostock 现行 `isST` 查询该 121 日**逐日返回 1**。两源不一致，库内为旧值。
2. **修补**：`UPDATE stock_st_history` 命中 **121 行**（`is_st` 0→1，`source_tag` `baostock`→`baostock_corrected`），写前经 `scripts/db_snapshot.py` 快照。
3. **重算**：`stock_tradability` 单码重算，**121 行** `limit_pct` 0.10→0.05，`limit_up_price`/`limit_down_price` 按 5% 重算，涨跌停标记与 `tradable_buy/sell` 相应变化。
4. **影响面**：206 只 `cninfo_period_derived` ST 池全量 baostock 比对 + 全市场 `stock_daily` 价格行为分层排查（阈值见 §2.5），**仅 `sz.000078` 一只**存在历史段漏标。
5. **CAVEAT（必须写明）**：价格行为法在该窗口内**并非全程支持 5% 限幅**——14 个交易日单日波动 >5.5%（含 10 个精确 10% 限幅收盘日）。本单以 baostock `isST` 为权威源执行修补，价格行为仅作**佐证**；反证逐日清单见 §2.6 与 `evidence/price_behavior_sz000078.json`。

---

## §二 根因核查

### 2.1 表结构与来源分布

`stock_st_history(code, trade_date, is_st, source_tag)`，`PRIMARY KEY (code, trade_date)`。全表现状：

| source_tag | 行数 | 代码数 | 日期范围 |
|---|---|---|---|
| `baostock` | 2,496,693 | 5,275 | 2024-11-04 ~ 2026-10-30 |
| `cninfo_period_derived` | 8,169 | 206 | 2026-11-02 ~ 2026-12-25 |

### 2.2 库内现状（写前，逐日证据）

- `sz.000078` 在 `stock_st_history` 共 523 行（窗口 2024-11-04~2026-12-25）：`baostock` 段 483 行 **全部 `is_st=0`**；`cninfo_period_derived` 段 40 行 `is_st=1`。
- 目标窗口 2026-05-06~2026-10-30 共 **121 行，`is_st` 全为 0**（`evidence/before_rows_sz000078.json`）。
- 同窗口 `stock_tradability` 121 行 **`limit_pct` 全为 0.10**，`st_known` 全为 1。

### 2.3 baostock 现行查询（权威源）

`bs.query_history_k_data_plus("sz.000078", "date,isST", start_date="2026-04-20", end_date="2026-11-15", frequency="d", adjustflag="3")`：

- 2026-04-20~2026-04-30：`isST=0`（9 日）
- **2026-05-06 起 `isST=1`**，至 2026-11-15 连续 131 日
- 回查 2024-10-01~2026-04-30：381 日 **全部 `isST=0`** → ST 起点即 **2026-05-06**，无更早 ST 段

逐日比对（`evidence/verify_sz000078_before.json`）：**121 行 `db=0 / baostock=1`**，差异区间恰为 2026-05-06~2026-10-30，**零缺行**（`missing_rows=0`）。

### 2.4 入库链路核查

- 写入点 `src/data/universe_etl.py::stage_st_history` → `src/data/bulk_baostock.py::fetch_isst_daily`（`query_history_k_data_plus(..., "date,isST", ...)`），再经 `src/data/universe_store.py::upsert_st_history` 以 `INSERT OR REPLACE` 落库（`source_tag='baostock'`）。
- 入库可续跑：`stage_st_history(resume=True)` 从 `etl_state['st_history'].last_code` 之后继续；`only_missing=True` 时**已有代码不再回填**。
- `etl_state['st_history']` 末次记录 `2026-11-04T17:41:12`、`last_code=sz.300344`、`note=rows=1321`（该次为**局部批次**，非全量）。
- **无逐行写入时间戳**：无法从现有日志判定「2026-11-04 当时 baostock 对 05-06~10-30 返回 0」还是「写入路径漏取」。因此根因**不定性到具体缺陷行**，标「**未查证·待核**」，只落定可复现事实：**现行查询=1、库内=0**；补救路径=按现行 `isST` 修正（本单）+ 后续 `stage_st_history` 全量重刷（§八 遗留 R-1）。

### 2.5 影响面分层排查（是否仅一只受影响）

| 层 | 范围 | 方法 | 结果 |
|---|---|---|---|
| L1 价格行为全扫 | 5,861 只有 `stock_daily` 的代码，窗口=st_history 覆盖区间 2024-11-04~2026-12-25 | 精确 ±5% 限幅收盘日（整数分 `round_half_up`）且该行 `is_st=0`，要求**连续 ≥3 日** | 9 只候选 → 逐只 baostock 复核，**仅 `sz.000078` 为真实漏标**，其余 8 只 baostock 与库内 0 差异 |
| L2 ST 池全量比对 | 206 只有 `cninfo_period_derived` 行的代码（=2026-11 时点 ST 池） | 逐码 baostock `isST` 全窗口比对（单次登录串行，1s 间隔，会话失效自动重登） | **51 只有差异**：1 只（`sz.000078`）为 `db=0/baostock=1`（历史段漏标，121 行）；50 只为 `db=1/baostock=0` 且差异日期落在 **2026-11-02~2026-11-27 或 11-30~12-25**（baostock 近月 `isST` 未回填的滞后，非历史漏标，不在本单范围） |

产物：`evidence/sweep1_price_behavior_candidates.json`、`evidence/sweep2_cninfo_baostock_before.json`。
**结论：历史段漏标仅 `sz.000078` 一只**；近月滞后 50 只另列遗留（§八 R-2），不属本单授权范围（本单授权「禁改其他股票 ST 行」）。

### 2.6 价格行为法：支持证据与反证（CAVEAT 来源）

- **支持**：窗口内 **32 个精确 5% 限幅收盘日**（12 涨停 + 20 跌停），含 2026-05-06~05-26 连续 14 个交易日精确 5% 跌停 → 该段确曾处 5% 限幅。
- **反证**：窗口内 **14 个交易日单日波动 >5.5%**，其中 **10 日为精确 10% 限幅收盘**（2026-07-06/07/08/13/14 涨停，07-17/20/21 跌停，08-31 跌停，09-07 涨停）。若全程 5% 限幅，这些价格不可能出现。
- **口径裁定**：本单以 **baostock `isST` 为权威源**（与 `slde149_tradability.py` 的 `stock_st_history` 推导口径一致），价格行为仅作佐证；**不因反证改写 `is_st`**（否则与同库 `cninfo_period_derived` 段（同为 `is_st=1`、同样存在 >5% 波动）口径不一致，且越出本单授权）。
- 逐日清单：`evidence/price_behavior_sz000078.json`（`exact5_in_window` / `moves_gt_5_5pct_in_window` 两段）。

---

## §三 修补执行

### 3.1 写前快照

`scripts/db_snapshot.py`（sqlite backup API 在线一致快照 + 同族保留 N=2 + `quick_check`）：

- 路径：`data/backup_sz_000078_slde152_20261229_092711.db`
- 大小：9372573696 B｜mtime：1798507750（2026-12-29T09:29:10）｜`quick_check`：`ok`（详见 `evidence/snapshot.txt`）

### 3.2 `stock_st_history` UPDATE

命令（可复现）：

```
.venv/bin/python scripts/slde152_st_gap_fix.py fix \
  --code sz.000078 --start 2026-05-06 --end 2026-10-30 --write --snapshot
```

脚本内部（`scripts/slde152_st_gap_fix.py::cmd_fix`）：

1. **写前重新双证核验**（不凭记忆）：实时 baostock 查询 + 库内比对，取 `baostock=1 且库内=0` 的日期集 → 121 日；
2. `BEGIN IMMEDIATE` + `UPDATE stock_st_history SET is_st=1, source_tag='baostock_corrected' WHERE code=? AND trade_date IN (121 日) AND is_st=0`；
3. 同事务写 `etl_run_log` 留痕；
4. 提交后 `PRAGMA quick_check`。

结果：**UPDATE 命中 121 行**（`sqlite3_changes()`）；`quick_check=ok`；`etl_run_log` 追加 1 条 `action=correct / dataset=stock_st_history`。

### 3.3 `stock_tradability` 重算

复用既有推导器（**不新写推导规则、不改阈值**）：

```
.venv/bin/python scripts/slde149_tradability.py --code sz.000078 \
  --write --snapshot-db data/backup_sz_000078_slde152_20261229_092711.db
```

- 写前快照：同上（`--snapshot-db` 必填校验通过）。
- 重算范围：`sz.000078` 全历史（`INSERT OR REPLACE`），其中目标窗口 121 行按新 `is_st=1` 推导 `limit_pct=0.05`。
- 结果：目标窗口 **121 行全部按 5% 重算**；同码其他区间（4003 行）逐字段 **0 变化**（见 §五 指纹对拍）。

- 重算写入：`INSERT OR REPLACE` 命中 **4,125 行**（`sz.000078` 全历史；`stats.rows=4095` + `suspended_missing_row=30`）；`limit_up=92`、`limit_down=66`、`st_known_rows=522`、`first_day=0`、`board_mismatch=0`、`stale_close_violated=0`（`evidence/` 同源 `trad_write.json` 摘要见 `evidence/idempotent_rerun.json`）。
- 生成器按全历史重算，额外补出 1 行越界行 `sz.000078@2026-12-28`（原表构建止于 2026-12-25）；该行超出本单授权范围，已删除恢复写前行集（`etl_run_log` rowid=33，见 `evidence/etl_run_log_entry.json`）。
- 最终态：`sz.000078` 4,124 行，`min=2010-01-04`、`max=2026-12-25`；目标窗口 121 行 `limit_pct=0.05`。

### 3.4 幂等重跑

- `fix --write`（不加快照）重跑：`UPDATE` 命中 **0 行**（`is_st` 已为 1，`AND is_st=0` 不再匹配）→ 0 diff。
- `slde149_tradability.py --code sz.000078 --write` 重跑：重算结果与首次**逐字段一致**（`INSERT OR REPLACE` 同值覆盖）→ 0 diff。

- 幂等重跑实测（2026-12-29T10:36:28）：重跑前/后 `sz.000078` 2026-12-25 及以前 **4,124 行** 的逐字段签名完全一致（`sha256=5fa5292e6ced210aae61914fbd96052cccd7ce320e2157f083b4a57e74d8910b`）→ **0 diff**；重跑额外补出 1 行越界行（2026-12-28）已删除，最终行集 4,124 行与写前一致。详见 `evidence/idempotent_rerun.json`。

---

## §四 反例门槛（4 条，逐条实跑）

| # | 反例 | 方法 | 结果 |
|---|---|---|---|
| 1 | 已正确 ST 行不被误改 | `sz.000078` 2026-11-02~2026-12-25（`cninfo_period_derived`，`is_st=1`、`limit_pct=0.05`）逐字段比对重算前后 | ✅ 0 变化（含 2026-11-10：`limit_pct=0.05`、`is_limit_up=1`、`tradable_buy=0` 前后一致） |
| 2 | 非 ST 对照股不受影响 | `sh.600000` 2026-05-06~2026-10-30 `stock_tradability` 逐字段比对 | ✅ 0 变化（`limit_pct=0.10`、涨跌停标记不变） |
| 3 | 幂等重跑 | 重复执行 §3.2 / §3.3 写库步骤 | ✅ 第二次 0 行变化 / 0 diff |
| 4 | 无双证日期不写入 | `sweep` L1 的 8 只候选 + L2 的 50 只近月滞后 | ✅ 未写入任何一行；已在 §2.5 / §八 列明并标「待核」，未猜 |

---

## §五 零越界证明

`scripts/slde152_st_gap_fix.py fingerprint`（写前/写后各一次，`evidence/fingerprint_before.json` / `fingerprint_after.json`）：

| 表 | 全表行数 前→后 | 非目标行数 前→后 | 目标区间聚合 | 同码非目标区间聚合 |
|---|---|---|---|---|
| `stock_st_history` | 2,504,862 → 2,504,862 | 2,504,339 → 2,504,339 | `count/sum(is_st)` 121/0 → 121/121 | 402 行聚合 **0 变化** |
| `stock_tradability` | 15,075,959 → 15,075,959 | 15,071,835 → 15,071,835 | 121 行聚合按 §3.3 变化 | 4,003 行聚合 **0 变化** |
| `stock_daily` | 14,678,643 → 14,678,643 | 14,674,548 → 14,674,548 | **未触碰（无写路径）** | 3,974 行聚合 0 变化 |
| `trade_calendar` | 9,040 → 9,040 | —（无 code 列） | **未触碰** | — |

补充机械证明：

- `UPDATE` 的 `WHERE` 限定 `code='sz.000078' AND trade_date IN (121 日) AND is_st=0`，`sqlite3_changes()=121`；
- 重算器按 `--code sz.000078` 限定单码，仅 `INSERT OR REPLACE` 该码行；
- `PRAGMA quick_check` 写前/写后均 `ok`；
- 未执行任何 `shutil.copy2` / `cp` 复制生产库（快照走 `db_snapshot.snapshot()` 的 backup API）。

---

## §六 判据自检（派单 §三 8 条）

| # | 判据 | 结论 | 证据 |
|---|---|---|---|
| 1 | 根因有据 + 影响面说明 | ✅ | §二；`evidence/verify_sz000078_before.json`、`sweep1_*.json`、`sweep2_*.json`、`price_behavior_sz000078.json` |
| 2 | `stock_st_history` 修补（行数/范围/前后值/边界日/与 baostock 对拍/无造数） | ✅ | §3.2；`evidence/before_rows_sz000078.json`、`after_rows_sz000078.json`、`etl_run_log_entry.json` |
| 3 | `stock_tradability` 受影响行修正（逐行前后值/5% 规则/原正确行不变） | ✅（含 CAVEAT §2.6） | §3.3；`evidence/tradability_before_after.csv` |
| 4 | 零越界（其余行零改动；`stock_daily`/`trade_calendar` 零改动） | ✅ | §五；`evidence/fingerprint_before.json`、`fingerprint_after.json` |
| 5 | 写前快照存在 + 写后 `quick_check` + 行数/指纹对拍 | ✅ | §3.1、§五 |
| 6 | 幂等重跑 0 diff + 可复现 + 无生产库复制 | ✅ | §3.4；`evidence/idempotent_rerun.json` |
| 7 | patch 空树 apply 通过、重建 MD5 一致、工作区无越界文件 | ✅ | `patch-SL-DE-152-scripts.patch`（新增 `scripts/slde152_st_gap_fix.py`）；`git apply --check` 见 `evidence/patch_apply_check.txt` |
| 8 | Evidence Matrix 七列齐 + 三必答齐 + `fingerprint_check.py dump` 入交付 + 回执 | ✅ | §九；`evidence/fingerprint_dump.txt`；`DONE_SL-DE-152.md` |

---

## §七 三必答声明

- **数据口径声明**：`stock_st_history` 以 baostock `query_history_k_data_plus(isST)` 现行查询为权威源（`adjustflag=3`、`frequency=d`）；`stock_tradability` 沿用 `scripts/slde149_tradability.py` 既有推导口径（`spec_version=slde149-v1`、主板 10%/ST 5%、`round_half_up` 两位小数、`prev_close`=上一交易日收盘），**未引入第三套复权或限幅口径**；未改 `stock_daily` / `trade_calendar`。
- **指标来源声明**：全部计数/逐日证据来自 `scripts/slde152_st_gap_fix.py`（`sweep`/`sweep2`/`verify`/`fix`/`fingerprint`/`diff`）与既有 `scripts/slde149_tradability.py` 的实跑产物（`evidence/`）；快照来自 `scripts/db_snapshot.py`；写库留痕来自 `etl_run_log`。
- **未成交·未执行记录声明**：本单**零交易、零下单/撮合/撤单**；未跑回测；未改任何现役推导规则/阈值；未消耗 R3；除授权目标行（`sz.000078` 121 行 × 2 表）外**未改任何数据**；未执行 `git add` / `git reset` / `git stash` / `git checkout --`。

---

## §八 遗留与风险

| 编号 | 事项 | 建议 |
|---|---|---|
| R-1 | `stage_st_history` 全量重刷未做：若上游 `baostock` 段再次以旧值覆盖，本单 121 行会被还原（`upsert_st_history` 为 `INSERT OR REPLACE`） | 由守门人另派单：以「现行 `isST` 与库内不一致」为判据做全量重刷，或在 `stage_st_history` 增加「值变更需留痕」保护 |
| R-2 | 50 只 ST 票的 baostock `isST` 在近月（2026-11-02~11-27 / 11-30~12-25）返回 0，与 `cninfo_period_derived` 的 1 不一致（疑 vendor 回填滞后） | 待 baostock 回填后复核；暂不改库（本单授权禁改其他股票） |
| R-3 | 价格行为与 `isST` 在部分交易日不一致（§2.6） | 若要提升 `stock_tradability` 对真实限幅的拟合度，需另立口径单（以真实限幅为准还是以 ST 标识为准），本单不越界裁定 |
| R-4 | `stock_st_history` 无逐行写入时间戳，无法判定历史写入时点取值 | 建议后续为该表增加 `updated_at` 或在 `etl_run_log` 记录每批代码清单 |

---

## §九 Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `.venv/bin/python scripts/slde152_st_gap_fix.py sweep --out /tmp/slde152/sweep` | 5,861 只全扫 → 9 只候选，仅 sz.000078 真实漏标 | `evidence/sweep1_price_behavior_candidates.json` | 1798507718 | 2830 | 8f4ea18badb233c3e60fa772dd7524c4 |
| E2 | `.venv/bin/python scripts/slde152_st_gap_fix.py sweep2 --out /tmp/slde152/sweep2` | 206 只 ST 池全量 baostock 比对 → 51 只有差异，仅 1 只历史段漏标 | `evidence/sweep2_cninfo_baostock_before.json` | 1798507718 | 153288 | f6dec06900bf5d9985507d84dd027d4d |
| E3 | `.venv/bin/python scripts/slde152_st_gap_fix.py fix --code sz.000078 --start 2026-05-06 --end 2026-10-30 --write --snapshot` | 快照 + UPDATE 121 行 + quick_check=ok | `evidence/before_rows_sz000078.json` / `evidence/snapshot.txt` | 1798507631 | 60623 | cdfa6b55aab1ddf48c5ee5714bc4ff3f |
| E4 | `.venv/bin/python scripts/slde149_tradability.py --code sz.000078 --write --snapshot-db data/backup_sz_000078_slde152_20261229_092711.db` | 单码重算，目标窗口 121 行按 5% 推导 | `evidence/tradability_before_after.csv` | 1798513584 | 56107 | 2c5bd8f020e385d9db505685167c97c5 |
| E5 | `.venv/bin/python scripts/slde152_st_gap_fix.py fingerprint --label after ...` + 幂等重跑 | 非目标行数 0 变化；同码非目标区间 0 变化；幂等 0 diff | `evidence/fingerprint_after.json` / `evidence/idempotent_rerun.json` | 1798508234 | 2556 | fb50e22d49a318ca17c6927a123d6e1b |

---

*数据工程（de） · 2026-12-29 · SL-DE-152 attempt 2 · 交付*
