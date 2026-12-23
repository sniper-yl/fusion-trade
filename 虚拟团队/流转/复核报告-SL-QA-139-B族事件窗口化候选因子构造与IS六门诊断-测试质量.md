# 复核报告：SL-QA-139 · SL-DEV-059 B 族事件窗口化候选因子构造与 IS 六门诊断 · R11 独立复核

> **单号**：SL-QA-139（#5047，策略线）｜**被复核单**：SL-DEV-059（#5046，索引「待复核」）
> **复核派单件**：`虚拟团队/流转/派单-SL-QA-139-B族事件窗口化候选因子构造与IS六门诊断-R11-测试质量.md`（守门人 AR-130 预落盘；mtime 2026-12-23 10:40:39）
> **产出会话**：测试/质量（真独立 R11 会话，非守门人/PM/开发/架构代跑）
> **被复核件（重做版）**：`交付-SL-DEV-059-…-开发.md`（21,731B / mtime 14:32:34）+ `scripts/sldev059_b_family_window_is.py`（447 行 / 14:22:29，git 已跟踪 `071274d`）+ `patch-SL-DEV-059-…-开发.patch`（20,834B）+ `data/sldev059/is_matrix_20261223_142651.{json,csv}`
> **守门人粗评**：`粗评-SL-DEV-059-…-守门人.md`（AR-131，PASS_WITH_CAVEAT C-1~C-4）——其中 C-1~C-3 数字口径本复核独立同核，未照抄
> **派单基线**：`f0811ad`｜**交付自述实跑 HEAD**：`08267e8`｜**本复核复跑 HEAD**：`9110f6f`（期间 PM/守门人并发推进，文件域零交集）
> **复核性质**：纯文档 + 只读数据复核（不写库、不改码、不判 gate、不签字、不 commit/push、不消耗 R3）
> **总评**：**PASS_WITH_CAVEAT**（Q-1 数字口径错标延续 / Q-2 粗评 C-2·C-3 失标 / Q-3 G7 相关性口径观察，均不阻断）——交付可复现、预注册合规、30 日 as-of 窗口与 PIT 正确、零写库、门判定与统计量独立复现一致

---

## §〇 三必答声明（R11 独立性）

| 必答 | 声明 |
|---|---|
| **独立产出** | 本报告由测试/质量角色独立会话产出，未采信开发交付自述、未采信守门人粗评（AR-131 PASS_WITH_CAVEAT）作为判定依据；所有数字均以本会话只读探针 / 独立全量复跑重算。 |
| **数据口径声明** | 主库 `data/fusiontrader.db` 全程只读 URI `file:...?mode=ro&query_only=ON`（实测 `journal_mode=wal`，故未用 `immutable`）；carrier 表 `stock_dzjy_detail`/`stock_lhb_detail`/`stock_limit_up` 原样读；universe 一律 `universe_snapshot_pit`（`research_universe_v1_pit`，204 期，756,951 行）；未写库、未快照、未回补。 |
| **指标来源声明** | 六因子 IC / RankIC / ICIR / t / p / G1–G7 / Bonferroni(6) 全部来自 `.venv/bin/python -I` 独立全量复跑产物 `/tmp/slqa139r/is_matrix_20261223_152356.csv`（CSV 与交付 `6140567c…` **逐字节相等**）；C-1 计数来自本会话对 `stock_lhb_detail` 的只读 SQL 探针；非转述交付件自述数字。 |
| **未成交·未执行记录** | 本单 R3 路径 (b)：仅 IS 六门诊断，未跑 `--official`、未消耗 R3、无 OOS、无回测下单、无任何成交/委托记录。交付件 `net`（G5）系「扣双边千三后的近似净收益指标」，非成交或实盘收益。 |

---

## Evidence Matrix（§一 · E1–E5 · 七列）

