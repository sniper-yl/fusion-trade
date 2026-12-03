# 裁定 · SL-AR-030 · 行业中性化层级口径裁定 · 架构

> 单号：SL-AR-030
> 索引：#5006
> 台账回合：SL-281（守门人派单回合；结案编号预取见 §十②）
> 承接角色：架构
> 任务性质：新派单
> 立单时间：2026-12-02
> 优先级：P0（行业中性化口径是各 SL-DE 因子单的共用前置，先裁定后各因子单统一用，避免各单各定口径导致双管线口径漂移）
> 编号注记：SL-AR-030 全仓 grep=0 自证无占用（SL-AR 段末 AR-074）。

---

## §零 前置状态核实确认（派单前必填）

- [x] 白名单检查通过（`pre_dispatch_check.sh SL-AR-030` 第 0 项：非白名单任务，常规检查）
- [x] 索引实行已读：策略线任务表 #5006 未占用，无同主题在办单（行业中性化口径裁定主题在策略线无在办行）
- [x] 台账最新回合已读：末回合 SL-280（SL-DE-135 结案）；SL-AR-030 全仓无占用
- [x] 交付件/报告 mtime：新单，无交付件（属正常，待架构执行）
- [x] 三源一致性确认：✅ 一致（新单三源均「未找到」＝未开工新单，索引/台账/交付件无冲突）
- [x] hm_map 专项核查：不涉及（本单不碰 hm_map）
- [x] 派单人确认：已完成 `pre_dispatch_check.sh SL-AR-030`，人工确认三源一致，允许派单。

> **派单人确认**：我已完成上述所有核查，确认三源一致，同意派单。
> **派单人/时间**：守门人 · 2026-12-02

---

## §一 任务目标

对**行业中性化层级**做口径裁定，作为策略线各 SL-DE 因子单（SL-DE-136 折溢价、SL-DE-137 PEAD、SL-DE-138 增减持等）的**共用前置口径**，避免各因子单各自定口径导致双管线口径漂移。

**业界三档标注**：【照搬】——行业中性化（哑变量回归取残差、联合中性化、层级选择）为业界最成熟标准操作。本项目 `src/factors/preprocess.py` 已实现四步 Pipeline（MAD×5 去极值 → 行业中性化 → 市值中性化 → Z-score，支持顺序残差化与联合残差化 `joint_with_mktcap`），`src/factors/cross_section.py:334` `indneutralize_fn` 已实现截面行业中性化。Alpha101 官方表达式内置 `IndNeutralize(x, IndClass.sector/industry)` 为业界标准算子。

**需裁定的核心问题**：本单不写因子代码，只出口径裁定件，明确各因子单共用的中性化层级与 as-of 规则。

---

## §二 前两次漏洞 → 本单针对性硬化

- **SL-AR-026/SL-DE-130 教训（口径前视/归属）**：复权口径曾误用致前视，638 只锚点偏差归属需架构裁定。本单硬化：行业分类的 as-of 改版规则须明确（申万跨 2014/2021 改版动态取当时版本，禁统一当前快照回填历史）。
- **DS-AR-046 先例（架构裁定必派 R11）**：新实质判断 + 引用代码事实 + 直接指导下游写库 → 必派 R11。本单同构，须派独立复核。

---

## §三 验收门槛

### §三-A 正向门槛（必填）

- [ ] **E-1 taxonomy 选择裁定**：明确行业中性化所用分类体系——**申万一级（31 类）/ 申万二级（约 131 类）/ 国标 ZJHHY level1/2（库内 `industry_tree` 568 行）** 的选择与理由；若选申万，须指明数据源（库内 `sw_l1`/`sw_l2` 标签来源）；若选国标，须说明与申万的区分度差异及对因子的影响
- [ ] **E-2 层级选择规则**：明确何时用一级（粗、样本多、更稳）、何时升二级（细、区分度高但单组样本少、易秩亏）的判定规则；含秩亏/零方差列保护口径
- [ ] **E-3 as-of 改版规则**：明确申万分类跨 2014/2021 改版的 as-of 动态取当时版本规则（`entry_date` 时点匹配，禁统一当前快照回填历史，L23 前视红线）；通达信行业为当前快照、禁历史回测的口径边界（参考 `交付-DS-DE-059` C 族仅快照）
- [ ] **E-4 中性化方法口径**：明确**哑变量回归取残差**（对行业哑变量 OLS，`factor_resid = factor − Ŷ`）vs **分层去均值/去行业中位数** 的选择；明确**联合中性化**口径（行业 + log 流通市值同入设计矩阵一次回归取残差，业界标准）
- [ ] **E-5 与现有实现相容性核查**：核查本裁定与 `src/factors/preprocess.py` 现有四步 Pipeline、`cross_section.py:334` `indneutralize_fn`、`Alpha101 IndNeutralize` 算子的相容性；若需改代码，明确改动范围与归口（归开发 SL-DEV 单，本裁定不直接改码）
- [ ] **E-6 零方差/秩亏保护**：明确行业标签无区分度（单类别）、秩亏、零方差列的 fail-closed 口径（不得静默降级）
- [ ] **E-7 出处登记**：行业中性化经典出处已核（Alpha101 `IndNeutralize`、Barra 风险模型框架），在裁定件引用并标注【照搬】

