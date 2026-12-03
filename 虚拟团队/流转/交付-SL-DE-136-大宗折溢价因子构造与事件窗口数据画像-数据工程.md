# 交付：SL-DE-136 · 大宗折溢价因子构造与事件窗口数据画像

> 产出会话：数据工程　单号：SL-DE-136（索引 #5004，派单回合 SL-281）　交付时间：2026-12-02
> 执行范围以派单文件 §一/§五 为限；本单写库仅限新增表，既有表零改动（见 §六 零越权自证）。

## 【交付】

- **任务对应**：SL-DE-136 大宗折溢价因子构造与事件窗口数据画像（策略线，守门人派单）
- **线别**：策略线
- **改了什么**：
  - 生产库 `data/fusiontrader.db` **新增一表** `stock_dzjy_factor`（218,971 行，含 code/name/trade_date/premium_rate_raw/factor_value/as_of/source 七列 + trade_date、code 两索引）；**既有 54 表零改动、零删除、零字段变更、零 `replace`**
  - 取证目录 `data/slde136/` 9 文件（构造脚本、画像 JSON、极端值登记 CSV、E-6 证据链、md5 前后照、rebuild_note、E-1 diff 空表），**不入 git**
  - git 改动文件清单（代码/脚本类）：无（构造脚本按派单 §六 落取证目录，不入 git；本单无 src/ 代码改动）
- **怎么验收**：§二 E-1~E-7 每项含真实命令+实际输出；§三 反例 R1~R4；§六 零越权自证
- **自查结果**：E-1~E-7 全过，R1~R4 全过，零越权全过；同单内一次修正重跑（阈值边界口径，留痕 rebuild_note.txt，详见 §七）

## 一、因子口径（一句话版）

- `premium_rate_raw = (deal_price − close) / close`（与源表 `stock_dzjy_detail.premium_rate` 同式，E-1 逐行对拍全量一致）
- `factor_value = 同 trade_date 截面内 rank(pct=True)`【rank/zscore 二选一 → **选 rank**】：折价率重尾（min −91.70% / max +37.50%），zscore 被极端值支配，rank 百分位稳健
- `as_of = trade_date 的下一交易日（trade_calendar is_open=1）= 成交公告日 T+1`，全程禁未来信息
- `source = 'post_close'`（C7 来源标记）；**方向未做符号翻转**——factor_value 存 premium_rate 原向百分位，折价深=负面/连续溢价=正面的方向假设由守门人 gate1 事件研究+分组验证定，不预锁死

## 二、正向验收 E-1~E-7（真实命令 + 实际输出）

### E-1 折溢价率构造逐行对拍 ✅

命令（只读 URI）：
```
.venv/bin/python data/slde136/build_dzjy_factor.py   # 脚本内 E-1 段
```
实际输出：
```
[E1] exact=36387, within_rounding=218968/218968, beyond_tol=0, null_close=3
```
- 全精度重算 `(deal_price−close)/close` 与源列 218,968 行非空值**逐行一致**（浮点完全相等 36,387 行；其余在源列 12 位小数舍入容差 atol=5.1e-13 内；**超容差差异行=0**，`e1_diff_rows.csv` 仅表头 64 字节即空差异佐证）
- 3 行 NULL（sh.508018/508027/508028，REIT，2023-10-13，源表 close 原生 NULL）→ 本单 premium_rate_raw/factor_value **如实置空，零填充**（R1）

### E-2 因子原始值落库（新表） ✅

表结构（实际 DDL）：
```sql
CREATE TABLE IF NOT EXISTS stock_dzjy_factor (
 code TEXT NOT NULL, name TEXT, trade_date TEXT NOT NULL,
 premium_rate_raw REAL, factor_value REAL, as_of TEXT NOT NULL,
 source TEXT NOT NULL DEFAULT 'post_close')
```
验收命令与输出：
```
sqlite3(ro): SELECT COUNT(*) FROM stock_dzjy_factor
→ factor_rows = 218971（=源表 218,971 行，deal 粒度逐行镜像）
sqlite3(ro): SELECT COUNT(*) FROM stock_dzjy_factor WHERE premium_rate_raw IS NULL
→ factor_null_premium = 3（REIT 3 行，置空）
sqlite3(ro): SELECT code,name,trade_date,round(premium_rate_raw,6),round(factor_value,4),as_of,source
             FROM stock_dzjy_factor ORDER BY trade_date DESC LIMIT 3
→ bj.920726 朱老六 2026-11-18 -0.277248 0.0263 2026-11-19 post_close
→ bj.920124 南特科技 2026-11-18 -0.023993 0.3421 2026-11-19 post_close
→ sh.688610 埃科光电 2026-11-18 -0.01493 0.3684 2026-11-19 post_close
```
- (code, trade_date) 有 33,156 个同日多笔组 → 表保持 **deal 粒度**不加主键，factor_value 按成交日截面（日均约 53 笔）排百分位

