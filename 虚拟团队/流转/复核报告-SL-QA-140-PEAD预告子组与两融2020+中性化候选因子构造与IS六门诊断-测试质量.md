# 复核报告：SL-QA-140 · SL-DEV-060 PEAD 预告子组与两融 2020+ 中性化候选因子构造 · R11 独立复核

> **单号**：SL-QA-140（#5049，策略线）｜**被复核单**：SL-DEV-060（#5048，索引「待复核」）
> **复核派单件**：`虚拟团队/流转/派单-SL-QA-140-…-R11-测试质量.md`（守门人 AR-133 预落盘；mtime 2026-12-23 16:15）
> **产出会话**：测试/质量（真独立 R11 会话，非守门人/PM/开发/架构代跑）
> **被复核件**：`交付-SL-DEV-060-…-开发.md`（33,209B / mtime 17:16）+ 脚本 `scripts/sldev060_pead_margin_neutral_is.py`（29,869B / 677 行 / 17:00，已入 git）+ 单文件 patch（30,802B）+ `data/sldev060/is_matrix_20261223_170024.{json,csv}`
> **守门人粗评**：`粗评-SL-DEV-060-…-守门人.md`（AR-134，PASS_WITH_CAVEAT C-1~C-5；其中 C-2 经本复核独立复现发现大小判断反转，见 §三/Q-2）
> **派单基线**：`ecd34c0`（AR-132 结案）｜**交付自述实跑 HEAD**：`ecd34c0`｜**本复核复跑 HEAD**：`ed4cdeb`（期间 PM 并发推进，文件域零交集；实测见复跑 JSON `meta.head_commit_at_run`）
> **复核性质**：纯文档 + 只读数据复核（不写库、不判 gate、不签字、不 commit/push、不消耗 R3）
> **总评**：**PASS_WITH_CAVEAT**（Q-1 交付把 `pead_s1_type_neu` 标「改造」但 G1/G2 双不过、派单无「改造」出口，应归「淘汰」，须 R7 更正 / Q-2 粗评 AR-134 的 C-2「不及累计 22 次阈值」系大小判断反转——实测 p=2.001e-3 **小于** α22=2.273e-3 实为通过，交付件「亦过」正确，粗评侧须更正 / Q-3 included=1 塌向 0.0046+2025 IC 转负为可迁移性观察项——均不阻断，无因子送验结论成立）
>
> **开工注记（纲领指纹）**：开工自检发现 `06-协议格式.md` 工作区有未提交改动（DS-DEV-357 D2 回执示例补充，mtime 17:23，PM/开发线），`VERSION.md` 指纹清单（登记 `57d27d6d…`）与文件实际哈希（`33312e9e…`）不一致——**属 Version.md 未同步更新的变更中文件**，已重读 00/01/05 及角色定义（均与登记一致）后开工；本报告所依据的 05-公共条款等文件未受影响。已按 AGENTS.md §〇 第 8 步报用户与 PM（不改文件）。

---

## §〇 三必答声明（R11 独立性）

| 必答 | 声明 |
|---|---|
| **数据口径声明** | 主库 `data/fusiontrader.db` 全程只读 URI `file:…?mode=ro&query_only=ON`（`journal_mode=wal`，故未用 immutable）；两融库 `file:data/store_sys_margin.db?mode=ro&immutable=1&query_only=ON`；universe 一律 `universe_snapshot_pit`（`research_universe_v1_pit`，204 期，756,951 行）；未写库、零快照、零回补。 |
| **指标来源声明** | 6 因子 IC / RankIC / ICIR / t / p / G1–G7 / Bonferroni(6) / 中性化 trajectory 全部来自本会话 `.venv/bin/python -I` 独立重跑 `/tmp/slqa140r/is_matrix_20261223_174303.csv`（MD5 与交付 `4af236c9…` **逐字节相等**）与只读探针；未采信交付/粗评自述。 |
| **未成交·未执行记录** | 本单 R3 路径 (b)：仅 IS 六门诊断，未跑 `--official`、未消耗 R3、无 OOS、无回测下单。`net`（G5）为「扣双边千三的近似净收益指标」，非成交或实盘收益。 |

---

## Evidence Matrix（§一 · E1–E6 · 七列）

