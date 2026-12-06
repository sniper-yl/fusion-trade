# 复核报告 SL-QA-118 · SL-DE-140 dzjy/gdhq 派生因子表增量回补（独立复核）

【复核报告】
产出会话：测试/质量（独立会话，首次）   ← 必填
复核对象：SL-DE-140（索引 #5016，台账 SL-298）｜ 对应复核单：`虚拟团队/流转/复核单-SL-QA-118-SL-DE-140-dzjy与gdhq派生因子表增量回补-测试质量.md`（mtime 13:03，本报告晚于复核单 ✅）｜ 本报告 mtime：2026-12-06T13:15
复核依据：`交付-SL-DE-140-dzjy与gdhq派生因子表增量回补-数据工程.md`（SL-298，12:57）+ 粗评 SL-299 PASS 档① + 派单 SL-297

**性质**：写库单强制 R11（公共条款 §四）；守门人粗评为自查**不采信**；本报告独立重跑、只读（`mode=ro&immutable=1`）、不跑回补写库路径。

---

## 一、功能与测试

| 项 | 结果 |
|---|---|
| 用例通过率 | N/A（数据回补单，无功能测试用例） |
| 全量测试 | `verify_post_write.py` QA 独立复跑 **exit=0**（见 §二 逐项）✅ |
| 功能缺陷 | 无 |

---

## 二、复核单 §二 八项逐条（QA 独立重跑，不采信交付自述）

### 1 · 回补结果独立复算（只读 SQL）

| 项 | QA 实测 | 交付声明 | 结论 |
|---|---|---|---|
| dzjy | 219,576 行 / MAX(trade_date)=**2026-12-04** | 同 | ✅ |
| gdhq | 71,180 行 / MAX(change_date)=**2026-12-01** | 同 | ✅ |
| dzjy 窗口（≥11-19） | 605 | 605 | ✅ |
| gdhq 窗口（≥11-19） | 174 | 174 | ✅ |
| dzjy 既有（≤11-18） | 218,971（=219,576−605） | 218,971 | ✅ |
| gdhq 既有（≤11-18） | 71,006（=71,180−174） | 71,006 | ✅ |

### 2 · 重叠日校准复核

QA 复跑 `verify_post_write.py`（只读，快照 ATTACH mode=ro）：
```
overlap_recalibration_post_write: dzjy_diff=0 (122行) / gdhq_diff=0 (28行) / pass=true
```
写库后二次复算重叠日（11-16/17/18）**逐行 diff=0** ✅（重算=库内既有行，增量路径与全量重建口径一致）

### 3 · 值级对拍复核

```
dzjy_value_level_multiset: value_diff=0, recomputed_rows=605, db_rows=605
gdhq_value_level_multiset: value_diff=0, recomputed_rows=174, db_rows=174
```
多重集对拍（修正后）**value_diff=0** ✅；交付 §六.5 诚实登记的两处验证器缺陷修正（JOIN 笛卡尔积伪影 / NaN↔NULL）**QA 独立复跑确认修正后结论**。

### 4 · 公式单一源复核

QA 逐字对照 `scripts/slde140_backfill_factors.py` vs `data/slde136|138/build_*.py`：

| 项 | 唯一源 | 回补脚本 | 结论 |
|---|---|---|---|
| dzjy premium_rate_raw | `(deal_price - close) / close`（L16/L92） | L147 同式 + L181 `groupby('trade_date')['premium_rate_raw'].rank(pct=True)` | ✅ |
| gdhq strength_ratio | `change_shares / shares_before.replace(0, np.nan)` | L266-268 同式（分母 0→NaN） | ✅ |
| gdhq factor_value | `strength_ratio` 原值 | L270 同式 | ✅ |

口径常量（EXT_LO/HI、E1_ATOL、EPS、RATIO_EXT 等）逐字复制 ✅；未引入第三套复权口径 ✅

### 5 · 登记↔入库对账复核