> 报告 mtime 晚于派单件（10:40:39）与交付件（14:32:34）；复跑隔离在 `/tmp/slqa139r/`，`data/sldev059/` 原产物未被改动（仍仅 `is_matrix_20261223_142651.{csv,json}`）。E 项列只写裸标签（E1–E5），说明并入输出摘要列。

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `md5sum 脚本/CSV/JSON/patch/sldev057`（五件 MD5 核验） | 脚本 `282e523b…`、CSV `6140567c…`、JSON `56fa85a3…`、patch `6894d2ae…`、sldev057 `476cd4f0…` —— 与交付 §七/粗评逐字一致 | 仓库工作区四件 + `scripts/sldev057_pead_margin_is.py` | 14:22 / 14:26 / 14:28 | 21,821B 交付 / 20,834B patch | 见摘要 |
| E2 | `git worktree add --detach /tmp/slqa139_wt f0811ad` → `git apply --check` / `apply` / `apply -R --check`（patch 等价性） | check **rc=0**；apply rc=0 且解出物 MD5 = `282e523b…`（= 工作区脚本）；reverse rc=0；单 new-file、447 行、无 `^+@@` 坏行、patch 域仅 `scripts/` | `/tmp/slqa139_wt/scripts/sldev059_b_family_window_is.py` | 15:1x | — | 解出物 `282e523b…` |
| E3 | `.venv/bin/python -I scripts/sldev059_b_family_window_is.py --out-dir /tmp/slqa139r`（全量独立复跑） | EXIT=0；`cmp` 与交付 CSV **字节相等**（rc=0，MD5 `6140567c…`）；JSON 深层 diff 忽略 `generated_at`/`elapsed_s`/`head_commit_at_run` 后 **0 条差异** | `/tmp/slqa139r/is_matrix_20261223_152356.csv` | 15:23:56 | CSV 2,723B / log 2,123B | CSV `6140567c…` / log `0ac76573…` |
| E4 | 自实现 `win()/hand()` 重建三因子比对 `build_cross_sections`；`evaluate_factor` 门布尔独立复算（≥3 因子手算 + 门复算） | 36/36 个 (期,票) 单元格因子值一致（1e-9）；6 因子 G1/G2/G3/G4/Bonferroni(6) 独立复算 **全部 = CSV 存储布尔** | `/tmp/slqa139r/handcalc.txt` | 15:36:55 | 5 行 / 10 行 | handcalc `f0129e99…` / gate `0f05aab2…` |
| E5 | 只读 SQL `stock_lhb_detail` 计数；`grep` 写语句/禁用表/official；`stat` mtime（C-1 探针 + 零写库） | 2024 rows 18,666(trade_date)/18,668(as_of)、groups 15,869/15,871；net_buy 不一致组 全历史 17,681 / 2024 实 1,548；float_mktcap 不一致 0；SELECT 源仅三 carrier 表；sldev059 mtime 14:22 早于 JSON 14:26、主库 mtime 12-22 未变 | `/tmp/slqa139r/c1_probes.txt` | 15:36:29 | 4 行 / 5 行 | c1 `6768f30e…` / c2c3 `caf8789d…` |

---

## §二 逐判据实测（派单 §一 六条）

### 判据 1 · 预注册合规 —— 成立
- **6 因子逐条 = 派单 §二**：脚本 `PREREG["factors"]` 六项 `name/carrier/window_field/definition` 与派单 §二 表逐字相等（dzjy_disc=Σ(deal_amount·premium_rate)/Σdeal_amount、dzjy_amt_mv=Σamount_to_mv、lhb_net=Σnet_buy_amt/Σfloat_mktcap(去重)、lhb_freq=去重天数、zt_first=count(lianban=1)、zt_height=max(lianban)）。
- **无窗口搜索 / 阈值择优**：`WIN_DAYS=30` 常量写死、`BONF_M=6` 写死；无 `for win in range` 扫窗、无多阈值。脚本 argparse 仅 `--out-dir`，**不存在 `--official` 选项**（R3 无法经此消耗）。
- **Bonferroni(m=6)**：`BONF_ALPHA=0.05/6=0.008333`，与 057 的 m=9 分列（JSON 同时保留 `bonferroni9_pass` 原值对照，符合 R3 原值对照要求）。
- **R3 路径 (b)**：JSON `meta.r3_path` 声明「未跑 --official、未消耗 R3、未经新样本外验证」；全部结论标注「未经新样本外验证」。

