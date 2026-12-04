# 交付：DS-DE-256 · C 批（东财族 7 表增量回补 + share_capital 特别件）

- 线别：系统线 · 角色：数据工程 · 索引 #535 · 派单 PM-906 · 续令 C 批（提示词 ⑦）
- 执行范围：以派单 §一~§三 + 提示词 ⑦ 为限；零 gate / 零 admission / 零 R3/R6 消耗
- 台账回合：**DE-269**（落盘前 `grep -c 'DE-269'`=0 自证；DE 段水位 DE-268）

## 〇、执行摘要

| 表 | 写库前 | 写库后 | 变化 | 状态 |
|---|---|---|---|---|
| stock_dzjy_detail | max=11-18 · 218,971 | max=**12-02** · 219,480 | **+509** | GREEN·可回补 |
| stock_gdhq_change | max=11-18 · 71,266 | max=**12-01** · 71,440 | **+174** | YELLOW·456 票接口空响应 |
| macro_indicator | max=11-18 · 5,121 | max=**12-02** · 5,131 | **+10**（bond 10Y） | GREEN·CPI/PMI 10 月为最新 |
| stock_yjyg_report | max=11-18 · 105,253 | max=**12-02** · 105,256 | **+3** | GREEN·PK 多版本 |
| stock_yjkb_report | max=11-06 · 34,916 | max=11-06 · 34,916 | **0**（源 12 行全 ≤11-06） | GREEN·无新增快报 |
| stock_consensus_eps | fetch=11-19 · 120 | fetch=11-19 · 120 | **0**（113/120 值已变） | YELLOW·no-PK 阻塞 |

**机制核明不写库（如实）**：universe_snapshot（策略线派生表·scripts/ 无增量上游·de027/de028 重建禁 §二.3）；share_capital（**双源季频·变动才写**·11-11 后无新披露属正常 → **RED 改判 GREEN**，cninfo 接口 1.20.45 列名损坏记为风险）。

## 一、路径登记（派单 §二.1 · 先找路再回补）

**登记表**：`data/dsde256/path_registration_C.md`（7 表 + share_capital 特别件，6 列，8,495 B，写库前已落盘）。**8 项结论**：
- GREEN 5：stock_dzjy_detail（东财 datacenter 稳定）、macro_indicator（bond_china_yield 替代已移除的 bond_zh_us_rate）、stock_yjyg_report（东财主源·PK 多版本）、stock_yjkb_report（东财·无新增快报）、share_capital（变动才写·RED 改判 GREEN）
- YELLOW 2：stock_gdhq_change（按票遍历·456 票接口空响应）、stock_consensus_eps（no-PK 阻塞）
- 不写库 1：universe_snapshot（策略线派生·scripts/ 无增量上游）

## 二、执行结果

### E-1 stock_dzjy_detail（东财 `stock_dzjy_mrmx(symbol="A股")`，GREEN）
- 增量窗口 11-19~12-02：raw 588 行 → A 股域（60/68/00/30）过滤后 **INSERT 509 行**
- 清洗按 de081 口径（折溢率、dedup code+trade_date+deal_price+deal_amount）
- 写库后：count 218,971→**219,480**（+509），max 11-18→**12-02**
- 表无 PK（to_sql 损伤）→ 严格新日期增量 INSERT，不与存量重叠（无重复）

### E-2 stock_gdhq_change（上交所 `stock_share_hold_change_sse` 按票遍历，YELLOW）
- 池 = stock_meta sh.6 域 **2,468 票**，增量窗口 11-19~12-01，**INSERT 174 行**（断点续跑，elapsed 913.1s）
- 写库后：count 71,266→**71,440**（+174），max 11-18→**12-01**
- **456 票接口空响应**：`stock_share_hold_change_sse` 对无董监高变动数据票抛内部 `KeyError`（"None of [Index(['公司代码'...])]"——空响应列缺失，akshare 1.20.45 缺陷，同 B 批 lhb_seat TypeError 类）。**如实记录，未回补，禁造数**（R1）。456 票含退市/无变动票（如 600002 退市），判定为「无数据」非故障漏抓——**登记为完整性风险**（待确认接口修复或补抓）。

