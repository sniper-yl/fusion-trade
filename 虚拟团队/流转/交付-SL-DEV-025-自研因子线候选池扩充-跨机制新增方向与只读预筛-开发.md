# 交付 · SL-DEV-025 · 自研因子线候选池扩充：跨机制新增方向 + 只读预筛

> **执行**：开发会话（用户驱动，会话指令派发）· 完成 2026-11-17 14:03:14
> **承接**：策略线自研因子线第二轮候选池扩充（SL-DEV-024 闭环后续，台账 SL-098/SL-099 方向）

---

## ⚠️ 首屏 · 探索口径声明（R6 探索性检验型）

**本单为探索性预筛，产出的 shortlist 不得用于筛选、入围、准入或作为策略结论。** shortlist 仅圈定后续正式检验的候选范围；升正式检验须守门人另立锁定单，并按 ≥20 候选池规模（024 池 16 + 本批 4）折算多重校正分母。本单**不判 gate、不改注册表状态、不发预注册、不触样本外**。

- **R6 记账：+0 格 / +0 次**（探索豁免四前提齐备：用户拍板 / 事前锁定 / 首屏声明 / 只读自证），末值维持 **135 格 / 第 13 次**。
- **配额核对**：024 已构造 16 + 本批 4 = **20/20**（R6/SG-005 自定义 ≤20）；本单落注册表 draft 数 = 0（`custom_factor_registry` 实测 0 行）。
- **取证总判**：`verdict_all=true`（V1=PASS / V2=PASS / V3=PASS / V4=PASS / V5=PASS）。

**人话版结论**：在 SL-DEV-024 的 16 个方向之外，又找了一批**讲得清经济学道理、且与上一轮不雷同**的新角度（龙虎榜关注度规模、股权激励解禁、可转债转股稀释、龙虎榜频次残差），在历史成分池里做了一次只读预筛。**这轮只是"圈候选"，不是"选因子"**——没有因子被判定入围或准入；且本批真正"全新机制"的两个供给类候选（激励解禁、转股稀释）信号很弱，达线的反而是与上一轮龙虎榜同源的残差版，须诚实说明其非独立新证据。

---

## 一、为什么是这条线（守门人定调，本轮换范式）

旧范式已证伪：23 个自研量价因子全历史 0/23、最强 |ICIR|=0.4013<0.5、方向 23/23 为负（SL-020）。SL-DEV-024 构造 16 个机制候选、shortlist 仅 2 条且同属 Amihud 非流动性族（高度共线、本质一个证据）。**本轮目标＝跨机制、与 024 低共线的新方向**，为 gate1 重启所需"一批候选集体达标"攒料。严禁价格量算子堆砌、数据挖掘式无叙事组合、同族换窗口/换参。

### 4 个跨机制新候选（每条附经济学假说 + 与 024 低共线说明）

| 候选 id | 方向 | 经济学假说 | 预期方向 | 失效条件 |
|---|---|---|---|---|
| mech_lhb_concentration | 微观结构·关注度/资金集中度 | 龙虎榜成交额占当日市场成交额比重高，说明该票异动吸引了集中资金博弈、市场关注度异常聚集；attention 驱动的高关注后常见均值回复 | −（关注度集中度高则后续偏弱） | 真实主升浪初期的集中放量是延续而非反转；与净买强度/上榜频次共线须诊断 |
| mech_incentive_unlock | 筹码结构·股权激励解禁 | 股权激励限售股解禁上市，激励对象获得流通权，潜在抛压增加供给，短期压制价格 | −（近期激励解禁量占流通股本比例高则偏弱） | 解禁量占比小、激励对象增持；与 IPO/增发限售解禁高度重叠则非独立供给 |
| mech_cb_convert | 筹码稀释·可转债转股 | 可转债转股增加流通股本，稀释每股权益并带来潜在抛压，短期压制价格 | −（近期转股增量占流通股本比例高则偏弱） | 转股温和、稀释比例小；与增发/解禁供给重叠；覆盖窄（约 924 票）须如实登记 |
| mech_lhb_density_resid | 截面相对值·正交残差 | 龙虎榜上榜频次（关注度频率）去除市值组结构后的残差，捕捉『超出门类平均的异常关注度』，关注度驱动的均值回复 | −（残差高则后续偏弱） | 残差与原始密度高度共线（去均值仅去掉市值组结构）；真实趋势股持续上榜；若与 024 lhb_density |corr|≥0.7 判同族，按『只留最强并登记』处理 |

