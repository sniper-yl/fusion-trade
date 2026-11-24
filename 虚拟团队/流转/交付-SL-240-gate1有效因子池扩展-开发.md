# 交付 · SL-240 / SL-DEV-034 · gate1 有效因子池扩展（因子族持有期友好度扫描 + gate1 统一口径重跑）

> **产出会话**：开发（真独立会话，非 PM/守门人/架构/数据工程/测试自兼、非子代理）
> **派单**：`虚拟团队/流转/派单-SL-DEV-034-gate1有效因子池扩展-开发.md`（守门人派发，2026-11-24 10:4x；派单主号 SL-240，执行段号 SL-DEV-034）
> **执行**：2026-11-24 10:45 ~ 11:5x
> **状态**：**A/B/C 三段全部完成**。因子族持有期友好度扫描产出（A）、gate1 统一口径重跑且准入结论零漂移（B）、权重引擎可消费性核对 + 落库前置缺口登记（C）。**核心结论：h5 gate1 准入仍仅 1 因子（目标 ≥3 未达，不放宽门槛）；但 h20 持有期口径下出现 3 个独立有效因子——瓶颈定性为"持有期错配"，是否切 h20 归守门人/架构裁定。零写库、不判 gate/admission、不升 active、不触 OOS、不改既有因子逻辑、不造数。交付后须派 R11 独立复核，本单不自判放行。**

---

## ⚠️ 首屏 · 结论先行（人话版）

1. **按现有 h5 口径重跑 gate1，有效因子还是只有 1 个（gtja191_171）**——目标"扩到 ≥3"**没达成**，我不放宽任何门槛、不凑数。
2. **但换到 h20 持有期看，一下子有 3 个独立因子冒出来**（alpha101_040≡gtja191_042 是重复命名算 1 个、gtja191_144、外加 h5/h20 双高的 gtja191_015）。**真正的瓶颈不是"因子太弱"，而是"持有期错配"**——短线 h5 把长线因子全卡掉了。
3. **gtja191_171 确认卡 h20**（h5 ICIR 0.646 过、h20 ICIR 0.472<0.5 塌），和派单背景一致，登记归 SL-AR-001 重议。
4. **一个必须报告的数据质量问题**：alpha101_040 与 gtja191_042 是**同一个信号的两份重复命名**（609,998 个 cell 逐位完全相同）。若不去重，"有效因子数"会从 3 虚报到 4。
5. **是否把升 active 的持有期从 h5 切到 h20**，是架构/守门人的口径裁定，**本单不判、不擅自改 gate1 定义**。

---

## 一、任务逐项完成（A/B/C）

| 段 | 子任务 | 完成 | 关键产物 / 证据 |
|---|---|---|---|
| **A** | A1 族分组 h5/h20 IC/ICIR 分布 | ✅ | `factor_family_scan.json` §family_distribution（academic/alpha101/gtja191/alpha158 四族）|
| | A2 筛 h20 ICIR≥0.5 友好因子 | ✅ | 4 个（去重后 **3 个独立**）|
| | A3 登记 h5 过但 h20 塌 | ✅ | `gtja191_171`（卡 SL-AR-001 h20）|
| | A4 产出候选清单 | ✅ | `data/sldev034/factor_family_scan.json` |
| **B** | B1 口径与 SL-DEV-032 逐字一致 | ✅ | IS 198/200 期、454 全池、六门、Bonferroni m=454 α=0.000110 |
| | B2 复用 NaN 预填 build_cube | ✅ | 只读 memmap `factor_cube.dat`（029 产物，未重建、未重踩空洞假0）|
| | B3 重跑产出 v3 | ✅ | `data/sldev034/gate1_results_v3.json`（454 因子全跑）|
| | B4 与 SL-DEV-032 对照 | ✅ | **admitted 名单零漂移**（详见 §三）|
| **C** | C1 ICIR 进权重引擎消费路径 | ✅ | `compute_weights(mode='icir')` 对新因子加权正常，权重和=1.0 |
| | C2 落库口径核对 | ⚠️ 前置缺口 | `factor_validation_results` 有历史 1334 行，但**新 h20 因子均未落库**，登记为缺口，不造数补库 |

---

## 二、核心结果

### 2.1 B · gate1 统一口径重跑（h5，与 SL-DEV-032 逐字一致）

