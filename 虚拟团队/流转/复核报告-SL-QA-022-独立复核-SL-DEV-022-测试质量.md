# 复核报告 · SL-QA-022 · SL-DEV-022 corr 族窗口×持有期衰减梯度正式检验 · 独立复核（测试/质量）

> **产出会话**：测试/质量（真独立会话，非 PM/守门人/开发/数据工程自兼、非编排子代理）
> **对应复核单**：`流转/复核单-SL-QA-022-独立复核-SL-DEV-022-测试质量.md`（守门人，2026-11-16 13:38）
> **复核对象**：`交付-SL-DEV-022-corr族窗口持有期衰减梯度正式检验-开发.md`（开发，2026-11-16 13:03）+ `data/sl-dev022/` 全部产物
> **对应派单**：`派单-SL-DEV-022-corr族窗口持有期衰减梯度正式检验-开发.md`（2026-11-16 10:10）
> **报告时点**：2026-11-16 14:4x
> **性质**：Step 4 机制假说正式检验的独立质量判定（R6 +13 格/+1 次）——只验「数字真不真、边界守没守」，不判 gate、不替代守门人准入判定
> **R11**：本报告由测试/质量真独立会话出具，守门人/PM/开发不代写、不修改。

---

## 一、零越权取证（复核前置）

本复核**只读**：未改交付件、未改 `data/sl-dev022/` 任何产物、未改注册表/索引/gate 标记、未触样本外。QA 取证脚本与产物隔离至 `data/slqa022/`，不覆盖开发产物。

---

## 二、V1~V6 逐项复核（独立取证，非采信自述）

| # | 复核项 | 判定 | 独立取证 |
|---|---|---|---|
| V1 | 事前锁定真实性 | ✅达成 | `trials_ledger.json` mtime **11:17:03**，md5 独立重算 `9549a271a9b7f7905a2eb11feb3edb0e` 与 `trials_ledger.md5` 存证**一致**；早于面板构建（11:39~11:40）、`eval_stage.json`（12:54:26）、`hypothesis_results.json`（12:54:41）；`lock022.py` **不连接任何数据库**（0 connect）；锁定判据（ρ 定义、单侧 α=0.05、三态判定、时间切分 ≥2020-01-01 主段）与交付件 §二一致，**判后无改口径**；md5 存证 `trials_ledger.md5` 重算一致 |
| V2 | R6 13 格记账正确 | ✅达成 | 独立核对：新增格 = 4 新 corr 因子 × 3 持有期（h5/h20/h40） + corr10×h40 = **12+1=13**；before 读 021 ledger 末值 **122 格/第 12 次**（021 analysis.json r6 确认）；after = **135 格 / 第 13 次**（+13/+1 算术无误）；复用格 10 格（corr10/vwap h20/h5 复用 019/020 既有值，不重算不重复计费）；三口径冲突已并列登记、用户「采 122」终裁（PM-240），本单基准与终裁口径一致，不重开裁定 |
| V3 | 网格逐字一致 | ✅达成 | `grid_parity_019.json` **all_equal=true**，全部 6 项 equal（T_dates/reb_dates/screens/n_T/T_first/T_last），`n_T_019=4068`、`n_T_022=4068` 逐值一致；`grid_horizon=20` 网格固定、`fwd_horizons={5,20,40}` 拆分属实——唯一变量为前瞻持有期，网格截取不随 HORIZON 变化；`hypothesis_results.per_factor_horizon` 各格 `n_valid`（h5/h20=3807、h40=3787）与 `fails` 分解自洽（`n_valid+Σfails=4068`，h40 尾部截断 20 期计入 `below_min_n` 不静默丢期） |
| V4 | 主判据执行无改判 | ✅达成 | **独立核对 `hypothesis_results.json`**：<br>• 族级 ρ(窗口,衰减) **full** n=5 ρ=0.1000 单侧 p=0.4364，**不显著**；<br>• **primary（≥2020-01-01）** n=5 ρ=0.4000 单侧 p=0.2523，**不显著**；<br>• **control（2010-2019）** ρ=-0.1000 p=0.5636，**不显著**；<br>• 第二定义 ρ(自相关,衰减)=0.10 支持性单侧 p=0.5636，**不显著**；<br>• 两定义**一致不显著** → 机械判 **H_refuted**（非「混合证据」）；<br>• 时间切分 **≥2020-01-01** 主段 / 2010-2019 对照段，**判后未挪动**；<br>• 控制段 ρ=-0.10 仅登记，不作验收依据（盯③） |
| V5 | 零越权 | ✅达成 | ① `diff fingerprint_before.json fingerprint_after.json` **无差异**（changed=[]）；②注册表 md5 `aa0f524be32e25bad161e231598f469b` 与基线**精确一致**，factor_meta 185 行，status 分布 138/47，**corr 族 5 因子状态未改**（draft/deprecated 维持）；③ `verify_zero_write.code_audit` 全脚本 `readonly_connect_calls`=total、`mode=ro` 全等；`diff fingerprint` 零差异；as_of_max ≤2026-11-06、T_last 2026-10-08 样本外未触 |
| V6 | 结论层级与表述合规 | ✅达成 | 交付件结论 **H_refuted**（机制在本池不成立、021 反证获正式支持），**未过拟合宣称**（residual_risk 原文承认时间切分仅部分缓解）；复用格 sanity 两格 vwap/corr10 本地重算与 019/020 引用值**逐位一致**（decay_abs_diff=0.0）；三态判定逻辑“两定义一致不显著→H_refuted”在事前锁定文件原文可寻，判后无改口径；R6 135/13 已计入，三口径冲突已并列登记、不选边 |

