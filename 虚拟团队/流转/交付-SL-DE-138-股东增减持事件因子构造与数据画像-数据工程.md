# 交付：SL-DE-138 · 股东增减持事件因子构造与数据画像

> 产出会话：数据工程　单号：SL-DE-138（索引 #5007，派单回合 SL-281）　交付时间：2026-12-02
> 执行范围以派单文件 §一/§五 为限；本单写库仅限新增表，既有表零改动（见 §六 零越权自证）。

## 【交付】

- **任务对应**：SL-DE-138 股东增减持事件因子构造与数据画像（策略线，守门人派单；PM-910 项一选项 A 改假设落地）
- **线别**：策略线
- **改了什么**：
  - 生产库 `data/fusiontrader.db` **新增一表** `stock_gdhq_factor`（71,006 行，13 列 + 3 索引）；**既有 56 表零改动、零删除、零字段变更、零 `replace`**
  - 取证目录 `data/slde138/` 9 文件（构造脚本、画像 JSON、原因分层统计、极端值登记 706 行、σ/强度跳过登记 10,289 行、源异常登记 260 行、E-7 证据链、md5 前后照），**不入 git**
  - git 改动文件清单（代码/脚本类）：无（构造脚本按派单 §六 落取证目录，不入 git；本单无 src/ 代码改动）
- **怎么验收**：§二 E-1~E-8 每项真实命令+实际输出；§三 反例 R1~R4；§六 零越权自证
- **自查结果**：E-1~E-8 全过，R1~R4 全过，零越权全过；一次索引错位代码 bug 修复后重跑（未落库状态，无重跑留痕需求——首跑在写库前中断，取证目录无半成品产物）

## 一、因子口径（一句话版）

- **direction** = sign(change_shares) ∈ {+1 增持, −1 减持, 0 零变动}
- **strength_ratio** = change_shares / shares_before（带符号相对变动率；分母 0/NULL → 置空+登记，R4）
- **strength_amount** = change_shares × avg_price（带符号金额；avg_price NULL → 置空+登记）
- **factor_value** = strength_ratio 原值（**未做截面标准化**，方向内含不锁死；下游 gate 自选 rank/winsorize——事件幅度绝对值本身有信号意义，与 136/137 的截面 rank 口径不同，此处按原料原值交付）
- **事件日 T = `filing_date`（披露日）；as_of = filing_date**，逐行 assert 相等；禁 `change_date`（变动日）冒充（R1/L23）
- **change_reason 逐行携带**（8 类分层，R3）；`source='post_close'`（C7）
- 方向假设（增持正面/减持负面）获文献支持（见 E-7），仍不预锁死，归 gate1 验证

## 二、正向验收 E-1~E-8（真实命令 + 实际输出）

### E-1 增减持事件构造 ✅

命令：
```
.venv/bin/python data/slde138/build_gdhq_factor.py
```
实际输出：
```
[E1/R4] ratio 可算 60718/71006; amount 可算 69991/71006; 跳过登记 10289/10289 行
(分布: {'shares_before_zero': 9274, 'shares_before_null+avg_price_null': 1014, 'avg_price_null': 1})
```
样本输出（immutable 只读复验）：
```
sample: sh.601005 重庆钢铁 2026-11-17→披露 2026-11-18 二级市场买卖 +1 ratio=0.2222 金额=2.3万
sample: sh.601615 明阳智能 2026-11-18→披露 2026-11-18 二级市场买卖 +1 ratio=0.3077 金额=29.7万
```
- 源表 71,266 行 − 260 行源异常（§三 R3 说明）= **71,006 行全落表**
- direction：增持 39,134 / 减持 31,739 / 零变动 133（排除后；源表口径 39,301/31,827/138 与派单 §一 一致）

### E-2 事件日与 as-of ✅

```
asof_neq_filing = 0            （71,006 行全量相等）
asof_eq_change_date(且变动日≠披露日) = 0
```
- as_of 列逐行 == filing_date；change_date 仅作事件属性保留；同日披露（filing==change）11,415 行合法

### E-3 变更原因分层 ✅

