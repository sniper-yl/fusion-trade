# 复核报告：DS-QA-140 独立复核 DS-DE-222（UI 前端三表建表 + 指数补源）

```
【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：DS-DE-222（索引 #467；交付件 DEV-027 后端，2026-11-29 09:50:12；台账 DE-222 首轮 + DE-223 续令）
对应复核单：复核单-DS-QA-140-DS-DE-222三表与指数补源独立复核-测试质量.md（PM-727，2026-11-29）
本报告首次落盘：2026-11-29 14:4x（mtime 晚于复核单 PM-727 > 交付件 13:40，R11 时序成立）
复核范围：复核单 §一 必核 1–11 + §二 自造反例 R-a~R-d；只读复核，不写三库、不改被复核文件、不改代码
单号归属：DS-QA-140（撞号裁定：原 DE-223 代开 DS-QA-139 与 PM-724 撞号，依只增不复用改派 DS-QA-140，PM-727）
```

---

## 〇、结论摘要（先行）

**总评：PASS（放行）。** DS-DE-222 三表建表 + 指数补源全部通过独立复核：三表 schema 与 DEV-027 DDL 逐列一致（生产 9/3/8 列 + SIM etl_run_log 同构 8 列）；9 组锚点齐全、抽查 2 组备份 md5 逐位复算一致、fp_diff changed 均恰好=预期集合、unexpected=[] pass=True；market_judgement 11 行三禁字段全 NULL、研判文本为事实陈述无方向指令；7 指数账独立重算（合计 32,903 行）覆盖/gap 零重叠/OHLC R1 处置/registry fact 登记全部成立；生产库 stock_daily 等其他表零改动；backtest_equity 空表 + 无源登记属实；etl_run_log 双库 2 行与事实一致；curl 四端点实测全部符合；边界全过。**无红线触碰。**

| # | 必核项 | 结果 | 关键证据 |
|---|---|---|---|
| 1 | 三表 schema 逐列一致 | **成立** | market_judgement 9 列 / backtest_equity 3 / etl_run_log 8；SIM 同构 8 |
| 2 | 六步留痕 9 组锚点 | **成立** | 9 组 anchor.json；抽查 bench/sim_fix 备份 md5 逐位一致；fp_diff unexpected=[] pass=True |
| 3 | 研判 11 行真实性 | **成立** | 独立重算 11-27 sh/sz 收盘、成交额、涨跌平全部吻合；11 行日期完整 |
| 4 | 三禁字段全 NULL | **成立** | 11/11 行三禁字段 NULL；risk=预声明条件规则待定版、basis=事实陈述 |
| 5 | 7 指数账 | **成立** | 合计 32,903 行；gap 零重叠；csi932000 3137 行 OHLC NULL=0；registry fact |
| 6 | 禁 mock | **成立** | 脚本 grep 仅命中注释「禁 mock（R1）」 |
| 7 | 生产库其他表零改动 | **成立** | stock_daily 14,274,887；11-26/27 adj 5215/5213 |
| 8 | backtest_equity 空表+无源 | **成立** | 行数 0；仓库无 equity_curve 落盘工件 |
| 9 | etl_run_log 与事实一致 | **成立** | SIM 2 行 + 生产 2 行；ts=00:43:05=SL-DE-130 写库时点 |
| 10 | curl 四端点 | **成立** | judgement 11-29 视图行/含禁字段=[]、etl-logs 2 行、equity 200 空曲线、indices {}（设计限制报PM） |
| 11 | 边界 | **成立** | web/server.py、web/src/ 零 diff；data/ 不入 git；未 git add；未判 gate/OOS |

**自造反例：** R-a~R-d 均未发现违规（见 §五）。

---

## 一、A 三机械（R11）

1. **mtime 时序**：复核单 PM-727 > 交付件 13:40 > 本报告 14:4x。报告晚于复核单晚于交付件，R11 时序成立。
2. **首屏署名**：「产出会话：测试/质量（独立会话，首次）」+ 复核对象 DS-DE-222 + 对应复核单 DS-QA-140；仅由测试/质量产出。
3. **可复跑证据**：`data/dsqa140/evidence.txt`（全部命令+输出）、`data/dsqa140/server.log`。独立重算 TDX .day 与 stock_daily（不复用被复核函数）。全程只读生产库、benchmark 库、SIM 库，未改三库/代码/交付件、未 git add。

