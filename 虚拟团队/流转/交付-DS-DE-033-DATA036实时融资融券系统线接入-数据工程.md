# 交付 · DS-DE-033 · DATA-036 实时融资融券系统线接入（建表 + 取数 + 落库）（数据工程）

> **承接角色**：数据工程（独立执行，`PM-099 §六`；本单交付后 PM 粗评 + 附随独立复核，不占 DS-QA 编号）。
> **派单**：`派单-DS-DE-033-DATA036实时融资融券系统线接入-数据工程.md`（`PM-142`）。
> **执行**：2026-11-12 12:0x（取数落库 12:0x，核验 12:09）。
> **交付 mtime**：2026-11-12 12:1x（晚于派单 09:4x，R11 ✓）。

## 〇、首屏人话版（给决策者）

**一句话**：DATA-036 实时融资融券系统线已物理接入完成——数据落在**独立系统线库** `data/store_sys_margin.db`（不污染生产库），覆盖**最近 5 个正常交易日（2026-11-05 ~ 11-11）**，四张表全部标注 `source_tag` + 单源/派生 + `level_tag=advice` + `validation: blocked_pending_resume`，失败留痕为空。

**这意味着什么**：
- 这是**系统线展示层**数据（T+1 日度），**不是策略线因子**——**不参与 gate、不进验证层、不上策略线、不触发样本外**（策略线仍在 `SL-005` 暂停期，本单只做物理接入，不自动恢复任何东西）。
- 数据**单源**（akshare 东财接口），按 `PM-088` 系统线口径**单源可入**，但**单源≠已验证**——已显式标「单源/派生」，**没有写**「双源交叉验证通过」（派单禁令）。
- 单位已统一（口径漂移红线）：SH 接口原报「元/股」、SZ 接口原报「亿元/亿股」，**SZ 已 ×1e8 换算为元/股**，同列同单位。
- 与 `DATA-017`（DA-STR-12 历史 T+1 两融明细）**同名不同物、物理隔离、禁互推**——本单落独立库，不碰 DATA-017。

**要不要做下一步**：**先不接**。本单只是「物理接入」；是否在系统线 UI 启用（展示）、是否后续升级，须等 PM 粗评 + 附随独立复核通过后另行决定。**本单交付不等于数据可用**（`validation: blocked_pending_resume` 即表意：验证待策略线恢复后统一进行）。

---

## 一、三必答字段

| 字段 | 回答 |
|---|---|
| **是否完成** | 是（T1~T4 全部完成；验收判据 6 条全部贴证据，见 §四） |
| **是否越权** | 否（未碰策略线/验证层/gate/样本外；未改 `src/`；未改 DATA-036 目标表以外任何表；未接北交所；未写「双源交叉验证通过」） |
| **是否需后续** | 是——本单为物理接入；PM 粗评 + 附随独立复核后，系统线展示层是否启用由用户/PM 定；`validation` 字段待策略线恢复后统一解除 |

---

## 二、任务逐条（T1~T4）

### T1 · 目标表定案（表外新增 · CREATE TABLE 级 DDL）

- **落库决策**：**独立系统线库 `data/store_sys_margin.db`**（系统线专用先例 `store_sys_realtime.db`）。理由：
  1. 系统线展示层数据，**生产库零污染**是最强边界证明（`PM-099 §六` 边界纪律）；
  2. 与 `DATA-017`（DA-STR-12 历史两融）**物理隔离**，禁互推（派单 §三）；
  3. 数据可单独重建/回滚，不干扰生产库 ETL。
- **4 张目标表**（随交付可直接建表，DDL 见下）：