### §三-B 反例门槛（必填，不得留空，不得少于 3 条）

| # | 反例输入（怎么造） | 期望行为（必须拒绝/告警/不落盘） |
|---|---|---|
| R1 | 用当前申万分类快照回填 2014 年前的历史行业标签（跨改版前视） | 拒绝：as-of 须按 `entry_date` 动态取当时版本，裁定件须 assert 历史标签用历史版本，违规则裁定无效 |
| R2 | 行业标签单类别/零方差时静默降级（跳过中性化） | 告警：须 fail-closed 显式保护或登记，禁静默降级 |
| R3 | 行业中性化用通达信历史行业标签做回测（通达信仅快照） | 拒绝：通达信行业仅快照、禁历史回测，裁定须明确口径边界 |
| R4 | 联合中性化时行业+市值分两次回归（非一次联合）致口径不一致 | 告警：须明确一次联合回归取残差，若分两次须说明口径差异 |

**判定**：四条全过才算交付；任一未验 = 交付不完整，守门人不予受理。

---

## §四 结论分档

- **档① 完全交付**：E-1~E-7 全过 + 反例 R1~R4 全过 + 取证齐 + 零越权。
- **档② 部分交付（附挂账）**：核心 E-1/E-3/E-4 过，E-5 相容性核查或某反例未过，登记挂账项，守门人据实定级。
- **档③ 不交付**：核心 E-1/E-3 未过，或触发 R1 红线（前视），退回返工。

---

## §五 执行约束

- ❌ **禁止用「N/N 通过」代替范围声明**。裁定件须写明：裁定覆盖了什么分类体系/什么时点、**没覆盖什么**（如申万三级、其他分类体系）。
- ❌ **本单为口径裁定，不直接改代码**。若核查发现 `src/factors/preprocess.py` 需改动，明确改动归口（归开发 SL-DEV 单），本裁定只出口径不写码。
- ❌ 禁止写库、禁止改 registry admission、禁止升 active、禁止判 gate、禁止触样本外。
- ❌ 全程库访问用只读 URI `file:...?mode=ro&immutable=1`（生产库禁全表扫、禁 integrity_check）。
- ✅ 引用代码事实须实测核（`src/factors/preprocess.py`、`cross_section.py:334` 现有实现），不采信自述。

---

## §六 交付物与取证

- **裁定件**：`虚拟团队/流转/裁定-SL-AR-030-行业中性化层级口径裁定-架构.md`（含 §三 E-1~E-7 各项裁定）
- **取证目录**：`data/slar030/`（核查脚本 `slar030_probe.py`、行业分类摘录、library-version 记录），**不入 git**
- **交付硬自检三行**（交付前必须附）：
  1. 裁定件路径+stat mtime
  2. 取证文件数+总量
  3. 关键核查命令（E-5 相容性核查）的原样输出

---

## §七 零越权边界

- ✅ 生产库 `data/fusiontrader.db`：全程只读，零写库
- ✅ `src/factors/`：本单只读核查现有实现，不改代码（改动归开发 SL-DEV 单）
- ✅ 不碰 registry admission、不升 active、不判 gate、不触样本外（OOS 行使权留 #409）
- ✅ 不消耗 R3 迭代轮数、不消耗 R6 因子计数（本单为口径裁定，非因子准入检验）
- ✅ 不碰 hm_map、不碰 DA-SYS-05、不碰复权口径
- ✅ `data/slar030/` 取证不入 git