### 判据 2 · 30 日 as-of 窗口与 PIT —— 成立
- **窗口 `BETWEEN rb-29d AND rb`**：`start=(rb-29d).isoformat()`，`_win()` 以 `bisect_left/bisect_right` 取 per-code 排序序列的**闭区间** `[start, rb]`（含 rb 当日）。
- **龙虎榜一律 `as_of` 入窗（禁 trade_date）**：`load_carriers()` 对 `stock_lhb_detail` 只 `SELECT code, as_of, net_buy_amt, float_mktcap`，且 `WHERE as_of IS NOT NULL` —— **SQL 层即不含 trade_date**，无 T+1 前视。
- **大宗 / 涨停 `trade_date ≤ rb`**：dzjy / zt 均 `SELECT … trade_date … WHERE trade_date IS NOT NULL`，经 `_win(…, start, reb)` 上界即 rb。
- **universe 一律 PIT**：`s57.load_universe`（`research_universe_v1_pit` / `universe_snapshot_pit` 全名册）；`included=1` 仅作敏感性 `load_universe_included`；**未引用 `universe_snapshot`**（脚本仅两处 `universe_snapshot` 字样均在注释/说明，实测主口径走 PIT）。

### 判据 3 · 六因子独立重算 —— 成立
- **全量独立复跑**（E3）：CSV 逐字节相等（MD5 `6140567c…`）、JSON 深层 diff（忽略运行态）0 条 —— 六因子 IC/RankIC/ICIR/t/p 与全部门布尔完全复现。
- **≥3 因子手算抽核**（E4）：自实现窗口/因子逻辑，`dzjy_disc_30d` / `lhb_net_mv_30d` / `zt_height_30d` 三因子 × 3 期（2010-06-30 / 2017-07-31 / 2026-08-31）× 各 4 票 = 36 个 (期,票) 单元格，因子值与脚本 `build_cross_sections` 一致 **36/36（<1e-9）**。
- **门判定 + Bonferroni(6) 复算**（E4）：G1(ic&rankic≥0.03)/G2(icir>0.5)/G3(|t|≥2)/G4(valid≥2)/Bonf(p<0.008333) 独立复算，6 因子**全部与 CSV 存储布尔一致**（`gate_recompute.txt`：6 行 ALL-MATCH）。
- **zt_height 伪强判定复核**：IC=+0.0337、RankIC=−0.0046（**符号相反** → G1 不达标）、ICIR=0.2777（G2 不过）、G6 decay=−1.0（有效期数 204≥186 不标 pending 但 decay 负）、pre-2020 IC=+0.0600(t=4.855) vs 2020+ t=−0.419（**衰减转负**）、`included=1` 敏感性 IC 塌至 +0.0039（E4/JSON）→ 唯一过 Bonferroni(6)（p=1.013e-4）仍判**极值（连板高度 max）驱动伪强信号、不送验**，判定链合理，采信。

### 判据 4 · 窗口重叠 / 分段 / 敏感性真实性 —— 成立
- **窗口重叠 t 膨胀**（JSON `overlap`）：max = zt_height `t_inflation=1.1141`（ρ1=0.1077），其余 0.927~1.069 → 与交付 §三「ρ1 最高 +0.108、t 膨胀 ≤1.114」一致；t 膨胀未显著虚增结论。
- **pre-2020 / 2020+ 分段**（JSON `segment`）：zt_height pre2020 `ic_mean=0.05995 / t=4.8549`、y2020p `t=−0.419`，与交付 §六 表逐项相等。
- **adj 跳变敏感性**（JSON `sensitivity.exclude_adj_jump`）：zt_height exclude_adj IC=0.033668 vs main 0.0337（Δ<0.0003）；`included_only` dzjy_disc=0.00077≈+0.0008、dzjy_amt=0.00241≈+0.0024、zt_height=0.003866≈+0.0039 —— 与交付 §六「剔除跳变后 IC 几乎不变 / included 塌向 0」逐值相等。
- **2026-11-02 adj_factor 15 码异常**：本单 carrier 与 adj 跳变打标口径与 057 一致（`adj_jump_fwd_window=1804` 全局 / 分因子 233·238·320），未新增第三套复权口径。

