# 交付 · SL-DEV-019 · Alpha158 白名单 20 正式 IC 检验（开发）

> **【状态】已交付 · 待真独立复核（测试/质量会话产出）**
> **外部因子族结论仅供参考，不构成策略有效性**——本检验为 Alpha158 白名单 20 因子的正式 IC 评估，
> 结论仅供参考，**不构成 gate1 准入、不构成预注册、不改变注册表 draft/deprecated/active 状态**。
> **本报告由开发会话产出，不含独立复核结论**；独立复核由真独立测试/质量会话按
> `复核单-SL-QA-019-独立复核-SL-DEV-019-测试质量.md` 单独产出（R11），开发不代写、不代判。

> 发单：守门人 `派单-SL-DEV-019-Alpha158白名单20正式IC检验-开发.md`（mtime 15:06:36）
> 交付：开发会话 2026-11-15 17:08 ｜ 台账回合 SL-074（派单标注，由 PM 登记）

---

## 〇、人话版结论

1. **20 个因子全部重算了，没有挑好的报**：|ICIR| 中位数 0.2842、
   最大 0.6375（`alpha158_price_0_vwap`）；
   按本单 Bonferroni 分母 20（α=0.0025）显著的因子 **20/20**，
   按既有原型入围线（|ICIR|>0.5 且 |t|>2）入围 **2/20**。
   ⚠️ **「20/20 显著」不等于「20 个都有效」**：3807 个日频截面 + 20 日重叠前瞻收益使
   t 统计量被样本量放大（|t| 中位约 17.5），p 值偏乐观；真正看预测强度，中位 |ICIR| 仅
   0.2842、>0.5 的只有 2 个，
   且五分位组收益单调期占比普遍只有 0.03~0.13。详见 §四第 1 条。
2. **这些数字不能当"策略有效"用**：Alpha158 是外部标准因子库，身份不变；本单只回答
   "白名单 20 在这套口径下 IC 表现如何"，不判 gate、不推 active、不发预注册。
3. **取证结论**：读数期间虽有其他会话（DE-024 B 族）进程存活，生产库
   33 表前后逐表 md5 **完全一致（M2 PASS，changed=[]）**；注册表 md5 未变、
   白名单 20 仍 `draft`、本会话代码全只读。该 PASS 只对本次时段成立；上一轮同环境（SL-EXPLORE）曾出现 8 表 changed，共享库下「前后指纹可通用归因」的方法论局限仍如实登记（§六）。
   另需 PM 裁定两项：R6 基准 100/10 与 120/12 冲突、解除令编号 022 vs 019（见 §二）。

---

## 一、交付概览

| 项 | 值 |
|---|---|
| 任务 | SL-DEV-019 · Alpha158 白名单 20 正式 IC 检验 |
| 性质 | Step 3 正式 IC 检验（**计入 R6**），只读原型、不判 gate、不触样本外 |
| 产物目录 | `data/sl-dev019/`（独立路径，不与 013~017 / sl-explore 共用任何面板或缓存） |
| 主结果 | `alpha158_whitelist20_results.json` + `alpha158_whitelist20_summary.csv`（另有同内容短名副本 `results.json` / `summary.csv`） |
| 事前锁定 | `trials_ledger.json` + `trials_ledger.md5` |
| 前后指纹 | `fingerprint_before.json` / `fingerprint_after.json` |
| 取证 | `verify_zero_write.json` / `concurrent_writers.json` |
| 全量日志 | `run.log`；重跑脚本 `lock019.py` / `prototype_sl019.py` / `verify_zero_write.py` / `make_delivery.py` |
| 事前锁定 mtime | `2026-11-15T15:23:04`（早于结果 `2026-11-15T17:04:13`；lock 脚本不连库，M1 见 §五） |

---

## 二、口径与事前锁定

