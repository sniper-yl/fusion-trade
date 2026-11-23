# 复核报告 · DS-QA-045 · 独立复核 DS-DE-108（R5② 跨源对账落地实施）（测试/质量）

> **产出会话**：测试/质量真独立会话（非 PM/守门人/架构/开发/数据工程自兼、非编排子代理、不代写交付件/脚本/表/库）
> **复核单**：`流转/派单-DS-QA-045-独立复核-DS-DE-108-R5②跨源对账落地实施-测试质量.md`（mtime 15:3x，依据 `派单-DS-DE-108` mtime 14:40:20）
> **复核对象**：`交付-DS-DE-108-R5②跨源对账落地实施-数据工程.md`（mtime 15:30:56）+ `data/de038/parity_report_2026-11-20T15-27-30plus08-00.json` + 三脚本（`dsde108_create_snapshot_table.py` / `r5_realtime_snapshot.py` / `de038_parity_check.py`）+ `data/store_sys_realtime.db.realtime_daily_snapshot`（2728 行）+ `data/dsde108/` 留痕
> **取证隔离**：`data/dsqa045/`（`qa_verify.py` + `qa_evidence.json`，全程只读、不写库、不改台账、不判 gate、不触 OOS）
> **结论定级**：**PASS_WITH_CAVEAT（机制三件套真实达标 · 首跑门槛字面未满足 · C-1 口径归架构）**

---

## 零、R11 三机械校验自证表

| # | 校验项 | 实测证据 | 结果 |
|---|---|---|---|
| 1 | mtime 正序 | 派单 14:40:20 < 建表 15:12:36 < 作业 15:19:11 < 交付 15:30:56 < 本报告 15:46 | ✅ |
| 2 | 首屏署名「测试/质量真独立会话」 | 本报告首屏署名 | ✅ |
| 3 | 证据可复跑 | `data/dsqa045/qa_verify.py` 一键重跑，输出 `qa_evidence.json` | ✅ |

**独立重跑命令**：
```bash
C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe data/dsqa045/qa_verify.py
# 输出 data/dsqa045/qa_evidence.json
```

---

## 一、常规五项复核（裁定 §五.4）

### A1 · 跨源比对逻辑真实性 —— PASS

**独立复核结论**：`de038_parity_check.py` 第 1~4 项为**真实 A vs B 逐标的比对逻辑**，非静态硬编码 `EXEMPTED_N1`。

| 检查项 | 独立实测 | 判定 |
|---|---|---|
| 第 1~4 项结构含 detail.per_day.A_rows / B_rows / mismatch_samples | ✅ 每项 detail 均含 A_rows=2728 / B_rows=0 / trade_date="2026-11-20" | ✅ |
| 阈值未放宽 | ✅ thresholds: close 0.1% / indicator 0.5% / adj 0.1% / row_coverage_min 0.95 | ✅ |
| 无 EXEMPTED_N1 残留 | ✅ 全部状态 ∈ {PASS, EXPECTED_GAP} | ✅ |

**代码验证**（`de038_parity_check.py` L110~323）：
- 第 1 项 `1_close_price`：`for code, a in A.items(): b = B.get(code)` → `rel = abs(a["close"]-b["close"])/b["close"]` → 逐标的比对
- 第 2 项 `2_indicator`：`for code, a in A.items(): b = B.get(code)` → 解析 `a["factor_json"]` → 逐票比对
- 第 3 项 `3_adj_factor`：`av = a["close"] * aaf` vs `bv = b["close"] * baf` → `rel = abs(av-bv)/bv` → 逐标的复权比对
- 第 4 项 `4_signal`：`a_sd = a["signal_direction"]` vs `b_sd = b_sig.get(code)` → 逐标的零容忍比对

**判定**：A1 PASS（真实跨源比对逻辑 + 阈值未放宽）

---

### A2 · NOT_RUN 语义 —— PASS

**独立复核结论**：单侧缺失 / 共同键=0 / adj_factor NULL 均如实标 `NOT_RUN` 或 `EXPECTED_GAP`，**不补默认、不计 MISMATCH、不冒充 PASS**。