### E-3 macro_indicator（CPI/PMI + bond 10Y，GREEN）
- **bond**：`bond_zh_us_rate` 在 akshare 1.20.45 **已移除**（AttributeError）→ 替代 `bond_china_yield`（中债国债收益率曲线 10年列，同口径 source_tag=chinabond_10y）。窗口 11-19~12-02 = **INSERT 10 行**，count 5,121→**5,131**，max→**12-02**
- **CPI/PMI**：2026年10月 为最新（as_of 11-15），**11月未公布**（约 12-09 发布）→ 属正常，不改（R1 禁造数）

### E-4 stock_yjyg_report（东财 `stock_yjyg_em`，GREEN）
- 报告期 20260930 + 20261231：raw 613 行 → announce_date>11-18 过滤 → **INSERT OR REPLACE 3 行**（PK 多版本）
- 写库后：count 105,253→**105,256**，max 11-18→**12-02**；vendor/source_tag=eastmoney，as_of=2026-12-02，level_tag=validation

### E-5 stock_yjkb_report（东财 `stock_yjkb_em`，GREEN）
- 报告期 20260930 = **12 行**，公告日期**全部 ≤11-06** → 增量 **0 行**（count 34,916 不变）
- **无新增业绩快报**（快报为可选披露，Q3 期仅 12 家）→ 属正常，非停更

### E-6 stock_consensus_eps（同花顺 `stock_profit_forecast_ths` 40 票，YELLOW·no-PK 阻塞）
- 重新取数比对：存量 120 行/40 票，**113/120 值已变**（EPS 均值/行业平均漂移，11-19→12-02）→ **真停更**
- **表无主键/唯一索引**（de083 L85 `to_sql(replace)` 建表损伤）→ 无唯一约束无法干净 REPLACE，§二.3 禁 ALTER 补约束 → **本批不写**（append 会重复 (code,year) 污染快照）
- **登记为遗留**：需授权补 UNIQUE(code,year) 后回补（独立纠正任务）。**非造数**（如实报告值已变）

### E-7 机制核明（不写库，如实登记）
- **universe_snapshot**：策略线派生表（`src/data/universe_etl.py` upsert·月频）；`scripts/` 无增量上游（de027/de028 重建脚本违 §二.3 禁重建）。included=1 子集至 **11-20**（2,731，实时管线读 max(rebalance_date) WHERE included=1 当前可用）；月度全量 10-30 与 registry 月频一致。**不写库**（R4/R5 口径触点，本单不动策略线）。
- **share_capital（特别件 §二.2）**：设计**双源季频·变动才写**（巨潮 cninfo 197,841 行 + 东财 em_gbjg 退市段 7,933 行，变动日粒度 change_date，前视锁 0 命中，admission:admitted 11-19）。**11-11 后确无新披露属正常**（cover_end=表 max=11-11 一致；Q3 季报期已过、Q4 披露季未至；11-05~11-10 空窗 + 11-11 尾件为季报期正常形态）→ **RED 改判 GREEN**（注明依据，非臆造）。**不写库**。**风险**：cninfo `stock_share_change_cninfo` 在 akshare 1.20.45 **列名损坏**（KeyError '公告日期'），下次季频刷新前需修复。

### E-8 写库纪律（派单 §二.3 / R-8）
- 仅增量 INSERT/INSERT OR REPLACE 目标表（yjyg 有 PK 走 REPLACE；dzjy/gdhq/macro/yjkb 无 PK 走严格新日期增量 INSERT）；**零 DELETE / 零重建 / 零 ALTER / 零 to_sql(replace) 到目标表**
- **全程未沿用 de081 L200-202 / de083 L85 / de086 L181 的 to_sql(replace)**（R-8 遵行）
- 每表前后 MAX(日期列)+COUNT(*) 留痕（见 §〇 表 + 取证 JSON）
- **dsde125_integrity_guard.py --quiet EXIT=0** ✅（2026-12-02，复跑 20:25:29 仍 0；写库动作全部于 18:20:07 前完成，在 19:30 窗口内）

### E-9 WAL 落盘与 md5（A/B 批教训遵守）
- **checkpoint(TRUNCATE)=(0,0,0) 后取 md5**：前（B 批后）`6911297e4693cfd19d17f8f577dfab77`（size 4,124,581,888）→ 后（C 批后）`9d341f23e43186352200bb5f31a0d11d`（size 4,124,704,768，+122,880 B）
- immutable 复验全部可见（§〇 表 final max/count 均取自 checkpoint 后 immutable=ro）