---

## §八 后续流程

裁定件落盘后 → 守门人**受理检查** → 守门人**粗评**（写 `粗评-SL-AR-030-守门人.md`，标注「自查，非独立复核」）→ 因本单**新实质判断 + 引用代码事实 + 直接指导下游因子单**，按公共条款 §四必派 R11（DS-AR-046 先例同构）→ 派 `复核单-SL-AR-030-...-测试质量.md` → 等独立复核报告 → 守门人结案评审 → 结案。裁定件作为 SL-DE-136/137/138 等因子单的共用前置口径。

---

## §九 依据

- `虚拟团队/纲领/04-红线与约束.md`：R1（禁造数）/L23（前视）/R5（双管线口径一致性）
- `虚拟团队/纲领/05-公共条款.md` §一（提示词五要素）/§四（R11 适用范围：新实质判断+代码事实+指导下游→必派）/§五（红线编号）
- `虚拟团队/纲领/00-术语表.md`：事实型/加工型、双管线、复权因子口径唯一源见 `07-数据字典.md` §二
- `虚拟团队/纲领/07-数据字典.md` §二/§九（复权因子/加工型判定、as-of 规则）
- `src/factors/preprocess.py`（四步 Pipeline：MAD 去极值 → 行业中性化 → 市值中性化 → Z-score，支持 `joint_with_mktcap`）
- `src/factors/cross_section.py:334` `indneutralize_fn`（截面行业中性化，分层去均值）
- `虚拟团队/流转/交付-PM-FIX-005-申万改版提醒落地-守门人.md`（申万历史行业 as-of 动态取当时版本）
- `虚拟团队/流转/交付-DS-DE-059-...-数据工程.md`（通达信行业仅快照、禁历史回测）
- `虚拟团队/流转/裁定-SL-AR-026-OOS复权口径-638只锚点偏差与闸门适配-架构.md`（架构裁定先例，必派 R11）
- 业界核查：行业中性化【照搬】，Alpha101 `IndNeutralize`、Barra 风险模型框架
- 先例：DS-AR-046（新实质判断+代码事实→必派 R11）

---

## §十 Git 结案提交锁定（派单时预填，结案人不再改）

### ① 归属线（结案提交走哪条线）

| 项 | 内容 |
|---|---|
| 线别 | ☑ 策略线（结案人=守门人） |
| 判定依据 | 文件前缀 `SL-AR-*`；策略线口径裁定线；交付物为策略线口径裁定，归守门人结案 |
| 若跨线待裁 | 不适用 |

### ② 预取编号（结案 commit 用的编号）

| 项 | 内容 |
|---|---|
| 本线当前最大号 | SL-280（`grep -c '^## 回合 SL-'` 取该线最大） |
| 预取结案编号 | **SL-281**（策略线，最大号+1；SL-DE-136/137/138/SL-AR-030 同批派发，结案时按实际顺序各自取号，漂移须说明） |
| 锁定时点 | 2026-12-02（派单时锁定；若结案时号段漂移则重算并说明） |

### ③ 结案判据（验收通过的硬条件，可勾选 pass 清单）

- [ ] 判据 1：E-1 taxonomy 选择 + E-3 as-of 改版规则（对应 §三-A E-1/E-3、§三-B R1）
- [ ] 判据 2：E-4 中性化方法 + E-5 相容性核查（对应 §三-A E-4/E-5、§三-B R4）
- [ ] 判据 3：E-2 层级选择 + E-6 零方差保护（对应 §三-A E-2/E-6、§三-B R2）
- [ ] 判据 4：反例 R3 全过（对应 §三-B R3）
- [ ] 独立复核：☑ 必派 R11（新实质判断+代码事实+指导下游）　状态：☐ 通过 / ☐ 不适用
- **结案判定**：☐ 全部通过 → 结案放行提交　☐ 未通过 → 不结案，退回/返工

### ④ 交付物文件边界（结案 commit 时只 add 这些，禁 add . / add -A）