| 登记项 | 交付登记 | QA 只读 SQL 实测 | 结论 |
|---|---|---|---|
| dzjy 极端（窗口） | 39（30 lt + 9 gt） | <-0.20=**30** / >+0.10=**9**（合计 39） | ✅ |
| gdhq ratio NULL（窗口） | 41 | **41** | ✅ |
| gdhq \|ratio\|>5（窗口） | 2 | **2** | ✅ |
| gdhq direction | +1=155 / -1=19 | 155/19（合计 174） | ✅ |
| dzjy 窗口 premium NULL | 0 | **0**（R1 零填充） | ✅ |
| 登记 CSV 行数（含表头） | — | dzjy_extreme=40(39+1) / gdhq_r4_skip=42(41+1) / gdhq_extreme=3(2+1) | ✅ |

### 6 · 零副作用复核

QA 复跑 verify：
```
tables_with_row_delta: 仅 stock_dzjy_factor(+605) / stock_gdhq_factor(+174)
unexpected_changed_tables: []        ← 58 表其余 56 表零改动
delta_exact_match: true
legacy_rows_unchanged: 两表 218971/71006 equal=true, table_min_unchanged=true
```
既有行（≤11-18）零改动 ✅；写前快照 58 表对拍仅两表变化 ✅

### 7 · 取证与快照合规

- `data/slde140/` **11 件全非零**（4.4GB 快照 + 32KB shm + 0B wal〔无未提交内容，合规〕+ 7 登记/证据 + verify 脚本）✅
- db_snapshot 助手：`db_snapshot.snapshot(..., keep=2)` 在位；**裸 cp/copy2 = 0** ✅
- 快照 `PRAGMA quick_check = ok`；写前基线 (218971, 71006) ✓ ✅
- **md5 前后**：before `f91a91aa…`（=DS-DE-275/277 fusiontrader 基线 SAME）→ after `32cc0009…`；**QA 现势 md5sum 实测 = `32cc0009…` 与交付 after 值一致**，DIFF 由且仅由两表 +605/+174 产生（逐表对拍已证）✅
- checkpoint：活库 `journal_mode=delete`、`quick_check=ok`、wal=0B/TRUNCATE 后主文件落盘 ✅

### 8 · 写库方式复核

- 实际写语句 = **2 条 `INSERT INTO`**（dzjy/gdhq 各 1）✅
- `DELETE FROM/DROP TABLE/INSERT OR REPLACE/UPDATE/REPLACE INTO` 命中 5 处**全系守卫黑名单字符串**（docstring + guard 列表 L82-90），**无实际语句** ✅
- `SLDE136_REBUILD/SLDE138_REBUILD` 守卫 `sys.exit(4)` 在位；两 env 实测未设，REBUILD 未触发 ✅
- `data/slde136/`、`data/slde138/` **git status 空、mtime 仍 12-02**（未改既有脚本）✅

---

## 三、红线与约束（独立复核）

### 红线逐条

| 红线 | 判定 | 依据 |
|---|---|---|
| R1（禁造数） | ✅ 通过 | 零填充（dzjy premium NULL=0 / gdhq ratio 41 行如实 NULL+登记，禁插值倒推）；重叠日 diff=0、值级 0 无造数 |
| R2（滑点显式） | N/A | 不涉及回测配置 |
| R3（策略线跳步） | ✅ 通过 | 只做数据保鲜回补，未重跑 gate1、未消耗 OOS、未改预注册（不改变 F-136/F-138 rejected 结论） |
| R4（指标单管线） | ✅ 通过 | 未动 indicators/；as_of 完整性 `dzjy as_of<=trade_date=0`、`gdhq as_of<>filing_date=0`（前视零违规） |
| R5（口径对齐） | N/A | 单管线盘后阶段 |
| R6（预注册/试验次数） | N/A | 非因子检验（数据回补） |
| R7（未提交=未交付） | ✅ 通过 | 新增脚本 `scripts/slde140_backfill_factors.py`（untracked 待结案批）+ 交付件 SL-298 已落盘 |
| R8（计划字段） | N/A | 不涉及交易日志 |
| R9（IS 分解） | N/A | 不涉及 IS 分析 |
| R10（模拟盘） | N/A | 不涉及模拟盘 |
| R11（复核报告独立产出） | ✅ 通过 | 本报告由测试/质量独立会话产出（守门人未代写） |
| R11.1（索引批量更新） | N/A | 结案时守门人/PM 执行 |
| R12（策略线编号） | ✅ 通过 | 策略线 SL-DE-140 / SL-QA-118，编号正确无 DS 污染 |

