# 裁定 · DS-AR-053 · DS-AR-052 裁定两处存疑点澄清（架构 · 系统线）

> **裁定角色**：架构（真独立会话，非子代理、非 PM 代笔）
> **裁定时点**：2026-11-21 21:1x
> **线别**：系统线（DS-DE-115 对账 B 侧因子落库表补建后续）
> **性质**：**补充澄清**（不是新裁定、不是返工、不重新裁定 R5 死线、不派改表施工单）。**只回答 §一 Q1/Q2 各 5 个子项**，别的不答不派。
> **触发**：PM-418 对 DS-AR-052 裁定的实质审核保留（索引 #318 标注"不作采纳放行"）；用户 11-21 指令"先请架构补一份简短澄清，只需要回答两件事"。
> **台账**：架构段自取 **AR-054**（自检：台账 AR 段前最大 AR-053，未撞号；AR-053 已被 SL-AR-021 裁定占用）。

---

## 一、结论速览（直接可用）

### Q1 · B1 vs B3 二选一

| 编号 | 结论 | 一句话依据 |
|---|---|---|
| **Q1-1 选路** | **(乙) 版本共存**（放弃 B1 CHECK、保留 B3 caliber_version） | adj_factor 必然回填 → hfq 口径未来可用；B3 已含防漂移防线（de038 `caliber_version=1` 过滤）；B1 单 raw 锁死会阻塞 hfq 回填 |
| **Q1-2 最终 DDL** | **仅 3 条 ALTER**（加 caliber_version + 改名两列 + 加唯一索引 + 加 CHECK）；**不加 B1 的 ck_price_caliber_raw** | 见 §二 Q1-2；SQLite `ALTER TABLE ADD CONSTRAINT` 不支持 CHECK（schema rebuild 才能加），改用 `caliber_version` + de038 双重防线 |
| **Q1-3 字段表改哪行** | `source_tag` → `factor_source`（改名）；`note` → `audit_note`（改名）；**新增 `caliber_version`**（第 10 字段）；`price_caliber` 保留；`as_of`/`hist_rows`/`code`/`trade_date`/`factor_json`/`ingested_at` 保留 | 完整 10 字段表见 §二 Q1-3 |
| **Q1-4 主键定稿** | **`(code, trade_date, caliber_version)` 唯一索引**（原 PK 语义保留、通过 UNIQUE INDEX 实现，不重建表） | SQLite 不能 ALTER PRIMARY KEY；唯一索引等价实现 |
| **Q1-5 影响范围** | B2 维持 NOT_RUN（adj_factor 11-20 全 NULL 事实不变）；de038 过滤条件从 `price_caliber='raw'` **扩展为** `price_caliber='raw' AND caliber_version=1`；2728 行历史数据**零迁移**（UPDATE caliber_version=1 一次即可） | 见 §二 Q1-5 |

### Q2 · macd 绝对差 0.02 是否构成放宽

| 编号 | 结论 | 一句话依据 |
|---|---|---|
| **Q2-1 定性** | **是。绝对差 0.02 构成对 R5「不得放宽」的实质放宽。** | macd=0.1 时等效 20%、macd=0.5 时等效 4%、macd=1.0 时等效 2%；契约 0.5%、执行 0.1%，0.02 在典型 macd 幅度下均宽于两者 |
| **Q2-2 论证** | **承认放宽 + 撤回 A2 绝对差方案** | R5 红线"阈值不得放宽"无例外条款；0.02 量纲/基准均不同于契约相对差；不得以"数值稳定性"为名突破红线 |
| **Q2-3 可执行边界** | **撤回绝对差 0.02；macd 三项统一改用「相对差 0.001 + 分母下限保护 1e-6」**（与现行 `indicator_rel_parity=0.001` 一致，不构成放宽） | 分母保护是数值稳定性必需、不是放宽：den<1e-6 时 den 取 1e-6、等效 rel 阈值=1e-6/1e-6=1.0，与现行 `compare_factor_maps` L119 行为一致 |
| **Q2-4 与 §三 对齐** | DS-AR-052 §三 应改文字见下方"应改文字"；撤回 A2 绝对差后 §三 声明"未改四项阈值"恢复准确 | 见 §二 Q2-4 |
| **Q2-5 A3 联动** | 撤回绝对差 0.02 后，A3 原"阈值过严+零轴放大"归因**不再成立**；改为：macd 集中 MISMATCH → 直接判"数据/口径错误"（快照价 vs 收盘价差异、或 hfq 误用），归 PM 责成数据工程溯源 | 见 §二 Q2-5 |

