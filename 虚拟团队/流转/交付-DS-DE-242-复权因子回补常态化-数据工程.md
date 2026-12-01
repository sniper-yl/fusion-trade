# 交付：DS-DE-242 · 复权因子回补落地与常态化（11-30 止血复核 + 12-01 全 NULL 回补 + 日更机制）

> **单号**：DS-DE-242　**索引**：#502　**派单**：PM-809
> **承接角色**：数据工程　**台账回合**：**DE-248**（DE-242 已被 DS-DE-240 补漏轮占用；DE-243 已被 DS-DE-243 单备案；DE-244~247 已用，落盘前 grep `^## 回合 DE-248`=0 自证）
> **完成时间**：2026-12-01 23:45（Asia/Shanghai）
> **性质**：写库（红线单，须 R11 独立复核）
> **取证**：`data/dsde242/`（不入 git）
> **回补入口**：`scripts/dsde242_adjfactor_daily.py`（常态化日更）＋复用 `scripts/dsde200_backfill_adjfactor_routeA.py`（路线A 六步写库）

---

## 〇、结论摘要（先行）

| 指标 | 目标 | 实测 | 判定 |
|---|---|---|---|
| 11-30 `adj_factor` NULL | ≤6 | **6**（回补前已由 SL-DE-132/DE-244 落至 6，本单独立复验） | ✅ |
| 11-26 / 11-27 NULL | ≤6 | **6 / 6**（同上，本单复验一致） | ✅ |
| **12-01（本单新回补）NULL** | 不再全 NULL | **5216 → 6**（写入 5210 行，未知 NULL=0） | ✅ |
| 10 票独立对拍 | 逐位一致、无第三套口径 | **10/10 rel=0.0**（含 6 只当日除权、2 只未来事件、2 只零事件） | ✅ |
| 幂等（N3） | 重跑 0 变更 | 日更入口重跑直接空跑退出；11-30/12-01 逐行 md5 前后完全一致 | ✅ |
| 写库范围指纹 | 仅 stock_daily | `changed=['stock_daily']`、`unexpected=[]`、`prev_days_unchanged=True` | ✅ |
| N1 宁缺不造 | 无因子/锚点缺失保持 NULL | 270 只全历史无因子 + 6 只锚点缺失票，回补后仍 NULL，零填充 | ✅ |
| N2 前视防护 | 未来事件不进入当日因子 | 18 只未来事件票，12-01 因子 == 11-30 因子，违反 0 | ✅ |
| N4 postclose 解锁 | 不再 empty_universe，30+30 | universe **1/2731 → 2722/2731**；新批 `S3-20261201234452` **30 选股 + 30 信号** | ✅ |
| 常态机制 | 日更入口 + 进链/timer | `dsde242_adjfactor_daily.py` + 独立 systemd timer 20:10（见 §二） | ✅ |

**一句话**：11-30 缺口已由并行单落平（本单复验 6），本单核心交付是**把 12-01 当晚新刷出的 5216 行全 NULL 回补到 6**，并把「每晚 20:00 dsde155 刷入新日全 NULL」这一结构性复发用**幂等日更入口 + 20:10 独立 timer**根治；四类负向用例全过。

---

## 一、事实澄清与偏差登记（先说清楚，避免误读）

1. **11-30 非本单首次回补**。台账 DE-244（SL-DE-132 返工）已记载「11-30 NULL 5221→6」。本单 RO 直读实测 11-30 = 非空 5215 + NULL 6，与之一致；本单**只独立复验、不重复认领**，并把精力放在机制与当晚新缺口。
2. **12-01 是今晚 dsde155 20:00 刷入的新全 NULL 日**，正是派单点名的「结构性节奏」。本单 23:36 用日更入口完成回补（5210 行）。
3. **台账回合号**：派单 §五写「DE-242」，但 DE-242 已被 DS-DE-240 补漏轮占用（PM-811 台账备案）、DE-243 被 DS-DE-243 单备案，故按段内最大 DE-247 +1 取 **DE-248**。

---

## 二、R-2 机制常态化（本单核心）

### 2.1 日更入口：`scripts/dsde242_adjfactor_daily.py`

- 窗口推导：`anchor = MAX(trade_date) WHERE adj_factor IS NOT NULL`；`start = anchor 的下一自然日`；`end = MAX(trade_date)`。
  回补区间即 `(anchor, end]`，单次补齐「新交易日全 NULL + 历史零星遗留」。
- 计算与写库**全部复用** `dsde200_backfill_adjfactor_routeA.py`（路线A gbbq 单源、AD-012 公式、六步写库、R1/R2/R4 守卫），**不引入任何第三套口径**。

