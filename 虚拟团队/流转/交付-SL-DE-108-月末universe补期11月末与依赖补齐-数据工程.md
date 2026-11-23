# 交付 · SL-DE-108 · 月末 universe 补期（11 月末）+ 依赖补齐（数据工程）

> **线别**：策略线
> **性质**：守门人 SL-191 裁定后的重派执行（作废 SL-DE-107 的 11-13/11-20 月中截面，改月末频率 + 补既有依赖）
> **承接角色**：数据工程（独立执行会话，非子代理）
> **执行时间**：2026-11-20 13:48~13:53
> **执行结论**：**依赖补齐部分已交付**；universe_snapshot 生成部分**挂账待 11 月末截面**（今天 11-20，未到当月最后交易日）

---

## 一、任务背景与作废关系

- **SL-DE-107 原派单**（11-13/11-20 两期月中快照）**已作废**：守门人 SL-190/191 复算确认——历史 202 期 `universe_snapshot.rebalance_date` **全部是当月最后一个交易日**（无一为月中），11-13/11-20 系混淆"OOS 验证截面日"与"universe 月末频率"所致，非真实需求。为月中日期造快照 = R6 口径漂移，禁止执行。
- **本单（SL-DE-108）**：按历史月末频率补 universe（11 月末）+ 补既有依赖（daily_market_cap / ST as-of）。守门人 SL-191 已授权补依赖（"补既有依赖"非越权）。

---

## 二、已交付部分：依赖补齐（实测）

### 依赖 1 · daily_market_cap 补到 11-19

| 项 | 实测 |
|---|---|
| 缺失区间 | 11-07 ~ 11-19（stock_daily 有、daily_market_cap 缺的 9 个交易日：11-09/10/11/12/13/16/17/18/19） |
| 补齐方式 | 增量 UPSERT（`scripts/slde108_market_cap_incr.py`），只补缺失日期，不删不改已有行 |
| 口径 | `circulating_mv = circulating_shares(change_date<=td 最近一次) × close`，与 `stage_market_cap` 完全一致 |
| 新增行数 | **46947 行**（before rows=14155022 → after rows=14201969，delta 精确匹配） |
| 不造数（R1） | 缺股本的 8 只票留 NULL（`no_share=8`，未倒推未填充）；close 为空的 0 只 |
| max_trade_date | 11-06 → **11-19** |
| registry cover_end | 2010-08-06 ~ **2026-11-19**（已同步更新） |
| 备份 | `data/slde108/backup_slde108_20261120_135002.db` md5=`e1de1fd971c7b8d8f5b2dd32d6a90daf` |
| 留痕 | `data/slde108/market_cap_incr_20261120_135002.json` |

### 依赖 2 · stock_st_history 补到 11-19

| 项 | 实测 |
|---|---|
| 缺失区间 | 11-01 ~ 11-19（14 个交易日，stock_st_history 原止于 10-30） |
| 数据源 | **`stock_st_period`（cninfo 公告权威源，本地区间表）派生**；**未用 baostock**（本环境不可达，PM-144） |
| 为何不用 tdxhy.cfg | 守门人授权源 `tdxhy.cfg` **实测不存在**；`incon.dat` ST 标记可靠性存疑。`stock_st_period` 本身即本地权威源（11-19 派生 204 张 ST 票，与 10-30 按日表 193 张同量级），从它派生既真实、又与库内既有 ST 同源同口径 |
| 口径 | `is_st=1` 当 `start_date<=td<=(end_date or ∞)`；source_tag=`cninfo_period_derived` |
| 新增行数 | **2865 行**（before rows=2496693 → after 2499558，delta 精确匹配） |
| 逐日 ST 数 | 11-02~11-19 稳定 204~206 张/日（11-02~03:205、11-04~05:206、11-06~10:205、11-11~19:204），无异常跳变 |
| max_trade_date | 10-30 → **11-19** |
| registry cover_end | 2024-11-04 ~ **2026-11-19**（已同步更新） |
| 备份 | `data/slde108/backup_slde108_st_20261120_135300.db` md5=`63e73f5f5e06001c2d782581e6b6fb02` |
| 留痕 | `data/slde108/st_history_incr_20261120_135300.json` |

---

## 三、挂账部分：universe_snapshot 生成（待 11 月末截面）

**今天 2026-11-20，尚未到 11 月最后交易日（11-30 或按交易日历顺延）**，故 universe_snapshot 生成**挂账待月末**，本单不生成月中快照（R6）。

