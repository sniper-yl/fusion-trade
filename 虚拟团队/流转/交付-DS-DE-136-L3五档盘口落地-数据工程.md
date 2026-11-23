# 交付 · DS-DE-136 · L3 五档盘口落地（数据工程）

- 交付角色：数据工程
- 线别：系统线
- 单号：DS-DE-136（承接 DS-AR-059 追加项 A 落地）
- 交付时间：2026-11-22T23:0x+08:00
- 台账回合号：DE-164（DE 段独立递增；DS-DE-136 是任务单号，与回合号分离）
- 承接来源：DS-AR-059（AR-061）追加项 A 五档裁定 + 追加项 B 三源核实

---

## 一、任务

把 DS-AR-059 裁定的「L3 盘口定五档」从口径变成实装。现状：`quote.py::StockQuote` 仅 bid1/ask1 一档，与 AR-005 契约"五档"冲突。本单补齐四块：A 扩数据结构、B 三源采集映射、C 实时库存储、D 单测+dry-run 验证。

---

## 二、块 A：StockQuote 五档字段扩展（R7 只增不改）

**文件**：`src/data/realtime/quote.py`

新增 16 字段：`bid2~5_price/volume`、`ask2~5_price/volume`（默认 0.0/0），`to_dict()` 同步输出。

**R7 合规验证**：
- 新增字段 = **16**（精确计数，dataclasses.fields 校验通过）
- 旧字段 bid1_price/volume、ask1_price/volume **全保留**
- `QuoteSource` 三值（realtime/realtime_degraded/post_close）**不变**，source 标记口径未动
- 字段语义未改（新档位为纯新增，无覆写）

总字段：31（原 15 + 新 16）。

---

## 三、块 B：三源五档采集映射（主源优先级 腾讯>新浪>通达信，加 sanity 断言）

**文件**：`src/data/realtime/fivelevel.py`（新建）

### 主源优先级（AR-059 追加项B 裁定）
**腾讯 > 新浪 > 通达信本地**，东财仅兜底。

### 各源解析映射（均经三源真实响应实测坐实）

| 源 | 字段定位 | 量单位 | 实测坐实 |
|---|---|---|---|
| **腾讯** `qt.gtimg.cn/q=` | 88 字段 `~` 切分；买五档价 9/11/13/15/17+量 10/12/14/16/18；卖五档价 19/21/23/25/27+量 20/22/24/26/28 | 手 | 600000/000001/600519 三票逐档一致 |
| **新浪** `hq.sinajs.cn/list=` | 34 字段 GBK；买五档价 11/13/15/17/19+量 10/12/14/16/18；卖五档价 21/23/25/27/29+量 20/22/24/26/28 | 股 | 同上三票 |
| **通达信** tdx-connector `tdx_quotes(bspNum=5)` | `BspInfo[]` 每元素 `{BuyP,BuyV,SellP,SellV}`，按数组序=档位序 | 手 | 同上三票 |

**浦发 600000 三源一致性对拍**（已核验）：
- bid1：腾讯 10.86 = tdx 10.86 = 新浪 10.86（价一致）
- ask1：腾讯 10.87 = tdx 10.87 = 新浪 10.87
- bid1 量：腾讯 493手 = tdx 493手；新浪 49300股 = 493手 × 100（单位差已标注 `volume_unit`，不擅自换算，R1）
- 五档价量逐档对应，sanity 全过

### sanity 断言（防字段错位，块 B 核心防线）
`check_five_level_sanity(q)` 对每票断言：
- 买档价格递减：`bid1 >= bid2 >= ... >= bid5`
- 卖档价格递增：`ask1 <= ask2 <= ... <= ask5`
- `bid1 <= ask1`
- 仅 price>0 档参与比较（0=缺档跳过）
- **不满足则记违规、不写库**（N-5 显式告知，不静默）

腾讯字段"按固定位置取、上游加列会静默错位"的业界坑，由字段数下限断言（腾讯≥30、新浪≥32）+ sanity 档序断言双保险拦截。