---

## 二、逐项裁定依据

### Q1 · B1 vs B3 二选一，定稿字段表随之怎么改

#### Q1-1 明确选路：**(乙) 版本共存**

**结论：选 (乙)。放弃 B1 的 `CHECK (price_caliber='raw')` 约束，保留并强化 B3 的 `caliber_version` 字段机制。**

**依据：**
1. **B1 与 B3 互斥**（PM-418 审核保留原文）：B1 CHECK 锁死 `price_caliber='raw'`，意味着表内永远只有 raw 数据；B3 `caliber_version` 机制的前提是允许 raw/hfq 同表共存，用版本号区分。两者同时生效即 B3 失效（写不进 hfq）。
2. **未来 hfq 口径必然启用**：DS-DE-117 已于 11-21 20:54 交付，生产库 `stock_daily` 已开始增量入库；`adj_factor` 回填属后续增强链（AR-052 B2 确认）。adj_factor 一旦完整回填，B 侧 hfq 因子计算物理可用——若 B1 CHECK 锁死 raw，届时要么改表去 CHECK、要么另立新表，都增加未来成本。
3. **B3 自带防漂移双重防线**：① `price_caliber` 列字段级固化（作业硬编码 `"raw"`）；② de038 对拍过滤条件 `WHERE caliber_version=1`（AR-052 §A2 已实现 `if cal != "raw": continue`，扩展为双条件后仍生效）。DB CHECK 只是第三道防线，非必需。
4. **工程成本最低**：B3 仅需 `ADD COLUMN` + `CREATE UNIQUE INDEX`，SQLite 支持；B1 CHECK 需要 schema rebuild（SQLite `ALTER TABLE ADD CONSTRAINT` 不支持 CHECK，需新建表→迁移→改名，成本高）。

---

#### Q1-2 最终 DDL 全文

**仅 3 条 ALTER + 1 条索引 + 1 条 CHECK（不执行 B1 的 ck_price_caliber_raw）：**

```sql
-- 1. 加 caliber_version 字段（第 10 列，B3）
ALTER TABLE post_close_daily_factors
    ADD COLUMN caliber_version INTEGER NOT NULL DEFAULT 1;

-- 2. 改名 source_tag → factor_source（SQLite 3.25+ 支持 RENAME COLUMN）
ALTER TABLE post_close_daily_factors
    RENAME COLUMN source_tag TO factor_source;

-- 3. 改名 note → audit_note
ALTER TABLE post_close_daily_factors
    RENAME COLUMN note TO audit_note;

-- 4. 唯一索引（等价实现新主键，不重建表）
CREATE UNIQUE INDEX IF NOT EXISTS ux_post_close_daily_factors_pk
    ON post_close_daily_factors (code, trade_date, caliber_version);

-- 5. CHECK 约束（SQLite ALTER ADD CONSTRAINT 不支持 CHECK，需在作业脚本层断言 + 未来 schema rebuild 时统一加）
--    作业脚本层断言（写入时强制）：
--        assert price_caliber == 'raw' and caliber_version == 1, \
--            f"only raw v1 supported: got {price_caliber}/{caliber_version}"
--    未来 schema rebuild 时同步加：
--        CHECK (price_caliber IN ('raw','hfq')) 
--        CHECK (caliber_version IN (1,2))
--        CHECK (factor_source IN ('post_close_pipeline_raw','post_close_pipeline_hfq',
--                                  'manual_backfill','external_verify'))
```