### 挂账执行条件与步骤（届时满足即跑）
1. **前置确认**：11 月最后交易日到达（交易日历 `is_open=1` 的 11 月最大日期）；
2. **生成命令**：跑 `src.data.universe_etl.stage_snapshot`（其内部 `month_end_trading_days()` 自动取当月最后交易日，与历史 202 期同频）；
3. **依赖已就绪**：daily_market_cap（到 11-19）、stock_st_history ST as-of（到 11-19）、stock_daily（到 11-19）均已补齐；月末交易日行情由既有 `de_tdx_daily_incr` 调度补入后即可生成；
4. **口径**：剔除规则沿用历史 202 期（ST / 退市 / 停牌 / 市值带 [30亿,200亿] / 流动性后10% / 次新250交易日），`rule_version=cs_mv_30e_200e_hs_v1` 不变，**不改动任何剔除逻辑**。

> **说明**：本单不预生成、不预填月末快照——月末交易日尚未发生，提前造即 R1 造数 + R6 口径漂移。挂账是唯一合规处置。

---

## 四、S1~S4 自检证据（依赖就绪性）

| 门 | 校验项 | 实测 | 判定 |
|---|---|---|---|
| S1 | daily_market_cap 覆盖到最新 + mv 全非空 | max=11-19，rows=14201969=mv_nonnull | ✅ |
| S2 | stock_st_history 覆盖到最新 | max=11-19，rows=2499558 | ✅ |
| S3 | 11-19 ST as-of 可用（universe 前置） | 11-19 ST 票数=204 | ✅ |
| S4 | registry cover_end 已同步 + 无前视 | 两表 cover_end=11-19；依赖止于 11-19 < 今天 11-20，无前视 | ✅ |

> 本单为依赖补齐 + 挂账，**不生成 universe_snapshot**，故 S1~S4 校验对象为"universe 生成的依赖是否就绪"（依赖层自检），非成品快照层自检。

---

## 五、零越权 / 边界声明

- **写库范围**：仅写 `daily_market_cap`（补 46947 行）、`stock_st_history`（补 2865 行）两张表 + 对应 `data_source_registry.cover_end` 更新。**未动 `universe_snapshot` 历史已入库 202 期**（一行未改）。
- **未生成月中快照**：未为 11-13/11-20 等任何非月末日期生成 universe_snapshot（R6 合规）。
- **未用 baostock**：全程未调用 baostock（不可达）。
- **不造数/不填充/不插值（R1）**：缺股本 8 只留 NULL；ST 从权威区间表真实派生，无虚构。
- **不改 src/ 核心因子**：仅新增 2 个独立补齐脚本，未触 `src/indicators/` 及任何因子模块。
- **不判 gate / 不触 OOS / 不升 admission**：无。
- **不起子代理**：全程单会话。
- **不创建/修改 `复核报告-*.md`**（R11）：无。
- **写库走 DS-DE-008 精神**：两张表补齐均先备份（md5 留痕）→ dry-run 预演 → 实际写库 → 复核 delta → 更新 registry。

---

## 六、遗留 / 风险

- **tdxhy.cfg 缺位**：守门人 SL-191 授权的本地源之一不存在，已改用 `stock_st_period`（本地 cninfo 权威区间表）派生，更可靠；此替换建议守门人知悉备案。
- **月末行情依赖**：universe 生成需 11 月末交易日行情（close/amount），由既有 `de_tdx_daily_incr` 调度补入 stock_daily 后，stage_snapshot 方可生成。届时若行情未到，stage_snapshot 会如实标 `no_data`/`suspended`（不造数）。
- **OOS 多期门**：守门人 SL-191 澄清——OOS 多期验证的正解是"等 11-30/12-31 月末 universe 自然累积"，本单补齐依赖正是为此铺路，但月末快照生成本身属后续单/调度，非本单范围。

---

## 七、依据链

- `派单-SL-DE-108`（守门人重派，作废 SL-DE-107 月中截面）；
- 台账 **SL-190 / SL-191**（守门人裁定：堵点全成立、作废月中、授权补依赖、澄清 OOS 有效期仅 1 期）；
- `派单-SL-DE-107`（原单，仅作对照，未按其执行）；
- `01-红线与约束.md` R1 / R6 / R11；
- PM-144（baostock 不可达）；
- 生产库实测（universe 202 期全为月末、daily_market_cap/ST 覆盖度、stock_st_period 区间权威性）；
- 补齐脚本 + 留痕：`data/slde108/`（market_cap_incr_*.json / st_history_incr_*.json / 两个 backup_*.db）。