### 降级链与东财兜底位（如实登记）
- 降级链：腾讯 → 新浪 → 通达信
- **东财兜底位保留但不实装**：push2.eastmoney.com 在本环境反爬不可达（DS-DE-006 实测 7 次全败，DS-DE-135 也确认封锁）。实际有效降级链为腾讯>新浪>tdx。符合 AR-059 追加项B"东财反爬不作主源"、R1 不造数、N-5 降级显式告知。
- 缺档处理：某源某档缺失→该档 price 填 0.0/volume 填 0，`vendor`+`volume_unit` 据实标记，**不臆测补全**（R1）；全部三源失败→`ok=False`（N-5 降级）。

---

## 四、块 C：实时库五档存储（零写生产核心表）

**文件**：`src/data/realtime/fivelevel_store.py`（新建）

### 选型：新建独立表 `realtime_five_level_snapshot`（在 `store_sys_realtime.db`）

**选型理由**（派单要求方案一/二择一并说明；本单选"独立表"，属两方案的第三条更优路径）：
1. **不改现有 `realtime_daily_snapshot`**（方案一 ALTER 加列会破坏 DS-DEV-011/DS-DE-108 在途单的写入管道，R7 风险规避）
2. 五档主键语义 `(code, ts)` 与日级快照 `(code, trade_date)` 不同，独立表语义更清晰（非纯塞 JSON，比方案二可查询性更好）
3. **R7 只增不改**：新建表是"只增"，不删不改任何现有表/列
4. **零写生产核心表**：`fusiontrader.db` 全程 mode=ro，`stock_daily` 等盘后口径表禁止被实时数据污染（AD-023/R1）

### 表结构（关键列）
`code, ts, name, price, bid1~5_price/volume, ask1~5_price/volume, vendor, source, volume_unit, sanity_pass, sanity_note, ingested_at`，主键 `(code, ts)`。

### 单源标记（R5/AD-023）
每行记 `vendor`（tencent/sina/tdx）+ `source`（realtime/realtime_degraded）。**单源禁单独持久化当作双源互验**（PM-088），复盘按 vendor 分组。

### 写入纪律
`upsert_five_level` 仅写 `sanity_pass=True` 的行；**sanity 违规行不静默入库**（R1/N-5）。

---

## 五、块 D：单测 + dry-run 验证

### 单测：`tests/test_l3_five_level.py`（8 用例，**全 PASS**）
| # | 用例 | 状态 |
|---|---|---|
| 1 | StockQuote 五档字段可构造（16新+4旧）| PASS |
| 2 | to_dict 五档完整输出（31字段）| PASS |
| 3 | 腾讯五档解析（真实 fixture）| PASS |
| 4 | 新浪五档解析（真实 fixture，量按股）| PASS |
| 5 | 通达信五档解析（BspInfo payload）| PASS |
| 6 | sanity 正确档序全通过 | PASS |
| 7 | sanity 违规档序错乱被检出（bid3>bid2、bid1>ask1）| PASS |
| 8 | 三源字段对齐：600000 三源 bid1 价量一致（含量单位换算）| PASS |

派单要求 ≥6 用例，实际 8 用例，全 PASS。

### dry-run：≥3 票三源留痕（`data/dsde136/`）
- 标的：浦发 600000、平安 000001、茅台 600519（三票）
- 三源原始响应 + 解析后 StockQuote + sanity 结果 + 三源一致性对拍 全落 `dryrun_evidence.json`
- 实时库新表写入 **9 行**（3票×3源），表总行数 9
- 限速合规：腾讯 241ms、新浪 98ms 单次批量各一请求，QPS << 上限

### 生产库 md5 前后一致（零写入机械验证）
```
before: 4c3164482ca10697ed6edaf883afd650
after:  4c3164482ca10697ed6edaf883afd650
unchanged: True
```
生产业务库 `fusiontrader.db` **零写入**，五档数据仅写实时库独立表。

---

## 六、三必答字段

- **数据口径声明**：本单扩数据采集层（数据结构+解析+存储），**未动任何数据清洗/填充逻辑**。缺档填 0（R1，不补全）。未改 `data_source_registry`、未改生产库任何表、未写 `fusiontrader.db`（md5 前后一致硬证据）。仅新建实时库独立表 `realtime_five_level_snapshot`。
- **指标来源声明**：**未动指标计算**（R4 单点：指标走 `indicators_bridge` 统一入口，本单只扩数据采集，未碰 `src/indicators/`）。不涉及盘后/实时指标同步。
- **未成交/未执行记录**：无信号、无回测、无成交（数据采集层单）。

---

## 七、硬边界合规