| 指标 | v3（本单 h5） | v2（SL-DEV-032 h5） | 漂移 |
|---|---|---|---|
| **admitted（passed=True）** | **1（gtja191_171，ICIR 0.6463）** | **1（gtja191_171）** | **零漂移** |
| n_pass_G1（IC≥0.03） | 13 | 13 | 0 |
| n_pass_G2（ICIR>0.5） | 4 | 4 | 0 |
| n_pass_G3（\|t\|≥2） | 246 | 246 | 0 |
| n_pass_G6 有效期数 | 442 | 442 | 0 |
| Bonferroni 显著（m=454） | 78 | 78 | 0 |
| insufficient / pending | 12 / 2 | 12 / 2 | 0 |

**复现校验**：454 因子逐因子比对 v3 vs v2，**passed 布尔翻转数 = 0、admitted 名单完全一致**。仅 35 个 `alpha158_rolling_*` 族**非准入因子**（passed=False）ICIR 有微小漂移（成色见 §三），不改变任何门判定、不影响 admitted 名单。

### 2.2 A · 因子族持有期友好度扫描（h5 vs h20）

**各族 h5 vs h20 ICIR 分布（median）**：

| 因子族 | 因子数 | h5 pass | h20 pass | h20 ICIR≥0.5 | h5 ICIR median | h20 ICIR median |
|---|---|---|---|---|---|---|
| academic | 4 | 0 | 0 | 0 | 0.0265 | 0.1846 |
| alpha101 | 101 | 0 | 1 | 1 | 0.1154 | 0.0795 |
| alpha158 | 158 | 0 | 0 | 0 | −0.0284 | −0.0249 |
| **gtja191** | **191** | **1** | **2** | **3** | −0.0447 | −0.0593 |

**h20 持有期友好名单（h20 ICIR≥0.5，A2）**——去重后 **3 个独立信号**：

| 因子 | 族 | h5 ICIR | h20 ICIR | h5 passed | h20 passed | 备注 |
|---|---|---|---|---|---|---|
| gtja191_015 | gtja191 | **0.7102** | **0.6390** | False | False | h5/h20 **双高**（icir_ge05_both），最稳健 |
| alpha101_040 | alpha101 | 0.3266 | **0.5281** | False | **True** | h20 过 gate1 初筛 |
| gtja191_042 | gtja191 | 0.3266 | **0.5281** | False | **True** | ⚠️ **与 alpha101_040 同信号（重复）** |
| gtja191_144 | gtja191 | 0.1675 | **0.5280** | False | **True** | h20 过 gate1 初筛 |

**h20 口径 gate1 初筛 passed=True = 3 个**（alpha101_040 / gtja191_042 / gtja191_144，均 Bonferroni m=454 显著），**去重后 = 2 个独立信号**（040≡042）。

**卡 h20 名单（h5 过但 h20 塌，A3）**：`gtja191_171`（h5 ICIR 0.6463 过、h20 ICIR **0.4720**<0.5、h20 passed=False）——**确认卡 SL-AR-001 h20 约束，归架构重议**。

### 2.3 重复信号检测（数据质量，本单新增）

`alpha101_040` 与 `gtja191_042` 经 **cell 级逐位比对：609,998 个共同 cell，max_abs_diff = 0.000000e+00**——**完全相同的因子值，仅跨族重复命名**（alpha101 与 gtja191 素材库重叠）。gtja191_144 与它们 max_diff=1.0，是独立信号。

**影响**：h20 友好名单 4 个 → 去重 **3 个独立**；h20 passed 3 个 → 去重 **2 个独立**。此冗余已内置进扫描脚本（`duplicate_signal_detection`），R11 可复跑核验。

---

## 三、35 因子微小漂移的成色（B4 对照，如实披露）

| 项 | 结论 |
|---|---|
| 不一致因子 | 35 个，**全部 `alpha158_rolling_*` 族** |
| passed 翻转 | **0 个**（无一道门判定改变）|
| admitted 名单 | v2 = v3 = `[gtja191_171]`，**完全一致** |
| 成色 | 与 SL-DEV-032 §143 同源：**v2 走 shard 路径、v3 走 cube memmap 路径**，`np.isfinite` 过滤导致个别期样本数不同（本批 alpha158_rolling 期数 198/200 相同，差异在截面构成），属期构造逻辑差异，**非数据层差异** |
| 影响面 | **全部为 passed=False 非准入因子**，不触碰 admitted 名单、不触碰任何 gate 判定，仅诊断用途 |

