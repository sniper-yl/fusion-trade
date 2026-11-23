# 复核报告 · SL-QA-026 · 独立复核 SL-AR-003（Alpha158 第一段批量验证 158 因子 · gate1 + BH-FDR）

产出会话：测试/质量（真独立会话，非 PM/守门人/架构/开发/数据工程自兼、非编排子代理）
复核对象：SL-AR-003 ｜ 对应复核单：`复核单-SL-QA-026-独立复核-SL-AR-003-测试质量.md` ｜ 本报告 mtime：2026-11-18 20:1x

> **独立性声明**：本报告全部判定基于本会话独立重跑取证（QA 自写脚本 `data/slqa026/qa_verify.py` → `data/slqa026/qa_evidence.json`）：分位数、逐门计数、p 值（scipy t.sf 重算）、BH-FDR 拒绝集、溯源行号（ast 实测）、锚点指纹均为 QA **自写等价逻辑**重算，未复用守门人脚本输出、未采信守门人粗评（台账 SL-133）与架构交付自述作为任何 V 项结论依据。全程只读：所有库连接 `file:...?mode=ro&query_only=1`，并做 CREATE 探针实测确认写阻断（readonly 报错）；产物隔离至 `data/slqa026/`。

---

## 〇、R11 三机械校验（复核前置自证）

| 校验 | 结果 |
|---|---|
| mtime 正序：派单 10:52:22 < run.log 18:34:13 < 交付 19:28:36 < 复核单 19:48:43 < 本报告（20:1x 落盘） | ✅ 实测 `ls -l --time-style=full-iso` |
| 首屏署名「产出会话：测试/质量（真独立会话…）」 | ✅ 本文件首屏 |
| 可复跑证据 ≥5 类命令 | ✅ §六 列 6 类 |
| 零越权：只读连接+写探针实证、未改 `src/`、未覆盖 `data/sl-ar003/`、未触样本外 | ✅ |

---

## 一、V1~V9 逐项独立复核

### V1 交付物全落地 → **PASS**
- `ls` 实测在位：`data/sl-ar003/alpha158_scorecard.json`（191,051B，mtime 19:27:19）、`run_alpha158_batch.py`（15,784B）、`run.log`（1,274B，18:34:13）；另有 smoke.log/tiny 日志（调试残留，登记不判）。
- **独立 smoke 复跑**（非跑架构脚本，QA 自写加载逻辑）：抽 20 因子（覆盖 rolling 5/10/20/30/60、kbar、price 各主题）× 5 票真实行情（截至封存线 2026-11-06，每票 500 行，apply_hfq 后处理）逐一计算——**20/20 可跑通且非全 NaN**。其中探针票 sh.600005 因 adj_factor 全 NULL 被剔除（与批任务 R1 同口径，登记不计失败）。

### V2 因子数与成绩单字段齐全 → **PASS**
- 独立读取成绩单：`n_factors=158`、`n_survivors=0`、`alive_factor_ids=[]`、`gate1_pass_count=0`、`fdr_rejected_count=125`、`icir_gt_0_5_count=0` 逐项与复核单预期一致；`results` 长度 158。
- 复核单列出的 25 字段在全部 158 条逐条齐备（程序化检查 missing={}）；实际每条 **26 字段**——多出的 `rank_ic` 为复核单清单漏列的增项（G1 判定依赖它），属超集非缺项，登记不判。
- 成绩单因子集与 `src/factors/alpha158.py` 的 `FACTOR_FUNCS` 键集**实测全等**（158=158，双向差集为空）。

### V3 Gate1 逐门计数独立重数 → **PASS**
从成绩单 158 条 `gates` 逐条重数 True（QA 自己计数，非读汇总字段）：

| 门 | 复核单预期 | QA 实测 | 判定 |
|---|---|---|---|
| G1_IC_RankIC | 28 | **28** | ✅ |
| G2_ICIR | 0 | **0** | ✅ |
| G3_t | 127 | **127** | ✅ |
| G6_valid_periods | 158 | **158** | ✅ |
| G5_turnover | 72 | **72** | ✅ |
| G6_IC_decay | 126 | **126** | ✅ |
| G7_corr_neutral | 158 | **158** | ✅ |

