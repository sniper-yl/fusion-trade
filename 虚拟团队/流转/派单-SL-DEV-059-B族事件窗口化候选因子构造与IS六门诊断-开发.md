# 派单：SL-DEV-059 · B 族事件窗口化候选因子构造与 IS 六门诊断（30 日 as-of 累积：大宗折价 / 龙虎榜 / 涨停结构）· 开发

> **单号**：SL-DEV-059　**索引**：#5046　**台账回合**：AR-130（守门人派发）；交付回合 **DEV-105**（取号双查：台账最大 DEV-104、流转目录无 DEV-105 文件名）
> **派发角色**：守门人（策略线）　**承接角色**：开发（策略线）
> **任务性质**：新派单——B 族事件窗口化候选因子构造 + IS 六门诊断（**零写库、零 OOS、R3 路径 (b)**）
> **立单时间**：2026-12-23　**优先级**：P0（事件族线首批 10 次试验耗尽、无候选进池；本单是主线下一批）
> **提示词**：见会话正文（场景 B · 派单已落盘）
> **R11**：适用（结论作为送验/淘汰依据），预取 **SL-QA-139（#5047）**——**本单须落独立 `派单-SL-QA-139-*` 文件**（纠正 QA-137 C-3 / QA-138 C-1 流程缺陷）

---

## §一 立单依据与关键口径更正（守门人实测）

1. **SL-AR-038 §2.3 的 B 族限制基于「同日对齐」**：大宗 32 / 涨停 42 / 龙虎榜 49 票/期 < 50 门槛，故原裁定为「仅事件型/市场级探索、不占 R3」。
2. **守门人 2026-12-23 实测 30 自然日 as-of 累积窗口**（含 rb 当日，`BETWEEN rb-29d AND rb`）跨过门槛（8 个抽样 rebalance_date 全覆盖 204 期量级）：

| 族 | 载体 | 信息到达日字段 | 30 日窗口去重票数（抽样 min~max） | ≥50 门槛 |
|---|---|---|---|---|
| 大宗折价 | `stock_dzjy_detail` | `trade_date` | **125 ~ 475** | ✅ |
| 龙虎榜 | `stock_lhb_detail` | **`as_of`**（非 `trade_date`！） | **275 ~ 640** | ✅ |
| 涨停结构 | `stock_limit_up` | `trade_date` | **111 ~ 989** | ✅ |

3. **PEAD 先例**：`交付-SL-AR-038` 同日 as-of 中位 12 → 30 日 as-of 中位 297.5；本单沿用同一窗口化思路，不新造数据、不改判据。
4. **前视防护（硬约束）**：`stock_lhb_detail.as_of` 在 2024+ 样本中 **79.4% = trade_date+1 日**（42,603/53,670），另有 +3/+4/+6… 最晚 +11 日 → **龙虎榜一律以 `as_of <= rebalance_date` 且 `as_of >= rb-29d` 入窗，严禁用 `trade_date` 入窗**；大宗/涨停用 `trade_date <= rebalance_date`。

## §二 预注册候选清单（写死，执行前不可改；改即作废本轮）

> R3 路径 (b)：**只做 IS 六门诊断，不跑 `--official`、不碰 OOS、不消耗 R3**；全部结论标注「**未经新样本外验证**」。试验计数：**事件族线第 11~16 次**（057 批次 9 次 + 058 T1 1 次 + 本单预注册 6 个候选）；Bonferroni 校正 **m=6，α=0.05/6**。六因子均来自 `交付-SL-AR-038` §一逐族可计算定义，**不新增因子定义**。

| # | 因子名 | 预注册定义（30 日 as-of 窗口） | 载体 / 字段 |
|---|---|---|---|
| 1 | `dzjy_disc_30d` | `Σ(deal_amount × premium_rate) / Σ deal_amount`（成交额加权折价率，负=折价） | `stock_dzjy_detail` / `trade_date` |
| 2 | `dzjy_amt_mv_30d` | `Σ amount_to_mv`（30 日累计大宗成交额/市值，供应商口径，**不得自造分母**） | `stock_dzjy_detail` / `trade_date` |
| 3 | `lhb_net_mv_30d` | `Σ net_buy_amt / Σ float_mktcap`（30 日龙虎榜净买入强度） | `stock_lhb_detail` / **`as_of`** |
| 4 | `lhb_freq_30d` | 30 日内上榜去重天数（SL-AR-038 §1.3 ③ 原定义） | `stock_lhb_detail` / **`as_of`** |
| 5 | `zt_first_30d` | `count(lianban = 1)`（SL-AR-038 §1.2 ① 窗口化） | `stock_limit_up` / `trade_date` |
| 6 | `zt_height_30d` | `max(lianban)`（SL-AR-038 §1.2 ② 窗口化） | `stock_limit_up` / `trade_date` |