### 因数据缺失/前视不可行剔除的方向（非绩效剔除）
- **投资者结构：龙虎榜机构席位净买 / 机构 vs 游资席位**：stock_lhb_seat/seat_alias 实测仍 0 行；de037 已抓 219,766 条 seat_raw 但尚未入库生产库，属未结案数据管道；按派单『席位结构若仍缺失则登记跳过，勿硬造』跳过
- **事件驱动：股东户数变化 / 回购增持明细 / 股权质押 / 业绩预告 / 机构调研**：生产库无对应表（无 holder_num/buyback_detail/pledge/forecast/research 表）；share_capital.change_reason 的『股份回购』仅股本变动快照非回购金额明细，不足构造派单要求的回购/增持/户数类因子，跳过
- **情绪：涨停板次日溢价 / 连板梯队结构 / 题材轮动**：涨停次日溢价依赖 T+1 开盘/竞价数据（库无竞价/开盘前快照，open 为收盘后补录）；梯队结构/题材轮动需板块实时成分与连板全池排序（concept_membership 为 2026-11-11 快照，有幸存者偏差），均不满足 as-of/L23 无前视硬边界，跳过

---

## 二、只读预筛结果（探索口径，非入围/准入）

- 截面：**universe_snapshot 历史成分 included=1，201 期月度再平衡**（2010-02-26~2026-10-30），禁幸存者偏差。
- 管线：官方 `preprocess(joint_neutralize=True)`（fail-closed）+ `cross_sectional_ic_one_period(min_n=30)`，与 024/gate1 同源；T+1 建仓、持有 h20。
- 探索入围线（仅圈范围）：|ICIR|>0.5 且 |t|>2；共线性 |corr|≥0.7 判同族。

| 候选 id | 方向 | IC | ICIR | t | 有效期 | IC方向 | 入 shortlist | 最强共线对象 | max\|corr\| | 共线桶 |
|---|---|---|---|---|---|---|---|---|---|---|
| mech_lhb_density_resid | 截面相对值·正交残差 | -0.0290 | -0.5039 | -7.127 | 200/201 | negative | ✅ | mech_lhb_concentration | 0.5836 | batch_internal |
| mech_lhb_concentration | 微观结构·关注度/资金集中度 | -0.0214 | -0.3637 | -5.144 | 200/201 | negative | — | mech_lhb_density | 0.8880 | 024_lhb |
| mech_cb_convert | 筹码稀释·可转债转股 | +0.0045 | +0.1916 | +2.710 | 200/201 | positive | — | mech_incentive_unlock | 0.3183 | batch_internal |
| mech_incentive_unlock | 筹码结构·股权激励解禁 | +0.0019 | +0.0727 | +1.005 | 191/201 | positive | — | mech_cb_convert | 0.3183 | batch_internal |

### shortlist（探索口径候选范围）
mech_lhb_density_resid

**残差 vs 母体（mech_lhb_density_resid vs 024 原始 mech_lhb_density）**：|corr| 均值 = 0.5817（200 期，<0.7 不判同族）；即残差保留母体『关注度频率』信号约 0.5817 的相关性，仅去掉了市值组结构，属**衍生因子而非独立新证据**，须诚实登记。

> 达线与否只决定"进不进后续正式检验的候选名单"，**不等于因子有效、入围或准入**。守门人粗评与真独立测试复核后方可推进。

---

## 三、共线性诊断（与 024 shortlist + 本批内部，|corr|≥0.7 判同族）

诊断口径：每候选在有效截面期逐期与 024 shortlist 两因子（mech_amihud_illiq / mech_illiq_resid）、024 龙虎榜两因子（mech_lhb_density / mech_lhb_netbuy）及本批内部两两算 preprocess 后截面 Spearman \|corr\| 均值。

### 本批 4 候选 vs 024 shortlist（Amihud 族）
| 因子对 | mean \|corr\| | 有效期数 | ≥0.7 |
|---|---|---|---|
| mech_lhb_concentration || mech_amihud_illiq | 0.0560 | 200 | False |
| mech_lhb_concentration || mech_illiq_resid | 0.0545 | 200 | False |
| mech_cb_convert || mech_amihud_illiq | 0.0163 | 200 | False |
| mech_cb_convert || mech_illiq_resid | 0.0205 | 200 | False |
| mech_lhb_density_resid || mech_amihud_illiq | 0.0600 | 200 | False |
| mech_lhb_density_resid || mech_illiq_resid | 0.0666 | 200 | False |
| mech_incentive_unlock || mech_amihud_illiq | 0.0194 | 191 | False |
| mech_incentive_unlock || mech_illiq_resid | 0.0201 | 191 | False |

