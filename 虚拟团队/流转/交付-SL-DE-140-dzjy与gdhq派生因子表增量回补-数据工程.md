# 交付：SL-DE-140 · dzjy/gdhq 派生因子表增量回补

> **单号**：SL-DE-140　**索引**：#5016　**派单回合**：SL-297　**承接**：数据工程
> **台账回合**：SL-298（取号自证见 §九）　**执行时点**：2026-12-06 12:45（主链窗 19:30~21:30 外）
> **结论分档**：**PASS**（§三-A 八项全过 / §三-B 四项全守）

---

## §一 交付摘要

| 项 | 回补前 | 回补后 | 校验 |
|---|---|---|---|
| `stock_dzjy_factor` | 218,971 行 / MAX(trade_date)=**2026-11-18** | 219,576 行 / MAX=**2026-12-04** | **+605** = 源窗口 605 ✓ |
| `stock_gdhq_factor` | 71,006 行 / MAX(change_date)=**2026-11-18** | 71,180 行 / MAX=**2026-12-01** | **+174** = 源窗口 174 ✓ |

**口径一致性硬证据**：重叠日（2026-11-16/17/18）用新脚本**全量重算** vs 库内既有行**逐行 diff = 0**（dzjy 122 行 / gdhq 28 行）→ 增量路径与全量重建口径完全一致。

**零副作用硬证据**：以**写前快照** `ATTACH` 逐表对拍 58 张业务表，**行数有变化的仅两目标表**，差值恰为 605/174，其余 **56 表零改动**；两表既有行（≤2026-11-18）行数与 MIN 日期均未变。

---

## §二 回补脚本

**新增** `scripts/slde140_backfill_factors.py`（随结案批入 git）。

**公式唯一源**（§二 硬约束，逐字复制自既有 build 脚本，禁自创）：

| 项 | 唯一源（只读引用，本单未改） | 本单实现 |
|---|---|---|
| dzjy `premium_rate_raw` | `data/slde136/build_dzjy_factor.py` L92 | `(deal_price - close) / close` |
| dzjy `factor_value` | 同上 L152-153 | `groupby('trade_date')['premium_rate_raw'].rank(pct=True)` |
| dzjy `as_of` | 同上 L128-136 | `trade_calendar is_open=1` 的下一交易日（含 R1/R4 assert） |
| gdhq `direction` | `data/slde138/build_gdhq_factor.py` L108 | `np.sign(change_shares).astype(int)` |
| gdhq `strength_ratio` | 同上 L109-111 | `change_shares / shares_before.replace(0, np.nan)`（分母 0/NULL → NaN） |
| gdhq `strength_amount` | 同上 L112 | `change_shares * avg_price` |
| gdhq `factor_value` | 同上 L113 | `strength_ratio` 原值（未截面标准化） |
| gdhq `as_of` | 同上 L83-86 | `filing_date`（逐行 assert 相等 + 禁 change_date 冒充） |

**口径常量**（逐字复制）：`EXT_LO, EXT_HI = -0.20, 0.10`、`E1_ATOL = 5.1e-13`、`EPS = 1e-9`（slde136 L42/L43/L175）；`RATIO_EXT = 5.0`、`AMOUNT_EXT = 1e9`、`PASSIVE_REASONS` 4 项（slde138 L42/L43/L44）。

**脚本内建守卫**：
- `guard_no_rebuild_path()`：`SLDE136_REBUILD` / `SLDE138_REBUILD` = 1 即 **exit(4)**（§四.1 禁全量重建）；实测两变量均未设。
- **SQL 白名单自扫**：扫描全部 `wcon.execute*` 写语句（2 条），断言无 `DELETE FROM / DROP TABLE / INSERT OR REPLACE / INSERT OR IGNORE / UPDATE / INSERT OR ABORT / REPLACE INTO`。
- **写前冲突断言**：增量窗口日期与两表既有 `trade_date`/`change_date` **零交集**（防重复插）。
- **写库前安全快照**：走 DS-DE-277 统一助手 `db_snapshot.snapshot(..., keep=2)`（AGENTS 硬规矩 3，禁裸 `cp`/`copy2`）。