| 项 | 锁定值 |
|---|---|
| 因子池 | `config/alpha158_subset_20.json`，**20 个**、锁定于 2026-11-14 00:59:07、sha256 `ff72621aea8cdc54…`、`no_performance_basis=true` |
| 股票池 | `research_universe_v1` 严格池：全 A 剔北交、流通市值 ≥30 亿元无上限、五项剔除（ST/退市/停牌/次新<250 交易日/流动性后 10%）、**月度再平衡**；`build_strict_pool` 同 013~017 实现 |
| 与 015 差别 | 015 是两融截面（网格由两融快照日驱动、∩两融标的）；**本单不 ∩ 两融**，纯量价因子不依赖两融数据 |
| 频率 / 持有期 | daily 逐日截面 T，T+1（reb）收盘建仓，**h20** = reb 后第 20 个交易日复权收盘 / reb 复权收盘 − 1 |
| 网格 | n_T=4068 期（2010-01-04 ~ 2026-10-08），203 个月度筛选日、池中位 1868 票、并集 4888 票 |
| 样本外 | 全部日期 ≤ 2026-11-06；日历末端 `2026-11-06`；OOS 封存未动 |
| 预处理 | 官方 `src.factors.preprocess.preprocess(joint_neutralize=True)` **fail-closed** + `is_admission_basis()` 逐期复核；MAD×5 → 行业哑变量+log 流通市值联合 OLS 残差 → zscore |
| IC | 官方 `validation.cross_sectional_ic_one_period(min_n=30)`；icir / t_value / ic_win_rate / p（单样本 t 检验）同源 |
| 换手率 | 相邻期共同标的 \|Δ(rank/N)\| 期均（越高换手越高，MVP 近似）；附 `rank_autocorr_mean`（越高换手越低）；**不调用 `turnover_cost_check` 的 gate5 判定** |
| 单调性 | `validation.monotonicity(n=5)`，截面 5 分位组均 h20 全升/全降记单调期，输出单调期占比与升/降方向 |
| 多重校正 | Bonferroni 固定、分母 **20**（因子池规模，非检验格数网格）、α=0.0025；20 因子全列、不挑有利者 |
| 入围线 | \|ICIR\|>0.5 且 \|t\|>2（沿用 013，仅原型标记，非 gate 判据） |

### 口径偏差登记（锁定文件原文，追加登记而非静默回避）

1. v1 全 A 截面 ≠ 015 两融截面；纯量价因子不依赖两融数据，登记而非回避（派单 §二（二）.1 原文）
2. 【追加登记 1 · 连接只读化】013 的 pipeline.load_hfq / apply_hfq 内部经 src.data.storage.get_conn（sqlite3.connect 默认读写连接），与派单 §五.1「全程 mode=ro」冲突。本单改用同一 SQL（stock_daily 八列）+ 同一 latest_adj_factor 查询语义（mode=ro 连接内自查 base_factor）+ 同一 apply_hfq(base_factor=...) 复权公式，数值口径与 013 等价，仅把连接改为只读；登记而非静默沿用
3. 【追加登记 2 · vwap 派生】生产库 stock_daily 无 vwap 字段，白名单含 alpha158_price_0_vwap（$vwap/$close）。本单按 amount/volume 派生 vwap（元/股，amount/volume≈close 已实测印证）；该因子全部以 ÷价格比值出现、复权因子相消。与 SL-EXPLORE 同口径，登记为口径偏差
4. 【追加登记 3 · 频率语义澄清】用户指令「月度再平衡」指股票池筛选频率（013 锁定文件原文：「月度：每月筛一次池；非月末 T 沿用最近一次筛选结果」），派单 freq=daily 指 IC 检验频率；两者为不同维度、不冲突，本单按 daily 逐日截面 + h20 前瞻收益、池月度再平衡执行
5. 【追加登记 4 · 行业映射】沿用 013 的 D:/new_tdx/T0002/hq_cache/tdxhy.cfg 当前快照，无历史 as-of 版本，存在行业错配/轻微前视风险（沿用 SL-DEV-007 C4，登记不回避）

### 派单措辞笔误登记

- 派单 §二（二）.1 写「experiments_before = experiments_after + 1」方向反了；按 §四「第 Y 次 → 第 Y+1 次」正确语义执行 after = before + 1
- 派单 §二（二）.4 写「重跑产物 combination_results.csv（此处应为 per-factor summary，非组合）」，系 013/015 残留措辞；本单按 §六产出清单写 alpha158_whitelist20_results.json + alpha158_whitelist20_summary.csv（per-factor，非组合）
- 派单 §二（一）.1 写 universe「同 015」与用户/§一（三）「≠ 015 两融截面」措辞张力：理解为池实现同源（同为 build_strict_pool v1），截面不 ∩ 两融；已登记

