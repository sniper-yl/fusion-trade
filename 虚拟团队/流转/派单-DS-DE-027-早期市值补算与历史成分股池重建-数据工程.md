# 派单 · DS-DE-027 · 早期市值补算 + 历史成分股池（universe_snapshot）从 2010 重建 · 数据工程

> **承接角色**：数据工程（独立执行，`PM-099 §六`）
> **发单**：PM（`PM-113`，2026-11-11 15:1x）
> **编号**：`DS-DE-027`　|　**预计台账回合**：`DE-032`
> **性质**：**纯执行 + 派生计算**（不引入新数据源、不改 `src/` 逻辑，仅调用既有派生管线、参数前移到 2010；写生产库 `universe_snapshot` 表，不新增表）。

## 一、背景（PM 独立实测）

| 项 | 现状（实测 2026-11-11 `mode=ro`） | 目标 |
|---|---|---|
| `stock_daily` | **14,196,628 行** / 5,498 票 / **2010-01-04~2026-11-06**（4,089 交易日） | ✅ 已覆盖 2010 起，不再补 |
| `trade_calendar` | 4,128 行 / 2010-01-04~2026-12-31 | ✅ 已覆盖 |
| `share_capital` | 197,841 行 / 5,224 票 / **2009-12-28~2026-11-04**（as-of 起点≥2010-01-04 的票 1,572 只） | ✅ 早期股本数据在库 |
| `daily_market_cap` | 13,263,075 行 / 5,224 票 / **2010-08-06~2026-11-06** | ❌ **2010-01-04~2010-08-05 约 7 个月未派生**（≈60~80 万行缺口）；股本/收盘价均在库，可直接派生 |
| `universe_snapshot` | 133,512 行 / **仅 24 期** / 2024-11-29~2026-10-30 | ❌ 仅最近 2 年，**需重建到 2010 起**（约 200 期，消除幸存者偏差） |
| `stock_st_period`（canonical ST 区间） | 1,353 区间 / 815 票 / start_date **2010-02-08** 起 | ✅ 2010 起 ST as-of 判定已可用（**注意：不是用仅覆盖 2024-11 起的 `stock_st_history`**） |

**关键依赖关系**：
- 2010-01-04 有 close 的票 1,634、有 as-of 股本的票 1,572 → 早期市值可派生（缺失的早期票缺股本变动记录，按 R1 留 NULL、不填充）。
- `stock_st_period` 是 canonical ST 区间表（2010 起），**优先于**仅覆盖 2 年的 `stock_st_history` 作为历史 universe 的 ST 判定源；二者口径差异在本单「注意 3」说明。

## 二、任务（两步，顺序执行）

### 步骤 1 · 补早期 daily_market_cap（2010-01-04~2010-08-05）

- **方法**：复用 `src/data/universe_etl.py::stage_market_cap` 的派生口径（`circulating_shares(change_date<=trade_date 最近一次) × stock_daily.close(原始价)`），但**只对 2010-01-04~2010-08-05 缺口区间补派生**，不全表重算（全表 1,326 万行重算耗时大且幂等安全但没必要）。
- 可用 SQL 定位缺口：`SELECT code, trade_date, close FROM stock_daily WHERE close IS NOT NULL AND trade_date < '2010-08-06' AND trade_date >= '2010-01-04'`；逐票用 bisect 取 as-of 流通股本、计算 mv；无股本或股本变动点均晚于 td → 留 NULL（R1 不填充/不倒推）。
- **R7**：写库前先备份 `daily_market_cap`（`data/backup_de027/`，精确回滚点）+ 备份 `universe_snapshot` 全表（步骤 2 会重写）。
- **R11**：交付 mtime 须晚于本派单（11-11 15:1x）；独立交付 + 独立证据，不越权写复核报告。

### 步骤 2 · 从 2010-01 起重跑 universe_snapshot（幂等 upsert）

- **方法**：调用 `src/data/universe_etl.py::stage_snapshot(db_path, start='2010-01-01', end=<最近交易日>)`。该函数使用 `INSERT … ON CONFLICT(rebalance_date,code) DO UPDATE`（见 `universe_store.py` L310），**幂等安全**：重跑不会新增重复行，只会覆盖同一 (rebalance_date,code) 的 included/exclude_reason/mv/n_cross_section；旧 24 期不会删除，新补期追加。
- ⚠️ **注意 1（ST 源切换）**：`stage_snapshot` 当前用 `stock_st_history` 按日表做 as-of ST，但该表仅覆盖 **2024-11~2026-10**（2 年）。本单重建到 2010，**必须把 ST as-of 判源切换到 `stock_st_period`（canonical 区间表，2010-02-08 起）**：
  - 判定逻辑：对给定 (code, reb)，查 `stock_st_period` 中 `start_date<=reb AND (end_date IS NULL OR end_date>=reb)` 的区间，命中则 `is_st=1`；未命中且 code 在 `stock_meta.out_date IS NOT NULL AND out_date>reb` 之前已上市 → `is_st=0`；既未命中区间、也无 out_date 记录 → `st_unknown`（纳入 N-6 覆盖度告警）。
  - **不重写 `stock_st_history`**（它是 baostock 按日原始抓取，与 period 表用途不同）；本单仅在本脚本内切换判源。