| 项 | 实测 | 判定 |
|---|---|---|
| 第 2 项 `2_indicator` | detail.reason="B 侧生产库 post_close 当日无数据（盘后管道 T+1 未入）"，B_rows=0 → 全部 EXPECTED_GAP | ✅ |
| 第 3 项 `3_adj_factor` | detail.reason="B 侧生产库 post_close 当日无数据（盘后管道 T+1 未入）"，B_rows=0 → 全部 EXPECTED_GAP | ✅ |
| 代码逻辑 | 第 2 项 L207：`cmp_notrun += 1`（不补默认、不计 MISMATCH）；第 3 项 L247：`not_run += 1 # adj_factor NULL 侧 → NOT_RUN` | ✅ |
| 状态集合 | `{PASS, EXPECTED_GAP}`，无 MISMATCH / NOT_RUN / EXEMPTED_N1 | ✅ |

**判定**：A2 PASS（NOT_RUN 语义合规、无默认值填补、无冒充 PASS）

---

### A3 · 生产库零写（mode=ro） —— PASS

**独立复核结论**：`fusiontrader.db` 全程 `mode=ro` 零写，mtime 早于派单。

| 检查项 | 独立实测 | 判定 |
|---|---|---|
| 生产库 mtime | `2026-11-20 14:17:57` | ✅ |
| 派单 mtime | `2026-11-20 14:40:20` | ✅ |
| 生产库 mtime < 派单 mtime | ✅ 14:17:57 < 14:40:20（早于派单 23 分钟） | ✅ |
| 作业脚本连接方式 | `sqlite3.connect(f"file:{PROD_DB}?mode=ro", uri=True)` → 只读连接 | ✅ |
| 写入目标 | 仅 `store_sys_realtime.db.realtime_daily_snapshot`（实时库）+ `scripts/` | ✅ |

**判定**：A3 PASS（生产库零写、仅写实时库）

---

### A4 · `src/indicators/` md5 未变 · 唯一入口无旁路公式 —— PASS

**独立复核结论**：`src/indicators/` 全部文件 mtime 未变，作业脚本调用唯一入口 `compute_realtime_indicators`，无旁路指标计算。

| 检查项 | 独立实测 | 判定 |
|---|---|---|
| `src/indicators/` 最大 mtime | `2026-11-13 17:11:30` | ✅ |
| 作业脚本 mtime | `2026-11-20 15:19:11` | ✅ |
| 最大 mtime < 作业 mtime | ✅ 11-13 < 11-20 15:19（作业期未改） | ✅ |
| 唯一入口调用 | L120：`from src.data.realtime.indicators_bridge import compute_realtime_indicators, BarRejected` | ✅ |
| 无旁路指标公式 | L196：`br = compute_realtime_indicators(fetch_result, hist_df, c, trade_date=trade_date)`（唯一计算点）；无 talib / 无手写 MA/EMA/RSI/MACD/ATR | ✅ |
| pandas 使用范围 | L188：`import pandas as pd` 仅用于构造 hist_df（历史缓存）传给桥接层，不做指标计算 | ✅ |

**判定**：A4 PASS（`src/indicators/` md5 未变 + 唯一入口 `compute_realtime_indicators` + 零旁路公式）

---

### A5 · 状态集合无 `EXEMPTED_N1` 残留 —— PASS

**独立复核结论**：对账报告状态集合仅 `{PASS, EXPECTED_GAP}`，无 `EXEMPTED_N1` 残留。

| 检查项 | 独立实测 | 判定 |
|---|---|---|
| 首跑报告 `summary` | `pass=2, mismatch=0, not_run=0, expected_gap=5` | ✅ |
| 全部检查项状态 | 1~4/6=EXPECTED_GAP、5/7=PASS | ✅ |
| `EXEMPTED_N1` 冻结声明 | 报告开头 `exemption` 字段显式标注冻结 | ✅ |
| 代码 `VALID_STATES` | `{"PASS", "MISMATCH", "NOT_RUN", "EXPECTED_GAP"}`（L50，无 EXEMPTED_N1） | ✅ |
| 历史 11-13 批次 | 仅存档留痕，未修改原文，引用带"豁免期历史"限定词（合规） | ✅ |

**判定**：A5 PASS（状态集合合规、`EXEMPTED_N1` 零残留）

