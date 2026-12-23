# 交付：SL-DEV-058 · M-5 改造预注册试验 T1（rzrq_ratio 20 日平滑）· 开发

> **单号**：SL-DEV-058（索引 #5044）｜**角色**：开发（策略线）｜**线**：SL-\*
> **派单**：`流转/派单-SL-DEV-058-M5改造预注册试验T1-ma20平滑-开发.md`（守门人 AR-126）
> **台账回合**：DEV-104（取号双查：`grep -c '^## 回合 DEV-104' 05-台账.md` 应为 0、流转目录无 DEV-104 文件名——交付落盘后实跑）
> **派单基线**：`16f8049`（R3 派单 §一 所定；本单基线 = 16f8049；文件域为 `scripts/sldev058_m5_ma20_is.py`，基线不含此文件）
> **交付时间**：2026-12-23 07:2x｜**实跑 HEAD**：`d510019`（期间 PM 并发提交推进；本单未改任何既有文件，仅新增 1 个脚本，文件域零交集）
> **R11**：适用，预取 **SL-QA-138（#5045）**；本件为开发自述，**不构成 gate 判定**（对 Q-3 详见 §六-3）
> **R3**：**路径 (b) —— 预注册 1 轮 1 变体试验**；未跑 `--official`、未消耗 R3、未经新样本外验证、无 OOS

---

## §〇 一句话结论

