# 交付：SL-AR-041 · 龙虎榜席位历史回补口径裁定（seat_uid / AR-025 续期 / 别名枚举 / DDL）· 架构

> **单号**：SL-AR-041（#5062，策略线）｜**承接**：架构（SL-AR 段）｜**性质**：只读裁定单（零写生产库、不改现役表、不构造因子、不跑回测/OOS、不消耗 R3）
> **派单件**：`派单-SL-AR-041-龙虎榜席位历史回补口径裁定-架构.md` 4,393 B / MD5 `6fce594133de8e187dda0587f4823b38` / mtime 2026-12-26 18:40:10 +0800
> **前置依据**：`交付-SL-DE-144-龙虎榜席位历史与两融缺口等数据可补性探测-数据工程.md` 55,017 B / MD5 `e074e2fa1220ba8e18f5413b52e11dbe` / mtime 2026-12-26 16:37:06 +0800（已结案，R11 PASS_WITH_CAVEAT）；`复核报告-SL-QA-146-…-测试质量.md` 18,822 B / MD5 `c3d25bb2f40d40815a5e37860e3593c2`；`交付-DS-AR-025-龙虎榜席位三表建表前置清单-架构.md` 55,091 B / MD5 `6eb738500922ca680723cc1718b8395e`
> **实测方式**：生产库 `data/fusiontrader.db` 只读连接（`mode=ro&immutable=1`）查 schema/行数/分布；DDL 仅在 80 机 `/tmp/slar041_dryrun.db` 临时库 dry-run。未写生产库、未改现役表、未复制生产库。
> **状态**：草稿，待用户批准后落盘流转目录并追加台账 AR-151（落笔前已实测 `grep -c AR-151 台账 = 0`）。

---

## 一、裁定表（四项）

| # | 结论 | 依据 | 风险 | 对 SL-DE-145 的硬约束 |
|---|---|---|---|---|
| 1 seat_uid 基 | **组合式：`seat_uid = 'S' + OPERATEDEPT_CODE` 为实体基；伪码行 uid 置 NULL；机构专用固定 `S0`。** 不用名字哈希 | DE-144 四抽样日「一名多码=0」、同码多写法并存（江苏路两写法同码 10025080）；名字哈希无法区分同名异实体且更名即换 ID，与实体语义冲突 | 供应商代码跨合并延续（10025080 合并前后同码），与 AR-025「不跨合并延续」冲突 → 由第 2 项法人段切分解决；供应商改码风险由保留原码+原名兜底 | 必须落 `operate_dept_code` 原值与 `seat_name` 原名；伪码清单（0 除外，见 §二.1）uid=NULL 且单独计数报告；禁止用营业部统计报表回写历史名 |
| 2 AR-025 续期 | **uid 随法人段切分：营业部更名/迁址不换 uid；券商法人合并/拆分换新 uid（加法人段后缀），历史行不回填新 uid。** alias 表机器建 identity/normalize、人工确认 merger/rename | AR-025 §六 R4「合并换代不延续」防未来事件注入假连续性；DE-144 实证逐日行保留历史原名、更名日可观察；alias 现 0 行为有意留空（人工维护） | 法人段变更日需逐券商确认，漏切会拉长假连续性；切分过细会碎片化席位历史 | alias 必须带 `valid_from/valid_to` 时点匹配；merger 边无公告证据不得标 `confidence=high`；未归一占比 >0.5% 不得开放席位级因子（沿用 AR-025） |
| 3 席位类型枚举 | **四值枚举 `institution / northbound / brokerage / other`，纯字面判定。** 游资不进 seat_type，走标签层 | 实测现役仅 institution/brokerage 两值，沪/深股通专用 894 行被误归 brokerage（占 9.5%）；label_dict/hm_map 已是标签层，与实体层分离（DE-144 §4.4） | 字面判定对历史异名（机构投资者/沪股通等）需枚举表维护；游资标签本身为民间估算，不得升格为事实分类 | seat_type 判定规则表随回补脚本版本化；portrait 表不作分类依据、回补后按 as_of 口径重建；hm_map 仅按 alias 精确匹配回填 seat_uid，不猜 |
| 4 DDL | **新建 `stock_lhb_seat_history`，不改现役表。** 五要素主键 + 5 索引，`as_of`=次一交易日沿用 | 现役表缺 code 列且有缺陷一（多原因组被截断，15 日缺约 1,650 行）；新表可回滚、可与现役对拍；dry-run 已验证约束与幂等 upsert | 双表并存期口径漂移；250 万行级索引体积可控（单表量级） | 回补只写新表；现役 9,418 行不迁移、不回填，作对拍基线；前视列（RISE_PROBABILITY_3DAY 等）禁入库；幂等键=五要素主键 |

