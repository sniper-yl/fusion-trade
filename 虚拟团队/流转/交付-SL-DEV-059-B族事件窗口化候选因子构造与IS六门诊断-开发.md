# 交付：SL-DEV-059 · B 族事件窗口化候选因子构造与 IS 六门诊断（30 日 as-of 累积：大宗折价 / 龙虎榜 / 涨停结构）· 开发

> **单号**：SL-DEV-059（索引 #5046）｜**角色**：开发（策略线）｜**线**：SL-\*
> **派单**：`流转/派单-SL-DEV-059-B族事件窗口化候选因子构造与IS六门诊断-开发.md`（守门人 AR-130）
> **台账回合**：**DEV-105**（取号双查：`grep -c '^## 回合 · DEV-105' 05-台账.md` = 0；`grep -c 'DEV-105'` 仅命中 AR-130 预留句与 DEV-106 回合引用；流转目录无 DEV-105 文件名）
> **派单基线**：`f0811ad`｜**实跑 HEAD**：`08267e8`（期间 PM 并发提交推进；本单文件域仅新增 1 个脚本 + data/ 下诊断产物，零既有文件改动）
> **R11**：适用，预取 **SL-QA-139（#5047）**；本件为开发自述，**不构成 gate 判定**
> **R3**：**路径 (b) —— IS 六门诊断，未跑 `--official`、未消耗 R3、未经新样本外验证、无 OOS**
> **试验计数**：事件族线第 **11~16** 次（057 批次 9 次 + 058 T1 1 次 + 本单预注册 6 个候选）；Bonferroni **m=6，α=0.05/6=0.008333**

---

## §〇 一句话结论

**B 族 30 日 as-of 窗口化 6 个预注册候选实跑 204/204 期，六门全部未过，6/6 无一送验。** 其中 `zt_height_30d` 是唯一过 Bonferroni(6) 的（t=3.966，p=1.013e-4 < 0.008333），但 **IC=+0.0337 而 RankIC=−0.0046（符号相反）**、G2 ICIR=0.278<0.5、G6 decay=−1.0、2020+ 段 IC 转负（−0.0039，t=−0.419）、`included=1` 敏感性下 IC 塌到 +0.0039 → 判为**极值（连板高度 max）驱动的伪强信号**，不送验。其余 5 个候选 IC 绝对值 ≤0.016、|t| ≤2.57、G1/G2 全不过。**结论：B 族窗口化路线在 IS 六门下无可用候选；未经新样本外验证（R3 路径 b）。**

---

## §一 实现口径（派单 §二 逐条落地）

### 1.1 预注册清单的落实（写死，改即作废本轮）

派单 §二 原文 6 个候选，脚本 `PREREG["factors"]` 逐条照抄，**未新增因子定义、未换窗口、未换 forward 期限**：

| # | 因子名 | 预注册定义（30 日 as-of 窗口） | 载体 / 入窗字段 |
|---|---|---|---|
| 1 | `dzjy_disc_30d` | `Σ(deal_amount × premium_rate) / Σ deal_amount`（成交额加权折价率，负=折价） | `stock_dzjy_detail` / `trade_date` |
| 2 | `dzjy_amt_mv_30d` | `Σ amount_to_mv`（30 日累计大宗成交额/市值，供应商口径，**不得自造分母**） | `stock_dzjy_detail` / `trade_date` |
| 3 | `lhb_net_mv_30d` | `Σ net_buy_amt / Σ float_mktcap`（30 日龙虎榜净买入强度） | `stock_lhb_detail` / **`as_of`** |
| 4 | `lhb_freq_30d` | 30 日内上榜去重天数（SL-AR-038 §1.3 ③ 原定义） | `stock_lhb_detail` / **`as_of`** |
| 5 | `zt_first_30d` | `count(lianban = 1)`（SL-AR-038 §1.2 ① 窗口化） | `stock_limit_up` / `trade_date` |
| 6 | `zt_height_30d` | `max(lianban)`（SL-AR-038 §1.2 ② 窗口化） | `stock_limit_up` / `trade_date` |

### 1.2 构造口径（逐条对齐派单 §三）