### 判据 5 · 零写库与禁改 —— 成立
- **零写库**：脚本 `SELECT` 源仅三 carrier 表（166/170/174 行）+ `query_only` URI；无 `INSERT/UPDATE/DELETE/CREATE/to_sql/executemany/.commit()` 真实语句（匹配到的均为 docstring 内「禁…」说明）。
- **禁用表零引用**：`stock_lianban` / `stock_dzjy_factor` / 龙虎榜席位 / `is_st` 仅出现在注释「禁…」句（14/86 行），无任何 SQL 引用。
- **未改 sldev057**：`scripts/sldev057_pead_margin_is.py` MD5 `476cd4f0c650d5ecf3496fb3bd2c7e33`（与交付 §九 / 粗评一致，一行未改）。
- **mtime 链**：主库 `data/fusiontrader.db` mtime 2026-12-22 23:32（未变）；sldev059 脚本 14:22:29 早于其产物 JSON 14:26:51（先生成脚本再跑，无事后回改）。

### 判据 6 · patch 与 MD5 —— 成立
- 五件 MD5 逐字核验一致（E1）；patch 在基线 `f0811ad` 干净 worktree `apply --check`/`apply`/`apply -R --check` 三态全 rc=0，解出物 = 工作区脚本（E2）；patch 域仅 `scripts/`，不含台账/索引域。

---

## §三 同核守门人粗评 AR-131 C-1~C-3（未照抄，独立复现）

| 粗评项 | AR-131 主张 | 本复核独立实测 | 判定 |
|---|---|---|---|
| **C-1（§1.3/§七.3 数字口径错标）** | 「2024 年 18,666 行 / 15,869 组」系按 `trade_date`（按 `as_of` 应为 18,668/15,871）；「2024 年 17,681 组」实为**全历史**值（2024 实 1,548） | 只读 SQL：2024 rows `18666`(trade_date)/`18668`(as_of)、groups `15869`/`15871`、组内 `net_buy_amt` 不一致 `(code,as_of)` 组数 **全历史 17,681 / 2024 实 1,548**、`float_mktcap` 不一致 **0** —— 四个数字**全部精确复现**。且重做交付件 line 45/164 确将 17,681 标为「2024 年」 | **C-1 成立**：定性口径（分子逐行求和、分母按 (code,as_of) 去重，float_mktcap 全一致去重无歧义）经脚本实读成立；数字口径错标在重做件仍存在（17,681 误标 2024 年），不改变 6/6 淘汰判定，登记为 Q-1 |
| **C-2（§七.2 样本量口径混用）** | 「§七.2 dzjy 中位 369/最薄 39 与 §二注(JSON 366.5/38) 不符；lhb 中位 507 与 JSON 444 不符」 | 全文件逐数字检索：重做交付件中 `366`/`507`/`444` **各 0 次命中**；重做件 §七.2 用 `period_n` 的 369/39（=JSON `period_n.median=369.0/min=39`），全文无与 366.5/38（另一指标 `sample_median_n`/`min_period_n`）并列混用之笔 | **C-2 对重做件失效**：所引 366.5/507/444 系**首轮被拒交付**旧数字，重做件已统一为 period_n 口径，无 §二 vs §七 冲突；登记为 Q-2（粗评侧 stale caveat） |
| **C-3（§七.1 分母笔误）** | 「占 35,365 的 5.1% 中 35,365 在 JSON 无对应（实测 no_bar_at_reb=35,160）」 | 全文件检索：重做交付件 `35,365`/`35365`/`5.1` **各 0 次命中**；重做件 §七.1（line 162）已正确写 `no_bar_at_reb=35160`，与 JSON 相等 | **C-3 对重做件失效**：所引 35,365/5.1% 系首轮旧数字，重做件已更正为 35,160；登记为 Q-2 |
| **C-4（结论边界）** | 6/6 淘汰、零候选送验；zt_height 唯一过 Bonf(6) 亦判伪信号 | 判据 3/4 独立复现（6/6 passed=False、zt_height Bonf6=T 但 G1/G2/G6 全不过） | 成立，采信 |

---

## §四 遗留 CAVEAT（均不阻断，转开发/守门人结案时处置）

