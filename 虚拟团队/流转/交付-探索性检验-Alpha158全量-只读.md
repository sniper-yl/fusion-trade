# 交付 · Alpha158 全量探索性检验（只读 · 不计 R6 · 不用于筛选）

**任务**：ALPHA158-EXPLORE（探索性检验，非 SL-DEV 单，依据用户 2026-11-15 11:13 会话指令经 PM 转达）
**产出会话**：开发（本会话）· 2026-11-15
**脚本**：`data/sl-explore/prototype_explore.py`（四阶段：lock-only / load / main / parity / report）
**结果**：`data/sl-explore/alpha158_full_results.json` + `alpha158_full_summary.csv`
**事前锁定**：`data/sl-explore/trials_ledger.json`（11:38，先于任何 IC 计算）
**对拍闸门**：`data/sl-explore/parity_check.json`（verdict=PASS）
**零越权取证**：`data/sl-explore/verify_zero_write.json` + `fingerprint_before/after.json`

---

## ⚠️ 首屏声明（必读，5 条）

1. **本检验为探索性，不计入试验次数（R6 豁免）**。豁免依据 = 用户 2026-11-15 11:13 拍板「本检验为探索性，不计入试验次数、不用于筛选、不改变注册表状态」+ 先例 SL-DEV-014 Step1 诊断不计 R6。**守门人对 158 探索检验的 R6 条文对齐（SL-RED-002 方向）待补**；在补文前 `trials_ledger.json` 即豁免唯一书面依据。
2. **本结果为分布描述，任何人不得直接据此筛因子**（锁条写入 ledger）。若后续引用本结果提名因子进入预注册/验证，**必须按 ≥158 检验分母重新做多重校正并经守门人批准**；不得直接按 |ICIR| 或 p 值排序挑因子（防探索结果洗成 cherry-pick 试验账盲区）。
3. **t/p 值因重叠持有期严重膨胀，仅作分布参考，不构成显著性判定**。持有期 h=20 而网格日频（4068 期），相邻期收益窗口重叠 → IC 序列自相关 → 单样本 t 检验的自由度远被高估。所有 |t|>25、p<1e-200 量级均属此膨胀产物，不代表真实信噪比达此水平。
4. **口径偏差 4 条**（详见 ledger `caliber_deviations_registered`）：①截面 v1 全 A 不∩两融（纯量价因子不依赖两融数据，与 015 差异）；②vwap 库内无字段、amount/volume 派生（实测≈未复权收盘，元/股；全部 $vwap 用法与价格同现成比值、复权因子相消）；③批实现（掩码分组批量 lstsq）+ 30 期×158 列对拍官方 `preprocess()` 替代锚点自检（A6 锚点属两融截面、本截面不可比）；④换手率=rank 相邻期一阶自相关（MVP 近似口径）、单调性=截面 5 分位组均 h20 收益单调期占比。
5. **IC 计算为语义等价的向量化实现**（Pearson + RankIC/Spearman + min_n=30），非直接调用 `validation.cross_sectional_ic_one_period`；与 013/014/015 同一函数的口径一致。

---

## 一、范围与网格

| 项 | 值 |
|---|---|
| 因子数 | **158**（`FACTOR_FUNCS` 全集，代码断言 `len==158==ALPHA158_COUNT`，不增不减、无参数网格、无事后筛选） |
| 截面 | research_universe_v1 全 A（不∩两融） |
| 频率 | 日频（交易日历全网格 4068 期；T 收盘因子 / T+1 建仓） |
| 持有期 | 20 个交易日（OOS 封存线 ≤ 2026-11-06） |
| 有效期 | **3807**（93.6%） |
| fail-closed | pre_first_screen 19 期 + pool_too_small 242 期 = 261 期 |
| 预处理 | 官方 JOINT_NEUTRALIZE 口径（MAD×5 winsorize → 行业哑变量+log市值联合 OLS 残差 → Z-score ddof=0），列级 fail-closed |

**批预处理在 3807 有效期中无系统性 fail**：聚合 fail 仅有 pre_first_screen(3002=19×158) 与 pool_tooo_small(38236=242×158)，无 preprocess_fail / min_n / degenerate / no_mv_daily。

---

## 二、|ICIR| 分布（158 因子全量，非筛选）

