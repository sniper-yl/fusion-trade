# 复核报告：SL-QA-142 · SL-DEV-062 分钟线因子组合层策略化（14 预注册构造 × D/E 切分 × 暴露档）· R11 独立复核

> **单号**：SL-QA-142（#5053，策略线）｜**被复核**：SL-DEV-062（#5052）
> **承接角色**：测试/质量（独立 R11 会话）｜**报告回合**：QA-350｜**基线**：`7003057`
> **被复核交付件**：`交付-SL-DEV-062-分钟线因子组合层策略化-开发.md`（23,190B / mtime 2026-12-24 15:12:02 / MD5 `15fb1b6f10b6e0c16a4d76c0217f696f`）
> **R11.1**：本报告 mtime 晚于派单件 mtime 2026-12-24 12:42:16（见 Evidence Matrix E1）。
> **结论**：**PASS_WITH_CAVEAT**（C-1 ~ C-5，均不阻断交付事实与结论方向）
> **边界**：本复核只读、零写库、未消耗 R3、未判 gate、未签字、未 commit/push；全部结论为 IS 段证据，**未经新样本外验证，不构成实盘准入**。

---

## 一、三必答

### 1.1 数据口径

- **主库**：`file:data/fusiontrader.db?mode=ro&query_only=ON`（只读，未写）。
- **分钟线库**：`file:data/store_str_minute_history.db?mode=ro&immutable=1`（按 code 分块，未全表扫、未 integrity_check、未 count(*)）。
- **数据源**：分钟线 5,563 只（5,228 只有数据）→ HFQ 前复权面板（`s57.build_hfq_panel`，HORIZON=5、MIN_N=30，与 057/059/061 同口径）；因子 = 061 已落库 6 个（`m_intraday_rev_20d` / `m_overnight_mom_20d` / `m_downvol_share_20d` / `m_low_rv_20d` / `m_tail_rev_20d` / `m_amihud_20d`）。
- **零写库实测**：主库 mtime 前后均 `2026-12-23T22:03:39`；分钟库 mtime 前后均 `2026-11-27T10:52:38`；`protected_md5_match_dispatch = true`；`factor_validation_results` 行数 = 1,944（与交付 §1.3 一致）。

### 1.2 复现口径

- 三件套对比（复跑 vs 交付产物）：**数值字段相对差 ≤ 1e-12**（实测最大 1.20e-13）+ **门控判定一致**（`v1_e` 完全相等、`pass_count` 0/0）+ **中间量一致**（`quintile_series` 最大相对差 7.79e-13）。
- 全量复跑：隔离 worktree（基线 `7003057` + patch + `data/` 只读符号链接 + 拷入 sldev061）→ 独立执行 `scripts/sldev062_combo_strategy_is.py`，产出 `/tmp/slqa142r/out/combo_matrix_20261224_170555.json` 与 `bootstrap_20261224_170555.json`（bootstrap 产物 MD5 与交付**字节完全相等**）。

### 1.3 R3 声明

- **R3 路径 (b)**：仅用既有 IS 数据与已准入因子，未新开因子、未触发 OOS、**未消耗 R3**。
- 本复核自身亦未消耗 R3；未写任何库表；未改 `src/`。

---

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `md5sum 派单-SL-QA-142-…` | 派单件（本单权威） | `虚拟团队/流转/派单-SL-QA-142-分钟线因子组合层策略化与设计评估段切分-R11-测试质量.md` | 2026-12-24 12:42:16 | 6665 | `42b170369b3a8d90b29db20d52f04a54` |
| E2 | `md5sum 交付-SL-DEV-062-…` | 被复核交付件 | `虚拟团队/流转/交付-SL-DEV-062-分钟线因子组合层策略化-开发.md` | 2026-12-24 15:12:02 | 23190 | `15fb1b6f10b6e0c16a4d76c0217f696f` |
| E3 | `md5sum 粗评-SL-DEV-062-…` | 守门人粗评（AR-141） | `虚拟团队/流转/粗评-SL-DEV-062-分钟线因子组合层策略化-守门人.md` | 2026-12-24 15:37:57 | 12306 | `479c16a82574661bd657970c92e70448` |
| E4 | `md5sum patch-SL-DEV-062-…` | 补丁（^+@@=0、无 data/、单文件） | `虚拟团队/流转/patch-SL-DEV-062-分钟线因子组合层策略化-开发.patch` | 2026-12-24 15:08:41 | 36274 | `19a80c307dd194a55c751b86e1620194` |
| E5 | `md5sum scripts/sldev062_… + data/sldev062/*` | 脚本 + 交付三产物 | `scripts/sldev062_combo_strategy_is.py` / `data/sldev062/combo_matrix_20261224_145516.json` / `.csv` / `bootstrap_20261224_145516.json` | 2026-12-24 14:55:16 | 35321 / 117880 / 36950 / 4131 | `28b265a3205fb11b18e2881a9c297528` / `15f6e6da2f66e8dc464a4d8d49a8782c` / `0d74d0055c3b49c008db981bb5542bb8` / `e7fb526bdca4f624dbb2c8a65fcc455c` |
| E6 | `md5sum sldev061/059/057` | PROTECTED 三脚本未改 | `scripts/sldev061_minute_intraday_is.py` / `sldev059_b_family_window_is.py` / `sldev057_pead_margin_is.py` | — | — | `fe4f703bc75c73404765fa0f4d0511d5` / `282e523b14dec746f28d8afebe671b4d` / `476cd4f0c650d5ecf3496fb3bd2c7e33` |