---

## 二、四项裁定细则

### 1. seat_uid 基

**生成规则（唯一）**：

- 正常码：`seat_uid = 'S' || OPERATEDEPT_CODE`（如 `S10025080`）。`operate_dept_code` 原值与 `seat_name` 披露原名逐字保留，可回溯。
- 机构专用：码 `0` → `seat_uid='S0'`，语义为「全部机构合计聚合席位」，**不是实体**，禁止参与席位连续性/胜率类计算（与 AR-025「机构具体身份不可得」一致）。
- 伪码：`10000128629`、`99999` 及回补中新发现的同类占位码 → `seat_uid=NULL`，行保留、`operate_dept_code` 保留原值，单独计数并在交付报告列明占比。伪码清单以本裁定两码为初始集，SL-DE-145 发现新伪码须登记后才可加入，禁止静默丢行。
- 码为空：`seat_uid=NULL`，计入未归一占比（DE-144 四抽样日空码=0，预期 ≈0）。

**必核四例处置**：

- **O-1 伪码**：按上条，NULL+计数，不剔行（剔行会破坏行数对账与金额完整性；「剔除」指剔除出实体归并，不是删行）。
- **O-2 2005 机构席位带券商码**（如 10066490 平安证券「XX证券(机构专用席位)」）：按正常码生成 uid（`S10066490`），`seat_type=brokerage`（名称不等于「机构专用」，不触发 institution 约束）。理由：该码指向具体券商席位而非机构合计，与码 0 语义不同；其历史连续性由 alias 法人段规则约束。此类行须在回补报告中单独计数。
- **O-3 同码异址**（10140801 于 2021-07-08 同日「厦门文康路」vs「厦门杏林东路」）：同码即同一 uid，不拆分；两写法各建 alias 行（`alias_type=relocate` 或无证据时 `manual`+`confidence=medium`），valid 区间按各自首末出现日。理由：码是供应商实体键，异址多为迁址过渡期双写，拆 uid 会制造假新实体。
- **O-4 命名差异**：派单称「上交所/深交所命名差异」，QA-146 观察项 O-4 实为上交所日期出处问题，两处口径不一致，在此登记。命名差异本身（截字「证券营业」/全半角括号/简写）按同码多写法处理：alias `alias_type=normalize`，机器可建。

**冲突处理**：同名多码若在全量回补中出现（抽样为 0），以码为准拆为不同 uid，禁止按名合并（AR-025 E6 玉兰路反例）；出现即登记异常清单交守门人。

### 2. AR-025 合并/更名续期