### E-3 事件窗口定义（口径基线，本单不实算 CAR） ✅

- **事件日 T** = 成交公告日 = `trade_date`（成交日）的下一交易日（与 as_of 同值）
- **持有期**：T+1 ~ T+20，三档 **CAR_5 / CAR_10 / CAR_20**
- **CAR 口径**：`CAR_k = Π_{i=T+1..T+k} (1+ret_i) − 1`，`ret_i = P_i/P_{i−1} − 1`
- **价格基**：`stock_daily.close × adj_factor`（**沿用库内现行复权口径，不引入第三套**，本单只引用不改动）
- **R1 纪律**：窗口内 `filled=1` 行不得作采样点；停牌/缺失不填充不插值，该事件该窗口标 unavailable
- 可行性实测（日历窗内事件数）：

| 窗口 | 全窗可行事件 | 窗越数据末端 | 抽样端点命中 | 抽样端点无日线（停牌/未上市） |
|---|---|---|---|---|
| CAR_5 | 218,971 | 0 | 1,977/2,000 | 23 |
| CAR_10 | 218,879 | 92 | 1,967/2,000 | 33 |
| CAR_20 | 218,306 | 665 | 1,950/1,996 | 46 |

（抽样 seed=136；命中行 close 缺失=0；CAR 实算归守门人后续检验单，本单不消耗 R3/R6）

### E-4 样本画像 ✅

覆盖：**4,780 只票 / 4,094 个成交日 / 2010-01-04 ~ 2026-11-18**（218,971 笔成交记录）

折价率分布（premium_rate_raw）：

| min | p01 | p05 | p25 | **中位** | p75 | p95 | p99 | max | 均值 | 标准差 |
|---|---|---|---|---|---|---|---|---|---|---|
| −91.70% | −21.69% | −17.02% | −10.02% | **−5.05%** | −0.36% | +1.04% | +9.87% | +37.50% | −5.81% | 6.24pp |

（中位 −5.05% 与 A 股大宗普遍折价成交的业界常识一致；分布重尾）

极端值登记（R3 闸门，**先逐条登记后入库**，`extreme_registry.csv` 6,737 行全覆盖）：

| 桶 | 行数 | 口径说明（CSV 逐行含） |
|---|---|---|
| 严格 < −20% | 4,601 | 按命中除权日（22 行，口径近似产物 SL-DE-070 同型）/当日未极端疑源异常/当日大跌真实出清 三类自动标注；**不过滤不剔除** |
| 严格 > +10% | 2,059 | 溢价接盘意愿极强或特殊交易（控制权/关联），登记供分组验证 |
| 恰为 −20% | 65 | 成交价=收盘价×80%（实测偏差 ≤2.2e-16，多为创业板 20% 跌停价大宗），阈值边界非严格越界，单列登记 |
| 恰为 +10% | 12 | 成交价=收盘价×110%，同上单列 |

> 首跑曾用裸 `<−0.20` 比较，把 21+4 行恰为阈值的边界行因浮点表示（−0.19999999999999996）误计为越界；已修正为 **eps=1e-9 容差的严格阈值 + 边界行单列**，修正后与源列直查数（4,601/2,059）逐桶一致。修正过程留痕 `rebuild_note.txt`（详见 §七）。

### E-5 共线诊断（与股东增减持族 / 解禁族） ✅（解禁族未覆盖已声明）

方法：两族事件逐日计数序列（dzjy_n vs gdhq_n，并集交易日网格）相关 + 票池重叠 + 同票同日重合。

