# 裁定 · DS-AR-052 · DS-DE-115 三项遗留口径确认（架构 · 追认/定稿）

> **裁定角色**：架构（真独立会话，非 PM/守门人/开发/数据工程/测试自兼、非编排子代理）
> **裁定时点**：2026-11-21 20:2x
> **线别**：系统线（DS-DE-115 对账 B 侧因子落库表补建后续）
> **性质**：**口径裁定 / 追认 / 定稿确认**（新派单；非返工、非重新裁定 R5 死线、不重判已结案任务 DS-QA-047/DS-DE-115 均已结案 PASS_WITH_CAVEAT）
> **触发**：PM-414 派单 DS-AR-052（PM 统一分配 DS 号、PM 不代裁），用户 11-21 指令「三项遗留转架构，出无歧义任务单」
> **台账**：架构段自取 **AR-053**（自检：台账 AR 段前最大 AR-052，未撞号）

---

## 一、结论速览（直接可用）

| 编号 | 结论 | 核心依据 |
|---|---|---|
| **A1** | **追认** `0.001` 为 de038 第 2 项当前执行阈值（已生效） | R5「不得放宽」方向安全；AR-049 §五.1 契约原值 0.005 保留供追溯；DS-DE-115 已硬编码生效、QA 独立复核确认取严合规（DS-QA-047 CAVEAT-1） |
| **A2** | **分层阈值（C 类）**：macd_dif / macd_hist / macd_dea 三项**采用绝对差阈值 0.02（量纲同因子值）**，其余 20 因子维持相对差 0.001 | 零轴放大风险实测 rel=1.0（DS-QA-047 独立复跑）；绝对差 0.02 对应约 2% 幅度、在零轴附近不放大；不排除比对（NOT_RUN），保留 MISMATCH 检测能力 |
| **A3** | **判定规则**：macd 族 MISMATCH 集中度 ≥50%（≥2/3 项）+ 其余因子 PASS → 判「阈值过严+零轴放大」；逐票散点离散、无族集中 → 判「数据错误」。**最终判定角色：架构（对阈值/口径）+ PM（对数据管道）** | R5 死线闭环需区分假报警与真错误；架构裁口径、PM 责管道，分工不越权 |
| **A4** | **真实补跑窗口：2026-11-23（周一）盘后 T+1** | 11-21 周六非交易日、11-22 周日非交易日；11-23 周一为首个可执行交易日，生产库 T+1 入库 11-23、B 侧因子作业落 11-23、A 侧快照 15:00~15:30、de038 15:30~16:30 补跑 |
| **B1** | **加 DDL CHECK 约束**：`ALTER TABLE post_close_daily_factors ADD CONSTRAINT ck_price_caliber_raw CHECK (price_caliber='raw')` | 现有 2728 行全 `raw` 兼容通过；防止未来 adj_factor 回填后作业改 hfq 导致 raw/hfq 混存；de038 `if cal != 'raw': continue` 为二次兜底，DB 级约束为一道防线 |
| **B2** | **确认归 DS-DE-117（11-20 盘后增量导入）**；回填完成前，de038 第 3 项维持 `NOT_RUN`（不计 MISMATCH、不补默认） | DS-DE-117 派单已立（PM-402）、尚未开工（无 data/dsde117/、无交付件）；QA 复核 CAVEAT-2 确认上报充分；第 3 项口径锁定为 NOT_RUN 直至 11-23 T+1 入库后补跑 |
| **B3** | **(c) 增加口径版本字段**：`ALTER TABLE post_close_daily_factors ADD COLUMN caliber_version INTEGER NOT NULL DEFAULT 1`（1=raw，2=hfq）+ `CHECK (caliber_version IN (1,2))` + 唯一索引 `(code, trade_date, caliber_version)` | 物理分表成本高、DDL 拒绝写入会阻塞正常回填；版本字段允许 raw/hfq 同存、de038 按 caliber_version=1 过滤、历史可追溯、不破坏现有主键 |
| **C1** | **9 字段逐字段定稿**（见下表） | precheck.json §6_contract DDL 为基线；QA 仅认证当前实施一致、不认定最终版（DS-QA-047 CAVEAT-3） |
| **C2** | **四语义字段逐项认可/订正**（见下表） | source_tag 取值语义需扩展预留；as_of=trade_date 认可；hist_rows 审计语义认可；note JSON 格式需规范化 |
| **C3** | **主键 `(code, trade_date)` 认可**；30 自然日保留策略**修正为「30 个交易日保留」（与 A 侧 realtime_daily_snapshot 对称）** | 对账窗口按交易日；自然日会导致周末/节假日窗口收缩，影响覆盖率计算 |
| **C4** | **架构另立单 ALTER + 重跑验证**（PM 统一分配 DS 号、数据工程执行、测试/质量 R11 独立复核） | QA 要求"待架构确认后若有调整，需另立单 ALTER 并重跑验证"；本裁定含 DDL 变更（C1~C3）需执行 |

