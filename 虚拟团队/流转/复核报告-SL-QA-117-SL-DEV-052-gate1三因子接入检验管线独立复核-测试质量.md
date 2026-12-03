# 复核报告：SL-QA-117 · SL-DEV-052 gate1 三因子接入检验管线独立复核（测试/质量 · 独立重跑）

- **产出会话：测试/质量**（独立会话，接续；R11 唯一合法产出者。先前 12:15 版报告为前次独立产出，已备份 `data/slqa117/prior_report_20261203_1215.md`，本报告为本次独立重跑后的复核结论，内容与前次一致，证据为本会话独立复跑所出）
- 复核对象：**SL-DEV-052 gate1 三因子接入检验管线**（预注册 §八.2，策略线，派单台账 SL-293；索引 #5014）｜ 对应复核单：**SL-QA-117**（`复核单-SL-QA-117-SL-DEV-052-gate1三因子接入检验管线独立复核-测试质量.md`，守门人派发 2026-12-03 11:44:36）
- 本报告 mtime：2026-12-03 12:44（> 复核单 11:44:36，R11 三机械成立）
- 复核基准：`纲领/04-红线与约束.md`（R1–R12 + R11.1 + C1–C8）、`纲领/05-公共条款.md` §四/§八、`纲领/06-协议格式.md` §5、预注册 `gate单-阶段1-gate1-因子级预注册-三因子原料-守门人.md`（§一~§五）、`裁定-SL-AR-030` §R7-二
- **不采信粗评**：`粗评-SL-DEV-052-守门人.md` 为守门人自查（标注「自查，非独立复核」），仅作线索；全部结论以本报告独立复跑/复算为准。
- 复核方式：**本会话独立复跑** `run_gate1_sldev052.py`（EXIT=0，产物逐位一致）+ `verify_counterexamples.py`（EXIT=0，产物逐位一致）+ 原始产物独立读取 + 源码静态实测 + 生产库只读直查（mode=ro&immutable=1）。复跑前后原件已备份（`data/slqa117/qa_backup/`），当前库指纹与 JSON 一致（零写库）。

---

## 一、功能与测试

- 用例通过率：**100%**（5 项重点核全过 + 反例 E-2/R1~R4 全过）
- 全量测试：**已跑**——gate1 管线复跑 **EXIT=0**，产物 JSON **md5=9d9915d9… 与原始逐位一致**（三因子 IC/RankIC/ICIR/t/p/valid/gates/admission + neutralize_diag 全同）；反例复跑 **EXIT=0**，产物 **md5=77764da8… 与原始逐位一致**（E-2/R1~R4 逐字一致）
- 功能缺陷：**无**（FAIL 级 0；4 条非缺陷登记见 §六）

### 独立复跑命令 + 输出原样（可复跑证据）

```bash
# ① gate1 管线复跑（只读生产库，本会话 EXIT=0）
.venv/bin/python data/sldev052/run_gate1_sldev052.py > data/slqa117/qa_rerun_gate1.log 2>&1; echo EXIT=$?
# 实际输出（关键行，原样截取 qa_rerun_gate1.log）
# "F136_dzjy": ic 0.00027494309352077607, rankic -0.004129242668979564, icir 0.0017590533017973523,
#   t_value 0.08558115203385254, valid_periods 2367, p 0.9318066229899542, passed false, G6_IC_decay true
# "F137_pead": ic 0.003607199595273892, rankic 0.00449750667930621, icir 0.02867718843388183,
#   t_value 0.14622554341934074, valid_periods 26, p 0.884916057607962, passed null, G6_IC_decay "pending"
# "F138_gdhq": ic 0.03360086069656184, rankic 0.009980853612640147, icir 0.22017409906198712,
#   t_value 1.357244299348792, valid_periods 38, p 0.18292556439234398, passed null, G6_IC_decay "pending"

# ② 反例复跑（本会话 EXIT=0）
.venv/bin/python data/sldev052/verify_counterexamples.py > data/slqa117/qa_rerun_counterexamples.log 2>&1; echo EXIT=$?
# 实际输出：E-2 ok=true max_abs_diff=0.0 n_valid=11；R1 ok=true oos 729/10/331、panels=0；R2 ok=true bad_hist=1；
#           R3 ok=true 参数逐字一致；R4 ok=true passed_values=[false,null,null]

# ③ 复跑产物 md5（逐位比对：当前==备份==交付声明）
md5sum data/sldev052/gate1_results.json data/sldev052/counterexample_results.json
# 9d9915d9e76cc009aa41a28d0f3bf833  data/sldev052/gate1_results.json
# 77764da8b513453634128d1b49ada268  data/sldev052/counterexample_results.json

# ④ 生产库指纹（复跑前后一致，零写库）
stat -c '%y %s' data/fusiontrader.db
# 2026-12-02 20:22:58.778915832 +0800 4124704768   （与 JSON db_fingerprint_before/after 一致）
```

