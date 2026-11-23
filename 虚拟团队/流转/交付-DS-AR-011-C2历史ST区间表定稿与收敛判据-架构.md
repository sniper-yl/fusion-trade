# 交付 · DS-AR-011 · C2 历史 ST 区间表定稿 + 巨潮端点裁定 + 收敛判据（架构，2026-11-09）

> 承接 `派单-DS-AR-011-C2历史ST区间表定稿与收敛判据-架构.md`（PM-025 派发，14:0x）。本单为**纯文档裁定**：未取大批量数据、未建表/ALTER/写库、未改 `src`/`web`/`registry`/三本账正文、端点探测严格 ≤3 次（闸 3）。

## 首屏三必答
- **数据口径声明**：`stock_st_period`（区间表·canonical）与 `stock_st_history`（日度缓存，既有 2,496,693 行 baostock 布尔）双层；状态枚举 `ST/*ST/SST/S*ST/PT/delisting/normal`，`unknown` 仅为 `st_at` 查询返回、不入库；区间 `[start_date, end_date]` 闭区间、`end_date IS NULL`=进行中。
- **指标来源声明**：ST 状态为**数据查询**（非 `indicators/` 计算信号），故 `st_at` 落 `src/data/` 不触发 R4；巨潮 CNINFO 为候选主脊但**本单实测不可达（待复测）**，当前 working spine 为「深市简称变更表(主·深市) + baostock isST(主·沪市,稀疏) + 新浪曾用名(序列校验) + 本地日线反推(pre-2026-07-06 主板兜底) + 交易所风险警示板(当前)」。
- **未成交未执行记录**：未建 `stock_st_period`、未 ALTER `stock_st_history`、未取数、未写库、未改任何 `.py`、未派单、未判 gate/准入/恢复策略线、未动阈值(0.1%/0.5%/0.7/Bonferroni)。策略线暂停、S9 不可派、零族解锁、B 段闸门维持关闭。
- **不予受理复述**：不碰 `DS-AR-010`（资金流/财报/备案）、不判 gate/策略线准入/恢复、不动阈值/α/Bonferroni、不取大批量/建表/ALTER、不自行改 `00-任务闭环索引.md`、探测 ≤3 次（已用满）。

---

## G1 · 巨潮 CNINFO 端点裁定

### 四段式裁定
**① 业界/实测证据**
| 探针 | 端点 | 关键参数 | 结果 | 时刻(GMT+8) |
|---|---|---|---|---|
| P1 | `/new/fulltextSearch/full` | `searchKey=风险警示&sDate=2024-01-01&eDate=2024-12-31&isTitle=true&pageSize=15&pageNum=1`（无 cookie） | **HTTP 500** (0.7s) | 2026-11-09 14:10 |
| P2 | `/new/hisAnnouncement/query` | `tabName=fulltext&seDate=2024-01-01~2024-12-31&isTitle=true&keyWord=风险警示` | **HTTP 500** (0.5s) | 2026-11-09 14:10 |
| P3 | `/new/fulltextSearch/full`（同 P1 参数，**先取首页 cookie**） | 首页 `/new/fulltextSearch` 返回 200 获 1 cookie，再带 cookie 调 API | **HTTP 500** (0.5s，cookie=1) | 2026-11-09 14:10 |

> 首页 200 取 cookie 成功 → **网络通、是 API 自身 500**，非网络阻断。三探针覆盖 2 个端点、3 个形态，均 500。

**② 项目约束**
- 派单 G1-1：≤3 次小量探测确认端点可用性与四要素（代码/标题/时间/类目）。
- 派单 G1-3：**端点不可用不得再写第二个"主脊"**，直接给降级排序表。
- PM-025 证据门槛：结论「源不可达→降级」须 ≥2 不同源或 ≥2 不同时点留痕；**单次探测只能写"当前时点不可达·待复测"，不得写"无源"**。

**③ 裁定结论**
1. **当前时点（2026-11-09 14:10）巨潮两端口均 HTTP 500 → 不可达·待复测**。不写"无源"、不写"已死"、不写第二个主脊。CNINFO 保留为「候选主脊·待复测」——若复测恢复，即取代下方 working spine 成为唯一主脊。
2. **降级排序表（working spine，仅当前可用，非永久主脊）**：

