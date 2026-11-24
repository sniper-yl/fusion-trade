# 复核报告 · SL-QA-062 · 独立复核 SL-DE-095（westock 历史资金流深度探测）· 测试/质量

**产出会话：测试/质量（真独立会话，非 PM/守门人/架构/开发/数据工程自兼、非编排子代理）**

- 单号：SL-QA-062（策略线·测试/质量段；SL-QA 段前最大 SL-QA-061，本单照用无撞号）
- 复核对象：`data/slde095/westock_history_depth_report.json`（mtime 20:21:15）+ `data/slde095/verdict_westock.md`（20:22:07）+ `data/slde095/raw_westock/`（9 份原始返回）+ `scripts/slde095_westock_depth_probe.py`（19:45:51）+ `交付-SL-DE-095-westock历史资金流深度探测-数据工程.md`（20:22:56）
- 对应复核单：`复核单-SL-QA-062-独立复核-SL-DE-095-westock历史深度探测-测试质量.md`（**用户注明"待生成"，本次以用户直接派单指令为复核依据**，见会话记录）
- 本报告 mtime：2026-11-24 上午 CST（晚于交付件 20:22:56，正序成立）
- 取证目录：`data/slqa062/`（`qa_sl062_verify.py` / `qa_sl062_evidence.json` / `qa_sl062_stdout.txt`；同目录 11-15 的 `qa_report.json`/`qa_sl062_readonly.py` 归属 **DS-DE-062**，非本单，本会话未触碰）
- **独立重算原则**：以 `scripts/slde095_westock_depth_probe.py` 源码为真值独立读核 + 本会话从 `raw_westock/` 9 份原始返回独立复算（恒等式/字段/trading_days）+ 重放脚本 verdict 判定逻辑，**不采信**交付件自述结论与守门人粗评。

---

## 总评：**PASS_WITH_CAVEAT**

**一句话结论（人话版）**：这次探测的**数据是真的**——主板 3 票（茅台/平安银行/宁德时代）westock 历史资金流确实能回查到 250 个交易日，主力净流入恒等式 9 条记录全对（误差 0），限频 0 次触发、每次间隔 60~90 秒合规，科创板/北交所的空数据也如实登记、没有编造深度。**但有一个实打实的问题**：按派单 §四的硬规则（5 票抽样全覆盖，缺一 → CONDITIONAL；任一 CONDITIONAL → 总评 CONDITIONAL），这次只覆盖了 4/5（北交所 westock 根本不给数据、科创板只回查到 5 天），**正确的总评应该是 CONDITIONAL，不是交付件写的 SUFFICIENT**。而且交付件自己都把"5 票全覆盖 4/5"标成了"⚠️ 条件性"，却仍以"主判据全过"判了 SUFFICIENT——这是对派单规则的误用。检入的探测脚本 `slde095_westock_depth_probe.py` 一旦真跑，它自己的 verdict 逻辑就会输出 **CONDITIONAL**（"5 票未全完成"）。**独立裁定：本单按派单 §四应为 CONDITIONAL；交付件头版 SUFFICIENT 不合规，须更正（或由守门人书面豁免 5/5 覆盖要求），在此之前守门人不得据此单作为"westock 主线无保留"的依据放行 DA-STR-08。**

---

## §一 执行摘要（按派单 §四 验收硬指标 V1~V6）

| 项 | 派单阈值 | 独立实测 | 独立判定 |
|---|---|---|---|
| **V1 5 票抽样全覆盖** | 5/5 完成，缺一 → CONDITIONAL | **4/5**（sh600519/sz000001/sz300750 全 250 日；sh688801 仅 5 日、梯度未达 T-120；bj833171 depth=0 不提供） | ⚠️ **CONDITIONAL** |
| **V2 历史深度梯度探测完成** | 至少测到 T-120 或找到首个失败点 | 主板 3 票到 T-250（>T-120）；sh688801 首失 T-20；bj833171 首失 T-5 → 各票均已"到 T-120 或找到首失点" | ✅ PASS |
| **V3 字段完整性** | 12 核心字段均 ≥95%，任一 <95% → CONDITIONAL | 交付件口径 10 字段（含 ClosePrice）**每字段 100%**；脚本口径 10 字段（含 code）**code=0%、均 90% <95%**；"12 核心字段"派单未枚举 | ⚠️ **CONDITIONAL（口径歧义）** |
| **V4 主力净流入恒等式** | ≥98% | **9/9 = 100%**（max_abs_diff=0.0） | ✅ PASS |
| **V5 限频触发** | 记录但不设硬阈值 | 0 次，已记录 | ✅ PASS |
| **V6 限频应对合规** | 触发即停、≥60s 间隔 | 未触发；间隔 60~90s（交付件 §四） | ✅ PASS |

