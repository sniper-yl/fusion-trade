# 复核报告 · SL-QA-121 · SL-DEV-055 因子衰减持续监控 + 替换建议独立复核

【复核报告】
产出会话：测试/质量（独立会话，接续） · 2026-12-10 18:15 +0800
复核对象：SL-DEV-055（索引 #5020）交付件 + 取证 `data/sldev055/` + 只读库内实测
对应复核单：复核单-SL-QA-121-SL-DEV-055-因子衰减持续监控-替换建议独立复核-测试质量.md（mtime 2026-12-10 17:49:26 +0800）
本报告 mtime：写入时刻 2026-12-10 18:15 +0800（晚于复核单，满足 R11.1 时序）
独立复跑取证：`data/dsqa121/`（QA 独立目录，未覆盖开发取证）

> **独立性声明（R11）**：本报告由测试/质量会话独立产出，不采信守门人粗评（自查）与开发自述；`verify_output.txt` / `selftest_output.txt` 仅作对照，所有结论由 QA 自跑脚本或自写探针得到。

---

## 三层结论

**事实（独立实测可证）**
1. **反例脚本独立复跑**：`.venv/bin/python data/sldev055/verify_counterexamples.py` → `VERIFY_EXIT=0`、`SUMMARY 10/10 PASS`（R1a 输入快照 snap0==snap1==now、R1b 源码零写路径、R1c 产物全落 data/sldev055/、R2a/R2b 覆盖与指纹偏离均 raise、R3a~R3d 告警对账、E-4 六件非空）。
2. **配置指纹独立重算**（QA 自写探针，不读自报）：由 `monitor_config.json` 的 `threshold=0.5 / recent=60 / early=126 / min_cross_section_n=30 / horizon=5` 按 sort_keys+紧凑 JSON 重算 sha256 = `c3806e4a79a0b3ff6639c67612e8068edc82d4b014aeb55a0eba47ef5c563099`，与记录指纹及复核单期望三者逐字一致。
3. **告警对账独立复算**（QA 自写探针，不调用 verify 的判定）：`status_counts={pending:14, decayed:202, healthy:158, stable:80}`（合计 454）；decayed 集合 == alerted 集合（202==202），漏报 0 / 多报 0；`pending_in_alerts=0`；202 条目字段齐全（因子/衰减幅度/触发期/阈值齐全）；`decay<0.5` 计数 202 == 告警数；告警触发期最大 **2026-09-30**（≤2026-11-06 封存线）。
4. **advisory 边界独立复算**：`replacement_suggestions_20261210T093308Z.json` 202 组全部 `advisory:true`，`any_actionable=false`。
5. **IC/G6 全量独立复算**（QA 自写探针从 1.67GB cube memmap + fwd5 npz 重算 454×200 逐期 Pearson IC，再按 `validation._cross_section_ic_decay` 判 G6）：`n_checked=454 ic_match=407 skipped=12 g6_match=435 g6_total=440 diverged=35 g6_bad=5 g6_bad_subset_of_diverged=true` —— 与开发 selftest 自查逐字一致。
   - 调试留痕：QA 首版探针误把非有限单元格的零填充计入方差，导致 ic_match=0；定位后改为「仅在有效单元格累计协方差/方差」重跑，得到上述一致结果。此为 QA 探针自身缺陷，已修正，非交付缺陷。
6. **IC 单点同口径复算**：`alpha101_015` 第 137 期，`cross_sectional_ic_one_period(min_n=30)` 返回 `n=3714 ic=-0.04027659298111651`，QA 手算 `np.corrcoef` 同值（diff<1e-12）。
7. **alpha158 分歧根因独立核验**：35 个 diverged **全部**为 `alpha158_rolling_{5,10,20,30,60}_{roc,std,beta,rsqr,resi,corr,cord}`（7 后缀 ×5 窗口=35），非 alpha158 因子分歧 **0**；5 项 G6 布尔偏离全部落在 diverged 集合内。时点证据：`gate1_results_v2.json generated_at=2026-11-23T15:13:20`，cube 与 fwd5 mtime 均 **2026-11-27T18:34**（晚于旧快照），cube/periods=200、数据段 2010-02-26→**2026-09-30**。开发「cube R-1 空洞修复晚于 gate1 快照、偏离仅限带空洞 alpha158 滚动因子」的解释**与实测时序和集合模式一致、成立**。
8. **零写库 / OOS 边界**：监控源码 `INSERT/UPDATE /DELETE/to_sql` 命中 **0**；连接串 `sqlite3.connect("file:%s?mode=ro" % DB, uri=True)` + `PRAGMA query_only=ON`；QA 复核前后 PROD md5 均 `2bfe5705c132037b8e90a7044e86991a`（未写）。数据段止 2026-09-30、告警期止 2026-09-30，未越 2026-11-06 封存线，未触 #409 OOS 窗口（12-11~12-18）。

