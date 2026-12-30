# 粗评：SL-DEV-065 · SL3主链评分止血 · 守门人 R3（attempt 4 / SL-DEV-065.4）

> **性质**：守门人粗评自查记录（**非独立复核**，不代替 R11）。R11 复核单 `SL-QA-162`（#5090）**继续暂缓、不派发**。
> **对象**：`SL-DEV-065.4`（票 attempt 4，stage=check/dev 链交付），2026-12-30 13:42:56 经 `queue_ticket.py seal` 正式封章，13:43:05 路由受理归档。
> **封章件**：`虚拟团队/流转/_queue/outbox/SL-DEV-065.4/交付-SL-DEV-065-SL3主链评分止血-开发.md`（8,764 B，MD5 `39864ad9fc03a1f89faf8e24a0c3862b`）；补丁 `patch-SL-DEV-065-4.patch`（49,059 B，MD5 `fe449a1a8b5319c8004c99f4402f11d6`）。
> **基线与隔离环境**：clean 基线 `master@c3ba010e`（`git archive` 至 `/tmp/sl065-r3-gk` 后 `git apply` 补丁，另建未打补丁干净基线 `/tmp/sl065-base` 对照）；解释器 `.venv/bin/python` = CPython **3.14.10**。所有主仓 `data/` 连接均经 `guarded_connect` 强制只读 `mode=ro`，**0 行写生产库、0 复制生产库**。
> **结论一句话**：**形式受理通过（主仓根旧稿已同步补齐并登记），实质粗评 FAIL（不通过）**；因 `.4` 属于同一验收项**第二次实质补交**，依纲领 `06-协议格式.md` §8.2 闸 3（`:254`）、原派单 §四、R2 末段**禁止第 3 次补交**，强制转架构裁定——新派 **`SL-AR-043`（#5091）**，裁定二选一「不可达 / 改标准」。

---

## 一、补交计次口径与形式受理（含守门人就地补正登记）

1. **补交计次**：按 PM-1766 C4 统一口径（台账 SL-447 确认），`.3` 属 seal 前纯形式机械退件，**不计入实质补交次数**（`bad/` 历史件不回溯改状态）；`.4` 的代码/patch 与 `.3` **逐字节一致**（patch MD5 同为 `fe449a1a8b5319c8004c99f4402f11d6`），故 `.4` 是**实质第二次补交**的正式交付。本次若实质仍不达标，即满足「同一验收项补交 2 次仍交不出」。
2. **封章与机检核对**：`.4` 已由开发执行 `seal`（非手写 DONE），`seal` 体检通过并生成 `.accepted_manifest.json`（收录主交付件与 patch 两件，size/MD5 与磁盘实测一致）；E 表七列 `E 项/命令/输出摘要/产物路径/mtime/size/MD5` 与 E1–E5 行、解释器行、三必答三字段名（含 `未成交·未执行记录声明`）均符合 `queue_ticket.py` 机检常量。解释器行版本 `3.14.10` 与 `.venv/bin/python` 实测一致。
3. **主仓根旧稿同步（守门人就地改原件补齐，不另出补正件）**：`.4` 交付件自报「本交付件（同稿 → 主仓 `虚拟团队/流转/交付-...`）」，但主仓根两份文件仍停留在 attempt 2 旧稿。守门人已于本轮备份改前件至 `虚拟团队/流转/_evidence/SL-DEV-065/r3-gk/root_before_sync/`（含 `sync_record.json`），并就地同步为与 outbox `.4` **逐字节一致**的封章同稿，改前/改后登记如下：

| 主仓根文件 | 改前 size / MD5 | 改后 size / MD5（= outbox `.4`） | 改后 mtime |
|---|---|---|---|
| `虚拟团队/流转/交付-SL-DEV-065-SL3主链评分止血-开发.md` | 13434 B / `5227e0a045997504f1e3dd3e86ec9380`（文首标 attempt 2） | 8764 B / `39864ad9fc03a1f89faf8e24a0c3862b` | 1798610556 |
| `虚拟团队/流转/SL-DEV-065.patch` | 44563 B / `d891f58c8fc4d1d70e4dd71c664e56da`（与 `.2` patch 相同） | 49059 B / `fe449a1a8b5319c8004c99f4402f11d6` | 1798610556 |

> 说明：上述同步只改交付件存放位置与版本对齐，**未改交付件正文一个字符、未改 patch 一行代码**。下列实质失败（F1–F4）与形式无关。