---

## 三、11 判据逐项

### 判据 1 — 预注册合规：✔

- 切分点 D=2024-12-10~2025-12-31（259 交易日 / 52 期）、E=2026-01-05~2026-11-09（204 交易日 / 41 期），与派单 §2.1 一致（meta.eval_window 实测）。
- 池筛选规则：`IC>0 ∧ D段 ICIR≥0.15 ∧ D段 Bonf(6) p<0.05`，**p=erfc(|t|/√2)×6 单侧**（非 2×erfc）——逐行复算 t=ICIR×√n、p=erfc(|t|/√2)×6，6/6 自洽（见判据 4）。
- 7 构造 V1~V7 × 暴露 {100%, 80%} = 14：JSON `results` 实测 14 个 (rule, exposure) 组合齐全，TOP_FRACS 实测 {V1–V5:0.10, V6:0.20, V7:0.10}。
- 组合层参数：单边千三（COST_PER_SIDE=0.003）、调仓 5 日（REBAL_STEP=5）、多头 only、不中性化 —— 与派单 §2.4 一致。
- v1 四条（061 口径不放宽）：年化≥10% ∧ MDD≤20% ∧ Q5−Q1>0 ∧ 超额>0；`v1_e` 14 条逐条对拍 JSON E 段行值 **14/14 一致**（excess 口径 = 逐期均值差，与 061 脚本 498 行 `excess = mean(net)−mean(bench)` 一致）。
- 30% 强度门槛：`pass_count=0`，0/14 < 5/14（≥30%）→「组合层可用」= False 算术成立。

### 判据 2 — E 段参数独立性：✔

- **V5 IC 加权**：脚本 548–553 行 `weights[n]=max(0, pool.ic)` 截 0 归一，pool 来自 D 段，注释「weights V5 frozen D段」；E 段仅消费冻结权重，不重估。
- **V7 市场开关**：脚本 563–577 行 `d_states` 只在 `D_START<=d<=D_END` 调仓日估计；`switch_frozen = bool(d_states[-1][1])`（D 段末 2025-12-26 冻结）；607 行 D/E/FULL 三段共用同一 `switch_frozen` bool；逐期动态口径只进 `v7_dynamic_diagnostic_e` 诊断字段，不进 14 构造判定 / pass_count。meta.v7_switch = `{eval_date:2025-12-26, frozen_state:false, d_on_periods:16/52, e_on_periods:21/41}` 与代码一致。
- **池**：`build_constructions(panel["F"], pool, weights)` 在 E 段前定死，E 段不回填。

### 判据 3 — 14 构造全报完整性：✔

- 84 格 = 14 构造 × 3 段 × 2 小盘，`all cells present 14*3*2=84: True`。
- 每行 16 个必需字段（cum_net/annualized_net/max_drawdown_net/win_rate/excess_cum/bench_cum/bench_mdd/mdd_vs_bench/ls_t/quintile_series/monotonic_ratio/q5q1_mean/n/cum_gross/mean_net/turnover_mean）**None 缺失 = 0**。
- `switch_on_rate` 仅 V7 有值（12/12 = 1 规则 × 3 段 × 2 小盘 × 2 暴露），符合「仅 V7 开关」设计。
- 14 构造 E 段 v1 判定全报（`v1_e` 14 条 + 交付 §5.1 表 14 行）。

### 判据 4 — 池筛选独立复算：✔

- 交付 §3.1 池表 6 行，内部算术 6/6 自洽：t=ICIR×√n（n=259）误差 ≤0.02；p=erfc(|t|/√2)×6 与报值一致（如 amihud t 7.01→p 1.45e-11；low_rv t 2.43→p 9.03e-02 落选）。
- 进池 **5/6**（rlkxjfxu / overnight / downvol / tail_rev / amihud 进池，low_rv 落选）——与交付声明一致。
- 前轮独立复算（061 产物 D 段 IC/ICIR）p 值逐行一致（amihud 1.448e-11 / downvol 1.675e-06 / rlkxjfxu 2.598e-08 / low_rv 0.0903 / overnight 0.00901 / tail_rev 5.946e-11）。