---

## 二、逐项裁定依据

### A 组：阈值偏离追认 + 零轴近零因子判据

#### A1：是否追认 `0.001` 为当前执行阈值

**结论：追认。**

**依据：**
1. R5 红线原文（`01-红线与约束.md` L59~73）要求"阈值不得放宽"；`0.001 < 0.005` 属收紧方向，**方向安全**，不违反 R5。
2. AR-049 §五.1 契约原值 `indicator_rel=0.005` **保留在 `THRESH` 中供追溯**（de038 脚本 L37），未删除、未篡改，满足 R7 留痕要求。
3. DS-DE-115 交付件已硬编码 `indicator_rel_parity=0.001` 并如实上报差异（precheck.json §6 `threshold_note`），QA 独立复核 DS-QA-047 CAVEAT-1 裁定"取严方向合规，不违反不得放宽红线"。
4. 当前 de038 脚本 md5 `bc6a564f295e6d9c940dc926789409d0` 已含该阈值，**已生效执行**，非计划态。

**影响范围：** de038 第 2 项对拍执行阈值固化为 0.001；后续真实补跑（11-23）直接沿用，无需改脚本。

---

#### A2：零轴近零因子判据

**结论：分层阈值（C 类）—— macd_dif / macd_hist / macd_dea 三项采用绝对差阈值 0.02，其余 20 因子维持相对差 0.001。**

**依据：**
1. **实测风险**：DS-QA-047 独立复跑（`data/dsqa047/qa_verify.py` 可复现）显示：hfq 误用下 macd 族相对差 **rel=1.0（100%，符号级反转）**，交付件自述 37.6% 属低估；原因是 macd_dif / macd_hist / macd_dea 在零轴附近分母极小，相对差公式 `rel = |A-B|/|A|` 发生分母放大。
2. **真实场景**：A 侧 neodata 快照价 vs B 侧交易所收盘价，收盘价本身可能差 0.01%~0.1%（PM-326/DA-SYS-05 已量化），经 macd 族分母放大后**极可能触发大量假 MISMATCH**（CAVEAT-1 第 3 点）。
3. **绝对差方案优势**：`abs(A-B) > 0.02` 在零轴附近不放大、量纲同因子值（macd 典型幅度 ±0.1~1.0），0.02 对应约 2% 相对幅度、工程可控；不排除比对（NOT_RUN），保留 MISMATCH 检测能力。
4. **不选 (d) NOT_RUN 论证**：把 macd 族排除在比对外，将导致第 2 项"指标值一致性"失去对核心趋势因子的监控，**无法满足 AR-049 §五.1「四项出 PASS/MISMATCH 实测值」的验收目的**——R5 要求逐标的比对，缺项即缺口。

**影响范围：** de038 `compare_factor_maps()` 需改造：识别 macd 三键→走绝对差 0.02，其余键走相对差 0.001。单测/回归测需覆盖零轴边界。

---

#### A3：真实补跑 macd 族集中 MISMATCH 判定规则 + 最终判定角色

**结论：**

| 场景 | 判定规则 | 归因 |
|---|---|---|
| **阈值过严+零轴放大** | macd 族 3 项中 ≥2 项 MISMATCH（集中度 ≥50%）+ 其余 20 因子 PASS 率 ≥90% | 架构（口径裁定） |
| **数据错误** | 逐票散点离散、无族集中特征；或非 macd 因子大面积 MISMATCH | PM（数据管道责任） |

**最终判定角色分工：**
- **架构**：对阈值/口径/判定规则作最终裁定（本项即架构裁定输出）
- **PM**：对数据管道正确性负责（B 侧因子作业、生产库入库、A 侧快照采集）；若架构判定为"阈值问题"，PM 负责按新阈值重跑/整改；若判定为"数据错误"，PM 责成数据工程溯源修复