---

## 二、保留的有效修复（后续改标准或重立开发范围时直接继承，不推倒重做）

守门人在 `/tmp/sl065-r3-gk`（clean 基线+补丁）逐项独立复跑，确认以下机制**确实有效**：

1. **`generate_signals` 纯函数白名单有效**（`src/signals/generator.py`）：`factor_status` 为 `pending` / `None` / `""` / `unknown` / `no_valid_data` / 缺键 / `NaN` / `±inf` 全部产出 **0 条信号、0 仓位**；`admitted` 正对照产出 **3 条 buy/hold/sell**。
2. **整行无有效值不补零、不发信号**：`compute_scores` 将整行无值标的标记为 `factor_status='no_valid_data'`、`score=nan`、`rank=0`，该行单独或整批进 `generate_signals` 均为 0 信号（修复了 R2「C 行 0 分发 hold、仓位 0.5」在纯函数层的缺陷）。
3. **显式传 `as_of` 且 `window_end` 非空时的方向/时点门有效**：异号 `limit_streak`（ic=0.0361, rankic=-0.0011）、双负项、缺 `window_end`、未来窗口 `window_end>as_of`、未来 `is_latest` 行+非 latest 旧行组合均拒绝入集；合规 G1 正对照（`macd_hist` ic=0.05/rankic=0.06，`window_end='2026-01-02'`，`as_of='2026-01-03'`）正常准入 `weights={'macd_hist': 1.0}`。G1 双正阈值（0.03/0.03）本身有 SL-AR-042 §2.1 依据，非开发私造。
4. **水平量退出与重复不叠权（C2/N2 机制面）**：`FACTOR_META` disposition 分布为 `exclude_level:10 / keep:12 / exclude_dup:1`，有效 `SCORING_FACTORS` 12 项；混入 `turnover_anomaly/ma_20/boll_mid/ma_5/rsi_14` 极端值后，weights 保持 `{'macd_hist': 0.5, 'vol_ratio': 0.5}` 不变，逐股 score 最大绝对差 = **0.0**。
5. **两组重复等价原式核对成立**（守门人补测，生产只读真实序列 `sh.600004` 等）：`ma_20` 与 `boll_mid` 原式均为 `close.rolling(20).mean()`（序列最大差 `0.000e+00`、NaN 掩码完全一致）；`vol_ratio` 与 `turnover_anomaly` 原式均为 `volume/volume.rolling(20).mean()`（最大差 `0.000e+00`、掩码一致）。截面末值例：sh.600004 `ma_20=boll_mid=8.117`、`vol_ratio=turnover_anomaly=0.95979`。
6. **范围与基线纪律（C6）**：patch 改动 13 文件与原派单 13 文件白名单**对称差为空**；K-1 禁改域未命中；对 clean 基线 `git apply --check` 通过；全程未写生产库、未碰分钟库、未跑 `npm run build`、未改权重/阈值/指标定义/预算。
7. **测试复跑无新增回归**：目标三文件 `test_sldev065_scoring.py` + `test_s3_selection.py` + `test_sldev065_outlets.py` 隔离复跑 **28 passed**（`pytest_28_target.txt`）。受影响调用方测试在补丁沙箱为 `9 failed, 31 passed`，在未打补丁干净基线沙箱同跑同样为 **9 failed, 31 passed 且同名用例失败**（沙箱缺 `sh.600000` 等种子数据的环境限制），判定**非补丁引入回归**。
8. **Web API 三态标识与只读性（守门人补测）**：`/api/selection/results` 在有结果批次、存量历史批次、无有效项三态下均返回 `verification_status='未校准，仅供研究'`，查询前后旧 `selection_results` 记录哈希不变（N5 只读展示面通过）。
9. **生产真实 10 股截面止血方向行为成立**：取与开发 E5 相同的 10 只股票池、asof=2026-12-28（生产只读 `stock_daily` 23 项全非 NaN），基线 23 因子等权产出 **10 条信号**，补丁（无论是否传 `as_of`）均返回 pending、**0 条信号**（`c5_real_cross_section.json`）。注意：开发 E5 交的并非此真实截面结果，而是合成「6 有效+4 空行」得出「10→6 可执行行」（见 F4）。

---

## 三、C1–C6 与 N1–N5 逐项判定

