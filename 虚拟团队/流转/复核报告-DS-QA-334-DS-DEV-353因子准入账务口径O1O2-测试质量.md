# 复核报告｜DS-QA-334 · DS-DEV-353 因子准入账务口径根治（O-1 is_latest 取数确定化 + O-2 admitted 判据改 registry）· R11 独立复核

> **复核单**：DS-QA-334（索引 #683）　**复核对象**：DS-DEV-353（索引 #682）
> **派单方**：PM（台账 PM-1533）　**复核方**：测试/质量（QA，本会话）
> **交付件**：`流转/交付-DS-DEV-353-因子准入账务口径O1O2-is_latest与admitted判据-开发.md`（19808B）
> **patch**：`流转/patch-DS-DEV-353-…-开发.patch`（748 行 / 10 文件 / MD5 `b73d0214cf07b6c5e86103c1d1ba4953`）
> **基线**：`ed5acf8`（`git cat-file` 实测为 commit；patch 在 `ed5acf8` 干净树 `git apply --check` rc=0）
> **独立性声明（R11）**：本报告由测试/质量会话**独立产出**，不采信开发 / PM / 守门人自述；所有数字与结论均由复核方**独立重跑或独立构造探针**得到，附可复跑命令与原始输出。PM 粗评只作线索，不作结论。
> **判定权**：R11 分档权在本报告；PM 粗评不构成 gate 判定。

---

## §一 复核对象与证据边界

- 复核的代码 = 工作区 `ed5acf8 + patch`（10 文件）。`git apply --check -R <patch>` 通过 ⇒ 工作区这 10 个文件与「基线+patch」逐字一致，无未入 patch 的夹带。
- 10 文件：`src/data/storage.py`、`src/factors/{admission,cross_section,pipeline,validation_reader}.py`、`src/selection/engine.py`、`tests/test_{decision_date_ar068,factor_weight_adaptive,window_end_caliber,ds_dev_353_admission_caliber}.py`。
- **未**把 patch apply 进 PM 主仓、**未**改索引状态列 / 台账 / 交付件正文 / 粗评件正文、**未**碰 `SL-*`、**未**写生产库。
- 基线对照树：`git archive ed5acf8` 解到 `/tmp/qa334/base`（独立副本，非 PM 主仓），基线代码标记实测 `storage.py` 中 `decision_date` 出现 0 次（patched=5 次），确认跑的是基线。

---

## §二 B1–B6 独立实测（逐项）

### B1 独立建空库验 A1/A2/R5（必做）— **通过**

命令：`storage.init_schema('/tmp/qa334/empty.db')` 后与生产库只读 URI 双向 `PRAGMA table_info` 对拍。

| 表 | 空库 | 实库 | 缺 | 多 | 类型差异 |
|---|---|---|---|---|---|
| `factor_validation_results` | **29** | **29** | `[]` | `[]` | `{}` |
| `custom_factor_registry` | **4** | **4** | `[]` | `[]` | `{}` |

- 幂等：连跑 3 次仍 29/4，无重复列报错；对缺列老库（手写 25 列 + 有数据）跑两次 `init_schema`，4 列补齐、既有行 `(OLD, passed=1, is_latest=1)` 原样保留（A2 通过）。
- **派单 §二-F1 的「实库 30 列」不成立**：独立实测两侧均 **29**（`id … min_period_n` 25 + `level_tag/holding_period/window_end/decision_date` 4）。交付件 §七-1 已自曝，归因（取证把 rowid 或已删列计入）成立，属**派单取证误差**，不影响 A1（判据以实测集合相等为准）。
- **残余漂移（新发现，登记为 caveat C3）**：新建空库 `factor_validation_results` 的索引集合为**空**，生产库有部分唯一索引 `ux_fv_factor_hp_source_decision_date`。A1/A7 字面不要求补索引，但「schema 漂移归零」未含索引。

### B2 独立验 A3/O-1 消费侧唯一确定（必做）— **通过**