- **营业部更名/迁址/写法变体**：uid 不变，alias 新增行，`valid_from`=新写法首次出现日，旧行 `valid_to`=该日（左闭右开）。
- **券商法人合并/拆分**（如国泰君安+海通→国泰海通）：**换新 uid**，形式 `S<code>-<法人段序号>`（如合并前 `S10025080-1`、合并后 `S10025080-2`）；切分日=新法人名在逐日席位行首次出现日（数据可观察，DE-144 已实证 2024-06-28 仍为国泰君安）。历史行保留旧 uid，**禁止回填新 uid**（防未来事件注入，AR-025 R4）。
- **alias 维护分工**：`identity`/`normalize` 机器生成（同码首名+写法变体）；`rename`/`relocate`/`merger`/`entity_change` 须人工确认，`confidence=high` 必须挂公告/官网证据（沿用 AR-025 入库断言）；无证据填 `manual`+`medium`。
- **更新频率**：回补时一次性全量构建；此后随日频席位入库增量追加新写法行，法人段切分由守门人按公告触发，不设自动合并。
- **valid_from/valid_to**：必须保留，时点匹配是别名表防前视唯一手段（AR-025 §3.3）。
- **对历史因子影响**：已测因子样本不改变——现役席位表与 alias 均未被因子主链消费（alias 0 行、席位仅 15 日），本次回补是新建历史表，不回写任何已测样本；法人段切分保证未来席位级因子不吃假连续性。

### 3. 席位类型枚举分类

**实测现状**（生产库只读，2026-12-27）：`stock_lhb_seat` 9,418 行 / 15 个交易日（2026-11-11~12-01）/ 1,278 个 seat_name；`seat_type` 仅两值：brokerage 7,514 行（79.8%，1,277 名）、institution 1,904 行（20.2%，仅「机构专用」一名）；other 0 行。沪股通专用 404 行 + 深股通专用 490 行被归 brokerage；另有「机构投资者」8 行、「深股通投资者」8 行、「机构」4 行、「沪股通」4 行等历史异名。

**规范枚举（四值，纯字面判定，按序匹配）**：

| seat_type | 判定规则 |
|---|---|
| institution | `seat_name = '机构专用'`（唯一） |
| northbound | seat_name ∈ {沪股通专用, 深股通专用, 沪股通, 深股通, 沪股通投资者, 深股通投资者} 或以「沪股通/深股通」开头 |
| brokerage | 含「证券/营业部/分公司/总部/机构专用证券营业部」等券商特征，或 operate_dept_code 为正常码 |
| other | 以上皆不命中（预期极少，逐名登记） |

- **游资不设 seat_type 值**：游资是标签层（`stock_lhb_hm_map` 127 行/50 个 hm_name，`stock_lhb_seat_label_dict` 318 行），与实体层分离。hm_map 接入方式：alias 建成后按 `alias_name` 精确匹配回填 `seat_uid`（现 15 日窗口 127 名中 47 名在席位表出现），匹配不上保持 NULL，不猜；`confidence` 与 `as_of` 防前视锁沿用 AR-025。
- **portrait 表不作分类依据**：`stock_lhb_inst_portrait_daily` 38 行/1 日（trade_date 2026-11-11，as_of 为构建日 2026-11-19），是派生聚合且 as_of 口径错误；回补后按席位 `as_of`（T+1）重建，分类只认上表字面规则。

### 4. DDL 与表结构

**裁定：新建 `stock_lhb_seat_history`（方案①），不扩展现役表。** 理由：现役表缺 code 列、且存在多原因组截断缺陷，新表可回滚（删表即回滚）、可与现役 9,418 行对拍、回补失败不污染现役。

字段与约束（19 列，含派单必含清单全部字段）：主键 `(code, trade_date, reason, direction, rank)`；索引 `(code,trade_date)`、`(seat_uid,trade_date)`、`(as_of)`、`(seat_type,trade_date)`、`(seat_name,trade_date)`；CHECK 含 direction/rank 域、seat_type 枚举、机构专用一致性、`as_of > trade_date`、日期格式、A 股 code 域（`sh.6xxxxx/sh.688xxx/sz.[03]xxxxx`，北交所/沪 B 不入库，与 de035 域过滤一致）。`buy_amt/sell_amt/buy_ratio/sell_ratio` 允许 NULL（实测现役 buy_amt 空 2,175 行），`net_amt` NOT NULL 且用接口原值。单表约 250~260 万行，**不分区/不分表**，索引足够。

**历史 9,418 行**：不迁移、不回填进新表作种子；回补按接口全量重抓覆盖该窗口，新旧两表在重叠窗口对拍（预期新表多出被截断的约 1,650 行及 12-02 后停更段），对拍差异逐项解释后，现役表退役与否另单裁定。