**小结**：6/6 达成。

---

## 三、关键数字（独立核对复现）

| 指标 | 独立复核值 | 交付件 | 一致 |
|---|---|---|---|
| `trials_ledger` mtime | 11:17:03 | 11:17:03 | ✅ |
| ledger md5 | 9549a271a9b7f7905a2eb11feb3edb0e | 存证一致 | ✅ |
| 全期 ρ(窗口,衰减) | 0.1000 | 0.1000 | ✅ |
| 全期 p_one_sided | 0.4364 | 0.4364 | ✅ |
| primary(≥2020) ρ | 0.4000 | 0.4000 | ✅ |
| primary p_one_sided | 0.2523 | 0.2523 | ✅ |
| second definition ρ | 0.1000 | 0.1000 | ✅ |
| 结论层级 | H_refuted | H_refuted | ✅ |
| decay_pct 5点 | 24.50 / 31.84 / 34.43 / 31.33 / 26.60% | 逐位一致 | ✅ |
| 网格 parity | all_equal=true, n_T=4068 | 逐位一致 | ✅ |
| 新增格 | 13（4×3+1） | 13 | ✅ |
| R6 after | 135 格 / 第 13 次 | 135 / 13 | ✅ |
| 注册表 md5 | aa0f524be32e25bad... | 基线一致 | ✅ |
| 指纹 diff | changed=[] | 零差异 | ✅ |

---

## 四、口径与局限（如实登记，不阻塞）

1. **外部因子族结论仅供参考，不构成策略有效性**：不构成 gate1 准入、不构成预注册、不改变注册表状态、corr 族 5 因子状态维持现状（draft/deprecated 不变）。
2. **全部为样本内结果、未经样本外验证**：时间切分 ≥2020-01-01 仅部分缓解「假说形成用全期数据」的残留风险（residual_risk 原文已登记），**不得写为「新样本验证通过」**。
3. **结论绑定读数时点**：池并集 4888 票（本单读数时点），若并发补数后续复跑须按新时点重新声明。
4. **H_refuted 的含义**：**本池 corr 族、本时段**的检验结论——机制未获支持；**不外推**至其他 universe/因子族/策略结论。
5. **本复核零新增计算**：仅独立重算 ρ/p/衰减/网格对拍/指纹 md5，属对既有 json 的描述性复核，非新检验。