```
distinct change_reason = 8（≥2 分层 assert 过）；分层统计 CSV=e3_reason_layer_stats.csv
reason_dist: 二级市场买卖 45,907 / 股权激励实施 11,671 / 分红送转 8,434 / 其他 4,332 /
             股改对价支付 325 / 配售 239 / 新股申购 72 / 可转债转股 26
```
经济学含义差异（分层依据，禁混同）：
| 原因 | 信号性质 |
|---|---|
| 二级市场买卖 | 真金白银主动交易，信号最强（增持=信心/减持=出清），占 64.6% |
| 股权激励实施 | 激励获授/归属，多为被动增持，方向信号弱（非自愿），**勿与二级增持混同** |
| 分红送转 | 送转机械放大持股基数，ratio 为口径固有值，无方向信号 |
| 其他/股改对价/配售/新股申购/可转债转股 | 事件特定，逐类单看 |

### E-4 因子原始值落库（新表） ✅

表结构（实际 DDL）：
```sql
CREATE TABLE IF NOT EXISTS stock_gdhq_factor (
 code TEXT NOT NULL, name TEXT, person_name TEXT, position TEXT,
 change_date TEXT NOT NULL, filing_date TEXT NOT NULL,
 change_reason TEXT, direction INTEGER NOT NULL,
 strength_ratio REAL, strength_amount REAL, factor_value REAL,
 as_of TEXT NOT NULL, source TEXT NOT NULL DEFAULT 'post_close')
```
验收命令与输出：
```
immutable ro: SELECT COUNT(*) FROM stock_gdhq_factor  → 71006
immutable ro: SELECT direction, COUNT(*) FROM stock_gdhq_factor GROUP BY 1
              → [(-1, 31739), (0, 133), (1, 39134)]
immutable ro: SELECT COUNT(DISTINCT change_reason)    → 8
WAL checkpoint（脚本内置）: PASSIVE=(0, 3390, 3390) TRUNCATE=(0, 0, 0)，busy=0 主文件已落盘
```

### E-5 样本画像 ✅

覆盖：**2,013 只票 / 4,581 个变动日 / 4,680 个披露日**；变动日 2005-05-15~2026-11-18，披露日 2006-12-13~2026-11-18；同日披露 11,415 行。

强度分布（strength_ratio，n=60,718 可算）：min=−1.0 / p01=−1.0 / p05=−0.309 / p25=−0.048 / **中位=−0.0008** / p75=+0.30 / p95=+1.06 / p99=+5.73 / max=+60,000（小基数放大极值，已登记）。金额（strength_amount，n=69,991）：p25=−58.9 万 / 中位=0 / p75=+22.2 万 / p95=+291.8 万 / 极端 −619.8 亿~+550.7 亿（已登记）。

极端值登记（不过滤不剔除，`extreme_registry.csv` 706 行，按原因分类）：

| 桶 | 行数 | 说明 |
|---|---|---|
| ratio>5·机械被动（分红送转/配售等） | 1 | 送转/配售放大持股基数，口径固有 |
| ratio>5·主动类（二级/激励等） | 670 | 多为股权激励小基数放大（如激励对象原持 100 股获授 2,200 股 → ratio=22），登记供下游复核，非必然源错误 |
| 金额≥10 亿元 | 40 | 单笔大额变动（最大 +550.7 亿/-619.8 亿），登记供下游关注 |

覆盖率声明：`ratio_null_rows=10,288`（shares_before 零 9,274 + NULL 1,014）+ 仅 amount NULL 1 行 = 登记簿 10,289 行，账目对齐。

### E-6 事件窗口与持有期定义（口径基线，不实算） ✅

- **事件日 T** = filing_date（披露日）；变动日仅作属性
- **持有期**：T+1~T+20 三档 **CAR_5 / CAR_10 / CAR_20**；**事件窗口**：分析窗 [T−5, T+20]（披露前 5 日泄露/抢跑对照 + 披露后 20 日漂移主窗）
- **CAR 公式**：`CAR_k = Π(1+ret_i) − 1`；价格基 `stock_daily.close × adj_factor`（库内现行口径，禁第三套）；`filled=1` 行不作采样点，停牌标 unavailable
- **交易约束**：涨停（stock_limit_up）不可买入、跌停不可卖出、停牌不可成交；受限事件逐条登记，不假设成交（R10 同源）
- 本单不实算（不消耗 R3/R6）；临近 2026-11-18 的事件 T+20 窗口未走完