| 验收项 | 判定 | 核心依据（证据指针见 §四、§五） |
|---|---|---|
| **C1** 23 行方向对照与逐项无贡献原因 | **FAIL** | F2 口径混杂 4 项错误准入；F1 无 `as_of` 时仅登记名称即准入；F4 E1 仅测 3 个因子，无 23 行逐项历史 IC/RankIC/方向/可用时点/无贡献原因清单。 |
| **C2** 水平量与重复剔除、公式与逐值对照 | **部分通过（机制过、交付证据不全）** | 守门人补测证实等价与零叠权成立（保留项 4/5）；但开发 E2 未交两组公式文本与逐值/掩码对照表，仅列 disposition 去向。本项不单独构成打回原因。 |
| **C3** pending 隔离与正对照、全入口信号门禁 | **FAIL** | F1 `pipeline.main()` 在仅登记名称、甚至库内已有异号证据时仍判 `admitted` 并向 `signals` 表落库 3 行 `hold/pos=0.5`；F3 合规正对照在 `generator.py __main__` 被 `level_tag` 键名 bug 100% 误杀（0 信号），违反「不得靠全关信号过验」。 |
| **C4** UI/API/报告三态明示「未校准，仅供研究」（非只查源码） | **FAIL** | F3 `engine.py` CLI 主出口 stdout 实测不含「未校准，仅供研究」；F4 E4 仍只有源码 grep 与文字推断，无界面实显/渲染证据（R2 已明确不接受源码检索代替界面实显）。Web API 三态字段本身守门人补测通过。 |
| **C5** 固定真实截面改前/改后差异（排名/分数/进出及原因） | **FAIL** | F4 E5 交的是合成 6 有效+4 空行面板「10→6 可执行行」（文件名却叫 `10_to_0`），非真实截面改前/改后对拍；守门人补测真实 10 股截面为 **10→0**（全 pending），开发未如实交付该真实差异。 |
| **C6** 零越界与可复现回归 | **PASS** | 保留项 6/7：13 文件白名单对称差 0、clean 基线可应用、28 项定向测试全过、受影响调用方无新增失败、零写生产库。 |
| **N1** 方向不翻转/无证据不准入 | **FAIL** | F1/F2：不传 `as_of` 时异号或无任何验证行的名称也准入；传 `as_of` 但非五重口径行（h20、个股、raw、其他方法）准入。 |
| **N2** 水平量/重复不叠权、空行不补零 | **PASS（机制面）** | 保留项 2/4/5。 |
| **N3** 混入/移除/时点外因子不贡献 | **FAIL** | F1/F2：无 `as_of` 调用路径跳过全部验证行时点与方向校验，旧口径/未校准名称混入即贡献权重 1.0。 |
| **N4** 丢标签/绕过入口仍拦截非准入 | **FAIL** | `generate_signals` 函数白名单通过；但 `generator.py __main__` 把键名查错导致正对照被拦、标签读取接口自相矛盾，且 `pipeline.py` 无 label 门禁直接落库（F1/F3）。 |
| **N5** 忽略 label 调用方/历史批次/空结果重入安全 | **FAIL** | 开发 E3b 把 N5 写成「同一截面重复跑不改准入集合」（只读查询天然不改集合，答非所问），未测试派单要求的忽略 label 调用方、历史批次、空结果重入；`pipeline.main` 每次运行均无条件 `persist_signals` 写 `signals` 表并重跑 `run` 写 `selection_results`（F1）。 |

---

## 四、实质失败铁证（F1–F4，全部守门人亲跑，非纸面推断）

### F1（C1/C3/N1/N3/N4）：`as_of=None` 直接短路跳过方向与时点校验 + 主写库入口 `pipeline.main()` 异号仍落库信号

- **源码事实**：
  - `src/selection/engine.py` `_admitted_factor_set(db_path, as_of=None)`：先查 `factor_pool_scale.caveat`（含 `"not calibrated"` 返回空集），随后在 `:130` 执行 `if as_of is None: return set(names)`——只要 `custom_factor_registry` 登记了名称就直接准入，**完全不看 `factor_validation_results`**。且其 SQL 只有 `WHERE factor=? AND is_latest=1 AND window_end<=?`（见 `:113` 附近），**缺派单 §二 的 `code/evaluation_method/holding_period/level_tag` 四重过滤**。
  - `src/selection/engine.py` `compute_scores`：先经 `select_scoring_factors` 静态过滤（`limit_streak` disposition=`keep`，故在列），再过 `_admitted`；有准入项即返回 `label='admitted'` 与对应权重。
  - `src/selection/engine.py` `run(..., as_of=None)`：返回字典的状态键名是 **`"label"`**（`:203-236`），且函数内部自行写 `selection_results`。
  - `src/selection/pipeline.py`：仅新增一行 `print("verification_status: 未校准，仅供研究")`；调用 `selection_run(args.codes, db_path=args.db, top_n=args.top_n)` **未传 `as_of`**，随后**无条件执行 `persist_signals(sigs, db_path=args.db)`**，全函数无任何 label 门禁代码。