| 序 | 源 | 角色 | 覆盖 | 带日期? | 实测状态 | 用途 |
|---|---|---|---|---|---|---|
| 1 | 深市简称变更 `ak.stock_info_sz_change_name('简称变更')` | **主脊·深市** | 深市 1994~ | ✅ 变更日期 | 已验证 7502 行含 ST | 深市区间主干 |
| 2 | baostock isST | **主脊·沪市**（唯一全市场带日期） | 沪市 2010~ | ✅ | 可达但**稀疏**（PM 复跑 sz.000024 2015-2017 仅 243 行全 0） | 沪市区间主干 |
| 3 | 新浪曾用名 `ak.stock_info_change_name(code)` | 序列校验 | 全市场 | ❌ | 已验证 8/8 命中 ST 前缀 | 确认"曾戴帽"连续性、查漏 |
| 4 | 本地日线反推 | 兜底·老数据 | 沪深主板 | ✅（推断） | 可用 | **仅 2026-07-06 前主板**，标 inferred |
| 5 | 交易所风险警示板当前名单 | 当前状态 | 全市场 | ❌ | 可用 | 判"目前"、每日落档 |

3. **沪市 2010~2026-07 缺口诚实标注**：沪市无免费带日期源（深市表仅深市、baostock 稀疏、新浪无日期、日线反推仅 pre-2026-07-06 且 inferred）。SH 该区间未被 baostock/akshare 覆盖的 `(code,date)` → `st_at` 返回 `st_unknown` → 按 G3「该票剔除+审计」，不外延为 normal。
4. **"只登记不推断"边界**：`basis='sina_former'`（无日期）仅确认"曾戴帽"序列，**不得生成日期区间**；`basis='daily_inferred'` 标 inferred，**不冒充公告真值**；`basis='exchange_list'` 仅当前。三者均不得被下游当区间使用。

**④ 动作归属**
- 复测 CNINFO：DE 单（≤3 次复测，先首页取 cookie 再调 `fulltextSearch/full`，记录四要素；若仍 500 维持 working spine）。
- 落地 working spine + 沪市缺口标注：DE 单（G2 表建好后按本表取数）。
- 验收：`st_at` 对 SH 2010~2024-11-04 未覆盖区间须返回 `st_unknown` 且落审计（非 normal）。

---

## G2 · `stock_st_period` 数据字典定稿

