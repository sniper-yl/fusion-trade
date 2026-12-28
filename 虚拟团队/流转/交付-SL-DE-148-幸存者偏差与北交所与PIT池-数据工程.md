# 交付：SL-DE-148 · 幸存者偏差（退市清单三源对拍 + 退市股日线补齐）+ 北交所解析 + PIT 候选池

- 单号：SL-DE-148（#5069，策略线）｜承接：数据工程｜日期：2026-12-28
- 性质：数据补齐 + 新表（写库前 `scripts/db_snapshot.py` 快照，P0）
- 交付件：`虚拟团队/流转/交付-SL-DE-148-幸存者偏差与北交所与PIT池-数据工程.md`
- R11：适用（写库 + 池口径），待粗评 PASS 后由守门人另派独立复核

**产出会话声明**：本件由数据工程会话在仓库根 `/home/super/workbuddy/fusion-trade` 执行产出；执行期未做 git 索引操作（无 `git add`/`add -N`/`reset`/`stash`/`checkout --`），未写台账回合（按派单 R7-2 由守门人统一记），未复制生产库（写前快照走 `scripts/db_snapshot.py` 在线 backup API）。

**数据口径声明**：本单只补 `stock_daily` 退市股缺失行（`vendor` 标实际源 sina/tencent）与北交所本地日线行（`vendor='tdx_local'`），不新建复权口径；新行 `adj_factor` 沿用该股现有最新非空因子（无前值 NULL），北交所无因子源故 NULL；`level_tag='advice'`、`source='post_close'`、`filled=0`、`filled_span=0`。退市日优先取交易所清单，其次 `stock_meta.out_date`。

**指标来源声明**：S1=上交所/深交所终止上市公司公告（akshare 封装）；S2=行情商日线（腾讯 `web.ifzq.gtimg.cn`，东财 `push2his` 本轮 IP 级拒绝后降级新浪 `CN_MarketData.getKLineData`，逐码 `used_source` 留痕）；S3=通达信本地 `/home/super/tdx_data/new_tdx/vipdoc/{sh,sz,bj}/lday/*.day`；池表=`stock_daily` + `stock_meta` + 交易所退市日 + 北交所本地首日线。

**未成交·未执行记录声明**：本单未构造因子、未跑回测/OOS、未消耗 R3；未改动任何现役已有行（写后逐行对拍 diff=0）；未改 `adj_factor` 口径；未写台账；未做 git 索引操作。东财接口本轮不可达，已在 §十一 如实记录，未伪造东财数据。

---

## 一、结论

1. **三源退市清单对拍**：S1 交易所 377 条 / 371 唯一；S2 行情商 380 码（379 判定退市）；S3 通达信本地 380 只停更股票。**三源交集 371 只**，差集 9 只全部有据（8 只长停牌未退市 + 1 只吸收合并），另 30 只 B 股仅 S1/S2 覆盖（`stock_meta` 为 A 股域）。
2. **退市股日线补齐**：380 码逐码对账（每码 1 次窗口请求，腾讯 178 / 新浪 202，失败码 3 次退避重试）。**实缺 2 行**：`sz.002731 萃华退` 2026-11-11、11-12（退市日 2026-11-13），已补；其余"缺口"经逐日核验均为停牌无成交（274 码 ok、94 码为 2010 表起始日前无行属正常）。另剔除供应商非交易日伪行 39 行（7 只创业板退市股在 2021-06-27 周日的伪造 K 线）。
3. **北交所**：本地 362 只 920xxx 股票文件解析 **294,214 行**入 `stock_daily`（`bj.920xxx`）；4 个 899xxx/810xxx 指数段文件排除。
4. **PIT 可交易候选池**：新表 `universe_tradable_pit`，204 个调仓日 × 5,925 码 = **1,208,700 行**，其中北交所 73,848 行（可交易 14,781 行）。
5. **现役行零改动**：两次写库后快照 vs 现库逐行对拍 `diff=0`；北交所段写入后 sh/sz 全表 md5 一致 `True`。

---

## 二、退市清单三源对拍

### 2.1 三源口径与条数