**本次修复的两个真实缺陷（此前两次常态跑 0 行的根因，`data/dsde242/daily_20261201_134353.log`、`…_201511.log` 可验）：**

| # | 缺陷 | 根因 | 修复 |
|---|---|---|---|
| 1 | 复用 `data/dsde200/checkpoint.json` 的 `done_main`（5221），次日全被判「已完成」`continue` → **零写入** | routeA 仅在 `--db` 非生产库时才改道 checkpoint | 入口固定传 `--ignore-checkpoint` + 新增 `--ckpt-path data/dsde242/checkpoint.json`，与 dsde200 历史续算状态彻底隔离 |
| 2 | 锚点日取「start 的前一**自然日**」，遇周五/周一错位（11-30 的 start-1 落在周日 11-29 → 锚点 0 只 → 全票零写） | 入口原用 `next_calendar_day(anchor)` 得 start=周一 | 改 `start = anchor + 1 自然日`，使 routeA 的 start-1 恒等于 anchor 交易日（周末/节假日同样成立） |

> routeA 仅新增可选参数 `--ckpt-path`（不传时行为与旧版完全一致），公式、锚点续算、六步写库**零改动**。

### 2.2 进链方式：选 **b) 独立 timer 20:10**（并说明为何不选推荐的 a）

- 已安装 `fusiontrader-dsde242-adjfactor.service/.timer`（单元文件见 `data/dsde242/systemd_units/`），`systemctl list-timers` 实测**已生效**：本日 20:10 已触发，下次 **12-02 20:10**。
- 时序：`dsde155 20:00（写日线全 NULL）→ 本 timer 20:10（回补 adj）→ postclose 20:30（选股）→ daily-chain 20:40`。
- **不选 a 的理由（可核验）**：daily-chain 20:40 晚于 postclose 20:30，若把回补作为链内 step，当日 postclose 仍会先于回补执行 → N4 当日无法解锁、12-02 仍 empty_universe。20:10 独立 timer 才能「当日回补当日生效」。
- **与 DS-DE-241 衔接**：本单只用 1 个 timer，未并入 daily_chain.yaml，**不与 241 的链编排冲突、无新旧并行**（241 挂 20:40，本单 20:10，职责不同）。

### 2.3 S4 体检单监控口径（交付件写明）

链跑后建议纳入 S4 体检的指标（复用 freshness/quality 思路，**本单不改 monitor_tasks.py**，仅给出判据供 241/监控单接）：
- `stock_daily` 最新交易日 `adj_factor` 非空率 = `SUM(adj IS NOT NULL)/COUNT(*)`；健康阈值 **≥99.8%**（基线：5210/5216=99.885%，余量=6 只锚点缺失票）。
- 触发告警：最新日非空率 <99%（典型=dsde155 刷入后当日 timer 未跑/失败）；连续两日 <99% → critical。

---

## 三、R-1 存量回补与验收

### 3.1 逐日账平（写后实测，`data/dsde242/after_snapshot.json`）

| 交易日 | 总行 | 非空 | NULL | 备注 |
|---|---|---|---|---|
| 11-26 | 5221 | 5215 | 6 | 与 SL-DE-132 一致，本单零改动（adj_sum 前后相等） |
| 11-27 | 5219 | 5213 | 6 | 同上 |
| 11-30 | 5221 | 5215 | 6 | 同上 |
| **12-01** | 5216 | **5210** | **6** | 本单写入 5210（原全 NULL） |

- 11-26/27/30 的 `adj_sum` 写前写后**逐位相等**（`before_snapshot.json` vs `after_snapshot.json`）→ 证明本单未回改既有值。
- **6 只保持 NULL 的票**（与 SL-DE-129 R7 注记同源）：`sh.600185 / sh.600567 / sh.603595 / sz.000820 / sz.300670`（11-25 停牌无锚点，无从续算）＋ `sh.601399`（有除权事件但因子序列=1.0，R1 守卫拦截，事件未决）。四日均为同一 6 只，账平 `unknown_null=0`（`data/dsde242/gap_report.json`、run 日志 `[R4]` 行）。

### 3.2 10 票独立对拍（`data/dsde242/crosscheck_10.json`，脚本 `crosscheck_10.py`，**不复用 routeA 任何函数**）

口径：本次为「库内锚点续算」——库内 11-30 值 × 独立复算增量比(12-01/11-30)，与库内 12-01 逐位比。