**推断（基于事实的分析，非实测结论）**
1. `pending`（14 因子，样本不足/分母 0）不可判，不进告警集合、未误报为通过——与复核单要求一致。
2. G6 对拍 435/440 中 5 项布尔偏离是 alpha158 旧快照口径差异的下游表现，已落入同一 diverged 集合；本监控以 cube 现口径为准，属登记项而非口径漂移（R5 指纹锁定 + 偏离即 raise 已独立坐实）。
3. 阈值 `0.5/60/126/30/5` 沿用 G6 既有口径，非本单新设；但按粗评 §三-3 / 复核单登记项，是否需回预注册锚定由守门人 gate 复裁。

**未知（未实测/不在本单范围）**
1. #409 OOS 一次性判定权（12-11~12-18）属守门人，本复核不触碰、不预判。
2. 本复核不判 gate/admission；202 组替换建议是否放行、alpha158 分歧是否构成实质分歧归守门人 gate 复裁。
3. 旧 `gate1_results_v2.json` 快照不重算（cube R-1 修复后已过时）；h20 数据不在本单范围。

---

## 一、判据逐条（E1~E4 + 反例 R1~R3）

| 判据 | 结论 | 关键独立实证 |
|---|---|---|
| E1 持续监控 | PASS | 454 因子逐期 IC 矩阵独立复算 200 期；decayed 202 / stable 80 / healthy 158 / pending 14 |
| E2 告警 | PASS | decayed 集合 == alerted 集合（202==202），漏报/多报=0，字段齐全，pending 不进告警 |
| E3 替换建议 | PASS | 202 组全部 advisory:true，无自动动池 |
| E4 取证齐全 | PASS | 10 件顶层取证均非零；QA 独立 10/10 反例复跑；源码快照一致 |
| R1 零动池 | PASS（拒） | 源码零 INSERT/UPDATE/DELETE/to_sql；只读 URI+query_only；snap0==snap1==now；PROD md5 未变 |
| R2 口径锁定 | PASS（拒） | 命令行覆盖、指纹偏离阈值 0.5→0.4 均 raise；指纹重算三重一致 |
| R3 不漏报 | PASS | 202==202，逐因子漏报/多报=0；decay<阈值 202==告警 202 |

**功能缺陷**：无阻断级缺陷。

---

## 二、红线与约束（独立复核）

**复核单 ①~⑤ 重点核**
- ① 仅提示不自动改池：通过（零写路径 + 只读 URI + 输入快照一致 + 202 组 advisory）。
- ② 告警不漏报：通过（QA 自写对账 202==202、漏报/多报 0、字段齐全、pending 排除）。
- ③ 口径不漂移：通过（指纹三重一致、R2a/R2b 偏离即 raise）。
- ④ 替换建议仅建议：通过（202 组全 advisory，零自动动池）。
- ⑤ 零 OOS / 零写库：通过（数据/告警止 2026-09-30 < 2026-11-06，PROD md5 未变）。

**红线逐条（R1–R12 + R11.1）**：R1 通过（无造数；合成/旧快照差异如实登记）/ R2 通过（OOS 边界未越）/ R3 通过（N/A，未消耗 OOS 与迭代轮次）/ R4 通过（仅提示不自动动池，语义死线守住）/ R5 通过（口径指纹锁定、无第三套复权口径）/ R6 通过（N/A）/ R7 通过（取证齐全、可复跑）/ R8 通过（N/A）/ R9 通过（N/A）/ R10 通过（N/A）/ R11 通过（本报告独立产出，mtime 18:15 > 复核单 17:49:26）/ R11.1 通过（首屏三要素齐 + 时序成立）/ R12 通过（策略线 SL 前缀正确）。**红线触碰：0 条。**
**约束逐条 C1–C8**：全部符合（未改指标/因子既有逻辑、未引入规范外依赖、未写库）。**约束违反：0 条。**

**数据抽查**：QA 独立重算全量 454×200 IC + 454 G6 + 202 告警/202 建议 + 指纹 + 时点证据（6+ 项），未发现造数/漏报/静默改判。
**指标抽查**：逐期 IC 照 `cross_sectional_ic_one_period`、衰减照 `_cross_section_ic_decay` 既有口径，源码零改；单点复算同值。
**口径校验抽查**：ic_match=407 / g6_match=435/440 / diverged=35 / g6_bad 5 项全为 diverged 子集，与自查逐字一致。