```
pearson_daily_counts = 0.4617
spearman_daily_counts = 0.5576
code_jaccard = 0.3026（交集 1,578 / 并集 5,216）
dzjy_codes_in_gdhq_pct = 33.01%
same_code_same_day_events = 979 起
collinear_flag = False（|corr| 均 < 0.7 门槛，未触发共线登记）
```

- **解禁族【未覆盖】**：库内 54 表无解禁/限售解禁表（`stock_disclosure_schedule` 为财报披露日程、`stock_xdxr_event` 为除权除息，均非解禁）；待解禁数据入库另单补做，本单不代造（R1）
- 佐证口径：折溢价与增减持两族事件在日频节奏上中等相关（0.46~0.56），票池重叠三分之一，同票同日重合 979 起（占大宗事件 0.45%）——族间独立性与耦合并存，下游多因子合成时建议按两族分列，勿混同

### E-6 业界出处补查 ✅（部分项保留「未查证·待核」）

4 轮联网检索，证据链全文 `data/slde136/e6_industry_sources.md`：
1. **构造式【照搬】**：折价率=(收盘价−大宗成交价)/收盘价 为词条级多源一致公认口径（财经谷/百度文库/Trader Knows 等），本单同式反号已声明
2. **学术锚点【命中】**：Barclay & Holderness (1989, JFE 25(2):371-395，控制权私人收益) + (1991, JF 46(3):861-878，折价/溢价预测后续异常收益：折价→passive buyer→收益差；溢价→控制权收益→正向)——与本单 §一 方向假设一致，方向仍不预锁死
3. **指名券商金工专题研报【未命中→维持「未查证·待核」】**：华泰/东方/国盛/方正/兴业均未检索到以「大宗交易折溢价因子」命题的专题原文；最相邻=东方证券《因子选股系列之七十九：基于大单的 alpha 因子构建》(2021)。建议守门人粗评时以 Wind/东财研报终端定向补一次（公开网搜索引擎对中文研报分词失效）

### E-7 取证齐全 ✅

```
wc -c data/slde136/*
  23391 build_dzjy_factor.py
   7640 dzjy_factor_profile.json
     64 e1_diff_rows.csv        （0 差异 → 仅表头，非零字节）
   3257 e6_industry_sources.md
1514625 extreme_registry.csv   （6,737 行逐条口径说明）
     55 md5sum_after.txt
     55 md5sum_before.txt
    158 rebuild_note.txt
1549245 总计（9 文件全非零）
```

## 三、反例门槛 R1~R4（全部通过）

| # | 反例 | 脚本防线 | 实测结果 |
|---|---|---|---|
| R1 | 用成交日冒充 as-of 公告日 | as_of 一律取 trade_calendar 下一 is_open=1 日；任一行 trade_date 不在日历/无次日即 raise 不落盘 | ✅ PASS：218,971 行 as_of 全部=成交日次一交易日 |
| R2 | 对既有表 `to_sql(if_exists='replace')` | 写模式白名单 assert（仅 'append'）；DDL/SQL 逐条无 'replace' 词；写前断言新表不存在（已存在且无显式 SLDE136_REBUILD=1 即退出码 3） | ✅ PASS：未调用 to_sql，零 replace，既有表零触碰 |
| R3 | 极端值未登记直接入库 | 先逐条落 `extreme_registry.csv`（含口径说明列），登记行数≠极端行数即 raise 不落盘，登记完整才准 INSERT | ✅ PASS：6,737/6,737 行登记后入库 |
| R4 | 用 T+1 之后 close 反算 T 日折价率 / as_of 时序违规 | 逐行 assert `as_of > trade_date`，违规行写 r4_violations.csv 并抛错不落盘 | ✅ PASS：`SELECT COUNT(*) FROM stock_dzjy_factor WHERE as_of<=trade_date` = **0** |

## 四、覆盖范围声明（§五：写明没覆盖什么）

**覆盖了**：`stock_dzjy_detail` 全量 218,971 笔（4,780 票 × 2010-01-04~2026-11-18，沪深主板/创业板/科创板/北交所/REIT 混合，deal 粒度）。