---

## 二、红线与约束（独立复核）

| 红线 | 结论 | 实测证据（本会话独立复跑/复算） |
|---|---|---|
| **R1**（禁造数） | ✅ 通过 | 中性化 fail_closed **5,190 截面如实剔除不填充**（源码实测：异常→`continue` 且 `neutral_vals` 置 NaN 保留，见 `run_gate1_sldev052.py` L264-278；复跑 neutralize_diag `fail_closed=5190` 逐位复现）；3 处 SQL 谓词实读 `WHERE 事件日 <= ?` params=(ASOF_MAX,)（L69/L81/L111）；零写库（库 mtime/size 实测 2026-12-02 20:22:58.778915832/4,124,704,768 与 JSON 前后一致） |
| **R2**（滑点） | ✅ 不适用 | IS 检验产物，无回测成交 |
| **R3**（跳步/OOS 单次） | ✅ 通过 | OOS 零触碰双证（重点③）；**F-136 方向相反如实登记未翻转重跑**（direction=-1.0 预注册负向，实测 IC +0.000275 方向相反，脚本 L54 预注册值未动，交付件三处登记）；不扩参（窗口/m=457/α 逐字）；OOS 行使计数未消耗 |
| **R4**（指标双管线） | ✅ 通过 | 脚本零改动 `src/indicators/`、`src/factors/`（git status 实测 clean，36 个受跟踪文件零变更）；检验脚本仅落 `data/sldev052/` |
| **R5**（口径对齐） | ✅ 不适用（N-1 豁免） | IS 检验无实时链；复权引用 `src/data/adjust.apply_hfq` 同语义（实测 `hfq=原始价×adj_factor/最新adj_factor`） |
| **R6**（预注册/试验次数） | ✅ 通过 | m=457/α=1.094e-4/窗口逐字（重点⑤）；本单未计新轮数（预注册后首跑，预注册已登记 454→457） |
| **R7**（无实测不采信自述） | ✅ 通过 | 全部结论独立复跑（管线+反例+源码静态+库直查），未采信交付/粗评自述 |
| **R8–R10** | ✅ 不适用 | 不涉交易/计划/模拟盘 |
| **R11**（复核唯一产出者） | ✅ 通过 | 本报告测试/质量独立产出，首屏署名在位；先前 12:15 版亦为测试/质量产出（已备份） |
| **R11.1**（三机械） | ✅ 通过 | 首屏三要素齐（会话/复核对象/对应复核单）；时序：交付 11:13:51 < 粗评 11:42:51 < 复核单 11:44:36 < 报告 12:44 **正序**；可复跑证据在位（命令+输出原样） |
| **R12**（策略线禁 DS） | ✅ 通过 | 单号 `SL-QA-117`/`SL-DEV-052` 均 SL 前缀，全文无 DS 前缀 |

**约束 C1–C8**：C1（技术栈）✅ 符合——numpy/scipy/pandas 均在 requirements.txt 既有栈内（>=1.24/>=1.11/>=2.0），无新依赖；C2 ✅；C3 ✅；C4 ✅（后台验证引擎，结论不阻断）；C5 ✅ 不适用；C6 ✅ 符合（未计迭代轮数，预注册第 0 轮）；C7 ✅ 符合（IS 检验无实时链，N-1）；C8 ✅ 符合（无规范外依赖）。

**抽查**：数据抽查=全量（三因子六门槛全门槛 + 反例全跑复现，0 差异，≥20 条要求已远超）；指标抽查=不适用（本单 IS 检验无盘后/实时双管线，以 R4 零改动替代）；口径校验抽查=E-2 中性化残差独立复算（max_abs_diff=0.0）+ 复权口径源码比对 apply_hfq + 行业 as-of 双路径实测（≥3 项）。

---

## 三、5 项重点核（逐项独立复算）

### ① 三因子六门槛产物数值级逐位 → **全过（可复跑）**

- **独立复跑** `run_gate1_sldev052.py`：EXIT=0，产物 JSON **md5=9d9915d9… 与原始逐位一致**（三因子全键组 + neutralize_diag + 参数全同）。
- 数值级（复跑输出原样，与交付声明逐位一致）：