### E-7 业界出处补查 ✅（**出处已落定，替代派单时的「未查证·待核」**）

3 轮联网检索，证据链全文 `data/slde138/e7_industry_sources.md`：
1. **学术锚点【命中】**：Lakonishok & Lee (2001, RFS 14(1):79-112)——内部人**买入比卖出更有信息量**、预测力集中于小市值；Cohen, Malloy & Pomorski (2012, JF 67(3):1009-1043)——惯例型/机会型交易分类（本单 reason 分层学理同源）
2. **A 股实证【命中】**：深交所研究《高管减持如何影响投资者预期》（减持=负面信号，超额融券增加）；张晓宇等 (2017)《金融研究》减持事件研究法
3. **指名研报【命中】**：开源证券《开源量化评论(118)》（股权激励/回购事件选股，年化 21~28%）；中金《基于事件信号的绝对收益策略》（增持公告组合年化超额 ~14%）；东方证券《事件驱动量化周报》
4. **风险登记**：检索发现"忽悠式增持"案例（金力泰/华达科技）——增持公告 ≠ 兑现；本单为**已实施变动**记录（stock_gdhq_change），信号质量高于计划公告，reason 分层留证

### E-8 取证齐全 ✅

```
wc -c data/slde138/*
  22074 build_gdhq_factor.py
    685 e3_reason_layer_stats.csv
   3843 e7_industry_sources.md
 185682 extreme_registry.csv           （706 行极端值逐条登记）
   8481 gdhq_factor_profile.json
     55 md5sum_after.txt
     55 md5sum_before.txt
1173386 r4_strength_skip_registry.csv  （10,289 行跳过逐行登记）
  30310 r_source_anomaly_registry.csv  （260 行源异常逐行登记）
1424571 总计（9 文件全非零）
```

## 三、反例门槛 R1~R4（全部通过）

| # | 反例 | 脚本防线 | 实测结果 |
|---|---|---|---|
| R1 | 用 change_date 冒充披露日 as-of | as_of 逐行 == filing_date assert；防呆 assert as_of≠change_date 序列 | ✅ PASS：`asof_neq_filing=0`（71,006 行） |
| R2 | 对既有表 to_sql(replace) | 写模式白名单 assert；DDL/SQL 无 replace 词；写前断言新表不存在（重建须显式 SLDE138_REBUILD=1+结构指纹） | ✅ PASS：零 replace，既有表零触碰 |
| R3 | 原因未分层混同构造 | 逐行携带 change_reason 落表 + distinct≥2 assert + 按原因分层统计；混同即 raise | ✅ PASS：8 类全分层，`reasons=8` |
| R4 | shares_before=0/NULL 静默填充 ratio | 分母 0/NULL → strength_ratio 置空 + 逐行登记（登记数≠行数即 raise） | ✅ PASS：10,288 行登记置空（9,274 零 + 1,014 NULL），`sue` 式静默填充=0 |

## 四、覆盖范围声明（§五：写明没覆盖什么）

**覆盖了**：`stock_gdhq_change` 71,006/71,266 行（260 行源异常登记排除），2,013 票 × 2005-05-15~2026-11-18 变动窗口，董监高逐人逐笔粒度（person_name/position 保留作身份信号原料）。

**没覆盖/未测的**：
1. **260 行 filing_date<change_date 源异常未修**——无法判定哪头错，登记排除不代修（R1）
2. **股东户数口径（DA-STR-13）不存在**——本单即 PM-910 项一选项 A 改假设的落地，户数因子无数据
3. **北交所票披露节奏未分层**（样本内未单独验证）
4. **退市票未标记**——源表无退市列，存活偏差归守门人检验
5. **CAR/持有期未实算**（口径基线 only）；涨跌停/停牌不可成交登记未逐条执行（定义已给，归检验单）
6. **ratio 小基数放大极值（max=60,000）未清洗**——已登记，winsorize/rank 归下游 gate 决定
7. **多人同日同票事件未聚合**——保持逐人逐笔粒度（聚合口径如需归守门人另单定）

