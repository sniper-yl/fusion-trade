# 复核报告 · DS-QA-051 · 独立复核 DS-DE-118（DA-STR-21 财报公告日增量管道自动调度落地）（测试/质量 · 系统线）

> **产出会话**：测试/质量真独立会话（非 PM/守门人/架构/开发/数据工程自兼、非编排子代理、不代写交付件/脚本/台账）
> **复核单**：`派单-DS-QA-051-独立复核-DS-DE-118财报公告日自动调度落地-测试质量.md`
> **复核对象**：`交付-DS-DE-118-DA-STR-21财报公告日增量管道自动调度落地-数据工程.md`（mtime 2026-11-21 20:25:43）+ `派单-DS-DE-118`（§三/§四）+ `裁定-DS-AR-051` §四 10 条 + `data/dsde118/` 全证据 + `data/slde090r/run_20261121_202116.json` + `scripts/dsde118_*.py` + Windows 计划任务 `FusionTrader-DSDE118-DisclosureScheduler` 实况
> **取证隔离**：`data/dsqa051/`（`qa_verify.py` + `qa_evidence.json` + `s3_rerun_driver.py` + `s3_rerun.json` + `s3_replica.db` + C-1 复跑件 + 原件备份；全程只读，不改交付件/脚本/台账/生产库/计划任务）
> **QA 段回合自检**：落盘前 `grep -c '^## 回合 QA-01'` 台账 = 1（仅 QA-010 附随旧号）；本单为 PM 统一分配 DS-QA-051，与 DS-QA-044~050 先例一致，不另占 QA-### 附随回合（QA-### 段专用于无 DS 号的附随复核），不在台账写任何回合。
> **结论定级**：**PASS_WITH_CAVEAT（调度落地机械证据成立 + 零越权；但 S-1 空更新为确认缺陷、S-2 日期事实错误、S-3/S-4/S-5 实证缺口——复核放行仅限"调度落地+机械层+零越权"，明确不等于"财报公告日数据实质达标"）**

---

## 零、R11 三机械校验自证表

| # | 校验项 | 实测证据 | 结果 |
|---|---|---|---|
| 1 | mtime 正序 | 派单-DS-DE-118（11-20 16:53:36）< precheck（11-21 20:14:51）< run log（20:21:16）< 交付件（20:25:43）< 本报告；链自洽 | ✅ |
| 2 | 首屏署名「测试/质量真独立会话」 | 本报告首屏署名 | ✅ |
| 3 | 证据可复跑 | `data/dsqa051/qa_verify.py` 一键重跑输出 `qa_evidence.json`；C-1 单测独立重跑 6/6 PASS 另存 `test_c1_result.qa051-rerun.json`；S-3 隔离副本复跑 `s3_rerun_driver.py` | ✅ |

**独立重跑命令**：
```bash
C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe data/dsqa051/qa_verify.py
```
> 复跑纪律（R7）：C-1 单测脚本会刷新 `data/dsde118/test_c1_result.json`。本会话先备份原件（`orig_test_c1_result.json.bak`，md5 `4e276661…`）→ 重跑 → 复跑件另存 dsqa051 → **原件内容 + mtime 均已恢复**（md5 复核 `4e276661…` 一致）。生产库仅 `mode=ro` 读，计划任务未改。

---

## 一、常规验收六项（逐项给结论 + 依据）

### 项1 · §4.1 五项前置自检 —— ✅ PASS（内容含日期瑕疵，已在 S-2 单列）
`precheck.json` 五项：口径一致性 GREEN、零越权基线 GREEN、标的清单 GREEN_WITH_RISK（5222 只/241314 行 + mitigation）、依赖可达 GREEN（CNINFO HTTP 200/30 条、akshare 1.18.97）、调度回退 GREEN_WITH_NOTE（无重名、可 Unregister）。overall=ALL_GREEN。**但**项5 note 与 `trade_calendar_anomaly` 把 2026-11-21 写成"周五"——属事实错误，见 S-2。