**总评（派单 §四规则：任一 CONDITIONAL → CONDITIONAL；任一 FAIL → FAIL）**：V1、V3 均 CONDITIONAL，无 FAIL → **总评 CONDITIONAL**（**非交付件所判 SUFFICIENT**）。

---

## §二 逐项独立核对（不复用交付方数字）

### V1 · 5 票抽样全覆盖 —— ⚠️ CONDITIONAL

独立复算 `westock_history_depth_report.json` 的 `depth_results`：
- **3/5 全梯度**：sh600519 / sz000001 / sz300750 均 earliest=2025-12-05、trading_days=250（T-5/T-120/T-250 三档全过）。
- **1/5 部分**：sh688801 earliest=2026-11-13、trading_days=**5**、note「仅 T-5 有效；T-20/T-40/T-60/T-90/T-120 均空或全零」。
- **1/5 无数据**：bj833171 earliest=null、trading_days=**0**、note「北交所 westock 不提供（T-5/T-0 全空）」。

按派单 §四「5 票抽样全覆盖 | 5/5 完成 | 缺一 → CONDITIONAL」：**仅 4/5 有深度、且其中 1 票（sh688801）梯度未完成**，北交所 bj833171 完全缺失 → **缺一 → CONDITIONAL**。交付件 §五 表格自己也承认「5 票全覆盖 4/5（北交所不提供）| 5/5 | ⚠️ 条件性」，但**未按 §四总评规则降为 CONDITIONAL**，反而以「主判据全过 → SUFFICIENT」放行——**这是对派单 §四的误用**。

### V2 · 历史深度梯度探测完成 —— ✅ PASS

- 主板 3 票实测至 **T-250**（>T-120 阈值）✅；
- sh688801 首失点 **T-20**（T-20~T-120 空/全零）✅（符合「找到首个失败点即停」）；
- bj833171 首失点 **T-5**（T-5/T-0 全空）✅（符合「找到首个失败点即停」）。
- 每票均已「测到 T-120 或找到首失点」→ 指标满足。⚠️ 注：主板 3 票仅实测 T-5/T-120/T-250 三档，**未跑满派单 §三 Step1 九档梯度（T-10/20/40/60/90/180 跳过）**——虽满足 §四验收字面（"至少测到 T-120"），但「精确到日的最早可回查日期」精度下降（跳档粒度）。登记为精度 caveat（见 C-4）。

### V3 · 字段完整性 —— ⚠️ CONDITIONAL（口径歧义）

**"12 核心字段"派单 §三 Step3/§四 从未枚举**（派单只说"12 个核心字段"，未列名）。检入脚本与交付件各用一套 **10 字段**、且互不相同：
- **脚本 CORE_FIELDS**（`slde095_westock_depth_probe.py` L57-61）：`MainNetFlow/JumboNetFlow/BlockNetFlow/MidNetFlow/SmallNetFlow/MainInFlow/MainOutFlow/MainInflowCircRate/EndDate/code`（**含 code 不含 ClosePrice**）。
- **交付件 §3.1**：`…/EndDate/ClosePrice`（**含 ClosePrice 不含 code**）。

独立复算（9 份原始返回）：
- **交付件口径 10 字段：每字段 100%**（90/90），平均 100% —— 每字段 ≥95% ✅；
- **脚本口径 10 字段：`code` = 0%**（9 份记录 record 内均无 code 键，code 是脚本包装层 `call_westock_fund_flow` 注入字段，非 westock 数据字段），平均 **90% <95%** —— **任一字段 <95% → CONDITIONAL**。

实际 westock 记录字段全集（15 个）：`BlockNetFlow/ClosePrice/EndDate/JumboNetFlow/MainInFlow/MainInflowCircRate/MainInflowIndustryRank/MainInflowRank/MainNetFlow/MainOutFlow/MidNetFlow/RetailInFlow/RetailOutFlow/SmallNetFlow/name`——**无 code、无上游 as_of**。

**裁定**：westock **数据字段本身 100% 完整**（净额五档 + 主力流入/流出/占比 + EndDate + ClosePrice 全在），实质达标；但「12 核心字段」规格缺失、脚本与交付件字段清单不一致、脚本口径（含 code）读 90% <95% —— 属**口径歧义**，按 §四严格字面应记 CONDITIONAL，实质缺陷为**规格未对齐**（非数据缺失）。此歧义归交付方/守门人澄清（见 C-2）。

### V4 · 主力净流入恒等式 —— ✅ PASS

独立复算 `MainNetFlow ≈ JumboNetFlow + BlockNetFlow`（误差 ≤1）：**9/9 = 100%**，max_abs_diff = **0.0**（精确成立，浮点无误差）。与交付件 §3.2「9/9=100%」一致。✅

### V5 · 限频触发 —— ✅ PASS