## 五、三必答

- **数据口径声明**：动过——新增增减持事件因子构造（方向+强度+原因分层）。零填充零插值：ratio 不可算 10,288 行登记置空、amount 不可算 1,015 行登记置空；源异常 260 行登记排除；零变动 133 行如实 direction=0 不造向。**未引入第三套复权口径**（E-6 只引用现行口径）。
- **指标来源声明**：未动——`src/indicators/` 与盘后/实时管线零改动，R4/R5 不受影响；产出为数据层新表 `stock_gdhq_factor`，非指标代码。
- **未成交/未执行记录**：不涉及——本单无回测/信号/交易，无未成交记录；CAR 未实算与不可成交登记未逐条执行属派单范围定义（口径基线 only），§四.5 明示。

## 六、零越权自证（§七 边界）

```
immutable ro 复验（脚本内置 WAL checkpoint 后）:
table_count = 57（56 既有 + 1 新增，恰好 +1）
gdhq_change_rows = 71266（源表不变）
gdhq_factor_rows = 71006；asof_neq_filing = 0；distinct_reasons = 8
md5sum_before: 14398b1efa249c606959f4f40dabf384
md5sum_after : a8f0f9708f17acd7dd2c11427294fcea（checkpoint 后实取，变化=新增表所致）
```

- 未碰 registry admission、未升 active、未判 gate、未触样本外、未消耗 R3/R6、未碰 hm_map / DA-SYS-05 / 复权口径
- `data/slde138/` 不入 git；生产库永不入 git
- **WAL 教训已闭环**（SL-DE-137）：本单 checkpoint 写进构造脚本，commit 后立即 `PRAGMA wal_checkpoint(PASSIVE)=(0,3390,3390)`+`TRUNCATE=(0,0,0)`，md5_after 与 immutable 复验均在主文件落盘后完成

## 七、执行插曲（代码 bug，未涉数据）

首跑在**写库前**因 pandas 索引错位（过滤子集保留原标签被误作位置索引）中断于登记环节，无任何落库产物；修复为按行取值后重跑一次成功。无 R7 追加需求（首跑未落库、未落任何交付物）。

## 八、遗留/风险

1. 260 行源异常（披露早于变动）未修——需数据供给侧核查 change_date/filing_date 哪头错，另单
2. ratio 小基数放大极值（max 60,000）与 40 行 10 亿+ 金额已登记未清洗——下游 gate 自定处理
3. 北交所/退市票未分层；多人同日未聚合（粒度决策归守门人）
4. 增持公告可靠性风险（"忽悠式增持"）——本单为已实施记录，下游如引入"增持计划公告"数据须另核兑现率
5. 临近 2026-11-18 事件 T+20 窗口未走完

---

**交付硬自检三行**（取证文件 stat 以 `wc -c` 实测，交付件自身 mtime 于台账回合附）：

1. 交付件路径：`虚拟团队/流转/交付-SL-DE-138-股东增减持事件因子构造与数据画像-数据工程.md`（本文件）；mtime 见台账回合三行实况
2. 取证：`data/slde138/` 9 文件，共 1,424,571 字节，逐文件非零（E-8 `wc -c` 原样输出见上）
3. 关键验收命令原样输出：E-1 `[E1/R4] ratio 可算 60718/71006; amount 可算 69991/71006; 跳过登记 10289/10289 行`；E-5 极端 `[E5] 极端值登记 706 行: {'ratio_gt5_mechanical_passive': 1, 'ratio_gt5_active_anomaly': 670, 'amount_ge_10yi': 40}`；零越权 `table_count=57 / gdhq_change_rows=71266 / gdhq_factor_rows=71006 / asof_neq_filing=0 / reasons=8`；WAL `PASSIVE=(0,3390,3390) TRUNCATE=(0,0,0)`；md5 `14398b1e…bf384 → a8f0f970…4fcea`