### 项2 · §3.1 裁定硬条款（对齐 AR-051 §四 10 条）—— ✅ PASS（机制层）
逐条代码审查：①`now_as_of()` 秒级、主流程无 as_of 参数/常量 ✅；②`selfcheck_s4` 前视门 `actual > as_of[:10]` 计违规、run `forward_actual=0` ✅；③秒级 `%Y-%m-%d %H:%M:%S` ✅；④`assert TARGET_TABLE` + `assert_target_table()` 在备份/副本/主库三处调用 ✅；⑤`build_records` 固定 CNINFO 覆盖东财、来源优先级硬编码 ✅；⑥conflicts append 逻辑存在（落盘端到端缺口见 S-4）⚠️；⑦S1~S4 run log 全 true（S1 门本身缺口见 S-1）⚠️；⑧不读不写验证层表、无 OOS 写、窗口不含未来报告期 ✅；⑨`write_run_log`/`write_error_log`（含 stack_trace）✅；⑩仅增量 UPSERT、无历史回补 ✅。**机制层 10 条落位，其中条款6/7 有实证缺口，转 S-1/S-4。**

### 项3 · §3.2 三关注点 —— ✅ PASS（C-1/C-2 达标，C-3 部分）
- **C-1**：`do_upsert` 保持 V3 真覆盖口径（old_actual≠actual → UPDATE 以 CNINFO 为准 + append conflicts date_mismatch）；单测 `dsde118_test_c1.py` 构造 `(sz.000001,20260930)` 东财 10-31 vs CNINFO 08-15，6 项断言全 PASS——本会话**独立重跑 6/6 PASS**，`conflicts_sample`/`updated_row` 与原件逐项一致。✅
- **C-2**：前视红线引用改标 `01-红线与约束.md` **L29**，脚本 docstring L20 与交付件§三均标 L29，未推翻裁定原文（R11）。✅
- **C-3**：①全标的循环代码路径存在（东财 `stock_yysj_em` 一次全市场打底，**本会话实测 em_rows=5222**）、②`fetch_eastmoney_all()` 主流程实调、③CNINFO 命中即停、④多窗口去重沿用 V3——代码层达标；但"CNINFO 逐只覆盖"生产路径未实证（S-3）、全量未实跑（S-5）。⚠️

### 项4 · §3.3 调度挂载 —— ✅ PASS（任务实况已独立核验）
PowerShell 独立查询：`State=Ready`、`NextRunTime=2026-11-23 16:00`、`LastRunTime=11/30/1999`（从未触发）、`LastTaskResult=267011`（0x41303=任务尚未运行）、`NumberOfMissedRuns=0`、触发 `2026-11-21T16:00:00+08:00`（周一/三/五，daysOfWeek=42）、`IgnoreNew`、`PT2H`、`StartWhenAvailable`、脚本路径与 XML 导出一致。回退命令在配置与 XML 中在位。独立进程实跑成功（run log status=success），但系周六 `--force` 绕门跑出（S-2），幂等 `--force` 绕过逻辑在代码中在位。

### 项5 · 零越权 —— ✅ PASS
- 指纹差异：`fp_diff` `changed_tables=['stock_disclosure_schedule']`、`unexpected=[]`；生产库当前仅该表被本单写入（as_of=run 的行仅 1 条 sh.688613）。
- `src/` 最新 .py mtime `2026-11-18 23:11:48` < 派单（未改）；registry/admission/gate（0/23）/OOS 未动；未改索引主表、未写任何复核报告（本单为唯一测试产出）、未起子代理；`data/slde090r/` 既有证据未改（仅新增本单 run log，R7）。
- **无造假、无越权**。生产库 mtime 变化的因果澄清见 S-6（系本单授权写入 + 后续 DS-DE-117 写库，非越权）。