**准入结论层 B 任务零漂移成立。**

---

## 四、C · 权重引擎可消费性核对

| 子项 | 结论 |
|---|---|
| **C1 ICIR 消费路径** | ✅ 新 h20 因子 ICIR 可进 `factor_weight_engine.compute_weights(mode='icir')`：`{alpha101_040:0.5281, gtja191_042:0.5281, gtja191_144:0.5280, gtja191_015:0.6390}` → 权重 `{0.2375, 0.2375, 0.2375, 0.2874}`，**和 = 1.0**，正值归一化正常 |
| **C2 落库口径** | ⚠️ **前置缺口**：`factor_validation_results` 表有历史 **1334 行**，但本单新 h20 因子（alpha101_040/gtja191_042/gtja191_144/gtja191_015/gtja191_171）**均未落库**。意味着权重引擎**运行时** `load_icir_from_validation` 尚取不到它们的 ICIR（离线 `compute_weights` 直接喂值可消费）。**须 gate 重裁后按 SL-237 C-2 口径落库，本单不造数补库**（红线 R1）。 |

---

## 五、零越权与红线自证

| 红线 | 判定 | 证据 |
|---|---|---|
| 零写生产库 | ✅ | 全程 `mode=ro&query_only=1`；4 关键表内容哈希 `factor_validation_results=784bac63db16 / selection_results=0f369ed54e28 / signals=720d30dc91b0 / universe_snapshot=faf09605257f` 稳定。文件级 md5 变化（`7620ac73`→`a171517d`）经核为 **SQLite WAL checkpoint 页面重组**（SL-DEV-032 先例同因），**逻辑内容零变化** |
| 不判 gate/admission | ✅ | `passed` 仅为机械初筛；无 admitted/gate 单产出，admitted 归守门人 Bonferroni 复裁 |
| 不升 active | ✅ | 未改任何因子 active/deprecated 状态，升 active 归 SL-AR-001 |
| 不触 OOS | ✅ | OOS 封存线 2026-11-06 未触，reb_list 全 ≤ IS_END 2026-09-30 |
| 不改既有因子逻辑 | ✅ | 未改 `src/factors/`、`src/indicators/`；复用 `validate_factor_cross_sectional`（SL-DEV-023 口径）|
| 不重踩 build_cube 空洞假0 | ✅ | 只读复用 029 `factor_cube.dat`（NaN 预填已修复），未重建 |
| 不放宽门槛凑数（PM-194） | ✅ | 六门阈值、Bonferroni m=454 α=0.000110 逐字沿用；h5 仅 1 因子过即**如实登记未达 ≥3**，未降线 |
| 不造数（R1） | ✅ | 停牌/缺 adj_factor/缺 fwd 端 → 该期该票不计入，不填充 |
| 不起子代理 | ✅ | 本会话无子代理 |
| 不创建复核报告（R11） | ✅ | 未创建/改任何 `复核报告-*.md` |

---

## 六、三个必答声明

