# 交付 · DS-DE-056 · 指数基准序列接入与增量（数据工程）

> **派单**：`虚拟团队/流转/派单-DS-DE-056-指数基准序列接入与增量-数据工程.md`（PM 2026-11-14 00:0x 派发）
> **口径唯一依据**：`流转/口径定稿-DS-AR-031-指数ETF基准序列口径与准入判定-架构.md`（§七 五步执行指引）
> **执行角色**：数据工程（**数据工程独立执行**）
> **交付时间**：2026-11-15 08:34
> **台账回合**：DE-056
> **状态**：✅ 已交付·待 PM 独立重跑核验 + 附随独立复核

---

## 〇、交付结论速览

| 项目 | 结果 |
|---|---|
| **建表** | ✅ `index_benchmark`（15 字段，照 DS-AR-031 §3.3）+ `sync_state` |
| **首量拉数** | ✅ 3 只指数共 **11,124 行**（sh000300/500: 4,094 行/2010-01-04 起；sh000852: 2,936 行/2014-10-17 起） |
| **来源标记** | ✅ `vendor=akshare`/`source=post_close`/`level_tag=validation` 逐行可查 |
| **as-of 固化** | ✅ `as_of` 锚定 T 日 15:00 收盘（非抓取时刻） |
| **不复权** | ✅ OHLCV 为东财原始点位（事实型，无加工） |
| **DS-DE-008 六步** | ✅ 前后指纹落盘（`data/de056/fingerprint_pre.json` + `fingerprint_post.json`） |
| **增量可复跑** | ✅ 脚本 `scripts/de056_index_benchmark_ingest.py`（INSERT OR REPLACE 幂等） |
| **24h 回写** | ⏳ SL-009 替换文本 + registry 增行 + 台账回合已备齐（本交付件 §七） |
| **零越权** | ✅ 未改 `src/`、未改其他表、未判 gate、未触样本外、未代签、未代守门人回写 SL-009 |

---

## 一、任务定位

**执行单（写库执行）**，按 DS-AR-031 §七 五步执行指数基准序列接入。

- **口径锁死**：DS-AR-031 是接入唯一口径依据，**未自改口径、未自行扩展范围**
- **单源合规**：事实型免 A 类双源互验（PM-015），**单源≠免校验**——来源标记 + as-of + 可逐票逐期核验缺一不可
- **禁写「双源交叉验证通过」**：按 PM-088，单源须标「单源/独有」

---

## 二、S1 · 建表

### 2.1 数据库选择

**新建 `data/store_sys_benchmark.db`**（独立库）。

**选择理由**：
1. **符合命名规范**：`store_sys_*` 前缀表示系统线专用库（与 `store_sys_margin.db`、`store_sys_realtime.db` 一致）
2. **与实时库分离**：指数基准序列是 T+1 盘后数据，非实时，独立库避免与实时库混淆
3. **轻量独立**：当前仅 11,124 行/2.0 MB，独立库便于管理（不混入 3.5 GB 生产库）

### 2.2 表结构（字段照 DS-AR-031 §3.3）

**表 `index_benchmark`**（主键 `(index_code, trade_date)`）：

| 列名 | 类型 | 约束 | 口径 |
|---|---|---|---|
| `index_code` | TEXT | NOT NULL, PK① | `sh000300`/`sh000905`/`sh000852` |
| `index_name` | TEXT | NOT NULL | 中文名（沪深300/中证500/中证1000） |
| `trade_date` | TEXT | NOT NULL, PK② | 交易日（T 日收盘） |
| `open` | REAL | | 东财开盘点位 |
| `high` | REAL | | 东财最高点位 |
| `low` | REAL | | 东财最低点位 |
| `close` | REAL | | 东财收盘点位 |
| `volume` | INTEGER | | 东财成交量 |
| `vendor` | TEXT | NOT NULL | `akshare`（数据字典 L16） |
| `source` | TEXT | NOT NULL | `post_close`（数据字典 L15） |
| `level_tag` | TEXT | NOT NULL | `validation`（数据字典 L108） |
| `cover_start` | TEXT | | 实测（沪深300/500=2010-01-01，中证1000=2014-10-17） |
| `cover_end` | TEXT | | 实测（2026-11-13） |
| `as_of` | TEXT | NOT NULL | T 日收盘（`YYYY-MM-DD 15:00:00`） |
| `ingest_at` | TEXT | NOT NULL | 抓取时点 |