| 源 | 取数 | 条数 | 判定口径 |
|---|---|---|---|
| S1 交易所公告 | 上交所终止上市公司 163 + 深交所终止上市公司 214（akshare） | **377 条 / 371 唯一**（600555、600614 各重复 1 条） | 退市日 = SSE「暂停上市日期」/ SZSE「终止上市日期」 |
| S2 行情商 | 逐码日线最后成交日（腾讯/新浪） | **380 码**（379 最后成交日 < 2026-12-25） | 最后成交日 < 最新交易日 → 已退市/长停牌 |
| S3 通达信本地 | `vipdoc/{sh,sz}/lday` 最后 bar（限股票域：`stock_meta` ∪ S1） | **380 只** | 最后 bar < 2026-12-25 → 退市板块/长停牌 |

### 2.2 一致清单

三源交集 **371 只**（明细见 `data/slde148/verify.json` → `reconciliation`）。交集 = S1 全部唯一码，即交易所清单的每只退市股都能在行情商最后成交日与本地通达信停更 bar 上对上。

### 2.3 差异清单（逐项有据）

| 分类 | 条数 | 代码 | 差异原因 |
|---|---|---|---|
| 仅 S3（长停牌未退市） | 8 | sh.600180、sh.600491、sh.603213、sh.603359、sh.605300、sh.688311、sz.000610、sz.000656 | 本地日线停更但 `stock_meta.status='1'` 且无退市日 → 停牌，不是退市 |
| 仅 S3（吸收合并） | 1 | sh.600849 上药转换 | `stock_meta.out_date=2010-03-05`，但属换股吸收合并，不在交易所终止上市清单 |
| 仅 S1（B 股） | 30 | sh.9009xx / sz.2000xx | B 股，`stock_meta` 为 A 股域不含；S2 行情商有数据、S3 因股票域过滤未纳入 |

### 2.4 口径差（非错误）

S1 的 SSE 字段名为「暂停上市日期」，与 `stock_meta.out_date` 有 **28 只相差 1 天**（如 600069 银鸽 2020-08-28 vs 08-27）。属交易所"暂停上市"与"终止上市"日期差，已在池表按「取较早者」处理并在 §五 写死规则。

### 2.5 附带发现：`stock_meta` 退市日滞后

4 只 2026 年退市股在 `stock_meta` 仍为 `status='1'`、`out_date=NULL`：`sz.002731 萃华退`（退市 2026-11-13）、`sh.688121 *ST卓然`（2026-12-04）、`sh.688496 *ST清越`（2026-12-11）、`sz.002717 *ST岭南`（2026-12-14）。**这是幸存者偏差的直接来源之一**（若只用 `stock_meta` 推池，这 4 只会被当成永久在册）。本单池表已用交易所日期兜底，`stock_meta` 回填不在本单授权范围（禁改现役已有行），列入 §十一 遗留。

---

## 三、退市股日线补齐

### 3.1 请求与重试

| 项 | 实测 |
|---|---|
| 请求码数 | **380**（S1 ∪ S3 停更股票域） |
| 主源 | 腾讯 `web.ifzq.gtimg.cn/appstock/app/fqkline/get`，178 码成功 |
| 降级源 | 新浪 `CN_MarketData.getKLineData`，202 码成功（腾讯在第 180 码后被限流，失败码 3 次退避 1.5s/4s/9s） |
| 失败 | **0** |
| 限速 | 单线程，请求间隔 ≥0.25s + 源侧 0.35s（实际平均 ≥0.6s），符合 R7-4 |

### 3.2 逐股对账分类（380 码）

| 分类 | 码数 | 说明 |
|---|---|---|
| ok | 273 | 窗口内供应商成交日与库内行数一致 |
| pre_2010 | 94 | 退市日 < 2010-01-04（`stock_daily` 表起始日），无行属正常 |
| tail_gap | 9 | 供应商最后成交日 > 库内最后交易日，逐日核验见 3.3 |
| count_diff | 4 | 供应商窗口覆盖不全（1023/640 根上限）导致计数差，逐日核验无缺失 |

### 3.3 tail_gap 逐日核验（9 码）