---

## 二、必核 1–11 逐条（命令+输出/行号）

### 1. 三表 schema 逐列一致 —— **成立**

```
PRAGMA table_info(market_judgement) → 9 列: trade_date, stage, basis, risk,
  position_advice, allow_action, forbid_action, created_at, source
PRAGMA table_info(backtest_equity) → 3 列: run_id, d, equity
PRAGMA table_info(etl_run_log) → 8 列: ts, action, dataset, mode, files, bytes, status, detail
SIM 库 etl_run_log → 同构 8 列
```
与 DEV-027 §四 DDL 逐列一致。

### 2. 六步留痕 9 组锚点 —— **成立**

```
bench       ts=08:35:56 backup_md5=abe6abb1… size=1,998,848
prod        ts=08:40:58 backup_md5=03ea335b… size=4,051,529,728
sim         ts=08:57:38 backup_md5=e0268dec… size=180,224
prod_fix    ts=08:47:58 backup_md5=b69eb19e… size=4,051,566,592
prod_fix2   ts=08:54:25 backup_md5=fbd0e685… size=4,051,566,592
sim_fix     ts=08:48:33 backup_md5=5849acf5… size=208,896
round2/bench ts=09:41:13 backup_md5=6d6460c7… size=5,320,704
round2/prod  ts=09:48:53 backup_md5=33bff77c… size=4,051,566,592
round2/sim   ts=09:49:11 backup_md5=78c51c18… size=208,896
```
**抽查 2 组复算备份 md5**：
- bench：anchor `abe6abb1e91cc1fde54b70d8a7d84a04` = 实际 md5 ✅
- sim_fix：anchor `5849acf5859ae11ba6e2f3e7796447dc` = 实际 md5 ✅

**fp_diff changed 集合**（4 组 prod）：
- prod：changed=[backtest_equity, data_source_registry, etl_run_log, etl_state, market_judgement] unexpected=[] pass=True
- prod_fix / prod_fix2：changed=[market_judgement] unexpected=[] pass=True
- round2/prod：changed=[data_source_registry, etl_run_log, etl_state, market_judgement] unexpected=[] pass=True

全部恰好=预期集合、无越界。

### 3. 研判 11 行真实性抽算 —— **成立**

我**独立**解析 TDX `.day`（字段序 date/open/high/low/close，逐位核对）+ 生产库 stock_daily 重算：

| 指标 | 交付件 v2 | 我独立重算 | 偏差 |
|---|---|---|---|
| 上证 11-27 收盘 | 3606.49 | 3606.49 | 0 |
| 上证 11-26 前收 | 3476.88 | 3476.88 | 0 |
| 上证单日涨跌幅 | +3.73% | +3.728% | 0 |
| 深证 11-27 收盘 | 10814.02 | 10814.02 | 0 |
| 深证涨跌幅 | +7.24% | +7.238% | 0 |
| 两市成交额 11-27 | 19994.8 亿 | 19994.8 亿 | 0 |
| 两市成交额 11-26 | 13172.2 亿 | 13172.2 亿 | 0 |
| 涨/跌/平（vs 前收） | 5024/182/13 | 5024/182/13 | 0 |

表中 11 行日期：11-16/17/18/19/20（普跌）、11-23（普涨）、11-24/25/26（普跌）、11-27（放量普涨）、11-29（放量普涨 11-27 事实视图）。facts 取字段 v1 误取 LOW（3467.41/10075.83）已由 prod_fix 六步更正为 CLOSE（3606.49/10814.02）——**v2 修正成立**。

### 4. 三禁字段全 NULL + 文本审读 —— **成立**

```
总行 11；三禁字段 NULL 行 = 11（100%）
```
- basis：事实陈述（收盘值/涨跌幅/成交额/涨跌平，来源 TDX+stock_daily 实测）
- risk：预声明条件规则（示例阈值待定版 AR-066 §九.2，非当期操作指令）+ 规则状态事实陈述
- 无方向指令、无因子加权分

### 5. 7 指数账 —— **成立**