### 四段式裁定
**① 业界/实测证据**：既有 `stock_st_history` 2,496,693 行 `(code,trade_date,is_st,source_tag)` 布尔无区间（§一 PM 实测）；深市简称变更表 7502 行带日期（本单 G1 复测）；A 股风险警示前缀惯例 ST/*ST/SST/S*ST/PT 及退市整理期"退"字。

**② 项目约束**：属表外新增 → 须守门人《新增数据登记单》+ SL-009 §6.2/§6.3 双线签字方可建表；本单只出口径不授权建表；四态/区间语义须可验收。

**③ 裁定结论**
1. **状态枚举最终集**（每个值判定依据逐一列明）：
   - `ST`：其他风险警示（Other Risk Warning），简称前缀 `ST`。判据：巨潮"实施其他风险警示"公告 / 深市简称变更表变更后简称以 `ST` 开头（非 `*ST`）/ 退市风险警示撤销后仍保留的其他风险警示。
   - `*ST`：退市风险警示（Delisting Risk Warning），前缀 `*ST`。**最强警示**；叠加其他风险警示时简称仍为 `*ST`（见 3）。
   - `SST`：未完成股权分置改革的 ST 股（历史遗留，S=未股改），前缀 `SST`。极少见。
   - `S*ST`：未完成股改的 `*ST`，前缀 `S*ST`。
   - `PT`：特别转让（Particular Transfer），老制度 2002 年前，前缀 `PT`。历史数据可能遇，现已取消。
   - `delisting`：退市整理期（已定退市、进退市整理板，简称常带"退"字如"XX退"）。与 `*ST` 区分：`*ST`=可能退市，`delisting`=已定退市整理期。判据：巨潮"终止上市"/"进入退市整理期"公告。
   - `normal`：明确非风险警示（区间两端均有公告证明）。缺失不以 normal 存储。
   - **`unknown` 不入库**：仅为 `st_at` 对无覆盖 `(code,date)` 的查询返回。
2. **区间语义**：`start_date`=生效日（公告日+1 交易日，停牌 1 天次日起实施），`ann_date` 单列存公告日；`end_date`=该状态最后生效交易日（含），下一区间 `start_date = end_date +1 交易日`，区间闭区间、相邻连续；`end_date IS NULL`=进行中（截至最新数据仍有效）。**区分"未知"**：unknown 是查询返回、不入库。与 C1 `last_trade_date` 区分退市/停牌：建区间时若 `end_date IS NULL` 且 code 有 `last_trade_date`（C1 判已退市）→ 以 `last_trade_date` 闭区间并 `note='已退市闭区间'`；无 `last_trade_date` → 进行中。
3. **叠加态唯一写法**：**一行一状态**，`status` 取最强警示（`*ST` 涵盖"退市+其他"），`note` 标记 `叠加风险警示:同时实施其他风险警示`（或具体）。**不分行**（分行致区间重叠难维护、且涨跌幅由 `*ST` 决定、简称亦 `*ST`，分行无增量）。
4. **249 万 baostock 行决策树**（不自动并入）：
   - A. gap 核验：每码 `coverage_rate = stock_st_history该码行数 / trade_calendar(2024-11-04~2026-10-30)交易日数`，阈值 **T1=0.95**。
   - B. `coverage_rate < T1` → 该码 legacy 不可靠（baostock 间歇留洞）→ 不并入，仅主脊重建；legacy 行标 `baostock_gap` 供审计。
   - C. `coverage_rate ≥ T1` → 比对 legacy `is_st=1` 日 vs 主脊区间，重叠率 `agreement ≥ T2=0.98` → legacy 佐证成立，存为 `basis='baostock_legacy'` 交叉校验列（**非 canonical**）；`< T2` → 入人工复核队列，不自动并入。
   - D. 主脊有 legacy 无 → 加；legacy 有 `is_st=1` 主脊无 → 入复核队列。
   - **结论：整表废弃重建（canonical 仅主脊）；baostock legacy 仅作 `basis='baostock_legacy'` 校验层，不进 canonical。**
5. **表外新增手续**：守门人分配《新增数据登记单》编号（DATA-0xx）→ 完成 SL-009 §6.2/§6.3 双线签字 → DE 单方可建表。本单只出口径。

**④ 动作归属**
- 守门人：分配 `stock_st_period` 登记单编号 + 双线签字（解锁 B 段条件②）。
- DE 单：按 G2 口径建表 + 按 G1 working spine 取数 + 执行 249 万 legacy 决策树（含 gap/agreement 核验）。
- 验收：枚举值集合与区间语义可被只读复跑校验；legacy 未自动并入 canonical。

---

## G3 · `st_at` 访问器与 unknown 落地边界

### 四段式裁定
**① 业界/实测证据**：补丁2 §4.3 伪代码；守卫须有具体埋点否则成口号（派单 G3-1）；unknown 拦截三选一后果差异大（派单 G3-2）；C1 在市性优先级须先定（派单 G3-3）。

**② 项目约束**：落 `src/data/`（非 `indicators/`，不触发 R4）；"unknown 不外推 normal" 铁律；与 C1 as-of 清单组合。

**③ 裁定结论**
1. **落点**：新建 `src/data/st_status.py`（data 层）。import 方：
   - `src/data/universe_etl.py`（构建 `universe_snapshot` 时调用）；
   - `src/data/storage.py`（物化 `stock_st_history` 日度缓存时展开区间）；
   - 评估/选股入口：具体埋点 = `universe_etl.stage_snapshot()` 生成每行后、写入前调用；及 backtest 信号生成前的 universe 过滤处。
   - **不 import**：`src/indicators/`（R4 无关）、`web/`（前端不直连）。
2. **拦截语义唯一答案**：**该票剔除（按 `code+date` 维度）+ 审计标注，不外延为 normal**。即 `st_at` 返回 `st_unknown` 时，该 `(code,date)` 不进入任何 ST 惩罚/豁免判定，`universe_snapshot` 该行 `st_status='st_unknown'` 且 `excluded_unknown=true`；同时写审计（`quality_ledger` `issue_type='st_unknown'` 或专用 `st_unknown_log`）。**不整期剔除、不整批拒跑**（二者过狠）。
3. **与 C1 组合优先级**：**先判在市性（C1，基于本地日线 `last_trade_date`/as-of 清单）→ 不在市整票排除；在市 → 再判 ST（`st_at`）→ ST/*ST 按策略处置、`st_unknown` 该票剔除+审计、`normal` 正常**。`universe_snapshot` 一行组成：`is_listed`(C1) + `st_status`(G3) + `excluded_unknown`(G3) + `excluded_delisted`(C1)。

**④ 动作归属**
- 开发：实现 `src/data/st_status.py` + 在 `universe_etl.stage_snapshot()` 与 backtest 过滤处埋点 + 未知审计落库。
- 验收：对 `st_unknown` 的 `(code,date)` 复跑，确认其不进入 ST 处置且落审计、不被当 normal。

---

## G4 · 收敛判据与改口纪律

### 四段式裁定
**① 业界/实测证据**：C2 在 22 分钟内三次改口（AR-003→004→005），根因=单次探测即定性、主脊未实测即写裁定（派单〇）。

**② 项目约束**：PM-025 已立证据门槛；派单要求定稿判据 + 封闭触发清单 + 版本效力表。

**③ 裁定结论**
1. **定稿判据**（全部满足=C2 定稿、不再改口）：
   - (a) 主脊源（CNINFO 或 working spine）有可复现探测留痕 + 四要素（代码/标题/时间/类目）确认；
   - (b) 五类公告正则经 **≥10 条真实公告**验证（CNINFO 可用时补；当前端点 500 → **此条未达**）；
   - (c) 沪市缺口有书面标注方案（G1 降级表已给）；
   - (d) `stock_st_period` 字典定稿（本单 G2）+ 守门人登记单编号已分配（待办）。
   → **当前：主脊四要素未确认（端点 500）、正则未验 ≥10 → C2 未定稿**，维持 AR-005 框架待 CNINFO 复测或 working spine 落地。
2. **允许改口唯一触发（封闭清单）**：
   - T1：主脊源实测失效（探针非 200/字段缺）且降级源亦失效；
   - T2：上游制度变化（交易所规则改版，如涨跌幅变更影响反推法）；
   - T3：新源出现且完成 SL-009 登记；
   - T4：PM/守门人 新派单要求重裁。
   - 开放式"我觉得/再测一次"**不触发**。
3. **证据门槛（接住 PM-025）**：结论为「源不可达→降级/停工」须 **≥2 不同源或 ≥2 不同时点**探测留痕；单次探测只能写「当前时点不可达·待复测」，**不得写"无源"**。本单 G1 三探针（2 端点均 500）已达门槛，故写"当前时点不可达·待复测"合规。
4. **版本效力三行表**：

| 回合 | C2 裁定 | 现行效力 |
|---|---|---|
| **AR-003** (13:40) | 无可靠源 → `st_unknown_for_history` 降级 + 守卫拦截 | **作废**（事实基础错：`stock_st_history` 非空、baostock 未死、有更好免费源）；保留留痕 |
| **AR-004** (13:48) | baostock isST 可达 → 填充 | **事实更正有效、源策略被吸收**：baostock 可达(间歇)存证保留；"baostock 作主填充"被 AR-005 多源主脊取代 |
| **AR-005** (14:02) | 巨潮 + 深市简称表建区间表 | **现行有效（主脊待实测）**：框架有效；CNINFO 主脊因本单 G1 实测 500 未落定，working spine 按 G1 降级表执行；待 CNINFO 复测或登记单完成即定稿 |

**④ 动作归属**
- PM：将本交付登记进 `00-任务闭环索引.md`（DS-AR-011 已交付待复核）；据 G1/G2/G3 派 DE/DEV 单（先查闭环索引防重复交办）。
- 守门人：分配 `stock_st_period` 登记单编号 + 双线签字。
- 验收：后续任何 C2 裁定须引用本 G4 版本效力表与触发清单，不得开放式改口。

---

## B 段解锁三条件状态表（§四）
| # | 条件 | 状态 | 说明 |
|---|---|---|---|
| 1 | C2 主脊源端点实测可用 | **部分（未完全闭合）** | CNINFO 三探针均 500 待复测；working spine 已给但未达"实测可用"判定 |
| 2 | `stock_st_period` 完成登记单 + 双线签字 | **未闭合** | 本单 G2 定稿口径，登记单待守门人分配 |
| 3 | C1 as-of 清单已产出 | **不在本单**（未闭合待查） | 属 de 单，非本单范围 |
→ **B 段闸门维持关闭**，三条件均未完全闭合。

## 遗留与风险
1. **CNINFO 端点 500 待复测**：working spine 为临时方案，沪市稀疏/缺失段须以 `st_unknown` 诚实标注，不得冒充已解决。
2. **沪市 2010~2024-11-04 历史 ST 缺口**：无免费带日期源，仅 baostock(稀疏)+日线反推(pre-2026-07-06 inferred)；该区间 ST 状态置信度低于深市。
3. **249 万 legacy 行**：须按 G2 决策树核验 gap/agreement 后方可定"校验层"结论，不得直接并入 canonical。
4. **五类公告正则未验 ≥10 条**：CNINFO 复测恢复前，正则草案不得宣称"已验证"。
5. **后续单禁令**：CNINFO 复测单须在"先取首页 cookie 再调 `fulltextSearch/full`"前提下执行；`stock_st_period` 建表单须等登记单+双线签字完成后方可开工（否则违反 SL-009）。

## 边界声明 + 依据链
- 纯文档裁定：未建表/未 ALTER/未取数/未写库/未改 `src`/`web`/`registry`/三本账正文、未判 gate/准入/恢复策略线/未动阈值。策略线暂停、S9 不可派、零族解锁、不予受理三项维持。
- 依据链：`派单-DS-AR-011-…md`、`交付-DS-AR-008-…md`(AR-003/004/005)、`00-任务闭环索引.md` #13/#21/#22、`05-台账.md` PM-025、生产库只读复跑 14:0x、`SL-009` §二组1/§5.3/§6.2~6.3、`SL-008` §四、`SL-012` §10.4、`DS-AR-009` §D2（真公告日，引用不改）、R4/R5/R7/R11/L23、AD-023/AD-025/AD-026、G1 三探针留痕（2026-11-09 14:10 GMT+8，2 端点均 HTTP 500）。
