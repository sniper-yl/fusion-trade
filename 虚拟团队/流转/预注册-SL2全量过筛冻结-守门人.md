# 预注册：SL-2 全量 IS 过筛冻结（批次 SL2-IS-FULL-01）· 策略线守门人

> **单号/回合**：SL-497（策略线守门人，立单与预注册回合）｜**冻结日**：2027-01-01 10:30 CST
> **适用派单**：SL-DEV-070（#5103，SL-2 段 3 A2 全量过筛执行 · 开发）
> **依据**：`规格拆解-SL2-panel检验管线-守门人.md` 包 D；`裁定-SL-AR-042-检验管线口径裁定-架构.md` §四；`交付-SL-DE-153-累计试验数进alpha公式与数据完整性先核-策略线.md` §四/§五（用户 2026-12-29 裁定选项 A）；`交付-SL-DE-154-只读核查SL-DEV-057至062实际送验格数-数据工程.md` §五.3（254 敏感性）；`派单-SL-DEV-069-SL2-panel检验管线组装-开发.md` §三-A A1–A9（段 3 A2 另开）。
> **附件名册**：`附件-SL2全量过筛预注册名册-守门人.json`（76,679 B / MD5 `62f5dbc4b17e569aa514b5a71d716f16`，473 条逐因子记录，含组别/库/格数/H/方向）。

## 一、冻结声明（唯一批次 · 锁后不得增减）

1. 本批为 SL-2 全量 IS 过筛**唯一批次**，代号 **`SL2-IS-FULL-01`**。
2. 本件落盘即冻结：**冻结后不得增减格**——不得中途追加因子、方向、窗口、持有期、参数格或组合层试验；任何追加按新批处理并重算 `m`（SL-AR-042 §4.2 / SL-DE-153 §五 D-5）。未列明即视为事后追加（按预注册失效处理）。
3. **C-1（`zb_cnt_30d`）、C-2（`dzjy_inst_net_30d`）不并入本批**：二者属 SL-DE-153 §四 已锁的下一批（C-1 1 格 + C-2 1 格，`m_batch=2`，`m=172`，`α_Bonf=2.907e-4`），按 `规格拆解-SL2-panel检验管线-守门人.md` 分母条款「**已锁批 170+2=172 不溯改，不能把该 2 格借给 SL-2**」——本批不含、不计、不借其格，不得中途追加；若后续执行，按 SL-DE-153 §四 原文单独起跑，不并入本批。
4. 本批**不预注册任何方向翻转格**（0 格）与**组合层格**（0 格）：如实现遇到负 IC 因子，按 G1 双门否决如实记淘汰，不得翻转救活（`limit_streak` 口径同理）；翻转需另开预注册并 +1 格，本批禁止。
5. 通过清单与淘汰清单**并列登记**（淘汰也登记、防复活）；**无因子过门槛如实报告，不降门槛、不凑数、不放宽、不事后挑因子**（用户 2026-12-31 明确）。

## 二、本批送验因子清单与每因子格数（`m_batch = 473`）

| 组 | 库/来源 | 候选数 | 每因子格数 | 格数小计 |
|---|---|---:|---:|---:|
| alpha101 | WorldQuant Alpha101（`src/factors/alpha101_registry.py::REGISTRY`，`alpha101_001..101`） | 101 | 1 | 101 |
| alpha158 | Alpha158（`src/factors/alpha158_registry.py::FACTOR_FUNCS`，158 个 `alpha158_*`） | 158 | 1 | 158 |
| gtja191 | GTJA191（`src/factors/gtja191_registry.py::gtja191_metas()`，`gtja191_001..191`，VERSION 1.0.0） | 191 | 1 | 191 |
| **库因子小计** | 101+158+191 | **450** | 1 | **450** |
| builtin_indicator | `src/indicators/` 23 内置指标 | 23 | 1 | 23 |
| **本批合计** | 450 库因子 + 23 指标 | **473** | 1 | **473** |

**23 内置指标逐名（冻结名单）**：`ma_5`、`ma_10`、`ma_20`、`ma_60`、`ma_bias_20`、`macd_dif`、`macd_dea`、`macd_hist`、`rsi_14`、`boll_mid`、`boll_upper`、`boll_lower`、`boll_width`、`boll_pctb`、`amount_ma5`、`amount_ratio`、`vol_ma5`、`vol_ratio`、`flow_proxy`、`dollar_volume_proxy`、`limit_up_flag`、`turnover_anomaly`、`limit_streak`。

**逐因子格数口径（D-1）**：1 格 = 1 构造 × 库定义参数单格（库内参数写死，不搜参）× 1 持有期 `H=5`（`panel_engine.HORIZON=5`）；方向按库/指标原定义（`as_defined`），不预注册翻转格。