### 项6 · S1~S4 自检门 + 指纹 —— ✅ PASS（机械值层面）
run log `S1/S2/S3/S4=true`、`all_selfcheck_pass=true`；指纹 `241314|2|1|2026-11-20 13:38:59|241312` → `241314|3|2|2026-11-21 20:19:49|241312`（cc_sum 2→3、cc_pos 1→2、actual 非空 241312 未变）。**机械值成立**；但 S1 门设计本身漏检 actual（S-1）、S1 的"非空"被 NaN→NULL 绕过，转实质点裁定。

---

## 二、§三 S-1~S-6 逐项独立裁定（明确结论 + 依据 + 影响 + 处置）

### S-1（核心·NaN 绕过滤致空更新）—— ❌ **确认缺陷（DEFECT）**

**独立裁定（四问）**：
1. **是否构成"写入有效数据"达标？—— 否。** run log `updated=1` 字面成立，但唯一变更行未带来任何披露事实，不构成财报公告日数据的实质达标。
2. **NaN 绕过滤是缺陷还是可接受？—— 是缺陷，不可接受。** 实测 `not float('nan') = False`（NaN 为 truthy），绕过 `do_upsert` 的 `if not actual: continue`（脚本 L266-268）；NaN 写入 SQLite TEXT 列落为 NULL（本会话内存库实测 `None`）。
3. **S1 是否应增加 actual 非空门？—— 事实层面确认存在盲区；是否补门属口径，归架构，本会话不自判。** 实测 `selfcheck_s1`（L302-310）仅查 `source/source_tag/as_of/change_count` 四列非空率，**不查 `actual_disclosure_date` 非空率**。
4. **该行是否需回退/更正、由谁做？—— 建议订正，执行归数据工程、时机归 PM、口径归架构。** 本会话不写库、不自改。

**依据（三库实测）**：
| 库 | sh.688613/20260930 行 |
|---|---|
| backup | `actual=NULL, source=eastmoney, as_of=2026-11-19 12:11:43, cc=0` |
| replica / prod | `actual=NULL, source=eastmoney, as_of=2026-11-21 20:19:49, cc=1` |

- as_of 刷新 + cc+1，但 actual 前后皆 NULL——"更新"是空壳。
- 根因定位：东财 `stock_yysj_em` 对本主键返回 `actual_disclosure_date=nan`（本会话实测该行值为 float nan），且 sh.688613 **不在** CNINFO 前5覆盖内（first5=sh.600000/600004/600006/600007/600008），故 CNINFO 未能兜底覆盖该空值。

**影响范围**：
- 直接：1 行空更新，污染 `change_count`/`as_of` 语义（把"无事实变更"记作"已更新"）。
- 系统级：全量自动跑（5222 只）时，若东财对大量标的返回 NaN（未披露/接口空值），将产生**批量空更新**——S1 四列非空率仍 100%（假绿），`actual_disclosure_date` 覆盖率不被监控，数据族可信度被高估。这是 DA-STR-21 数据实质的核心风险。

**处置建议**（本会话只提建议、不执行）：
1. **订正行**：将 sh.688613/20260930 的 `as_of`/`change_count` 回退到 backup 值（或按权威源补真实披露日后重算 cc），由数据工程另立订正单、PM 派发。
2. **代码加固**：`do_upsert` 过滤改为同时拦截 NaN/非字符串空值（如 `if not actual or (isinstance(actual,float) and math.isnan(actual))`）——属实现健壮性，归数据工程。
3. **S1 门补 actual 非空率**：是否新增该门、阈值与是否作为准入硬门，**口径归架构裁定**（本会话不判）。
4. 订正前，**不得**以本 run log 的 `S1=true`/`updated=1` 作为"财报公告日数据实质达标"依据。

---

### S-2（事实错误·日期与星期）—— ✅ **确认为事实错误（需 R7 更正注记）**