| 票 | 12-01 除权 | 锚点(11-30) | 独立增量比 | 期望(12-01) | 库内(12-01) | rel |
|---|---|---|---|---|---|---|
| sz.001309 | 是 | 2.9198… | 1.0170… | 2.9694… | 同值 | 0.0 |
| sz.002390 | 是 | 3.5487… | 1.0043… | 3.5641… | 同值 | 0.0 |
| sz.002517 | 是 | 6.5046… | 1.0069… | 6.5487… | 同值 | 0.0 |
| sz.300770 | 是 | 2.4370… | 1.0253… | 2.4988… | 同值 | 0.0 |
| sh.600380 | 是 | 13.1811… | 1.0574… | 13.9378… | 同值 | 0.0 |
| sh.600382 | 是 | 7.5152… | 1.0152… | 7.6301… | 同值 | 0.0 |
| sh.603638 | 是 | 4.7385… | 1.0057… | 4.7659… | 同值 | 0.0 |
| sh.688629 | 是 | 1.0029… | 1.0009… | 1.0038… | 同值 | 0.0 |
| sh.600483 | 否（事件 12-03） | 4.0335… | 1.0000 | 4.0335… | 同值 | 0.0 |
| sh.600710 | 否（事件 12-04） | 7.7941… | 1.0000 | 7.7941… | 同值 | 0.0 |

**worst_rel = 0.0，all_pass=true**；口径与 `纲领/07` §二 AD-012 唯一源一致，无第三套。

---

## 四、R-3 合规写库（六步留痕，`data/dsde242/main_b5215_20261201_233513/`）

| 步 | 证据 | 实测 |
|---|---|---|
| 1 备份 | `backup_before.db` | 写前 sqlite 一致性快照，size **4,057,227,264**（=写前库大小），保留供回滚 |
| 2 幂等守卫+副本验证 | 日志 | 待写 **5210**、已同值跳过 0、库内无行 0；独立临时副本回验 5210 条逐位一致；**备份本体 size 未变**（未原地改写，修复 QA-106 F1 类问题） |
| 3 单事务主库写入 | 日志 | `[六步-3 主库写入] 5210 条` → 完成；BEGIN/COMMIT 单事务 |
| 4 前后指纹 | `fp_diff.json` | `changed=['stock_daily']`、`unexpected=[]`、`pass=true`、`prev_days_unchanged=True` |
| 5 差异 | `fp_diff.json` | `updates_applied=5210`、`idempotent_skipped=0`、`prev_days_changed=[]` |
| 6 锚点 | `anchors.jsonl` | `{"phase":"main_b5215","updates_applied":5210,"changed":["stock_daily"],"unexpected":[]}` |

- **只写 `stock_daily`**：SQL 仅置 `adj_factor`（并写 `vendor='tdx_local'/source='post_close'` 标记列——实测 12-01 该二列**本已等于**此值，属零实际变更；`fp_diff` 全表 md5 证明其他 48 表零变化）。
- **md5 时窗**：写后库 md5 `f292179a8810407c29d39fad835f00f8`、size `4,057,227,264`、write mtime `23:36:45`。
- 11-26/27/30 与全部历史日 `adj_sum`/逐日指纹前后一致，未越界。

---

## 五、§三-B 负向用例（R11 核心判据，逐条实测）

| # | 输入 | 期望 | 实测证据 | 判定 |
|---|---|---|---|---|
| **N1** | 270 只全历史无因子票 + 6 只锚点缺失票 | 保持 NULL、登记、不造数 | 回补后 12-01 NULL 仍为同一 6 只；`codes_all_null` 仍 =**270**（`data/dsde242/no_factor_270.txt` 全量票号 + `n1_keep_null.json`）；601399 序列 `11-25=1.0 → 11-26…12-01=NULL` 未填 1.0 | ✅ |
| **N2** | 未来事件（>20261201）构造试探 | 计算路径拒绝使用 | gbbq 未来事件 12-02~12-04 共 18 只票在库；全部 `adj_12-01 == adj_11-30`，违反 **0**（`n2_forward_evidence.json`）；routeA 逐行 `ev_date<=trade_date`（源码 L211-215），**无全局 ASOF_CUTOFF** | ✅ |
| **N3** | 对已非 NULL 行重跑幂等入口 | 值不变、零变更 | 日更入口重跑输出「无可补窗口（幂等空跑）」exit=0；11-30 与 12-01 逐行 md5 前后**完全相同**（`n3_md5_before.txt` vs `n3_md5_after.txt`，`N3_IDENTICAL`） | ✅ |
| **N4** | 回补后跑 postclose | 不再 empty_universe、30+30 | universe 过滤 **1/2731 → 2722/2731**（仅掉 9 只）；pipeline rc=0（84.8s）；新批 `S3-20261201234452` = **30 选股 + 30 信号**（`n4_unlock.json`、`data/dsde231/pipeline_20261201_234452.json`） | ✅ |

> N4 的 postclose 运行写 `selection_results/signals`（其正常业务表），属 §三-B N4 明文要求的解锁实证，与本单「只写 `stock_daily.adj_factor`」的**回补写库范围**相互独立，不构成越界。