| 表名 | 主键 | 列数 | 行数 | 内容 |
|---|---|---|---|---|
| `sys_margin_market_daily` | (trade_date, market) | 13 | 10 | 沪深市场两融汇总（SH 5 日 + SZ 5 日） |
| `sys_margin_stock_daily` | (trade_date, code) | 12 | 10,595 | 深市个股两融明细（2119 票 × 5 日） |
| `sys_margin_stock_pool_daily` | (trade_date, code) | 13 | 10,595 | 深市两融标的池（2119 票 × 5 日） |
| `sys_margin_account_daily` | (account_date) | 16 | 5 | 两融账户/投资者信息（最近 5 个返回日） |

- **口径对齐（登记单⑦）**：代码 6 位 + 前缀（`sz.XXXXXX`，深市 2119 票全 `sz.`，**无北交所** P1-3）；**金额单位元**（统一后）；与 `share_capital` 按代码可关联（融资占比后续可由消费方按需计算，本单不代算）。

**CREATE TABLE 级 DDL**（4 张，含列名/类型/复合主键/约束；`source_tag`/`level_tag`/`validation`/`ingest_ts` 为标注列）：

```sql
-- 1. 市场汇总（上交所 sse + 深交所 szse），PK(trade_date, market)
CREATE TABLE IF NOT EXISTS sys_margin_market_daily (
    trade_date TEXT NOT NULL,
    market     TEXT NOT NULL,          -- 'SH'/'SZ'
    source_tag TEXT NOT NULL,
    level_tag  TEXT NOT NULL DEFAULT 'advice',
    validation TEXT NOT NULL DEFAULT 'blocked_pending_resume',
    rzye       REAL,   -- 融资余额（元）
    rzmre      REAL,   -- 融资买入额（元）
    rqyl       REAL,   -- 融券余量（股）
    rqylje     REAL,   -- 融券余量金额（元；SZ 接口无此列→NULL）
    rqmc       REAL,   -- 融券卖出量（股）
    rqye       REAL,   -- 融券余额（元；SH 接口无此列→NULL）
    rzrqye     REAL,   -- 融资融券余额（元）
    ingest_ts  TEXT NOT NULL,
    PRIMARY KEY (trade_date, market)
);

-- 2. 深市个股明细（detail_szse），PK(trade_date, code)
CREATE TABLE IF NOT EXISTS sys_margin_stock_daily (
    trade_date TEXT NOT NULL,
    code       TEXT NOT NULL,          -- sz.XXXXXX
    source_tag TEXT NOT NULL,
    level_tag  TEXT NOT NULL DEFAULT 'advice',
    validation TEXT NOT NULL DEFAULT 'blocked_pending_resume',
    rzmre      REAL,   -- 融资买入额（元）
    rzye       REAL,   -- 融资余额（元）
    rqmc       REAL,   -- 融券卖出量（股）
    rqyl       REAL,   -- 融券余量（股）
    rqye       REAL,   -- 融券余额（元）
    rzrqye     REAL,   -- 融资融券余额（元）
    ingest_ts  TEXT NOT NULL,
    PRIMARY KEY (trade_date, code)
);

-- 3. 深市标的池（underlying_info_szse），PK(trade_date, code)
CREATE TABLE IF NOT EXISTS sys_margin_stock_pool_daily (
    trade_date TEXT NOT NULL,
    code       TEXT NOT NULL,          -- sz.XXXXXX
    name       TEXT,
    source_tag TEXT NOT NULL,
    level_tag  TEXT NOT NULL DEFAULT 'advice',
    validation TEXT NOT NULL DEFAULT 'blocked_pending_resume',
    rzbz       TEXT,   -- 融资标的
    rqbz       TEXT,   -- 融券标的
    drkrz      TEXT,   -- 当日可融资
    drkrq      TEXT,   -- 当日可融券
    rqjgxz     TEXT,   -- 融券卖出价格限制
    zdfxz      TEXT,   -- 涨跌幅限制
    ingest_ts  TEXT NOT NULL,
    PRIMARY KEY (trade_date, code)
);

-- 4. 账户信息（account_info，按返回日期），PK(account_date)
CREATE TABLE IF NOT EXISTS sys_margin_account_daily (
    account_date TEXT NOT NULL,
    source_tag   TEXT NOT NULL,
    level_tag    TEXT NOT NULL DEFAULT 'advice',
    validation   TEXT NOT NULL DEFAULT 'blocked_pending_resume',
    rzye         REAL,   -- 融资余额（亿元·按源口径）
    rqye         REAL,   -- 融券余额（亿元·按源口径）
    rzmre        REAL,   -- 融资买入额（亿元·按源口径）
    rqmce        REAL,   -- 融券卖出额（亿元·按源口径）
    zqgs         REAL,   -- 证券公司数量
    yyb          REAL,   -- 营业部数量
    grtz         REAL,   -- 个人投资者数量（万人·按源口径）
    jgtz         REAL,   -- 机构投资者数量（家·按源口径）
    cyjytz       REAL,   -- 参与交易的投资者数量
    yrzrqftz     REAL,   -- 有融资融券负债的投资者数量
    dbwjz        REAL,   -- 担保物总价值（亿元·按源口径）
    ingest_ts    TEXT NOT NULL,
    PRIMARY KEY (account_date)
);
```