**独立裁定（三问）**：
1. **"周五"是否事实性错误？—— 是。** 实测 `date(2026,11,21).weekday()=5`（周六）；`trade_calendar` 查询 11-21 无行（周末自然缺失，非 is_open=0）。`precheck.json` 的 `trade_calendar_anomaly.found` 与交付件§二.5 均写"2026-11-21（周五）"，为事实错误。与 DS-DE-108 链"11-21 补跑"同源，PM 已在 DS-AR-052 A4 提请架构；本会话独立复现该错误。
2. **`--force` 绕周末 run log 能否充当"交易日自动跑成功"证据？—— 不能。** run log 自报 `trading_day=false, reason="周末 weekday=5"`，实跑靠 `--force` 绕过交易日门成功。它只能证明"独立进程可跑通、S1~S4 机制工作"，**不能**证明"交易日自动触发成功"。真正的自动跑尚未发生：PowerShell 实测 `LastRunTime=11/30/1999`、`LastTaskResult=267011`（尚未运行）、`NextRunTime=11-23（周一）16:00`；11-23 在 trade_calendar 中 `is_open=1`（本会话实测），是有效交易日。
3. **是否须追加更正注记（R7，不改写原文）？—— 是。** 建议在 `precheck.json` 该字段与交付件§二.5 以追加更正注记方式写明"11-21 实为周六，原'周五'表述更正；本次实跑为 `--force` 绕周末，非交易日自动跑证据"，保留原文不改（R7）。

**影响范围**：文档事实错误（误导性）+ "自动跑成功"证据缺口；不影响任务 XML 触发配置本身（周一/三/五 16:00 正确）。**处置**：PM 另立文档勘误或并入既有更正单（不属本复核权限，本会话不改任何产出）。

---

### S-3（CNINFO 覆盖未真实落库验证）—— ⚠️ **生产路径未实证（仅函数层 + 隔离副本证据）**

**独立复跑方法**：本会话在隔离副本 `data/dsqa051/s3_replica.db`（复制自交付副本，md5 `088c8f43…`）上等价复跑 `--limit 5` 的 `build_records`+`do_upsert`，CNINFO/akshare 实测可达（HTTP 200/30 条），结果另存 `s3_rerun.json`，**不触生产**。

**实测结论**：
- 东财全市场打底 5222 行确认；CNINFO 请求 5 只、命中 8 条（生产 run log 报 9 条，网络波动差异属正常）。
- 8 条命中中 **7 条与库内 existing 同值**（`same_value=true`，即 CNINFO 命中但未覆盖任何值——主表该主键早由东财基线填有相同或相近 actual）；仅 1 条新主键 `sh.600007/20261231` 以 CNINFO 落库（复跑后 `source=cninfo` 行数 1→2）。
- 生产库 `source=cninfo` 仅 1 行且为上一轮 V3 的 `sh.600519/20260630`（as_of 11-20 13:38:59），**非本单写入**；本单唯一落库行 sh.688613 的 source=eastmoney（见 S-1）。

**裁定**："CNINFO 一手优先覆盖"在**生产实跑路径未得到落库实证**——本次 `--limit 5` 的 9 条命中基本是"同值确认"，未发生真实覆盖写；唯一写入行是东财 NaN。CNINFO 覆盖能力目前仅由**内存单测**（`test_c1_result.json` 6/6）与本会话**隔离副本复跑**（1 条新主键覆盖）证明函数逻辑正确。

**影响范围**：`C-3③ "CNINFO 命中即覆盖东财对应主键"` 的生产有效性未闭环；若首次全量自动跑仍以"同值命中"为主，CNINFO 一手优先的预期价值（纠正东财转引误差）无法兑现。**处置**：建议在首次自动跑（11-23）后核查 `source=cninfo` 的真实覆盖行数与 conflicts；或以专门构造的"东财值≠CNINFO 值"标的做一次端到端实跑补证（归数据工程/PM 另立单）。

---

### S-4（conflicts 落痕未真实触发）—— ⚠️ **机制存在，端到端未验证**

