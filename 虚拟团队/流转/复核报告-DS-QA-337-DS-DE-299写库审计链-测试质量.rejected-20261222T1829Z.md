# 复核报告：DS-QA-337 · DS-DE-299 O-4 审计链更正写库执行（A′ 方案）· R11 独立复评

> **产出会话**：测试/质量（独立会话，首次）
> **复核对象**：DS-DE-299（索引 #688，状态「待复核」）｜ **对应复核单**：`虚拟团队/流转/派单-DS-QA-337-独立复评-DS-DE-299写库审计链-测试质量.md`
> **本报告 mtime**：2026-12-22 18:27
> **性质**：R11 独立复评（**写库类**，最高审慎）｜ **归线**：系统线 `DS-QA-*`（本报告不含任何 `SL-*` 件）
> **被核基线**：主库 `data/fusiontrader.db`（WAL 模式，`-wal` 88,695,392 B）｜ 写前快照 `data/backup_dsde299_20261222_171253.db`
> **写库事实（独立亲核）**：`2026-12-22T17:17:32` 单事务；表 `factor_validation_results` 总行数 **1941 → 1944**

**独立性声明**：本报告由测试/质量会话独立产出，不采信数据工程 / PM / 守门人自述；所有数字 / 结论均由复核方独立重跑或构造探针得到，附可复跑证据。**PM 粗评数字未引用**（仅在 §八 末尾做事后对照）。全部探针只读（`mode=ro`）；唯一写操作发生在 `/tmp` 影子库，生产库零二次写。

---

## 〇、结论摘要

| 项 | 结论 |
|---|---|
| B1 只读亲核写后态（WAL 陷阱） | **PASS**（两写法对照复现，陷阱成立） |
| B2 C1–C14 关键值 | **PASS**（14/14 独立复算一致，含快照逐字段对拍） |
| B3 快照独立核 | **PASS**（大小/quick_check/写前态/backup API 证据齐） |
| B4 R1–R3 反例门槛 | **PASS**（3/3 可观测，全部在 `/tmp`） |
| B5 下游消费链 | **PASS**（三行不进任何生产取数链） |
| B6 边界零越权 | **PASS**（零代码改动、未 apply patch、601 未治理、schema/索引不变） |
| O-1 回滚 SQL | **/tmp 演练通过**，无需生产库演练 |
| O-2「已关停」口径 | **闭合**（`src/` 无 `passed=1` 消费点） |
| O-3 601 行 | **确认未治理**（归 #682 DS-DEV-353 O-1） |
| O-4 快照恢复演练 | **/tmp 级已验证可用**，建议不另立单 |

**结论：放行（PASS_WITH_CAVEAT）**。功能缺陷 0 条、红线触碰 0 条；3 条非阻断 CAVEAT 见 §九。

---

## 一、B1 · 只读亲核写后态（WAL 陷阱，必做 · 最高优先）

复跑（两种写法同一探针，只读）：

```bash
cd /home/super/workbuddy/fusion-trade && .venv/bin/python -I /tmp/qa337/b1.py
```

实测输出（原样）：

```
wal size: 88695392 shm: 196608 db: 4703735808
=== mode=ro (WAL-aware) ===
 journal_mode: [('wal',)]
 total: [(1944,)]
 target: [(1335, 0, 1), (1336, 0, 1), (1337, 0, 1)]
 audit rows: [(3,)]
 audit ids: [(2565, '2026-12-22T17:17:32', 'audit_correction'), (2566, ...), (2567, ...)]
=== mode=ro&immutable=1 (ignores WAL) ===
 journal_mode: [('delete',)]
 total: [(1941,)]
 target: [(1335, 1, 1), (1336, 1, 1), (1337, 1, 1)]
 audit rows: [(0,)]
 audit ids: []
```

**判定**：派单 §二 1 的陷阱**完全成立**。`immutable=1` 忽略 WAL，读到写前态（1941 / 仍 `is_latest=1` / 零 AUDIT），是**假阴性**；本报告全部写后读数一律用 `mode=ro`（WAL-aware）。`immutable=1` 仅用于读**写前快照**（快照本身是独立库，不涉及 WAL）。

**附带取证（排除第三动作，B1 同级）**——主库 WAL 有效帧解析（校验 salt）：

```bash
.venv/bin/python -I /tmp/qa337/wal2.py
# pagesize=4096 ckpt=1 salt=8b35e460/daa1e084
# VALID frames=7 commits=1  → 唯一有效已提交事务 = 7 页
# frames after last commit (uncommitted tail): 0
# 有效帧与主文件不同的页： [1, 7, 95, 869533, 986861, 987590, 1148374]
# dbstat 归属：page 7=sqlite_sequence，其余 6 页=factor_validation_results
```