| 分位 | 值 |
|---|---|
| min | 0.0043 |
| Q25 | 0.1553 |
| **median** | **0.2383** |
| Q75 | 0.3457 |
| max | **0.6356**（alpha158_rolling_10_corr，白名单内） |

- **|ICIR| > 0.3**：54 个因子
- **|ICIR| > 0.5**：8 个因子（全部集中在 rolling_*_corr/cord 与 price_0_vwap）
- **p < 3.16e-4（Bonferroni-158 参照线）**：150 个因子——因第 3 条声明（重叠期 t 膨胀），此计数**仅为分布描述**，不构成筛选
- IC_mean > 0：63 个；IC_mean < 0：95 个（方向性无整体偏移，符合预期）

**Top 12 |ICIR|（分布展示，非推荐）**

| factor_id | IC | ICIR | win_rate | 单调性 | 换手 | 白名单 |
|---|---|---|---|---|---|---|
| alpha158_rolling_10_corr | −0.0342 | −0.636 | 0.267 | 0.079 | 0.835 | Y |
| alpha158_price_0_vwap | +0.0435 | +0.628 | 0.738 | 0.080 | 0.898 | Y |
| alpha158_rolling_20_cord | −0.0315 | −0.591 | 0.291 | 0.092 | 0.906 | N |
| alpha158_rolling_20_corr | −0.0345 | −0.581 | 0.286 | 0.107 | 0.915 | N |
| alpha158_rolling_30_cord | −0.0306 | −0.575 | 0.298 | 0.097 | 0.923 | N |
| alpha158_rolling_5_corr | −0.0270 | −0.570 | 0.290 | 0.050 | 0.639 | N |
| alpha158_rolling_10_cord | −0.0274 | −0.530 | 0.304 | 0.074 | 0.851 | N |
| alpha158_rolling_30_corr | −0.0317 | −0.527 | 0.307 | 0.094 | 0.935 | N |
| alpha158_rolling_60_cord | −0.0260 | −0.482 | 0.319 | 0.094 | 0.939 | N |
| alpha158_rolling_20_qtld | +0.0380 | +0.434 | 0.663 | 0.094 | 0.852 | N |
| alpha158_rolling_5_cord | −0.0207 | −0.428 | 0.349 | 0.049 | 0.720 | N |
| alpha158_rolling_30_ma | +0.0407 | +0.425 | 0.652 | 0.133 | 0.895 | N |

**白名单 20 vs 其余 138**：中位 |ICIR| **0.279 vs 0.237**——白名单未系统性优于其余因子，说明白名单选入逻辑并非基于 |ICIR| 排序（与 lock_note「白名单按结构/可解释性选入、非按回测表现」一致）。**此对照仅为描述，不构成白名单有效性判断。**

---

## 三、对拍闸门（批实现 vs 官方 preprocess）

```
verdict        = PASS
checks         = 4582   （30 随机期 × 158 因子，仅计双方均成功或双方一致 fail）
mismatches     = 0
worst_absdiff  = 2.07e-13   （容差 1e-10，余量 3 个数量级）
```

- 对拍对象：批实现（`_joint_residual_batch` + `_zscore_batch`）全链路 vs 官方 `preprocess(joint_neutralize=True)` 全链路（含其内部 winsorize + 联合 OLS + zscore），双向 fail 一致性 + NaN 位置显式比对。
- **运行前另做了独立等价性验证**：三组合成数据（含无行业票、NaN 因子值、极端值、MAD=0 不裁剪场景）批 vs 官方**逐值 maxdiff=0**。真实数据对拍最差 2e-13 为浮点 lstsq 分解的机器精度级差异，属预期。
- 结论：批实现与官方 `preprocess(JOINT)` 在本截面**数值等价**，全量 4068 期的批处理结果可信。

---

## 四、R6 处置（探索豁免登记 + 锁条）

