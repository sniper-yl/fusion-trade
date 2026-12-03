# 交付：SL-DE-137 · PEAD 盈利事件链 SUE 构造与数据画像

> 产出会话：数据工程　单号：SL-DE-137（索引 #5005，派单回合 SL-281）　交付时间：2026-12-02
> 执行范围以派单文件 §一/§五 为限；本单写库仅限新增表，既有表零改动（见 §六 零越权自证）。

## 【交付】

- **任务对应**：SL-DE-137 PEAD 盈利事件链 SUE 构造与数据画像（策略线，守门人派单）
- **线别**：策略线
- **改了什么**：
  - 生产库 `data/fusiontrader.db` **新增一表** `stock_pead_factor`（140,165 行 = stage1 预告 105,253 + stage2 快报 34,912，15 列 + 3 索引）；**既有 55 表零改动、零删除、零字段变更、零 `replace`**
  - 取证目录 `data/slde137/` 8 文件（构造脚本、画像 JSON、σ 跳过登记 23,773 行、时序异常登记、order_anomaly 对登记、md5 前后照、WAL 事件留痕），**不入 git**
  - git 改动文件清单（代码/脚本类）：无（构造脚本按派单 §六 落取证目录，不入 git；本单无 src/ 代码改动）
- **怎么验收**：§二 E-1~E-8 每项真实命令+实际输出；§三 反例 R1~R4；§六 零越权自证
- **自查结果**：E-1~E-8 全过，R1~R4 全过，零越权全过；执行中发生一次 WAL 未落盘事件，已按 SQLite 标准动作 checkpoint 处置并留痕（§七 透明声明）

## 一、因子口径（一句话版）

- **SUE【照搬 Bernard-Thomas 1989 随机游走版】**：`SUE = (eps_actual − eps_expected) / σ(Δeps)`；`eps_expected` = 上年同期 EPS（同 code 同 MMDD 报告期）；`σ(Δeps)` = 该 code 过去**严格早于当期**的至多 8 个同季 Δeps 样本 std（ddof=1），≥4 个有效才可用
- **σ=0/缺失 → SUE 置空 + 逐行登记，零填充**（R4）
- **事件日 T = `announce_date`（公告日）；as_of = announce_date**，逐行 assert 相等；禁 `report_period` 冒充（R1/L23）
- **三级事件链**：stage1=业绩预告（`stock_yjyg_report` 逐公告行，forecast_type/change_pct 方向原料）→ stage2=业绩快报（`stock_yjkb_report`，SUE 在本级计算）→ stage3=正式财报【**库内未落地，明示未覆盖**】
- `source='post_close'`（C7）；SUE 方向（正=超预期）未翻转未锁死，归守门人 gate1 检验

## 二、正向验收 E-1~E-8（真实命令 + 实际输出）

### E-1 SUE 构造（随机游走预期） ✅

命令：
```
.venv/bin/python data/slde137/build_pead_factor.py   # 脚本内 E-1 段
```
实际输出：
```
[E1/R4] SUE 可算 11139/34912; 跳过登记 23773/23773 行 (eps空 5720, 无上年同期 6072, σ历史不足 11981, σ=0 0)
```
- SUE 可算 **11,139 行**（stage2 内 31.9%）；跳过 23,773 行**全部逐行登记** `r4_sigma_skip_registry.csv` 后置空：σ 历史不足（<4 个有效 Δeps）11,981、无上年同期（上市未满 1 年）6,072、eps 本身 NULL 5,720、σ=0 0 行
- 样本输出（immutable 只读复验）：
```
sample_sue: sh.688235 百济神州 20260930 2026-11-06 stage2 SUE=2.2669 Δeps=3.35 σ=1.4778
sample_sue: sz.300107 建新股份 20260930 2026-10-21 stage2 SUE=0.3553 Δeps=0.1652 σ=0.465
sample_sue: sz.000028 国药一致 20260930 2026-10-21 stage2 SUE=0.0000 Δeps=0.0 σ=0.5834
```
（Δeps=0 → SUE=0 是合法值非缺失）

### E-2 事件日与 as-of ✅

- 事件日 T = `announce_date`；`as_of` 列逐行等于 `announce_date`，脚本 assert + 库内复验：
```
asof_neq_announce = 0   （140,165 行全量相等）
asof_eq_report_period = 0 （report_period 为 YYYYMMDD 格式，与 as_of 的 YYYY-MM-DD 不可能混同）
```
- yjyg 32,421 行 announce_date 早于报告期结束日属**年度预告的事前估计属性**（公告日即公开信息），非前视，as-of 纪律不变；快报报告已结束期间，其 4 行 announce≤period_end 为物理不可能的源异常 → 逐行登记排除（见 §三 R3）