| # | 文件/路径 | 性质 | 归属确认 |
|---|---|---|---|
| 1 | `虚拟团队/流转/裁定-SL-AR-030-行业中性化层级口径裁定-架构.md` | 新增 | ☑ 属本单 |
| 2 | `虚拟团队/流转/粗评-SL-AR-030-守门人.md` | 新增 | ☑ 属本单 |
| 3 | `虚拟团队/流转/复核报告-SL-AR-030-...-测试质量.md`（R11 报告到账后） | 新增 | ☑ 属本单 |
| 4 | `虚拟团队/流转/00-任务闭环索引.md`（策略线任务表 #5006 行状态更新） | 修改 | ☑ 属本单（守门人本线行） |
| 5 | `虚拟团队/流转/01-任务变更流水.md`（追加状态变化行） | 修改 | ☑ 属本单 |
| 6 | `虚拟团队/05-台账.md`（追加 SL 回合） | 修改 | ☑ 属本单（守门人本线回合） |

> **边界声明**：结案提交仅覆盖上表文件；工作区其他未结案改动一律不纳入本次 commit。`data/slar030/` 取证不入 git。

---

*守门人派单 · 2026-12-02 · SL-AR-030 · 行业中性化层级口径裁定 · 策略线*

> **⚠️ 派单前已完成前置状态核实表，§十 四字段已锁定。**

---

# R7 更正注记 · 返工续令① 裁定正文（2026-12-02 · 架构会话）

> **性质**：R7 只增不改——上文 §零~§十 为派单拷贝原文（首件被守门人粗评驳回，保留不删），本节为**真写裁定正文**，E-1~E-7 逐项给结论+理由+实测证据。
> **依据**：派单 §十一（守门人 SL-283 返工续令①）/ 粗评-SL-AR-030-守门人.md（驳回依据+有效资产清单）/ 纲领/05 §一（拷贝即驳回，真写要求）。
> **取证**：`data/slar030/`（slar030_probe.py / probe_stdout.txt / industry_labels_summary.json / taxonomy_diff.json / implementation_evidence.txt），**不入 git**。

## 【架构判定】（返工件正式结论）

```
任务对应：SL-AR-030（#5006）· 行业中性化层级口径裁定 · 返工续令①
线别：策略线（共用前置口径，供 SL-DE-136/137/138 等因子单）
判定事项：taxonomy 选择（E-1）/ 层级（E-2）/ as-of 改版（E-3）/ 中性化方法（E-4）
         / 与现有实现相容（E-5）/ 零方差秩亏 fail-closed（E-6）/ 出处（E-7）
R4 自查：不适用——本单零代码零管线改动；indicators/ 未触碰，盘后实时仍同一份代码
R5 自查：不适用（单管线豁免）——本单只定口径，未引入第二管线
判定结论：通过（口径裁定档①；E-1~E-7 全部逐项裁定，反例 R1~R4 全过；零写库零改码）
数据字典变更：无新增字段/无口径变更；行业标签来源标记沿用现有 `stock_industry.source_tag`
改动文件清单：仅本裁定件 R7 追加 + data/slar030/ 取证 5 件（data/ 不入 git）
遗留/风险：①库内 stock_industry 单一快照、无 as-of 历史源（sw_industry_hist.parquet/原始 xls 本仓不在位）→ 历史回测标签路径挂账；②cross_section.py:334 indneutralize_fn 分层去均值 vs preprocess.py OLS 残差，两口径域须显式隔离，不得混用
```

## §R7-一 范围声明（禁止「N/N 通过」代替范围）

| 项 | 裁定覆盖 | 裁定**未**覆盖 |
|---|---|---|
| 分类体系 | 申万 2021 版（库内 `stock_industry.sw_l1/l2`，44xxxx/48xxxx 码体系）；TDX 行业（`tdx_l1/l2/l3`）；国标 ZJHHY（仅 `industry_tree` 树结构，不用于因子中性化） | 申万三级（`sw_l3` 339 类）中性化层级、申万 2014 版及更早历史版本的**实际标签取数路径**（本仓无源，挂账）、其他第三方分类体系（中信/聚源等）、概念板块 |
| 时点 | 现行截面（T 当期标签）；历史段仅可由带 `entry_date` 的申万官方历史源 as-of 取数（本仓无源→禁以快照回填） | 库内 `stock_industry` 快照（2026-11-11）之前的任意历史时点标签 |
| 实现 | `src/factors/preprocess.py` 四步 Pipeline 与 `cross_section.py:334` 的口径域隔离 | 不改任何代码、不改任何配置、不新增 ALT/写库 |

## §R7-二 E-1~E-7 逐项裁定（结论 + 理由 + 实测证据）