即：**WAL 中唯一有效事务只触达 `factor_validation_results` + `sqlite_sequence`，无任何其他表、无第二个事务**。（`-wal` 88.7MB 中其余 21,521 帧为上一代 salt 的陈旧帧，SQLite 不予采用，非本单产生。）

---

## 二、B2 · C1–C14 独立复算（必做）

复跑：`.venv/bin/python -I /tmp/qa337/b2.py` / `b2b.py` / `b2c.py`

| 判据 | 期望 | 独立实测 | 结论 |
|---|---|---|---|
| C1 原三行结论列一字未改 | `passed` 仍 1，其余列不动 | 与快照**逐字段对拍 29 列**：1335/1336/1337 唯一差异 = `is_latest`（1→0）；`passed`/`gates`/`ic`/`icir`/`t_value`/`window_end` 等 28 列全等 | **PASS** |
| C2 原三行降级 | `is_latest=0` | 1335/1336/1337 = 0/0/0 | **PASS** |
| C3 新增三行在位 | id 2565/2566/2567，method/source/ts | `evaluation_method='AUDIT_CORRECTION_PENDING'`、`source='audit_correction'`、`ts='2026-12-22T17:17:32'` 三行齐 | **PASS** |
| C4 gates 七项全 pending、无 true | 7 键全 `"pending"` | 键集 = `G1_IC_RankIC,G2_ICIR,G3_t,G6_valid_periods,G5_turnover,G6_IC_decay,G7_corr_neutral`；**7/7 = "pending"，JSON 内无任何 `true`**；`note` 原文含「O-4 更正：原行 gates 由 scripts/slde127_schema_backfill.py 硬编码，无执行事实；本行非门禁执行结果」；`passed=NULL`、指标列全 NULL、`window_end=NULL`、`level_tag='advice'` | **PASS** |
| C5/C6 `is_latest=1 AND passed=1` | 3 → 0（全库） | 写前快照 **3** → 写后 **0** | **PASS** |
| C7 三因子 latest+CCS | 604 → 601（201/200/200） | 写前 604（171=202/040=201/144=201）→ 写后 **601**（171=201/040=200/144=200） | **PASS** |
| C8 三因子 latest 净零 | 607（203/202/202） | 写前 607 → 写后 **607**（171=203/040=202/144=202） | **PASS** |
| C9/C10 latest+icir 非空 | 202/201/201（禁 203） | 写后 **604**（171=202/040=201/144=201），**无 203**；写前 607 | **PASS** |
| C12 唯一索引 | 4 列、重复组 0 | `ux_fv_factor_hp_source_decision_date(factor,holding_period,source,decision_date) WHERE window_end IS NOT NULL` 仍在；`window_end IS NOT NULL` 域内重复组 = **0**（未加该谓词的 24 组重复全部是 `decision_date=NULL` 的历史行，索引本就排除，写前即存在） | **PASS** |
| C13 integrity_check | ok | `pragma integrity_check` = `ok` | **PASS** |
| C14 表总行数 | 1944 | 1944（写前快照 1941，差 = +3） | **PASS** |
| （附）C11 口径 | — | 写后全库 `passed=1` 任意行 = 3（历史行保留，与「已关停」判定须带 `is_latest` 的口径一致，见 O-2） | 一致 |

**「从写前快照重放两动作」对拍（最强独立性证据）**：

```bash
.venv/bin/python -I /tmp/qa337/b4.py
# shadow(snap) rows: 1941
# REPLAY updated: 3
# REPLAY total/is_latest1/passed1/audit: [(1944, 676, 0, 3)]
# replay==prod id 1335/1336/1337/2565/2566/2567 → 全部 True（29 列逐值相等）
```

即：把派单 §一 两动作在**写前快照副本**上重放，产出的 6 行与生产库**逐列完全相同**、全表计数完全相同 → 生产库相对写前快照的差异**恰好等于且仅等于**这两动作。

**附：id 断档取证**（防「另有 597 行写入」误判）：主文件 `sqlite_sequence=2564` 而 `max(id)=1967`，是**历史已删行**留下的序列水位；WAL 有效事务把序列推到 2567（2564+3）。断档 1968–2564 与本单无关（B1 的 WAL 页级取证已证明唯一事务只触 6 行）。

---

## 三、B3 · 快照独立核（必做）

```bash
.venv/bin/python -I /tmp/qa337/b3.py   # 只读
```