自造多行共存库（同因子静态 gate1 + N 条滚动，多条 `is_latest=1`；含 `window_end IS NULL`、`is_latest=0` 更大 `window_end`、同 `ts` 并列、h5/h20 双口径、跨因子），不复用开发 fixture：

| 探针 | 结果 |
|---|---|
| `as_of` 前视过滤（`window_end > as_of` 取不到） | 通过（post_close `2026-12-19` 在 `as_of=2026-12-18` 下返回 `None`） |
| `window_end IS NULL` 不被消费 | 通过（有/无 `as_of` 均排除） |
| 同 `window_end` 静态优先于滚动 | 通过（返回 `post_close` 行） |
| h5 / h20 互斥不跨口径 | 通过（h5 不取到 h20 行，反之亦然） |
| 同 `window_end`/`source`/`ts` 并列 → `id DESC` 兜底 | 通过（50 次重复恒为 id=3） |
| 批量版每因子唯一 | 通过（h5 批 = {F:2, G:9}，h20 批 = {F:5, H:10}） |
| 只读 | 通过（`mode=ro`+`query_only`，DELETE 抛 `readonly database`） |

### B3 独立验 A5 + R1/R2/R3 admitted 判据（必做）— **通过（附 C2）**

独立空库自造数据，不复用开发 fixture：

| 场景 | 期望 | 实测 |
|---|---|---|
| R1 registry 无行、`passed=1` 在库 | `pending` | `pending` ✅ |
| R1 正例 registry 有登记行 | `admitted` | `admitted` ✅ |
| R2 registry 有行 + caveat 含 `not calibrated` | `pending` | `pending` ✅ |
| R3 040/144 `passed=1`、registry 无二者 | 不计入、`passed` 原值不改 | `pending`；`passed` 仍为 `['alpha101_040','gtja191_144']` ✅ |
| 空 registry / 无 pool 行 | `pending` | `pending` ✅ |

- 观察（**既有行为，非本单引入**）：caveat 匹配为**大小写敏感**（`NOT CALIBRATED` 不触发），`HEAD:src/selection/engine.py:65` 即为 `"not calibrated" in caveat`，本单未改。
- **C2（口径冲突，需 PM/架构裁决）**：A5 要求「**实库**跑出 `admitted` 且 effective=1」，但生产库 `factor_pool_scale` 最新行 caveat 含 `not calibrated`，按 A5 同条「caveat 前置」与 R2，实库只能 `pending`。**两条要求在现库数据下不可同时满足**。本单选择 caveat 前置（R2 明确要求），实库实测 `pending`（我亲核复现）。另外 registry 表无 `effective` 列，「登记一行 = admitted」是推断语义，需架构确认（SL-AR-034 §5.1 只排除 040/144，未定义 171 之外的新登记）。

### B4 生产库只读亲核 + 数字时效性（必做）— **通过**

只读 URI + `query_only=ON`，`quick_check=ok`，`journal_mode=wal`：

| 项 | 独立实测 | 派单/粗评 |
|---|---|---|
| `factor_validation_results` | **1944 行 / 27 因子** | 派单 F5 1941（DS-DE-299 后 +3） |
| `passed=1` | `{alpha101_040:1, gtja191_144:1, gtja191_171:1}` | 一致 |
| `is_latest=1` | **676 行 / 26 因子** | 一致 |
| **`is_latest=1 AND passed=1`** | **0 行** | PM 粗评 0（**确认**，派单 F1/交付件旧引用的 3 行已过期） |
| `is_latest=1 AND window_end IS NULL` | **72**（69 静态 + 3 条 DS-DE-299 `audit_correction`） | 派单 69（写前口径） |
| `window_end IS NOT NULL` | **607**（`b3_pointintime` 597 / `rolling_icir` 4 / `rolling_cross_sectional` 3 / `post_close` 3） | 派单 O-3 写 604（**分布漏了 3 条 post_close**，属派单取证误差） |
| `custom_factor_registry` | 1 行 `gtja191_171 / h5 / 2026-12-19T02:35:36` | 一致 |
| `factor_pool_scale` 最新行 | id=56 / 2026-11-12 / 23/0/23 / caveat 含 `not calibrated` | 一致 |