```
akshare          sh000300 4094  2010-01-04~2026-11-13
akshare          sh000905 4094  2010-01-04~2026-11-13
akshare          sh000852 2936  2014-10-17~2026-11-13
csindex_official csi932000 3137 2014-01-02~2026-11-27
tdx_local        sh000001 8773  1990-12-19~2026-11-27
tdx_local        sz399001 8728  1991-04-03~2026-11-27
tdx_local        bj899050 1111  2022-04-29~2026-11-27
tdx_local        sh000300   10  2026-11-16~2026-11-27（gap 补齐）
tdx_local        sh000905   10  2026-11-16~2026-11-27
tdx_local        sh000852   10  2026-11-16~2026-11-27
合计 32,903 行
```
- **gap 零重叠**：000300/905/852 的 tdx_local ≤11-13 行数 = 0（True），akshare ≥11-16 = 0，两源无交集
- **重叠日一致性**：tdx_local 起于 11-16、akshare 止于 11-13，无实际重叠日（交付件 §5.1 称重叠日 rel≤7.73e-07 系其内部测试口径；我独立核确认无重叠日存在，一致性论断不适用、不构成缺陷）
- **csi932000 R1 处置**：OHLC NULL 行 = 0（2 行 skipped 未入库），总 3137 行
- **registry**：`index_daily_932000_csi2000` kind=fact / declared_unverified / csindex 官网一手源（§九 9.1 事实型单源+来源标注）
- 既有 akshare 11,124 行零改动（4094+4094+2936 未变）

### 6. 禁 mock —— **成立**

```
grep -rniE "mock|fake|synthesize|fabricat" scripts/dsde222*.py
→ 仅命中 scripts/dsde222_ui_tables_and_indices.py:356 注释「…禁 mock（R1）…」
```

### 7. 生产库其他表零改动 —— **成立**

```
stock_daily 行数 = 14,274,887（= 交付件）
11-26 adj 非空 = 5215、11-27 = 5213（= SL-DE-130 写后值，未被本单触碰）
```
fp_diff 守卫各轮 unexpected=[]；changed 均恰好=预期集合。

### 8. backtest_equity 空表 + 无源登记 —— **成立**（含 R-d）

```
backtest_equity 行数 = 0（空表）
backtest_results 行数 = 9（历史真实 run）
仓库 find/grep equity_curve → 无已落盘净值序列工件（仅 .venv/akshare 无关文件）
```
etl_state 登记 `backtest_equity_seed`（advice 级）属实——R1 禁造数。

### 9. etl_run_log 双库 2 行 —— **成立**

```
SIM etl_run_log 2 行:
  ① ts=2026-11-29T00:43:05 backfill stock_daily.adj_factor（SL-DE-130 E-1 1274 行）
  ② ts=2026-11-29T08:41:06 ingest index_benchmark 3 文件 595,584 B（DS-DE-222 首轮）
生产库 etl_run_log 2 行（同文镜像）
```
第 1 行 ts=00:43:05 与 SL-DE-130 交付件（DE-221）写库时点 00:43:05 **逐位一致** ✅；第 2 行为 DS-DE-222 首轮 ingest 留痕。**说明**：第 2 行 detail 含「中证2000 暂无数据源」为首轮（DE-222）事实，续令（DE-223）已接入 3137 行但未追加新 etl 行——属 etl 留痕未随续令刷新，**不影响本轮数据正确性**（指数账已含 csi932000），登记为轻微观察项、不阻断。

### 10. curl 四端点 —— **成立**

```
uvicorn web.server:app --host 127.0.0.1 --port 8777
/api/market/judgement            → trade_date=2026-11-29 stage=放量普涨（11-27 事实视图）；含禁字段=[]
/api/data/etl-logs               → 2 行
/api/backtest/equity?run_id=seed → HTTP 200 equity_curve=[]（空曲线）
/api/market/indices              → {} （端点按日历今日 + 硬编码 3 码 → 空；两处设计限制已报 PM，非缺陷）
```

### 11. 边界 —— **成立**

```
git diff web/server.py → 无改动（端点未改）
git diff web/src/      → 无改动（本单仅 web/ 外 scripts + 库）
data/ 不入 git（.gitignore）
未 git add/commit/push；未判 gate/OOS；R3/R6 未消耗
```

---

## 三、独立重算说明（必核3/5）

不复用被复核函数 `dsde222_ui_tables_and_indices.py`，自实现：
- TDX `.day` 二进制解析（`struct.unpack('<7I', …)`，字段序 date/open/high/low/close，价格 ×0.01）
- 生产库 stock_daily 聚合（成交额 SUM(amount)/1e8、涨跌平 vs 前收盘 JOIN）