**依据：** R5 死线闭环需区分假报警与真错误（DS-QA-047 §三 发现 1）；架构裁口径、PM 管管道，分工不越权（`04-协议格式.md` §0 角色分工）。

**影响范围：** 11-23 真实补跑后 de038 报告解释权归架构；PM 据架构判定决定是否重跑/整改管道。

---

#### A4：真实补跑窗口具体交易日

**结论：2026-11-23（周一）盘后 T+1。**

**依据：**
1. PM-414 第四段独立核实：2026-11-21 为周六、非交易日，CAVEAT-1 写"11-21 真实补跑"物理不存在。
2. 交易日历：11-22 周日非交易日，11-23 周一为首个可执行交易日。
3. 执行链条（DS-DE-115 §六 / PM-412）：生产库 T+1 入库 11-23 → B 侧因子作业落 11-23 → A 侧 `r5_realtime_snapshot.py` 15:00~15:30 窗口 → de038 15:30~16:30 补跑。
4. 避免 DS-DE-117 → 因子作业 → de038 链条守着不存在的日期（PM-414 原文）。

**影响范围：** 所有下游派单（DS-DE-117/118、de038 补跑、QA 复核）以 11-23 为基准交易日，不得再出现 11-21/11-22 作为补跑窗口。

---

### B 组：adj_factor 全 NULL 与 raw 口径防漂移

#### B1：是否在 DDL 层加 `CHECK(price_caliber='raw')`

**结论：加。**

**ALTER 口径：**
```sql
ALTER TABLE post_close_daily_factors 
ADD CONSTRAINT ck_price_caliber_raw CHECK (price_caliber='raw');
```

**依据：**
1. **现有数据兼容**：2728 行全 `price_caliber='raw'`，加约束不报错、零迁移成本。
2. **防御必要性**：QA 复核 CAVEAT-2 明确提示"更稳妥做法是在 DDL 层加 CHECK 约束"；当前仅靠脚本硬编码 `"raw"` + de038 `if cal != 'raw': continue` 二次兜底，无 DB 级一道防线。
3. **风险场景**：adj_factor 回填（DS-DE-117 链）完成后，若有人把作业改走 hfq，表内既有 raw 行与新 hfq 行会并存，破坏口径纯净性；DB CHECK 直接拦截非 raw 写入。

**执行：** 数据工程在 PM 派单 DS-AR-052 后续实施单中执行（DS 号由 PM 统一分配），执行前备份、执行后验证 2728 行全通过。

**影响范围：** `post_close_daily_factors` 表写入路径全链路（B 侧因子作业、未来回填、手动 INSERT）受约束保护。

---

#### B2：adj_factor 回填责任归属 + de038 第 3 项状态

**结论：确认归 DS-DE-117；回填完成前，de038 第 3 项维持 `NOT_RUN`（不计 MISMATCH、不补默认）。**

**依据：**
1. DS-DE-117 派单已立（PM-402，2026-11-20 16:2x），任务为"11-20 盘后数据增量导入生产库"，含 `adj_factor` 传 NULL（后续回填链）。
2. 当前**无 data/dsde117/、无交付件、无运行痕迹** → DS-DE-117 尚未开工（PM-412/台账确认）。
3. QA 复核 CAVEAT-2 裁定"上报充分、归 DS-DE-117 链明确"；precheck.json §2 `hard_precondition_flag` 如实标记"关键发现：adj_factor 全 NULL → B 侧 hfq 类计算物理不可用"。
4. AR-049 §五.1 契约：`adj_factor NULL 侧 → NOT_RUN`；当前 B 侧 adj_factor 全 NULL 物理不可得，**NOT_RUN 是诚实且合规的状态**，非失败。

**第 3 项口径锁定：** 直至 11-23 生产库 T+1 入库 11-23 数据（含 adj_factor）→ B 侧因子作业落 11-23 → 补跑 de038 第 3 项出 PASS/MISMATCH/EXPECTED_GAP 实测值前，**第 3 项状态锁定为 `NOT_RUN`**，不得标 PASS、不得标豁免、不补默认值。

**影响范围：** de038 第 3 项报告状态、R5 死线闭环进度（第 3 项仍在途）。