1. **窗口**：`BETWEEN rb-29d AND rb`（含 rb 当日，`WIN_DAYS=30`），rb = `rebalance_date`；起点 `start = rb − 29d`（ISO 字符串），`_win()` 以 `bisect_left/bisect_right` 在按日期排序的 per-code 序列上取**闭区间** `[start, rb]`。
2. **龙虎榜一律 `as_of` 入窗**（派单 §一 硬口径）：`load_carriers()` 只装 `as_of` 非空的行，`_win(lhb, code, start, reb)` 的比较键是 `as_of`；**代码中不存在以 `trade_date` 筛龙虎榜的路径**（`grep -n 'as_of' 脚本` 见 §九）。
3. **universe 一律 PIT 全名册**：`s57.load_universe()`（`rule_version='research_universe_v1_pit'`，204 期 / 756,951 行）；`included=1` 只用于敏感性（§六）。
4. **无事件票不入截面**：30 日窗口内该票无载体行 → 该期不给因子值（对应派单 §一「窗口去重票数」口径）；有行但分母为 0（大宗 `Σ deal_amount=0`、龙虎榜 `Σ float_mktcap=0`）→ 该期该票 NaN。
5. **forward / 判据全复用 057**：`importlib` 载入 `scripts/sldev057_pead_margin_is.py`，调用 `build_hfq_panel()`（HFQ 5 个可交易日 forward + 既有三因子 + adj 跳变标记）与 `evaluate_factor()`（G1–G7 原值、期内 `n<MIN_N=30` 薄截面不计入）；**sldev057 一行未改**（`md5sum` 见 §九）。
6. **零写库**：`connect_main()` 只开 `file:...?mode=ro&query_only=ON`；全流程只有 `json.dump` / `csv.writer` 落 `--out-dir`。

### 1.3 一处必须让 R11 看到的口径决定（派单未写死，实测后定）

`stock_lhb_detail` 同一 `(code, as_of)` 可有多行（多上榜原因），实测 **`net_buy_amt` 逐原因不同**（17,681 组 `count(DISTINCT net_buy_amt)>1`，**为全历史口径**；2024 年（按 as_of）实际 1,548 组 —— 交付初稿误标「2024 年 17,681 组」，AR-131 粗评 C-1 + R11 SL-QA-139 Q-1 已更正），而 **`float_mktcap` 是同票同日重复值**（全历史不一致组 0，实测一致）。故 `lhb_net_mv_30d` 取：

- 分子 `Σ net_buy_amt` —— **逐行求和**（各原因净买入是不同金额，求和才是当日净买入总额）；
- 分母 `Σ float_mktcap` —— **按 `(code, as_of)` 去重**（同一票同一天的流通市值只计一次，否则分母被原因数放大）。

若按「分子分母都逐行求和」，分母被放大 1.15 倍（2024 年 18,666 行 / 15,869 组），因子值整体缩水且与原因条数相关；若按「都去重」则丢掉各原因净买入。本口径是唯一同时满足「净买入总额」与「流通市值不重复」的取法，已写入脚本注释与本节，**请 R11 重点复核**。

---

## §二 六因子 IS 矩阵与判定（核心交付）

实跑：204 期全有效（`valid_periods=204`）；`MIN_N=30`；`G6` 有效期数 204 ≥186 → 不标 pending。

| 因子 | IC | RankIC | ICIR | t | p | Bonf(6) | G1 | G2 | G3 | G4 | G5(net) | G6(decay) | G7(corr) | 判定 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `dzjy_disc_30d` | −0.0144 | −0.0092 | −0.1753 | −2.504 | 1.306e-2 | ✗ | ✗ | ✗ | ✓ | ✓ | −0.0145 ✗ | 0.313 ✗ | ✓ | **淘汰** |
| `dzjy_amt_mv_30d` | +0.0159 | +0.0173 | +0.1796 | 2.565 | 1.105e-2 | ✗ | ✗ | ✗ | ✓ | ✓ | +0.0157 ✓ | 0.465 ✗ | ✓ | **淘汰** |
| `lhb_net_mv_30d` | −0.0073 | −0.0223 | −0.1112 | −1.588 | 1.138e-1 | ✗ | ✗ | ✗ | ✗ | ✓ | −0.0074 ✗ | 2.465 ✓ | ✓ | **淘汰** |
| `lhb_freq_30d` | −0.0074 | −0.0232 | −0.0644 | −0.919 | 3.590e-1 | ✗ | ✗ | ✗ | ✗ | ✓ | −0.0075 ✗ | 5.201 ✓ | ✓ | **淘汰** |
| `zt_first_30d` | −0.0137 | −0.0303 | −0.1508 | −2.153 | 3.247e-2 | ✗ | ✗ | ✗ | ✓ | ✓ | −0.0138 ✗ | 0.549 ✓ | ✓ | **淘汰** |
| `zt_height_30d` | +0.0337 | −0.0046 | +0.2777 | 3.966 | **1.013e-4** | **✓** | ✗ | ✗ | ✓ | ✓ | +0.0336 ✓ | −1.0 ✗ | ✓ | **淘汰（伪强）** |