### 本批内部
| 因子对 | mean \|corr\| | 有效期数 | ≥0.7 |
|---|---|---|---|
| mech_lhb_concentration || mech_cb_convert | 0.0831 | 200 | False |
| mech_lhb_concentration || mech_lhb_density_resid | 0.5836 | 200 | False |
| mech_cb_convert || mech_lhb_density_resid | 0.0435 | 200 | False |
| mech_lhb_concentration || mech_incentive_unlock | 0.0997 | 191 | False |
| mech_incentive_unlock || mech_cb_convert | 0.3183 | 191 | False |
| mech_incentive_unlock || mech_lhb_density_resid | 0.0391 | 191 | False |

**判读**：本批 4 候选对 024 shortlist（Amihud 族）\|corr\| 全部 <0.1（0.016~0.067），**确认跨机制、与已入围方向不雷同**。但 `mech_lhb_concentration` 对 024 龙虎榜族 `mech_lhb_density` \|corr\|=0.888（≥0.7 判同族，该候选本轮未达线，已如实登记其非独立）；`mech_lhb_density_resid` 本质是 024 龙虎榜频次的去均值残差（衍生、非独立新证据），如上诚实登记。

---

## 四、口径偏差与边界（如实登记）

- 截面=月度201期（universe_snapshot 历史成分），非019日频4068期；ICIR/t 样本量口径与019不同不可直接比
- 候选1 mech_lhb_concentration 用 lhb_amt_ratio（成交额占市场比=关注度规模），与024 lhb 的 net_buy_ratio/density 不同列不同机制
- 候选2/3 供给类因子=近60日事件增量/当期流通市值，用已发生事件（change_date≤T）防前视；覆盖窄（激励解禁~1642票、转股~924票）如实登记
- 候选4 mech_lhb_density_resid 是 024 mech_lhb_density 的市值组内残差，派单明确的横截面相对值角度；与 024 lhb_density（未入围）属衍生，须诚实登记
- 龙虎榜 as_of=T+1 可见，只用 as_of≤T 记录（防前视）
- 行业中性化用本地 tdxhy.cfg（历史稳定），非 stock_industry 的 2026-11-11 当前快照
- 样本内边界：末期 T+1 建仓后 h20 目标日超 2026-11-06 封存线的期被跳过（fwd 不可得），有效期≤201 如实登记
- ICIR/t 读法：截面 IC 均值小、标准差小使 |ICIR| 与 |t| 偏高，不等于因子强度高；探索入围线仅圈定范围

- 本单属**探索性检验型**（先例=SL-DEV-024）：允许有 IC 预筛结果，但结果仅圈定范围；派单"零消耗自证"按"零写库/零改注册表/只读自证"口径满足。
- 本单无独立派单文件，由用户会话指令派发（会话正文为提示词来源，PM-225 不落盘）。

---

## 五、V1~V5 验收自证

- **V1 探索豁免四前提**（True）：用户拍板（会话指令）/ 事前锁定（md5=a56d44c255d197698e5727426ee4cfd2，锁定 2026-11-17 11:17:36）/ 首屏声明 / 只读自证（2 处 connect 全 mode=ro，写 SQL 零命中）。
- **V2 机制驱动 + 配额**（True）：4/4 候选齐备假说/方向/失效/来源/构造式/与024共线预判；无旧价量算子；配额 16+4=20≤20；不撞 024。
- **V3 合规**（True）：universe_snapshot 历史成分、as_of≤2026-11-06、官方 preprocess+min_n=30、8 条口径偏差登记、共线性诊断已落。
- **V4 零越权**（True）：注册表 md5 aa0f524b…零变更（185 行 / draft47 / deprecated138）、custom=0、生产库 33 表指纹零变化（changed=[]）。
- **V5 表述 + 共线性**（True）：shortlist 标注 `not_admission=true`，正面越界词零命中，每候选 max\|corr\| 已落、残差 vs 母体相关已登记。

**mtime 顺序**：事前锁定 < 预筛结果 < 交付件（脚本机械核验见取证 json）。

---

## 六、交回

按 R11，本单为开发交付，**独立复核由真独立测试/质量会话执行**，本会话未代写任何复核报告。请守门人粗评 → 转真独立测试会话复核（V1~V5）。

**待守门人裁定点**：①本批唯一达线的 `mech_lhb_density_resid` 是 024 龙虎榜频次的残差（衍生、非独立新证据），是否纳入后续正式检验候选范围、如何与 024 候选合并计折算分母；②两个"真正新机制"供给类候选（激励解禁/转股稀释）信号弱、是否就此止步探索口径不再推进；③配额 20 已满，后续自研线扩池须先退役或合并现有候选。