**名册边界（不得事后扩缩）**：
- 450 库因子 = Alpha101(101) + Alpha158(158) + GTJA191(191) = 450，**不含** `academic_classic` 4 个（`academic_lowvol`/`academic_reversal`/`academic_size`/`academic_turnover`，属 263 合并池余项，不在本名册；如需送验另开批预注册计格）。
- 去重映射：`custom_factor_registry` 登记 1 行 `gtja191_171` 与 GTJA191 `gtja191_171` 同式，并入 `gtja191_171` 一格，**不另计**。
- **不可计算因子仍占 1 格**：因缺列/无数据/样本不足等原因不可计算者，照常占格并记淘汰理由（如 `pending_fundamental_data`、缺源列），**不得**待数据补齐后就地复跑（须新批）。
- 诊断项不另计格：IC 衰减曲线（horizon 1/5/10/20，`testing.py` 监控项）、Holm/BH 敏感性、G4 单调性诊断——均不计独立试验格。
- 23 指标中的 `pe/pb/roe/revenue_growth/gross_margin` 若因 S1 库无财务字段而不可算（`SG002_STATUS=pending_fundamental_data`），照实记不可计算并占格，不臆造数据。

## 三、多重检验分母冻结（`m = m_cum + m_batch`）

| 项 | 冻结值 | 来源/实核 |
|---|---|---|
| `m_cum` | **170** | `data/trials_ledger.json` `r6_ledger.trial_cells = 170`（1,836 B / MD5 `d50a2b4f7584a39c0423cfbdc8dd45cc` / mtime 1798534106 / updated 2026-12-29 16:48:26 / basis 用户 2026-12-29 C3 裁定选项 A：135=账本A + 35=账本B 补登）；本回合实读复核一致 |
| `m_batch` | **473** | 本件 §二：450 库因子 ×1 格 + 23 指标 ×1 格 |
| C-1/C-2 本批计入 | **0** | 不并入本批（留 DE-153 已锁 172 批，见 §一.3） |
| 翻转格/组合层格 | **0** | 本批不预注册 |
| **`m`** | **643** | 170 + 473 |
| **`α_Bonf`** | **7.7760e-5** | `0.05 / 643`（双侧 z ≈ 3.951） |

- 主判据：**Bonferroni one-step 主判**（`p_i ≤ α_Bonf = 0.05/m`，`m=643`）；Holm / BH(FDR 0.05) 仅诊断输出，不替代主判。
- **禁则**：不得仅用本批 `m=473`、不得仅用 `m_cum=170`、不得用 454 池口径（454=263+191 是合并池规模，非检验格数）、不得每批重置 `m`、不得把 172 批的 2 格借入或重复计入；缺账本 / 未冻结即 fail-closed 拒跑（`rc≠0`；`screen` 未冻结时 `rc=2` 为预期闸门口径）。
- 锁后不得加格修改：`screen` 必须以 `--m-batch 473 --frozen-m-batch 473` 运行并输出 `m=643`、`α_Bonf=7.7760e-5`；`m_batch` 超冻结值必须拒绝起跑（反例 R3）。
- **批后写回**：过筛结束后由守门人依规将本批实际消耗格数写回 R6 台账（`trial_cells_after = 170 + 473 = 643`，全部 473 格均计入——含淘汰/不可计算格，不得少记），并同步 `data/trials_ledger.json`（`resolve_n_trials()` 可读）；失败/淘汰保留、不得反复试跑择优（禁 R3 反复消耗）。

## 四、254 敏感性（强制披露）

按 `交付-SL-DE-154` §五.3：若治理口径要求把 SL-DEV-062 组合层 84 个回测格计入累计试验数，则 `m_cum` 应由 170 上修至 **254**（135+35+84，>170）。