### 判据 5 — 组合层指标独立复算：✔（含观察项 C-2）

- 84/84 行聚合恒等式偏差 **0**：annualize(cum,n)=(1+cum)^(48.6/n)−1；bench_annualized 同理；excess_cum ≡ cum_net−bench_cum；mdd_vs_bench ≡ mdd−bench_mdd；q5q1_mean ≡ Q5−Q1（线性恒等）；monotonic_ratio ≡ 原序 Q(i+1)>Q(i) 计数；win_rate∈[0,1]；cum_net≤cum_gross。
- 交付 §3.1/§3.2/§3.3 三张表（42 行 × 11 列 = 462 格）与 JSON 在显示精度下 **0 不一致**（前轮转录错误已自纠）。
- 观察项 C-2：交付 JSON **未持久化逐期净值序列**（`periods` 不在行内），故判据 5 以聚合恒等式 + 判据 9 全量复跑覆盖；建议后续交付持久化 per-period 序列以便审计。

### 判据 6 — 基准对照复算：✔

- 段内基准唯一：D/E/FULL 各段所有构造的 bench_* 三元组唯一（D `0.327452/−0.104713/0.303092`；E `−0.071498/−0.201029/−0.084179`；FULL `0.197222/−0.202216/0.098633`）。
- 交付 §3.4 基准表（D 0.3275/0.3031/−0.1047；E −0.0715/−0.0842/−0.2010；FULL 0.1972/0.0986/−0.2022）与 JSON 逐位一致。
- 全窗口基准 MDD −20.2022%（JSON）与交付 −20.2216% 同量级（小差源于 061 复算口径，C-4 同源）。

### 判据 7 — bootstrap：✔

- 交付 §6.1 表 14 行 **0 不一致**（ann_ci/mdd_ci 与 JSON 逐位相等）。
- CI 覆盖点估计：ann 14/14、mdd 14/14。
- 元数据：n_boot=2000、block=5、seed=20261224 **14/14 一致**。
- 交付 bootstrap JSON 与复跑 bootstrap JSON **MD5 字节完全相等**（`e7fb526bdca4f624dbb2c8a65fcc455c`）。

### 判据 8 — 零写库：✔

- PROTECTED 三脚本 MD5 运行前后未变（061 `fe4f703b…` / 059 `282e523b…` / 057 `476cd4f0…`，与派单/交付 §2.10 一致）。
- 主库 mtime `2026-12-23T22:03:39`（前后同）、分钟库 `2026-11-27T10:52:38`（前后同）、`db_mtime_unchanged=true`、`protected_md5_match_dispatch=true`。
- `factor_validation_results` = 1,944 行（与交付 §1.3 声明一致）；未写 `custom_factor_registry` / `admission` / `stock_daily`。

### 判据 9 — 全量复跑三件套：✔

- 隔离 worktree（`/tmp/slqa142r/wt`，基线 `7003057` + patch apply rc=0 + `data/` 只读符号链接 + 拷入 sldev061）独立复跑成功。
- **数值**：84 行键全等，数值字段最大相对差 **1.20e-13**（≤1e-12）；`excess_t` 近零量处 1.2e-13 属浮点噪声界内。
- **门控**：`v1_e` 完全相等；`pass_count` 0/0。
- **中间量**：`quintile_series` 最大相对差 **7.79e-13**；`bootstrap_e` 完全相等。

### 判据 10 — 小盘诊断 + V7≡V2：✔

- 小盘行 42/42 = 14 构造 × 3 段，齐全。
- V7 ≡ V2：9 个数值字段（cum_net/annualized_net/max_drawdown_net/q5q1_mean/excess_cum/excess_mean/win_rate/ls_t/monotonic_ratio）在 6 组（2 暴露 × 3 段）上**全等（不一致 0）**。
- universe 差距声明：交付 §1.3 已声明 5,563 只中 5,228 只有分钟数据（差 335 只），非事后放宽。

### 判据 11 — 结论口径核 + §1.3 诚实声明 + 事后放宽痕迹：✔

- §1.3 诚实声明在位（未写库表声明 + universe 差距声明 + 「未经新样本外验证，不构成实盘准入」边界句）。
- 结论引用的 V3 D 段超额 +0.3033 / ex_t +2.99、E 段 ann +0.0204 / MDD −0.2227 与 JSON **逐位一致**。
- 事后放宽痕迹 grep：无（仅「061 口径不放宽」严格性声明）；无「看到结果后调阈值」类表述。