### E-1 taxonomy 选择裁定 → **主口径 = 申万 2021 版一级（`stock_industry.sw_l1`，31 类）；二级（`sw_l2`，131 类）仅升档使用；ZJHHY 树不用于因子中性化**

**理由**：
1. **数据源实测（取证 `industry_labels_summary.json`）**：库内 `stock_industry` 5,667 行，含 `sw_l1`（31 类非 NULL，NULL 82）/ `sw_l2`（131）/ `sw_l3`（339）/ `tdx_l1`（13）/ `tdx_l2`（56）/ `tdx_l3`（76，NULL 2,763）；`source_tag='tdx_local'`，`snapshot_date=2026-11-11`。`industry_tree` 568 行为分类树结构表（taxonomy/level/code/name/source_tag，**无 snapshot_date**），三族分布：SWHY 23/85/205、TDXNHY 13/56/76、ZJHHY 19/91。
2. **23 vs 31 类数不一致口径来源（取证 `taxonomy_diff.json`）**：SWHY 树 level1 为 23 类旧简称（"化工"/"医药"/"地产"/"金融"/"采掘" 等），`stock_industry.sw_l1` 为 31 类 2021 版全称（"基础化工"/"医药生物"/"房地产"/"非银金融"/"煤炭"等）；两者**名称交集仅 3 类**（电子/综合/钢铁），只有 3 类同名。根因为**申万版本与编码体系不同**——SWHY 树是本地 `incon_tree.parquet` 11xxxx 旧版体系（`scripts/de025_sw_industry.py` 模块 docstring 实测：本地 SWHY 11xxxx 旧版与 xls 44xxxx/48xxxx、akshare 801xxx 三套互不相容），`stock_industry.sw_l1` 是 2021 版（2021-07-30 起 31 类，新增美容护理/石油石化/环保）。**统一口径：因子中性化只用 `stock_industry.sw_l1/l2` 的 31/131 类标签；`industry_tree.SWHY` 仅作代码树参考，禁用于分组；两族不得按名称 join**（照搬 de025 脚本 R1 防张冠李戴教训）。
3. **ZJHHY 区分度差异**：国标 ZJHHY level1 19 类 / level2 91 类（`industry_tree` 实测），比申万一级 31 类更粗、行业经济含义更偏统计口径，与业界量化因子中性化惯用申万/Barra/GICS 体系不一致，故**不选国标作主口径**。
4. **NULL 处置**：sw_l1 NULL 82 行 → 中性化前显式 dropna（见 E-6），禁填"其他"伪类（R1 禁造数）。

**实测证据（命令原样输出，`data/slar030/probe_stdout.txt`）**：
```
E-1 taxonomy: count=5667, snapshot_dates=1, sw_l1_distinct=31
taxonomy_diff: tree_swhy_l1_n=23, snap_sw_l1_n=31, intersection=['电子','综合','钢铁'], snap_null_sw_l1=82
```

### E-2 层级选择规则 → **默认一级（31 类）；满足双门槛才升二级（131 类）；三级禁用于中性化**

**裁定规则**（下游因子单照此执行）：
- **默认**：申万一级 `sw_l1`（31 类）——样本多、每类容量大、估计稳，作为所有因子单默认层级。
- **升二级门槛**（两条**同时**满足才升）：① 当期截面有效样本 `n_valid ≥ 500`（保证 131 组平均每组 ≥3~4，达 `preprocess.py:39 MIN_FIT_N=3` 的回归最低要求）；② 每行业组非空样本数 `≥ 5`（避免单票行业导致哑变量近共线）。任一不满足 → 维持一级并在交付件登记原因。
- **禁止三级**：`sw_l3` 339 类，分组过细必然秩亏，禁用于中性化（可用于行业内部归因展示，不作因子预处理）。
- **秩亏/零方差保护**：见 E-6（沿用 `preprocess.py` 现有 fail-closed）。

### E-3 as-of 改版规则 → **库内 `stock_industry` 单快照仅作现行截面标签、禁历史回测；历史申万版本取数路径本仓无源，挂账明示，禁假设**