> 报告 mtime 晚于派单件（16:15）与交付件（17:16）；复跑隔离 `/tmp/slqa140r/`，`data/sldev060/` 原产物未动（仍仅 170024 两件）。

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | 五件 MD5 核验：`md5sum` 交付件/脚本/patch/JSON/CSV | 交付件 `7bb48f45…`、脚本 `e4e107b5…`、patch `61e46c82…`、JSON `4366a747…`、CSV `4af236c9…` —— 与交付 §七逐字一致（注：脚本实测 **29,869B / 677 行**，粗评 AR-134 记「8,366B」系其笔误，非本单交付缺陷） | 仓库工作区五件 | 17:00 / 17:01 / 17:16 | 脚本 29,869B / JSON 340,508B / patch 30,802B | 见摘要 |
| E2 | patch 等价性：`git worktree add --detach /tmp/slqa140_wt ecd34c0` → `git apply --check` / `apply` / `apply -R --check` | 三态全 **rc=0**；apply 解出物 MD5 = `e4e107b5…`（= 工作区脚本）；单 new-file、patch 域仅 `scripts/`；验证后 worktree 已 `remove --force` 清理 | `/tmp/slqa140_wt/scripts/sldev060_pead_margin_neutral_is.py`（已清理） | 本次会话验证 | — | 解出物 `e4e107b5…` |
| E3 | 全量独立复跑：`.venv/bin/python -I scripts/sldev060_pead_margin_neutral_is.py --out-dir /tmp/slqa140r` | EXIT=0；`cmp` 与交付 CSV **字节相等**（rc=0，MD5 `4af236c9…`）；JSON 深层 diff 忽略 `generated_at`/`elapsed_s`/`head_commit_at_run` 后 **0 条差异** | `/tmp/slqa140r/is_matrix_20261223_174303.{csv,json}` + `rerun.log` | 17:43:03 | CSV 2,969B / JSON 340,508B | CSV `4af236c9…` / log `43e39e3b…` |
| E4 | 中性化独立重算：自实现 `neutralize_mine()`（winsorize 1/99→行业组<3 剔除→OLS 行业哑+log(circulating_mv)→z→n<30）vs 脚本 `neutralize()`，6 因子 × 3 截面（PEAD 2014/2024/2026、MARG 2021/2024/2026） | **18/18 组全部一致**：n_final 与样本集合逐项相等，最大差 ≤1.132e-14（1e-9 容差）；2014/2026 PEAD 期与脚本同为空集（2014 窗口薄截面 <30 剔除、2026 公告未入） | `/tmp/slqa140r/handcalc.txt` | 18:02:10 | 23 行 / 1,700B | `ff28a684…` |
| E5 | 六门+Bonf(6) 复算：按交付 §二 表列义从 CSV 独立复算门布尔 | 6 因子 IC/RankIC/ICIR/t 与交付表全部吻合；`pead_s1_type_neu` G1=False（0.02412<0.03）G2=False（0.2801<0.5）但 **Bonf6=True**（t 3.1560, p 2.001e-3 < 0.008333）；G6 全部 `pending`（有效期数 <186）→ 5 因子淘汰、type 淘汰（不送验） | `/tmp/slqa140r/gate_recompute.txt` | 17:45:28 | 11 行 / 1,317B | `3b7fefa3…` |
| E6 | 判定与边界复核：只读 SQL/JSON 对照 | 两融码前缀 `sh./sz.` 与主库一致（join 可达）；`sz.000001` caps 2015/2024/2026 三期 171.6B/183.6B/195.0B（**按各期 rb 取该期值，非当前快照**）；`pead_s1_type_neu` included=1 子样本 IC **+0.00459（t 0.5314，n=107）塌向 0**（JSON 直读，与交付 §六-2 一致）；行业非 PIT（快照 2026-12-06）交付件 §六-1 已如实登记 | 只读探针（无产物文件，探针命令见台账 QA 回合） | 本次会话验证 | — | — |

---

## §二 逐判据实测（派单 §一 七条）

### 判据 1 · 预注册合规 —— 成立
- **6 因子逐条 = 派单 §二**：脚本 `PREREG["factors"]` 与派单 §二 表逐项相等（yoy/type/recency × PEAD stage=1、buy_int/short_press/bal_mom × 2020+ margin，且 type 预告类型映射 预增/扭亏=2 … 预减/略减=−1 写死于 `forecast_type_score()`）；方向全部锁死（mg 两因子含口径说明「负向取反」），无方向歧义。
- **无窗口搜索 / 阈值择优 / 改方向**：`WIN_DAYS=30`、`BONF_M=6` 常量写死；脚本 argparse 仅 `--out-dir`，无 `--official`。
- **Bonferroni(m=6)**：`BONF_ALPHA=0.05/6=0.008333`；**累计 22 次仅报告不拦**（`bonferroni22_pass_report_only=True`，报告件单列 t=2.3259 临界阈值）符合派单要求。
- **R3 路径 (b)**：`meta.r3_path` 声明未跑 `--official`、未消耗 R3、未验证；试验计数 17–22、累计 22 次登记正确。