**独立裁定（两问）**：
1. **冲突留痕机制是否经真实验证？—— 否，只验证了函数返回值。** 实测 `data/dsde118/conflicts/` 与 `data/slde090r/conflicts/` 均 0 文件；本次 `conflicts=0`。单测 `dsde118_test_c1.py` 仅在临时库内存返回的 `conflicts` 列表上断言 `conflicts_has_record`，**未走** `main()` 中 `if conf:` → 写 `conflicts_*.json`（脚本 L472-475）的落盘路径。
2. **是否须补端到端证据？—— 建议补（低成本）。** 构造一次 `conflicts>0` 的实跑（或单测内补写盘+读回），验证落盘文件可读、字段完整。

**影响范围**：AR-051 §四条款6"两源不一致→冲突记入 conflicts + run log"的**落盘半环**未取证；本次无真实冲突，不造成数据错误，但机制可信度停留在函数层。**处置**：归数据工程补端到端证据；口径（conflicts 是否必须落盘为独立文件）归架构。

---

### S-5（全标的未实测）—— ⚠️ **代码路径达标，全量未实跑；首跑风险中等**

**独立裁定**：C-3①"扩展全标的循环"按**代码路径存在**判达标（`build_records` 在 `limit=None` 时遍历全部 5222 只；东财 5222 全量打底本会话实测确认）。但**全量 CNINFO 逐只覆盖从未实跑**——`cninfo_requests=5` 是 `--limit 5` 的结果，交付件"全量约 31min/2h 限额内"为估算、无证据。

**11-23 16:00 首次自动跑风险判断（人话版）**：
- **中等风险**。好消息：调度任务配置正确（周一/三/五 16:00、11-23 是有效交易日 `is_open=1`、2h 限额、IgnoreNew、StartWhenAvailable），CNINFO/东财在当前环境可达。
- 风险一（主要）：S-1 的 NaN 空更新若在全量放大，可能产生批量空更新，而自检仍显示全绿——**首次跑后必须人工核查 `actual_disclosure_date` 非空率变化与 `source=cninfo` 覆盖行**，不能只看 `all_selfcheck_pass=true`。
- 风险二：5222 只逐只请求 ×4 窗口的 "31min" 未经实测，2h 限额内是否稳妥待首跑验证；建议首跑纳入盯守。

**处置**：是否把"全量实跑一次"设为放行前置，属 PM/架构的决策；本会话只给风险事实。

---

### S-6（mtime 因果链澄清）—— ✅ **因果确认：本单授权写入所致；建议追加时点注记**

**独立裁定（三问）**：
1. **mtime 变化是否由本单授权写入造成、非其他会话越权？—— 是。** 证据链：backup 库 mtime `2026-11-20 14:17:57`（`copy2` 继承写前源库）→ run as_of `20:19:49` → `fp_before` 写于 `20:21:14.099593` → 主库 `begin immediate`+UPSERT+commit（唯一变更行 sh.688613 as_of=20:19:49，本会话实查）→ `fp_after` `20:21:16.550433` → run log `20:21:16.749393`。该 20:21 时点与 PM-414-a 观察的 `20:21:14.955` 一致，**由本单对目标表 `stock_disclosure_schedule` 的授权 UPSERT（AR-051/派单授权）造成，非越权**。
   - 补充澄清：当前生产库 mtime 为 `2026-11-21 20:52:17`（本会话实测），这是**之后** DS-DE-117 写 `stock_daily` 所致（PM-420 已记），**不属于本单**；与本单 20:21 变更是两件事，勿混淆。
2. **与 DS-QA-049 V7=false 虚惊是否同一根因？—— 是。** 实测 `data/dsqa049/qa_verify.py` L267 硬编码 `prod_mtime == "2026-11-20 14:17:57"` 作零越权判据；本单 20:21 的授权写库（及后续 DS-DE-117 20:52 写库）把 mtime 刷新，使该绝对值锚点失效——与 PM-415 裁定的"mtime 硬编码被并发写库打破"同源。建议后续取证改用行数/指纹锚点（PM-415 已提，本会话复认）。
3. **交付件"mtime 14:17:57 未变"是否须追加时点注记？—— 是。** 该表述在 precheck 20:14:51 时点成立；本单 20:21 写库后、交付时点（20:25:43）已不成立。建议以 R7 追加注记方式写明"该表述仅在本单开工前 precheck 时点成立，20:21 后生产库 mtime 因授权写入刷新"，不改原文。