- 门槛数值另与 `src/factors/validation.py` 源码对拍（L404-407：G1 `ic>=0.03 & ric>=0.03`、G2 `icir>0.5`、G3 `|t|>=2.0`、有效期数 `>=2`；G6 decay `>=0.5`；G7 空池自动过）——**判定逻辑真实接线，非成绩单自造**。
- 内部一致性：`gate1_pass` 字段 == 七门全 True（158/158 无矛盾）；七门全 True 计数=0。

### V4 G2_ICIR 全阻断核实 → **PASS**
- QA 从 158 条逐条取 `icir` 重算：**最大值 0.3916**（argmax=成绩单实测）、有限值 158/158、`>0.5` 计数 **0**。
- 成绩单 `icir_gt_0_5_count=0` 与实测一致（如实登记）。G2 为本单唯一全阻断门**成立**。

### V5 BH-FDR 正确公式执行 → **PASS**
- **p 值独立重算**：QA 自写 `2*t.sf(|t|, df=n_eff−1)` 对 158 条逐条复算，与成绩单 `p_two_sided` **零失配**（差值 <1e-12）。
- **BH-FDR 自写实现**（非复用架构代码）：m=158、threshold(i)=(i/m)×0.05、取最大临界 i 扩至前缀——QA 拒 **125** 与成绩单 `fdr_rejected_count=125` 一致，且 QA 拒绝集与成绩单 `bh_fdr_pass=True` 因子集**逐元素全等**（对称差=∅）。
- 成绩单 `bh_fdr_formula` 字段实测 = `threshold=(i/m)*alpha`（正确公式）✅；`bh_fdr_note` 记载初版误公式 `i*N/m*alpha`→158/158 误拒的修正过程 ✅；`run_alpha158_batch.py` L306 源码实测阈值实现为正确公式 ✅。
- ⚠️ Bonferroni 交叉校验差异（附注 F-2）：复核单/交付件称「Bonferroni（分母 158）**无因子通过**」，QA 实测 p<0.05/158 的因子有 **46 个**（Bonferroni 显著）。该表述若指「Bonferroni 显著=0」则与实测不符；若指「无任何因子过 gate1（复合通过）」则属实（gate1=0）。46 < 125 与「Bonferroni 严于 BH-FDR」的数学关系自洽，**不影响存活 0 的结论**，判数字级附注。

### V6 IC/IR 分位数与存活率 → **PASS**
- 成绩单分位数字段（`ic_percentile`/`icir_percentile`）与 QA 按 **floor 法**（`sorted[int(q·n)]`，即成绩单生成脚本实际口径）重算逐值吻合（±1e-4）：IC p10=−0.0325 / p50=−0.0086 / p90=+0.0352；ICIR p10=−0.3114 / p50=−0.1093 / p90=+0.2703。numpy linear 法（p50=−0.0094）与之差 ≤0.0009，属插值法差异非数据矛盾——**复核单 V6 数字全部复现**（含 Max 0.3916≈0.392、|t|≥2=127、存活率 0.00%）。
- ⚠️ 「IC>0.03 计数 51」口径瑕疵（附注 F-3）：QA 实测 **IC≥0.03 = 28**（与 G1 的 28 自洽）、**|IC|>0.03 = 51**。复核单与交付件 §二/§七 把 51 记作「IC>0.03」，符号漏了绝对值。不影响任何门槛判定（G1 用 ≥0.03 双条件=28，实测一致）。
- ⚠️ 交付件 §七 表与成绩单漂移（附注 F-4）：§七 写 IC P10=0.0068/P50=0.0247/P90=0.0392（≈|IC| 分位）与成绩单 `ic_percentile`（带符号）不同源；ICIR P50=0.019 与两口径均不可复现（疑旧版数字未同步）。核心结论字段（0/158、G2 阻断、125 拒）不受影响。

### V7 公式溯源 100% 照搬 MIT qlib 0.9.7 → **PASS**
- **全量 158 条**程序化核验（非抽样）：`source_line` == ast 实测 `def alpha158_...(` 行号（158/158 零失配）；`expression` == `alpha158_expressions.py` EXPRESSIONS 字典值（158/158）；`source_tier` 全=「照搬」（0 条适配/原创）；`source_protocol` 全=「MIT (qlib 0.9.7)」；`source_file` 全=「src/factors/alpha158.py」。
- 抽 20 因子（rolling×11 + kbar×5 + price×4，覆盖各主题）细核：source_line 行文本实测以 `def <fid>(` 开头 20/20；expression 非空 20/20。
- ast 计数注：`alpha158.py` 含 `def alpha158_*` 函数 159 个，其中 `alpha158_label`（L1312）为标签辅助函数非因子——因子集仍为 158，与 FACTOR_FUNCS/成绩单三方一致（登记不判）。