- 本批主判按已冻结 `m=643`（§三），**不溯改**。
- 敏感性口径：`m = 254 + 473 = 727` → `α' = 0.05/727 = 6.8776e-5`（双侧 z ≈ 3.980）。
- 交付件与最终筛选报告须**并列披露两列**：「主判 (m=643, α=7.7760e-5)」与「组合层计入敏感性 (m=727, α'=6.8776e-5)」；逐因子 p 值同时对照，主判过而敏感性不过者标红降级警示（`sensitivity_downgrade=true`），不得以敏感性替代主判，也不得事后回改 `m`。
- 自下一批起组合层回测格计入累计（用户 2026-12-29 裁定，已写入 `纲领/03-开发规范.md` 阶段 1 checklist，VERSION v2026-12-29.2）。

## 五、校准先行（全量过筛前已跑，结果全符）

2027-01-01 10:26 CST 实跑：`.venv/bin/python scripts/sldev069_panel_screen.py sl1-regression` → `rc=0`、`all_match=true`（3/3 例）。**结果不符时先查管线实现（样本/频率/时点/重叠折减），不得改预期凑数、不得回改门槛**。

| 例 | 因子 | 期数/样本 | 预期（SL-1 锁定） | 实值 | 判定 |
|---|---|---|---|---|---|
| F-1 | `m_intraday_rev_20d` | 463 期（061 is_matrix） | IC 0.0357 / RankIC 0.0729 / ICIR_ann 1.72 / t_eff 2.34 / G1-G2-G3-G6 全过 | IC 0.0357 / RankIC 0.0729 / ICIR_ann 1.7222 / t_eff 2.3437 / G1-G2-G3-G6 全过 | **应过 → 实过** ✅ |
| F-6 | `m_amihud_20d` | 463 期（061 is_matrix） | IC 0.0316 / RankIC 0.0527 / ICIR_ann 2.28 / t_eff 3.11 / G1-G2-G3-G6 全过 | IC 0.0316 / RankIC 0.0527 / ICIR_ann 2.2831 / t_eff 3.107 / G1-G2-G3-G6 全过 | **应过 → 实过** ✅ |
| `limit_streak` | `limit_streak` | 194 期 / 313,984 | IC +0.0361 / RankIC −0.0011 / G1 false / `flip_allowed=false` | IC +0.0361 / RankIC −0.0011 / G1 false / `flip_allowed=false`（G2/G3 过亦不得救活；翻转入口拒绝） | **应否决 → 实否决** ✅ |

## 六、沿用 069.4 已验口径（R11 SL-QA-168 PASS_WITH_CAVEAT）

- **PIT 双表取交**：`universe_snapshot_pit(included=1)` ∩ `universe_tradable_pit(tradable=1)`，默认排除北交所；`stock_tradability` 逐日过滤停牌/涨跌停买卖方向/零成交；`stock_st_history` ST 段照实（`sz.000078` caveat 保留）。
- **复权单一比值口径**：只用 `stock_daily.adj_factor` 比值（`_apply_adj(df, base_factor)`，核 `level_tag`），**禁第三套复权 / 禁 cumprod**。
- **标签锚点**：信号日 t 收盘定稿 → `t+1` 开盘入场 → `t+1+H` 开盘退场（`stat_anchor = open(t+1)→open(t+1+H)`，H=5）；不可成交顺延 ≤2 交易日、逾期弃单留痕；统计标签与可执行收益分列。
- **门槛写死不改**：G1 `IC≥0.03 且 RankIC≥0.03`（双门不取绝对值）；G2 `ICIR_ann≥0.5`；G3 `|t_eff|≥2`（`T_eff=T/H` 或 Newey-West）；G5 货币净收益 `net_ret=gross_ret−turnover×C/10000`（禁 IC 减费用）；G6 `decay≥0.5`（交易日窗口）；G7 相关性/中性化；G4 单调性只诊断不卡。
- **成本参数**（A5 确认件）：佣金万 2.5、每笔最低 5 元（临界 notional 20,000 元）、印花税卖出单边 5bp、过户费双边各 0.1bp、滑点 10/20bp 两档（往返 30.2/50.2bp）。
- **零写库**：`writes_tables=[]`，只读 URI `mode=ro`；禁全表扫/无 `trade_date` 条件 `COUNT(*)`；产物落 `data/sl2/`（不入 git）；正式登记（`factor_validation_results` 等）另单明示授权，本批只出可审查清单（JSON + markdown）。

## 七、版本、输入摘要与种子

- **基线代码**：`master@5f73011b`（本预注册落盘时 HEAD）；执行入口 = `scripts/sldev069_panel_screen.py` `screen` 子命令（保留 `sl1-regression`/`repro`/`counter`/`pit-probe`/`adj-probe`/`align-a4`/`m-correction` 全部既有子命令与回归）；参数默认引用 `panel_engine.HORIZON=5`、`ASOF_MAX` 等既有常量。
- **输入摘要**：PIT 池 `universe_snapshot_pit`/`universe_tradable_pit` 快照时点、可交易性/ST/行业/概念 as-of 均按 069.4 既有 `pit_filters.py`/`pit_snapshot.py` 选择器；复权 `stock_daily.adj_factor`；成本参数 A5 确认件。
- **随机种子**：本批为确定性截面检验，无随机抽样；如实现引入任何随机过程，须固定 `seed=20270101` 并在产物记录。
- **复跑**：同输入/同代码/同配置/同种子两次运行逐值一致（产物 MD5 对拍，A3）。

## 八、冻结签署

- 冻结人：策略线守门人　回合：**SL-497**　时间：2027-01-01 10:30 CST
- 本件 + 附件名册落盘即生效；冻后任何变更须新开批次并重算 `m`，不得在本批内追加。

*守门人 · 2027-01-01 · SL-497*