**逐因子判定**

1. **`dzjy_disc_30d`（淘汰）**：G1 双不达标（|IC| 0.014 < 0.03，|RankIC| 0.009 < 0.03）；G2 −0.175；G5 扣双边千三后净收益 −1.45%（负）；G6 decay 0.313 < 0.5。方向为负（折价越深、未来 5 日越差），但幅度不足。2020+ 段 t=−0.912（pre-2020 t=−2.512）→ 近段已不显著。
2. **`dzjy_amt_mv_30d`（淘汰）**：G1 双不达标；G2 0.180 < 0.5；G5 净 +1.57% 过门但 G1/G2 先挡；G6 decay 0.465 < 0.5。IC 正、两段同号（pre 0.0145 / 2020+ 0.0178），但强度不足，且 `included=1` 下 IC 0.0024 → 信号主要来自 included=0 行（见 §六）。
3. **`lhb_net_mv_30d`（淘汰）**：G3 |t|=1.588 < 2 直接不过；G1/G2 亦不过；G5 负。2020+ t=−0.842。
4. **`lhb_freq_30d`（淘汰）**：|t|=0.919，最弱；G3 不过；G5 负；两段方向相反（pre +0.0009 / 2020+ −0.0193）→ 不稳定。
5. **`zt_first_30d`（淘汰）**：G3 过（t=−2.153），但 G1（|IC| 0.0137、|RankIC| 0.0303 之一不达标）、G2 −0.151、G5 −1.38% 全不过。方向为负（首板次数越多、未来 5 日越差），与「首板后追高」直觉一致但强度不足。
6. **`zt_height_30d`（淘汰，伪强）**：**唯一过 Bonferroni(6)**（p=1.013e-4），但四条独立证据表明是**极值驱动**：
   - **IC 与 RankIC 符号相反**（+0.0337 vs −0.0046）→ 信号来自少数高连板（max lianban 可达 8+）的极值，而非全截面排序；
   - **G2 ICIR 0.278 < 0.5**（t 大但 IC 序列波动更大）；
   - **G6 decay = −1.0**：近段 IC −0.0163（6 个月 IC +0.0606）→ 信号在最近窗口反向；
   - **2020+ 段 IC = −0.0039（t=−0.419）**，pre-2020 IC +0.0600（t=4.855）→ 结构性衰减；
   - **`included=1` 敏感性下 IC 塌到 +0.0039**（−88%）。
   → **不送验**；按 R3 路径 (b)，不得以「过了 Bonferroni」为由改写结论。

**一句话**：6 个候选全部淘汰，事件族线首批 11~16 次试验**全部消耗、零候选进池**（与 AR-130 立单前的 10 次结论一致）。

---

## §三 窗口重叠 / 自相关诊断（派单 §四 第 3 项）

30 日窗口 + 5 日前瞻 → IC 序列天然重叠。逐因子估 IC 序列滞后 1 期自相关 ρ1，并按 AR(1) 算有效样本数 `n_eff = n(1−ρ1)/(1+ρ1)`、t 膨胀系数 `sqrt(n/n_eff)`：