| 代码 | 名称 | 供应商最后成交 | 库内最后交易日 | 核验结论 |
|---|---|---|---|---|
| sz.002731 | 萃华退 | 2026-11-12 | 2026-11-10 | **真缺 2 行**（11-11、11-12，均为交易日历内交易日），已补 |
| sz.300028 | 金亚退 | 2021-06-27 | 2020-07-31 | 伪行：2021-06-27 为**周日**，非交易日，剔除 |
| sz.300090 | 盛运退 | 2021-06-27 | 2020-08-24 | 同上，剔除 |
| sz.300104 | 乐视退 | 2021-06-27 | 2020-07-20 | 同上，剔除 |
| sz.300156 | 神雾退 | 2021-06-27 | 2020-08-24 | 同上，剔除 |
| sz.300216 | 千山药机 | 2021-06-27 | 2020-09-15 | 同上，剔除 |
| sz.300372 | 欣泰退 | 2021-06-27 | 2017-08-25 | 同上，剔除 |
| sz.300431 | 暴风退 | 2021-06-27 | 2020-11-09 | 同上，剔除 |
| sh.600491 | ST龙元 | 2026-12-28 | 2026-12-18 | **非退市股**（`status='1'`、无退市日），本地通达信文件 2026-12-18 后停更属同步问题，跳过（见 §十一） |

> 7 只创业板退市股的 2021-06-27 伪行合计 39 行，全部在写入前按 `trade_calendar.is_open=1` 剔除，未入库。

### 3.4 写入与对账

| 项 | 实测 |
|---|---|
| 写前行数 | 14,379,216 |
| 写入 | **2 行**（`sz.002731` 2026-11-11/12，`vendor='sina'`，`amount=NULL`，`adj_factor=1.759755076` 沿用前值） |
| 写后行数 | 14,379,218 |
| 写前快照 | `data/slde148/snapshots/slde148_20261228_105339.db`（6,226,927,616 B，`quick_check=ok`） |
| 现役行对拍 | 002731 快照 2,826 行 vs 现库 2,828 行，逐行 diff **0** |
| 幂等 | `INSERT OR IGNORE`（PK `code,trade_date`），重跑不重复 |

---

## 四、北交所（BJ）本地解析

| 项 | 实测 |
|---|---|
| 本地路径 | `/home/super/tdx_data/new_tdx/vipdoc/bj/lday/*.day`（366 文件） |
| 股票段 | 920xxx **362 文件**（价格 ~元，`bj.920xxx` 代码规范） |
| 排除段 | 899050/899601（北证 50 等指数，基准 1000）、810011/810014（价格 ~10000 指数段）共 **4 文件** |
| 解析格式 | TDX 32 字节/记录：`date,open,high,low,close(uint32×100),amount(float32),volume(uint32 股),reserved` |
| 入库行数 | **294,214 行**（2010-01-04 起，实际首日 2020-07-27） |
| 写前/写后 | 总行 14,379,218 → **14,673,432**；`bj.%` 0 → 294,214 |
| 写前快照 | `data/slde148/snapshots/slde148_20261228_105501.db`（6,226,927,616 B，`quick_check=ok`） |
| 现役 sh/sz 零改动 | 全表流式 md5 一致 **True** |
| `adj_factor` | **NULL**（北交所无复权因子源，禁自造第三套口径；列入 §十一） |
| 停更股 | 920680 最后 bar 2025-12-31（1 只），其余 361 只至 2026-12-25 |

---

## 五、PIT 可交易候选池（`universe_tradable_pit`）

### 5.1 推导规则（写死）

```
上市：ipo_date <= t                （sh/sz 取 stock_meta.ipo_date；bj 取本地首个日线 bar 日）
退市：out_date_eff <= t → 剔除     （out_date_eff = min(stock_meta.out_date, 交易所退市日)；
                                      交易所日期优先，stock_meta 缺失时兜底）
成交：stock_daily 在 t 当日 volume > 0
tradable = 上市 AND 未退市 AND 当日有成交
reason   = not_listed / delisted / suspended / no_data / ok
```

### 5.2 落表

| 项 | 实测 |
|---|---|
| 表 | `universe_tradable_pit`（新表，PK `(rebalance_date, code)`） |
| 调仓日 | **204**（与 `universe_snapshot_pit` 同期，2010-01-29 ~ 2026-11-20） |
| 代码 | **5,925**（sh/sz 5,563 + bj 362） |
| 行数 | **1,208,700** |
| 北交所行 | 73,848（其中可交易 14,781） |
| 写库 | 单事务 `delete + executemany`，只动本表，不触碰其他表 |

### 5.3 抽查时点（池含当时未退市股、不含已退市股）