### 上游文件冲突登记（开发不裁定，交 PM）

1. **编号冲突**：`解除令-Alpha158白名单20IC检验解禁-守门人.md` §三 写「配套派发
   `派单-SL-DEV-022-Alpha158白名单20正式IC检验-开发.md`（编号 DS-DEV 段实扫 +1）」，
   而实际落盘派单为 `派单-SL-DEV-019-Alpha158白名单20正式IC检验-开发.md`、
   复核单 `复核单-SL-QA-019-…`、用户指令亦为 019、派单标注台账回合 `SL-074`。
   本单按实际派单/复核单 **019** 执行，022 记为上游笔误，交 PM 裁定并回写。
2. **状态变更权限冲突**：解除令 §一④ 末句写「待解禁令生效后由开发会话接管变更」，
   与派单 §五.2「不改注册表状态、20 因子仍 draft、不直接推进 active 切换」相抵触。
   本单按派单执行 —— **注册表状态零改动**（§六第 1 层实证），不援引解除令该句越权。
3. **表数基线冲突**：派单/复核单写「28 表」，实测当前生产库 33 表（见 §六），
   本单按实际全量表比对，不删表、不挑子集。

> 以上三项均**未改动已 md5 存证的 `trials_ledger.json`**（M1 锁定不可变），
> 仅在交付件登记，裁定权归 PM / 守门人。

### R6 记账（激活前动态读回）

| 口径 | before | after | 增量 |
|---|---:|---:|---:|
| 检验格数 | 100 | 120 | +20 |
| 检验族实验 | 10 | 11 | +1 |

- 依据：派单 §二（二）.1 指定读取 sl-dev018.trials_ledger.json 的 r6_ledger.dispatch_note → 「实际截至激活当日最新 R6 = sl-dev015 cells 100 / 第 10 次」；闭环索引 #8 PM-236（2026-11-15 14:1x 最新回写）同判当前全局 = 100 格 / 第 10 次，并明确原「120 格 / 第 12 次」系含 016/017 批次的累计口径、已作废留痕
- **并存口径冲突（如实登记、交 PM 裁定）**：data/sl-dev016/trials_ledger.json 记 100/10→116/11、data/sl-dev017/trials_ledger.json 记 116/11→120/12（两单均为已交付的正式重跑），而 PM-236 判定 120/12 作废、以 100/10 为准；派单 §二（二）.1 又指定读 sl-dev018 末尾（=100/10）
  本单处置：本单按派单明文 + PM-236 最新权威回写执行 before=100/10、after=120/11；另一口径（若按 016/017 链则 before=120/12、after=140/13）在此并列登记，不擅自裁定、不隐藏，交 PM 验收时裁定并回写全局账
- 两口径分列：检验格数口径（+20）与检验族实验口径（+1）分列，互不替代（SL-RED-002 任务 2）；Bonferroni 分母本单为因子池规模 20，非全网格格数
- 锁条：一旦写入，成员/门槛/网格/分母均不得修改；若脚本意外改变，触发异常退出并记录。后续引用须按 ≥20 分母重新多重校正并经守门人批准（派单 §二（二）.1 原文）。本单完成后不得据结果替换白名单成员（R2）。

---

## 三、20 因子全量结果（逐值取自 results.json / summary.csv）

> 表格显示小数位为便于阅读的四舍五入，**完整精度以 `alpha158_whitelist20_results.json` 与
> `alpha158_whitelist20_summary.csv` 为准**；本表由 `make_delivery.py` 直接读结果文件生成，无手工转录。

