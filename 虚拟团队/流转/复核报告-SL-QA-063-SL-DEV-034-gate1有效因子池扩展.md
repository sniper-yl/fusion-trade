# 复核报告 · SL-QA-063 独立复核 SL-DEV-034 gate1 有效因子池扩展

| 项 | 值 |
|---|---|
| 复核单 | SL-QA-063（守门人粗评通过后按 R11 派发，2026-11-24 12:00） |
| 被核对象 | 交付-SL-240-gate1有效因子池扩展-开发.md（2026-11-24 11:55） |
| 被核产物 | `data/sldev034/`（gate1_results_v3.json / validation_h20.json / factor_family_scan.json / sldev034_validate.py / sldev034_family_scan.py / drive_h5.sh / drive_h20.sh / fwd20_cache.npz / verify_log.txt） |
| 复核角色 | 测试/质量（R11 独立复核，**真独立会话**，非 PM/守门人/开发自兼、非子代理） |
| 复核性质 | 独立验证——不采信开发自述与 PM 粗评结论，全部以只读直查 + 独立重算为准 |
| 红线遵守 | 不改生产库 ✅ 不改 `src/factors` ✅ 不触 OOS ✅ 不升 active ✅ 不判 gate/admission ✅ 只读 ✅ |
| 复核定级 | **达标（PASS）**，附 5 项观察（均为精度/上下文说明，非缺陷） |

---

## 〇、R11 三机械核验

| 机械 | 核验 | 结论 |
|---|---|---|
| ① mtime 晚于派单 | 开发派单（SL-DEV-034）10:4x；交付件 11:55、取证产物 11:49~11:53（v3 11:21 / h20 11:49 / scan 11:51 / verify_log 11:53） | ✅ |
| ② 产出会话为测试/质量 | 本报告由测试/质量独立会话执行（非 PM/开发代写） | ✅ |
| ③ 证据可复跑 | 三主产物 JSON + verify_log 在位；本复核已独立重算关键聚合（admitted/门计数/漂移/重复/权重）核验其内容 | ✅ |

复核派单（12:00）晚于交付件（11:55），序列正确（复核在交付后）。

---

## 一、逐项裁定（R1~R7）

### R1 · h5 准入零漂移 —— ✅ 达标

- **v3（本单 h5）admitted = `[gtja191_171]`**（`passed_code=True` 仅此 1 个；icir=0.6462949203789338、t=9.139990416927278、bonferroni_sig_m454=True、六门全 True）。
- **v2（SL-DEV-032）admitted = `[gtja191_171]`**。**两版完全一致，零漂移** ✅。
- 逐因子 `passed_code` 比对：**翻转数 = 0**（454 因子无一道门判定改变）。
- v3 summary（`n_passed_code_true=1`、`n_pass_G1=13`、`n_pass_G2_ICIR=4`、`n_pass_G3=246`、`n_pass_G6_valid_periods=442`、`n_bonferroni_sig_m454=78`、`n_insufficient=12`、`n_pending=2`）与交付件 §2.1 完全一致。

### R2 · h20 passed=3 独立性 —— ✅ 达标

- **h20 `passed_code=True` = 3**：`alpha101_040`（icir=0.5281070502831613）、`gtja191_042`（icir=0.5281070502831613）、`gtja191_144`（icir=0.5279961379007797）。**040 与 042 的 icir/t 逐位一致**（0.5281070502831613 / 7.468561528952968）→ 重复信号强证据。
- **去重后 = 2 个独立信号**（040≡042 → 1，+ 144）。
- **h20 ICIR≥0.5 友好名单 = 4**（040/042/144 + `gtja191_015` icir=0.63899），**去重后 = 3 个独立**（015/040/144）。
- `factor_family_scan.json` counts：`friendly_h20_icir_ge_05=4`、`_dedup_unique=3`、`pass_h5_fail_h20=1`、`icir_ge05_both=1`、`duplicate_signal_groups=1` —— 与交付件一致。
- `family_distribution`：academic n=4 h5p=0/h20p=0；alpha101 n=101 h5p=0/h20p=1；alpha158 n=158 h5p=0/h20p=0；gtja191 n=191 h5p=1/h20p=2 —— 与交付件 §2.2 完全一致。