**表 `sync_state`**（记增量状态）：

| 列名 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `index_code` | TEXT | PRIMARY KEY | 指数代码 |
| `last_synced_date` | TEXT | NOT NULL | 最后同步交易日 |
| `last_synced_at` | TEXT | NOT NULL | 最后同步时间 |
| `rows_total` | INTEGER | NOT NULL | 累计行数 |

**幂等机制**：`INSERT OR REPLACE`（主键冲突时替换，重复跑不重复行）。

---

## 三、S2 · 拉数（首次全量）

### 3.1 数据源

`akshare.stock_zh_index_daily(symbol)`（东财链路，DS-AR-031 §2.1 实测可达）。

### 3.2 拉数结果

| 指数代码 | 指数名称 | 历史跨度 | 拉取行数 | cover_start | cover_end |
|---|---|---|---|---|---|
| **sh000300** | 沪深300 | 2010-01-04 ~ 2026-11-13 | **4,094** | 2010-01-01 | 2026-11-13 |
| **sh000905** | 中证500 | 2010-01-04 ~ 2026-11-13 | **4,094** | 2010-01-01 | 2026-11-13 |
| **sh000852** | 中证1000 | 2014-10-17 ~ 2026-11-13 | **2,936** | **2014-10-17**（发布日，不截断） | 2026-11-13 |
| **合计** | | | **11,124** | | |

**说明**：
- 沪深300/500 原始跨度自 2002/2005 起，**截 2010-01-01 起**入库（DS-AR-031 §2.2 裁定，对齐 `stock_daily` 2010 基线）
- 中证1000 发布日 2014-10-17，**无法前延到 2010**，如实标注 `cover_start=2014-10-17`，**未补造、未前扩**（R1）
- 2010-01-01~01-03 为周末/假期无交易，实际首个交易日 2010-01-04

### 3.3 数据样本

**沪深300 前 3 行**：
```
index_code  trade_date   open       high       low        close      volume
sh000300    2010-01-04   3243.612   3243.612   3198.635   3243.612   0
sh000300    2010-01-05   3231.032   3281.077   3222.636   3281.077   0
sh000300    2010-01-06   3271.436   3276.466   3222.527   3222.527   0
```

**中证1000 前 3 行**（发布日起）：
```
index_code  trade_date   open       high       low        close      volume
sh000852    2014-10-17   6118.979   6140.119   5943.592   6058.668   9712586400
sh000852    2014-10-20   6068.776   6154.685   6068.517   6154.520   7902498400
sh000852    2014-10-21   6153.020   6176.069   6097.366   6103.008   7954840800
```

---

## 四、S3 · 增量（T+1）

### 4.1 增量脚本

**脚本路径**：`scripts/de056_index_benchmark_ingest.py`

**执行方式**：
```bash
/c/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe scripts/de056_index_benchmark_ingest.py
```

**调度方式**：每交易日收盘后（建议 16:00）手动执行或挂系统计划任务（数据工程未自行新建调度，待 PM/架构决定是否纳入既有调度）。

### 4.2 幂等机制

`INSERT OR REPLACE`：主键 `(index_code, trade_date)` 冲突时替换，**重复跑不重复行**。

### 4.3 sync_state 更新

每次执行增量后，`sync_state` 表更新 `last_synced_date`：

```sql
INSERT OR REPLACE INTO sync_state
(index_code, last_synced_date, last_synced_at, rows_total)
VALUES (?, ?, ?, ?)
```