**快照对拍归因（写前快照 `data/backup_dsde299_20261222_171253.db`，17:12:53）**：`factor_validation_results` 全表逐行 diff 结果 = **仅 DS-DE-299 的写**：
- 新增 3 行（id 2565–2567，`source='audit_correction'`，`is_latest=1`，`window_end=NULL`，`passed=NULL`，`decision_date='2026-12-22'`）；
- 降级 3 行（id 1335–1337 `is_latest` 1→0，`passed` 原值 1 未改）。
- `custom_factor_registry` / `factor_pool_scale` 与快照**逐行一致**。
⇒ 生产库自 17:12:53 以来**没有本单（DS-DEV-353）的任何写入**，三行 `passed=1` 变 `is_latest=0` 归因 **DS-DE-299** 成立。

### B5 A7 反查 + 零写库 + 零越权（必做）— **通过**

- A7：`grep -rn "UNIQUE" src/ --include="*.py"` = **0 命中**；新建空库无每因子唯一约束。
- 零写库：`data/fusiontrader.db` mtime `2026-12-22 14:03:29` / size `4,703,735,808`（与 PM 观察一致）；`-wal` mtime `17:17:32`（DS-DE-299 写）、`-shm` `17:17:47`；复核全过程（含全量 pytest）后三文件 mtime **未变**。
- 零越权：`src/`+`tests/` 改动**恰为 patch 的 10 文件**；`web/` 3 文件（DS-DEV-314 在途）、`scripts/slde143_*.py`（SL 在途）、`orchestrator/*`（骨架/他单在途）、台账/索引改动均**非本单**，逐项剔除。`D:` 为测试硬编码路径遗留目录（15:30 已存在，非本单产生）。

### B6 回归与「新增失败 = 0」（必做）— **通过**

- 全量（patched，工作区）：`.venv/bin/python -m pytest tests -q --tb=no -rf -p no:cacheprovider` ⇒ **23 failed / 586 passed / 1 skipped / 0 errors**（用时 1067s，与其他会话并发 CPU 争用，故慢于 PM 的 586s）。
- **基线对照（独立）**：`/tmp/qa334/base`（`ed5acf8` 干净树）跑**同一批 23 个 node**，规范化（`sed 's/ - .*$//'`）后与 patched 失败集合 **逐行相同（diff 为空）** ⇒ **新增失败 = 0**。
- 23 条分布（全部在**本单未改**的 9 个测试文件；原因均为历史硬编码 `D:/` 路径 / 缺 fixture 数据 / 陈旧断言 / 实时模块状态）：`test_dsde139_exit_code` 3、`test_dsde141_tier_schema` 3、`test_ds_dev008_l2` 2、`test_ds_dev012_l2_mainboard` 1、`test_factor_weight_adaptive` 2（05b 缺 `data/dsdev013/scores_before.json`、07b 缺 web 路由）、`test_factor_weight_engine` 2、`test_realtime_intraday_integration` 4、`test_sl_dev027_alpha101_academic` 5、`test_window_end_caliber` 1（C5）。
- 3 条落在本单改过测试文件里的失败，**基线同集**，归因：
  - `test_05b`：缺 `data/dsdev013/scores_before.json`（数据缺口，与本单代码无关）；
  - `test_07b`：web 路由表未构建（`未找到 factor_weights_snapshot 路由`，既有环境缺口）；
  - `test_C5`：陈旧断言——生产库 h5 有 **203** 行 `window_end IS NOT NULL`（含 2010 年 `b3_pointintime`），`as_of=2026-09-01` 不再返回 `{}`。**非本单引入**（`load_icir_from_validation` 未改；基线同样失败）。