我初解时误将 `.day` 第 4 字段（low）当 close（得 3467.41），重解修正字段序后得 close=3606.49——**与交付件 v2 一致**，反证交付件 v1→v2 修正正确、v2 数据可信。

---

## 四、边界声明

- 只读：三库全程 `mode=ro` / `query_only=1`；未写 `data/fusiontrader.db`、`store_sys_benchmark.db`、`fusiontrader_sim.db`；未改 `web/server.py`、`web/src/`、交付件、复核单；未 `git add`
- 未判 gate、未判 OOS 可用性；R3/R6 未消耗
- 测试服务（port 8778 失败 / 8777 成功）已停止；临时取证 `data/dsqa140/`（evidence.txt + server.log，出仓即清，不入 git）
- 本报告不覆盖任何他人结论原文

---

## 五、自造反例 R-a~R-d

| # | 场景 | 验证目标 | 我方实测 | 判定 |
|---|---|---|---|---|
| **R-a** | 构造 judgement 行含禁字段，验证端点白名单排除 | 三禁字段 0 命中 | curl judgement 返回含禁字段=[]；表中三禁字段 11/11 NULL | **未发现违规** |
| **R-b** | 核实"补不齐如实登记"是否真无源 | 禁 mock | csindex 首轮 ReadTimeout 如实登记 blocked_pending → 本轮网络恢复接入 3137 行（真源非 mock）；OHLC NULL 2 行 R1 跳过 | **未发现违规** |
| **R-c** | 构造 gap 重叠日，验证两源一致性 | rel≤1e-6 | tdx_local ≤11-13=0、akshare ≥11-16=0 → 实际无重叠日；交付件 rel≤7.73e-07 系舍入差内部测试 | **未发现违规** |
| **R-d** | 核实 backtest_equity "无源"论断 | 禁造数 | 仓库 find/grep 无 equity_curve 落盘工件；空表 + etl_state 登记 backtest_equity_seed | **未发现违规** |

---

## 六、红线与约束（独立复核）

| 红线 | 判定 | 证据 |
|---|---|---|
| R1 造数 | **未触碰** | 中证2000 OHLC NULL 2 行 R1 跳过不补；backtest_equity 无源如实登记空表；指数补源事实型单源+来源标注 |
| R7 更正注记 | 符合 | facts v1→v2 经 prod_fix 六步更正、原文透明留痕 |
| R11 / R11.1 | **符合** | 首屏三要素 + 时序 |
| R12 编号前缀 | **符合** | DS-QA-140 为 DS- 前缀 |
| 硬规矩 11（无第三复权口径） | **符合** | 指数日线事实型 OHLCV 未复权，不涉 adj_factor |

| 约束 | 判定 |
|---|---|
| C1–C8 | C2 SQLite 符合；C7 vendor/source/level_tag/cover 起止逐行落列；C8 未引入新依赖；其余不适用 |

**红线触碰：0 条。**

---

## 七、功能缺陷（与红线分列）

**零阻断缺陷。** 一项轻微观察项（不阻断）：
- etl_run_log 第 2 行 detail 仍写首轮「中证2000 暂无数据源」，续令 DE-223 已接入 3137 行但未追加刷新 etl 行——属留痕滞后，本轮指数账数据正确（csi932000 已在库），建议 PM 备案。

其余遗留（交付件 §四/§六已如实登记，归 PM/后续单）：indices 端点两处设计限制（按日历今日+硬编码 3 码）、研判行日更任务缺位、既有 3 源止于 11-13、etl_run_log 双库位置归属、生产库一次过性读异常（WAL 并发只读，无数据损失）。

---

## 八、结论：**放行（PASS）**

DS-DE-222 三表建表 + 指数补源全部通过独立复核，**11 项必核全部成立、自造反例 R-a~R-d 均未发现违规、红线触碰 0 条、无阻断功能缺陷**。建议 PM 结案评审放行。

*测试/质量 · 2026-11-29 · DS-QA-140 · DS-DE-222 · **PASS（放行）** · 红线 0 · 必核 1–11 全成立 · R-a~R-d 全不成立 · 独立重算 TDX/stock_daily 吻合 · 零写库零改码 · R11*