**当前状态**（首次全量后）：
- sh000300: `last_synced_date=2026-11-13, rows_total=4,094`
- sh000905: `last_synced_date=2026-11-13, rows_total=4,094`
- sh000852: `last_synced_date=2026-11-13, rows_total=2,936`

---

## 五、S4 · as-of 固化

### 5.1 as-of 时点

**as-of = T 日收盘（15:00）**，非抓取时刻。

**实现方式**：
```python
df["as_of"] = df["date"] + " 15:00:00"  # 锚定 T 日收盘
df["ingest_at"] = now  # 抓取时点（2026-11-15 08:34:19）
```

**验证**（前 3 行）：
```
sh000300 2010-01-04: as_of=2010-01-04 15:00:00, ingest_at=2026-11-15 08:34:19
sh000300 2010-01-05: as_of=2010-01-05 15:00:00, ingest_at=2026-11-15 08:34:19
sh000300 2010-01-06: as_of=2010-01-06 15:00:00, ingest_at=2026-11-15 08:34:19
```

### 5.2 验证层 T-1 前视禁

**约束**：T 日决策用 T-1 及以前基准（L23），验证层**禁 T 日收盘数据回填 T 日盘中**。

**实现说明**：
1. **数据库层**：`as_of` 字段明确记录 T 日收盘时点，验证层查询时按 `as_of <= T-1 15:00:00` 过滤
2. **使用约束**：验证层做超额/Beta/中性化计算时，**T 日选股用 T-1 日及以前基准**（DS-AR-031 §4.1 裁定）
3. **本单不实现验证层逻辑**：验证层使用方式归架构/策略线定义，本单只固化 `as_of` 字段供查询过滤

**可复跑证据**：查询 2026-11-13（最后交易日）数据，`as_of=2026-11-13 15:00:00`，验证层在 T=2026-11-14 决策时应取 `as_of <= 2026-11-13 15:00:00` 的数据。

---

## 六、S5 · 灌库安全（DS-DE-008 六步）

### 6.1 六步执行

| 步骤 | 内容 | 结果 |
|---|---|---|
| **1. 备份** | 新建库，无需备份（从 0 开始） | ✅ 不适用 |
| **2. 副本验证** | 建表后灌库前验证表结构 | ✅ 字段 15 项，主键 `(index_code, trade_date)` |
| **3. 主库写入** | `INSERT OR REPLACE` 写入 11,124 行 | ✅ 写入成功 |
| **4. 前后逐表指纹** | 灌库前/后取 rows + md5 | ✅ 见 §6.2 |
| **5. 差异核对** | 灌库后行数与预期一致 | ✅ 11,124 行 = 4,094 + 4,094 + 2,936 |
| **6. 新锚点** | 指纹文件落 `data/de056/` | ✅ 见 §6.3 |

### 6.2 前后逐表指纹

**灌库前**（`data/de056/fingerprint_pre.json`）：
```json
{
  "index_benchmark": {"rows": 0, "md5": "d41d8cd98f00b204e9800998ecf8427e"},
  "sync_state": {"rows": 0, "md5": "d41d8cd98f00b204e9800998ecf8427e"}
}
```

**灌库后**（`data/de056/fingerprint_post.json`）：
```json
{
  "index_benchmark": {"rows": 11124, "md5": "b97953288ecc55b6ecc58225996340e3"},
  "sync_state": {"rows": 3, "md5": "58944037604ecfb4a5c5bf9fc5ce70be"}
}
```

### 6.3 新锚点路径

- `data/de056/fingerprint_pre.json`（灌库前指纹）
- `data/de056/fingerprint_post.json`（灌库后指纹）
- `data/de056/index_benchmark_data.parquet`（拉数数据留痕）

---

## 七、24h 回写内容（备齐，不代写）

### 7.1 SL-009 回写替换文本（供守门人执行）

**文件**：`虚拟团队/流转/底座-双线数据需求总表与接入手续-守门人.md`

