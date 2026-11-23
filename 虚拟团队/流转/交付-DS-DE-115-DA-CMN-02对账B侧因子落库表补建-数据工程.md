# 交付 · DS-DE-115 · DS-DE-108 第2项 B 侧逐票因子落库表补建（方案① · 数据工程·系统线）

> **单号**：DS-DE-115 · **承接**：数据工程（真独立会话）· **执行时间**：2026-11-20 16:5x~17:3x
> **性质**：实施单——落实架构 `DS-AR-050` 并案项，为 de038 跨源对账第2项补 B 侧对拍源
> **台账回合**：DE-133 · **证据**：`data/dsde115/` · **交付件**：本文件

---

## 一、结论（人话版）

**第2项「指标一致性对账」的死结已打通：B 侧逐票因子落库表建成并灌入 2728 只真实数据，对账脚本改为真实对拍，验证「能出 PASS、也能抓出 MISMATCH」两条路都通。**

但要如实说清一件事：**今天下午这一次实跑，第2项的结果仍然是 NOT_RUN——这是正确且诚实的结果，不是失败。** 原因：对账要"同一天两侧都有数据"才能比，A 侧实时快照目前只有 11-20，而 B 侧生产库最新只到 11-19（11-20 当日数据要等盘后管道入库，属 DS-DE-117 在途工作）。**跨源比对绝不用 11-19 的因子去冒充 11-20**（那就是造数）。真实 PASS/MISMATCH 实测值要等 11-21 盘后两侧同有 11-21 数据时补跑 de038 才产出——这与派单 §六、架构 AR-050 的 R5 闭环路径完全一致。

为证明"改造后管道真能出结果"（而不是又一个永远 NOT_RUN 的花架子），做了 dry-run：对 40 只票用当日独立重算当 A 侧、与落库 B 侧对拍 → **920 对全部一致、0 误报**（PASS 路径通）；再人为注入 3 处 1% 扰动 → **3 对精确抓出 MISMATCH**（告警路径通）。凭证 `data/dsde115/dryrun_parity_output.log`。

## 二、§四 安全阀 5 项自检（先做后动，全绿后才建表改脚本）

产物 `data/dsde115/precheck.json`，探测脚本 ×3、原始输出 ×2 在 `data/dsde115/`。

| # | 自检项 | 判定 | 关键事实 |
|---|---|---|---|
| 1 | 表落点/越权 | **GREEN** | 落 `store_sys_realtime.db`（A 侧同库），**不选生产库**——生产库连新增表 DDL 都不发生，mtime 14:17:57 全程未变＝最强零写证据；同库建表先例 DS-DE-108 已获复核 PASS_WITH_CAVEAT |
| 2 | B 侧写入源 | **GREEN（附硬前提标记）** | 自建盘后作业 `dsde115_post_close_factors.py`，复用 `src.indicators.compute_all` 唯一入口（R4），全池 2731 只 ≈40s/日，不拖慢现有管道。⚠️ 如实标记：`stock_daily` 近 10 个交易日 `adj_factor` **100% NULL**（每票 5216~5218 行全空）——该缺口同时卡住 de038 第3项（复权对账），归 DS-DE-117/adj 回填链，非本单范围，已上报 |
| 3 | 成本测算 | **GREEN** | 全历史回填（483日×2700票≈130万行）估算 8.7h/400~900MB → **不回填**（派单 §3.1 明文禁回填，且对账只需 A 侧 30 日保留窗）；增量落库 ≈2.2MB/日、30 日保留 ≤70MB |
| 4 | R4 同源 | **GREEN（绑定口径契约）** | 键集：A/B 23 因子 **identical**。数值口径实核：取 A 侧 11-20 三只票 factor_json，用 **raw 未复权路径**重算 → 23/23 逐值完全吻合（rel=0.0）→ 锁定契约 **B 侧口径 := raw + compute_all**；敏感度地图证明若误用 hfq，`macd_dea` 末值偏差高达 37.6% → 必现 100% 假 MISMATCH（DS-DE-112 同型坑，已绕开）。表内 `price_caliber='raw'` 列固化防漂移 |
| 5 | 写入时机 | **GREEN（附依赖）** | 11-21 盘后链：DS-DE-117 入库当日 → 本单因子作业落 11-21 → A 侧快照 → 15:30~16:30 补跑 de038。11-20 期 B 侧物理不可得 → 如实 NOT_RUN（不顶替） |