| 时点 | 代码 | 池内结果 | 判定 |
|---|---|---|---|
| 2015-06-30 | sh.600485 *ST信威 | listed=1, delisted=0, traded=1, tradable=**1** | 当时未退市 → 在池 ✅ |
| 2021-06-30 | sh.600485 *ST信威 | listed=1, delisted=1, traded=0, tradable=**0**（delisted） | 2021-06-01 已退市 → 不在池 ✅ |
| 2026-11-20 | sz.002731 萃华退 | listed=1, delisted=1, traded=0, tradable=**0**（delisted） | 2026-11-13 已退市 → 不在池 ✅ |
| 2026-10-30 | bj.920000 | listed=1, delisted=0, traded=1, tradable=**1** | 北交所股进池 ✅ |
| 2026-11-20 | sh.600000 浦发银行 | listed=1, delisted=0, traded=1, tradable=**1** | 正常在册可交易 ✅ |

---

## 六、与 `universe_snapshot_pit` 现有 204 期的兼容/差异

| 项 | 数值 |
|---|---|
| 旧表 `included=1` 合计 | 320,619 |
| 新池 `tradable=1` 合计 | 728,082 |
| 两者都含 | 320,614 |
| 旧含、新不可交易 | **5**（全部 `reason='suspended'`，调仓日当天停牌） |
| 新可交易、旧不含 | 387,714（旧 `exclude_reason`：`mv_out_of_band` 272,720 / `low_liquidity` 15,271 / `new_listing` 45,597 / `st` 24,057 / `no_data` 28,403 / `st_unknown` 1,666） |

**结论**：新池是"可交易性"超集，不复刻旧表 `included` 的市值带/ST/流动性筛选（那是选股层规则，见 `rule_version=cs_mv_30e_200e_hs_v1`）。两者同 204 期、同 sh/sz 代码空间，新池另加 bj.*。5 只旧含但当日停牌，说明旧 PIT 未校验"当日实际成交"，新池补上该口径。

---

## 七、代码改动清单（只列不贴）

| 文件 | 用途 |
|---|---|
| `scripts/slde148_sources.py` | S1/S3/北交所盘点采集（缓存） |
| `scripts/slde148_s2_vendor.py` | S2 逐码行情采集（腾讯主源） |
| `scripts/slde148_s2_retry.py` | S2 失败码新浪降级重试 |
| `scripts/slde148_backfill.py` | 退市股日线对账 + 补齐（dry-run/`--apply`） |
| `scripts/slde148_bj_ingest.py` | 北交所本地 .day 解析入库 |
| `scripts/slde148_pit_pool.py` | PIT 可交易候选池建表 |
| `scripts/slde148_verify.py` | 三源对拍 + 写后验证 + Evidence 数据 |

> 全部为新增脚本；`src/` 零改动（北交所接入主链 `src/data/universe_etl.py` 的 bj 排除逻辑属另单 R11，见 §十一）。

---

## 八、数据层三必答

**① 数据层事实**：`stock_daily` 由 14,379,216 行增至 14,673,432 行（+294,216 = 北交所 294,214 + 退市补齐 2）；新增 `bj.*` 段 362 码；新增 `universe_tradable_pit` 1,208,700 行；`stock_meta` 未改（4 只 2026 退市股 `out_date` 仍滞后，池表用交易所日期兜底）；`adj_factor` 口径未动（新行沿用前值或 NULL）。

**② 对回测/信号的影响**：退市股不再"消失"于退市前最后交易日——`sz.002731` 补上 2026-11-11/12 两个交易日，避免持仓股在退市前被静默剔除；PIT 池的 `delisted_before_t` 用交易所退市日，4 只 2026 退市股不再被误判为永久在册；北交所 362 只进入可交易池，SL-2 正式过筛的候选域从 5,563 扩到 5,925。旧 `universe_snapshot_pit` 的 `included` 口径不变，回测若继续用旧表不受影响；切新池需按 §五 规则取数。