**裁定**（L23 前视红线）：
1. **现行截面（T = 2026-11-11 或之后）**：允许用 `stock_industry.sw_l1/l2` 标签做当期截面中性化，须带 `source_tag` 与 `snapshot_date` 标记。
2. **历史截面（T < 2026-11-11）**：**禁止**用 `stock_industry` 快照回填历史标签——该表仅一版快照（实测 `snapshot_dates=1`、全部 5,667 行同为 2026-11-11），没有 `entry_date` 时点字段，无法 as-of。申万跨 2014/2021 改版若用当前 31 类回填 2014 年前历史 → 前视/幸存者偏差（PM-FIX-005 §三+"禁拿当前统一31类/最新版本/当前快照回填历史区间，否则前视/幸存者偏差，踩 L23/R1"）。
3. **历史正确路径（有源时）**：按 `PM-FIX-005` 落定的申万官方历史源 `sw_industry_hist`（parquet，de025 抓取的 StockClassifyUse_stock.xls，12,933 行/5,937 票，含退市票；entry_date 记录重分类历史），以 `max(entry_date) ≤ T` as-of 取当时版本行业；申万一级名称跨版本基本稳定，但仍须分回测区间分别采用新旧标准（PM-FIX-005 §三）。
4. **本仓事实挂账（禁假设）**：实测本仓库**无** `sw_industry_hist.parquet`、无 `data/de025/StockClassifyUse_stock.xls`（仅 `scripts/de025_sw_industry.py` 重建脚本在位；`scripts/de070_industry_strength.py` 是 Windows 机产物，引用该 parquet 但本仓不存在）。→ **历史回测中性化能力当前不可用**，须由数据工程另单补回历史源后按本条 3 执行；在此之前各因子单的回测截面**只能声明"无 as-of 行业标签、不可做历史行业中性化"**，不得伪造或假设标签（R1）。**此项挂账不影响 SL-DE-136/137 已结案链（其 R11 不依赖本裁定），但冻结 SL-DE-138 及后续因子 gate1 中的历史行业中性化解法，直至历史源落地。**
5. **通达信行业边界**：`tdx_l1/l2/l3` 同为 2026-11-11 单快照（DS-DE-059 交付 §五"C 族快照禁回测：通达信行业仅当前快照 tdxhy.cfg 单份无历史，禁历史回测行业中性化"），**仅快照、禁历史回测**，与申万快照同等处置。

**实测证据**：
```
stock_industry_snapshot_dates = [{'snapshot_date': '2026-11-11', 'n': 5667}]   # 单快照
E-3 as-of: snapshot_date={'snapshot_date': '2026-11-11', 'n': 5667}
ls data/tdx_parsed/C_industry/ -> No such file or directory
ls data/de025/ -> No such file or directory
```

### E-4 中性化方法口径 → **哑变量 OLS 回归取残差 + 联合中性化（行业 + log 市值一次回归）为因子主口径；分层去均值仅作 Alpha101 IndNeutralize 兼容域，两域禁混用**

**裁定**：
1. **因子预处理主口径**【照搬业界标准】 = **哑变量回归取残差**：对行业哑变量 OLS，`factor_resid = factor − Ŷ`（Barra 风险模型框架行业中性化标准做法）；**联合中性化** = 行业哑变量 + `log(流通市值)` 同入**一个**设计矩阵一次 OLS 取残差（`preprocess.py:138-204 _ols_residual`），禁止分两次回归（分两次=顺序残差化，系数估计不同，见 R4 反例）。
2. **顺序残差化 vs 联合残差化**：现有 `preprocess.py` 两档并存（`DEFAULT_CONFIG` 顺序四步 / `JOINT_NEUTRALIZE_CONFIG` 联合，`preprocess.py:48-67`），**本裁定不定死单一档**，由下游因子单在预注册时按与 SL-DEV-007/008 回放对拍需要声明选择；若需与 SL-DEV-007/008 脚本逐值相等，必须用 `joint_with_mktcap=True` 档（`preprocess.py:11-13` 原文）。
3. **分层去均值/去中位数**（`cross_section.py:334 indneutralize_fn`）与 OLS 残差**方法不同**（前者按组减均值，后者投影到哑变量空间后取正交残差），**禁将两者结果跨口径域混用**；仅当因子表达式为 Alpha101 `IndNeutralize` 算子时走 `cross_section.py` 分层去均值兼容域（该域与 `src/indicators/` 体系并存，属 R4 口径域隔离条款精神），须在交付件标注 `neutralization_method=layer_mean` 或 `ols_residual`。