| # | 因子 | IC | ICIR | t | p | 单调期占比 | 换手率 | 有效期 | 覆盖率 | Bonf20 显著 | 入围 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|:---:|:---:|
| 1 | `alpha158_kbar_0_klen` | -0.0300 | -0.3644 | -22.48 | 3.14e-105 | 0.111 | 0.233 | 3807/4068 | 0.936 | Y | N |
| 2 | `alpha158_kbar_0_klow` | -0.0202 | -0.3736 | -23.05 | 3.59e-110 | 0.031 | 0.307 | 3807/4068 | 0.936 | Y | N |
| 3 | `alpha158_kbar_0_kmid2` | -0.0105 | -0.1852 | -11.43 | 9.53e-30 | 0.059 | 0.334 | 3807/4068 | 0.936 | Y | N |
| 4 | `alpha158_price_0_high` | -0.0024 | -0.0640 | -3.95 | 8.05e-05 | 0.058 | 0.290 | 3807/4068 | 0.936 | Y | N |
| 5 | `alpha158_price_0_vwap` | 0.0413 | 0.6375 | 39.34 | 2.81e-284 | 0.079 | 0.037 | 3807/4068 | 0.936 | Y | Y |
| 6 | `alpha158_rolling_10_corr` | -0.0341 | -0.6339 | -39.11 | 1.34e-281 | 0.081 | 0.103 | 3807/4068 | 0.936 | Y | Y |
| 7 | `alpha158_rolling_10_qtlu` | 0.0178 | 0.2917 | 18.00 | 1.43e-69 | 0.085 | 0.136 | 3807/4068 | 0.936 | Y | N |
| 8 | `alpha158_rolling_10_rank` | -0.0194 | -0.2796 | -17.25 | 2.88e-64 | 0.045 | 0.176 | 3807/4068 | 0.936 | Y | N |
| 9 | `alpha158_rolling_20_beta` | -0.0335 | -0.3762 | -23.21 | 1.46e-111 | 0.113 | 0.038 | 3807/4068 | 0.936 | Y | N |
| 10 | `alpha158_rolling_20_rsv` | -0.0178 | -0.2210 | -13.64 | 2.20e-41 | 0.086 | 0.110 | 3807/4068 | 0.936 | Y | N |
| 11 | `alpha158_rolling_20_vma` | 0.0062 | 0.1250 | 7.71 | 1.56e-14 | 0.045 | 0.199 | 3807/4068 | 0.936 | Y | N |
| 12 | `alpha158_rolling_30_imxd` | -0.0224 | -0.3023 | -18.65 | 2.19e-74 | 0.056 | 0.058 | 3807/4068 | 0.936 | Y | N |
| 13 | `alpha158_rolling_30_resi` | -0.0158 | -0.2253 | -13.90 | 6.99e-43 | 0.070 | 0.105 | 3807/4068 | 0.936 | Y | N |
| 14 | `alpha158_rolling_30_vsump` | -0.0167 | -0.3451 | -21.29 | 3.83e-95 | 0.055 | 0.178 | 3807/4068 | 0.936 | Y | N |
| 15 | `alpha158_rolling_5_ma` | 0.0140 | 0.2888 | 17.82 | 2.70e-68 | 0.071 | 0.180 | 3807/4068 | 0.936 | Y | N |
| 16 | `alpha158_rolling_5_roc` | 0.0217 | 0.3432 | 21.18 | 3.38e-94 | 0.080 | 0.143 | 3807/4068 | 0.936 | Y | N |
| 17 | `alpha158_rolling_5_std` | -0.0199 | -0.2386 | -14.72 | 9.29e-48 | 0.099 | 0.134 | 3807/4068 | 0.936 | Y | N |
| 18 | `alpha158_rolling_60_max` | 0.0097 | 0.1016 | 6.27 | 4.06e-10 | 0.127 | 0.052 | 3807/4068 | 0.936 | Y | N |
| 19 | `alpha158_rolling_60_rsqr` | 0.0060 | 0.1031 | 6.36 | 2.21e-10 | 0.064 | 0.025 | 3807/4068 | 0.936 | Y | N |
| 20 | `alpha158_rolling_60_wvma` | -0.0090 | -0.2045 | -12.62 | 8.48e-36 | 0.050 | 0.027 | 3807/4068 | 0.936 | Y | N |

**汇总**：computed=20/20；Bonf20 显著=20；原型入围=2；
|ICIR| 分位 min/p25/median/p75/max =
0.0640 / 0.1997 /
0.2842 / 0.3499 /
0.6375；
|ICIR|>0.3 共 8 个、>0.5 共 2 个。