### V8 零越权边界 → **PASS**
- 连接口径：QA 全部取证连接串 `mode=ro&query_only=1`，并实测 **CREATE TABLE 被拒**（"attempt to write a readonly database"）。注：本机 Python 的 sqlite URI 不识别 `query_only` 键（PRAGMA 回读 0），只读保证由 `mode=ro` 提供——与交付脚本同串同效，登记口径事实。
- **锚点指纹重算**（DE-077 原口径，QA 自写）：`data_source_registry` md5=`d7335738c92353e6c7d384971833d76e` == `fingerprint_after_de077` 锚点；34 表行数对锚点**零偏离**——架构批跑未写生产库。
- `factor_validation_results` 中 `factor LIKE 'alpha158%'` = **0 行**；`custom_factor_registry` = 0 行；复核单所指 `complex_factor_registry` **表不存在**（强于「未写入」，如实登记）。
- 158 条 `admitted` 全 False（实测计数 0）、顶层 `admission="pending"`。
- mtime 基线：`data/fusiontrader.db` = 11-18 12:58:21（DE-077 后基线，未变）；`src/factors/alpha158.py` = 11-13 23:10:15、`alpha158_expressions.py` = 11-13 22:55:49（11-13 基线一致，本单未改）。
- OOS：`stock_daily` max(trade_date)=`2026-11-06` 未越；批脚本 `ASOF_MAX="2026-11-06"` 全链过滤（读源核验 SQL 均带 `trade_date<=?`）。
- 交付脚本 grep 写库语句（INSERT/UPDATE/DELETE/CREATE/to_sql）：**0 命中**。

### V9 诚实表述（AD-034）→ **PASS**
- 越界表述 grep「已放行/已准入/已入库/存活比例/已通过 gate」：**0 命中**（§三「无已入库因子」为 G7 空池口径描述，非越界）。
- `n_survivors=0`、`survival_rate=0.0`、`alive_factor_ids=[]`、`dead_factor_ids=158 条` 如实全量记录。
- 「存活 0/158、不放宽门槛、不只报幸存者」在交付件 §零/§六/尾注三处明示；G2 核心卡点如实披露（§三 加粗标红为「唯一完全阻断门」）。
- 指位小注（附注 F-5）：复核单写「§六 §十五 明确…」，交付件实际为 §六 + 尾部「诚实留白」引注块（全文只到 §十二）——复核单指位笔误，内容实测在位，不判。

---

## 二、双版本/误公式注记（复核单 §三 留痕要求）

成绩单 `bh_fdr_formula`=(i/m)*α（正确）、`bh_fdr_note` 完整记载初版 `i*N/m*α` 退化→158/158 误拒→本版更正复算拒 125/158；`run.log` 尾行残留旧口径文案「BH-FDR rejected 158/158 valid p-values」而成绩单为 125/158——**run.log 系初版（18:34）运行日志、成绩单 19:27 为修正后重算产物**，两文件生成时间差与「修正后未重跑全量、仅离线重算 FDR」的路径吻合（成绩单 generated_at=18:34:13 与 mtime 19:27 亦差 53 分钟）。QA 自写 BH-FDR 对 158 条 p 值重算得 125 拒绝、与成绩单逐元素全等——**修正后结果正确**；日志与产物不同步登记为附注 F-1（提示级）。

---

## 三、红线与约束（独立复核逐条）

| 红线 | 判定 | 依据（本会话实测） |
|---|---|---|
| R1 不造数 | **通过** | adj NULL 13 票如实剔除不填充（成绩单 n_skip_null_adj=13 + 我 smoke 中全 NULL 票同样剔除实证）；vwap=amount/volume 为真实字段推导非插值 |
| R3 不跳步/样本外 | **通过** | IS 截至 2026-09-30 < 封存线；admission=pending、不判 gate（V8 实测）；OOS 未触碰 |
| R5/R4 口径 | **通过** | 标签 fwd5 口径与 validation 引擎一致（脚本读源核验 import `validate_factor_cross_sectional`）；未改 `src/` 任何文件（mtime 基线一致） |
| R6 预注册/计数 | **通过（+1 基准实验，AD-037）** | 158 因子统一入 BH-FDR 分母 m=158（实测）；本复核不占检验格（复核单 §六）；Bonferroni 46 显著见 F-2 表述瑕疵 |
| R7 实测证据 | **通过** | 本报告全部 V 项 QA 重跑（13 项机械判据，`qa_evidence.json`） |
| R11 不越权 | **通过** | 本报告测试/质量独立产出；架构未写复核报告；mtime 链正序 |