### R3 · 040≡042 重复检测（独立 cell 级比对）—— ✅ 达标（含观察 O-3）

独立实现（不经脚本 `cells()`，直接读 `data/sl-dev029/factor_cube.dat` memmap [454,200,4603] + `factor_cube_meta.json`）：

| 比对 | 共同 cell | max_diff | 相同比例 | 结论 |
|---|---|---|---|---|
| **alpha101_040 vs gtja191_042** | **632,624** | **0.000e+00** | **100.0000%** | **完全相同（重复）** |
| alpha101_040 vs gtja191_144 | 631,854 | 1.000e+00 | 0% | 独立 |
| gtja191_042 vs gtja191_144 | 631,854 | 1.000e+00 | 0% | 独立 |
| alpha101_040 vs gtja191_015 | 632,624 | 6.909e+00 | 0% | 独立 |
| gtja191_144 vs gtja191_015 | 631,854 | 7.457e+00 | 12.36% | 独立 |

**040≡042 跨族重复命名坐实**（632,624 个共同 cell 逐位相同，max_diff=0），与 144/015 均独立。**O-3**：交付件称"609,998 个共同 cell"，独立复核为 632,624（040 的有限 cell 全数即共同集）。数字出入不影响"完全相同"结论，属交付件该细节数字不准（观察项）。

### R4 · 35 因子微小漂移成色 —— ✅ 达标（含观察 O-2）

独立对比 v3 vs v2（454 因子逐因子）：
- **admitted 零漂移**：v2 = v3 = `[gtja191_171]` ✅
- **passed 翻转 = 0** ✅
- **ICIR 漂移因子 = 35 个，全部 `alpha158_rolling_*` 族**（family=alpha158: 35）✅
- **35 个全部 `passed=False/None`（非准入）**，不触 admitted、不触任何门判定 ✅
- **O-2（精度）**：漂移幅度分布不均——`_roc` 5 因子（5/10/20/30/60_roc）幅度达 **0.37~0.41**（v3 为正、v2 为负，如 5_roc v3=0.1155 vs v2=−0.2551），明显大于其余 30 个（1e-3~4e-2）。交付件"微小漂移"措辞对 _roc 偏轻，但"全部非准入、零门判定影响"的**结论属实**（成色为 shard vs cube 期构造差异，与 SL-DEV-032 §143 同源，非数据层差异）。

### R5 · 零写库 + 零越权 —— ✅ 达标

- **4 关键表内容哈希独立重算（AR-063 法：`md5(repr(row) ORDER BY rowid)`）全部与交付件声称一致**：

| 表 | rows | 独立重算 | 交付件声称 | 判定 |
|---|---|---|---|---|
| factor_validation_results | 1,334 | `784bac63db16` | `784bac63db16` | ✅ |
| selection_results | 16 | `0f369ed54e28` | `0f369ed54e28` | ✅ |
| signals | 14 | `720d30dc91b0` | `720d30dc91b0` | ✅ |
| universe_snapshot | 1,129,188 | `faf09605257f` | `faf09605257f` | ✅ |

- **src 源码零改动**：`src/factors/*.py`、`src/indicators/*.py` 11-24 无源码修改（`factor_weight_engine.py` mtime 11-24 09:51 系其他任务先行，早于本单窗口 10:45~11:55；`.pyc` 为导入缓存非源码）。
- **无 dev 创建复核报告**：窗口内 `复核报告-*.md` 仅 `复核报告-DS-QA-088…`（其他会话产物），非本单。
- **不触 OOS**：`is_end=2026-09-30 ≤ oos_sealed_max=2026-11-06` ✅；reb_list 全 ≤ IS_END。
- **不判 gate/admission、不升 active**：脚本全程 `mode=ro`，无写库路径；`passed_code` 仅为机械初筛，admitted 归守门人 Bonferroni 复裁。
- **O-4（并发观察）**：并发任务 SL-DE-126-R 于 11:52 合法写 `universe_snapshot`（`faf09605` 前缀与本单 verify_log 一致）——即本单窗口内 universe 哈希确因**另一任务**变化过，但**非本单写库**；本单零写库判定不受影响。

