# 派单：SL-DEV-060 · PEAD 预告子组（stage=1）与两融 2020+ 中性化候选因子构造与 IS 六门诊断 · 开发

> **单号**：SL-DEV-060　**索引**：#5048　**台账回合**：AR-133（守门人派发）；交付回合 **DEV-107**（取号双查：台账最大 `^## 回合 · DEV-106`、流转目录无 DEV-107 文件名）
> **派发角色**：守门人（策略线）　**承接角色**：开发（策略线）
> **任务性质**：新派单——6 个预注册候选因子的**行业+市值中性化**定义 + IS 六门诊断（**零写库、零 OOS、R3 路径 (b)**）
> **立单时间**：2026-12-23　**优先级**：P0（事件族 10 次 + B 族窗口化 6 次试验全部消耗、IS 零可用因子；本单是换「定义轴」下一批）
> **提示词**：见会话正文（场景 B · 派单已落盘）
> **R11**：适用（结论作为送验/淘汰依据），预取 **SL-QA-140（#5049）**——**本单须落独立 `派单-SL-QA-140-*` 文件**（沿用 QA-139 流程改进）
> **基线提交**：`ecd34c0`（patch 以此派生）

---

## §一 立单依据（守门人 2026-12-23 只读实测，不凭印象）

1. **原计划的 C 族资金流不可立**：`stock_l4_fund_flow_eastmoney` 全表仅 155 个交易日（2026-05-11 起），与 204 期名册对齐后**仅 8 期**（2026-05-29~2026-11-20，1,386~1,390 票/期）——违反 AR-038「评估期 ≥60」硬门槛，且存在覆盖断层，**本单不采用**。
2. **PEAD stage=1 子组可立**：`stock_pead_factor` stage=1 共 105,253 行（`change_pct` 非空 94,781）；30 日 as-of 窗口（`announce_date ∈ [rb-29d, rb]`，沿用 SL-DEV-057 PEAD 窗口先例）实测 204 期 per-period n = 中位 125、min 0、max 2,341，**n≥30 的期 144 个**（≥60 门槛过）。历史结论「stage=2 与迟披露子组方向为负」→ 子组内信息可能被整体口径稀释，本单检验 stage=1 单列。
3. **两融 2020+ 可立**：`store_sys_margin.db::sys_margin_stock_daily_hist` 2020-01-01~2026-08-31 与名册对齐 **80 期全期 ≥30 票**（中位 3,160、min 1,678）；代码格式 `sh.600000` 与主库一致。2026-09 后薄覆盖期不入评估。
4. **中性化字段齐**：`stock_industry.sw_l1` 31 个一级行业、非空 5,585/5,667 码；`daily_market_cap.circulating_mv` 2010-01-04~2026-12-22 全覆盖。
5. **换轴理由**：17 次试验（事件族 10 + B 族窗口化 6 + M-5 变体 1）全部淘汰，多为 G2（ICIR）/G6（decay）不过；小盘股池的规模与行业暴露可能稀释原始信号 → 本批统一以**行业+市值中性化**作为定义（非事后处理），检验「残差暴露是否还有 alpha」。

## §二 预注册因子定义（6 个，试验计数 17–22，禁改）

**统一中性化流程（每个因子、每个截面依次执行，禁调次序）**：
1. 截面 = `universe_snapshot_pit`（`rule_version='research_universe_v1_pit'`）该期**全部行**，原始因子非空；
2. **winsorize 1% / 99%**（截面内分位裁剪）；
3. **行业组内剔除**：`sw_l1` 分组（NULL→`UNKNOWN`），**组内样本 <3 的组整组剔除**；
4. **回归取残差**：`f ~ 行业哑变量 + log(circulating_mv)`（该期 `daily_market_cap.circulating_mv`，缺失则剔除该票），OLS 残差；
5. **残差 z-score**（截面标准化）；
6. 处理后截面 **n<30 → 该期无效**（与 `validation` MIN_N=30 一致）。

| # | 因子名 | 族 | 定义（原始值 → 中性化） | 预注册方向 |
|---|---|---|---|---|
| N-1 | `pead_s1_yoy_neu` | PEAD stage=1 | 窗口内**最新** stage=1 预告的 `change_pct`（若最新行 change_pct 空，取窗口内最新非空行）→ 中性化 | 正 |
| N-2 | `pead_s1_type_neu` | PEAD stage=1 | 窗口内最新 stage=1 预告 `forecast_type` **类型分**：预增/扭亏=+2；略增/续盈/减亏=+1；不确定/其它/空=0；略减/增亏=−1；预减/首亏/续亏=−2 → 中性化 | 正 |
| N-3 | `pead_s1_recency_neu` | PEAD stage=1 | `−(rb − 最新预告 announce_date).days`（越近越大）→ 中性化 | 正 |
| N-4 | `mg_buy_int_neu` | 两融 2020+ | 最近 5 个两融交易日的 `rzmre/rzye` 均值（`rzye>0`；有效日 <3 → 空）→ 中性化 | 正 |
| N-5 | `mg_short_press_neu` | 两融 2020+ | `−` 最近 20 个两融交易日的 `rqye/rzye` 均值（`rzye>0`；有效日 <10 → 空）→ 中性化 | 正（口径：负向取反） |
| N-6 | `mg_bal_mom_neu` | 两融 2020+ | `rzye(rb) / rzye(rb 前第 5 个两融交易日) − 1`（两端非空）→ 中性化 | 正 |