交付件 §四：总调用 16、限频触发 **0 次**、已记录。✅（另：`data/slde095/auto_run_log.txt` 18:12 显示的是 **东财日增量探测** sh.600000 命 `RemoteDisconnected(限流中)`——属东财侧限流，与 westock 探测不同源、不冲突；交付件 §六已如实标注东财日增量 verdict=FAIL「可搁置」。）

### V6 · 限频应对合规 —— ✅ PASS

未触发限频（无需即停应对）；每次调用间隔 60~90s ≥60s（交付件 §四、§八）→ 合规，无 FAIL。

---

## §三 脚本 vs 交付件 verdict 三方矛盾（本单核心发现）

| 来源 | verdict | 依据 |
|---|---|---|
| **检入脚本** `slde095_westock_depth_probe.py` L340 `len(depths)==5` 门禁 | **CONDITIONAL** | 本会话重放：`depths(>0)=[5,250,250,250]` → `len=4`（bj833171 depth=0 被 `if >0` 过滤）→ 走 else 分支「5 票未全完成」 |
| **报告** `westock_history_depth_report.json` | SUFFICIENT | 「主板 3 票中位数 250 ≥120」+ 字段 100% + 恒等式 100% |
| **交付件** §五 | SUFFICIENT | 「主判据全过 → SUFFICIENT；条件项已如实登记，不改变结论」 |

**独立裁定**：脚本 L340 的 `len(depths)==5` 硬门禁**正确编码了派单 §四「5 票抽样全覆盖 5/5 → 缺一 CONDITIONAL」**——脚本逻辑与派单规则一致，会输出 **CONDITIONAL**。报告/交付件**绕过该门禁**（跳过 bj833171 的 0、也未将 sh688801 梯度未完成视为缺一），改以「主板 3 票中位数 250」判 SUFFICIENT。**三方不一致坐实：检入脚本与派单 §四一致（CONDITIONAL），报告/交付件（SUFFICIENT）偏离。按派单 §四总评规则，正确总评 = CONDITIONAL。**

补充：报告 `median_depth_days=250` 本身**数值正确**（全 5 票含 0 排序 `[0,5,250,250,250]` 中位=250，与"主板 3 票中位 250"巧合相等），但报告 `note_median`「中位数取主板 3 票」是**误导性说明**（实际中位数无论取 5 票还是 3 票都是 250）；真正的问题**不在中位数**（250≥120 成立），而在 **V1 全覆盖门禁**（缺一）——交付件将「中位数≥120」与「总评 SUFFICIENT」直接划等号，漏掉了 §四「任一 CONDITIONAL → CONDITIONAL」这条总评规则。

---

## §四 R11 三机械校验

| 校验项 | 结果 | 实测值 |
|---|---|---|
| ① mtime 正序 | ✅ | 派单 `17:59:14` < 报告 `20:21:15` < verdict_westock `20:22:07` < 交付件 `20:22:56` < 本报告 `2026-11-24 上午`（严格正序） |
| ② 首屏真独立署名 | ✅ | 第 3 行「产出会话：测试/质量（真独立会话，非 PM/守门人/架构/开发/数据工程自兼、非编排子代理）」 |
| ③ 证据可复跑 | ✅ | `data/slqa062/qa_sl062_verify.py` 独立复算 + 重放脚本 verdict 逻辑，任何人可重跑（命令见 §五） |

**编号注记（双轨）**：任务号 **SL-QA-062**（SL-QA 段前最大 SL-QA-061，照用）；台账回合号 **QA-096** 自取（落盘前 grep 台账 QA 段实际最大=QA-095，QA-095=DS-QA-085 已被并行会话占用，只增不复用），双轨注记。

---

## §五 可复跑命令（任何人可重跑）

```bash
cd D:/文档/WorkBuddy/FusionTrader

# 1. 独立复算 + 重放脚本 verdict 逻辑（预期：script_verdict_replay.verdict=CONDITIONAL，report=SUFFICIENT）
"C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe" data/slqa062/qa_sl062_verify.py

# 2. 脚本 verdict 门禁读核（L333-350）
grep -n "len(depths)\|CONDITIONAL\|5 票未全完成\|median_depth" scripts/slde095_westock_depth_probe.py

# 3. 报告 verdict 读核
python -c "import json;print(json.load(open('data/slde095/westock_history_depth_report.json',encoding='utf-8'))['verdict'])"

# 4. 9 份原始返回恒等式/字段独立复算（含在 #1）
ls data/slde095/raw_westock/ | wc -l
```

---

## §六 结论：**PASS_WITH_CAVEAT**（独立裁定总评 = CONDITIONAL）

数据层探测**可信、可复跑、无红线违反、无造数**（空=如实置 NULL、北交所=如实"不提供"、未编造深度、未写库、未改 admission、未触 DA-SYS-05、未判 gate、未碰 SL-DE-094、限频合规）；但**头版 verdict 标签不合规**，且存在口径/一致性/精度 caveat。本复核**不采信交付件自述**，独立裁定如下：