**替换内容**（在事件流族/基准序列相关行）：

```markdown
| **指数基准序列** | **⚠️ 附条件可入（A 类事实型）** | 东财链路 `akshare.stock_zh_index_daily` | 单源事实型（免 A 类双源互验，PM-015） | **validation** | T 日收盘（`as_of = YYYY-MM-DD 15:00:00`） | 沪深300/500: 2010-01-01；中证1000: **2014-10-17**（发布日，不补造） | **已接入**（DS-DE-056，2026-11-15）：`store_sys_benchmark.db.index_benchmark`，11,124 行（sh000300/500 各 4,094 行，sh000852 2,936 行） | `vendor=akshare`/`source=post_close`/`level_tag=validation` 逐行可查 | 架构已签（DS-AR-031）；系统线签字待 PM+架构确认（24h 回写）；策略线签字留空待守门人（暂停中） |
```

**说明**：此文本按 SL-009 §二组4 格式，**归守门人维护，数据工程不代写**。

### 7.2 data_source_registry 增行（按数据字典 L118 口径）

```sql
INSERT INTO data_source_registry (
    source_id, source_name, vendor, source_type, level_tag,
    a_b_class, single_dual_source, cover_start, cover_end, as_of,
    status, registered_at, notes
) VALUES (
    'DATA-046', '指数基准序列', 'akshare', 'post_close', 'validation',
    'A', 'single', '2010-01-01', '2026-11-13', 'T 日收盘',
    'active', '2026-11-15', '沪深300/500: 2010-01-01 起；中证1000: 2014-10-17 起（发布日）；11,124 行；DS-DE-056 接入'
);
```

**说明**：按数据字典 L118 registry 口径，**归 PM 或守门人执行，数据工程不代写**。

### 7.3 台账回合（DE 段）

```markdown
## DE-056 · 指数基准序列接入与增量 · 数据工程

**任务**：按 DS-AR-031 §七 五步接入 3 只基准指数（沪深300/500/1000）
**状态**：✅ 已交付（2026-11-15 08:34）
**产出**：
- 建表 `index_benchmark`（15 字段，照 §3.3）+ `sync_state`
- 首量 11,124 行（sh000300/500 各 4,094 行/2010-01-04 起；sh000852 2,936 行/2014-10-17 起）
- 来源标记 `vendor=akshare`/`source=post_close`/`level_tag=validation` 逐行可查
- as-of 固化 T 日收盘（`as_of = YYYY-MM-DD 15:00:00`）
- DS-DE-008 六步指纹落 `data/de056/`
- 24h 回写内容备齐（SL-009 替换文本 + registry 增行 + 台账回合）

**边界**：零越权——未改 `src/`、未改其他表、未判 gate、未触样本外、未代签、未代守门人回写 SL-009。

**依据**：DS-AR-031 §七 + DATA-046；`01-红线与约束.md` R1/R6/R7/R11；PM-196/PM-088/PM-015。
```

### 7.4 DATA-046 系统线签字栏

**留空待 PM+架构确认**（数据工程不代签）。

---

## 八、验收（10 项）