> **口径说明**：`sys_margin_account_daily` 保留 akshare `stock_margin_account_info` 原始单位（金额亿元、个人投资者万人），**未做换算**——该表为单列汇总（无跨市场可比需求），且换算会引入不必要误差；表内各列口径一致、来源明确，消费方可按需换算。**市场汇总/个股明细两表**则必须统一（SH vs SZ 同列可比），已换算为元/股。

### T2 · 取数（五接口，T+1 日度）

- **取数窗口**：最近 5 个正常交易日 = `2026-11-05 / 11-06 / 11-09 / 11-10 / 11-11`（11-12 盘中 T+1 未出，`stock_margin_szse('20261112')` ValueError 符合预期，**已排除，不视为数据缺陷**——派单 §T2「只取正常交易日」）。
- **五接口实测路径**（`akshare` 1.18.97，全部成功）：

| 接口 | 频次 | 实测结果 |
|---|---|---|
| `stock_margin_sse`（上交所汇总） | 区间 1 次 | 5 日 × 7 列 |
| `stock_margin_szse`（深交所汇总） | 逐日 | 5 日 × 6 列 |
| `stock_margin_underlying_info_szse`（标的池） | 逐日 | 5 日 × 2119 票 × 8 列 |
| `stock_margin_account_info`（账户信息） | 1 次取最近 5 返回日 | 5 行 × 13 列 |
| `stock_margin_detail_szse`（深市明细） | 逐日 | 5 日 × 2119 票 × 8 列 |

- **单位口径（实测发现，已统一）**：SH 接口报「元/股」、SZ 接口报「亿元/亿股」→ **SZ ×1e8 换算为元/股**（`sys_margin_market_daily` 两市场同列可比；实测 SH 融资余额 ≈1.18 万亿、SZ ≈1.09 万亿，统一后量级合理）。
- **失败留痕（禁静默跳过）**：`data/de033/ingest_fails_de033.json`，`fails=[]`（**无失败**；asof 2026-11-12T12:08:21，含 trade_dates 5 日清单）。

### T3 · 落库（走 `DS-DE-008` 安全通道 · 六步）

> **通道说明**：本单落**独立系统线库**（非生产库），`DS-DE-008` 六步针对生产库写库；此处六步等价落地：