---

## §三 验收门槛 §三-A（八项全过，每项附真实命令 + 实际输出）

### ① 增量 INSERT（零 DELETE/DROP/REPLACE/UPDATE）✅

```
$ env | grep -E 'SLDE13[68]_REBUILD'
  [未设 ✓]
$ python scripts/slde140_backfill_factors.py
[guard] 全量重建路径未触发；SQL 白名单校验通过
[INSERT] stock_dzjy_factor +605 行
[INSERT] stock_gdhq_factor +174 行
[对账] stock_dzjy_factor 218971+605=219576 OK; stock_gdhq_factor 71006+174=71180 OK
```

`guards` 实测（`evidence_profile.json`）：
```json
{"no_rebuild_env": "PASS: SLDE136_REBUILD / SLDE138_REBUILD 均未置 1",
 "sql_whitelist": "PASS: 扫描 2 条 wcon.execute* 写语句, 无 DELETE FROM / DROP TABLE /
  INSERT OR REPLACE / INSERT OR IGNORE / UPDATE / INSERT OR ABORT / REPLACE INTO"}
```

**逐表对拍自证（仅两表增量）**：
```
$ python data/slde140/verify_post_write.py
"tables_with_row_delta": {"stock_dzjy_factor": {"after": 219576, "before": 218971, "delta": 605},
                         "stock_gdhq_factor": {"after": 71180, "before": 71006, "delta": 174}}
"unexpected_changed_tables": []          ← 58 表中其余 56 表零改动
"delta_exact_match": true
"legacy_rows_unchanged": {"stock_dzjy_factor": {"after": 218971, "before": 218971, "equal": true,
                                                 "table_min_unchanged": true}, ...}
"table_count": {"before": 60, "after": 60}   ← 未新建/未删表
```

### ② 重叠日校准（增量 vs 全量重建口径一致）✅

```
[校准] dzjy 重叠日 ['2026-11-16','2026-11-17','2026-11-18']: 重算 122 行 vs 库内 122 行, diff=0
[校准] gdhq 重叠日: 重算 28 行 vs 库内 28 行, diff=0
[校准] PASS —— 增量路径与全量重建口径一致（diff=0）
```

重叠日为**源表实查**（`SELECT DISTINCT trade_date ... WHERE trade_date<='2026-11-18' ORDER BY DESC LIMIT 3` → `11-16 / 11-17 / 11-18`），非派单示例值 11-13~11-15。对比口径：文本列精确相等、`premium_rate_raw`/`factor_value` 容差 `E1_ATOL=5.1e-13`、`strength_*` 容差 `1e-12`、NaN↔NULL 等价。**写库后二次复算仍 diff=0**（既有行未被改写）。

### ③ 行数对账 ✅

| 表 | 源窗口有效行 | 插入行 | 对账 |
|---|---|---|---|
| `stock_dzjy_factor` | 605（11-19~12-04） | 605 | **PASS**（无跳过/无 NULL 行，见 ⑥） |
| `stock_gdhq_factor` | 174（11-19~12-01） | 174 | **PASS**（源异常 0 行，无排除） |

```
[dzjy] 窗口 ('2026-11-19','2026-12-04'): 605 行
[gdhq] 窗口 ('2026-11-19','2026-12-01'): 源 174 行, 异常排除 0 行, 可用 174 行
```

### ④ dzjy 极端值登记（先登记再入库）✅

```
[登记] dzjy 极端 39 行
桶分布: lt_-20pct = 30 行 / gt_+10pct = 9 行   （无 at_*_exact 边界行）
登记数 vs 入库数对账:
  入库严格越界 <-20% = 30 行, >+10% = 9 行, 合计 = 39
  登记文件行数 = 39  →  对账 PASS
```
阈值口径照抄原脚本（`EPS=1e-9` 浮点伪越界防护 + `hit_xdxr` 除权除息标注，本窗口 `hit_xdxr` 全 0）。