**不执行的 DDL：**
```sql
-- ❌ B1 原 CHECK（本裁定撤回）
-- ALTER TABLE post_close_daily_factors
--     ADD CONSTRAINT ck_price_caliber_raw CHECK (price_caliber='raw');
```

**SQLite 版本兼容性自证：** RENAME COLUMN 需 SQLite ≥ 3.25（2018-09-15 发布）；生产环境 SQLite 通常 ≥ 3.35（2021-03-12），兼容无忧。

---

#### Q1-3 C1 定稿字段表（逐字段）

**裁定 DS-AR-052 §一 C1 原表 9 字段 → 定稿 10 字段：**

| 序 | 字段名 | 类型/约束 | 来源 | 变更类型 | 语义/说明 |
|---|---|---|---|---|---|
| 1 | `code` | TEXT NOT NULL | 原 C1 #1 | **保留** | 标的代码（sh./sz. 前缀） |
| 2 | `trade_date` | TEXT NOT NULL | 原 C1 #2 | **保留** | YYYY-MM-DD 交易日 |
| 3 | `factor_json` | TEXT NOT NULL | 原 C1 #3 | **保留** | 23 因子末值 JSON，键集与 A 侧同构 |
| 4 | `price_caliber` | TEXT NOT NULL DEFAULT 'raw' | 原 C1 #4 | **保留**（**不加 B1 CHECK**） | 口径标记，取值 'raw' 或未来 'hfq'；作业脚本断言 + de038 过滤兜底 |
| 5 | `factor_source` | TEXT NOT NULL | 原 C1 #5 `source_tag` | **改名** | 数据来源，取值集合 `{post_close_pipeline_raw, post_close_pipeline_hfq, manual_backfill, external_verify}`；当前 2728 行全 `post_close_pipeline_raw` |
| 6 | `hist_rows` | INTEGER | 原 C1 #6 | **保留** | 计算窗口行数（审计用），NULL 允许（首日无历史） |
| 7 | `as_of` | TEXT NOT NULL | 原 C1 #7 | **保留**（**语义硬约束 `= trade_date`**） | 数据截至日＝交易日，不再模糊表述 |
| 8 | `ingested_at` | TEXT NOT NULL | 原 C1 #8 | **保留** | 落库时刻（ISO 秒级、东八区） |
| 9 | `audit_note` | TEXT | 原 C1 #9 `note` | **改名**（**JSON Schema 规范化**） | 结构化审计留痕：`{"bar_source_rows": int, "compute_ms": int, "warnings": ["..."], "backfill_batch": "..."}`，禁自由文本 |
| 10 | `caliber_version` | INTEGER NOT NULL DEFAULT 1 | **新增**（B3） | **新增** | 口径版本号：1=raw、2=hfq（未来）；`CHECK IN (1,2)` 在 schema rebuild 时加 |

**主键变更：** 原 PK `(code, trade_date)` 语义保留，**通过唯一索引 `ux_post_close_daily_factors_pk (code, trade_date, caliber_version)` 实现**（不重建表）。

---

#### Q1-4 C3 主键随之定稿

**结论：最终唯一索引 = `(code, trade_date, caliber_version)`。**

**依据：**
- 原 PK `(code, trade_date)` 语义保留（同标的同日同版本唯一），通过 UNIQUE INDEX 实现
- SQLite 不支持 `ALTER TABLE DROP PRIMARY KEY` / `ADD PRIMARY KEY`，重建表成本高、2728 行迁移风险
- 唯一索引 `ux_post_close_daily_factors_pk` 等价实现"三列联合唯一"，de038/作业 UPSERT 语义不变
- 现有 PK（隐式 rowid 表 + PRIMARY KEY 声明）保留不动，历史 2728 行零迁移

---

#### Q1-5 影响范围