| 因子 | IC | RankIC | ICIR | t | 有效期数 | p（双侧 t） | admission_input | G6 |
|---|---|---|---|---|---|---|---|---|
| F-136 大宗折溢价 | **+0.000275** | −0.004129 | **+0.001759** | **0.0856** | 2367 | 0.9318 | **False** | True |
| F-137 PEAD SUE | **+0.003607** | +0.004498 | **+0.028677** | **0.1462** | 26 | 0.8849 | **None** | pending |
| F-138 增减持强度 | **+0.033601** | +0.009981 | **+0.220174** | **1.3572** | 38 | 0.1829 | **None** | pending |

- 交付声明值逐位吻合：F-136 IC +0.000275/ICIR +0.001759/t 0.0856；F-137 +0.003607/+0.028677/0.1462；F-138 +0.033601/+0.220174/1.3572。✅ **可复现**（本会话两次独立复跑均逐位一致）。

### ② G6 pending 口径 → **「pending 不表述为通过」成立**

- 源码实测 `_ic_decay`（L393-407）：判据 `n < RECENT(60)+10 = 70` → 返回 `"insufficient data (pending)"`；G6 塌缩为 `"pending"`（非 True）。
- F-137 有效期 **26 < 70**、F-138 **38 < 70** → JSON 实测 `G6_IC_decay="pending"`、`decay_ok=None`、`admission_input.passed=None`（非 True）。
- 交付件行文核验：「G6 IC 衰减对 F-137/F-138 为 pending 不可判，**非通过**，不得表述为通过」——**pending 未被表述为通过**，且 passed=None 非 True。✅ **成立**。

### ③ OOS 零触碰（谓词 + 源存在性双证）→ **双证成立**

- **源存在性（独立库直查 mode=ro）**：三表事件日 >2026-10-30 行数 `stock_dzjy_factor=729 / stock_pead_factor=10 / stock_gdhq_factor=331`——**与反例 R1 声明逐字一致**（OOS 段确有源数据，谓词在起排除作用）。
- **谓词（源码静态实测）**：3 个 loader SQL 均带 `WHERE <事件日> <= ?` + `params=(ASOF_MAX,)`（L69/L81/L111），`ASOF_MAX="2026-10-30"` assert 在位；反例复跑 `sql_predicate_count=5`、`oos_rows_in_factor_panels=0`。
- **结果面**：`oos_rows_in_factor_panels=0`（反例复跑复证）；db fingerprint before==after==当前库实测（零写库且此后无写入）。
- 双证闭合：**有源数据（729/10/331）但被谓词零读入**。✅

### ④ 中性化 as-of 双路径 + fail-closed（5,190 截面）→ **独立复算成立**

- **5,190**：`neutralize_diag.fail_closed=5190`（复跑逐位复现；cross_sections=11,573、neutral_used=706,883、dropped_zero_var_cols=1,629）。
- **fail-closed 剔除不填充**：源码实测异常→`continue`，`neutral_vals` 保持 NaN（L264-278）——缺行业/市值/秩亏截面**如实剔除不填充**（R1 零填充）。
- **双路径**：源码实测历史段（event_date < 2026-11-11）`sw_industry_hist` merge_asof backward `max(entry_date)≤T`（L168-179）+ 现行段 `stock_industry` 快照（`SNAPSHOT_DATE=2026-11-11`，L156-166）；R2 `bad_hist` 检查（历史事件日用快照 → raise AssertionError，L246-248）在位——反例复跑 `bad_hist=1 行将 raise` 复证。
- **独立复算**：反例 E-2 用独立 numpy 重写哑变量 OLS 残差逐位比对 F-138 截面 2026-10-30（n_valid=11）`max_abs_diff=0.0`——**复跑再次复现 0.0**，偏差 <1e-9 判据过。✅（注：E-2 独立复算验证的是中性化残差公式；as-of 行业映射由 R2 反例 + 源码双路径实测覆盖，见 §六登记 4）

### ⑤ 预注册纪律 → **全守**