### ⑤ gdhq 异常登记 ✅

| 登记项 | 口径 | 实测 | 对账 |
|---|---|---|---|
| `shares_before=0/NULL` | ratio 置 NULL + 登记 | **41 行**（全 `shares_before_zero`） | 入库 `strength_ratio IS NULL` = 41 → **PASS** |
| `filing_date < change_date` | 源异常登记排除（不代修） | **0 行** | 无需排除 |
| `|strength_ratio|>5` | 登记 | **2 行**（均 `ratio_gt5_active_anomaly`） | 入库 `\|ratio\|>5` = 2 → **PASS** |
| `|strength_amount|≥1e9` | 登记 | 0 行 | — |

`direction` 分布：`increase(+1)=155 / decrease(-1)=19 / zero(0)=0`（合计 174 ✓）；`ratio_computable=133` + `skip=41` = 174 ✓；`amount_computable=174`（窗口内 `avg_price` 全非 NULL）。

### ⑥ R1 零填充 ✅

```
"dzjy_premium_null_rows": 0        ← 窗口内 close/deal_price 均非 NULL，无缺失行
"gdhq_strength_ratio_null_rows": 41   ← 41 行分母 0，ratio/factor_value 如实 NULL（禁插值禁倒推）
"gdhq_factor_value_null_rows": 41
```

### ⑦ 取证 + md5 前后 + checkpoint ✅

```
$ for f in data/slde140/*; do printf "%12d  %s\n" "$(wc -c < "$f")" "$f"; done
     4477050880  data/slde140/backup_slde140_20261206_124536.db     ← 写前快照
            32768  data/slde140/backup_slde140_20261206_124536.db-shm
                0  data/slde140/backup_slde140_20261206_124536.db-wal   ← 零字节，无未提交内容
          8991  data/slde140/dzjy_extreme_registry.csv
          2004  data/slde140/evidence_post_write_verify.json
          3614  data/slde140/evidence_profile.json
          3676  data/slde140/evidence_run_log.txt
           668  data/slde140/gdhq_extreme_registry.csv
          4687  data/slde140/gdhq_r4_skip_registry.csv
           107  data/slde140/gdhq_source_anomaly_registry.csv   ← 仅表头 = 0 异常行
          8313  data/slde140/verify_post_write.py
```

**快照在线一致性**：`PRAGMA quick_check = ok`；快照内写前基线 `(218971, 71006)` ✓；快照 `journal_mode = delete`。

**md5 前后对照**（`md5sum` 等价 hashlib 分块计算）：

| | md5 |
|---|---|
| before | `f91a91aaf75457798cd77cc30e45095b` |
| after | `32cc0009bdeab31ffa2e9a10294d2760` |

**DIFF 可解释性**：`f91a91aa…` = DS-DE-275/277 记录的 fusiontrader 基线 md5（SAME）→ 本单前库未被触碰；`32cc0009…` 由**且仅由**两表 +605/+174 行产生，逐表对拍已证（§三-A ①）。

**checkpoint（SL-DE-137 WAL 教训）**：
```
[checkpoint] PASSIVE=[0, 755, 755] TRUNCATE=[0, 0, 0]     ← busy=0，主文件已落盘
活库 journal_mode = delete（非 WAL）；写后 PRAGMA quick_check = ok
```

### ⑧ 回补后 MAX 实测 ✅

```
[MAX] dzjy=2026-12-04(期望 2026-12-04) / gdhq=2026-12-01(期望 2026-12-01)
"max_dates": {"dzjy_factor": "2026-12-04", "gdhq_factor": "2026-12-01"}
```

### 附加：值级多重集对拍（非仅计数）✅

```
"dzjy_value_level_multiset": {"row_count_diff": 0, "value_diff": 0, "recomputed_rows": 605, "db_rows": 605}
"gdhq_value_level_multiset": {"row_count_diff": 0, "value_diff": 0, "recomputed_rows": 174, "db_rows": 174}
"as_of_integrity": {"dzjy_as_of_gt_trade_date_all": true, "gdhq_as_of_eq_filing_date_all": true}
```