## 三、实施内容

### 3.1 建表（`scripts/dsde115_create_factors_table.py`）

`store_sys_realtime.db.post_close_daily_factors`，主键 `(code, trade_date)` UPSERT 幂等，30 自然日保留（与 A 侧对称）：

| 字段 | 语义 |
|---|---|
| `code` / `trade_date` | 标的 / 交易日 |
| `factor_json` | 23 因子末值 JSON（键集与 A 侧同构） |
| `price_caliber` | `'raw'` 列级固化（precheck §4 绑定契约，防口径漂移；de038 对拍拒收非 raw 行） |
| `source_tag` | `post_close_pipeline_raw`（如实：盘后管道读生产库派生，非独立第二数据源） |
| `hist_rows` / `as_of` / `ingested_at` / `note` | 计算窗口行数 / 数据截至日 / 落库时刻 / JSON 留痕 |

留痕：建表前实时库备份 md5 `ce4bdd1d…` → 建表后 `c3f65428…`；schema md5 `a5cf9da2712655203e651d9d5ab78063`；`create_table_summary_20261120_171821.json`。**建表时零数据行**（R1）。

### 3.2 B 侧盘后落库作业（`scripts/dsde115_post_close_factors.py`）

- 路径：生产库 `stock_daily`（**mode=ro**）raw 未复权 OHLCV（含当日 post_close 行）→ `src.indicators.compute_all(freq='daily')` 唯一入口（**零旁路公式，R4**）→ 末值 JSON → UPSERT 新表。
- **防造数硬闸**：目标日 > 生产库最新日 → **exit 2 拒绝写入**（禁旧日期顶替）；当日无 post_close 行的票逐票跳过不写（de038 侧呈现 NOT_RUN）。
- 实跑（目标日=生产库最新 11-19）：**2728/2731 写入、3 只当日无行如实跳过、0 错误、39.5s**；凭证 `factor_job_summary_2026-11-19_172818.json`。

### 3.3 de038 第2项改造（`scripts/de038_parity_check.py`）

- L195~212 无条件 `cmp_notrun += 1` 死代码删除；B 侧改读 `post_close_daily_factors.factor_json`（拒收 `price_caliber≠'raw'` 行）。
- 对拍核心提取为模块级 `compare_factor_maps()`（单一逻辑来源，供 dry-run/单测复用）：逐 code 逐因子、仅共同键双侧非 NULL 才比、`rel=|A−B|/|A|`（A≈0 退用 |B|，双侧 0 一致）。
- **阈值 0.001 硬编码**：`THRESH.indicator_rel_parity=0.001`（派单取严，比 AR-049 契约 0.005 更严=不放宽；契约原值保留供追溯，差异已在 precheck §6 如实上报）。
- 状态语义：B 侧当日无行 → **NOT_RUN**（写明原因，不补默认）；有行则逐对统计出 **PASS/MISMATCH**，mismatch 逐票样例+归因字段（code/factor/A/B/rel）如实列明。
- 其余第 1/3~7 项逻辑零改动（diff 仅第2项+阈值一处新增）。

### 3.4 验证矩阵