### 判据 2 · 中性化流程正确 —— 成立（18/18 手算对拍）
按派单 §三 逐环节核对脚本实现并独立重算：
1. **winsorize 1%/99%**：`np.percentile(v,1/99)` clip ✓（我实现同法，值完全一致）；
2. **行业组（sw_l1，NULL→UNKNOWN）样本<3 整组剔除**：`groups[cnt>=3]` 保留 ✓（含 UNKNOWN 计入组数）；
3. **OLS 残差**：`f ~ 行业哑变量 + log(circulating_mv)`，截距 + 30 行业哑（非截距基准）+ log(mv) 三列 ✓（我的哑变量构造方式与脚本等价，残差差 ≤1e-14）；
4. **z-score（ddof=1）**：✓；
5. **n<30 期无效**：`MIN_N=30` 前置与后置双守 ✓。
**抽 6 因子 × 3 截面手算对拍：18/18 组一致**（E4）。另核 cap_missing 处理：`circulating_mv` 该期 rb 无值/≤0 的票剔除（探针佐证 caps 为按 rb 日查询，14 批加载、期均 3,486 票）。

### 判据 3 · 窗口与数据源 —— 成立
- **PEAD 30 日 as_of 窗口**：`announce_date BETWEEN rb-29d AND rb`（TEXT 日期，`stage=1` 过滤），最新行规则（`change_pct` 空则取最新非空）✓。
- **两融 2020+ 回溯**：`margin_trade_dates` 限定 `[EVAL_MARGIN_START, EVAL_MARGIN_END]`；20 日/5 日两融日均值；`rzye>0` 过滤；有效日不足（<10 / <3）置空 ✓。
- **join 格式**：两融码 `sh./sz.` 前缀与主库名册一致（探针）✓。
- **`circulating_mv` 该期值**：`load_caps` 按 `rebalance_date` 批查、`WHERE trade_date=?` 取该期 rb 值（探针：sz.000001 三期 171.6B/183.6B/195.0B 随 rb 变化）✓。
- **有效覆盖**：PEAD 三因子 204 期 raw 全周期可构造；两融因子 2020+ 共 80 期 raw 可用（2026-09 后薄覆盖期不评估，符合派单 §一-3）。

### 判据 4 · 独立复跑 —— 成立
CSV `cmp` **字节相等**（MD5 `4af236c9…`）；JSON 深层 diff 忽略运行态（`generated_at`/`elapsed_s`/`head_commit_at_run`）**0 条差异**（E3）。

### 判据 5 · 零写库与禁改 —— 成立
- 脚本仅读 `universe_snapshot_pit`/`stock_pead_factor`/`daily_market_cap`/`stock_industry` + 两融库 `sys_margin_stock_daily_hist`；无 INSERT/UPDATE/DELETE/CREATE/to_sql/`.commit()`；无 `--official`。
- **禁改文件未动**：`sldev057…py` MD5 `476cd4f0…`、`sldev059…py` MD5 `282e523b…` 与 AR-132 结案记录一致。
- **mtime 未变**：主库/两融库 mtime 未变（复跑前后 `db_before==db_after` 统计一致）。

### 判据 6 · 行业快照前视处置 —— 成立（已如实登记）
`stock_industry` 为当前快照（`MAX(snapshot_date)=2026-12-06`，非 PIT）。交付件 **§六-1 已如实登记为口径局限**：「行业分类为当前快照，非 PIT：`stock_industry` 取 MAX(snapshot_date)=2026-12-06，中性化使用『今天的行业归属』作用于 2010–2026 全历史，存在行业换牌回填的前视」——**登记如实，不判 CAVEAT**。

### 判据 7 · 结论边界 —— 成立（但交付标注「改造」不属派单认可出口，登记 Q-1）
- **六门 + Bonf(6) 逐条可推**（E5）：IC/RankIC/ICIR/t/p/门布尔全部与交付表一致。
- **G6 pending 处置**：6 因子有效期数（yoy 145 / type·recency 127 / margin 80）均 <186 → 全 `pending`；交付件明确「结构性 pending 而非统计不达标」双口径登记，处置合规。
- **5 因子淘汰可推**：方向锁死 + G1/G2 不过（`mg_buy_int` IC −0.0186、`mg_bal_mom` −0.0065 与预注册「+」相反，直接淘汰、禁翻转）✓。
- **`pead_s1_type_neu` 交付标注「改造」，但按门判据应判「淘汰」**：实测 G1（IC 0.02412<0.03、RankIC 0.01143<0.03）与 G2（ICIR 0.2801<0.5）**双不通过**，G6 pending；派单门判据未定义「改造」为出口 → 该因子不可送验，应归「淘汰」。此为标注口径问题，不改变「无因子送验」的结论，登记 Q-1（源自 AR-134 C-1，须结案时以 R7 更正）。
- **t 膨胀 0.8793~1.1651** 诊断列明；type 的 Bonf6 为临界通过（按 1.1651 折减 t=2.7088、p=0.008039 仍 <α 但余量约 4%），交付件 §三-4 已点明「不应被读作稳健的统计显著」。

---