- 交付件宣称的 4 条「转绿」独立验证：`test_decision_date_ar068::test_D1`、`test_factor_weight_adaptive::test_07/test_10`、`test_window_end_caliber::test_A8` 在基线树均失败、在 patched 均通过；`test_decision_date_ar068.py` 全文件 **8 passed**，新单测 **13 passed**。

---

## §三 三必答声明复核

| 必答 | 本单声明 | 复核结论 |
|---|---|---|
| 数据口径声明 | 未动数据清洗/填充逻辑；只改建表语句与取数入口 | ✅ 一致（diff 无填充/清洗代码） |
| 指标来源声明（R4） | 未动指标计算；盘后/实时同源 | ✅ 一致（diff 未触 `indicators/` 与实时模块） |
| 未成交/未执行记录（R9/R10） | 不涉及回测/信号执行 | ✅ N/A |

---

## §四 红线与约束（R1–R12 + R11.1）

| 红线 | 判定 | 依据 |
|---|---|---|
| R1 数据不得造数 | ✅ 不触碰 | 只改建表/取数/判据；`window_end IS NULL` 不消费，未造行 |
| R2 滑点显式建模 | — N/A | 不涉及回测成交 |
| R3 样本外不得重复使用 | — N/A | 不涉及策略验证 |
| R4 指标不得双管线 | ✅ 不触碰 | 未改 `indicators/` 与实时链路 |
| R5 口径对齐先于执行通道 | ✅ | `window_end`/`holding_period`/`source` 口径与 AR-068 一致；`validation_reader` 只读 |
| R6 预注册/试验次数 | — N/A | 不涉及因子试验 |
| R7 未提交=未交付；不采信自述 | ✅ | 交付件 + patch + 回执齐；本报告全部独立重跑 |
| R8 计划字段开仓前写入 | — N/A | 不涉及交易计划 |
| R9 IS 分解不排除未成交 | — N/A | 不涉及回测分解 |
| R10 模拟盘 | — N/A | 不涉及 |
| R11 复核不得代写 | ✅ | 本报告由测试/质量会话独立产出 |
| R11.1 批量索引须交付+复核双同步 | ⏳ PM 动作 | 本单**不改索引**；索引 #682/#683 的状态推进由 PM 按 R11.1 执行 |
| R12 策略线禁 DS 前缀 | ✅ | 本单系统线 DS-*，未产生策略线编号 |

---

## §五 结论

### **PASS_WITH_CAVEAT（放行，附 5 条 caveat）**

**通过理由**：B1–B6 全部独立通过；A1/A2/A3/A4/A6/A7 与 R1/R3/R5/R6 判据实测满足；生产库零写入；新增失败 = 0；交付件自曝项与实测一致，无隐匿。

### Caveat（不影响本单放行，须 PM/架构跟进）

| # | 内容 | 性质 | 建议 |
|---|---|---|---|
| **C1** | **O-1「消费侧口径归一」只完成一半**：`validation_reader.py` 已提供且语义正确，但 `engine.load_icir_from_validation` / `pipeline` / `cross_section` **仍各自写 SQL**，新入口尚未接线。A3 字面「提供单一入口」通过；O-1 的「统一」未落地。 | 范围/接线缺口 | 立 follow-up 单：三处消费改为调用 reader（现有 `load_icir` 排序语义已与 reader 一致，缺 `id DESC` 末位兜底，迁移风险低） |
| **C2** | **A5「实库 admitted」不可满足**：生产 caveat 含 `not calibrated`，与 A5 同条 caveat 前置/R2 冲突；且 registry 无 `effective` 列，「登记=admitted」为推断语义。 | 判据冲突/语义待裁 | 架构确认 registry 准入语义；A5 验收改为「临时库（清 caveat）admitted + 实库 pending」或在后续单清 caveat |
| **C3** | **索引漂移未归零**：`init_schema` 新建库无 `ux_fv_factor_hp_source_decision_date`（生产有）。 | 残余 schema 漂移 | 后续单把该部分唯一索引补进 `init_schema`（注意：A7 禁的是「每因子唯一」，非此索引） |
| **C4** | **`as_of` 只做前视过滤、无时效下界**：2010 年 `b3_pointintime` 行在 `as_of=2026-09-01` 下仍会被取为「最新」，C5 陈旧断言即暴露此语义。 | 语义边界 | 后续单裁决「时效窗口」是否应纳入 O-1；C5 断言随口径更新或另立测试维护单 |
| **C5** | 派单取证数字误差：F1「30 列」实测 29；O-3「604 行」实测 607（分布漏 3 条 post_close）。 | 派单文档误差 | PM 在索引/台账 R7 更正，不回改交付件 |