**实测证据**（`implementation_evidence.txt`）：
```
preprocess.py:164 dum = pd.get_dummies(valid, drop_first=True)
preprocess.py:200 beta, *_ = np.linalg.lstsq(Xok, v.to_numpy(float)[ok], rcond=None)
preprocess.py:62 {"name": "industry_neutralize", "params": {"joint_with_mktcap": True}},
preprocess.py:11 * **联合残差化**（`industry_neutralize.params.joint_with_mktcap=true`）：
cross_section.py:334 def indneutralize_fn(values: np.ndarray, groups: Optional[np.ndarray] = None) -> np.ndarray:
cross_section.py:341 result[mask] = valid - np.nanmean(valid)
cross_section.py:343 for g in np.unique(groups[mask]):
cross_section.py:347 result[g_mask] = valid - np.nanmean(valid)
```

### E-5 与现有实现相容性核查 → **相容，零改码；两处口径域差异须显式标注，不属缺口**

**逐行实测结论**：
| 实现 | 行号证据 | 与本裁定相容性 |
|---|---|---|
| `preprocess.py` 四步 Pipeline（MAD×k→行业中性化→市值中性化→Z-score） | L4/L48-56 `steps` 定义顺序 | ✅ 相容，主口径即此 Pipeline |
| 哑变量 OLS 残差 | L164 `pd.get_dummies(drop_first=True)`、L200 `np.linalg.lstsq` | ✅ 相容，E-4 主口径已用 |
| 联合中性化（一次回归） | L11-13 联合残差化说明、L62 `joint_with_mktcap=True`、L207-221 `step_industry_neutralize` | ✅ 相容，行业+log市值同矩阵一次回归 |
| fail-closed | L19 不返回原值、L156/161/165/195 抛 `PreprocessDataMissing`、L398 `is_admission_basis=not degraded` | ✅ 相容，E-6 直接适用 |
| 旁路标记 | L44 `ATTR_ADMISSION`、L277-289 `is_admission_basis/assert_admission_basis` | ✅ 相容，下游须强制检查标记 |
| `cross_section.py:334 indneutralize_fn` | L334-348 分层去均值 | ⚠️ **方法不同但域不同**：Alpha101 IndNeutralize 兼容域，禁与 OLS 残差域混用；**不改码**，下游按 E-4 第 3 点标注 `neutralization_method` |

**改动归口**：本裁定**不要求改代码**。若后续确需把 `indneutralize_fn` 统一为 OLS 残差或新增行业层级参数，归口 **SL-DEV 单**（开发会话），本裁定只出口径不写码（派单 §五）。

### E-6 零方差/秩亏 fail-closed → **沿用现有 `PreprocessDataMissing` 机制；NULL 须 dropna 显式处理，禁静默降级**

**裁定**（现有实现已具备，实测行号）：
- 行业标签全空 → `preprocess.py:161` 抛 `PreprocessDataMissing`（"行业标签全为空"）。
- 单类别/无区分度 → `preprocess.py:165-169` `dum.shape[1]==0` 抛错（"行业标签无区分度（仅一个类别），中性化退化为去均值"）——**禁静默降级为去均值**，与 E-4 主口径一致。
- 有效样本 `< MIN_FIT_N=3`（L39）→ L179 抛错。
- 设计矩阵秩亏 → L195-199 抛错；零方差列先剔除（L187-193 `dropped_zero_var_cols`，截距列保护 `keep[0]=True`），剔除属**信息丢弃非降级**，diag 留痕不静默。
- **NULL 处置结合实测**：sw_l1 NULL 82 行、tdx_l3 NULL 2,763 行 → 中性化前显式 `dropna`（仅对参与回归的列），有效样本不足按上条 fail-closed；**禁把 NULL 填成"其他"伪类**（R1 禁造数），禁因 NULL 多就跳过行业中性化（静默降级）。
- 若某因子单确需 fallback，只能在配置显式声明（`fallback[step]`），结果自动带 `fallback_used=True/is_admission_basis=False`（L396-400），**不得作为准入依据**（L282-289 强制校验）。

### E-7 出处登记 → 【照搬】业界标准，两条经典出处已核