| 项 | 内容 |
|---|---|
| counted | **False**（不计入试验次数） |
| exemption | 用户 2026-11-15 11:13 拍板；先例 SL-DEV-014 Step1 诊断不计 R6 |
| pending_ratification | 守门人对 158 探索检验的 R6 条文对齐（SL-RED-002 方向）待补 |
| exploration_log | n_tests_run=158（单格 h20/daily/v1），日志账非 R6 计数 |
| **lock_clause** | 本结果仅作分布描述。任何后续引用本结果提名因子进入预注册/验证，必须按 **≥158 检验分母**重新多重校正并经守门人批准；**不得直接按 \|ICIR\| 或 p 值排序挑因子**（防探索结果洗成 cherry-pick 试验账盲区） |

---

## 五、零越权取证（三层判定）

**重要说明**：本项目生产库为共享库，探索执行期间有其他会话（DS-DE-024/DS-DE-037）并发写入。因此前后库指纹比对**无法归因**，必须结合代码审计分层判定。

| 层 | 判定 | 证据 |
|---|---|---|
| **1. 注册表零变更** | ✓ **true** | `factor_registry.sqlite` md5 `aa0f524b…` 精确匹配基线；`factor_meta` 185 行；状态分布 draft=47 / deprecated=138（**注：20 是白名单数，47 是全部 draft，包含白名单+其他草稿**） |
| **2. 本会话代码只读** | ✓ **true** | `prototype_explore.py` 代码审计：4 处生产库连接**全部为 `mode=ro` URI**；memmap r+/w+ 是对自己的临时面板文件（非生产库）；脚本内无 INSERT/UPDATE/CREATE |
| **3. 库表前后指纹比对** | ✗ **不可归因** | before(11:38) vs after(13:55) 有 **8 表 changed**，但混入并发会话写入：`daily_market_cap`/`share_capital`（DE-024 补历史数据）、`industry_tree`/`stock_industry`/`concept_block`/`concept_membership`/`zs_index`（DE-024/DE-037 补行业/概念/席位分类，max_snapshot=2026-11-11）、`data_source_registry`（DE-024 注册新源） |

**并发进程证据**（fingerprint_after 时刻）：PID 20864 = `scripts/de024_family_b.py`（DS-DE-024）、PID 4616 = `scripts/de037_fetch_seats.py`（DS-DE-037）——**均非本会话触发**。

**总判定 `verdict_zero_write = true`**（注册表零变更 + 代码只读两层通过）。库指纹 changed 列表**如实记录但不归因于本会话**（代码审计证明本会话全程只读）。

**取证方法缺陷已识别**：`scripts/db_fingerprint.py` 第 16 行用默认读写连接（非 `mode=ro` URI），虽只 SELECT 不写内容，但开关时触发 mtime 副作用（DB mtime=13:55:30 = fingerprint_after 完成时刻）。此缺陷不影响内容归因（fingerprint 只读行数+md5），但建议后续改进为 `mode=ro` URI。

边界遵守：只读生产库（代码审计证明）/ 零写库（无 INSERT/UPDATE）/ 不改注册表与白名单（md5 匹配基线）/ 不落因子 / 不发预注册 / 不判 gate / 不触样本外（全部日期 ≤ 2026-11-06）/ 不改 src/。

---

## 六、局限（不隐瞒）

1. **重叠持有期 t/p 膨胀**（首屏声明第 3 条）——|t|>25 量级不代表真实信噪比，须在后续正式检验中用 Newey-West 或不重叠窗口重估。
2. **vwap 派生**（首屏声明第 4 条②）——库无 vwap 字段，用 amount/volume 派生；若后续正式检验需 $vwap 精确口径，须先评估派生偏差对相关因子的量级影响。
3. **换手率/单调性为 MVP 近似口径**（首屏声明第 4 条④），不作策略成本/有效性判断依据。
4. **探索结果不构成任何因子的准入资格**——`is_admission_basis` 一律 False，未标记任何因子为准入基础；正式准入须走完整预注册→gate1~6 链路（当前 gate1 未放行、gate2~6 冻结）。
5. **本交付件与结果文件 mtime 均晚于事前锁定的 trials_ledger.json**（时序可核），锁定先于任何 IC 计算。
6. **共享库并发写入导致库指纹不可归因**（第五节第 3 层）——这是本项目生产库的常态，本会话通过代码审计证明只读，但建议后续探索任务在独立快照或独占时段执行以简化取证。

---

## 七、交回

本交付件与全部结果文件已落 `data/sl-explore/`。请 PM 验收；R6 条文对齐与豁免批准请守门人补条文确认。