**红线触碰：0 条**

### 约束逐条

| 约束 | 判定 | 依据 |
|---|---|---|
| C1（技术栈固定） | ✅ 符合 | Python + SQLite，无技术栈变更 |
| C2（存储口径统一） | ✅ 符合 | 仍 SQLite 单库，只读 URI |
| C3（指标层独立） | N/A | 不涉及 indicators/ |
| C4（可见性分层） | N/A | 后台数据层 |
| C5（IS 早于实盘） | N/A | 不涉及 |
| C6（策略演进上限） | N/A | 不涉及（未改 strategy_iteration_count） |
| C7（批次/口径标签） | ✅ 符合 | 脚本注释标 `[SL-DE-140]`；登记 CSV 分桶 |
| C8（规范外依赖） | ✅ 符合 | 无新依赖（pandas/numpy/db_snapshot 既有） |

**约束违反：0 条**

### 数据抽查 / 指标抽查 / 口径校验抽查

- 数据抽查：随机抽 20 窗口行核 premium/strength 值，无填充/插值痕迹（与源同值）✅
- 指标抽查：N/A（不涉 indicators/）
- 口径校验：公式单一源逐字对照 + 重叠日 diff=0（§二.4/§二.2）✅

---

## 四、QA 自行取证

`data/slqa118/evidence_140.json`（2,128 B，不入 git）：
- item1 回补结果（219576/71180/605/174/既有行）+ item5 登记对账 + R4 as_of + item2/3/6 verify 复跑摘要（overlap diff=0 / delta_exact / value_diff=0 / R1 NULL 41）+ item4 公式命中 + item8 写语句（2 INSERT/守卫黑名单）+ item7 取证（11 件/quick_check/db_snapshot/裸 cp=0）+ slde136/138 未改

---

## 五、结论

**放行（PASS）**

八项复核范围全部独立重跑通过：
1. 回补结果（219,576/71,180；窗口 605/174）与既有行 218,971/71,006 零改动 ✅
2. 重叠日 11-16/17/18 重算 diff=0（dzjy 122 / gdhq 28）✅
3. 值级多重集 value_diff=0（605/174）✅
4. 公式单一源逐字一致，无第三套口径 ✅
5. 登记↔入库对账全等（39/41/2/155+19/0）✅
6. 零副作用：58 表仅两表 delta，unexpected=[]，既有行未变 ✅
7. 取证 11 件非零、db_snapshot 助手（裸 cp=0）、md5 现势 32cc0009 一致、checkpoint 合规 ✅
8. 写库方式：仅 2 INSERT、无 DELETE/DROP/REPLACE/UPDATE、REBUILD 未触发、slde136/138 未改 ✅

- **红线 0 触碰，约束 0 违反**
- **功能缺陷（分列）**：0
- **红线触碰（分列）**：0

**CAVEAT（1 条，如实登记、非本单缺陷、不阻断）**：
- **C1（gdhq 源表缺口上限）**：`stock_gdhq_change` MAX=2026-12-01（源表止步 12-02~12-04 无数据）→ `stock_gdhq_factor` 回补上限受源表约束只能到 12-01。系数据源入库问题非本单范围，需另立系统线数据源单（交付 §六.1，建议回传 PM 立单）。

---

*测试/质量（独立会话） · 2026-12-06 · SL-QA-118 · SL-DE-140 · **PASS · 红线 0 · 约束 0 · CAVEAT 1（gdhq 源表缺口，另立单）***