- 零写生产核心表（`stock_daily` 等）—— md5 前后一致 ✅
- R1 不造数：缺档填 0、sanity 违规不写库 ✅
- R4 不改指标计算：未碰 `src/indicators/` ✅
- R5 来源可追溯：每行 vendor+source，单源不冒充双源，**禁写"双源交叉验证通过"** ✅（三源对拍为同上游或独立源互证，不构成 R5 双源闭环）
- R7 只增不改：quote.py 新增不删旧、实时库新建表不改现有表、不改 AR-005/AR-034/AR-037/AR-059 原文 ✅
- N-5 降级显式告知：sanity 违规/缺档/全源失败均显式记录，不上用户页面 ✅
- 限速合规：单 IP 并发≤5、QPS≤10，实测单次批量各一请求 ✅
- 不判 gate（0/23）、不触 OOS、不升 admission、不起子代理、不改索引主表 ✅
- **本单 ≠ Level-2 十档/逐笔 ≠ L4 资金流（#354 在途）≠ L2 分时（#353 在途）≠ 实时通道完整运行**

---

## 八、交付物

1. `src/data/realtime/quote.py`：StockQuote 五档 16 字段 + to_dict（块 A）
2. `src/data/realtime/fivelevel.py`：三源五档采集映射 + sanity 断言（块 B）
3. `src/data/realtime/fivelevel_store.py`：实时库独立表存储（块 C）
4. `tests/test_l3_five_level.py`：8 用例全 PASS（块 D）
5. `scripts/dsde136_dryrun.py`：dry-run 执行体（块 D）
6. `data/dsde136/`：dry-run 留痕 + 三票 tdx 原始 payload + md5 验证
7. `虚拟团队/流转/交付-DS-DE-136-L3五档盘口落地-数据工程.md`（本文件）
8. 台账 DE-164 追加回合

---

## 九、验收对照（派单 §五）

| 验收项 | 状态 |
|---|---|
| 代码可运行：StockQuote 五档字段可导入/构造 | ✅ |
| 三源五档可解析：腾讯/新浪/通达信各解析出五档填 StockQuote | ✅（三票实测）|
| sanity 自检在位：档序递增/递减断言通过 | ✅ |
| 单测全 PASS：≥6 用例 | ✅（8 用例）|
| dry-run 留痕：≥3 票三源落 data/dsde136/ + 生产库 md5 零变化 | ✅ |
| 存储方案有选型理由 | ✅（独立表，理由见 §四）|
| 硬边界合规：零写生产核心表/不造数/不判 gate/限速合规 | ✅ |

---

## 十、遗留/风险（供 PM/后续裁定）

1. **东财兜底未实装**：因 push2 反爬不可达，实际降级链=腾讯>新浪>tdx。若未来东财封锁解除，可在 fivelevel.py 补 parse_eastmoney_five_level。不阻塞本单验收。
2. **盘中实测待交易时段**：本单 dry-run 在盘后（22:5x）执行，三源返回 11-20 收盘快照（腾讯 HQTime 153002、tdx HQTime 153002）。盘中实时刷新与 sanity 在线拦截需交易时段首跑复验。**本单不写"盘中实时五档已验证"**（与 DS-DEV-011 同型 caveat）。
3. **量单位不统一**：腾讯/tdx 按手、新浪按股。本单仅在 `volume_unit` 列标注、不擅自换算（R1）。如需统一为手，归后续单裁定换算口径。
4. **采集未接入 r5_realtime_snapshot.py 主作业**：本单交付独立采集模块+验证，未改动现有 `r5_realtime_snapshot.py`（它用 neodata、被 DS-DE-108 在途单依赖）。五档采集接入主作业属后续集成单。

---

**依据**：派单-DS-DE-136、裁定-DS-AR-059（追加项A/B）、裁定-DS-AR-005 §1.2（L3=五档）、裁定-DS-AR-037（腾讯字段）、PM-457 三源复跑、01-红线与约束.md R1/R4/R5/R7/R11、PM-088、B62-02。

**边界**：纯追加实装，零写生产核心表（md5 硬证据）、R7 只增不改、R1 不造数、不判 gate（0/23）、不触 OOS、不升 admission、不起子代理、不改索引主表、未写复核报告。**派单 ≠ 实装 ≠ 实时通道完整；交付后走 R11 独立复核。**