### 不建议打回的理由

上述 5 条均**不使本单验收判据失真**：C1 是范围外接线、C2 是判据自身冲突、C3/C4 是后续口径、C5 是派单文档误差；代码层实测无缺陷。打回只会让 O-2 的 registry 判据继续缺席。

---

## §六 可复跑证据（原始输出落点）

| 证据 | 命令 / 落点 |
|---|---|
| B1/A2 schema 与迁移 | `/tmp/qa334/b1_schema.py`、`/tmp/qa334/a2_migrate.py` |
| B2 取数唯一/前视/hp/只读 | `/tmp/qa334/b2_reader.py`、`/tmp/qa334/b2b_tie.py` |
| B3 admitted 判据 | `/tmp/qa334/b3_admitted.py` |
| B4 生产库只读 + 快照逐行 diff | `/tmp/qa334/b4_prod.py`（只读 URI，未写库） |
| B6 全量 patched | `/tmp/qa334/pytest_patched.log`（23F/586P/1S/0E） |
| B6 基线 23 node 对照 | `/tmp/qa334/pytest_baseline_nodes.log`（23F，集合与 patched 相同） |
| 失败集合 | `/tmp/qa334/failed_patched.txt` vs `/tmp/qa334/failed_baseline.txt`（diff 为空） |
| patch 完整性 | `git apply --check -R` rc=0；基线树 `git apply --check` rc=0；MD5 `b73d0214cf07b6c5e86103c1d1ba4953` |

> 临时库与基线树均在 `/tmp/qa334/`，结案同批删除；未在 `data/` 建任何副本。

---

## §七 边界声明（未做的事）

- 未改索引状态列、台账、交付件正文、粗评件正文（派单 §四-4 禁止）；索引 #682/#683 状态推进与台账回合由 PM 执行。
- 未判 gate / 未签字 / 未结案；本报告只给 R11 分档与放行建议。
- 未把 patch apply 进 PM 主仓（工作区本就含该改动，复核未新增文件）。

---

## §八 第二独立复核会话 · 补强注记（双通道 R11 交叉印证）

> **说明**：本节由**另一独立测试/质量会话**追加（探针落点 `/tmp/dsqa334/`，与上文 `/tmp/qa334/` 为**不同会话、不同夹具、不同复跑路径**）。两路 R11 由各自独立构造探针出发，**结论收敛于同一分档 PASS_WITH_CAVEAT**。R11 的价值恰在「两条互不依赖的证据链指向同一判语」，故本节作为交叉印证，不改动上文正文与 caveat 表。

### 8.1 独立复现的验收项（自造探针，未复用 §一–§四 夹具）