---

## 四、同核粗评 AR-141 C-1 ~ C-8

| C 项 | 粗评主张 | 本复核独立核验 | 判 |
|---|---|---|---|
| C-1 | 池筛选 5/6 与预跑表一致 | 判据 4：6/6 自洽、5/6 进池 | ✔ 采信 |
| C-2 | v1 E 段 0/14 | 判据 1/9：`v1_e` 14/14 一致、复跑 0/0 | ✔ 采信 |
| C-3 | V7≡V2 六段全等 | 判据 10：9 字段 × 6 组全等 | ✔ 采信 |
| C-4 | 同窗口基准 MDD −20.20% 主导绝对判据 | 判据 6：FULL −0.202216 复现 | ✔ 采信 |
| C-5 | bootstrap 文件与 JSON 相等 | 判据 7：MD5 字节相等 | ✔ 采信 |
| C-6 | 小盘诊断 0/14 | 判据 10：42/42 齐全 | ✔ 采信 |
| C-7 | 零写库 / PROTECTED 未改 | 判据 8：MD5 + mtime 全证 | ✔ 采信 |
| C-8 | §三表超额列实为 excess_cum、§5.1 用 excess_mean | 判据 1/5：口径二义已证（excess_mean 与 061 一致） | ✔ 采信（见 C-1） |

**新增发现（粗评侧，不阻断交付）**：粗评 §3.3 表存在数值转录瑕疵——部分行 ann/mdd/q5q1 与交付 §3.2 / JSON / CSV 不符（如 V3 100% 粗评写 ann −10.19% / mdd −27.72%，交付与 JSON 均为 +0.0204 / −0.2227；V5 100% 粗评 −3.24% vs 实际 −6.71%；V6 100% 粗评 −2.79% vs 实际 −8.82% 等）。但粗评**判定列（✘/✔）与 0/14 结论正确**。判为粗评侧数值转录/复算瑕疵，不影响交付件结论，建议守门人同件 R7 更正。

---

## 五、CAVEAT（均不阻断）

- **C-1（口径二义，非缺陷）**：v1 判据文字「超额>0」有二义——脚本用 `excess_mean`（逐期均值差，与 061 脚本 498 行一致），交付 §3.2 表列 `excess_cum`（几何累计）。两者符号可反（如 V6 100% E：excess_mean=+0.00009>0 判 True，excess_cum=−0.0034<0）。判定不受影响（该构造 ann/mdd 均不过），建议交付件明确标注口径。
- **C-2（可审计性观察）**：交付 JSON 未持久化逐期净值序列（`periods` 不在行内），判据 5 只能以聚合恒等式 + 判据 9 复跑覆盖；建议后续交付持久化 per-period 序列。
- **C-3（粗评侧数值瑕疵）**：见第四节，粗评 §3.3 部分行数值与交付产物不符，判定结论正确；建议守门人同件 R7 更正。
- **C-4（基准主导）**：E 段基准自身累计 −7.15%、MDD −20.10%，绝对 20% 回撤门槛在下跌窗口近乎不可达（与 061 粗评 C-1 同族）——属判据设计问题，非交付缺陷，登记观察项交守门人/架构。
- **C-5（G2/G3 口径倒挂）**：交付 §7.1 已自报 G2（|t|>10.76）紧于 G3（|t|≥2）在 41 期下冗余，交守门人/架构裁定；本复核独立证实。

---

## 六、总评

**PASS_WITH_CAVEAT**。11 判据全部通过：预注册合规（84 格 / v1_e 14/14 / 0/14<5/14）、E 段参数独立性（D 段冻结）、14 构造全报（0 缺失）、池筛选 5/6、聚合恒等式 84/84、基准段内唯一、bootstrap 14/14 + 字节相等、零写库、全量复跑三件套（≤1e-12 / 门控一致 / 中间量一致）、小盘 42/42 + V7≡V2、结论口径与诚实声明。交付件结论「E 段 14 构造通过数 0/14，组合层在评估段不可用」**成立且可复现**。

CAVEAT 5 项均不阻断：C-1 口径二义（判定不受影响）、C-2 逐期序列未持久化、C-3 粗评侧数值瑕疵（判定正确）、C-4 基准主导（判据设计）、C-5 G2/G3 倒挂（已自报）。

**边界**：本复核为 IS 段证据的独立复核，未消耗 R3、未判 gate、未签字、未 commit/push；不构成实盘准入。

---

*测试/质量 · 2026-12-24 · QA-350 · SL-QA-142 R11 独立复核 PASS_WITH_CAVEAT*