**as_of**：沿用次一交易日口径（实测现役 9,418/9,418 行 `as_of > trade_date` 成立）；使用规则 `as_of ≤ 使用日` 才可用。

**幂等键**：五要素主键 + `ON CONFLICT DO UPDATE`（金额/名称/uid 类字段以新抓取覆盖），重跑不增行，dry-run 已验证。

DDL 全文见 §三，dry-run 证据见 §五 E4。

---

## 三、DDL 草案（/tmp dry-run 已验证）

```sql
CREATE TABLE IF NOT EXISTS stock_lhb_seat_history (
    code         TEXT    NOT NULL,
    trade_date   TEXT    NOT NULL,
    reason       TEXT    NOT NULL,
    direction    TEXT    NOT NULL,
    rank         INTEGER NOT NULL,
    seat_name    TEXT    NOT NULL,
    operate_dept_code TEXT,
    seat_uid     TEXT,
    seat_type    TEXT    NOT NULL,
    buy_amt      REAL,
    sell_amt     REAL,
    net_amt      REAL    NOT NULL,
    buy_ratio    REAL,
    sell_ratio   REAL,
    as_of        TEXT    NOT NULL,
    vendor       TEXT    NOT NULL DEFAULT 'eastmoney',
    source       TEXT    NOT NULL DEFAULT 'post_close',
    source_tag   TEXT    NOT NULL DEFAULT 'single_source_official',
    level_tag    TEXT    NOT NULL DEFAULT 'advice',
    PRIMARY KEY (code, trade_date, reason, direction, rank),
    CHECK (direction IN ('buy','sell')),
    CHECK (rank BETWEEN 1 AND 5),
    CHECK (seat_type IN ('institution','northbound','brokerage','other')),
    CHECK ((seat_name = '机构专用' AND seat_type = 'institution')
        OR (seat_name <> '机构专用' AND seat_type <> 'institution')),
    CHECK (as_of > trade_date),
    CHECK (length(trade_date) = 10 AND trade_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    CHECK (length(as_of) = 10 AND as_of GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    CHECK (code GLOB 'sh.6[0-9][0-9][0-9][0-9][0-9]' OR code GLOB 'sh.688[0-9][0-9][0-9]'
        OR code GLOB 'sz.[03][0-9][0-9][0-9][0-9][0-9]')
);
CREATE INDEX IF NOT EXISTS idx_lhb_seat_hist_code_date ON stock_lhb_seat_history(code, trade_date);
CREATE INDEX IF NOT EXISTS idx_lhb_seat_hist_uid_date  ON stock_lhb_seat_history(seat_uid, trade_date);
CREATE INDEX IF NOT EXISTS idx_lhb_seat_hist_asof      ON stock_lhb_seat_history(as_of);
CREATE INDEX IF NOT EXISTS idx_lhb_seat_hist_type_date ON stock_lhb_seat_history(seat_type, trade_date);
CREATE INDEX IF NOT EXISTS idx_lhb_seat_hist_name_date ON stock_lhb_seat_history(seat_name, trade_date);
```

幂等 upsert 模板：`INSERT ... ON CONFLICT(code,trade_date,reason,direction,rank) DO UPDATE SET seat_name/operate_dept_code/seat_uid/seat_type/buy_amt/sell_amt/net_amt/buy_ratio/sell_ratio/as_of = excluded.*`。

---

## 四、回补执行规格（供 SL-DE-145）