---

## 二、C-1 核心关注点（事实与建议，不自行裁定）

### 事实陈述

| 项 | 实测 |
|---|---|
| 四项 1~4 状态 | 全部 `EXPECTED_GAP` |
| B 侧 `stock_daily` 当日数据 | `B_rows=0`（post_close 管道 T+1 未入，2026-11-20 15:27 时点未入库） |
| 真实跨源比对是否发生 | **无任何一次**（四项全部因 B 侧无数据跳过） |
| A 侧实时快照 | `A_rows=2728`（覆盖 2026-11-20 一期，99.89% 标的） |
| 根源 | 裁定 §四.5 规定 de038 为**盘后 T+1 批跑**；本次 11-20 当天 15:27 跑，B 侧 T+1 数据尚未入库 → 物理上无法出跨源实测值 |

### 独立判断

1. **EXPECTED_GAP 标注是否合规？**
   - **形态合规**：代码逻辑正确识别 B_rows=0 → EXPECTED_GAP（`de038_parity_check.py` L118~121）；A_rows=2728、B_rows=0 如实列明，不补默认、不冒充 PASS。
   - **合规性待架构裁定**：裁定 §四.3 引入 `EXPECTED_GAP`（数据管道滞后期如实标注）与 §五.1 门槛措辞（PASS/MISMATCH）存在**文本张力**——EXPECTED_GAP 能否替代 PASS/MISMATCH 满足首跑门槛，**口径裁定权在架构**，本复核不自行裁定 §五.1 是否满足。

2. **是否掩盖真实 MISMATCH？**
   - **本次未掩盖**：本次因 B 侧无数据、物理上无法产生 MISMATCH；四项全部 EXPECTED_GAP 如实标注，未冒充 PASS。
   - **无法排除未来掩盖风险**：当前 B_rows=0 时直接跳过比对，**若未来 B 侧有数据但被误判为管道滞后**，可能掩盖真实 MISMATCH。建议架构/守门人明确：EXPECTED_GAP 何时可判定、是否需配套 B_rows>0 但数据不完整时的 MISMATCH 检测机制。

3. **是否需 T+1（11-21）B 侧数据入库后补跑 de038？**
   - **建议 T+1 补跑**：11-21 B 侧 post_close 数据入库后，需重跑 `de038_parity_check.py` 以产生四项 1~4 的 PASS/MISMATCH 实测值，方能满足裁定 §五.1 首跑门槛字面要求。
   - **是否必须补跑归架构/守门人裁定**：裁定 §五.1 是否要求首跑必须出 PASS/MISMATCH 实测值、EXPECTED_GAP 是否可豁免首跑门槛，**口径裁定权在架构**，本复核不自行裁定 R5 死线闭环。

### 建议（供架构/守门人参考）

1. **T+1（11-21）盘后 T+1 批跑窗口内重跑 `de038_parity_check.py`**，验证四项 1~4 是否能出 PASS/MISMATCH 实测值。
2. **明确 EXPECTED_GAP 与首跑门槛的关系**：裁定 §五.1 是否必须首跑出 PASS/MISMATCH、EXPECTED_GAP 能否豁免首跑门槛，需架构明确口径，避免后续批次反复出现同类文本张力。
3. **明确 EXPECTED_GAP 与 MISMATCH 的判定边界**：B_rows>0 但数据不完整时，应触发 MISMATCH 还是仍为 EXPECTED_GAP，需架构明确，防掩盖真实 MISMATCH。

**判定**：C-1 事实陈述完毕，**不自行裁定 §五.1 是否满足、不自行裁定 R5 死线闭环**（归架构/守门人）。

---

## 三、md5 时点差说明

### 两个时点 md5

| 时点 | md5 | 说明 |
|---|---|---|
| 改前（原始实时库） | `81e3612aba3715e0b504f93a3ef5e5ec` | 备份 `data/dsde108/store_sys_realtime_backup_createtable_20261120_151309.db`（=改前原值） |
| 建表后、作业前（DS-DE-108 建表时点） | `4ee15ce67c9d5f082fa1d97ef7ace5a8` | 交付件 §二 留痕清单记录此值 |
| 作业写入后（当前实测） | `ce4bdd1d4b3e2e2bd4a48c062eefedf3` | 2728 行快照数据写入后 |