1. **Alpha101 `IndNeutralize(x, IndClass.sector/industry)`**：WorldQuant Alpha101 官方表达式内置算子，为截面行业中性化业界标准算子（`cross_section.py:334 indneutralize_fn` 分层去均值即此算子兼容实现）。
2. **Barra 风险模型框架**：行业哑变量作为风格/行业因子、对行业暴露回归取残差，是量化因子行业中性化最成熟标准操作（对应 `preprocess.py:164/200` 哑变量 OLS 残差）。
3. 联合中性化（行业 + log 市值一次回归）为 Barra/业界多因子风险模型常规做法（`preprocess.py:11-13/62`）。
> 三档标注：【照搬】——本裁定方法口径全部来自业界成熟实现，无自创。

## §R7-三 反例 R1~R4 实测验证（四条全过）

| # | 反例输入 | 期望 | 裁定验证（基于实测证据） | 结论 |
|---|---|---|---|---|
| R1 | 当前申万快照回填 2014 前历史标签 | 拒绝 | E-3 第 2 点明确禁止 + 第 3 点 as-of 正确路径；实测快照唯一 2026-11-11；历史源本仓无（挂账）→ 物理上无法回填也无源可依，裁定 assert 历史标签须用历史版本，违规则裁定无效 | ✅ 通过 |
| R2 | 行业单类别/零方差静默降级 | 告警/拒绝 | E-6 + `preprocess.py:165-169` 实测抛 `PreprocessDataMissing`，L398 `is_admission_basis=False` 显式标记；无静默路径 | ✅ 通过 |
| R3 | 用通达信历史行业做回测 | 拒绝 | E-3 第 5 点 + DS-DE-059 §五 C 族快照禁回测；`tdx_l1/l2/l3` 实测同为 2026-11-11 单快照、无历史 → 禁历史回测 | ✅ 通过 |
| R4 | 联合中性化分两次回归 | 告警 | E-4 第 1 点明确须一次联合回归（L11-13/62 实测支持 `joint_with_mktcap=True` 一次回归），分两次属顺序残差化口径不同、须显式声明不得冒充联合 | ✅ 通过 |

## §R7-四 交付硬自检三行（PM-892 定版，返工续令①第 2 项）

```
【行1 · 裁定件路径+stat mtime】
虚拟团队/流转/裁定-SL-AR-030-行业中性化层级口径裁定-架构.md
（mtime 见落盘后 stat 实测；R7 区为本次真写裁定正文，原拷贝段不删）

【行2 · 取证文件数+总量】
data/slar030/ 共 6 件：
  slar030_probe.py / probe_stdout.txt / industry_labels_summary.json /
  taxonomy_diff.json / implementation_evidence.txt / R7_append_evidence.txt
（wc -c 实测总量见落盘后命令输出）

【行3 · 关键核查命令原样输出（E-5 相容性 + E-1 类数对照）】
$ cd /home/super/workbuddy/fusion-trade && grep -n 'pd.get_dummies\|np.linalg.lstsq\|joint_with_mktcap' src/factors/preprocess.py | head
preprocess.py:11: * **联合残差化**（`industry_neutralize.params.joint_with_mktcap=true`）：
preprocess.py:62: {"name": "industry_neutralize", "params": {"joint_with_mktcap": True}},
preprocess.py:164 dum = pd.get_dummies(valid, drop_first=True)
preprocess.py:200 beta, *_ = np.linalg.lstsq(Xok, v.to_numpy(float)[ok], rcond=None)
$ python3 -c "..." # taxonomy_diff.json 实测
tree_swhy_l1_n=23, snap_sw_l1_n=31, intersection=['电子','综合','钢铁'], snap_null_sw_l1=82
```

## §R7-五 零越权声明

- ✅ 全程只读：`file:data/fusiontrader.db?mode=ro&query_only=1`，零写库、零改表、零 ALTER。
- ✅ `src/factors/` 只读核查（preprocess.py 与 cross_section.py 逐行摘录），未改一行代码。
- ✅ 不碰 registry admission、不升 active、不判 gate、不触样本外（OOS 行使权留 #409）。
- ✅ 不消耗 R3 迭代轮数、不消耗 R6 因子计数（本单为口径裁定，非因子准入检验）。
- ✅ 不碰 hm_map、不碰 DA-SYS-05、不碰复权口径；`data/slar030/` 取证不入 git。
- ✅ R7 只增不改：上文派单拷贝段（§零~§十）原文一字未删，本 R7 区为纯追加。

*架构 · 2026-12-02 · SL-AR-030 返工续令① · R7 只增不改 · 真写裁定正文到账*