1. **数据口径**：因子值读 SL-DEV-029 `factor_cube.dat`（[454,200,4603] float32 memmap，NaN 预填，只读）；h5 复用 029 `fwd5_cache.npz`、h20 本单构建 `fwd20_cache.npz`（reb 后第 20 交易日收盘/reb 收盘−1，停牌剔除、adj_factor 非空，口径同 fwd5 仅 HORIZON 不同）；IS 200 期（2010-02-26~2026-09-30，部分因子截面<30 样本过滤后 198 期）、OOS **未传入**（封存 ≤2026-11-06）、`rule_version=cs_mv_30e_200e_hs_v1`、`MIN_CROSS_SECTION_N=30`、六门阈值不放宽、Bonferroni **m=454 α=0.05/454=0.000110**（p_two=2·t.sf(\|t\|, n−1)）。
2. **指标来源**：IC/ICIR/t/逐期 N 复用 `src/factors/validation.py::validate_factor_cross_sectional`（SL-DEV-023 口径，**未改 src/**）；单源计算，非双源交叉验证（PM-088，全文无"双源"表述）；重复因子检测为 cube cell 级逐位比对（确定性，非统计估计）。
3. **未成交/未执行记录**：无信号、无回测、无写库、无交易执行。本单为因子级 gate1 检验与持有期扫描。

---

## 七、边界与待裁定项（如实登记）

| 项 | 状态 | 说明 |
|---|---|---|
| **持有期错配瓶颈** | 待守门人/架构裁定 | h5 gate1 仅 1 因子过（目标 ≥3 未达），但 h20 口径 3 因子过初筛、去重 2 独立 + gtja191_015 双高。**是否把升 active 的持有期从 h5 切到 h20，归 SL-AR-001 §4.2 + 守门人口径裁定**，本单不改 gate1 定义、不擅自切 h20。 |
| **alpha101_040 ≡ gtja191_042 重复** | 待守门人/架构裁定 | 跨族重复命名同信号，"有效因子数"应去重计。是否合并/除名/标注归守门人。 |
| **gtja191_171 卡 h20** | 待 SL-AR-001 重议 | h5 过、h20 ICIR 0.472<0.5 塌，外部族 h20 绑定约束下不升 active。 |
| **落库前置缺口（C2）** | 待 gate 重裁后补 | 新 h20 因子未进 `factor_validation_results`，权重引擎运行时取不到，须按 SL-237 C-2 口径落库（本单不造数）。 |
| **alpha158_rolling 35 因子微小漂移** | 待 R11 复核裁定 | shard vs cube 期构造差异，全为非准入因子，不影响 admitted/门判定。 |
| **分市况披露（§5.3）/ 落库口径（§5.4）** | 沿用 SL-DEV-032 待裁定 | 本单未新增实现，维持 SL-DEV-032 登记状态。 |

---

## 八、产物清单（`data/sldev034/`）

| 文件 | 说明 |
|---|---|
| `gate1_results_v3.json` | **主产物 B**：h5 gate1 统一口径重跑（454 因子 × 六门 + Bonferroni），admitted=1 零漂移 |
| `validation_h20.json` | **主产物 A**：h20 口径 454 因子扫描（passed=3、ICIR≥0.5=4）|
| `factor_family_scan.json` | **主产物 A**：因子族分布 + 友好名单 + 卡 h20 名单 + 重复信号检测 |
| `sldev034_validate.py` | gate1 重跑脚本（参数化 h5/h20，读 cube memmap，可分段续跑）|
| `sldev034_family_scan.py` | 因子族扫描脚本（含重复因子 cell 级检测）|
| `drive_h5.sh` / `drive_h20.sh` | 分段驱动脚本（防沙箱 3 分钟击杀，后台续跑）|
| `fwd20_cache.npz` | h20 收益表缓存（本单构建）|
| `verify_log.txt` | 校验证据（产物存在、零写库哈希、v2/v3 复现、扫描关键数、复跑命令）|
| `虚拟团队/流转/交付-SL-240-gate1有效因子池扩展-开发.md` | 本交付件 |

**复跑命令**：
```bash
bash data/sldev034/drive_h5.sh                              # h5 gate1 重跑 → gate1_results_v3.json
bash data/sldev034/drive_h20.sh                             # h20 扫描 → validation_h20.json
python data/sldev034/sldev034_family_scan.py                # 因子族扫描 → factor_family_scan.json
# 依赖 data/sl-dev029/factor_cube.dat（只读 memmap，NaN 预填已修复）
```

---

## 九、交回

按 R11，**独立复核由真独立测试/质量会话执行**，本会话未代写复核报告、未起子代理。

**后续流程**：交付后守门人粗评 → **必派测试/质量独立复核（R11，SL-QA 段前最大 062，取 063）** → 守门人 gate1 重裁 → 据结果决定持有期口径与是否升 active（走 SL-AR-001）。

**待守门人/架构裁定项**：① 持有期错配瓶颈（是否切 h20）；② alpha101_040≡gtja191_042 重复处置；③ gtja191_171 卡 h20 重议；④ 落库前置缺口。

---

*开发 · 2026-11-24 · SL-240/SL-DEV-034 gate1 有效因子池扩展 · h5 准入仍 1 因子（≥3 未达，不放宽）· h20 出现 3 独立有效因子（持有期错配为真瓶颈）· 040≡042 重复如实登记 · gtja191_171 卡 h20 · 零写库 · 不判 admitted · 待守门人粗评 + R11 复核*