- **PEAD 窗口**：`announce_date BETWEEN rb-29d AND rb`；同码多行取 `announce_date` 最新，并列取 `report_period` 较大者。
- **两融窗口**：以 `sys_margin_stock_daily_hist` 实际交易日序列回溯（非自然日）；评估期仅 **2020-01-01~2026-08-31** 内名册期。
- **方向锁死**：上表方向是预注册的一部分；**IC 符号相反即淘汰，禁止事后翻转符号重测**。

## §三 口径与实现约束（硬）

1. **前瞻收益**：沿用 SL-DEV-059 的 HFQ 面板与 **T+5 收盘收益**口径（`f0811ad→ecd34c0` 期间未变）；`import` 复用 059 函数，**禁改 `scripts/sldev059_b_family_window_is.py` 与 `scripts/sldev057_pead_margin_is.py`**（交付须附两文件 MD5 前后未变证据）。
2. **门与统计**：G1（ic 与 rankic 均 ≥0.03）/G2（icir>0.5）/G3（|t|≥2）/G4（valid_periods≥2）/G5（net≥0@千三）/G6（decay≥0.5，**有效期数<186 判 pending**）/G7（|corr|<0.7，池空判 pending）；**Bonferroni m=6，α=0.05/6=0.008333**（主判据）；另报累计 22 次试验的保守口径（仅报告，不改门）。
3. **R3 路径 (b)**：仅 IS 诊断；**禁 `--official`、禁 OOS、禁消耗 R3**；全部结论标「未经新样本外验证」。
4. **零写库**：只读 URI（`mode=ro&query_only=ON`），禁 UPDATE/INSERT/DELETE/CREATE/to_sql；主库与两融库 mtime 前后不变须取证。
5. **禁用表**：`stock_lianban`/`stock_dzjy_factor`/龙虎榜席位（本批不涉及 B 族载体）；禁窗口搜索（PEAD 30 日、两融 5/20/5 全部写死常量）。
6. **行业分类为当前快照（非 PIT）**：`stock_industry.snapshot_date` 2026-12-06/11-11，属分类前视（轻微）——交付件须**如实登记为口径局限**，R11 须核。
7. **产物落盘**：`data/sldev060/is_matrix_<YYYYMMDD_HHMMSS>.{json,csv}`（不进 git）；脚本 `scripts/sldev060_pead_margin_neutral_is.py`；patch 单 new-file、基线 `ecd34c0`。

## §四 交付要求（四件齐 + 台账回合，缺一即未交付）

1. **交付件** `虚拟团队/流转/交付-SL-DEV-060-PEAD预告子组与两融2020+中性化候选因子构造与IS六门诊断-开发.md`：§一 口径决定与实测依据、§二 六因子结果表（ic/rankic/icir/t/p/门矩阵）、§三 预注册对照、§四 中性化流程实证（每期 winsorize/行业剔除/回归残差/zscore 的样本量轨迹）、§五 分段与敏感性（2020±分年、行业剔除前后）、§六 数据质量登记（含行业快照前视）、§七 Evidence Matrix E1–E5（交付件/脚本/patch/JSON/CSV 的 MD5 + 两禁改文件未变）。
2. **脚本** `scripts/sldev060_pead_margin_neutral_is.py`（入 git）。
3. **patch** `虚拟团队/流转/patch-SL-DEV-060-PEAD预告子组与两融2020+中性化候选因子构造与IS六门诊断-开发.patch`（单 new-file，基线 `ecd34c0` apply rc=0，解出物 MD5=脚本）。
4. **诊断产物** `data/sldev060/is_matrix_*.{json,csv}`（JSON↔CSV↔交付表逐项一致）。
5. **台账回合 DEV-107**（交付件 + patch + 脚本 + 诊断 + MD5 齐备才落回合；占位符/示例值即未交付）。

> 交付前自检清单（逐项打勾写进交付件末尾）：①四件齐；②五件 MD5 实算（非"待算"）；③patch 在干净 worktree `git apply --check` rc=0；④JSON↔CSV↔表三向一致；⑤零写库 grep 证据；⑥两禁改文件 MD5 未变；⑦六因子方向与 §二 一致；⑧DEV-107 回合已落盘。

## §五 取号

- 索引 **#5048**（SL-DEV-060）；R11 预取 **SL-QA-140（#5049）**
- `pre_dispatch_check.sh SL-DEV-060` 过闸（2026-12-23）

---

*策略线守门人 · 2026-12-23 · AR-133 · SL-DEV-060（PEAD stage=1 + 两融 2020+ 六因子行业市值中性化 IS 诊断，P0，R3 路径 b）*