| 项 | 结论 |
|---|---|
| **B2（adj_factor 回填完成前第 3 项锁 NOT_RUN）** | **维持 AR-052 B2 结论不变**：adj_factor 11-20 全 NULL 物理事实不变（实测确认），DS-DE-117 后续增强链负责回填，第 3 项在回填完成前锁定 `NOT_RUN` |
| **de038 过滤条件** | 从单条件 `WHERE price_caliber='raw'` **扩展为双条件** `WHERE price_caliber='raw' AND caliber_version=1`；de038 脚本改造归 PM 派单数据工程执行（本澄清不派施工单） |
| **2728 行历史数据** | **零迁移**：`UPDATE post_close_daily_factors SET caliber_version=1 WHERE caliber_version IS NULL OR caliber_version=1`（幂等，全表一次执行）；`factor_source=source_tag`（RENAME COLUMN 自动同步）、`audit_note=note`（RENAME COLUMN 自动同步） |

---

### Q2 · macd 绝对差 0.02 是否构成放宽

#### Q2-1 定性：**是，构成对 R5「不得放宽」的实质放宽。**

---

#### Q2-2 论证

**依据（承认放宽，撤回绝对差方案）：**

1. **数值换算（按 DS-AR-052 A2 自述 macd 典型幅度 ±0.1~1.0）：**
   - macd=0.1：0.02 / 0.1 = **等效相对差 20%**，是契约 0.5% 的 40 倍、执行 0.1% 的 200 倍
   - macd=0.5：0.02 / 0.5 = **等效相对差 4%**，是契约 0.5% 的 8 倍、执行 0.1% 的 40 倍
   - macd=1.0：0.02 / 1.0 = **等效相对差 2%**，是契约 0.5% 的 4 倍、执行 0.1% 的 20 倍
2. **量纲/基准均不同**：R5 契约 `indicator_rel=0.5%` 是**相对差**（`|A-B|/|A|`）；A2 提出的 0.02 是**绝对差**（`|A-B|`）。两者不可直接比较，但按 macd 典型值换算后 0.02 绝对差在所有典型场景下均宽于契约相对差。
3. **R5 红线无例外条款**：`01-红线与约束.md` R5（L59~73）原文"阈值不得放宽"，无"数值稳定性可豁免""零轴近零因子可豁免"等例外。DS-QA-047 CAVEAT-1 第 3 点提示的"零轴放大风险"是**技术难题**，但**不能以技术难题为由突破红线**。
4. **撤回 A2 绝对差方案，恢复统一相对差 0.001**：与 DS-DE-115 已硬编码的 `indicator_rel_parity=0.001` 一致（de038 脚本 L38），零成本撤回。

---

#### Q2-3 可执行边界（阈值表）

**结论：撤回 A2 绝对差 0.02；macd 三项统一改用「相对差 0.001 + 分母下限保护 1e-6」。**

**阈值表（可直接抄进 `scripts/de038_parity_check.py` 的 `THRESH` 字典）：**

```python
THRESH = {
    # R5 契约原值（AR-049 §五.1，保留供追溯）
    "close_price_rel": 0.001,       # 0.1%
    "indicator_rel": 0.005,         # 0.5%（契约，未启用）
    "adj_factor_rel": 0.001,        # 0.1%
    # 信号不一致：零容忍
    "row_coverage_min": 0.95,
    
    # 第 2 项执行阈值（DS-DE-115 取严，AR-053 澄清：所有因子统一，不豁免 macd）
    "indicator_rel_parity": 0.001,  # 0.1%（唯一执行阈值，所有 23 因子统一）
    "denominator_floor": 1e-6,      # 分母下限保护（数值稳定性，非放宽）
}
```

**判据写法（`compare_factor_maps` 函数逻辑）：**
```python
den = abs(avf) if abs(avf) > 1e-6 else 1e-6
rel = abs(avf - bvf) / den
if rel > 0.001:  # indicator_rel_parity
    mismatch += 1
```