| 因子 | ρ1(IC) | n_eff | t 膨胀 | 结论 |
|---|---|---|---|---|
| `dzjy_disc_30d` | +0.0665 | 178.6 | 1.069 | t 最多虚增 6.9% |
| `dzjy_amt_mv_30d` | −0.0756 | 237.4 | 0.927 | 无虚增（ρ1<0） |
| `lhb_net_mv_30d` | −0.0401 | 221.0 | 0.961 | 无虚增 |
| `lhb_freq_30d` | −0.0307 | 216.9 | 0.970 | 无虚增 |
| `zt_first_30d` | −0.0468 | 224.0 | 0.954 | 无虚增 |
| `zt_height_30d` | +0.1077 | 164.3 | 1.114 | t 最多虚增 11.4% |

**结论**：窗口重叠**未显著虚增 t 值**（膨胀 ≤1.114 倍；6 个因子 t 在 0.92~2.57 之间，即便按最保守的 0.927 折减也不改变任何一条门的结论）。ρ1 偏低的原因：rebalance 间隔（约 20 交易日）> forward 期限（5 日），重叠仅剩 25%。

---

## §四 数据口径三必答

**1. 数据口径声明**

- 库：`data/fusiontrader.db`，只读 URI `file:...?mode=ro&query_only=ON`；**零写库、零快照、零回补**，未写 `factor_validation_results`。
- universe：`universe_snapshot_pit`（`rule_version='research_universe_v1_pit'`，204 期，2010-01-29~2026-11-20，756,951 行）。**未使用** `universe_snapshot`（67.7% 生存者偏差）。
- 载体与入窗字段：`stock_dzjy_detail.trade_date`（大宗）、`stock_lhb_detail.as_of`（**龙虎榜，严禁 trade_date**）、`stock_limit_up.trade_date`（涨停）。
- 窗口：30 自然日 as-of 累积 `BETWEEN rb-29d AND rb`（含 rb 当日）。
- forward：HFQ 5 个可交易日（复用 `s57.build_hfq_panel`，`pipeline.load_hfq` + `apply_hfq`，**未引入第三套复权口径**）。
- 复权跳变：`build_hfq_panel` 对 forward 窗口内 |adj 比值−1|>10% 打标（本次 1,804 个 (期,票) 命中），敏感性列示于 §六，主口径不剔除。
- 龙虎榜分母口径：`float_mktcap` 按 `(code, as_of)` 去重（理由见 §1.3，**请 R11 复核**）。
- `premium_rate` / `amount_to_mv` 为**比率**（如 0.0 / 0.0103），非百分数；未做缩放。

**2. 指标来源声明**

- IC / RankIC / ICIR / t / p / 六门 / net（G5 近似换手）**全部来自 `src/factors/validation.py`**（经 `s57.evaluate_factor` 调用 `validate_factor_cross_sectional`，`LOCKED_CONFIG` 原值：G1 `ic_mean&rankic_mean>=0.03`、G2 `icir>0.5`、G3 `|t|>=2`、G4 有效期数、G5 `net>=0@双边千三`、G6 `decay>=0.5`、G7 `|corr|<0.7`）；**本脚本未实现任何自定义阈值**。
- Bonferroni：`m=6`、`α=0.05/6=0.008333`（派单 §二）；`t_pvalue` 由 validation 给出，`bonferroni6_pass = p < α`。057 的 `bonferroni9` 原值一并保留在 JSON 中供对照。
- 薄截面：期内 `n<30` 不计入（`MIN_N=validation.MIN_CROSS_SECTION_N`）。
- 窗口去重票数（每期截面 n）：见 §二 表脚注与 §七。

**3. 未成交**

- **本单不产生任何交易信号、不执行任何委托、无成交**。R3 路径 (b)：仅 IS 六门诊断；未跑 `--official`、未消耗 R3、无 OOS、无回测下单。`net`（G5）只是「扣双边千三后的近似净收益指标」，**不是成交或实盘收益**。

---

## §五 边界与红线合规（逐条证据）