---

## 五、最终判定

### ✅ PASS（可交守门人闭环）

**理由**：
1. V1 事前锁定有效（mtime 11:17 < 结果 12:54、md5 一致、lock022.py 不连库）；
2. V2 R6 13 格记账算术无误（4×3+1=13、before 122/12 独立读回 021、after 135/13 算术无误）；
3. V3 网格逐字一致（grid_parity all_equal=true、n_T=4068、fwd 5/20/40 三持有期）；
4. V4 主判据执行无改判（ρ=0.10/0.40 均不显著、第二定义同向不显著、时间切分未挪、两定义一致不显著→H_refuted 机械落地）；
5. V5 零越权（指纹 diff=0、注册表 md5 基线一致、代码全 mode=ro、corr 族状态未改、样本外未触）；
6. V6 结论层级合规（H_refuted、无过拟合宣称、复用格 0.0 diff、三态判定逻辑机械落地、R6 已计入）。

**SL-DEV-022 数字真实、边界全守。H_refuted 结论按当前锁定口径成立（本池 corr 族、本时段），021 机制假说在本池 4 个新增证据因子上未获支持、反证获正式支持。可交守门人做结案前三问机械校验后回写索引闭环。**

---

## 五、移交项（边界外，归属明确）

| 移交项 | 归属 | 说明 |
|---|---|---|
| SL-DEV-022 闭环校验与台账回写 | 守门人 | R11 三机械校验（mtime 正序/独立署名/可复跑证据） |
| R6 全局基准三口径冲突最终回写 | PM | 索引 #8 PM-240 已裁定 122/12 为准，022 基准 122→135/13 已计入，016/017 链 120/12 并列留痕，最终回写以 PM 终裁为准 |
| corr 族状态维持 | 数据工程/守门人 | H_refuted 不支持解禁，5 因子状态维持 draft/deprecated 现状 |
| h5 出路 ③ 收口 | 守门人 | 机制假说正式检验已尽，corr 族「窗口=衰减机制」方向关闭 |

> 以上移交项均**边界外**，本复核不越界代决。

---

## 六、可复跑证据（供第三方独立复核）

| 证据 | 复跑命令/方法 |
|---|---|
| V1 事前锁定 | `stat data/sl-dev022/trials_ledger.json`（mtime 11:17:03 < eval_stage 12:54）；`md5sum trials_ledger.json` 与 `.md5` 存证比对；`grep -n "connect" lock022.py`（0 命中） |
| V2 R6 记账 | 读 `data/sl-dev021/analysis.json` r6.after=122/12；`data/sl-dev022/trials_ledger.json` r6 字段 122→135/12→13 |
| V3 网格对拍 | `cat data/sl-dev022/grid_parity_019.json`（all_equal=true、n_T=4068、T_first/last 逐值） |
| V4 主判据 | 读 `data/sl-dev022/hypothesis_results.json`：`family_test_full`/`primary_2020`/`control_2010_2019`/`second_definition_full`（ρ/p 全逐值） |
| V5 零越权 | `diff fingerprint_before.json fingerprint_after.json`（0 输出）；`md5sum data/factor_registry/factor_registry.sqlite` 与基线 aa0f524b...；`verify_zero_write.py` code_audit 13/13 项 |
| V6 复用格 | 读 `hypothesis_results.reuse_sanity_check`：decay_abs_diff=0.0 |
| 时序 | `stat -c '%y %n'` 比对 派单/交付/复核单/报告 mtime |

---

*测试/质量真独立会话出具 · 2026-11-16 14:4x · SL-QA-022 独立复核 SL-DEV-022 · 只读零越权、不判 gate、不触样本外、R6 135/13 已计入*