**等效相对差上限（可核判据）：**
- macd=1.0：den=1.0，判据 rel=|A-B|/1.0 > 0.001 → 等效相对差 **0.1%**（与契约执行一致）
- macd=0.5：den=0.5，判据 rel=|A-B|/0.5 > 0.001 → 等效相对差 **0.1%**（与契约执行一致）
- macd=0.1：den=0.1，判据 rel=|A-B|/0.1 > 0.001 → 等效相对差 **0.1%**（与契约执行一致）
- macd=1e-7（极端零轴）：den=1e-6，判据 rel=|A-B|/1e-6 > 0.001 → 等效绝对差 **1e-9**（分母保护，非放宽）

**关键论断：分母下限保护 1e-6 不构成放宽**——所有 |因子值| ≥ 1e-6 的场景下，判据完全等同于相对差 0.001；仅在 |因子值| < 1e-6 的极端零轴场景下触发保护（den 取 1e-6 而非 1e-12），此时等效绝对差阈值 1e-9 远严于契约 0.5% 相对差对应的任何绝对差，**是数值稳定性必需、不是放宽**。

---

#### Q2-4 与 §三 声明对齐（应改文字）

**结论：DS-AR-052 §三 声明"未改四项阈值"撤回 A2 绝对差后恢复准确；§一 A2 表格中"绝对差 0.02"相关文字应改。**

**应改文字（不改 DS-AR-052 原文，本裁定追加更正注记；后续引用以本澄清为准）：**

| 位置 | 原文 | 应改为 |
|---|---|---|
| DS-AR-052 §一 A2 表格"结论"列 | "分层阈值（C 类）—— macd_dif / macd_hist / macd_dea 三项采用绝对差阈值 0.02，其余 20 因子维持相对差 0.001" | "所有 23 因子统一采用**相对差 0.001 + 分母下限保护 1e-6**（AR-053 澄清撤回绝对差 0.02 方案）" |
| DS-AR-052 §一 A2 表格"核心依据"列 | "零轴放大实测 rel=1.0、绝对差不放大、保留 MISMATCH 检测、不排除比对" | "分母下限保护 1e-6 为数值稳定性必需（den<1e-6 时 den 取 1e-6），所有 \|因子值\|≥1e-6 场景下判据等同相对差 0.001，不构成放宽（AR-053 Q2-3 论证）" |
| DS-AR-052 §一 A2 表格"依据"列 | "零轴放大实测 rel=1.0、绝对差不放大、保留 MISMATCH 检测、不排除比对" | "绝对差 0.02 经 AR-053 Q2-1/Q2-2 复核**构成 R5 放宽**，已撤回；改用分母下限保护" |
| DS-AR-052 §三"未动：R5 四项阈值…" | "未动：R5 四项阈值、`src/indicators/` 任何指标定义、生产库 schema、gate 门槛、策略线任何口径" | 原文准确，**无需改动**（撤回绝对差 0.02 后，AR-052 未改四项阈值恢复真实） |

---

#### Q2-5 与 A3 联动

**结论：撤回绝对差 0.02 后，A3 原"阈值过严+零轴放大"归因不再成立；改为"数据/口径错误"直接归因。**

**调整后判定规则：**

| 场景 | 调整前（A2 绝对差 0.02 时） | 调整后（撤回后，相对差 0.001 统一） |
|---|---|---|
| macd 族 3 项中 ≥2 项 MISMATCH（集中度 ≥50%）+ 其余 20 因子 PASS 率 ≥90% | 判"阈值过严+零轴放大"，归架构（口径裁定） | **判"数据/口径错误"**：快照价 vs 收盘价差异放大（0.01%~0.1% 价格差经 macd 计算 → 因子差异 >0.1%）、或 hfq 误用（虽有 `price_caliber` 防线但仍可能数据污染）；归 **PM 责成数据工程溯源** |
| 逐票散点离散、无族集中特征；或非 macd 因子大面积 MISMATCH | 判"数据错误"，归 PM | **维持**：判"数据错误"，归 PM |