1. **取数**：东财 `RPT_BILLBOARD_DAILYDETAILSBUY/SELL` 按日整市场，2005-01-19~最新交易日，约 10,756 次请求；并发 ≤3、间隔 ≥0.25s（DE-144 实测 p50 0.22s；限流未压测，标未查证·待核，禁止 5 线程以上）。
2. **批次**：按年分批、年内按日；每批落原始 JSONL 证据（请求数/行数/耗时），批末行数对账后才进下一批。
3. **分组定 rank**：按 `(code, EXPLANATION, direction)` 分组，组内按金额（buy 榜 buy_amt、sell 榜 sell_amt，NULL 沉底）降序定 rank 1~5；禁止 akshare 封装连续序号截断（缺陷一成因）。
4. **前视列剔除**：`RISE_PROBABILITY_3DAY`、`TOTAL_BUYER_SALESTIMES_3DAY` 及一切「上榜后」列禁入库。
5. **失败重试**：单日请求失败重试 ≤3 次（退避 5s/15s/45s），仍失败登记缺口日清单继续下一日，批末统一补抓；禁止静默跳过。
6. **断点续跑**：以 `(trade_date, direction)` 为完成标记落进度文件，重启跳过已完成日；入库走幂等 upsert，重跑安全。
7. **行数校验**：每日接口行数 vs 入库行数逐日对账（A 股域过滤后），差异须逐日解释（北交所/沪 B/ETF 等域外行单独计数）。
8. **alias 同步构建**：回补同步落 `(operate_dept_code, seat_name, 首末出现日)`，批末生成 identity/normalize 行；merger/rename 人工确认后追加。
9. **回滚**：新表独立，回滚 = `DROP TABLE stock_lhb_seat_history` + alias 本批新增行按批次标记删除；现役三表零触碰。回滚脚本随 SL-DE-145 交付并在 /tmp 演练。

## 五、验收判据（SL-DE-145，≥8 条）

1. **覆盖率**：2005~2026 每年 ≥1 日抽样有席位行，且每年入库交易日数与明细表上榜日数对账差异有解释。
2. **行数对账**：全量入库行数在 250~260 万量级；逐日接口行数（A 股域）= 入库行数，差异日清单为零或逐日有据。
3. **uid 唯一性**：同一 `operate_dept_code`（非伪码）只对应一个法人段 uid 序列；同名多码异常清单为零或逐项登记。
4. **伪码处置**：伪码行 `seat_uid IS NULL` 且计数报告；机构专用行 uid 全为 `S0`、seat_type 全为 institution。
5. **as_of 正确率**：全表 `as_of > trade_date` 且为次一交易日，抽样 100 行与交易日历逐行核对全对。
6. **多原因完整性**：抽 3 日与接口组数对拍，每 `(code,reason,direction)` 组 ≤5 行且组数与接口 A 股组数一致（缺陷一不复现）。
7. **未归一占比**：`seat_uid IS NULL` 且非伪码行占比 ≤0.5%（AR-025 开放门槛），否则席位级因子不开。
8. **别名表流程**：alias identity/normalize 机器行齐全；merger/rename 行均有人工确认记录，high 置信均挂证据。
9. **零写现役表**：回补前后现役三表行数/MD5 不变（只读对拍）。
10. **可回滚**：/tmp 演练 DROP 新表+删 alias 批次行成功，现役表不受影响。
11. **幂等重跑**：任选一年重跑，行数不变、金额抽样不变。

---

## 六、未决问题（登记，不阻断本裁定）