## §三 同核守门人粗评 AR-134 C-1~C-5（未照抄，独立复现）

| 粗评项 | AR-134 主张 | 本复核独立实测 | 判定 |
|---|---|---|---|
| **C-1（改造口径非法，须纠正）** | type_neu 标「改造」但 G1/G2 双不过 → 应判淘汰，「改造」非派单认可出口 | 实测 G1（IC 0.02412<0.03 且 RankIC 0.01143<0.03）、G2（ICIR 0.2801<0.5）双 False；派单 §二/§三 未定义「改造」出口 | **成立**（Q-1）：交付件 §〇/§二表「改造」应改「淘汰」+ R7 更正；不阻断 |
| **C-2（累计 22 次保守阈值推翻）** | type_neu p=2.001e-3 通过 bonf6 但「不及」累计 22 次 α=2.273e-3 → 保守口径下亦淘汰 | 只读 JSON：p=**2.00108e-3** < α22=**2.27273e-3**（=0.05/22），`bonferroni22_pass_report_only=**True**` → **p<α22 即通过**。粗评「不及 α22」系**大小判断反转**（把 2.001e-3 误读为大于 2.273e-3） | **粗评 C-2 本身错误**：交付件「对累计 22 次保守阈值 α=2.273e-3 亦过」正确；登记 Q-2（粗评侧更正，不影响交付） |
| **C-3（included=1 可迁移性风险）** | included=1 子样本 IC 归零（+0.00459/t 0.53），2025 年 IC 转负 −0.0668 → 可迁移性差，观察项 | JSON 直读：included_only IC **+0.0046/t 0.5314/n=107**（复现）；`yearly.2025.ic_mean=**−0.0668**`（n=5，复现） | **成立**（Q-3 观察项，不影响淘汰） |
| **C-4（G6 全 pending）** | 6 因子有效期数 <186（PEAD 126~127；两融 80）→ G6 全 pending | JSON：valid_periods yoy 145 / type·recency 127 / margin 80；`G6_IC_decay=pending` | **成立**（已知悉，不影响 G1/G2 决定的淘汰） |
| **C-5（行业快照非 PIT）** | `stock_industry.sw_l1` 快照 2026-12-06 属分类前视，交付件需如实说明 | 交付件 §六-1 已如实登记（见判据 6） | **成立**（已登记，不判 CAVEAT） |

---

## §四 遗留项（均不阻断；转结案评审处置）

- **Q-1（交付标注「改造」→ 应「淘汰」，源自 AR-134 C-1，本复核确认）**：`pead_s1_type_neu` G1（IC/RankIC 均<0.03）与 G2（ICIR 0.2801<0.5）双不通过、G6 pending，派单门判据未定义「改造」出口，应归「淘汰」。**建议**：结案时以 R7 注记将交付件 §〇/§二表「改造」更正为「淘汰（临界通过 Bonf6 但核心门未过）」；不改变「无因子送验」结论。
- **Q-2（粗评 C-2 大小判断反转，本复核纠正）**：AR-134 C-2 称 type_neu「不及累计 22 次 α=2.273e-3」不实——实测 p=2.001e-3 **小于** α22=2.273e-3，`bonferroni22_pass=True`，故交付件「亦过」正确。**建议**：粗评侧以 R7 更正该句（「不及」→「亦过，但 Bonf6 仅临界通过」）；不影响任何淘汰/送验判定。
- **Q-3（included=1 可迁移性，观察项，源自 AR-134 C-3）**：type_neu 的 Bonf6 边际显著性来自 PIT 名册 `included=0` 不可交易标的（included=1 塌至 +0.0046/t 0.53）+ 2025 IC −0.0668，原始信号可迁移性差；因 G1/G2 已不过，不影响淘汰。
- **Q-4（C 族资金流不可立，源自派单 §一-1）**：`stock_l4_fund_flow_eastmoney` 仅 155 交易日、对齐后 8 期，违反 AR-038 ≥60 期门槛，本单不采用——交付件 §一已登记「本单不采用」，无须补。

---

## §五 边界与越权声明

- 全程只读：主库 `mode=ro&query_only=ON`、两融库 `mode=ro&immutable=1&query_only=ON`；Python 一律 `.venv/bin/python -I`。
- 零写库、零代码改动、零 commit/push、零 `--official`、零 R3 消耗；未改索引状态列、未判 gate、未签字、未碰 SL-* 判定。
- 复跑产物隔离 `/tmp/slqa140r/`；`data/sldev060/` 原产物未动；临时 worktree `/tmp/slqa140_wt` 用后 `git worktree remove --force` 清理。

---

*测试/质量（真独立 R11 会话）· 2026-12-23 · SL-QA-140 · R11 独立复核 SL-DEV-060（PEAD 预告子组与两融 2020+ 中性化候选因子）· PASS_WITH_CAVEAT*