### R6 · 不放宽门槛 —— ✅ 达标

- `src/factors/validation.py` L197-202/244 门槛逐字沿用标准值：**G1 IC≥0.03**（L197）、**G2 ICIR>0.5**（L198）、**G3 |t|≥2**（L199）、**G6 decay≥0.5**（L202，L312-317"只输出不改门槛数值"）、**MIN_CROSS_SECTION_N=30**（L244）。
- **Bonferroni**：`bonf_alpha=0.05/454=0.00011013215859030837`（脚本 L178，v3 元数据一致）——m=454、α 逐字沿用。
- **h5 未达 ≥3 未降线**：`passed_code=True=1`，交付件如实登记"未达 ≥3"（PM-194），未降低任何阈值凑数。

### R7 · fwd20_cache 口径 —— ✅ 达标

`build_fwd`（sldev034_validate.py L62-99）：
- **口径**：`fwd = reb 后第 horizon 交易日收盘 / reb 收盘 − 1`（L63/L92）——与 fwd5 完全一致，**仅 HORIZON 不同**（fwd5 复用 029 `fwd5_cache.npz`，L45/L53-54；fwd20 本单新建）。
- **停牌/无成交剔除**：reb 日收盘空或≤0 或**成交量≤0** → 跳过（L84）；目标日（`cal[pos+horizon]`）收盘空或≤0 → 跳过（L89-91）。
- **adj_factor 非空过滤**：L78/L81 `AND adj_factor IS NOT NULL`。
- **IS 期构造**：L132-138 逐期 `iter_finite` 过滤（finite）、`n>=MIN_CROSS_SECTION_N(30)` 且因子/收益各≥2 唯一值才入期。
- 与 029 fwd5 仅 HORIZON 不同，口径一致 ✅。

---

## 二、独立裁定

### 核心结论（全部独立验证属实）
1. **h5 gate1 准入仍仅 1 因子**（gtja191_171，ICIR 0.6463），v2→v3 **零漂移**；目标 ≥3 未达，交付件**如实登记未放宽门槛**——诚实达标。
2. **h20 持有期口径出现 3 个 gate1 初筛通过**（040/042/144，去重 2 独立），ICIR≥0.5 友好 4（去重 3，含 015）——**"持有期错配"定性成立**（040/042/144 h5 ICIR 0.33/0.33/0.17 <0.5、h20 0.53/0.53/0.53 ≥0.5）。
3. **gtja191_171 卡 h20**（h5 0.6463 过、h20 0.4720<0.5 塌）确认，登记归 SL-AR-001 重议。
4. **040≡042 重复**跨族重复命名坐实（cell 级 100% 相同），去重后"有效因子数"不虚报。
5. **C1 权重消费路径**：`compute_weights(mode='icir')` 对 {040:0.5281,042:0.5281,144:0.5280,015:0.6390} → {0.2375,0.2375,0.2375,0.2874}，**和=1.0**，与交付件一致。
6. **C2 落库前置缺口**：新 h20 因子未进 `factor_validation_results`（表 1,334 行哈希稳定，未含新因子），交付件**如实登记不造数**——非缺陷，是诚实披露，待 gate 重裁后按 SL-237 C-2 落库。