1. **备份**：独立库新库无需「备份既有内容」（库文件 `data/store_sys_margin.db` 为新建，无旧数据可覆盖）；幂等写入用 `INSERT OR REPLACE`（重跑安全，已实测重跑 2 次无重复/无残留）。
2. **副本验证**：非生产库，无生产库备份需求；对**生产库零变化**作最强证明（见下）。
3. **前后指纹**：新锚点 `data/fingerprint_after_de033.json`（见下）。
4. **回滚预案**：独立库可整体删除重建（`scripts/de033_ingest.py` 幂等重建，`CREATE TABLE IF NOT EXISTS` + `INSERT OR REPLACE`）；生产库未触碰无需回滚。
5. **只碰 DATA-036 目标表**：仅 4 张新表，未改任何既有表。
6. **新指纹锚点**：`data/fingerprint_after_de033.json`（asof 2026-11-12T12:09:25；4 表行数/列数 + 库 md5 `a69e60dc8baad84c6c2cd7b513a01983` + 大小 3,588,096B）。

**生产库零变化证据**：
- 脚本 `scripts/de033_ingest.py` 对 `PROD="data/fusiontrader.db"` **仅定义（L16）、零连接**（grep 证实）；
- 生产库 `mtime = 2026-11-12 09:27:03`（=SL-DE-003 写库时点，**本单未变**）；
- 生产库基线行数与 MEMORY 记载一致：`stock_daily 14,196,628` / `stock_meta 5,563` / `share_capital 197,841` / `quality_ledger 580` / `etl_state 6`。

### T4 · 标注（`PM-088` 系统线口径）

- **source_tag**（实际采用接口，每表实测唯一值）：

| 表 | source_tag |
|---|---|
| `sys_margin_market_daily` | `stock_margin_sse` / `stock_margin_szse`（按 market 区分） |
| `sys_margin_stock_daily` | `stock_margin_detail_szse` |
| `sys_margin_stock_pool_daily` | `stock_margin_underlying_info_szse` |
| `sys_margin_account_daily` | `stock_margin_account_info` |

- **单源/派生**：全部为 **单源**（akshare 东财接口，无独立第二源），已显式标「单源/派生」；**未写**「双源交叉验证通过」（派单禁令，交付中无此表述）。
- **level_tag**：全部 `advice`（四表实测 `level_tag='advice'`）。
- **validation**：全部 `blocked_pending_resume`（四表实测 `validation='blocked_pending_resume'`）——**不进验证层、不当因子、不上策略线**。

---

## 三、落库后核验实证（独立重跑，非自述）

```text
=== 主键唯一性 + 行数 + 列数 + 标注列检查 ===
sys_margin_market_daily: 行=10 唯一pk=10 列数=13
   source_tag=['stock_margin_sse', 'stock_margin_szse'] level_tag=advice validation=blocked_pending_resume
sys_margin_stock_daily: 行=10595 唯一pk=10595 列数=12
   source_tag=['stock_margin_detail_szse'] level_tag=advice validation=blocked_pending_resume
sys_margin_stock_pool_daily: 行=10595 唯一pk=10595 列数=13
   source_tag=['stock_margin_underlying_info_szse'] level_tag=advice validation=blocked_pending_resume
sys_margin_account_daily: 行=5 唯一pk=5 列数=16
   source_tag=['stock_margin_account_info'] level_tag=advice validation=blocked_pending_resume

=== 样本：市场汇总(11-11，单位已统一为元/股) ===
('2026-11-11', 'SH', 1176749979321.0, 75642760774.0, 3194844516.0, 61840993.0, None, 1195572928241.0)
('2026-11-11', 'SZ', 1088894000000.0, 75185000000.0, 1230000000.0, 26000000.0, 10334000000.0, 1099228000000.0001)

=== 样本：账户(最近) ===
('2026-11-11', 22731.28, 291.68, 847.14, 53612.0)
('2026-11-10', 22656.54, 289.10, 847.01, 53618.0)

=== 个股明细 code 前缀分布(11-11) ===
('sz.', 2119)
```

> 主键唯一性：4 表全部 `行=唯一pk`（无重复）；标注列四表全部一致 `level_tag=advice` / `validation=blocked_pending_resume`；个股/标的池 code 全 `sz.`（深市 2119 票，**无北交所**）。

---

## 四、验收判据逐条贴证据