| 项 | 期望 | 实测 |
|---|---|---|
| 文件大小 | 4,703,735,808 B | **4,703,735,808 B**（`stat` 一致，mtime 17:13） |
| `pragma quick_check` | ok | **ok** |
| 内容 | 1941 行、1335-7 `is_latest=1` | **1941**；三行 **1/1/1**；`passed=1` 三行；零 AUDIT 行 → **确为写前态** |
| 生成方式 | `db_snapshot.py` 的 `snapshot()` API（backup API），禁 `cp`/`shutil.copy2` | **证据链见下** |
| keep 轮转 | keep=2 | 同族现存 **1** 份（`backup_dsde299_20261222_171253.db` + `-shm` 32,768 B + `-wal` 0 B），无轮转删除 |

**「非 cp」独立证据**（不采信交付自述）：`cp` 会原样复制 100 字节文件头，而 backup API 新建库会重置头部计数：

```bash
cmp -n 100 data/fusiontrader.db data/backup_dsde299_20261222_171253.db   # 不同：第 28 字节
# change_counter / version_valid_for：主库 205 / 205，快照 1 / 1
```

主库头计数 205、快照头计数 **1** → 快照是**新建库**（backup API 写出），**不是**对活库文件的字节复制。与 `scripts/db_snapshot.py` 中 `con.backup(...)` + `_quick_check()` + `_rotate(keep)` 实现一致。

---

## 四、B4 · 反例门槛 R1–R3（必做，全部 `/tmp` 影子库）

影子库构造：从生产库 `mode=ro` 抽全表 1944 行重建 `/tmp/qa337/shadow_prod.db`（含原 DDL + 唯一索引）；从快照抽 1941 行重建 `shadow_snap.db`。**生产库零触碰、零二次写。**

| 反例 | 派单期望 | 实测（`/tmp`） | 判定 |
|---|---|---|---|
| R1 UPDATE 去掉 `AND is_latest=1` | 可观测幂等/重复降级风险 | 连跑两遍 `changes()` = **3 / 3**（真实语义：SQLite 计「被 WHERE 命中的行」而非「值实际变化的行」）；加回守卫后对已降级行 = **0** → **去掉守卫即丢失「本次是否真的降级」的信号，重跑无法与首跑区分**；另：把 1335 重新置 `is_latest=1`（模拟日后合法重算激活）后再跑无守卫 UPDATE → **被静默再次降级**（changes=3，1335→0） | **PASS** |
| R2 INSERT 的 `passed` 改 1 | 可观测「假准入门禁」 | 复制三行审计占位、`passed=1` 后：`is_latest=1 AND passed=1` = **3**（写后基线 0）→ 门禁会被读成「有通过」 | **PASS** |
| R3 UPDATE 范围越界到 601 行 | 可观测越界 | 作用域写成 `factor IN (三因子) AND evaluation_method='CALIBRATED_CROSS_SECTIONAL' AND is_latest=1` → **changes=601**（全部 601 行被降级，`is_latest=1` 从 676 掉到 75） | **PASS** |

结论：派单给出的 `id IN (...) AND is_latest=1` 精确作用域 + `passed=NULL` + `window_end=NULL` 是必要设计，三条反例均可复现其风险。

---

## 五、B5 · 下游消费链独立判定（必做）

三处取数 SQL 逐字核对（当前工作区）：

| 文件:行 | 过滤条件 | 三行（`window_end=NULL` / `icir=NULL` / `passed=NULL`）是否进入 |
|---|---|---|
| `src/selection/weight_adaptive.py:198-200` | `WHERE is_latest=1 AND icir IS NOT NULL AND window_end IS NOT NULL AND window_end <= ?` | **不进**（两道 NULL 过滤都拦） |
| `src/factors/validation_reader.py` | `WHERE is_latest=1 AND window_end IS NOT NULL` | **不进** |
| `src/factors/admission.py:102-105` | `WHERE is_latest=1 AND evaluation_method='CALIBRATED_CROSS_SECTIONAL'`（按 `window_end DESC` 取每因子最新） | **不进**（被 `evaluation_method` 拦；且 `window_end` 为 NULL 时 `DESC` 排序排最后） |
| `src/selection/engine.py::_factor_library_status`（DS-DEV-353 已改） | 准入白名单 = `custom_factor_registry`，**不再**以 `passed=1` 作准入代理 | 与本单无关 |

全仓 `src/` 内 `passed=1` 的消费点：**0 处**（仅 `engine.py:62-63` 的注释说明「不再消费」）。