约束 C1~C8：符合（无新依赖；`min_periods=1` 等 Alpha158 独立口径域与 indicators 隔离，R6 口径域禁混用条款对齐——脚本 docstring 与实现实测未见混用）。

**数据抽查**：本单不落库，抽查=库侧零写入（34 表行数+registry md5 重算）；**指标/口径抽查**：G1~G7 门槛数值与 validation.py 源码逐门对拍；**分位数抽查**：158 条全量重算（非抽样）。

---

## 四、结论

**放行。** V1~V9 全部 PASS：核心数字（158 因子、存活 0、G2 全阻断 max=0.3916、BH-FDR 拒 125 且公式已修正、逐门计数、溯源 100%）经 QA 独立重算逐项复现；零越权（库 md5==锚点、OOS 完好、0 admitted、脚本无写库语句）；诚实留白成立。功能缺陷 0、红线触碰 0。附注 5 项（§五），均为数字级/提示级，按复核单 §四不判返工。

**重要独立发现（超出复核单预期，供守门人裁定时知情）**：Bonferroni 校正下实际有 46 因子显著（p<0.05/158），「无因子通过」仅对「gate1 复合通过」口径成立（F-2）。

闭环后归属照复核单 §六：SL-AR-003 闭环归守门人；G2 门槛处置=守门人裁定+用户拍板（本复核不预判，仅确认事实：若 G2 改诊断项，其余六门全过的因子数=28 中受 G5/G6 交叉后需另算，本复核未越界预跑）；Alpha158 升 active 归守门人按 SL-AR-002 解冻条件裁决；R6 +1 基准实验（AD-037）。

---

## 五、附注明细（不打回）

- **F-1**：`run.log`（18:34）尾行「rejected 158/158」为初版误公式时期日志，与修正后成绩单（19:27，125/158）不同步。建议后续留痕时重跑日志或加注；不影响结果正确性（QA 已独立重算确认 125）。
- **F-2**：「Bonferroni 无因子通过」表述不严谨——实测 46 因子 p<0.05/158 显著。若指复合通过（gate1∧校正）则属实（0）。请守门人后续引用时写明口径。
- **F-3**：「IC>0.03 计数 51」应为「|IC|>0.03=51」（IC≥0.03=28，与 G1 自洽）。符号级瑕疵。
- **F-4**：交付件 §七 分位数表与成绩单字段不同源（P50=0.0247 系 |IC| 口径；ICIR P50=0.019 各口径均不可复现，疑旧版残留）。
- **F-5**：复核单「§六 §十五」指位与实际交付件章节号（§六+尾注）不符；复核单 V5 预期 `bh_fdr_pass_count=33` 与成绩单实际 `bh_fdr_pass_count=125` 语义相反（33=未拒数，125=拒数；QA 实测拒绝集=125 与正文其余处一致，字段名易误导，建议改名 `bh_fdr_reject_count`）。均登记留痕，不判返工。

## 六、可复跑证据清单（6 类，全部本会话实测）

```bash
PY=C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe
cd D:/文档/WorkBuddy/FusionTrader

# ① 主取证（V2~V8 共 13 项机械判据，只读；含 p 值/BH-FDR/分位数/溯源/锚点全量重算）
$PY data/slqa026/qa_verify.py        # ALL_PASS: True → data/slqa026/qa_evidence.json

# ② 只读实证：写探针（CREATE TABLE 须报 readonly）
$PY -c "import sqlite3; c=sqlite3.connect('file:data/fusiontrader.db?mode=ro&query_only=1',uri=True); c.execute('CREATE TABLE zz(x int)')"   # 预期报错

# ③ V3 逐门重数（独立一行式，对成绩单 gates 重计数）
$PY -c "import json; d=json.load(open('data/sl-ar003/alpha158_scorecard.json',encoding='utf-8')); import collections; print({g:sum(1 for r in d['results'] if r['gates'].get(g) is True) for g in d['results'][0]['gates']})"

# ④ V7 溯源全量对拍（ast 行号 + EXPRESSIONS 值）——见 qa_verify.py V7 段输出 full_*_mismatch=[]

# ⑤ V8 锚点/边界直查
$PY -c "import sqlite3,hashlib; c=sqlite3.connect('file:data/fusiontrader.db?mode=ro',uri=True); rows=c.execute('SELECT name,kind,cover_start,cover_end,frequency,quality_status,notes FROM data_source_registry ORDER BY name').fetchall(); print(hashlib.md5(chr(10).join('|'.join(str(x or '') for x in r) for r in rows).encode()).hexdigest())"   # 预期 d7335738…

# ⑥ 时序/产物
ls -l --time-style=full-iso data/sl-ar003/ 虚拟团队/流转/*SL-AR-003* 虚拟团队/流转/*SL-QA-026*
```