- ⚠️ **注意 2（ST 起点对齐）**：`stock_st_period` 最早 start_date=2010-02-08；2010-01 无 ST 区间记录的票标 `st_unknown`（N-6 告警），不强行判 0（避免把早期 ST 漏判）。
- ⚠️ **注意 3（退市票处理）**：2010-01~今的退市票已通过 `share_capital`（东财 gbjg_em，PM-082 确认不区分在市/退市）+ `stock_meta.out_date`（baostock）覆盖；as-of delisting 判定用 `meta.out_date`（已在 `stage_snapshot` 中）。
- ⚠️ **注意 4（rule_version）**：维持 `cs_mv_30e_200e_hs_v1`（不改规则）；`n_cross_section` 每期实际 included 数量。
- 跑前先 `DELETE FROM universe_snapshot WHERE rebalance_date BETWEEN '2010-01-01' AND '<步骤 1 补完后的最近 rebalance 起点前一日>'`？——**不 DELETE**，依赖 `ON CONFLICT DO UPDATE` 幂等覆盖；旧 24 期会被规则重算结果覆盖（因为同样的 (reb,code) PK），新补期插入。
- **输出统计**：重跑后输出：总期数、每期 included 数、st_unknown 总数与 FAIL 期数（N-6 阈值 5%）、2010 起逐期市值缺失比例、耗时。

## 三、边界（本单不做的事）

- **不引入新数据源**（股本/行情/ST 区间全部用库内已有表）；不写 `SL-009` 登记单（本单是对既有管道的参数前移 + 派生补算，非新数据）。
- **不重跑 daily_market_cap 全量**（只补 2010-01~08 缺口）；全量重算归后续若发现一致性问题时另立单。
- **不重写 `src/` 逻辑**：stage_market_cap/stage_snapshot 的派生公式、筛选规则（30~200 亿 / 250 交易日次新 / 后 10% 流动性剔除 / 沪深过滤 / 北交所不纳入）一字不改；唯一代码动作是**写一个 runner 脚本**（建议 `scripts/de027_rebuild_universe.py`），内部切换 ST 判源、限定日期范围、做完出统计报告。
- **不改 `stock_st_history`**（按日原始数据保留，供其他用途）。
- **不跑回测/不判 gate/不恢复策略线**（`SL-005`）；`universe_snapshot` 重建本身不是策略放行依据。
- **不写 `src/indicators/`**（S9 不可派，PM 段记忆长期备忘）。
- **R1 硬约束**：无股本（change_date 全晚于 td）→ mv 留 NULL、universe 判 `no_data` 剔除；不填充、不倒推、不补 1.0。
- **R7**：写库前**必须**做两份备份（`daily_market_cap` + `universe_snapshot`），备份可精确回滚；备份后再写。

## 四、交付物

1. **`流转/交付-DS-DE-027-早期市值补算与历史成分股池重建-数据工程.md`**：
   - 步骤 1：补早期 mcap 行数 / 起止 / 缺股本未算的代码清单（代码数）
   - 步骤 2：重跑总期数 / 每期 included 数 / st_unknown 统计 / N-6 FAIL 期列表 / 耗时
   - R7 备份路径与可回滚性说明；零越权声明（未改 src/未写其他表/未判 gate）
2. 脚本 `scripts/de027_rebuild_universe.py`（runner，一次性或可重跑幂等）。
3. 台账回合 **`DE-032`**（`05-台账.md`，`grep -c '^## 回合 DE-032'`=0）。
4. 新指纹锚点 `data/de027/fingerprint_after_de027.json`（`scripts/db_fingerprint.py`，覆盖 `daily_market_cap` + `universe_snapshot`，旧 `fingerprint_after_de026.json` 自动失效注记）。
5. 交付后 PM 独立复核（只读复跑统计 + 抽样早期几期（2010-01/2010-06/2015-06/2020-03/2024-11）验证 included/excluded 原因合理）。

## 五、依据链

`src/data/universe_etl.py` stage_market_cap/stage_snapshot、`src/data/universe_store.py` upsert_universe_snapshot（幂等）、`FusionTrader产品设计规范V2.1.md` 3.3 选股模块、`PM-082`（退市票股本市值可达）、`DS-DE-019/020/022`（stock_st_period 建表与补源）、`DS-DE-026`（5m 空窗补齐已入库、分钟库基线）、`01-红线与约束.md` R1/R7/R11、`SL-005`、`SL-009` §二组 1/§五。