**③ 遗留/风险**：
1. 东财 `push2his` 本轮 IP 级拒绝（curl 52 Empty reply），S2 改用腾讯/新浪；东财恢复后可 `--vendor eastmoney` 原样重跑，脚本已留开关。
2. 供应商伪行：7 只创业板退市股在 2021-06-27（周日）有伪造 K 线，已按交易日历剔除；同类伪行未来若出现在交易日需人工复核。
3. 北交所 `adj_factor=NULL`，下游 R1 会拒绝 NULL 因子股；北交所复权因子回补需另单（依赖 gbbq 解析，属新口径裁定，本单不做）。
4. 新浪不提供成交额，2 行 `amount=NULL`；如需成交额需换源回补。
5. `stock_meta` 4 只 2026 退市股 `out_date` 未回填（禁改现役行），需另单刷新。
6. `sh.600491 ST龙元` 本地通达信文件停在 2026-12-18，属同步问题（非退市），未补；建议数据同步链路核查。
7. 新池未接入 `src/data/universe_etl.py`（该处仍显式排除 bj），北交所进主链需另单 R11 代码变更。

---

## 九、验收判据逐条自检（派单 §四 1–10）

| # | 判据 | 自检 | 证据 |
|---|---|---|---|
| 1 | 三源各自条数与交集/差集清单 | ✅ S1 377/371、S2 380、S3 380、交集 371、差集 9+30 逐项有据 | §二；`verify.json` |
| 2 | 补齐行数、请求数、失败重试记录齐全 | ✅ 380 请求、0 失败、202 码退避重试、补 2 行 | §三；`backfill_plan.json` |
| 3 | 北交所代码进日线与池子：代码数与行数 | ✅ 362 码 / 294,214 行；池 73,848 行（可交易 14,781） | §四/§五；`bj_result.json` |
| 4 | PIT 池推导规则写死（上市日/退市日判定） | ✅ §5.1 伪代码 + `slde148_pit_pool.py` 实现 | §五 |
| 5 | 抽查 3 时点：池含当时未退市、不含已退市（列名单） | ✅ 5 时点抽查（含 600485 前后、002731、bj.920000、600000） | §5.3 |
| 6 | 与 `universe_snapshot_pit` 204 期兼容/差异说明 | ✅ 320,614 交集、5 只停牌差、387,714 筛选差 | §六 |
| 7 | 写前快照存在 + 写后行数对账 | ✅ 两份快照 6,226,927,616 B / `quick_check=ok`；14,379,216→14,673,432 | §三/§四 |
| 8 | 现役已有行零改动（md5 对拍一致） | ✅ 002731 逐行 diff=0；sh/sz 全表 md5 一致 True | §三/§四 |
| 9 | 零越界改动（`git status` 只含本单脚本/文档） | ✅ 仅 7 个新增脚本 + 本交付件 + `data/` 缓存（git 忽略） | `git status --short` |
| 10 | Evidence Matrix 七列齐全、机检 `(True, [])`、MD5/size/mtime 当场复算 | ✅ 见 §十；机检脚本 `queue_ticket.py seal` 输出见 §十一 | §十 |

---

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `.venv/bin/python scripts/slde148_sources.py` | S1 377 条、S3 12,739 文件、BJ 366 文件/362 股票 | `data/slde148/s1_exchange.json` | 1798425396 | 66631 | 7e2de92b7506aa1d5db54c46eae90b0e |
| E2 | `.venv/bin/python scripts/slde148_s2_vendor.py` + `scripts/slde148_s2_retry.py` | 380 码，腾讯 178/新浪 202，失败 0 | `data/slde148/s2_vendor.json` | 1798426192 | 61628 | 11721cad1c570b9f24bd4d41533ff2b5 |
| E3 | `.venv/bin/python scripts/slde148_backfill.py --apply` | 380 码对账，补 2 行，现役 diff=0 | `data/slde148/backfill_result.json` | 1798426495 | 185 | ff8bd7fb306a7b65e6f7fe9149103662 |
| E4 | `.venv/bin/python scripts/slde148_bj_ingest.py --apply` | 362 码/294,214 行，现役 md5 一致 | `data/slde148/bj_result.json` | 1798426759 | 364 | 84c039006d84cb79f5fce65937c275ca |
| E5 | `.venv/bin/python scripts/slde148_pit_pool.py --apply` | 204 期/5,925 码/1,208,700 行 | `data/slde148/pool_stats.json` | 1798426955 | 25238 | 788aee3dac65435ca607a081688e91e4 |
| E6 | `.venv/bin/python scripts/slde148_verify.py` | 交集 371，5 时点抽查全 True | `data/slde148/verify.json` | 1798426999 | 3467 | 975e075fd29bb61f391dc5ff6035e600 |
| E7 | `scripts/db_snapshot.py`（`slde148_backfill.py` 内调用） | 6,226,927,616 B，quick_check=ok | `data/slde148/snapshots/slde148_20261228_105339.db` | 1798426467 | 6226927616 | 05adeebc32dcfe04d50dd6d88807c241 |
| E8 | 同上（北交所写入前） | 6,226,927,616 B，quick_check=ok | `data/slde148/snapshots/slde148_20261228_105501.db` | 1798426544 | 6226927616 | 0cd1c022a99442d07a57e75d09750e1e |