- **T1a 原样复跑 R2 §二 反例（不传 `as_of`，`registry` 仅登记 `limit_streak`、无任何验证行）**（`probe_r3_output.txt`）：
  - `label=admitted`，`weights={'limit_streak': 1.0}`；
  - 行结果：B `score=0.7071, rank=1, admitted`；A `score=-0.7071, rank=2, admitted`；C 为 `no_valid_data`（C 空行已不发信号，此项有效）；
  - `generate_signals` 实出 **`[('B', 'buy', 0.8535533905932737), ('A', 'sell', 0.14644660940672627)]`**。
  - 即 R2 点名的「只登记名称 → admitted、权重 1.0 → 出买卖信号」反例，在不传 `as_of` 的原调用方式下**原封不动复现**（开发 E1 声称该反例已消除，是因为其测试改传了 `as_of="2026-01-03"`，回避了默认参数路径）。
- **T5 在临时 sqlite 库实跑真实 `pipeline.main()` CLI 入口**（`probe4_r3_output.txt`，最小 schema 夹具库，非生产库）：
  - 场景 A「`limit_streak` 仅登记名称、无任何验证行」与场景 B「库内已有异号证据 `ic=0.0361, rankic=-0.0011`」结果**完全相同**：
  - stdout：`label: admitted`、`weights: {'limit_streak': 1.0}`（`未校准` 字样因新加 print 存在，但不能改变准入误判）；
  - **临时库 `signals` 表实际落库 3 行**：`('sh.600001','hold',0.5)`、`('sz.000002','hold',0.5)`、`('sh.600003','hold',0.5)`（score 全 0，rank 全 2），`selection_results` 同时落库 3 行。
  - 这直接证伪交付件三必答「未成交·未执行记录声明」中的陈述：「唯一写入口 `pipeline.main` 已加 label 门禁，pending/缺状态时 0 条落库」——`pipeline.py` diff 里根本没有 label 门禁代码。

### F2（C1/N1）：`factor_validation_results` 四重业务口径未过滤，不同期/个股/非 advice/其他方法混杂准入

- **源码事实**：`_admitted_factor_set` SQL 只过滤 `factor` / `is_latest=1` / `window_end<=as_of`（外加代码层 G1 双门与 caveat 检查），未按派单 §二 限定 `code='CROSS_SECTION'`、`evaluation_method='CALIBRATED_CROSS_SECTIONAL'`、`holding_period='h5'`、`level_tag='advice'`。
- **T2 实测**（`probe2_r3_output.txt`，显式传 `as_of='2026-01-03'`、`window_end='2026-01-02'`，只给非合规口径的 G1 双正行）：

| 测试因子 | 提供的验证行口径 | 是否准入 weights |
|---|---|---|
| `ma_bias_20` | 仅 `holding_period='h20'`（非 h5） | **是（错误）** |
| `macd_dif` | 仅 `code='SH600000'`（个股时序非截面） | **是（错误）** |
| `boll_width` | 仅 `level_tag='raw'`（非 advice） | **是（错误）** |
| `amount_ratio` | 仅 `evaluation_method='OTHER_METHOD'` | **是（错误）** |

  4 项全部 `label=admitted` 进入权重，直接违反派单 §二「不同期、个股时序、其他层级不拼接」。

### F3（C3/C4/N4）：脚本入口状态键名错配把合规正对照 100% 误杀；`engine.py` CLI 出口缺未校准标识