- Bonf20 显著名单：`alpha158_kbar_0_klen`, `alpha158_kbar_0_klow`, `alpha158_kbar_0_kmid2`, `alpha158_price_0_high`, `alpha158_price_0_vwap`, `alpha158_rolling_10_corr`, `alpha158_rolling_10_qtlu`, `alpha158_rolling_10_rank`, `alpha158_rolling_20_beta`, `alpha158_rolling_20_rsv`, `alpha158_rolling_20_vma`, `alpha158_rolling_30_imxd`, `alpha158_rolling_30_resi`, `alpha158_rolling_30_vsump`, `alpha158_rolling_5_ma`, `alpha158_rolling_5_roc`, `alpha158_rolling_5_std`, `alpha158_rolling_60_max`, `alpha158_rolling_60_rsqr`, `alpha158_rolling_60_wvma`
- 原型入围名单：`alpha158_price_0_vwap`, `alpha158_rolling_10_corr`

**失败期计数（M5 独立可验，全量明细见 results.json 每因子 `failure_detail`）**

| 原因 | 计数（20 因子合计） |
|---|---:|
| `pool_too_small` | 4840 |
| `pre_first_screen` | 380 |

---

## 四、判读（只作数据描述，不作策略结论）

**关于「20/20 Bonferroni 显著」的诚实解释（本单最容易被误读的一点）**：
本单有 3807 个有效日频截面、每个截面配 20 日重叠前瞻收益，
单样本 t 检验把每期 IC 当作独立观测，而相邻期高度重叠 → **p 值被系统性放大（偏乐观）**。
证据：|t| 最小 3.95、中位
17.54、最大 39.34；
连最弱的 `alpha158_price_0_high`（IC=-0.0024、
|ICIR|=0.0640）
也得到 p≈8e-05 过线 —— 说明 α=0.0025 在这个样本量下**几乎没有区分力**。
真正衡量预测强度的是 |ICIR|（中位 0.2842、>0.5 仅 2 个）
与五分位组单调性（0.03~0.13，普遍不单调），两者都弱。
**结论：20/20 统计显著不能读作「20 个因子都有效」，更不能据此推 active 或判 gate。**

1. 全部 20 因子均给出结果（computed=20/20），**无挑格、无事后替换成员**；
   白名单锁定 sha256 与派单一致，未因结果好坏增删。
2. 本单 p 值分母为 **20**，与 SL-EXPLORE 探索性分母 158 **不同**；
   `data/sl-explore/alpha158_full_results.json` 仅作分布描述参考，未作为本单输入证据、未跳过复跑。
   **事后对照（非验收依据）**：探索全量 max |ICIR|=0.6356 出现在 `alpha158_rolling_10_corr`；
   本单独立重跑该因子 |ICIR|≈0.634、`alpha158_price_0_vwap`≈0.638，量级吻合，说明数字可信；
   但两单均为同口径样本内描述，不构成互证有效性。
3. 外部因子族身份不变（R6 L92）：即使个别因子 |ICIR| 较高，也**不得据此判策略有效、
   不得推进 active、不得发预注册、不得判 gate1**；gate 判定权归守门人。
4. 全部为**样本内**结果、未经样本外验证；行业映射为当前快照无历史 as-of、vwap 为派生值、
   换手率为 MVP 近似——三项局限见 §七。

---

## 五、门禁 M1~M5（逐项）

| # | 项 | 判定 | 证据 |
|---|---|:---:|---|
| M1 | 锁定脚本在首次读库前完成 md5 存证；trials_ledger mtime 早于任何 IC 输出 | **PASS** | ledger mtime `2026-11-15T15:23:04` < results mtime `2026-11-15T17:04:13`；md5=`bee77248491d2bee12c7e91004ecedaa` 一致；lock019.py 不连接任何数据库 |
| M2 | 生产库前后逐表 md5 一致 changed=[] | **PASS** | before=33 表 / after=33 表 / changed=0 |
| M3 | n_factors=20 未被修改；registry 185 行且白名单 20 仍 draft | **PASS** | factor_meta=185 行 / status={'deprecated': 138, 'draft': 47} / 白名单命中 20/20、status={'draft': 20} |
| M4 | 所有日期 ≤ 2026-11-06（含前瞻收益末端） | **PASS** | 日历末端 `2026-11-06`；末个 T=`2026-10-08`；worker 内另有 `dates[-1] > ASOF_MAX` 断言；h20 目标 = T+1 后第 20 个交易日，未越封存线 |
| M5 | 失败期计数事前可追溯：fail_closed / degenerate / below_min_n 独立可验 | **PASS** | 见 §三 失败期计数表；每因子 failure_detail 全量写入 results.json；preprocess_failed=5220、below_min_n=0、degenerate=0 |