---

## 六、R-1.4 前视防护与选型论证（ASOF_CUTOFF 说明）

- **本单采用路线A（`dsde200_backfill_adjfactor_routeA.py`）**，其前视防护在 **DS-DE-207** 已由「全局硬编码 `ASOF_CUTOFF=20261030`」**更正为逐行 `ev_date<=trade_date`**（源码 L211-215），根本不存在全局截断。故本单**无需、也未推进任何 cutoff**。
- 派单 §一 点名的 `scripts/run_adjfactor_backfill.py L51 ASOF_CUTOFF=20261030` 属 **baostock 主源旧路线**，本单**未使用、未改动**，其前视防护保持原样。
- N2 已实证：即便源端含 12-02/12-03/12-04 未来预案事件，2026-12-01 因子也不纳入（18/18 相等），前视防护有效。
- 选型理由：路线A 为 SL-DE-129/130/R11 已验证的 gbbq 单源、口径唯一、六步写库齐全；baostock 路线（`run_adjfactor_backfill.py`）需外部网络且为旧口径驱动，故不选。

---

## 七、边界、未覆盖与已知项

- **未覆盖**：`sh.601399` 事件未决（有除权但因子序列=1.0，R1 守卫拦截，维持 NULL，需人工核）；5 只停牌无锚点票维持 NULL。此 6 只 OOS/选股不可算，待守门人裁定是否另立「事件未决/停牌锚点」修复单。
- **270 只**：全历史无因子（`no_factor_270.txt`），且 **270 ∩ 交易 universe = 0**，不影响 postclose；维持 NULL（宁缺不造）。
- **已知非本单问题**：run 内 `selfcheck_fail=636` 为 SL-AR-026 / SL-DE-129 R7 已确证的**历史配股旧公式 k 常数缩放**（库内绝对值与路线A绝对值差，归一化后等价），本单用「锚点续算」使其**不影响写入值**；非本次引入，不修历史（派单禁改 11-30 及以前）。
- 未改 `monitor_tasks.py`、未改原型 HTML、未判 gate/OOS/admission、未动 DS-DE-241 的 yaml、未碰其他表/库。
- **未 `git add/commit/push`**；§八 边界由结案流程执行（`scripts/dsde242_adjfactor_daily.py`＋routeA 增量、交付件；`data/fusiontrader.db` 与 `data/dsde242/` 不入 git）。

---

## 八、取证清单（`data/dsde242/`）

| 文件 | 内容 |
|---|---|
| `before_snapshot.json` / `after_snapshot.json` | 写前/写后逐日 total/null/nonnull/adj_sum、any-null 票数 |
| `main_b5215_20261201_233513/backup_before.db` | 六步-1 写前备份（4.05GB，写前状态） |
| `main_b5215_20261201_233513/fp_diff.json` | 六步-4/5 全表指纹（changed 仅 stock_daily） |
| `anchors.jsonl` | 六步-6 锚点 |
| `run_stats_20261201_234025.json` | run 统计（updated=5210、selfcheck_fail=636、no_anchor=6） |
| `gap_report.json` | R4 逐日账平（12-01：5210+6，unknown 0） |
| `crosscheck_10.json` / `crosscheck_10.py` | 10 票独立对拍（rel 全 0） |
| `n1_keep_null.json` / `no_factor_270.txt` | N1 宁缺不造 + 270 全量票号 |
| `n2_forward_evidence.json` / `n2_forward_probe.py` | N2 未来事件前视防护（0 违反） |
| `n3_md5_before.txt` / `n3_md5_after.txt` | N3 幂等逐行 md5（一致） |
| `n4_unlock.json` + `data/dsde231/pipeline_20261201_234452.json` | N4 postclose 30+30 解锁 |
| `systemd_units/` | 20:10 timer/service 单元 |
| `probe_242.py` / `probe_result.json` | 只读缺口探针 |

---

## 九、结案建议

- 本单为写库红线单，**建议 PM 粗评后必派 R11**，复核重点：①口径唯一源（AD-012，无第三套）；②前视防护（逐行 ev_date≤trade_date，N2 18/18）；③宁缺不造（N1 270+6）；④六步 fp_diff 仅 stock_daily；⑤幂等（N3 md5 一致）；⑥N4 postclose 30+30 解锁。
- 12-02 20:10 为 timers 首次「修复后常态」实跑，可作为「次日观察」最终实证（若需，另行补录一句即可）。

*数据工程 · 2026-12-01 23:45 · DS-DE-242 · 12-01 回补 5210 行（NULL 5216→6）· 四日账平 · 10 票对拍 rel=0 · N1-N4 全过 · fp_diff 仅 stock_daily · 常态 20:10 timer 已生效 · 待 R11*