| 验证 | 结果 | 凭证 |
|---|---|---|
| 对拍核心单测 12 用例（阈值边界/NULL/缺code/负值/多码） | **ALL PASS**（首轮抓到漏计 pair_pass 真 bug 已修） | `scripts/dsde115_test_compare.py` |
| dry-run 纯对拍 40 票 920 对 | **PASS 路径通**（0 误报，max_rel=0） | `data/dsde115/dryrun_parity_output.log` |
| dry-run 注入 3×1% 扰动 | **MISMATCH 路径通**（3 对精确抓出） | 同上 |
| 改造后 de038 真实运行 | 报告正常产出：第2项=NOT_RUN（11-20 B 侧物理无数据，诚实），第1/3/4 项维持 EXPECTED_GAP（既有缺口，非本单范围），第5/7 PASS | `data/de038/parity_report_2026-11-20T17-28-51plus08-00.json` |

## 四、留痕清单（DS-DE-008 范式）

| 项 | 值 |
|---|---|
| de038 改前备份 | `data/dsde115/de038_parity_check_backup_dsde115_20261120_171918.py` md5=`4700a9a7…` |
| de038 改后 md5 | `bc6a564f295e6d9c940dc926789409d0` |
| de038 diff | `data/dsde115/de038_parity_check_dsde115.diff`（179 行，全为第2项+阈值） |
| 实时库备份/前后 md5 | 备份 `store_sys_realtime_backup_createtable_20261120_171821.db`=`ce4bdd1d…`；改后 `c3f65428…` |
| 生产库 mtime 自证 | `2026-11-20 14:17:57` 全程未变（mode=ro 零写） |
| 既有产物 | `data/dsde108/`、`data/de038/` 历史报告未动（R7 只追加） |

## 五、验收口径对账（派单 §五逐项）

1. precheck 五项齐全无红灯 ✅（§二，绿灯判定依据全带实测凭证）
2. 表结构字段齐、键集同构、source_tag/as_of 如实 ✅（§3.1，identical=true + raw 口径实核）
3. 第2项真实对拍、阈值 0.001 未放宽、能出 PASS/MISMATCH ✅（§3.3/§3.4 dry-run 双路径实证；真实实测值等 11-21 补跑，见 §六）
4. 缺失如实 NOT_RUN、无造数、无「双源交叉验证通过」字样 ✅（全文零此表述；NOT_RUN 分支实跑验证）
5. 备份+diff+md5 齐、证据落 `data/dsde115/`、既有产物未改 ✅（§四）
6. 零越权：生产库零写、src/ 未改、未判 gate、未触 OOS、未升 admission ✅（生产库 mtime 不变自证；本单只读 `src/indicators/compute_all` 未改一行）

## 六、边界与后续（不越权声明）

- **补源 ≠ R5 闭环**：R5 死线闭环仍需 11-21 T+1 B 侧入库（DS-DE-117 链）→ 本单因子作业落 11-21 → 补跑 de038 四项全出实测值 → QA 独立复核（R11）→ PM 粗评。本单不做任何达标/闭环声明，不判 gate（0/23）、不触 OOS。
- **上报事项**：① `stock_daily` 近 10 日 `adj_factor` 全 NULL（de038 第3项与 hfq 类计算共同前置，归回填链）；② 阈值 0.001 与 AR-049 契约 0.005 的取严差异（建议架构知悉，未改契约）；③ 表字段契约按派单 §3.1 待 PM 转架构确认定稿，架构若有调整以 ALTER 方式追加。
- **每日操作序**（11-21 起，写入调度属 DS-DE-118/后续单范围，本单只交付作业本体）：盘后 T+1 生产库入库 → `python scripts/dsde115_post_close_factors.py`（缺省自动取生产库最新日）→ de038 批跑。
- 未起子代理；未写复核报告（R11）；未改 `00-任务闭环索引.md` 主表状态行。

**依据链**：`派单-DS-DE-115`；`裁定-DS-AR-050` §一并案/§三；`de038_parity_check.py` 原 L195~212；`交付-DS-DE-108`；台账 PM-397/398/399/401；`01-红线与约束.md` R1/R4/R5/R7/R11；`data/dsde115/` 全量证据。

——数据工程 · 2026-11-20 17:3x