`anchor_check` 说明：A6/macd/vol_ma5 三锚点属 SL-DEV-015 两融截面，本单为 v1 全 A 纯量价截面、不∩两融，锚点数值不可比，强行对拍会构成口径漂移
替代证据：逐期直接调用官方 src.factors.preprocess.preprocess(joint_neutralize=True)，无批量近似、无自写残差实现，故无需对拍闸门；事前锁定 trials_ledger.json md5 存证 + 每阶段 verify_lock() 校验成员/分母/口径；
合成数据 mini dry-run 验证 preprocess/is_admission_basis/cross_sectional_ic_one_period/monotonicity/换手率链路（5 期 × 1800 票，全程 0.13s，无异常）；三票 smoke 验证只读复权链路（sh.600519/sz.300750 ok、sz.000001 按 R1 预期跳过）。
结果 JSON 中 `anchor_check.status=not_applicable_with_substitutes`，字段齐备。

---

## 六、零越权取证（三层判定，不冒称）

| 层 | 判定 | 证据 |
|---|:---:|---|
| 1 · 注册表零变更 | ✓ | md5 `aa0f524be32e25bad161e231598f469b` 与基线 `aa0f524be32e25bad161e231598f469b` 精确一致；factor_meta 185 行；status {'deprecated': 138, 'draft': 47}；白名单 20 全部 `draft`（M3） |
| 2 · 本会话代码只读 | ✓ | 三个脚本合计 4 处 `sqlite3.connect`，其中 4 处为 `mode=ro` URI（`lock019.py` 不连库）；无 INSERT/UPDATE/DELETE；`apply_hfq` 传 base_factor 后不触发 `storage.get_conn` 读写连接 |
| 3 · 库表前后指纹（M2） | PASS | before 33 表 / after 33 表 / changed **0**：（无） |

**总判定 `verdict_zero_write` = true**（第 1+2 层）；
M2 单独列示为 **PASS**，不并入总判定；该结论仅限本次取证时段，不外推为共享库通用结论。

### M2 取证详情与并发环境归因（按派单 §三 M2「如不一致 → 排查是否触碰生产库」）

1. **代码审计**：本单三个脚本所有 `sqlite3.connect` 均为 `mode=ro` URI，无 INSERT/UPDATE/DELETE；
   面板文件的 memmap `r+/w+` 只作用于 `data/sl-dev019/` 自建文件，非生产库。
   （外部工具 `scripts/db_fingerprint.py` 用默认读写连接，只 SELECT 不写内容，仅触发 DB mtime 副作用，如实登记。）
2. **并发进程归因**（取证时点进程命令行快照，见 `concurrent_writers.json`）：
- PID 11240（`python.exe -u scripts/de024_family_b.py`）：DS-DE-024 四族合并单 B 族（数据工程会话，写生产库：行业/概念/市值/股本） ← 其他会话
- PID 20864（`python.exe scripts/de024_family_b.py`）：DS-DE-024 四族合并单 B 族（数据工程会话，写生产库） ← 其他会话
- PID 19056（`python.exe data/sl-dev019/prototype_sl019.py --load`）：本会话 SL-DEV-019 加载阶段（只读 mode=ro） ← 本会话
   后指纹时点（17:04）复查：DE-024 B 族两个写库进程仍存活，本会话 eval/report 阶段完全不读生产库
   （详见 `concurrent_writers.json` 的 `second_snapshot`）。