| # | caveat | 性质 | 处置建议 |
|---|---|---|---|
| **C-1（核心）** | **交付件头版 verdict=SUFFICIENT 违反派单 §四总评规则**（5 票全覆盖 4/5 缺一 → CONDITIONAL；任一 CONDITIONAL → CONDITIONAL），且与**检入脚本自身 verdict 逻辑**（会判 CONDITIONAL）冲突。**独立裁定正确总评 = CONDITIONAL** | **实质不合规**（verdict 标签误用，直接影响 DA-STR-08 下游决策） | **须交付方/守门人更正**：①交付件头版与 `verdict_westock.md` 改为 CONDITIONAL；**或**②守门人书面豁免「5/5 覆盖」要求并记录理由（如"北交所/科创板非交易池主需求"）。**更正/豁免前，守门人不得以本单作「westock 主线无保留」依据放行 DA-STR-08；PM 实质把关（用户 11-19 要求）须确认此点后才可推进 admission 复签** |
| **C-2** | **字段完整性口径歧义**：派单说「12 核心字段」但从未枚举；检入脚本与交付件各用一套互不相同的 10 字段（脚本含 code 不含 ClosePrice、交付件含 ClosePrice 不含 code）；脚本口径（含 code）读 **90%<95%**（code 系包装层注入、非 westock 数据字段）。westock 数据字段本身 100% 完整 | 规格未对齐（非数据缺失） | 交付方/守门人澄清「12 核心字段」权威清单；脚本与交付件字段清单对齐；`code` 为注入字段不应计入 westock 数据字段完整性 |
| **C-3** | **交付件 §二 vs 报告 sh688801 深度不一致**：交付件写「T-40 重试 2026-09-25→09-24 ✅、earliest=2026-09-24（部分）」；报告写「earliest=2026-11-13、仅 T-5 有效、T-20~T-120 全空」 | 交付件与核心验收件矛盾 | 交付方核实 sh688801 实际有效深度（报告为准：仅 T-5，depth=5），更正交付件 §二 |
| **C-4** | **trading_days 精度**：报告写 250/5，脚本函数 `compute_trading_days_between` 独立复算 **251/6**（工作日含端点）；且用**工作日近似**非真实 A 股交易日历（真实交易日因节假日更少）。均 ≥120 不影响 verdict，但"250 交易日"表述高估 | 精度/口径（非阻断） | 建议改用交易日历（stock_daily 实际交易日）或标注「工作日近似」；trading_days 与脚本函数对齐 |
| **C-5** | **as_of 采集时刻缺失**：派单 §三 Step3.3「as_of 准确性」——westock 记录**无上游采集时刻字段**（as_of 仅包装层代理保存时间 2026-11-23T20:21:15，非 westock 打点），仅有 EndDate=请求日期 | 口径红线相关（平台打点≠交易所 tick，见 PM-326） | 交付方如实标注「历史数据带 EndDate（确认历史日期）、无上游采集时刻」；口径裁定归架构/守门人，本复核不越权 |

### 边界声明（本复核会话未做）

- 未写生产库、未连库（仅只读文件）；未改 `scripts/`、`src/`、`config/`、registry、交付件、取证文件（本单新增仅 `data/slqa062/qa_sl062_verify.py`、`qa_sl062_evidence.json`、`qa_sl062_stdout.txt`）；
- **未触碰** `data/slqa062/` 内 11-15 的 DS-DE-062 旧文件（qa_report.json / qa_sl062_readonly.py）；
- 未判 gate(0/23)、未判 admission、未触 OOS、未改索引主表、未改他人回合、未起子代理；
- **未越权**代判 gate/admission、未代守门人判 DA-STR-08 管道取舍、未代架构判口径——本报告仅给事实 + 独立裁定（按派单 §四总评应为 CONDITIONAL），最终裁定归守门人。

**复核放行 ≠ 守门人 gate ≠ DA-STR-08 admission 复签**；本单结论（CONDITIONAL）须先行更正交付件/或守门人豁免后，方可继续 gate 流程。

---

**依据**：用户派单指令（SL-QA-062，复核单待生成）、`派单-SL-DE-095-…md` §三/§四、`交付-SL-DE-095-…md`、`data/slde095/westock_history_depth_report.json`、`data/slde095/verdict_westock.md`、`data/slde095/raw_westock/*.json`（9）、`scripts/slde095_westock_depth_probe.py`、`scripts/slde095_daily_incremental.py`、`data/slde095/auto_run_log.txt`、`data/slde095/daily_incremental_report_20261123_174640.json`、`01-红线与约束.md` R1/R7/R11、测试质量启动提示词。