| 红线（派单 §三/§四） | 落实 | 证据 |
|---|---|---|
| 龙虎榜一律 `as_of <= rb` 入窗，严禁 `trade_date` | ✓ | 脚本 `load_carriers` 只取 `as_of`；`_win(lhb,...)` 以 as_of 比较；§九 grep 结果 |
| universe 一律 `universe_snapshot_pit` | ✓ | `s57.load_universe()`；JSON `meta.universe_rule` |
| 禁改 `sldev057` | ✓ | `md5sum scripts/sldev057_pead_margin_is.py` = `476cd4f0c650d5ecf3496fb3bd2c7e33`（与 057 交付时一致） |
| 禁窗口搜索 / 阈值择优 | ✓ | `WIN_DAYS=30` 常量写死；无循环扫窗口、无多阈值；6 个候选一次定稿 |
| 禁 `stock_lianban` / `stock_dzjy_factor` / 龙虎榜席位 / `is_st` 回补 | ✓ | 脚本 SQL 只查三张表的三/四列，无上述表/字段 |
| 零写库 | ✓ | 只读 URI；输出仅 `data/sldev059/` |
| 禁 `--official`、不碰 OOS、R3 未消耗 | ✓ | 脚本无 `--official` 参数；JSON `meta.r3_path` |
| 结果无论过没过照实写 | ✓ | 6/6 淘汰如实写入 §〇/§二，未因「过 Bonferroni」而改写 `zt_height_30d` 结论 |
| 禁第三套复权口径 | ✓ | forward 全复用 `s57.build_hfq_panel` |

---

## §六 敏感性（不进结论，只证稳健性）

| 因子 | 主口径 IC | `included=1` 子集 IC | 剔除 adj 跳变窗口 IC | pre-2020 IC (t) | 2020+ IC (t) |
|---|---|---|---|---|---|
| `dzjy_disc_30d` | −0.0144 | **+0.0008** | −0.0140 | −0.0186 (−2.512) | −0.0082 (−0.912) |
| `dzjy_amt_mv_30d` | +0.0159 | **+0.0024** | +0.0156 | +0.0145 (1.680) | +0.0178 (2.067) |
| `lhb_net_mv_30d` | −0.0073 | −0.0052 | −0.0075 | −0.0078 (−1.386) | −0.0065 (−0.842) |
| `lhb_freq_30d` | −0.0074 | −0.0072 | −0.0079 | +0.0009 (0.079) | −0.0193 (−1.868) |
| `zt_first_30d` | −0.0137 | −0.0140 | −0.0137 | −0.0148 (−1.645) | −0.0120 (−1.407) |
| `zt_height_30d` | +0.0337 | **+0.0039** | +0.0337 | +0.0600 (4.855) | **−0.0039 (−0.419)** |

**读法**：① 剔除 adj 跳变窗口后 6 个因子 IC 几乎不变（最大变动 0.0003）→ 复权口径不是结论的驱动项；② `included=1` 下大宗两因子与 `zt_height_30d` IC 塌向 0 → 信号主要来自 `included=0` 行（被 PIT 剔除的票），**敏感性下不可复现**；③ `zt_height_30d` 的 pre-2020 强正 / 2020+ 转负是「连板高度」类因子在注册制后退化的典型形态。

---

## §七 数据质量与边界（如实登记，必须让 R11 看到）

1. **HFQ 面板**：`codes_total=5561`，`codes_loaded=5489`，`code_load_failed=72`（无日线历史，不参与任何期）；`no_bar_at_reb=35160`（(期,票) 在 rb 当日无 bar，forward 置空）；`fwd_window_insufficient=65`（rb 之后不足 5 个交易日）；`adj_jump_fwd_window=1804`（forward 窗口内复权跳变打标，主口径不剔除、敏感性见 §六）；`code_too_short=0`；面板耗时 136.4s。
2. **大宗折价截面偏薄**：`dzjy_disc_30d` / `dzjy_amt_mv_30d` 每期 n 中位 369、min **39**（4 期 <50，200/204 期 ≥50）；`thin<30` 计数 0（39≥30，全部计入门）。龙虎榜 min 211、涨停 min 111，均 ≥50。
3. **龙虎榜多原因重复**：同一 `(code, as_of)` 多行，`net_buy_amt` 逐原因不同（全历史 17,681 组；2024 年按 as_of 实际 1,548 组）、`float_mktcap` 重复（全历史不一致组 0）→ 分母去重口径见 §1.3。（R11 SL-QA-139 Q-1 更正：初稿「2024 年 17,681 组」为全历史口径误标，此处按正确口径登记。）
4. **截面 n 上限偏大**：`lhb_freq_30d` max 1389、`zt_first_30d`/`zt_height_30d` max 2251（2026 年近期窗口事件密集），IC 计算在 `MIN_N=30` 之上不受影响。
5. **窗口重叠**：ρ1 最高 +0.108，t 膨胀 ≤1.114 倍（§三）。
6. **口径不对称**：`zt_first_30d`/`zt_height_30d`/`lhb_freq_30d` 是「计数/高度」型，窗口内无事件票**不入截面**（不是 0）——若改成「无事件=0」全截面口径，因子含义会变成「是否发生事件」的哑变量，属**新定义**，按派单 §二 不得新增，故未做。