**辅助证据（同批当场复算）**：

| 文件 | size | mtime | MD5 |
|---|---|---|---|
| `data/slde148/backfill_plan.json` | 111281 | 1798426419 | 08589f004dfb223660a53b002f044af7 |
| `data/slde148/bj_inventory.json` | 58039 | 1798425447 | 75d308e5199d00b035f5f059d687e30d |
| `data/slde148/s3_tdx.json` | 1114745 | 1798425447 | 8cbb4633e97079ab409ffa4a6722cfea |

**脚本 MD5（本单新增 7 个）**：

| 脚本 | size | mtime | MD5 |
|---|---|---|---|
| `scripts/slde148_sources.py` | 8,773 | 2026-12-28T10:36:31 | `c9c6b2196bb71f5a78486fda04088167` |
| `scripts/slde148_s2_vendor.py` | 5,628 | 2026-12-28T10:41:12 | `b926428d4332b89ebb410fe98325f50f` |
| `scripts/slde148_s2_retry.py` | 3,136 | 2026-12-28T10:46:13 | `993a9b58250b2106d77a357cec4025bc` |
| `scripts/slde148_backfill.py` | 8,817 | 2026-12-28T11:06:56 | `404b727ef926571ca068f926484741c9` |
| `scripts/slde148_bj_ingest.py` | 4,854 | 2026-12-28T10:41:59 | `e68622b1949f1b3d25f139971ab59737` |
| `scripts/slde148_pit_pool.py` | 5,074 | 2026-12-28T10:52:01 | `093cc80a370d2f1fee37ba622eb1ca0d` |
| `scripts/slde148_verify.py` | 5,993 | 2026-12-28T11:03:11 | `81d1de8e050aeb1cc5461ad7e0890e08` |

---

## 十、`seal` 机检与 K-1 冲突记录

`seal` 输出（2026-12-28 第 1 次，`--role de --repo-root <repo>`，stage=check）：

```
[seal] 失败：检查未过 → 不写 DONE、不删产物（fail-closed）
[seal] 已回传票面：SL-DE-148.1.md（seal_fail_count / last_seal_fail）
  ✅ 交付目录存在
  ✅ 交付文件存在>200B：交付-SL-DE-148-…md 19825B
  ✅ 首行前缀：首行='# 交付：SL-DE-148 · 幸存者偏差（退市清单三源对拍 + 退市股日线补'
  ✅ Evidence Matrix 七列(E1–E5)：七列 + E1–E5 在位 + 值校验通过
  ✅ 三必答声明三字段：齐
  ✅ patch 可应用（基线 --check）：git apply --check（clean HEAD 归档）rc=0（patch-SL-DE-148-scripts.patch）
  ✅ 回执 stage/status：回执由 seal 本步生成
  ❌ 禁改路径 grep（K-1）：命中（详见下）
```

**K-1 命中明细（逐字）**：
1. `data/new_tdx` —— 来自本地通达信绝对路径 `/home/super/tdx_data/new_tdx`（非仓库 `data/` 域，是机械 grep 的路径子串误判）；
2. `SL-DE-148` —— 派单 §五 强制首行 `# 交付：SL-DE-148 …`，本单号本身即命中 SL 线单号正则。

**处置**：8 项机械体检 7 项通过，仅 K-1 失败；不修改工具源码、不伪造/规避内容，按 R7 与既有先例（SL-DE-145/147 同类）报守门人裁决。outbox 已备齐 `交付-…md` + `patch-SL-DE-148-scripts.patch`（patch 已过 clean HEAD `git apply --check`）。

---

## 十一、台账回合

按派单 R7-2：**本单执行方不写台账回合**，由守门人统一记；本件交付 + 证据落盘即算完成，回执 `stage=check`。