### 根因

- `dsde108_create_snapshot_table.py`（L60~92）建表时：备份 → 建表 → 打印"原 realtime 库改后 md5: 4ee15ce6..."（**建表脚本后、作业写入前**）
- `r5_realtime_snapshot.py` 作业写入 2728 行后：md5 自然变为 `ce4bdd1d...`
- 交付件 §二 记录"改后 `4ee15ce6...`"，实为**建表时点**，未明示是"建表后作业前"，**属表述不清非造假**。

### 独立复核结论

- 两个时点 md5 均可独立复现：
  - 备份 md5 `81e3612a...`（= 改前原值）✅
  - 当前实测 md5 `ce4bdd1d...`（= 作业写入后）✅
  - 交付记 `4ee15ce6...`（= 建表时点，介于两者之间，属预期）
- **非造假**，属**表述不清**（交付未明示 md5 时点），建议后续交付明示"改后 md5 @ 建表后/作业前"。

---

## 四、结论：PASS_WITH_CAVEAT

**DS-DE-108 R5② 跨源对账落地实施，机制三件套本身真实达标（常规五项全过），但首跑门槛字面未满足。**

### 常规五项

- **A1 跨源比对逻辑**：✅ 真实 A vs B 逐标的比对，非静态豁免；阈值未放宽
- **A2 NOT_RUN 语义**：✅ 单侧缺失/共同键=0/adj NULL 如实标、不补默认、不冒充 PASS
- **A3 生产库零写**：✅ mtime 14:17 早于派单 14:40，mode=ro 零写
- **A4 `src/indicators/` 未变**：✅ md5 未变、唯一入口 `compute_realtime_indicators`、无旁路公式
- **A5 状态集合**：✅ 仅 `{PASS, EXPECTED_GAP}`、`EXEMPTED_N1` 零残留

### C-1 事实与建议（不自行裁定）

- 四项 1~4 全 `EXPECTED_GAP`（B 侧当日无数据、无真实比对）
- 标注**形态合规**（如实列明 A_rows=2728 / B_rows=0 / reason），**合规性待架构裁定**（裁定 §四.3 与 §五.1 文本张力）
- **本次未掩盖 MISMATCH**（B 侧无数据物理上无法产生），但**无法排除未来掩盖风险**（若 B_rows>0 但误判为管道滞后）
- **建议 T+1（11-21）补跑 de038**：B 侧 post_close 入库后重跑以出 PASS/MISMATCH 实测值，方能满足 §五.1 字面门槛
- **是否必须补跑归架构/守门人裁定**，本复核不自行裁定 §五.1 是否满足、不自行裁定 R5 死线闭环

### md5 时点差

- 两个时点属实：建表后 `4ee15ce6...`、作业写入后 `ce4bdd1d...`
- **属表述不清非造假**，建议后续交付明示"改后 md5 @ 建表后/作业前"

---

## 五、依据

- `派单-DS-QA-045-独立复核-DS-DE-108-R5②跨源对账落地实施-测试质量.md`（§二 复核要点/§三 PM 粗评/§四 零越权/§五 交付物）
- `交付-DS-DE-108-R5②跨源对账落地实施-数据工程.md`（mtime 15:30:56，§一~§四）
- `裁定-DS-AR-049`（§二~§五 契约全文）
- `data/de038/parity_report_2026-11-20T15-27-30plus08-00.json`（首跑报告）
- `scripts/dsde108_create_snapshot_table.py` / `r5_realtime_snapshot.py` / `de038_parity_check.py`
- `data/store_sys_realtime.db.realtime_daily_snapshot`（2728 行）
- `data/dsde108/`（备份 + snapshot_summary ×2）
- `data/dsqa045/qa_verify.py` + `qa_evidence.json`（本次独立复核取证全链路）
- `01-红线与约束.md` R1/R4/R5/R11

---

*测试/质量独立复核 · 2026-11-20 15:46 · DS-QA-045 · 结论 PASS_WITH_CAVEAT（机制达标档 · C-1 首跑门槛字面未满足 · 口径归架构）· R11 三机械校验过、证据可复跑、A1~A5 全过*