**最终判定角色：**
- **PM**：对所有真实补跑 MISMATCH 负责归因（含 macd 集中 MISMATCH）；若涉及口径疑问（如 hfq 误用、price_caliber 标注错误），上报架构裁口径
- **架构**：仅对阈值/口径/判定规则本身作最终裁定（本澄清已完成）；不对真实补跑数据问题作判定

**影响范围：** 11-23 真实补跑后，若 macd 族集中 MISMATCH，PM 直接责成数据工程溯源（不再走架构"阈值过严"归因路径）；架构仅在第 2 项整体判定规则需调整时介入。

---

## 三、不属本单范围（单列，不越权代裁）

| 项 | 建议归 | 说明 |
|---|---|---|
| `post_close_daily_factors` 表 ALTER 施工（本澄清 §Q1-2 DDL 落地） | PM 派数据工程实施单（DS 号 PM 统一分配） | 本澄清仅给出 DDL 口径，不派施工单、不执行 ALTER |
| de038 脚本改造（`compare_factor_maps` 扩展双条件过滤 + 撤回 A2 绝对差） | PM 派数据工程改造单 | 本澄清仅给出阈值表/判据写法，不改脚本 |
| `post_close_daily_factors` 表 schema rebuild（加 CHECK 约束） | PM 派数据工程改造单（未来 hfq 回填前） | SQLite ALTER ADD CONSTRAINT 不支持 CHECK，需 schema rebuild；当前无 hfq 数据可暂缓 |
| R5 死线闭环判定 | PM + 测试/质量 R11（11-23 真实补跑后） | 本澄清不改变 R5 在途状态 |
| admission 复签 | 守门人 | 不属本单范围 |
| 策略线 gate 判定 | 守门人 | gate1 仍 0/23，不触策略线 |

---

## 四、边界声明

- **不改索引主表**（立行交 PM）
- **不改 DS-AR-052 裁定原文**（R7 只追加，本澄清仅追加更正注记/应改文字，不改原文一字）
- **不改任何角色产出**（DS-QA-047/DS-DE-115/DS-DE-117 均已结案/交付）
- **未写库、未改脚本/DDL**（仅给出 DDL 口径/阈值表/字段表/应改文字，不执行）
- **不派 ALTER 施工单**（执行归 PM 派数据工程另单）
- **不跑 de038**（真实补跑归 11-23 盘后 T+1 链条）
- **不判 gate（仍 0/23）、不触 OOS、不升 admission、不起子代理**
- **澄清 ≠ R5 闭环 ≠ 可以改表 ≠ 升 admission**

---

## 五、依据链

- 派单 DS-AR-053 全文（§一 Q1/Q2 各 5 个子项）
- 裁定 DS-AR-052 §一 A2/B1/B3/C1/C3（md5 `36e0f333…`，原文不改）
- 台账 PM-418（两处矛盾原文）、PM-419
- 派单 DS-AR-052 §二 A2（分层阈值四选项）
- 裁定 DS-AR-049 §五.1（四项阈值契约）
- `01-红线与约束.md` R5（L59~73）
- `scripts/de038_parity_check.py` md5 `bc6a564f295e6d9c940dc926789409d0`（L35~42 THRESH、L90~119 compare_factor_maps、L224~283 第 2 项改造）
- `data/dsqa047/qa_evidence.json`（hfq 对照 rel=1.0 实测）
- `data/dsde117/` 交付证据（11-20 落 5216 行、adj_factor 全 NULL）
- 实测：生产库 stock_daily max=2026-11-20（DS-DE-117 已交付）、11-19 adj_factor 100% NULL；实时库 factors 11-19 2728 行、snapshot 11-20 2728 行

---

*架构独立澄清 · 2026-11-21 21:1x · AR-054 · 仅澄清、不执行、不越权*