**声明诊断（不计入六因子、不占 Bonferroni）**：市场级 `zt_rate` / `zhaaban_rate` 时序；窗口重叠导致的 IC 序列自相关与 t 值虚高评估；pre-2020 / 2020+ 分段；2026-11-02 `adj_factor` 15 码异常跳变敏感性（剔除跳变窗口）。

**禁用清单（红线）**：禁 `stock_lianban`（与 limit_up 逐 (code,date) 同集、冗余表）；禁 `stock_dzjy_factor`（止 12-04、滞后 detail 14 天）；禁龙虎榜席位维度（仅 1 月历史）；禁把 `is_st` 当日态回填历史 ST；禁窗口搜索（禁 ma5/10/15/45/60 或 20/40/60 日择优）；禁多阈值择优；禁引入第三套复权口径；禁改 `scripts/sldev057_pead_margin_is.py`。

## §三 口径继承（与 SL-DEV-057/058 逐字一致）

1. **universe**：一律 `universe_snapshot_pit`（`rule_version='research_universe_v1_pit'`，756,951 行 / 204 期），`included=1` 仅作敏感性；禁 `universe_snapshot`（67.7% 生存者偏差）。
2. **forward return**：5 个可交易日 HFQ forward，复用 `scripts/sldev057_pead_margin_is.py` 的函数（`import` 而**不改**该文件）。
3. **诊断六门**：G1–G7 原值（ic/rankic≥0.03、icir>0.5、|t|≥2.0、valid_periods≥2、G5 turnover、G6 decay、G7 corr|<0.7），G6 在有效期数<186 时标 pending；每期 n<30 标薄截面不计入；Bonferroni(6) 门单独列示。
4. **零写库**：只读 URI（`file:...?mode=ro&query_only=ON`；两融库如用则 `mode=ro&immutable=1`）；诊断产物仅落 `data/sldev059/`（不进 git）；禁 INSERT/UPDATE/DELETE/CREATE；禁 `--official`。
5. **R3**：路径 (b)、**未消耗 R3**；结论标注「未经新样本外验证」；不为「达标」而改预注册或补窗口搜索。

## §四 交付（R7：未落盘 = 未交付）

1. **交付件**：`虚拟团队/流转/交付-SL-DEV-059-B族事件窗口化候选因子构造与IS六门诊断-开发.md`（含 §〇 一句话结论、§二 六因子 IS 矩阵 + 判定、§三 窗口重叠/自相关诊断、§四 数据口径三必答、§五 边界与 R3 声明、§六 样本量/薄期/异常敏感性、§七 五件 MD5 凭据 + patch 基线）
2. **脚本**：`scripts/sldev059_b_family_window_is.py`（可重跑，`--out-dir` 可指定输出目录，复现六因子）
3. **patch**：`虚拟团队/流转/patch-SL-DEV-059-*.patch`（new-file patch，基线 `f0811ad`；禁含台账域）
4. **诊断产物**：`data/sldev059/is_matrix_<ts>.json` 与 `.csv`（不进 git）
5. **台账回合**：交付取 **DEV-105**
6. **R11**：交付后守门人放行走独立派单件的 **SL-QA-139（#5047）**（必核：预注册合规/六因子定义逐条/30 日窗口与 as_of PIT/重叠自相关诊断/零写库/patch+MD5）

## §五 取号

- 索引 **#5046**（SL-DEV-059）；R11 预取 **SL-QA-139（#5047）**
- `pre_dispatch_check.sh SL-DEV-059` 过闸（2026-12-23 10:40）

---

*策略线守门人 · 2026-12-23 · AR-130 · SL-DEV-059（B 族事件窗口化 30 日 as-of 六因子 IS 诊断，P0，R3 路径 b）*