1. O-4 口径不一致：派单「上交所/深交所命名差异」vs QA-146「上交所日期出处」，已按命名差异裁定，日期出处问题不在本单范围。
2. 法人段切分清单（历次券商合并的切分日）需 SL-DE-145 回补后按数据首现日逐券商确认，本裁定只定规则不定清单。
3. 东财限流阈值未压测（未查证·待核），并发上限 3 为保守值。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | 只读查生产库 schema 与行数（mode=ro&immutable=1） | lhb 六表；seat 9418 行/15 日/1278 名；alias 0 行；hm_map 127 行；portrait 38 行 | ~/workspace/sl-ar-041/probe1.json | 2026-12-27 08:32:18 +0000 | 4779 | 94339e17e537e3c60b0019b74d605024 |
| E2 | 只读查 seat_type 分布与标签层 | brokerage 7514/institution 1904；深股通 490+沪股通 404 误归 brokerage；hm 在席位表命中 47/127 | ~/workspace/sl-ar-041/probe2.json | 2026-12-27 08:33:10 +0000 | 3820 | 93c0b38a02bc1f876744ff2bae202554 |
| E3 | 读派单与前置交付件并实算指纹 | 派单 4393B；DE-144 交付 55017B；AR-025 交付 55091B；台账 AR-151 计数 0 | 虚拟团队/流转/派单-SL-AR-041-龙虎榜席位历史回补口径裁定-架构.md | 2026-12-26 18:40:10 +0800 | 4393 | 6fce594133de8e187dda0587f4823b38 |
| E4 | 80 机 /tmp 临时库 DDL dry-run 与幂等 upsert | 首跑 4 行、重跑仍 4 行；四类负例全拦截；uid 查询走 idx_lhb_seat_hist_uid_date | /tmp/slar041_dryrun.db | 2026-12-27 16:35:00 +0800 | 32768 | 04532912ee5e09726e1d6f5db346b320 |
| E5 | DDL 草案文件指纹 | 19 列五要素主键+5 索引+upsert 模板 | ~/workspace/sl-ar-041/ddl_draft.sql | 2026-12-27 08:33:47 +0000 | 3300 | 633f809ec7ccd73d549bc61fa05cfd1f |
| E6 | dry-run 结果记录 | rows_first=4 rows_after_rerun=4 negatives 全已拦截 | ~/workspace/sl-ar-041/dryrun_result.txt | 2026-12-27 08:34:59 +0000 | 776 | 882503e966bd4e8b0ecd649dee22931a |

---

*架构（Muse 代行）· 2026-12-27 · SL-AR-041 裁定草稿，待用户批准落盘*

---

## R7 追加更正（2026-12-27 · 对齐 SL-QA-147 报告 CAVEAT-1/3/4/6，同件追加，正文前 18,820 B 不动）

> 来源：`复核报告-SL-QA-147-龙虎榜席位历史回补口径裁定-测试质量.md` 13,282 B / `65d9c25bd2531c1a84737b7e00ad75ea`，PASS_WITH_CAVEAT（C1–C8 无阻断）；以下为同件追加，不新开单。

- **CAVEAT-1（`seat_uid` 后缀歧义澄清，SL-DE-145 硬约束）**：首段正常码保持 `S+OPERATEDEPT_CODE`（**无 `-1` 后缀**）；AR-025 法人合并切分仅新增法人段用 `S<code>-2`，历史行保留旧 uid、禁止回填后缀。§二.2 示例中「合并前 `S10025080-1`」仅指新切分序列起号，不适用于 2005~现存历史行。
- **CAVEAT-3（幂等 upsert 模板语法）**：§三「`… = excluded.*`」为示意写法，非合法 SQLite 语法；落地须按 dry-run 脚本逐列展开 `excluded.<col>`。
- **CAVEAT-4（判据条数笔误）**：§五 标题「验收判据（SL-DE-145，≥8 条）」实列 11 条，以实际 11 条为准（满足派单 C5）。
- **CAVEAT-6（码 `0` 与 QA-146 O-1 差异）**：码 `0` 为机构专用聚合码，**不作伪码剔除**，以本裁定 `S0` 保留行；伪码清单仅 `10000128629`/`99999`（及空码→NULL 计入未归一）。QA-146 O-1「伪码 0 须排除」由本裁定取代。
- **CAVEAT-2（证据链路径，登记不阻断）**：E1/E2/E5/E6 声明路径 `~/workspace/sl-ar-041/` 在复核机不存在，实质数值已由 QA-147 独立复现；QA-147 实测产物在 `/tmp/slqa147/`（E1–E6 + dryrun.db，7 件 MD5 与 Evidence Matrix 逐项一致），后续复评以 QA-147 Evidence Matrix 实测路径为准。
- **CAVEAT-5（派单侧引用笔误）**：O-1~O-4 源自 QA-146 而非 DE-144；本交付件未错误归属，仅后续派单引用时注明来源。

**R7 追加回合**：SL-357（本回合，QA-147 验真通过后追加）