- **键名矛盾源码**：`engine.run()` 返回键为 `"label"`（`'admitted'` 或 pending 文案），而补丁在 `src/signals/generator.py` 新增的 `__main__` 门禁写 `if res.get("level_tag") != "admitted"`——取的是不存在的键，恒为 `None`。
- **T6 实测**（`probe_r3_output.txt`）：向 `generator.py __main__` 喂入 **3 行合规 admitted 正对照**（`selected=3`），实际输出：
  ```
  [SL-DEV-065] 缺状态禁写: level_tag=None selected=3 → 跳过 persist
  [SystemExit] code=0
  ```
  正对照在脚本入口**0 信号、0 落库退出**——正是派单 §一 禁止的「靠全关信号过验」，且退出码为 0，静默掩盖门禁键名错误。
- **T6b 实测 `engine.py` `__main__` 出口**（AST 提取 `__main__` 块注入正对照 `run` 执行，`probe2_r3_output.txt`）：stdout 只有 `batch/label/weights/rank score`，**不含「未校准，仅供研究」**（`含「未校准，仅供研究」: False`）。开发 E4/E6 声称 `test_cli_report_contains_uncalibrated` 覆盖 CLI 出口，实测该测试只覆盖了 `pipeline.py` 新加的 print，漏掉了 `engine.py` 脚本入口。

### F4（证据与交付失真，多处与三必答/判据不符）

1. **C4 界面实显缺位**：`attempt3/E4_web_ui_rendering.md` 全文是 `copy.ts`/`server.py`/`WatchView.tsx` 常量引用说明与「Empty 之上 Tag 仍渲染」的文字推断，无浏览器渲染/DOM 实显证据。R2 已明确「非只查源码」，本轮未改进。
2. **C1 缺 23 行逐项清单**：`attempt3/E1_factor_direction_availability.md` 表格只有 3 行（`limit_streak`/`macd_hist`/`ma_5`），没有派单 C1 要求的 23 项逐指标来源、历史 IC/RankIC、方向、可用时点、水平量/重复组与保留/剔除/停用理由全表。
3. **C2 缺公式与逐值表**：`attempt3/E2_level_dup_per_value.md` 标题写「同截面逐值对照」，正文只有因子分组去向表，无原公式文本、无逐值/掩码对照表（守门人已在保留项 5 补测证明等价成立）。
4. **C5 文不对题且未做真实截面对拍**：`attempt3/E5_cross_section_10_to_0.md` 名为 `10_to_0`、结论是 `10→6 可执行行`，且输入是合成内存库「6 有效+4 空行」，不是真实截面，也未列真实截面逐股排名/分数/进出及原因（守门人补测真实 10 股截面为 10→0，见保留项 9 与 `c5_real_cross_section.json`）。
5. **N5 判据被偷换**：`E3b` 的 N5 写成「同一截面重复跑不改准入集合（只读查询）」，不是派单 §三 的「从忽略 label 的调用方 / 历史批次 / 空结果重入」。
6. **E 表摘要与命令不对应**：E3 输出摘要写「缺键/None/unknown/pending→0」，但 E3 命令里四组字典为 `{"factor_status":"pending"}`、`{"factor_status":None}`、`{"factor_status":"unknown"}`、`{"factor_status":"admitted"}`——**没有缺键 `{}`**（缺键虽在守门人 T4 补测中确认通过，但开发自报证据链不实）。
7. **三必答指标来源数字错**：交付件「指标来源声明」写「technical 14 + flow 5 + fundamental 4」（合计 23，但分类错且漏 sentiment）；实测 `scoring_policy.FACTOR_META` 23 项 source 分布为 **`{'technical': 14, 'flow': 5, 'fundamental': 1, 'sentiment': 3}`**。

---

## 五、生产真实背景与测试库反例的边界（供架构裁定区分）

- **生产当前为何不出错信号**：生产 `factor_pool_scale` 最新 caveat 为 `"IC method not calibrated: single-stock time-series correlation, n=2 stocks; cross-sectional thresholds (0.03/0.5/2.0) not recalibrated; not a valid admission basis (D-9). Pending universe expansion."`（含 `"not calibrated"`），`_admitted_factor_set` 在第一道 caveat 检查就返回空集，因此**当前生产真实库下所有经 `compute_scores` 的入口均全 pending、0 信号**（保守止血结果本身符合预期）。生产 `custom_factor_registry` 现仅 1 个名称；23 项截面验证行（`is_latest=1`）实测 20 项双负、3 项异号、**0 项 G1 双正**，`window_end` 全 NULL（其中非空 1 行属其他口径/名称行）。
- **为什么 F1–F3 仍是实质缺陷而非「测试环境吹毛求疵」**：派单 §一/C3/N4 明确要求「保持有效已准入正对照，不得靠全关信号过验」并验证混合/全合规状态；F1/F2/F3 证明一旦 caveat 变为已校准（即止血后真正要启用的状态），默认 `as_of=None` 路径会把异号/无证据因子直接以权重 1.0 放进信号并落库，五重口径不隔离，而正对照在脚本入口又被键名 bug 全灭。**真正启用校准时的主链路是不可用的**。