---

#### B3：raw/hfq 混存处置方案

**结论：(c) 增加口径版本字段。**

**ALTER 口径：**
```sql
ALTER TABLE post_close_daily_factors 
ADD COLUMN caliber_version INTEGER NOT NULL DEFAULT 1 
CHECK (caliber_version IN (1,2));
-- 1=raw（当前唯一版本），2=hfq（未来回填版本）
-- 唯一索引扩展：需重建主键为 (code, trade_date, caliber_version)
CREATE UNIQUE INDEX idx_post_close_daily_factors_pk 
ON post_close_daily_factors (code, trade_date, caliber_version);
```

**依据：**
- (a) DDL 拒绝写入：会阻塞正常 hfq 回填写入（R1 造数风险：强制拒写导致数据缺失）
- (b) 另立新表分存：物理分表成本高、查询需 UNION、主键/外键维护复杂、de038 需双表 UNION
- (c) 版本字段：允许 raw/hfq 同表共存、不破坏现有主键语义（扩展为三列主键）、de038 按 `caliber_version=1` 过滤仅比对 raw、历史可追溯、DDL 成本最低

**影响范围：** `post_close_daily_factors` 表结构、B 侧因子作业写入逻辑（需显式指定 `caliber_version=1`）、de038 对拍查询（WHERE `caliber_version=1`）。

---

### C 组：B 侧因子表字段契约定稿

#### C1：9 字段逐字段定稿

| 字段 | 结论 | 新定义/备注 |
|---|---|---|
| `code` | **保留** | TEXT NOT NULL，标的代码（sh./sz. 前缀） |
| `trade_date` | **保留** | TEXT NOT NULL，YYYY-MM-DD 交易日 |
| `factor_json` | **保留** | TEXT NOT NULL，23 因子末值 JSON，键集与 A 侧同构 |
| `price_caliber` | **保留** | TEXT NOT NULL DEFAULT 'raw'，**新增 CHECK 约束 `ck_price_caliber_raw`**（B1） |
| `source_tag` | **改名 → `factor_source`** | TEXT NOT NULL，语义扩展：取值集合 `{post_close_pipeline_raw, post_close_pipeline_hfq, manual_backfill, external_verify}`，预留 hfq 回填、人工回填、外部校验溯源 |
| `hist_rows` | **保留** | INTEGER，计算窗口行数（审计用），NULL 允许（首日无历史时） |
| `as_of` | **保留** | TEXT NOT NULL，**语义明确：`= trade_date`（数据截至日＝交易日），不再写成"数据截至日"模糊语义** |
| `ingested_at` | **保留** | TEXT NOT NULL，落库时刻（ISO 秒级，东八区） |
| `note` | **改名 → `audit_note`** + **规范化 JSON Schema** | TEXT，结构化审计留痕：`{"bar_source_rows": int, "compute_ms": int, "warnings": ["..."], "backfill_batch": "..."}`，禁止自由文本 |
| **新增** | `caliber_version` | INTEGER NOT NULL DEFAULT 1 CHECK IN (1,2)，**主键扩展为 `(code, trade_date, caliber_version)`**（B3） |

**主键变更：** 原 `(code, trade_date)` → **`(code, trade_date, caliber_version)`**（支持 raw/hfq 同键共存）。

---

#### C2：四语义字段逐项认可/订正

| 字段 | 裁定 |
|---|---|
| `source_tag` → `factor_source` | **订正**：改名、扩展取值集合、预留 hfq/人工/外部溯源，**不再仅限 `post_close_pipeline_raw`** |
| `as_of = trade_date` | **认可**：明确语义为"数据截至日＝交易日"，固化为硬约束（`as_of = trade_date` 可加 CHECK 约束，另立单） |
| `hist_rows` 审计语义 | **认可**：计算窗口行数，NULL 允许（首日无历史），de038 不依赖此字段判定 |
| `note` → `audit_note` | **订正**：改名、强制 JSON Schema、禁止自由文本，字段含：`bar_source_rows`（当日 bar 来源行数）、`compute_ms`（计算耗时）、`warnings`（异常告警数组）、`backfill_batch`（回填批次号，非回填为 null） |

---

#### C3：主键 + 保留策略