- **逐字核**：`asof_max=2026-10-30`、`m_value=457`、`bonferroni_alpha=0.00010940919037199125`（独立复算 `0.05/457` 逐位一致）；窗口 F-136/F-138 `horizon_main=20`（horizons 5/10/20）、F-137 `horizon_main=5`（horizons [5]）；方向 F-136 `direction=-1.0`、F-137/138 `+1.0`——与预注册 §二/§三/§五 **逐字一致**；复跑同值。
- **F-136 方向相反登记未重跑**：预注册方向 `direction=-1.0`（脚本 L54 锁定），实测 IC **+0.000275 方向相反**——交付件三处如实登记（首屏/§3.1/§七），**未翻转方向重跑**（R3 合规成立）；admission_input=False。
- **未扩参、未自判**：R3 反例复跑确认 FACTORS/ASOF_MAX/M_VALUE 逐字；admission_input 全 False/None，note「开发只出布尔输入，admission 结论归守门人 gate1 复裁」——**开发未自判 admitted** ✅。

---

## 四、取证与时序核对

- **取证** `data/sldev052/`：4 件全非零（gate1_results 415,353B / run 脚本 26,936B / verify 脚本 10,485B / counterexample_results 1,042B）；原始 4 件 md5 与交付声明逐字一致（9d9915d9 / 08f3f8c3 / 45f5ea3d / 77764da8）且已备份 `data/slqa117/de_evidence_original/`。
- **本会话取证** `data/slqa117/`：原件备份 4 件 + 复跑备份 4 件（qa_backup/）+ 复跑 log 2 件（qa_rerun_gate1.log / qa_rerun_counterexamples.log）+ 先前报告备份，均可复跑。
- **mtime 时序**：交付 11:13:51 < 粗评 11:42:51 < 复核单 11:44:36 < 报告 12:44 **正序**。
- **三必答**：3/3 齐全（数据口径声明 / 指标来源声明 / 未成交记录——事件研究前向收益非实际成交，如实登记）；交付首行「# 交付：SL-DEV-052」非拷贝。

---

## 五、复跑诚信说明

复跑会覆写 `data/sldev052/gate1_results.json` / `counterexample_results.json`——覆写前已完成原件备份与独立读取（md5 核验一致），且复跑产物与原始**逐位一致**（9d9915d9 / 77764da8），证据链闭合；交付原始证据以 `data/slqa117/de_evidence_original/` 为准保全。

---

## 六、登记项（不阻断）

1. **C-1 · 报告取号**：本单为 SL-QA-117 独立复核，台账回合沿用先前 QA-188（SL-QA-117 任务）先例；本报告为独立重跑复核，不重复取号（台账回合号与任务单号两个命名空间）。
2. **C-2 · G4 单调性诊断**：三因子 G4_monotonic_diag 均 False（非单调），交付件已声明「诊断不卡准入」（预注册 §四：分层单调性为诊断指标，非硬门槛）；gate1 复裁时作诊断参考，非缺陷。
3. **C-3 · F-137/F-138 样本稀薄**：有效期数 26/38 远低于 F-136 2367，G6 pending 根源；交付遗留 1 已如实登记，归守门人 gate1 复裁考量（非本单可修）。
4. **C-4 · E-2 复算范围说明**：E-2 独立 numpy 复算验证的是中性化残差公式（逐位 0.0）；as-of 行业映射（双路径）由 R2 反例 + 源码实测覆盖，二者互补共同覆盖「中性化 as-of + fail-closed」复核重点。

---

## 七、结论

**放行（PASS）**。

- **核心判定**：5 项重点核**全部独立复跑通过**——①六门槛数值逐位（IC/RankIC/ICIR/t/p 全过 + 复跑逐位可复现）②G6 pending「不表述为通过」成立（26/38<70 判据源码实测 + admission=None）③OOS 零触碰双证成立（源 729/10/331 存在 + 谓词零读入 + 指纹一致）④中性化 5,190 fail-closed + as-of 双路径 + E-2 独立复算 0.0 复现 ⑤预注册逐字全守（m=457/α=1.094e-4/窗口 + F-136 方向相反登记未重跑 + 未自判 admitted）。反例 E-2/R1~R4 复跑与原始逐字一致。**红线 0、FAIL 级缺陷 0、零写库、零扩参、零 OOS 触碰**。
- **不阻断**：4 条登记（取号沿用/G4 诊断口径/样本稀薄/E-2 范围）均不推翻核心结论。
- **三因子 gate1 检验产物结论**：F-136 admission_input=**False**（G1/G2/G3 FAIL + 方向相反）；F-137/F-138 admission_input=**None**（G6 pending 不可判，**非通过**）。三因子均未过六门槛、**0 因子可采信**。

**复核放行 ≠ gate1 裁定**——admission 结论、gate 单、OOS 行使权决策**归守门人 gate1 复裁**（本复核只判检验产物正确性与纪律合规）。

—— 测试/质量 · SL-QA-117 · 2026-12-03 12:44