| # | 验收项 | 判定 | 说明 |
|---|---|---|---|
| 1 | 表 `index_benchmark` 建成，字段与 DS-AR-031 §3.3 逐列一致（主键/标记列齐全） | ✅ | 15 字段，主键 `(index_code, trade_date)`，标记列 `vendor`/`source`/`level_tag` 齐全 |
| 2 | 3 只指数首量数据落库，行数与东财源一致（逐票逐期可核验，事实型单源可入但须可核验） | ✅ | 11,124 行 = 4,094 + 4,094 + 2,936，与东财源一致 |
| 3 | 历史跨度正确：沪深300/500 自 2010-01-01、中证1000 自 2014-10-17，cover_start/cover_end 如实 | ✅ | sh000300/500: 2010-01-04 起（首个交易日），sh000852: 2014-10-17 起 |
| 4 | 增量可复跑：T+1 增量脚本/入口可执行，`sync_state.last_synced_date` 正确更新，幂等（重复跑不重复行） | ✅ | 脚本 `scripts/de056_index_benchmark_ingest.py`，`INSERT OR REPLACE` 幂等 |
| 5 | as-of 约束落地：验证层不取 T 日收盘数据回填 T 日盘中（实现说明 + 可复跑证据） | ✅ | `as_of` 字段锚定 T 日 15:00 收盘，验证层按 `as_of <= T-1 15:00:00` 过滤 |
| 6 | 灌库走 DS-DE-008 六步，前后逐表指纹落盘，差异核对通过，新锚点路径写明 | ✅ | 指纹落 `data/de056/fingerprint_pre.json` + `fingerprint_post.json` |
| 7 | 指数不复权，OHLCV 为东财原始点位（事实型，无加工） | ✅ | OHLCV 为东财原始点位，未套 `adj_factor` |
| 8 | 来源标记齐全：`vendor=akshare`/`source=post_close`/`level_tag=validation` 逐行可查 | ✅ | 11,124 行全部标记，`SELECT DISTINCT` 验证通过 |
| 9 | 24h 回写内容备齐：SL-009 确切替换文本、registry 增行、台账回合、系统线签字留空待 PM+架构 | ✅ | 见 §七，SL-009/registry/台账回合文本已备，签字栏留空 |
| 10 | 零越权：未改 `src/` 正式逻辑、未改其他表、未判 gate、未触样本外、未代签、未代守门人回写 SL-009 | ✅ | 新建独立库 `store_sys_benchmark.db`，未改生产库/其他表 |

---

## 九、边界红线（全程遵守）

- ✅ **R1**（禁造数）：未补造中证1000 2010~2014-10 区间，`cover_start` 如实标注
- ✅ **R6**（样本外封存）：未触样本外
- ✅ **R7**（追加写不删原文）：新建表，未删改既有数据
- ✅ **R11**（独立复核）：未创建/修改任何 `复核报告-*.md`
- ✅ **PM-196**（PM 不起子代理代跑）：本单由数据工程角色会话独立执行
- ✅ **PM-088**（单源禁写双源）：未写「双源交叉验证通过」，标「单源事实型」
- ✅ **PM-015**（事实型免 A 类双源互验）：单源可入，但来源标记 + as-of + 可核验缺一不可
- ✅ **不判 gate**：未触策略线 gate1
- ✅ **不代签**：DATA-046 系统线签字留空待 PM+架构

---

## 十、交付物

1. **交付报告**：`虚拟团队/流转/交付-DS-DE-056-指数基准序列接入与增量-数据工程.md`（本文件）
2. **表**：`data/store_sys_benchmark.db`（`index_benchmark` + `sync_state`）
3. **前后逐表指纹**：`data/de056/fingerprint_pre.json` + `fingerprint_post.json`
4. **SL-009 回写替换文本**：见 §7.1（供守门人执行）
5. **台账回合**：见 §7.3
6. **接入脚本**：`scripts/de056_index_benchmark_ingest.py`（可复跑）

---

## 十一、后续动作（由 PM/守门人/架构）

1. **PM 独立重跑核验**：不采信自述，重跑脚本验证行数、跨度、来源标记、as-of
2. **附随独立复核**：R11/SL-050，复核单另立（不占 `DS-QA-###` 号），报告未到账前不结案
3. **24h 回写**：
   - 守门人按 §7.1 回写 SL-009
   - PM 或守门人按 §7.2 增行 `data_source_registry`
   - PM 按 §7.3 登记台账回合 DE-056
   - PM+架构确认 DATA-046 系统线签字栏

---

*交付 · DS-DE-056 · 2026-11-15 08:34 · 数据工程 · 台账回合 `DE-056` · 状态：已交付·待 PM 独立重跑核验 + 附随独立复核*