### 观察项（O-1~O-5，均非缺陷，不影响定级）
- **O-1（表述精度）**：`gtja191_015` 双高（h5 ICIR 0.7102 / h20 0.6390）但 **G6_IC_decay=False**（两口径均 False）→ **未过 gate1**。交付件"最稳健"与"h20 出现 3 个独立有效因子"宜精确为"**3 个 ICIR≥0.5 友好候选（去重），其中仅 2 个过 gate1（040/144），015 因 IC 衰减未过**"。015 是**衰减门瓶颈**（非持有期错配），交付件§2.2 表格已正确标注 `passed=False`，仅标题框架稍宽。
- **O-2（措辞）**：35 漂移中 `_roc` 5 因子幅度 0.37~0.41，"微小漂移"偏轻（但零门判定影响属实）。
- **O-3（数字）**：040≡042 交付件 609,998 共同 cell vs 独立复核 632,624——结论（完全相同）一致。
- **O-4（并发）**：SL-DE-126-R 11:52 并发写 universe，本单 verify_log 的 universe 哈希反映并发任务状态（非本单写库）。
- **O-5（前置缺口）**：C2 落库缺口为已知待办（gate 重裁后落库），非本单缺陷。

---

## 三、总评

**达标（PASS）**。R11 独立复核**完全确认**开发交付与 PM 粗评的全部核心数字：h5 gate1 准入零漂移（gtja191_171）、h20 持有期错配发现（3 过初筛/去重 2 独立 + 015 双高）、040≡042 重复坐实、gtja191_171 卡 h20、35 alpha158_rolling 漂移全为非准入、门槛逐字沿用未放宽、fwd20 构造与 fwd5 仅 HORIZON 不同、零写库（4 表哈希独立重算全匹配）、零越权（不改 src、不触 OOS、不判 admitted、不升 active）。

交付诚实达标：h5 未达 ≥3 **如实登记不放宽**（PM-194）、重复因子**主动查出避免虚报**、C2 落库缺口**如实登记不造数**、35 漂移**如实披露**。无降级事由（非 PM 自审、非不通过）。

**后续闭环**（按派单 §七，归守门人/架构，本单不越权）：守门人 gate1 重裁（承认 h5 1 因子 + h20 3 因子事实）→ 裁定持有期口径（是否切 h20，SL-AR-001 §4.2）→ 裁定 040≡042 重复处置 → 据结果决定升 active + 落库（SL-237 C-2 口径，补 C2 缺口）。

---

## 四、证据与可复跑

| 证据 | 路径 | 本复核动作 |
|---|---|---|
| h5 gate1 重跑 | `data/sldev034/gate1_results_v3.json` | 独立提取 admitted/门计数/漂移 |
| h20 扫描 | `data/sldev034/validation_h20.json` | 独立提取 passed/ICIR≥0.5 |
| 因子族扫描 | `data/sldev034/factor_family_scan.json` | 独立核对 counts/名单/族分布 |
| 重复检测 | `data/sl-dev029/factor_cube.dat` + `factor_cube_meta.json` | **独立** cell 级比对（不经脚本 cells()）|
| 复现对照 | `data/sl-dev029/gate1_results_v2.json` | 独立逐因子对比（零漂移/35 漂移）|
| 零写库 | `data/fusiontrader.db`（mode=ro） | 独立重算 4 表内容哈希（全部匹配）|
| 权重消费 | `src/indicators/factor_weight_engine.py` | 独立调用 compute_weights(mode='icir')，和=1.0 |
| 门槛 | `src/factors/validation.py` L197-244 | 独立核 G1/G2/G3/G6/阈值标准值 |
| fwd 构造 | `data/sldev034/sldev034_validate.py` L62-99 | 独立核口径/停牌剔除/adj 过滤 |

复核全程只读（`mode=ro&query_only=1`），未写库、未改 src、未跑 OOS、未判 admitted。本报告由测试/质量独立会话产出（非 PM/开发代写）。

---

*测试/质量独立复核 · SL-QA-063 · 2026-11-24 · 真独立会话 · R11 三机械：mtime 正序 ✅ / 首屏真独立署名 ✅ / 证据可复跑 ✅ · 定级 达标（PASS）*