### E-10 零越权
- 非目标表行数对照（B 批交付同口径）：stock_daily 14,285,324 / stock_xdxr_event 51,302 / trade_calendar 4,128 / stock_meta 5,563 / concept_block 800 / concept_membership 125,444 / zs_index 604 / share_capital 205,774 / universe_snapshot 1,129,188——**本单前后未变**
- 未碰 registry admission/active/gate/样本外/R3/R6/hm_map/DA-SYS-05/复权口径；未碰派单排除清单（stock_l4_fund_flow_eastmoney/stock_disclosure_schedule/trade_calendar 2027/backtest 族）

## 三、三必答

- **数据口径声明**：动过——C 批 4 表增量回补（dzjy +509 / gdhq +174 / macro bond +10 / yjyg +3）。**零填充零插值**（yjkb 无新增如实 0、consensus no-PK 阻塞不写、456 票 gdhq 接口空响应如实记录、CPI/PMI 11 月未公布不改、share_capital 无新披露不写、universe_snapshot 不写库）；未引入第三套复权口径；bond 换 `bond_china_yield`（同口径 chinabond_10y，非等价造数）。
- **指标来源声明**：未动——`src/indicators/` 与盘后/实时管线零改动，R4/R5 不受影响（universe_snapshot 为策略线派生表，本单未写）。
- **未成交/未执行记录**：不涉及——无回测/信号/交易。

## 四、交付硬自检三行（PM-892 定版）

1. **交付件**：`虚拟团队/流转/交付-DS-DE-256-C批-东财族增量回补-数据工程.md`，首行「# 交付：DS-DE-256 · C 批」✅；stat mtime 晚于派单/续令 ✅
2. **取证**：`data/dsde256/` C 批追加 `path_registration_C.md`(8,495) + `c_backfill_*.json`×4(320/323/340/2,400) + `c_gdhq_*.json`(1,812) + `c_gdhq_run.log` + `c_gdhq_progress.json`——**逐文件非零**；涉库单 md5 前后对照（E-9）✅
3. **关键验收命令原样输出**：`[dzjy] 增量窗口 20261119~20261202` / `[macro-bond] inserted=10 max=2026-12-02` / `[yjyg] inserted=3 max=2026-12-02` / `gdhq inserted=174 max=2026-12-01 err=456` / `guard EXIT=0` / md5 `6911297e…→9d341f23…` ✅

## 五、遗留与风险

1. **stock_consensus_eps no-PK 阻塞**：113/120 值已变但表无唯一约束（de083 to_sql 损伤），§二.3 禁 ALTER。**待 PM/架构裁定**：授权补 UNIQUE(code,year) 后回补（独立纠正任务），或登记 RED 不回补。
2. **5 张 C 表无主键**（dzjy/yjkb/consensus/macro/gdhq，to_sql 损伤）：本批已用严格新日期增量规避重复；**约束缺陷如实登记**，影响 future 增量 REPLACE 语义——建议后续统一补约束（独立任务）。
3. **gdhq 456 票接口空响应**：`stock_share_hold_change_sse` 无数据票内部 KeyError（akshare 1.20.45）。**完整性风险**：456 票含退市/无变动票（如 600002 退市），判定无数据；若含在市票则可能漏抓窗口变动——**待确认**（接口修复或换源重补）。
4. **cninfo 股本变动接口损坏**：share_capital 巨潮段下次季频刷新前需修复（akshare 升级/映射修正）。
5. **CPI/PMI 11 月未公布**：约 12-09 发布，届时由月频管线自然刷新（非本单范围）。
6. **bond_zh_us_rate 已移除**：de086 若复用会 AttributeError——本批已换 `bond_china_yield`，建议更新 de086（独立任务，非本单）。

## 六、边界

- 状态：**交付件已落盘，待 PM 受理检查→粗评**。写库变更+新数据回补 → 公共条款 §四 **必派 R11**（有写库变更）。索引 #535 状态行与变更流水由 PM 本线追加，数据工程不改主表。
- 代码改动：`scripts/dsde256_c_backfill.py`、`scripts/dsde256_c_gdhq.py`（2 新脚本，未跟踪，未 commit）；`data/` 库改动不入 git。
- 未碰：派单文件、unit/timer、sudo、§一排除清单、git add 生产数据。

*数据工程 · 2026-12-02 · DE-269 · DS-DE-256 C 批 · 待 PM 受理*