### E-3 三级事件链 ✅（stage3 未落地已声明）

实际输出：
```
[E3] chain_linked=20164, yjyg_only=84158, yjkb_only=14748, order_anomaly=27(登记), stage3 正式财报=未落地(announcement_raw 仅15行)
```
- 对齐：仅同 `(code, report_period)` 等值 join（跨期泄漏机械不可能，join 键集合 ⊆ 链键集合 assert 过）
- 链覆盖（(code,report_period) 对粒度）：两极都有 **20,164 对**（其中 27 对「预告首公告晚于快报」的源数据时序异常逐对登记 `r3_order_anomaly_pairs.csv`，不静默改序）；仅预告 84,158 对；仅快报 14,748 对
- **stage3 正式财报【未覆盖】**：`announcement_raw` 仅 15 行年报 PDF 试点（category_ndbg_szsh），无全量正式财报公告表；三级链实做两级，待数据入库另单补第三级（R1 不代造）

### E-4 因子原始值落库（新表） ✅

表结构（实际 DDL）：
```sql
CREATE TABLE IF NOT EXISTS stock_pead_factor (
 code TEXT NOT NULL, name TEXT, report_period TEXT NOT NULL,
 announce_date TEXT NOT NULL, stage INTEGER NOT NULL, sue_value REAL,
 eps_actual REAL, eps_expected REAL, delta_eps REAL, sigma_delta REAL,
 forecast_type TEXT, change_pct REAL, chain_flag TEXT,
 as_of TEXT NOT NULL, source TEXT NOT NULL DEFAULT 'post_close')
```
验收命令与输出：
```
immutable ro: SELECT COUNT(*) FROM stock_pead_factor        → 140165
immutable ro: SELECT stage, COUNT(*) FROM stock_pead_factor GROUP BY stage
              → [(1, 105253), (2, 34912)]
immutable ro: SELECT code,name,report_period,announce_date,stage,forecast_type,change_pct,chain_flag,as_of
              FROM stock_pead_factor WHERE stage=1 ORDER BY announce_date DESC LIMIT 2
              → sz.301661 猎奇智能 20261231 2026-11-18 1 预增 257.665 yjyg_only 2026-11-18
              → sh.920319 天广实 20261231 2026-11-16 1 减亏 43.55 yjyg_only 2026-11-16
```

### E-5 样本画像 ✅

**公告月度分布**（两 stage 合计 140,165 条事件，验证 1/4/7/10 月集中披露）：

| 1月 | 2月 | 3月 | 4月 | 5月 | 6月 | **7月** | 8月 | 9月 | **10月** | 11月 | 12月 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **31,196** | 17,491 | 7,695 | **22,746** | 833 | 1,769 | **26,070** | 10,339 | 1,581 | **18,080** | 891 | 1,474 |

**1/4/7/10 四月合计占 69.98%**——与业界「季末后集中披露」一致（年报预告挤 1 月、年报快报挤 3-4 月、半年报挤 7-8 月、三季报挤 10 月）；12 月与 5/6/9/11 月为年度预告事前估计散布。

**SUE 分布**（n=11,139）：min=−61.34 / p01=−9.18 / p05=−2.84 / p25=−0.47 / **中位=+0.09** / p75=+0.68 / p95=+2.69 / p99=+5.54 / max=+35.94；mean≈−0.02，std=2.64（标准化的意外，均值≈0 中位微正，量纲合理；**重尾**：|SUE|>10 的极值来自小 σ 分母，登记供下游在 gate 检验时自行决定 rank/winsorize，本单不过滤不锁死）

**事件链覆盖**：总对 119,070 = 两级链 20,164（17%）+ 仅预告 84,158 + 仅快报 14,748；**三级全有票数=0**（正式财报级未落地，见 E-3）

**consensus 缺口登记**：`stock_consensus_eps` 仅 **120 行 / 40 票 / 2026~2028 年度口径 / fetch 2026-11-19 当前快照**——与历史 report_period **0 行可对齐**，不可作历史预期。影响：SUE 采用随机游走预期【照搬 B&T1989】，不含分析师预期信息，对高机构覆盖票的 surprise 幅度可能低估；下游如需 consensus 版 SUE 须先建 consensus 历史快照管线（另单），本单不代造（R1）。

### E-6 持有期与事件窗口定义（口径基线，不实算） ✅