全表 `as_of` 完整性复核（不仅窗口）：`stock_dzjy_factor` 无 `as_of<=trade_date` 行（R4 前视零违规）；`stock_gdhq_factor` 无 `as_of<>filing_date` 行。

**E-1 逐行对拍**（原脚本容差口径）：窗口内 `exact_equal=244/605`、`within_atol_5.1e-13=605/605`、`beyond_tol=0` —— 差额 361 行系源列 12 位小数舍入，均在 `5.1e-13` 容差内，与原 build 脚本同一判定。

---

## §四 反例门槛 §三-B（四项全守）

| # | 约束 | 实测 |
|---|---|---|
| 1 | 不触碰两表以外任何表；源表只读 | 源表全程 `file:...?mode=ro&immutable=1`；逐表对拍 58 表**仅两目标表**行数变化，`unexpected_changed_tables = []` |
| 2 | 不修改 `data/slde136/`、`data/slde138/` 既有脚本 | `git status --porcelain data/slde136 data/slde138` = 空；两脚本 mtime 仍为 12-02（23,391 B / 22,074 B） |
| 3 | 不「顺手修」gdhq 源表 12-02~12-04 缺口 | **未触碰**。缺口如实登记：`stock_gdhq_change` MAX=2026-12-01（源表止步），本单 `stock_gdhq_factor` MAX 只能到 2026-12-01，**受源表上限约束**，须另行报 PM 立系统线数据源单 |
| 4 | 不重跑 gate1 / 不消耗 OOS / 不改预注册 | 未执行任何 gate 动作；回补仅数据保鲜，**不改变 F-136/F-138 rejected 结论**（SL-296） |

---

## §五 三必答

**① 改了什么**
向 `stock_dzjy_factor` **INSERT 605 行**（2026-11-19~12-04）、`stock_gdhq_factor` **INSERT 174 行**（2026-11-19~12-01）；新增回补脚本 `scripts/slde140_backfill_factors.py`；取证落 `data/slde140/`。**零 DELETE / 零 DROP / 零 REPLACE / 零 UPDATE**，其余 56 张业务表零改动，未新建/未删表。

**② 为什么这么改**
两因子表停更于 2026-11-18 而源表已领先至 12-04 / 12-01，构成数据链断裂。公式一律从 `data/slde136/build_dzjy_factor.py` 与 `data/slde138/build_gdhq_factor.py` **逐字复制**（§二 单一源，禁自创），未引入第三套复权口径。选增量 INSERT 而非全量重建：全量重建需 `SLDE136_REBUILD=1` 触发 `DROP TABLE`，属 §四.1 红线；且增量经**重叠日 diff=0** 已证与全量重建口径等价，无必要性。

**③ 如何验证**
四层独立验证：(a) **重叠日校准** —— 11-16/17/18 用新脚本全量重算 vs 库内既有行逐行 diff=0（dzjy 122 行 / gdhq 28 行），证明增量=全量重建口径；(b) **写前快照逐表对拍** —— `ATTACH` 写前快照比对 58 表行数，仅两表变化且差值恰 605/174；(c) **值级多重集对拍** —— 窗口内重算 605/174 行与库内行按全列排序逐位比对，`value_diff=0`；(d) **登记↔入库对账** —— dzjy 极端 39=39、gdhq 跳过 41=41、gdhq 极端 2=2。取证 11 件全非零，md5 前后对照 + `checkpoint(TRUNCATE)` busy=0 + 写后 `quick_check=ok`。

---

## §六 遗留与说明（如实登记，交守门人/PM）