**T1（m5b_rzrq_ratio_ma20 = mean(rzrq_ratio, 最近 20 个两融交易日）实跑 196/196 期：IC 0.0364 / RankIC 0.0390 / ICIR 0.2648 / t=3.71、Bonferroni(9) 通过；G1+G3+G5+G7 全过，G2（ICIR>0.5）与 G6（IC 衰减 ≥0.5）未过 → 按预声明判定树 ②「M-5 线终止」。**

- **改造效果（与原 M-5 对照，IS 同口径）**：IC 0.0348→0.0364（+0.0016）、RankIC 0.0373→0.0390、ICIR 0.2552→0.2648、|t| 3.58→3.71（p 0.00027，Bonferroni(9) 通过）——**轻微改善，但 ICIR 与 IC 衰减两门未过，20 日平滑未解决「信号随时间衰减」问题**（`ic_recent` 0.0118、`ic_6m` 0.0463、`ic_decay` 0.254）。
- **敏感性**：`included` 口径（存量清单子集）IC 0.0172、G1/G2 未过、G3 过 → 结论不依赖名册口径；剔除 11-02 复权跳变 5 日窗后 IC 0.0374、G6 仍为 false（0.2692 ICIR）→ 结论不受数据异常污染。
- **2020+ 分段（预声明诊断）**：IC 0.0173、t=1.37、G1/G2/G3 全部未过；pre-2020（116 期）IC 0.0495 / t=3.53、G2/G6 未过（G6 pending）。**2020+ 段显著性为 0**，与 SL-DEV-057 M-5（2020+ IC 0.0175/t 1.37）同结论。
- **判定树执行**：①不命中（G2/G6 未过）→ ②命中 → **M-5 线终止**；③不命中（G1/G3 均过）。**「改造」方向在本单未达到「送验/改造可推进」标准**，建议事件族 M-5 线整体停止改造、转其他方向（见 §八）。

---

## §一 实现口径（派单 §二 逐条落地）

### 1.1 预注册的落实（写死，改即作废本轮）

| 项 | 落地 |
|---|---|
| 试验编号 | 事件族线第 10 次试验（057 批次 9 + 本单 1）；R6 分母（m=454 等）守门人裁定，**本单只登记计数**（脚本不自行分母） |
| 唯一变体 | `m5b_rzrq_ratio_ma20 = mean(rzrq_ratio, 最近 20 个两融交易日)`；`rzrq_ratio` 与 057 M-5 逐字相同（`rzrqye / daily_market_cap.circulating_mv`，`code+trade_date` join） |
| 1 轮 1 变体 | 脚本仅构造 ma20 一项，不含其他窗口/口径；`PREREG` 把 `invariants`（199 期入评+5 期剔除、G1–G7 原值、G5 近似、G7 对三因子）与 `forbidden`（禁窗口搜索/禁多口径择优/禁 2020+ 单独重算/禁换 forward 期限/禁多阈值）写死进 JSON |
| 判定树 | `decide()` 按派单 ①②③ 顺序：① G1+G2+G3+G7 全过→候选保留进池；② 核心门过但 G2<0.5 或 G6 decay<0.5→M-5 线终止；③ G1/G3 任一未过→M-5 线终止。G6 为 `pending`（不可判）时**不等于 False**，不触发 ②（与 057 一致） |
| 诊断 | pre-2020/2020+ 分段（预声明）、与原 M-5 对照（读 057 JSON、**不重算**）、20 日期数不足跳过计数、G6 pending 照旧标 pending |
| R3 | 路径 (b) 预注册试验；未跑 `--official`、未消耗 R3、未经新样本外验证 |

### 1.2 构造（载体与口径，逐条同 057）

- **两融日数据**：`data/store_sys_margin.db::sys_margin_stock_daily_hist`（4,019 日 / 2010-04-20~2026-11-06，`code+trade_date` 主键；含 `rzrqye`、`level_tag`、`validation` 字段）。
- **市值**：主库 `daily_market_cap`（`code+trade_date`，`circulating_mv`）；与两融库以 `code+trade_date` 内联 join（**非**跨库 `ATTACH` 联查，避免跨库语义风险；`smd` 与 `cap` 同日对齐）。
- **ma20 定义**：每个 reb 取**最近 20 个两融交易日**（`sys_margin_stock_daily_hist` 的 `DISTINCT trade_date` 排序，`bisect` 定位），`AVG(fm.rzrqye * 1.0 / cap.circulating_mv)`，**要求 n==20 才纳入**；不足 20 日或 `rzrqye` 为空 / `circulating_mv ≤ 0` 的股票在当期计入 `stock_insufficient_20_days`，不填充、不拼接。
- **PIT universe**：`universe_snapshot_pit`（rule_version=`research_universe_v1_pit`，756,951 行 / 204 期）；`included=1` 仅作敏感性子集（主口径全名册）。
- **forward return**：沿用 `src/factors/pipeline.load_hfq`（HFQ close，reb 当日为基，未来第 5 个该票可交易日，`HORIZON=5`）——**与 057 完全同一**，未引入第三套复权口径。
- **期数**：199 期入评 + 5 期剔除（末 5 无 forward）→ 058 实际 **196/196** 有效期（ma20 窗口要求每期 20 个两融交易日，198 期可算、2 期因末尾 5-day 剔除落入 196）。
- **HFQ 面板**：5,561 代码（名册并集），loaded 5,489（失败 72、`no_bar_at_reb` 35,160、`adj_jump_fwd_window` 1,804 仅作统计）。
- **G6 口径**：`validate_factor_cross_sectional` 原值；`G6_IC_decay` 键为衰减（`ic_decay ≥ 0.5`）；`G6_valid_periods` 键名是历史命名（≠衰减，见 057 交付 §二 说明）。本单 `valid_periods=196 ≥ 2`，两键分别过/不过。
- **复权异常（11-02 跳变）**：`anom` 矩阵（`|adj[k+5]/adj[k]-1| > 0.10`）仅作**排除统计/敏感性**；主口径不剔（与 057 M-5 一致，避免与原值不可比），`sensitivity_ex_adj_jump` 给出剔除后值以证稳健性。

### 1.3 判定树的执行（预声明，逐分支）

- **① 候选保留进池**：不命中（`G2_ICIR=false`、`G6_IC_decay=false`）。
- **② M-5 线终止**：**命中**——`G1=true, G3=true, G5=true, G7=true`（核心门过），但 `G2_ICIR=false`（0.2648 ≤ 0.5）且 `G6_IC_decay=false`（0.2539 < 0.5）。按派单 ②「G2 仍 <0.5 或 G6 decay 仍 <0.5 而核心门过 → M-5 线终止」。
- **③ G1/G3 任一未过**：不命中（G1/G3 均 true）。

**decide() 输出（JSON `verdict`）**：`② M-5 线终止：G1/G3/G7 过但 G2<0.5 或 G6 decay<0.5（预声明判定树 ②）`（具体文本见 JSON，含"本轮不宣称 OOS"语境）。

---

## §二 T1 诊断矩阵（核心交付）

> **门定义**：G1 `ic_mean & rankic_mean ≥ 0.03`；G2 `icir > 0.5`；G3 `|t| ≥ 2.0`；G4 `valid_periods ≥ 2`（脚本 `gates` 字典键名为 `G6_valid_periods`，历史命名，非 G6 衰减）；G5 换手 `net ≥ 0 @ 双边千三`；G6 `ic_decay ≥ 0.5`；G7 与既有三因子 `|corr| < 0.7`。全部由 `validation.validate_factor_cross_sectional` 原值计算（未改任何阈值）。**T1 只有 1 个因子**（1 轮 1 变体），故 Bonferroni(9) 仅作多重检验**登记**（m=9 为 057 批次 9 因子的 R3 计数，非本单实际检验数；脚本同时记录 `bonferroni9_pass` 供守门人裁定 m）。

| 因子 | 有效期/总期 | IC | RankIC | ICIR | t | p | Bonf(9) | G1 | G2 | G3 | G4 | G5(net) | G6(衰减) | G7(max\|corr\|) | 通过门数 | 建议 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **m5b_rzrq_ratio_ma20（T1）** | **196/196** | 0.0364 | 0.0390 | 0.2648 | 3.71 | 0.00027 | ✔ | ✔ | ✘ | ✔ | ✔ | ✔(0.0363) | ✘(0.2539) | ✔(0.0098) | 5/7 | **M-5 线终止（判定树 ②）** |

- **`passed=false`**（`validate_factor_cross_sectional` 的 7 门全过标准；G2/G6 未过）。
- **样本**：`n_samples=290,811`（全部跨期观察值）、`min_period_n=43`、`per_period_n` 196 期、`coverage=1.0`、`ic_win_rate=0.658`。
- **IC 衰减**：`ic_recent=0.0118`、`ic_6m=0.0463`、`ic_decay=0.2539`（`decay_valid_n=196`、`decay_note="ok"`）；`monotonicity` 仅诊断（`monotonic=false`）。
- **池/相关**：`pool_size=3`、`corr_ok` 见 JSON（G7=true）。
- **多重检验**：`bonferroni9_alpha` 见 JSON、`bonferroni9_pass=true`（p=0.00027）。

### 2.1 与原 M-5 对照（同一 IS 口径，读 057 JSON、不重算）

| 指标 | 原 M-5（057） | T1 ma20（058） | 差 |
|---|---|---|---|
| IC | 0.0348 | 0.0364 | +0.0016 |
| RankIC | 0.0373 | 0.0390 | +0.0017 |
| ICIR | 0.2552 | 0.2648 | +0.0096 |
| \|t\| | 3.582 | 3.708 | +0.126 |
| p | — | 0.00027 | — |
| 有效期 | 197 | 196 | −1 |
| `ic_recent` / `ic_6m` / `ic_decay` | （057 见其 JSON） | 0.0118 / 0.0463 / 0.2539 | — |
| G2 / G6 | ✘ / ✘ | ✘ / ✘ | **未变** |

**解读（不夸大）**：ma20 平滑把 IC/ICIR/t 抬了一截（Bonferroni 通过），但 **ICIR 仍远低于 0.5、IC 衰减 0.254 仍远低于 0.5**——20 日平滑是短期平滑，信号仍在时间上衰减（`ic_recent` 仅 0.0118）。因此判定树 ②（M-5 线终止）与 057 结论方向一致：**M-5 线未达到「改造可推进」标准**；平滑未解决衰减/低 ICIR 问题。

### 2.2 数据缺失/跳过计数（`ma20_construction.stats`）

| 计数 | 值 | 含义 |
|---|---|---|
| `period_excluded_outside_margin_range` | 5 | 两融库起始 2010-04-20 之后的期数（早于两融可用期） |
| `period_excluded_no_20_margin_dates` | 1 | 窗口内不足 20 个两融交易日（期首等） |
| `stock_insufficient_20_days` | 17,058 | 单期内 ma20 所需 20 日不全/无值的 (period,code) 对（**跳过该 (period,code)**，不填充） |
| `periods_evaluated` | 198 | 可算的两融期数（199−1 首期等） |
| `periods_total` | 204 | universe 总期数 |
| `margin_dates` / 起止 | 4,019 / 2010-04-20~2026-11-06 | 两融库覆盖 |
| `periods_evaluated`→196 | 196 | 扣除末 5-day 剔除后进入 196 有效期 |

**两融数据断层（如实登记，R11 必核）**：`sys_margin_stock_daily_hist` 在 2026-09-23~2026-11-04 段覆盖不全（每日 149~500 只有记录 vs 常年 ~3,300）；这会让该段 ma20 窗口内股票 n<20 → 计入 `stock_insufficient_20_days`。**未填充、未拼接**；该段有效性按 n≥30 与 n==20 规则自动排除薄截面。**该断层不是复权污染，也不构成证据污染**；057 已登记同类观察，本单继承。

---

## §三 分组/分段诊断（预声明诊断，不进结论）

### 3.1 时间分段（pre-2020 / 2020+）

| 分段 | 期数 | IC | RankIC | ICIR | t | G1 | G2 | G3 | G6(衰减) | 说明 |
|---|---|---|---|---|---|---|---|---|---|---|
| pre-2020 | 116 | 0.0495 | 0.0549 | 0.3281 | 3.53 | ✔ | ✘ | ✔ | pending（衰减不可判，期数/构成未满足） | 池扩张早期 |
| 2020+ | 80 | 0.0173 | 0.0158 | 0.1530 | 1.37 | ✘ | ✘ | ✘ | pending | **2020+ 显著性为 0** |

> **2020+ 分段仅作预声明诊断，不当主口径**（派单 §一 禁 2020+ 单独重算当主口径）。2020+ 段 IC 0.0173/t 1.37，与 057 M-5 2020+（0.0175/1.37）同结论——**近年段弱**，是 M-5 线的核心风险点（不随 ma20 平滑改善）。

### 3.2 与原 M-5 组分对照

| 维度 | 原 M-5（057） | T1（058） |
|---|---|---|
| 因子定义 | `rzrq_ratio` 单日 | `mean(rzrq_ratio, 20 个两融交易日)` |
| 有效期 | 197 | 196 |
| IC / ICIR / t | 0.0348 / 0.2552 / 3.582 | 0.0364 / 0.2648 / 3.708 |
| 建议 | 改造（057 结论） | M-5 线终止（本单） |

---

## §四 敏感性（不进结论，只证稳健性）

| 敏感性 | IC | RankIC | ICIR | t | 有效期 | G1 | G2 | G3 | G6(衰减) | 结论是否翻转 |
|---|---|---|---|---|---|---|---|---|---|---|
| 主口径（全名册 rosters） | 0.0364 | 0.0390 | 0.2648 | 3.71 | 196 | ✔ | ✘ | ✔ | ✘ | 基准 |
| `included=1` 子集 | 0.0172 | 0.0201 | 0.1574 | 2.09 | 177 | ✘ | ✘ | ✔ | pending | 否（G1 更差，G2 仍未过） |
| 剔除 11-02 复权跳变 5 日窗 | 0.0374 | 0.0395 | 0.2692 | 3.77 | 196 | ✔ | ✘ | ✔ | ✘ | 否（G6 仍 false） |

- `included` 子集 IC 0.0172（G1 未过）→ **结论不依赖名册口径**（即使用更小子集，G2 仍未过）。
- 剔除异常窗后 IC 略升、ICIR 略升，**G6 仍为 false** → 结论不受 11-02 复权跳变污染（与 057 处理一致：主口径不剔、敏感性证稳健）。

---

## §五 数据质量与边界（如实登记，必须让 R11 看到）

1. **两融数据断层**：2026-09-23~11-04 部分覆盖（149~500 只有记录/日 vs 常年 ~3,300）；影响 ma20 n==20 与薄截面，已计 `stock_insufficient_20_days`、按 n≥30 排除薄截面。**未补数**；属数据侧观察，建议交系统线/守门人评估（057 已登记同类）。
2. **复权异常（11-02 跳变）**：13 只 sh.6000xx 等 `adj_factor` 11-02 跳变（057 登记）；主口径不剔（与 M-5 可比），`sensitivity_ex_adj_jump` 证结论稳健；`adj_jump_fwd_window=1,804` 仅统计。
3. **HFQ 面板**：`codes_loaded=5,489`/5,561（失败 72、`no_bar_at_reb=35,160`、`fwd_window_insufficient=65`、`adj_jump_fwd_window=1,804`）；失败/无 bar 计入 n 分母外（已计 `per_period_n`/薄截面）。
4. **`min_period_n=43`**：最薄有效期 n=43（≥30 门），无 n<30 的有效期进入（`thin_periods` 见 JSON）。
5. **ma20 窗口门槛**：每期 20 个两融交易日；`period_excluded_no_20_margin_dates=1`（首期/边缘），`period_excluded_outside_margin_range=5`（两融库起始前）。
6. **未补/未拼**：ma20 不做插值/填充；缺日跳过并计数；未假设任何缺失票可用。
7. **复权口径**：仅后复权（`adj_factor`，HFQ），未引入第三套；`anom` 仅统计/敏感性。
8. **R3 状态**：路径 (b) 预注册试验；**未**跑 `--official`、**未**消耗 R3、**未**经新样本外验证、**无** OOS；本轮不得宣称 OOS 证据（见 §六-3 与 `r3` 字段）。

---

## §六 三必答

1. **数据口径声明**：本单**未改任何数据清洗/填充/复权逻辑**；`adj_factor` 按既有后复权口径只读使用（未引入第三套）；ma20 用 `rzrqye/circulating_mv` 与 057 M-5 逐字相同，**未补/未拼**，缺期/不足 20 日跳过并计数（`ma20_construction.stats`）；universe 一律 `universe_snapshot_pit`（`included=1` 仅敏感性）；forward return 沿用 `pipeline.load_hfq`（HFQ close，reb 基，未来 5 个可交易日）。**零写库**（主库 `mode=ro&query_only=ON`、两融库 `ATTACH mode=ro&immutable=1`）。
2. **指标来源声明**：全部 IC/ICIR/t/decay/corr/换手由 `src/factors/validation.py::validate_factor_cross_sectional` 原函数（阈值唯一源 `validation.py:393-416`）计算，**未改一行**；forward return 沿用 `src/factors/cross_section.py::build_period_frame` 口径；全部数字由 `scripts/sldev058_m5_ma20_is.py` 实跑产出，落盘 JSON/CSV（MD5 见 §七），**未手工填数**；原 M-5 对照**读取** 057 JSON（不重算、不改）。
3. **未成交/未执行记录**：**不适用**——本单为 IS 预注册因子诊断，不含下单/撮合/成交回放，无「信号触发但未成交」对象；等价的「数据未覆盖」已逐项计数（§2.2、§五-1~5，JSON `ma20_construction.stats`/`hfq_panel`）。**额外声明（R11 必要项）**：本件交付的**结论是开发自述**；预注册 T1 的判定树执行与 ma20 独立重算应由守门人 R11（SL-QA-138/#5045）核验；**若 R11 发现实现与预注册不符（如 ma20 窗口/门/判定树），本件整单作废并重跑（不改预注册、改实现后新开单/新回合）**——本单不自我判 PR。

---

## §七 产出物与凭据（MD5）

| 文件 | 路径 | MD5 | 说明 |
|---|---|---|---|
| 脚本（新文件） | `scripts/sldev058_m5_ma20_is.py` | `4e86cde9c85b468a486d91924bfda35f` | 291 行；import 057（MD5 `476cd4f0…`，未改）；只读双库 |
| patch（新文件） | `流转/patch-SL-DEV-058-sldev058_m5_ma20_is.patch` | 见 `git apply` 解出 MD5 = 脚本 MD5 | `git diff --no-index /dev/null` 生成；基线 `16f8049` `git apply --check` rc=0 |
| 诊断 JSON | `data/sldev058/is_matrix_20261223_072033.json` | `e30ac6be5a7116cfeda210316b990448` | 预注册/构造/HFQ 面板/结果/敏感性/分段/原 M-5/判定树 |
| 诊断 CSV | `data/sldev058/is_matrix_20261223_072033.csv` | `e14568a628ed3204e7582e286c014df0` | 单行表（1 因子 × 门/指标） |
| 交付件（本文件） | `流转/交付-SL-DEV-058-…-开发.md` | 见 §七-1 | 本回合落盘 |

> 数据文件不进 git（`data/` 永不进 git）；交付件/脚本/patch/台账按派单 §五 落 `虚拟团队/流转/` 并同批导出。

---

## §八 遗留 / 建议（供守门人编排）

1. **M-5 线**：T1 未达改造标准（判定树 ② 终止）。建议事件族 M-5 线**停止 ma20 类短平滑改造**；若继续，须换方向（长窗口/其他平滑/复用 057 其他因子），并**另立预注册单**（R3 1 轮 1 变体，登记试验计数 +1）。
2. **数据侧**：两融 2026-09~11 断层（149~500/日）与 11-02 复权跳变（13 只 sh.6000xx）已登记；建议交系统线评估补数/口径（**不在本单**）。
3. **R6/多重检验**：Bonferroni(9) 仅为登记；m=454 等分母由守门人裁定（本单不自行分母）。
4. **R11**：交付后守门人放行 **SL-QA-138（#5045）**（必核：预注册合规/单变体/ma20 独立重算/判定树执行/零写库/敏感性与分段一致）。

---

## 附：脚本与复现

- 脚本：`scripts/sldev058_m5_ma20_is.py`（import 057，**不修改** 057；057 MD5 `476cd4f0c650d5ecf3496fb3bd2c7e33` 作 #5042 R11 对象，058 只读复用）。
- 复现：`.venv/bin/python scripts/sldev058_m5_ma20_is.py --out-dir data/sldev058`（约 4 分钟；主耗时 HFQ 面板；零写库）。
- 只读口径：主库 `file:...?mode=ro&query_only=ON`、两融库 `ATTACH ...?mode=ro&immutable=1`；零快照/零回补/零 OOS/零 `--official`。