| 项 | 本会话独立实测（命令 `.venv/bin/python /tmp/dsqa334/b{n}_probe.py`） | 结论 |
|---|---|---|
| B1 | 新建 `/tmp/dsqa334/b1_empty.db` → `init_schema` → 列集比对只读生产库：fvr **29=29**（diff 集合为空）、registry **4=4** 含 `holding_period`；连续 init×3 集合不变（幂等） | A1/A2/R5 ✓ |
| B2 | 自造共存库 `(FTEST,h5)` **4 行 is_latest=1 共存**（静态 + 2 滚动 + 1 条 window_end NULL）+ h20 双胞胎：T1 唯一一行/T2 `as_of=10-30` 仅取 09-29（前视过滤）/T3 NULL 行不消费/T4 h5·h20 互斥/T5 同上下文恒等 id/T6 `window_end DESC` 滚动 11-20 胜/T7 同窗口静态优先/T8 批处理每因子唯一无跨 hp | A3/R4/R6 ✓ |
| B3 | 5 个独立空库直调 `engine._factor_library_status`：registry 空+passed=1→**pending**（R1 反）/registry 有 171→admitted（R1 正）/最新 caveat 含 `not calibrated`→**pending**（R2 前置优先）/registry={171}+040/144 passed=1→admitted 集合仅 {171}、passed 原值仍=1（R3） | A5/R1/R2/R3 ✓ |
| B4 | 生产库经 **backup API 合并 WAL** 取当前态（主文件 mtime 14:03、`-wal` 88MB@17:17）：id 1335/1336/1337 现 **is_latest=0·passed=1**、`is_latest=1∧passed=1`=**0 行**；**逐行 diff 快照→当前**：仅 +3 行（id 2565/2566/2567）、−0、改 3 行（**全是 `code='CROSS_SECTION'` 静态行 is_latest 1→0，passed 未动**） | 三行降级=DS-DE-299（#688），非本单；passed 保真 ✓ |
| B5 | `grep -rn UNIQUE src/` **0 命中**；工作区 `src/`+`tests/` 足迹恰 10 文件；`slde127`/`weight_adaptive` 零改动；生产库 sha `9c2f3839…`/mtime 14:03 复核后不变、`-wal`/`-shm` 17:17 未被触发 | A7/零写库/零越权 ✓ |
| B6 | 同机同库（`git worktree add --detach … ed5acf8` + `data` 符号链接）跑 **baseline vs patched** 全量，按 nodeid 集合差判定：`patched_failed − (baseline_failed∪baseline_error) = ∅` | **新增失败 = 0** ✓ |

### 8.2 与上文一致、且本会话二次确认的两点

- **C3 索引漂移**：本会话独立测得——生产库 `factor_validation_results` 有 `ux_fv_factor_hp_source_decision_date` 索引，而 `init_schema` 新建库**索引集为空**（`sqlite_master type='index'` 返回 0 行）。列已对齐、唯一索引未随建表语句回写，属**残余 schema 漂移**，与 C3 判定一致；补该索引不触 A7（A7 禁的是「每因子唯一」）。
- **C5 数字时效**：本会话当前实测 = 列数 **29**（派单 F1「30」笔误）、`window_end IS NOT NULL` **607**（派单 O-3「604」，其自身分布 597+4+3+3 即 607）。与 C5 判定一致。

### 8.3 一处需 PM 留意的「时效」旁证（不推翻结论）

本会话 `ed5acf8` 基线工作区对**当前生产库**跑全量得 **28 failed / 11 error**，与 §六 记录的基线 23 failed 存在 +5 差异。差异恰为 §B6「FIXED 5 项」中受生产库内容驱动者（`test_D1` / `test_07_read_only` / `test_A8` / `test_whitelist_mtime` / `test_10_load_icir`）——**基线失败集合本身随生产库被 DS-DE-* 移动而变**，正印证 C5/§四「数字时效」。无论基线取 23 还是 28，**两路均证 `patched ⊆ baseline`、新增失败 = 0**，结论稳健。

### 8.4 本会话边界

同 §七：未改索引状态列 / 台账 / 交付件正文 / 粗评正文；未判 gate、未消耗 R3、未碰 SL-*、未动 orchestrator 骨架；生产库全程只读（含 backup API，未 checkpoint，`-wal`/`-shm` 未被触发）。本会话另落两件 DONE 回执（`orchestrator/v1/sessions/qa/DONE_DS-QA-334.md` · `DONE_DS-DEV-353.md`），此前不存在、由本会话补齐。

*第二独立复核会话 · 测试/质量 · 2026-12-22 · 探针 `/tmp/dsqa334/`（与 §一–§六 `/tmp/qa334/` 互不依赖）*