**产品视角评审**：是否符合产品定义：是（持续监控+告警+仅建议替换闭环按派单 E-1~E-4 实现）；业界最佳实现对照：【适配】G6 同口径复用、只读 memmap/npz、advisory 边界与指纹锁定；易用性/可用性：达标（202 告警不漏、pending 不误报、分歧根因可追溯）。

---

## 结论

**PASS（放行，供守门人 gate 复裁）** —— E1~E4 全过、反例 R1~R3 全拒、红线 0 触碰、约束 0 违反；QA 全量独立复跑与自查逐字一致，告警集合对账零漏报，advisory 边界守住，alpha158 分歧根因核验成立。

**登记项 / CAVEAT（不阻断，供 gate 复裁）**
1. **alpha158 分歧根因核验成立**：35 个 diverged 全为带空洞的 alpha158 滚动因子（7 后缀×5 窗口），非 alpha158 分歧 0；gate1 快照 11-23 早于 cube 重建 11-27；5 项 G6 布尔偏离全为 diverged 子集。QA 判定解释为**事实成立**，但是否构成实质分歧仍由 gate 复裁。
2. 阈值 `0.5/60/126/30/5` 为 G6 既有沿用、非本单新设；是否回预注册锚定由 gate 复裁。
3. 监控代码为新增未提交，结案时由守门人统一 commit。
4. QA 首版探针零填充计入方差的自身缺陷已定位并修正（见事实 5 留痕），不影响交付结论。

本复核**不判 gate / admission**、**不触 #409 OOS 一次性判定权**、不改索引/台账/复核单/粗评；仅出本报告与 QA DONE 回执。

---

## 附录：命令与输出（独立实测原文摘录）

```
$ .venv/bin/python data/sldev055/verify_counterexamples.py
[PASS] R1a 输入快照运行前后一致 — snap0==snap1==now: True
[PASS] R1b 监控源码无池写入路径 — 命中词: 无；只读URI+query_only: True
[PASS] R2a 命令行覆盖阈值 → raise（exit=1, [R2] 命中=True）
[PASS] R2b 配置指纹偏离（0.5→0.4）→ raise（exit=1, [R2] 命中=True）
[PASS] R3a decayed 因子集合 == 告警集合 — decayed=202 alerted=202 equal=True
[PASS] R3b 逐因子对账：漏报=0 多报=0
[PASS] R3c 告警条目必含 因子/衰减幅度/触发期/阈值 — 202 条目字段齐全
[PASS] R3d decay<阈值因子数 == 告警数（202==202）
[PASS] E-4 证据文件齐全且非空（6 件）
== SUMMARY: 10/10 PASS ==

$ .venv/bin/python data/dsqa121/qa_probe.py   # QA 自写探针
config match true  fp=c3806e4a79a0b3ff…c099
alerts status_counts={pending:14,decayed:202,healthy:158,stable:80} decayed=202 alerted=202 missing=0 extra=0
       pending_in_alerts=0 fields_ok=true n_below_threshold=202 max_trigger_period=2026-09-30
advisory n_groups=202 all_advisory=true any_actionable=false
ic_g6 n_checked=454 ic_match=407 skipped=12 g6_match=435 g6_total=440 diverged_n=35
       diverged_all_alpha158=true non_alpha_diverged=[] g6_bad_n=5 g6_bad_subset_of_diverged=true
timing gate1_generated_at=2026-11-23T15:13:20 cube_mtime=2026-11-27T18:34:48 fwd5_mtime=2026-11-27T18:34:49
       meta_periods=('2010-02-26','2026-09-30',200)

$ .venv/bin/python -c "…alpha101_015 第137期…"
factor alpha101_015 period 137 n=3714 validation_ic=-0.04027659298111651 manual_ic=-0.04027659298111651 match True

$ grep -cE 'INSERT|UPDATE |DELETE|to_sql' data/sldev055/monitor_factor_decay.py → 0
$ grep -n 'mode=ro|query_only' … → 408:sqlite3.connect("file:%s?mode=ro" % DB, uri=True)  409:PRAGMA query_only=ON
$ md5sum data/fusiontrader.db → 2bfe5705c132037b8e90a7044e86991a（复核前后未变）
$ max(trigger_period) over alerts.jsonl → 2026-09-30
```

**QA 改动文件清单**：新增本报告；`orchestrator/v1/sessions/qa/DONE_SL-DEV-055.md`；台账 SL-QA-121 回合；`data/dsqa121/`（独立取证 + qa_probe.py）。未改代码/交付件/复核单/粗评/索引/流水；未判 gate；未 commit/push。