**遗留-2（下游读到 `pending`）判定**：**闭合，不是开放风险**。三行 `gates` 全 `pending` 但 `window_end=NULL` + `evaluation_method='AUDIT_CORRECTION_PENDING'`，被全部三条链排除；下游读不到 `pending`，也不会把它当 `passed`/`failed`。唯一理论缺口：`admission.py` 未显式加 `window_end IS NOT NULL`，若未来出现 `CALIBRATED_CROSS_SECTIONAL` 且 `window_end=NULL` 的行会被该链读到（NULL 排序最后、且当前无此类行）→ 已记 CAVEAT-2。

---

## 六、B6 · 边界零越权（必做）

| 项 | 期望 | 实测 |
|---|---|---|
| 无代码改动 | `src/ scripts/ web/ tests/` 剔除他单在途后为零 | `git status` 有 7 个 `M` + 3 个 `??`，**全部 mtime = 2026-12-22 15:43:29**（早于快照 17:12:53 与写库 17:17:32，物理上不可能是本单产物），且文件名直指他单（`test_ds_dev_353_admission_caliber.py`、`test_window_end_caliber.py`、`scripts/slde143_build_pit_universe.py` 等）。**本单零代码改动成立** |
| 无 patch | 未 apply `patch-SL-AR-037-AR118-R7更正补口径-架构.patch` | HEAD 与工作区台账 `AR-118` 计数均为 **9**（无新增）；patch 的唯一 heading 在台账中仅 1 处（既有回合），未出现第二份 → **未 apply** |
| 未治理 601 行 | 601 行仍在 | 三因子 `latest + CALIBRATED` = **601**，`gates`/`passed` 全 NULL（601/601）→ 未治理，归 #682 |
| 未改 schema / 索引 | 与快照一致 | 表 DDL 与索引 DDL 与快照**字符串全等** |
| 未改索引状态 / 未碰 SL-* | — | `虚拟团队/流转/00-任务闭环索引.md` 无改动（未进 `git status`）；`git status` 中 `SL-*` 均为 `orchestrator/v1/state/**` 他单运行时产物（DS-DEV-353 等），非本单编辑 |
| 未 `git add data/` | — | `data/` 未被跟踪；暂存区空（`git diff --cached` 无 `data/`） |
| orchestrator/ | 剔除他单后为零 | `orchestrator/v1/adapters/zcode_oneshot.py` 改动为 DS-TEST-5（mtime 早于本单写库），其余为各单 state 产物 → 无本单归属 |

---

## 七、观察项 O-1 ~ O-4

- **O-1 回滚 SQL 未实跑** → **已在 `/tmp` 快照副本完成受控演练**（`/tmp/qa337/rollback.py`，先重放两动作再执行交付件回滚 SQL）：回滚后 `总行数 1941`、1335-7 `is_latest=1`、`is_latest=1 AND passed=1 = 3`、AUDIT 行 **0**、三因子 latest **607** —— 与交付件 §「回滚后应恢复」逐项一致（DELETE 命中 3 行）。**结论：回滚 SQL 可用；无需生产库演练，不另立单。**
- **O-2「已关停」判定口径** → **确认安全**：`src/` 无 `passed=1` 消费点；交付件、粗评、索引行均已显式写明「必须带 `is_latest` 过滤」。未发现「不带 `is_latest` 即断言已关停」的写法（索引行与粗评均为带守卫表述）。
- **O-3 601 行滚动产物** → **确认未治理**：601 行 `is_latest=1 + CALIBRATED`，`gates`/`passed` 全 NULL；归 #682 DS-DEV-353 O-1。
- **O-4 快照恢复演练** → **/tmp 级已验证**：快照可独立打开、`quick_check=ok`、1941 行写前态、表头为新建库 → 具备恢复能力。生产库整体替换演练风险高且需单独授权，**建议不另立单**（若日后要做，按「另派授权单」处理）。

---

## 八、红线与约束（独立复核）

**红线逐条（R1–R12 + R11.1）**

| 红线 | 判定 | 依据 |
|---|---|---|
| R1 造数 | **不触碰** | 三行审计占位显式标注「非门禁执行结果」，`passed=NULL`/`gates=pending`/指标全 NULL，非填充、非插值、非伪造结论 |
| R2 前视 | **不触碰** | 未写入任何新验证值；`window_end=NULL` 使占位行不参与任何 as-of 取数 |
| R3 幸存者偏差 | 不适用 | 无选股/回测产物 |
| R4 指标双写 | **不触碰** | 未改 `indicators/`；`src/` 零改动（B6） |
| R5 口径校验 | **符合** | 只改 `is_latest` 状态列；从写前快照重放可逐列复现；未引入第三套复权/验证口径 |
| R6 过拟合 | 不适用 | 无策略迭代 |
| R7 未提交=未交付 / 无实测不采信自述 | **符合** | 本报告全部数字为复核方实跑；交付件/回执/台账已落盘 |
| R8 计划字段开仓前写入 | 不适用 | 无开仓 |
| R9 IS 分解 | 不适用 | 无 IS 分析 |
| R10 模拟盘 | 不适用 | 未触碰 |
| R11 角色不得越权代写复核报告 | **符合** | 本报告由测试/质量独立会话唯一产出；未采信 DE/PM 自述 |
| R11.1 批量更新索引逐行确认 | 不适用 | 复核方未改索引 |
| R12 DS/SL 编号 | **符合** | 全件 `DS-*`；未编辑任何 `SL-*` 件（B6） |