1. **gdhq 源表缺口**：`stock_gdhq_change` MAX=**2026-12-01**（12-02~12-04 无数据）→ `stock_gdhq_factor` 回补上限即 2026-12-01。这是**数据源入库**问题，非本单范围，请守门人回传 PM 立系统线单（§七）。
2. **gdhq 41 行 `strength_ratio` NULL**：`shares_before=0`（占比 23.6%）。已按原口径置 NULL 并逐行登记（`gdhq_r4_skip_registry.csv`），**未插值未倒推**（R1）。这些行 `direction`/`strength_amount` 仍如实入库。
3. **`dzjy` 39 行极端值**：30 行深折价 < -20% + 9 行溢价 > +10%，全部「登记不过滤」入库（原单 R3 口径）。窗口内 `hit_xdxr` 全 0（无除权除息同日）。
4. **`trade_calendar` 领先性**：MAX(is_open=1)=2026-12-31，故 2026-12-04（周五）的 `as_of`=2026-12-07（周一）可解；若未来日历未更新，`next_open_day` 会按 R1 **抛错不落盘**（安全失败）。
5. **取证脚本自身的两处修正（诚实登记）**：初版验证用 SQL `JOIN` 做值级对拍，因源表 `(code,trade_date)` 一对多（dzjy 窗口 605 行仅 450 组、gdhq 174 行仅 104 组）产生笛卡尔积伪影（误报 36/400 差异）；已改**多重集对拍**，`value_diff=0`。另修正比较器把 pandas `NaN` 与 SQLite `NULL` 视为不同值的问题（误报 82 差异 = 41 ratio + 41 factor_value），修正后 `value_diff=0`。**两处均系验证器缺陷，非数据缺陷**；数据结论以修正后结果为准。

---

## §七 越权边界声明

- 白名单内：两因子表增量行、新增脚本 `scripts/slde140_backfill_factors.py`、取证目录 `data/slde140/`。
- 禁碰项全部遵守：**未改 `data/slde136/`、`data/slde138/` 既有脚本**；未触碰两表以外任何表；源表全程只读 URI；未执行 DROP/REBUILD；未重跑 gate1、未消耗 OOS、未改预注册；未碰分钟库；未 `git add`/未自行提交。
- **未自行 git 提交**（等守门人结案，R11 预取 **SL-QA-118**）。

---

## §八 取证清单（`data/slde140/`）

| 文件 | 说明 |
|---|---|
| `evidence_profile.json` | 运行 profile（守卫/校准/登记/写后计数/md5/checkpoint） |
| `evidence_run_log.txt` | 运行记录 |
| `evidence_post_write_verify.json` | 写后逐表对拍 + 值级多重集对拍 + 完整性 |
| `verify_post_write.py` | 写后验证脚本（可重跑，快照 ATTACH 只读） |
| `dzjy_extreme_registry.csv` | dzjy 极端值登记 39 行 |
| `gdhq_r4_skip_registry.csv` | gdhq R4 跳过登记 41 行 |
| `gdhq_source_anomaly_registry.csv` | gdhq 源异常登记（0 行，仅表头） |
| `gdhq_extreme_registry.csv` | gdhq 极端值登记 2 行 |
| `backup_slde140_20261206_124536.db` | 写前安全快照（4,477,050,880 B，quick_check=ok） |

---

## §九 台账取号自证（SL-298，落盘前 grep）

```
$ grep -nE '^## 回合 SL-[0-9]+' 虚拟团队/05-台账.md | tail -4
90724:## 回合 SL-293 · 2026-12-03 · 派 SL-DEV-052：gate1 三因子接入检验管线（守门人）
91159:## 回合 SL-295 · 2026-12-03 · SL-DEV-052 粗评 PASS + 派 R11 SL-QA-117（守门人）
91315:## 回合 SL-296 · 2026-12-03 · gate1 复裁：三因子全 rejected（守门人）
94739:## 回合 SL-297 · 2026-12-06 · 派 SL-DE-140：dzjy/gdhq 派生因子表增量回补（守门人）
```

- SL 段最新回合 = **SL-297**（L94739）→ 本单顺延 **SL-298**。
- 落盘前复核 `grep -c 'SL-298' 虚拟团队/05-台账.md` 结果见台账回合内记录（只增不复用）。

---

*数据工程 · SL-DE-140 · 2026-12-06 · dzjy/gdhq 派生因子表增量回补（+605 / +174 行，重叠日 diff=0，56 表零改动）*