---

## §八 遗留与建议（供守门人编排，不自行派单）

1. **B 族窗口化路线结论**：30 日 as-of 窗口化确实把样本量从 32/42/49 拉到 176~2251（跨过 ≥50 门槛），但**样本量不是瓶颈，信噪比是**——6 个候选里 5 个 |IC| ≤0.016，唯一「强」的 `zt_height_30d` 是极值驱动。建议：**B 族不再做窗口化变体**（换 20/40/60 日窗口属窗口搜索，禁），若要继续，应转向「B 族 + 横截面中性化/行业剥离」等**新预注册定义**，由守门人另立单。
2. **`zt_height_30d` 的 IC/RankIC 反向**可作为方法学观察项：极值型因子（max 连板）在 IC 与 RankIC 上给出相反结论，**后续任何「高度/极值」型候选都应以 RankIC 为主判**（建议写入策略线因子规格）。
3. **`included=1` 塌缩**说明大宗/涨停因子的信号集中在 PIT 剔除票上 → 若走策略线选股（PIT included=1），这些因子直接失效；建议在因子路线图中把「PIT 可用域」作为硬前置。
4. **R11 请重点复核**：§1.3 分母去重口径、§三 n_eff/t 膨胀算法、§二 `zt_height_30d` 的淘汰判定是否成立。

---

## §九 产出物与凭据（`ls -la` + `md5sum` 实测原文）

```
$ ls -la scripts/sldev059_b_family_window_is.py data/sldev059/ \
    虚拟团队/流转/patch-SL-DEV-059-B族事件窗口化候选因子构造与IS六门诊断-开发.patch
-rw-rw-r-- 1 super super  20173 12月 23 14:22 scripts/sldev059_b_family_window_is.py
-rw-rw-r-- 1 super super   2723 12月 23 14:26 data/sldev059/is_matrix_20261223_142651.csv
-rw-rw-r-- 1 super super  48621 12月 23 14:26 data/sldev059/is_matrix_20261223_142651.json
-rw-rw-r-- 1 super super  20834 12月 23 14:28 虚拟团队/流转/patch-SL-DEV-059-B族事件窗口化候选因子构造与IS六门诊断-开发.patch

（本交付件自身的 size / mtime / MD5 由台账回合 DEV-105 正文登记——件内不自引自身 MD5，
  否则写入即改变自身摘要。）

$ md5sum scripts/sldev059_b_family_window_is.py data/sldev059/is_matrix_20261223_142651.* \
    虚拟团队/流转/patch-SL-DEV-059-B族事件窗口化候选因子构造与IS六门诊断-开发.patch
282e523b14dec746f28d8afebe671b4d  scripts/sldev059_b_family_window_is.py
6140567c6b1f3ae042df4d3c4bba65e5  data/sldev059/is_matrix_20261223_142651.csv
56fa85a3eec56b6ab8b37330132935f6  data/sldev059/is_matrix_20261223_142651.json
6894d2aec193a32f600dbc0b4f5ff8f6  虚拟团队/流转/patch-SL-DEV-059-B族事件窗口化候选因子构造与IS六门诊断-开发.patch
```