3. **表数措辞偏差**：派单 §二（二）.2/§三 M2 写「28 表」系旧基线；实测当前生产库 before=33 / after=33 表（DS-DE-056/059/060 等建表后扩表）。本单按实际全量表逐条比对（比 28 表更严格、覆盖更全），不删表、不挑子集；该措辞偏差如实登记，交 PM 裁定
4. **上一轮同环境证据（方法论局限）**：`data/sl-explore/verify_zero_write.json`（14:00）
   记录 8 表 changed，归因 DE-024 补行业/概念/市值/股本 + DE-037 龙虎榜席位；本次时段内两进程虽存活但未产生实际写入，故 changed=[]；该差异说明共享库归因结论依赖具体时点，不能一概而论。
5. **结论**：**M2 PASS**：本次时段内生产库 33 表逐表 md5 前后完全一致（changed=[]），即本会话未触碰生产库内容。但取证时点仍有 DE-024 B 族两个写库进程存活（本次时段内未产生实际写入）；该结论**不可推广**为「共享库下指纹比对总能归因」，上一轮 SL-EXPLORE 同一环境已实测 8 表 changed，方法论局限保留登记。

### 可复跑性（供 V2 独立复跑）

- QA 可直接在 data/sl-dev019/ 复跑 --eval 与 --report：输入 panel20.dat / h20.dat / mv_panel.dat / index_meta.json 均为本单自包含快照，eval 与 report 阶段完全不读生产库，结果可精确复现（不受并发写库影响）
- 若 QA 选择重跑 --load，须注意读数时点绑定：本单池并集=4888 票（15:2x 时点），SL-EXPLORE 上午读数=4634 票，差异来自 DE-024 并发补退市票市值/股本；库内容变化会使池并集与结果出现小幅差异，届时须按新读数时点重新声明，不得据此判本单口径漂移

---

## 七、局限声明（首屏之外的完整边界）

1. **外部因子族结论仅供参考，不构成策略有效性**；不构成 gate1 准入、不构成预注册、
   不改变注册表状态；gate 判定权归守门人。
2. 全部为样本内结果、**未经样本外验证**；样本外封存 ≤2026-11-06 未动。
3. **读数时点绑定**：池并集 4888 票为 15:2x 读数时点实测（SL-EXPLORE 上午读数 4634 票）；
   差异来自 DE-024 并发补退市票市值/股本；265 票因 `adj_factor` NULL 按 R1 拒绝、不造数。
4. vwap 由 `amount/volume` 派生（库无该字段）；行业映射为当前快照、无历史 as-of 版本
   （沿用 SL-DEV-007 C4 残余风险）；换手率为 MVP 近似、非 gate 判据。
5. 013 的 `load_hfq` / `apply_hfq` 内部为读写连接，本单改为只读连接 + 同 SQL + 同复权公式，
   数值口径等价；此为实现偏差，已登记不回避。
6. R6 基准存在 100/10 与 120/12 两个并存口径，本单按派单 + PM-236 执行 100/10→120/11，
   冲突已登记、裁定权归 PM。
7. 本报告为**开发会话自述**，未经独立复核；独立结论以 SL-QA-019 测试/质量会话报告为准。

---

## 八、交付物对照（派单 §六）

| 要求 | 落盘 |
|---|---|
| 交付件（首屏局限声明 + 检验结果 + 入围结论 + 零越权证明） | 本文件 |
| 20 因子每因子 IC/ICIR/t/p/单调性/换手率/n_valid/覆盖率 | `data/sl-dev019/alpha158_whitelist20_results.json` + `alpha158_whitelist20_summary.csv`（§三 全表） |
| 事前锁定 trials_ledger | `trials_ledger.json` + `trials_ledger.md5`（M1） |
| 前后指纹 | `fingerprint_before.json` / `fingerprint_after.json` |
| 全量日志 | `run.log` |
| 重跑脚本 | `lock019.py` / `prototype_sl019.py` / `verify_zero_write.py` / `make_delivery.py` |

**交回**：请 PM 验收（含 M2 归因裁定与 R6 基准冲突裁定）→ 转真独立测试/质量会话
`SL-QA-019` 复核（V1~V6）。开发会话不产出复核报告、不改闭环索引、不改台账与注册表。

---

*交付 · 策略线开发会话 · 2026-11-15 17:08 · 只读产物*