---

## 六、闸 3 判定与流程落点（禁止第 3 次补交）

1. **触发闸 3**：依纲领 `06-协议格式.md` §8.2（`:254`「同一条验收补交 2 次仍交不出 → 禁止第 3 次补交，强制升级架构二选一『不可达 / 改标准』」）、原派单 §四、R2 粗评末段「同项第二次补交仍不达标转架构裁定，不第三次补交」。计次链：`.1` 为首次交付（SL-441 退回），`.2` 为第 1 次实质补交（R2 粗评 FAIL），`.3` 送审因 seal 前纯形式退件被值班员机械拦入 `bad/`、未进入实质复审，按 PM-1766 C4 **不计实质失败、不消耗补交次数**；`.4` 即**第 2 次实质补交**的正式交付，本次实质粗评仍 FAIL，故满足「同一验收项补交 2 次仍不达标」。
2. **具体动作（本回合一并执行）**：
   - **不执行 `sign` 回 `dev`**，**不再发出任何 `SL-DEV-065` dev 票**（杜绝桥接或值班员触发第 3 次补交）。
   - `SL-DEV-065` 任务卡停留在 `pm-review/accept`，写入阻塞 HOLD（类型 `arch_escalation`）防止误签或自动推进。
   - 索引 `#5089`（SL-DEV-065）主表维持受控词 **「执行中」**（依 `01-状态与流程定义.md:77`，未经架构裁定不改「暂缓」、FAIL 非终止态），备注追加本轮粗评结论与转 `SL-AR-043` 指针。
   - `#5090`（`SL-QA-162`）维持 **「暂缓」**，粗评未通过不派 R11、不预写复核派单。
   - 新立架构裁定单 **`SL-AR-043`（索引 #5091，策略线，role=AR / 票 role=ar、stage=check，优先级 P0）**，派单 `虚拟团队/流转/派单-SL-AR-043-SL3止血二次补交不达标止损与口径裁定-架构.md`，回合 SL-449。**R11 适用**（判据/门槛实质裁定）：待其交付受理且守门人粗评 PASS 后，另取 `SL-QA-*` 号独立派发，不在本回合预取 QA 号。
   - **SL-2** 继续等 `SL-3` 结案后再派，不并行抢 dev；阶段 1 不放行；四账 +0（累计试验 170 格 / 校正分母 172 / 样本外已用 1 次锁定 / 事件轴第 1 轮不变）。

---

## 七、守门人实测证据索引（可独立复查）

目录 `虚拟团队/流转/_evidence/SL-DEV-065/r3-gk/`：
- `probe_r3_output.txt`（T1a/T1b 无 as_of 反例、T6 `generator.py __main__` 正对照误杀、T7 Web API 三态）；
- `probe2_r3_output.txt`（T2 口径混杂 4 项准入、T4 白名单全谱与零叠权、T6b `engine.py __main__` stdout 无未校准字样）；
- `probe4_r3_output.txt`（T5 `pipeline.main()` 两场景落库 3 行信号、C2 原公式与逐值/掩码对照、C5 真实 10 股截面 10→0）；
- `probe3_r3_output.txt`（早期一次性运行尝试，含夹具 schema 报错 traceback，仅留痕不作判据，判据一律以 probe2/probe4 成功输出为准）；
- `c5_real_cross_section.json`（C5 真实 10 股输入非 NaN 计数、asof、基线与补丁 weights/rows/sig_n 全量 JSON）；
- `pytest_28_target.txt`（28 passed 明细）、`pytest_affected_callers.txt` 与 `pytest_affected_callers_baseline.txt`（9 failed/31 passed 补丁版与干净基线对照）；
- `scripts/`（探针脚本归档 `sl065_r3_probe.py`、`sl065_r3_probe2.py`、`sl065_r3_probe4.py`、`sl065_c5_run.py`）；
- `root_before_sync/`（主仓根同步前两份 attempt 2 旧稿备份与 `sync_record.json`）。

*守门人 · 2026-12-30 · SL-449*