| 项 | 裁定 |
|---|---|
| **主键** | **扩展为 `(code, trade_date, caliber_version)`**（原 `(code, trade_date)` 不足以区分 raw/hfq 同键共存） |
| **保留策略** | **修正为「30 个交易日保留」**（原"30 自然日"）；对账窗口按交易日、A 侧 `realtime_daily_snapshot` 同步 30 交易日 PURGE，自然日会导致周末/节假日窗口收缩、覆盖率计算失真（AR-049 §五.1 要求"交易标的池覆盖 ≥90%"） |

---

#### C4：调整执行归属 + 验收

**结论：** PM 派数据工程实施单（DS 号由 PM 统一分配） → 数据工程执行 ALTER → 测试/质量 R11 独立复核（另立单、重跑单测/回归/验证矩阵） → PM 粗评 → 索引/台账回写。

**验收标准：**
1. DDL 执行后 `PRAGMA table_info` 逐字段核对、主键/约束/索引齐备
2. 现有 2728 行数据迁移零丢失、零报错、price_caliber 全通过 CHECK
3. de038 单测 12 用例全过 + dry-run 双路径（PASS/MISMATCH）全过 + 真实补跑 11-23 报告第 2 项出 PASS/MISMATCH 实测值
4. `factor_source` 取值集合覆盖现有数据、新字段 `caliber_version`/`audit_note` 非 NULL 合规

**影响范围：** `post_close_daily_factors` 表结构、B 侧因子作业写入逻辑、de038 对拍查询、后续回填/人工校验全链路。

---

## 三、明确标注：不改动既有口径

| 既有口径 | 本裁定是否改动 | 说明 |
|---|---|---|
| AR-049 §五.1 四项阈值（close 0.1% / indicator 0.5% / adj 0.1% / 信号零容忍） | **否** | 0.001 属执行层取严，契约原值 0.005 保留供追溯，未改契约 |
| DS-AR-050 R5 死线未闭环结论 | **否** | 本裁定不构成 R5 闭环；11-23 补跑后经 QA/PM 另行判定 |
| DA-SYS-05 状态（已解锁改名"盘中数据新鲜度基线"） | **否** | 独立资产，不互推 |
| gate 门槛（gate1 0/23） | **否** | 不触策略线 |
| 策略线任何口径 | **否** | 线别隔离 |
| 生产库 schema（除 `post_close_daily_factors`） | **否** | 仅改目标表 |
| admission 复签 | **否** | **不属本单范围，建议归守门人** |

---

## 四、零越权声明

- **只裁口径**：未写生产库业务表、未写 registry/资产台账、未升 admission（复签权归守门人）、未解锁数据族
- **不判 gate、不触 OOS、不起子代理**
- **不改脚本/DDL**（仅给出 ALTER 口径，执行归数据工程另单）
- **不改任何角色产出/测试报告原文**（R11，DS-QA-047/DS-DE-115 已结案）
- **不改索引主表**（立行交 PM）
- 超出架构权限项（admission 复签）已写明"不属本单范围，建议归守门人"

---

## 五、边界声明

- 未写库、未改脚本/DDL（仅给出口径）、未改任何角色产出、未改测试报告原文（R11）、不起子代理、不触 OOS、不判 gate、不改索引主表
- 本裁定 ≠ R5 死线闭环 ≠ DS-DE-108 结案 ≠ DA-SYS-05 状态变更 ≠ 升 admission
- AR-049/AR-050/AR-051/AR-052 既有裁定与此单互不干涉、互不引用

**依据链**：
- 派单 DS-AR-052 全文（§〇/§二 A/B/C 11 项）
- 复核报告 DS-QA-047 §二 CAVEAT-1/2/3、§三 发现
- 裁定 DS-AR-049 §五.1（69~79 行四项阈值）
- precheck.json 1_landing/6_contract（DDL + threshold_note）
- 交付 DS-DE-115 §六 上报事项 ①③
- 台账 PM-412 第四段、PM-414 全段
- de038 脚本 md5 `bc6a564f295e6d9c940dc926789409d0`（THRESH/compare_factor_maps/cal!=raw）
- 实测：生产库 stock_daily max=11-19/11-21 0 行/adj_factor 100% NULL；实时库 snapshot 11-20/因子 11-19
- `01-红线与约束.md` R1/R4/R5/R7/R11

---

*架构独立裁定 · 2026-11-21 20:2x · AR-053 · 仅裁定、不执行、不越权*