**约束逐条（C1–C8）**：C1/C3/C4/C5/C6/C7/C8 **不适用**（本单零代码、零 schema、零前端/指标层改动）；**C2 存储口径统一：符合**（仍为单一 SQLite 主库 + `data/` 本地文件，未引入第二存储）。

**抽查**：
- 数据抽查：**全表 1944 行**逐行对拍（写后 vs 主文件写前镜像）→ 差异仅 3 行 `is_latest` + 3 行新增；**无填充/插值**。
- 指标抽查：三因子 × 三口径（C7/C8/C9）= 9 组值全独立复算，与快照/交付件一致。
- 口径校验抽查：快照重放 6 行逐列相等 + WAL 页级归属 → 写入语义与交付件描述完全一致。

**事后对照（PM 粗评，仅核对，不作依据）**：粗评给出的 1944 / 0 / 601 / 607 / 604 / 快照 4,703,735,808 B / quick_check ok 与本报告独立实测**全部一致**；无数字分歧。

---

## 九、CAVEAT（非阻断，3 条）

1. **CAVEAT-1（上游已知，描述层）**：`gates` 七键实际为 `G1,G2,G3,G6_valid_periods,G5,G6_IC_decay,G7` —— **缺 G4、G6 出现两次**。上游 SL-AR-037 复核已登记（键名歧义，`validation.py:462` 自注「历史门，键名保留」），本单按派单 §一 原样写入、不擅自改名。建议在术语表/数据字典补一句键名说明（上游已挂，非本单责任）。
2. **CAVEAT-2（低风险，取数健壮性）**：`src/factors/admission.py:102-105` 用 `evaluation_method` 而非 `window_end IS NOT NULL` 排除审计行；当前无 `CALIBRATED_CROSS_SECTIONAL + window_end=NULL` 行，风险为零。建议在 DS-DEV-353 O-1 取数口径治理时顺手补该谓词（不阻断本单）。
3. **CAVEAT-3（口径提醒，非缺陷）**：全库 `passed=1` 仍为 3 行（历史行按 R7 保留，仅 `is_latest=0`）。任何「已关停」结论**必须**用 `is_latest=1 AND passed=1`；不带 `is_latest` 查询仍见 3。本单交付件/粗评/索引均已写明该守卫。

**功能缺陷：0 条。红线触碰：0 条。**

---

## 十、可复跑命令汇总（全部只读，`/tmp` 写）

```bash
cd /home/super/workbuddy/fusion-trade
.venv/bin/python -I /tmp/qa337/b1.py     # B1 WAL vs immutable 对照
.venv/bin/python -I /tmp/qa337/wal2.py   # WAL 有效帧/页归属（第三动作排除）
.venv/bin/python -I /tmp/qa337/b2.py     # C1-C4/C7-C10/C14 + 快照对拍
.venv/bin/python -I /tmp/qa337/b2b.py    # 完整性/索引/重复组/gates 解析
.venv/bin/python -I /tmp/qa337/b2c.py    # 三态对照 + id 断档取证
.venv/bin/python -I /tmp/qa337/b3.py     # 快照 quick_check/大小/内容
.venv/bin/python -I /tmp/qa337/b4.py     # 从写前快照重放两动作 + 逐列对拍
.venv/bin/python -I /tmp/qa337/b4r.py    # R1/R2 反例
.venv/bin/python -I /tmp/qa337/b4r3.py   # R3 反例（601）
.venv/bin/python -I /tmp/qa337/rollback.py  # O-1 回滚演练（/tmp）
cmp -n 100 data/fusiontrader.db data/backup_dsde299_20261222_171253.db  # 非 cp 证据
```

> 本报告 mtime 晚于复核单（派单-DS-QA-337，17:45）与被复核交付件（17:21）；产出会话 = 测试/质量独立会话。骨架只校验收取，不代写本报告与回执。