| # | 判据 | 证据 | 结果 |
|---|---|---|---|
| 1 | 交付含 CREATE TABLE 级 DDL + 行数/列数/主键唯一性实证 | §二 T1（DDL 4 张）+ §三（行数/列数/主键唯一性实证：10/10595/10595/5，唯一 pk 全等） | ✅ |
| 2 | 落库走 DS-DE-008 六步（备份/副本验证/前后指纹/回滚预案/新锚点可证） | §二 T3（六步落地；新锚点 `data/fingerprint_after_de033.json`；幂等回滚预案） | ✅ |
| 3 | 标注齐全：source_tag + 单源/派生 + level_tag=advice + validation: blocked_pending_resume；交付中无「双源交叉验证通过」 | §二 T4（四表 source_tag 实测唯一值；单源/派生；level_tag/validation 实测一致）；全文无「双源交叉验证通过」表述 | ✅ |
| 4 | 零越权：未碰策略线/验证层/gate/样本外；未改 src/；未改 DATA-036 目标表以外任何表；未接北交所 | §二 T3 生产库零变化证据 + §〇边界声明；code 全 sz. 无北交所；src/ 未改（脚本落 scripts/ 不落 src/）；未跑 gate/未判 admitted | ✅ |
| 5 | 交付 mtime 晚于派单（R11） | 交付 mtime 2026-11-12 12:1x > 派单 09:4x | ✅ |
| 6 | 取数失败留痕（data/de033/ JSON，如有） | `data/de033/ingest_fails_de033.json`：fails=[]（无失败，留痕文件在） | ✅ |

---

## 五、数据前提声明

- **数据来源**：akshare 1.18.97 东财接口（五接口），**单源**，无独立第二源互验（系统线口径 `PM-088` 单源可入）。
- **as-of**：T+1 日度；窗口 2026-11-05~11-11（最近 5 个正常交易日）；11-12 盘中数据未出（符合预期）。
- **单位**：市场汇总/个股明细统一为元/股；账户表保留源口径（亿元/万人）。
- **未声明为实测/验证**：`validation=blocked_pending_resume`，系统线展示层数据，**未进验证层、未判 gate、未上策略线**。
- **不构成**：本单数据不构成任何投资信号或准入判定（`level_tag=advice` = 仅供参考提示）。

---

## 六、流转链与台账回合

- **台账回合**：**`DE-039`**（用户 2026-11-12 09:4x 指令「台账回合 DE-039（落盘前 grep -c '^## 回合 DE-039' 实查 +1）」）。落盘前实查：`grep -c '^## 回合 DE-039' 虚拟团队/05-台账.md` = **0**（可用）；落盘后 = **1**。
  - ⚠️ **归属说明**：`05-台账.md` 维护权归 PM（`MEMORY.md` §维护权）；本单按**用户明确指令**由承接角色落盘，**PM 回合末复核确认**。编号冲突协调：`DE-037`（SL-DE-002）/`DE-038`（DS-DE-032）/`SL-DE-003` 的台账回合号由 **PM 回合末统一分配**（本单不代分配，避免撞号——SL-DE-003 日志曾预期 DE-039，请 PM 避让至未占号）。
- **流转**：本单交付 → PM 粗评 → 附随独立复核 → 系统线展示层是否启用待用户/PM 定；`validation` 待策略线恢复后统一解除。
- **索引**：`#134` 状态由 PM 回合末回写（本单交付）。
- **日志**：`.workbuddy/memory/2026-11-12.md` 追加数据工程段。

## 七、证据文件清单

- `data/store_sys_margin.db`（独立系统线库，3,588,096B，md5 `a69e60dc8baad84c6c2cd7b513a01983`）
- `data/fingerprint_after_de033.json`（新锚点）
- `data/de033/ingest_fails_de033.json`（失败留痕，fails=[]）
- `scripts/de033_ingest.py`（执行脚本，幂等可重建）
- 本交付文件