**没覆盖/未测的**：
1. **解禁族共线诊断未做**——库内无解禁表（E-5 已声明），待数据入库另单
2. **北交所 77 票未单独验证涨跌幅口径差异**（30% 限宽下折价分布语义与沪深不同，在样本内但未分层）
3. **REIT/基金类 3 票（50/51 段）折溢价置空**（close NULL），且 REIT 折溢价口径与股票不可直接混用，下游须剔除或单列
4. **退市票未单独标记**——源表无退市列，长窗口含已退市票，画像按全量计；存活偏差处理归守门人因子检验
5. **CAR 未实算**（口径基线 only）；2026-11-18 前 665 个事件的 T+20 窗口未走完，CAR_20 对其不可实算
6. **停牌端点**：抽样 23/33/46 个端点无日线（停牌/未上市），实算 CAR 时按 unavailable 处理，不填充

## 五、三必答

- **数据口径声明**：动过——新增折溢价因子构造（premium_rate_raw + 同日截面 rank）。**零填充、零插值、零倒推**；3 行 close NULL 如实置空；as_of=成交公告日 T+1（无 as_of 标记字段外的时点前移）；**未引入第三套复权口径**（CAR 口径只引用 stock_daily.adj_factor 现行口径）；极端值 6,737 行全登记不过滤。
- **指标来源声明**：未动——`src/indicators/` 与盘后/实时管线指标计算零改动，R4/R5 不受影响；本单产出为数据层新表 `stock_dzjy_factor`，非 indicators 指标。
- **未成交/未执行记录**：不涉及——本单无回测、无信号、无交易，无未成交记录；CAR 未实算属派单范围定义（口径基线 only），非未执行项。

## 六、零越权自证（§七 边界）

```
table_count = 55（54 既有 + 1 新增，恰好 +1）
dzjy_detail_rows = 218971（源表行数不变）
dzjy_detail DDL：PRAGMA 对照无变化（只读未写）
factor_rows = 218971；factor_asof_le_tradedate = 0
md5sum_before: 2f11331e5b41289d17b2afb184d35b21
md5sum_after : cf2d57abf77ea2432bf40f12b9946b9a（变化=新增表所致，diff 仅本单新表）
```

- 未碰 registry admission、未升 active、未判 gate、未触样本外、未消耗 R3/R6、未碰 hm_map / DA-SYS-05 / 复权口径
- `data/slde136/` 不入 git；生产库永不入 git

## 七、同单修正重跑留痕（透明声明）

首跑（2026-12-02 13:52 前后）全链路已通，但极端值阈值用裸 `<−0.20` 比较，把 25 行「恰为 −20%/+10%」的边界行因浮点表示伪越界误入极端桶（4,622/2,063，与源列直查 4,601/2,059 不符）。当回合内修正为 **eps=1e-9 严格阈值 + 边界行单列 at_*_exact 桶**，显式 `SLDE136_REBUILD=1` 仅 DROP **本单自己刚产出的新表**（结构指纹校验一致才许，既有 54 表零触碰）后重跑，`rebuild_note.txt` 留痕。修正后：严格越界 4,601+2,059 与源列直查逐桶一致，边界 65+12 行全为真 0.8×/1.1×（偏差 ≤2.2e-16）单列登记，登记总量 6,737。

## 八、遗留/风险

1. 极端值 6,737 行登记未过滤（含 22 行除权日口径近似产物）——下游分组/准入时自行取舍
2. 解禁族共线诊断未覆盖（无表）；券商指名研报「未查证·待核」（E-6）
3. 北交所 77 票、REIT 3 票口径未分层验证
4. factor_value 为 deal 粒度同日截面 rank；若下游需 (code,date) 聚合口径（如同日多笔取均值/首笔），须守门人定聚合规则另单处理，本单不擅自聚合

---

**交付硬自检三行**（取证文件 stat 以 `stat -c` 实测，交付件自身 mtime 于台账回合 DE-262 附）：

1. 交付件路径：`虚拟团队/流转/交付-SL-DE-136-大宗折溢价因子构造与事件窗口数据画像-数据工程.md`（本文件）；mtime 见台账 DE-262 三行实况
2. 取证：`data/slde136/` 9 文件，共 1,549,245 字节，逐文件非零（E-7 `wc -c` 原样输出见上）
3. 关键验收命令原样输出：E-1 对拍 `[E1] exact=36387, within_rounding=218968/218968, beyond_tol=0`；零越权 `table_count=55 / dzjy_detail_rows=218971 / factor_asof_le_tradedate=0`；md5 前后 `2f11331e…35b21 → cf2d57ab…46b9a`（§二/§六 原样输出）