- **事件日 T** = 各级各自 announce_date（预告先于快报，是 PEAD 的早期信号点）
- **持有期**：T+1 ~ T+20 三档 **CAR_5 / CAR_10 / CAR_20**（对比业界 60 日长持有；A 股 PEAD 短持有更强，好投汇先例 T2=5 日最短档）
- **事件窗口**：分析窗 [T−5, T+20]——公告前 5 交易日作抢跑对照，公告后 20 交易日作漂移主窗
- **CAR 公式**：`CAR_k = Π(1+ret_i) − 1`；价格基 `stock_daily.close × adj_factor`（库内现行复权口径，禁第三套）；`filled=1` 行不作采样点（R1），停牌缺失标 unavailable
- **交易约束**：涨停（`stock_limit_up` board/limit_pct，表覆盖 2010-01-05~2026-12-01）不可买入、跌停不可卖出、停牌（volume=0/缺行）不可成交；受限事件**逐条登记不可成交，不假设成交**（R10 未成交纪律同源）
- 本单不实算不预演（不消耗 R3/R6）；CAR 实算与不可成交登记归守门人检验单

### E-7 业界出处登记【照搬】 ✅

| 出处 | 用途 |
|---|---|
| Ball & Brown (1968), JAR 6(2):159-178 | PEAD 现象首证 |
| Bernard & Thomas (1989), JAR 27:1-48 | SUE 随机游走预期 + 标准化意外 + 漂移标准口径（本单同式） |
| Bernard & Thomas (1990), JAR 28:305-340 | 漂移稳健性 |
| 好投汇 haotouxt.com/article/3139 | A 股 PEAD 先例：持有期 5~60 日、事件窗口 1/4/7/10 月、次日开盘成交 |

A 股适配：披露分散 + 三级披露结构 → as-of 一律公告日；σ 分母用历史同季 Δeps（不含当期，防自我泄漏）。

### E-8 取证齐全 ✅

```
wc -c data/slde137/*
  23705 build_pead_factor.py
     55 md5sum_after.txt
     55 md5sum_before.txt
   7933 pead_factor_profile.json
   1766 r3_order_anomaly_pairs.csv      （27 对时序异常逐对登记）
    265 r3_source_anomaly_registry.csv  （4 行快报源异常逐行登记）
2077720 r4_sigma_skip_registry.csv      （23,773 行 σ/eps 跳过逐行登记）
    934 wal_note.txt                    （WAL 事件透明留痕）
2112433 总计（8 文件全非零）
```

## 三、反例门槛 R1~R4（全部通过）

| # | 反例 | 脚本防线 | 实测结果 |
|---|---|---|---|
| R1 | 用 report_period 冒充事件日/as-of | as_of 列逐行 == announce_date assert；announce_date NULL 即拒；report_period 格式相异防呆 | ✅ PASS：`asof_neq_announce=0`（140,165 行） |
| R2 | 对既有表 to_sql(replace) | 写模式白名单 assert（仅 append）；DDL/SQL 无 replace 词；写前断言新表不存在（重建须显式 SLDE137_REBUILD=1+结构指纹一致） | ✅ PASS：零 replace，既有表零触碰 |
| R3 | 跨期泄漏（未来期快报填当期） | join 键恒等（机械不可能跨期）+ 源键集合 ⊆ 链键集合 assert；快报 announce≤period_end 4 行源异常登记排除；预告→快报时序异常 27 对逐对登记 | ✅ PASS：泄漏不可能；异常全登记不静默 |
| R4 | σ=0/缺失静默填充 | σ<4 有效 Δeps 或 σ≤1e-12 → SUE 置空 + 逐行登记 CSV（登记数≠行数即 raise）；有效行复验无 σ 异常 | ✅ PASS：23,773 行登记置空；`sue_with_bad_sigma=0` |

## 四、覆盖范围声明（§五：写明没覆盖什么）

**覆盖了**：`stock_yjkb_report` 34,912 行快报（4 行源异常排除）+ `stock_yjyg_report` 105,253 行预告，合计 140,165 事件行；2010-04-07（快报）/2007-10-30（预告）~ 2026-11 公告窗口；沪深主板/创业板/科创板/北交所混合。

**没覆盖/未测的**：
1. **正式财报级（stage3）未落地**——库内无全量正式财报公告表（announcement_raw 仅 15 行试点），三级链实做两级
2. **consensus 预期未用**——120 行年度当前快照，0 行可对齐历史（缺口登记于 E-5）；SUE 为随机游走版，非分析师预期版
3. **北交所票披露节奏未分层**（sh.920xxx/bj. 在样本内未单独验证）
4. **退市票未标记**——源表无退市列，存活偏差处理归守门人检验
5. **SUE 重尾未处理**——|SUE| 极值（min −61/max +36）来自小 σ 分母，本单登记不过滤，winsorize/rank 归下游 gate 决定
6. **CAR/持有期未实算**（口径基线 only）；涨跌停/停牌不可成交登记未逐条执行（定义已给，归检验单）
7. **yjyg forecast_type NULL 8 行**原样保留 NULL 不造值