- **Q-1（数字口径错标延续，源自 AR-131 C-1，已独立复现）**：重做交付件 §1.3 脚注（line 45）与 §七.3（line 164）仍写「**2024 年** 17,681 组 `count(DISTINCT net_buy_amt)>1`」——实测 17,681 为**全历史**组数，2024 年（按 as_of）实际仅 **1,548** 组；`float_mktcap` 全历史组内不一致数为 **0**（故分母去重取 max 无歧义）。不影响分母去重口径的正确性，也不影响 6/6 淘汰判定，但后续任何引用该组数须按「全历史 17,681 / 2024 年 1,548」正确口径。**建议**：结案时以 R7 注记在交付件同件更正该标注，不改结论、不删原文。
- **Q-2（粗评 C-2/C-3 对重做件失效·流程提醒）**：守门人粗评 AR-131 的 C-2（366.5/38、507、444）与 C-3（35,365、5.1%）所引数字**在重做交付件中均不存在**——重做件已统一使用 `period_n` 口径（369/39）与正确的 `no_bar_at_reb=35160`，二者与 JSON 一致。C-2/C-3 描述的是首轮被拒交付的旧数字。**建议**：结案评审勿据 C-2/C-3 要求开发再改（标的已不存在）；仅 C-1（Q-1）为对重做件仍然成立的有效 caveat。此为粗评引用旧件数字的流程瑕疵，不影响交付判定。
- **Q-3（G7 相关性口径观察，非缺陷）**：全部 6 因子 `corr_max_abs=None` → G7_corr 默认放行（`corr_ok=True`）。即本轮 IS 诊断**未真正检验 B 族因子与既有因子池的正交性**；因 6 因子 G1/G2 已全不过、结论为淘汰，G7 未生效不改变结论。**建议**：若未来有 B 族候选过 G1/G2/G3 送验，须补做与既有池的截面相关性对标后再判 G7。

---

## §五 边界与越权声明

- 全程只读：主库 `mode=ro&query_only=ON`（`journal_mode=wal` 故未用 immutable）、carrier 表只读 SELECT；Python 一律 `.venv/bin/python -I`。
- 零写库、零代码改动、零 commit/push、零 `--official`、零 R3 消耗；未改索引状态列、未判 gate、未签字、未碰 SL-* 判定、未改 `sldev057`。
- 复跑产物隔离于 `/tmp/slqa139r/`，`data/sldev059/` 原产物（14:26 生成的 csv/json）未被改动；结案同批应删除该临时目录。
- patch 验证在 `/tmp/slqa139_wt` 分离 worktree 完成，验证后应 `git worktree remove --force` 清理。

---

## §六 总评

**SL-DEV-059 重做交付：PASS_WITH_CAVEAT。** 重做件已消除首轮假交付的四项失效（占位 MD5 / 错 patch / 退化 JSON / UNTRACKED 脚本）：五件 MD5 逐字核验一致、patch 基线 `f0811ad` 三态全 rc=0、脚本已入 git（`071274d`）；全量独立复跑 CSV 逐字节相等、JSON 深层 0 diff；≥3 因子手算 36/36 单元格一致、六门 + Bonferroni(6) 独立复算与 CSV 全等；预注册合规（6 因子 / 无窗口搜索 / Bonferroni m=6 / R3 路径 (b)）；30 日 as-of 窗口与 PIT 正确（龙虎榜仅 `as_of` 入窗、大宗涨停 `trade_date≤rb`、universe 走 PIT）；零写库、禁用表零引用、sldev057 未改。**结论可靠：B 族 30 日 as-of 窗口化 6 预注册候选 IS 六门 6/6 全部淘汰、零候选送验；唯一过 Bonferroni(6) 的 `zt_height_30d` 因 RankIC 符号翻转 + 2020+ 转负 + included 塌向 0 判为极值驱动伪强信号，不予送验。** 遗留 Q-1（17,681 仍标 2024 年，应 R7 更正为全历史/2024=1,548）不阻断；Q-2 提示粗评 C-2/C-3 对重做件已失效、结案勿据以再改；Q-3 为 G7 正交性未检验的观察项（不影响淘汰结论）。

*测试/质量（真独立会话） · 2026-12-23 · SL-QA-139 · R11 独立复核 SL-DEV-059（B 族事件窗口化候选因子·重做交付）· PASS_WITH_CAVEAT*