**patch 自检**（基线 `f0811ad` 独立 worktree 内实跑）：
```
$ git worktree add -q --detach /tmp/sl059wt f0811ad && cd /tmp/sl059wt
$ git apply --check 虚拟团队/流转/patch-SL-DEV-059-*.patch   → rc=0
$ git apply 虚拟团队/流转/patch-SL-DEV-059-*.patch            → 落盘
$ md5sum scripts/sldev059_b_family_window_is.py
282e523b14dec746f28d8afebe671b4d   （与工作区逐位一致）
$ wc -l scripts/sldev059_b_family_window_is.py → 447
$ .venv/bin/python -m py_compile scripts/sldev059_b_family_window_is.py → OK
```
patch 内容：**单文件 new-file**，1 个 hunk（`@@ -0,0 +1,447 @@`），零台账域（`grep -c '台账'` = 0）。

**复现命令**：
```
.venv/bin/python scripts/sldev059_b_family_window_is.py --out-dir data/sldev059
# 实测耗时 174.5s；输出 data/sldev059/is_matrix_<ts>.json|csv（不进 git）
```

**sldev057 未改动证据**：`md5sum scripts/sldev057_pead_margin_is.py` = `476cd4f0c650d5ecf3496fb3bd2c7e33`（与 SL-DEV-057 交付件所载一致）。

**关键行号定位**（供 R11 抽查）：
- 龙虎榜 as_of 入窗：`scripts/sldev059_b_family_window_is.py` `load_carriers()` / `build_cross_sections()` 的 `_win(lhb, code, start, reb)` 段
- 分母去重：`build_cross_sections()` 的 `by_day` 聚合段
- 六门调用：`main()` 的 `s57.evaluate_factor(...)` 三处（主口径 / included / exclude_anom）
- 重叠诊断：`overlap_diag()`

---

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 脚本 | `ls -la scripts/sldev059_b_family_window_is.py` | 447 行，new-file，py_compile OK | `scripts/sldev059_b_family_window_is.py` | 2026-12-23 14:22 | 20173 | `282e523b14dec746f28d8afebe671b4d` |
| E2 实跑 | `.venv/bin/python scripts/sldev059_b_family_window_is.py --out-dir data/sldev059` | exit 0，174.5s，204/204 期，6 因子全部算出 | `data/sldev059/is_matrix_20261223_142651.json` | 2026-12-23 14:26 | 48621 | `56fa85a3eec56b6ab8b37330132935f6` |
| E3 矩阵 | `cat data/sldev059/is_matrix_20261223_142651.csv` | 6 行 × 26 列（IC/RankIC/ICIR/t/p/Bonf6/G1–G7/n/ρ1） | `data/sldev059/is_matrix_20261223_142651.csv` | 2026-12-23 14:26 | 2723 | `6140567c6b1f3ae042df4d3c4bba65e5` |
| E4 patch | `git apply --check` @ f0811ad worktree | rc=0；解出物 MD5 与工作区一致；447 行；py_compile OK | `虚拟团队/流转/patch-SL-DEV-059-B族事件窗口化候选因子构造与IS六门诊断-开发.patch` | 2026-12-23 14:28 | 20834 | `6894d2aec193a32f600dbc0b4f5ff8f6` |
| E5 零改动 | `md5sum scripts/sldev057_pead_margin_is.py` | `476cd4f0c650d5ecf3496fb3bd2c7e33`（与 057 交付件一致） | `scripts/sldev057_pead_margin_is.py` | 未变 | 34346 | `476cd4f0c650d5ecf3496fb3bd2c7e33` |

---

*开发（策略线）· 2026-12-23 · DEV-105 · SL-DEV-059 B 族窗口化 6 因子 IS 六门诊断（6/6 淘汰，未经新样本外验证）*

> **R7 更正注记（结案 · AR-132 · R11 SL-QA-139 Q-1 处置）**：交付正文 §1.3 与 §七.3 原写「2024 年 17,681 组 `net_buy_amt` 不一致」，经守门人粗评 C-1 与 R11 SL-QA-139 Q-1 独立同核，**该数为全历史口径**（`stock_lhb_detail` 全历史 `(code,as_of)` 组 17,681；2024 年按 as_of 实际 1,548 组）；`float_mktcap` 全历史不一致组 0。本注记与上方正文就地更正共同生效，更正落到错值所在行；定性结论「分子逐行求和、分母按 `(code,as_of)` 去重」不变。变更流水 AR-132 同批记录。