---

*测试/质量 · SL-QA-026 · 2026-11-18 · 独立复核 SL-AR-003 · 结论=放行（附注 5 项 + 重要发现 1 项 F-2）· 取证产物 `data/slqa026/qa_verify.py` + `qa_evidence.json`（与架构产物隔离）*

---

## 七、补充登记（2026-11-18 20:3x · 测试/质量追加写 · 上文原文一字未改）

**触发**：守门人于本报告主体落盘（20:22:21）后，对交付件追加 R7 更正注记（mtime 20:25:03）、并更正本复核单 V2 预期值（mtime 20:25:18）。QA 核实三处实物后登记如下。

| # | 事项 | QA 核实结果 |
|---|---|---|
| 1 | 复核单 V2 `bh_fdr_pass_count` 预期 33 → **125**（语义＝BH-FDR 校正后通过/显著数） | ✅ 实测复核单 L24 已更正，并注明「立单时误写 33（把未通过 158−125 当通过数）」。与本 QA 独立重算一致（QA 自写 BH-FDR 拒绝集=125，V5 已核）；本报告原 F-5 之预判（33 系笔误、实际=125）**被守门人裁定证实**。 |
| 2 | 交付件 §八「拒绝 125」与 JSON 一致性 | ✅ JSON 实测 `bh_fdr_pass_count=125`、`fdr_rejected_count=125`、逐条 `bh_fdr_pass=True` 计数 125、`admitted` 计数 0——「拒绝零假设 125 = 通过 125」两字段同集，交付件 §八无误。字段语义裁定收悉（`bh_fdr_pass_count` 语义已明确，本报告 §五 F-5 的改名建议撤回——语义经裁定固定后不再构成歧义风险）。 |
| 3 | 交付件正文 #1~#3 统计失真（§七 分位表误把 IC 中位数写成 IC>0.03 计数 51 及 ICIR 正分位；§零/§二/§三 引用该误写） | ✅ 守门人已按 R7 追加更正注记（8 处，不删原文）。与本报告原 F-3（|IC|>0.03=51 vs IC≥0.03=28）、F-4（§七 表与成绩单不同源、ICIR P50=0.019 不可复现）的发现**独立吻合**——该两附注现由交付件 R7 注记闭环，QA 成绩单侧数字（floor 口径复现）不受影响。 |
| 4 | 本报告原 F-2（Bonferroni 实测 46 因子 p<0.05/158 显著） | ⚠️ 守门人更正注记**未涉及**此点，维持为知情项：「Bonferroni 无因子通过」的严谨表述仍应为「无因子通过 gate1 复合判定」；纯校正口径下显著数=46（46<125 与 Bonferroni 严于 BH-FDR 自洽）。 |
| 5 | R11 时序口径澄清 | 机械校验以**复核单立单时间（19:48:43）**为基准：报告主体 20:22:21 > 立单 19:48:43 ✅。复核单 20:25:18 系守门人更正性重写，不构成对本报告的时序反超；本次补充登记（20:3x）晚于上述全部文件，链条仍正序。 |

**核心结论重申（不因上述更正改变）**：V1~V9 全 PASS，**放行**；0/158 存活、G2_ICIR 全阻断（max 0.3916<0.5）、BH-FDR 拒 125、零越权、诚实留白，均经 QA 独立重算证实。附注状态更新：**F-3/F-4 闭环**（交付件 R7 注记覆盖正文统计表述）、**F-5 部分闭环**（复核单 33→125 已更正；「§十五」指位笔误注记未涉，留档）、**F-1 维持提示**（run.log 尾行旧文案未随注记处理，重跑或加注即可）、**F-2 维持知情**（Bonferroni 口径表述，注记未涉）。

*测试/质量 · SL-QA-026 补充登记 · 追加写不删原文*