**影响范围**：纯因果/表述澄清，无数据或越权影响。**处置**：交付件注记归数据工程另立单或并入勘误；取证锚点改进归守门人/数据工程知悉。

---

## 三、结论

**总定级：PASS_WITH_CAVEAT**

**认证范围（本复核范围）**：调度工程化落地真实（任务 Ready/NextRun 11-23 16:00、脚本与 XML 一致、独立进程可跑通）、机械证据成立（mtime 正序、C-1 单测 6/6 独立复跑一致、指纹仅目标表变化、10 硬条款机制落位）、**零造假零越权**（src/OOS/gate/admission/registry/他人回合未动、无造数）。

**不予 PASS 放行的实质理由（按优先级，均为"事实与影响"，口径裁定权不在本会话）**：
1. **S-1 确认缺陷**：NaN 绕过 `if not actual` 过滤产生空更新，S1 门漏检 `actual_disclosure_date`——唯一写入行无披露事实。订正前，run log 的 `S1=true`/`updated=1` **不得**作为财报公告日数据实质达标依据。S1 门是否补 actual 非空门——**归架构裁定**。
2. **S-2 事实错误**：11-21"周五"错误（实为周六）；`--force` 绕周末 run log 不能充当交易日自动跑证据；须 R7 追加更正注记。
3. **S-3/S-4/S-5 实证缺口**：CNINFO 生产覆盖未落库实证（仅函数层+隔离副本）、conflicts 落盘端到端未验、全量 5222 只未实跑（首跑中等风险）。

**处置建议汇总**（本会话只提建议、不执行）：订正空更新行 + 代码加固（数据工程/PM）；S1 门口径（架构）；R7 更正注记（数据工程另立单/并入勘误）；CNINFO 覆盖与 conflicts 端到端补证（数据工程/PM）；首次自动跑后人工核查 actual 覆盖率与 cninfo 覆盖行（PM/守门人盯守）。

**边界遵守声明**：
- 本复核**只裁定事实与影响范围**，不订正口径、不写库、不改交付件/脚本/台账/计划任务、不升 admission、不判 gate1（仍 0/23）、不触 OOS、不起子代理。
- **复核放行 ≠ 注册启用完成 ≠ PM-342 §四第4步闭环 ≠ 财报公告日数据实质达标 ≠ R5 死线闭环 ≠ DS-DE-108 结案 ≠ 升 admission**：S1 门/阈值口径归架构，admission 复签权归守门人。

---

## 四、依据链

`派单-DS-QA-051` 全文（§三 S-1~S-6）；`交付-DS-DE-118` 全文；`派单-DS-DE-118` §三/§四；`裁定-DS-AR-051` §四 10 条；`data/dsde118/` 全证据（precheck/test_c1_result/fp_*.json/任务导出/备份副本）、`data/slde090r/run_20261121_202116.json`、`scripts/dsde118_{disclosure_scheduler,test_c1,schedule_config,ledger_append_de142}.py`；`05-台账.md` DE-142/PM-405/PM-414/PM-414-a/PM-417；索引 #311/#320；`data/dsqa051/qa_verify.py` + `qa_evidence.json` + `s3_rerun_driver.py` + `s3_rerun.json`（本会话独立复跑）；PowerShell 计划任务实况（State=Ready/NextRun=11-23 16:00/LastResult=267011）；`01-红线与约束.md` L29/R1/R4/R5/R7/R11；`系统线任务派单编号规则.md` §五.2。

---

*测试/质量 真独立会话 · 2026-11-21 · DS-QA-051 · R11 独立复核 · 只裁定事实与影响、不订正口径、不升 admission*