## 五、三必答

- **数据口径声明**：动过——新增 PEAD/SUE 因子构造（随机游走预期 + 历史同季 σ）。零填充零插值：SUE 不可算 23,773 行全登记置空；快报 4 行源异常登记排除；预告→快报 27 对时序异常登记不静默；yjyg 8 行 forecast_type NULL 保留。**未引入第三套复权口径**（E-6 只引用现行口径）。
- **指标来源声明**：未动——`src/indicators/` 与盘后/实时管线零改动，R4/R5 不受影响；产出为数据层新表 `stock_pead_factor`，非指标代码。
- **未成交/未执行记录**：不涉及——本单无回测/信号/交易，无未成交记录；CAR 未实算与不可成交登记未逐条执行属派单范围定义（口径基线 only），已在 §四.6 明示。

## 六、零越权自证（§七 边界）

```
immutable ro 复验（WAL checkpoint 后）:
table_count = 56（55 既有 + 1 新增，恰好 +1）
yjkb_rows = 34916（源表不变）；yjyg_rows = 105253（源表不变）
pead_rows = 140165；asof_neq_announce = 0；sue_with_bad_sigma = 0
md5sum_before: cf2d57abf77ea2432bf40f12b9946b9a
md5sum_after : 14398b1efa249c606959f4f40dabf384（checkpoint 后实取，变化=新增表所致）
```

- 未碰 registry admission、未升 active、未判 gate、未触样本外、未消耗 R3/R6、未碰 hm_map / DA-SYS-05 / 复权口径
- `data/slde137/` 不入 git；生产库永不入 git

## 七、WAL 未落盘事件透明声明（本单执行中的真实插曲）

首次落库后 `md5sum data/fusiontrader.db` **与 before 完全相同**，immutable 只读复验报 `no such table`。排查：库 `journal_mode=wal`（**既有状态，非本单设置**），写连接的提交落在了 WAL 文件（`-wal` 25.8MB，mtime 14:25）而非主文件——当时另有 2 个其他会话只读句柄（PID 1442/8732）在库上，连接关闭未触发自动 checkpoint；`immutable=1` 读取无视 WAL，故看不到新表。**处置**（`wal_note.txt` 留痕）：新开 rw 连接执行 `PRAGMA wal_checkpoint(PASSIVE)` → `(0, 5466, 5466)` 全量搬运成功，再 `TRUNCATE` → `(0,0,0)` 归零 wal；未删任何文件、未改 journal_mode、其他会话句柄无影响。**结果**：主库 md5 变为 `14398b1e…`，immutable 只读复验 `stock_pead_factor` 可见 140,165 行。**教训已记**：本库 WAL 模式下写后取证必须在 checkpoint 后取 md5_after、做 immutable 复验。

## 八、遗留/风险

1. stage3 正式财报未落地（三级链缺一）；consensus 历史快照管线缺失（SUE 为随机游走版）
2. SUE 重尾（小 σ 分母产生 |SUE|>10 极值）未过滤，下游 gate 时自定 rank/winsorize
3. 北交所披露节奏、退市票存活偏差未分层
4. 27 对预告晚于快报的时序异常已登记，下游链研究时按 order_anomaly 排除或另单核实
5. yjkb eps NULL 5,720 行（另 4 行源异常）拖低 stage2 SUE 覆盖率至 31.9%——非本单可修，属源数据完整性，如需提升须另单回补

---

**交付硬自检三行**（取证文件 stat 以 `wc -c` 实测，交付件自身 mtime 于台账回合附）：

1. 交付件路径：`虚拟团队/流转/交付-SL-DE-137-PEAD盈利事件链SUE构造与数据画像-数据工程.md`（本文件）；mtime 见台账回合三行实况
2. 取证：`data/slde137/` 8 文件，共 2,112,433 字节，逐文件非零（E-8 `wc -c` 原样输出见上）
3. 关键验收命令原样输出：E-1 `[E1/R4] SUE 可算 11139/34912; 跳过登记 23773/23773 行`；E-3 `[E3] chain_linked=20164, yjyg_only=84158, yjkb_only=14748, order_anomaly=27(登记)`；零越权 `table_count=56 / yjkb_rows=34916 / yjyg_rows=105253 / pead_rows=140165 / asof_neq_announce=0 / sue_with_bad_sigma=0`；md5 `cf2d57ab…46b9a → 14398b1e…bf384`（§二/§六 原样输出）
