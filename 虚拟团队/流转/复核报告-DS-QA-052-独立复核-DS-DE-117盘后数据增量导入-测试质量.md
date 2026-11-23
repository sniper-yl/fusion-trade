# 复核报告 · DS-QA-052 · 独立复核 DS-DE-117（11-20 盘后数据增量导入生产库）（测试/质量 · 系统线）

> **产出会话**：测试/质量真独立会话（非 PM/守门人/架构/开发/数据工程自兼、非编排子代理、不代写交付件/脚本/台账/DDL）
> **复核单**：`派单-DS-QA-052-独立复核-DS-DE-117盘后数据增量导入-测试质量.md`
> **复核对象**：`交付-DS-DE-117-11-20盘后数据增量导入生产库-数据工程.md`（mtime 2026-11-21 20:54:34）+ `派单-DS-DE-117`（§二/§三/§四）+ `data/dsde117/` 全证据 + `scripts/dsde117_import_1120.py` + `scripts/de038_parity_check.py`（只读分析，不跑）+ 生产库 `stock_daily` 11-20 新增行
> **取证隔离**：`data/dsqa052/`（`qa_verify.py` + `qa_evidence.json`；**全程只读 mode=ro，未重跑导入脚本、未跑 de038、未改任何证据时间戳/交付件/脚本/台账/生产库/计划任务**）
> **QA 段回合自检**：落盘前 `grep -n '^## 回合 QA-'` 台账末为 QA-010（无 DS 号附随旧号）；本单为 PM 统一分配 DS-QA-052（PM-420），与 DS-QA-044~051 先例一致，不另占 QA-### 附随回合，不在台账写任何回合。`grep DS-QA-052` 命中 2（均 PM-420 派单点），报告文件落盘前=0 自证。
> **结论定级**：**PASS_WITH_CAVEAT** —— 机械层+R11 三校验+常规六项全过、零造数零越权；但导入成功仅限"11-20 原始 OHLCV 已入 stock_daily"，**B 侧因子行仍只有 11-19、de038 三项仍 NOT_RUN/EXPECTED_GAP**，复核放行明确不等于"因子行已生成 / de038 出实测 / R5 闭环 / DS-DE-108 结案"。

---

## 一、R11 三机械校验（自证表）

| # | 校验项 | 结论 | 独立证据 |
|---|---|---|---|
| 1 | mtime 正序（派单<证据<交付<本报告） | ✅ PASS | 派单 11-20 16:29:29 < precheck 11-21 20:37:27 < 备份真实创建(ctime) 20:38:41/20:40:52/20:44:02 < 主库写 20:52:17 < fp_after 20:52:24 < 交付 20:54:34 < 派单 DS-QA-052 21:04:37 < 本报告 21:2x。**备份文件 mtime=20:21:14 是 shutil.copy2 继承源库 mtime（已实证 `backup_mtime_is_inherited=true`），非真实创建时点，时序判据改用 ctime**。`mtime_chain_ok=true`、`prod_write_between_fp=true`（主库写 20:52:17 恰落在 fp_before 20:52:15 与 fp_after 20:52:24 之间，因果链闭合） |
| 2 | 署名真独立 | ✅ PASS | 本报告首屏署名"测试/质量真独立会话、非子代理、非 PM/开发/数据工程自兼"；取证全在 `data/dsqa052/`，未代写任何角色产出 |
| 3 | 证据可复跑（只读、不改他人产出） | ✅ PASS | `data/dsqa052/qa_verify.py` 一键复跑，`qa_evidence.json` 全量字段落盘；全程 `file:...?mode=ro`+`PRAGMA query_only=1`，**未重跑导入脚本（会写库）、未跑 de038**，未刷新 dsde117 任何证据 mtime（复跑结果另存 dsqa052，R7） |

---

## 二、常规验收六项（逐项结论 + 独立证据）

| # | 验收项 | 结论 | 独立证据 |
|---|---|---|---|
| 1 | precheck 四闸门全 GREEN + 抽样与真值一致 | ✅ PASS | `precheck_all_green=true`（4/4 GREEN）；抽样明细 14 只逐条对生产库 OHLCV **0 miss / 0 mismatch**；通达信 `.day` 真值独立抽核 sz.002122 末条=11-19（close 2.69），与库 11-19 吻合（`day_truth_matches_db=true`）。0 值占位复检 assert 在脚本 L149~150 落实 |
| 2 | 11-20=5216、与 11-19（5217）量级相当、MAX=11-20 | ✅ PASS | `rows_ok=true`：11-20=5216 / 11-19=5217 / 11-18=5217 / MAX=2026-11-20 / total=14,248,799 |
| 3 | 新增行 adj_factor 全 NULL / source / vendor / filled | ✅ PASS | `cols_ok=true`：11-20 `adj_factor IS NULL`=5216、`source=post_close AND vendor=tdx_local`=5216、`filled=0 AND filled_span=0`=5216、`close>0 AND volume>0`=5216，四项均满 5216 |
| 4 | 六步留痕齐全、md5 可复算 | ✅ PASS | `six_step_all_present=true`（备份/副本/fp_before/after/diff/新锚点 6 件齐）；备份 md5 独立复算 `088c8f43798f576fb12efa116191c6dc` 与日志一致（`backup_md5_ok=true`）；`fp_diff_ok=true`（changed=['stock_daily']、unexpected=[]、pass=true） |
| 5 | 既有日期不覆盖（逐日对比仅 11-20 变化） | ✅ PASS | `only_1120_changed=true`：备份库 vs 生产库逐日 delta——11-18=0、11-19=0、11-20=+5216；备份 total 14,243,583 → 生产 14,248,799（+5216） |
| 6 | 零越权（src/其他表/实时库/de038 报告/他人产出未改） | ✅ PASS（附 S-5 时间归属注记） | `S5_src_untouched=true`（src/ 最新 .py=11-18 23:11:48，早于派单）；实时库 mtime 11-20 17:28、de038 最新报告 11-20 17:29:48、de038 脚本 11-20 17:27:20、资产台账 11-21 19:50:40 均未动；旧锚点 11-10 13:13:52 未改未删；fp_diff 仅 stock_daily。`stock_disclosure_schedule` 变更归 DS-DE-118，见 S-5 |

---

## 三、PM 实质点 S-1~S-6 逐项裁定

### S-1 · 导入成功 ≠ de038 可补跑（最关键）——裁定：**成立，PM 粗评的"不等于"完全正确**

**结论**：本次导入只补齐了"B 侧 `stock_daily` 11-20 原始 OHLCV 行"这一块物理前提；**B 侧因子表仍只有 11-19、11-20 复权因子双侧全空、de038 三项仍 NOT_RUN/EXPECTED_GAP**。复核放行不得表述为 R5 闭环或 DS-DE-108 可结案。

**依据（全部只读实测）**：
- B 侧因子表 `store_sys_realtime.db.post_close_daily_factors` 日期分布**仅 `2026-11-19`=2728 行，`2026-11-20`=0 行**（`S1_B_1120_factor_missing=true`）。因子行由盘后 T+1 因子作业（DS-DE-115 管道）生成，**不在本单导入范围**，本次写的是 `stock_daily` 原始 OHLCV。
- 生产库 11-20 `adj_factor IS NULL`=5216（全空，R1 不造 1.0）；A 侧 `realtime_daily_snapshot` 11-20=2728 行、`adj_factor` **全 NULL=2728**（`S1_both_adj_null=true`）。
- 引用现存最近一次 de038 报告 `parity_report_2026-11-20T17-28-51`（mtime 11-20 17:29:48，**早于本次导入**）逐项状态：`2_indicator=NOT_RUN`（B 侧当日无因子行）、`3_adj_factor=EXPECTED_GAP`（A/B 当日 adj_factor 均 NULL）、`4_signal=EXPECTED_GAP`、`1_close_price=EXPECTED_GAP`。**本复核未重跑 de038（边界硬约束），故不对"补跑后状态"出实测断言，只对当前库状态与既有报告事实裁定。**
- de038 脚本源码（只读）佐证：第 2 项 `load_B_factors()` 在无因子行时返回 `{}` → NOT_RUN、不补默认不顶替（L231~257/L284）；第 3 项 `adj_factor NULL 侧 → NOT_RUN`、双侧 NULL 亦 NOT_RUN（L310/L328/L337）。
- 信号项 B 侧依赖 `signals` 表（实测该表**无 trade_date 列**，de038 L359 用 `WHERE trade_date=?` 取值），本次导入亦未涉及该表。

**逐项裁定**：
| de038 项 | 当前状态 | 是否因本单解锁 | 根因 |
|---|---|---|---|
| 第1项 收盘价一致性 | EXPECTED_GAP（导入前报告） | B 侧 11-20 原始行本次已入，但 A 侧仅 2728 行、未补跑，不产生新实测 | A=realtime vs B=post_close 逐标的比，未重跑 |
| 第2项 指标值一致性（"指标/信号对拍"之一） | **NOT_RUN（仍未解锁）** | ❌ 否 | B 侧 11-20 `post_close_daily_factors` 因子行缺失（只有 11-19） |
| 第3项 复权一致性 | **EXPECTED_GAP/NOT_RUN（仍未解锁）** | ❌ 否 | A/B 双侧 11-20 `adj_factor` 全 NULL，R1 禁造 1.0 |
| 第4项 信号一致性 | EXPECTED_GAP（仍未解锁） | ❌ 否 | B 侧 signals 表 + A 侧 signal_direction 均未随本单生成 |

**影响范围**：本单在 R5 链条上**解锁的**＝"B 侧 11-20 原始收盘价数据就位"（使第1项未来补跑有了 B 侧数据基础）；**没解锁的**＝因子行（第2项）、复权值（第3项）、信号（第4项）三块的 B 侧数据前提，以及 de038 四项实测值本身。
**处置建议**：R5 闭环需另单完成"因子作业落 11-20 因子行 → 双侧 adj_factor 口径（DS-AR-052/053 在途）→ de038 四项重跑 → 另立 R11 → PM 粗评"。**本复核 PASS ≠ R5 闭环 ≠ DS-DE-108 结案 ≠ gate 解锁（仍 0/23）**。阈值/口径（S1 门、A2 绝对差是否放宽）裁定权归架构，本复核不判。

### S-2 · 347 只无数据票与 5216/5217 差额——裁定：**差额唯一来源已定位，R1 禁插值/禁 0 值成立；该票属上游数据缺口需另核，非本单造假**

**结论**：347 只无数据票中**仅 `sz.002122` 一只在 11-19 有数据而 11-20 缺失**（11-19 close=2.69、vol=22,534,300），这正是 5217→5216 差额的唯一来源（`S2_diff_explained=true`：11-19有/11-20无={sz.002122}，反向=空）。

**依据**：独立只读实测 `no_data_codes.json` 347 只逐一对生产库 11-19/11-20 查询，仅 sz.002122 命中；通达信 `.day`（`D:\new_tdx\vipdoc\sz\lday\sz002122.day`，mtime 11-20 11:53:00）**末条停在 20261119（close 2.69 / vol 22,534,300），无 20261120 记录**——即上游数据商对票 11-20 无落盘（疑停牌/无交易，需人工核证具体原因，本复核不下停牌定性）。脚本对该票"EMPTY 自然跳过"（`fetch_daily` 无数据不产行），347 只如实登记 `no_data_codes.json`，未插值、未造 0 值。
**R1 成立性**：`S2_no_interp_no_zero=true`——脚本 assert 单日（L146）+ assert `close>0 & volume>0`（L150）双兜底；11-20 入库 5216 行全正值，无 0 值冒充收盘、无插值补值。
**影响范围**：该票 11-20 数据缺口真实存在，属上游 `.day` 未落盘（非本单导入丢失）；如需补齐须另单核实停牌/数据源，不属 DS-DE-117 范围。
**处置建议**：登记为已知数据缺口（1 只），R5 补跑 de038 覆盖率项时该票将体现为 11-20 缺失，属可解释 EXPECTED_GAP，勿误判为 MISMATCH。

### S-3 · 抽样代码写法与库真值——裁定：**纯表述瑕疵，需按 R7 追加注记（不改原文）**

**结论**：交付 §五写 `sh600000 / sh600519 / sz000001`（无点），生产库 code 真值为 `sh.600000 / sh.600519 / sz.000001`（带点），数值一致；属表述瑕疵，不影响数据与验收。

**依据**：`S3_delivery_bare_codes`=[sh600000, sh600519, sz000001]（交付件确为无点写法）；`S3_prod_dotted_codes=true`（库内带点三值均存在且抽样一致）；**precheck 抽样明细 14 只全部用带点 code 且与库逐条一致**（`S3_precheck_uses_dotted=true`、`precheck_sample_ok=true`）。即证据链（precheck）口径正确，仅交付 §五 3 处简写。
**影响范围**：仅表述层，零数据影响、零验收影响。
**处置建议**：按 R7 只追加更正注记（在交付 §五 后加"抽样 code 真值为带点格式 sh.600000 等，正文简写指同一标的"），**不改原文**；注记由 PM/数据工程在各自权限内处理，本复核不代写。

### S-4 · 六步留痕时间与"后台运行"表述——裁定：**证据链可信，时间表述需补注记**

**结论**：备份文件 mtime=20:21:14 是 `shutil.copy2` 继承源库 mtime 所致（已实证），**真实创建时点看 ctime：203841→20:38:41、204052→20:40:52、204402→20:44:02**，与文件名 ts 一致；六步顺序与口径未因改后台而变，证据链仍可信。

**依据**：三次备份 ctime 严格递增且与文件名时间戳逐一吻合；`backup_mtime_is_inherited=true`（备份 mtime 20:21:14 < precheck 20:37:27，逆序假象已被 ctime 解释）；三份备份 md5 完全相同（均 `088c8f43…`），说明后台重跑是在同一源库快照上重复取备份、未污染数据；主库写 20:52:17 落在 fp_before(20:52:15)↔fp_after(20:52:24) 之间（`prod_write_between_fp=true`），六步因果闭合。
**影响范围**：仅时间表述层；若仅凭 mtime 判时序会得出"备份早于 precheck"的错误结论（机械校验项 1 已用 ctime 规避）。
**处置建议**：交付 §四注记补一句"备份/副本 mtime 系 copy2 继承源库，真实备份时点为文件名 ts/ctime"，避免后续复核误读。**本复核只裁定事实与影响，不改交付件**。

### S-5 · 零越权边界的时间归属——裁定：**`stock_disclosure_schedule` 变更不应记到 DS-DE-117 头上，确认**

**结论**：生产库 `stock_disclosure_schedule` `MAX(as_of)=2026-11-21 20:19:49` 系 **DS-DE-118** 调度器写入，早于本单 20:44:02 备份与 20:52:17 写库；本单 fp_diff 仅 `stock_daily` 变化，该表变更与本单无关。

**依据**：`S5_disclosure_asof_before_import=true`（20:19:49 < 20:44:02）；fp_diff.changed=['stock_daily']、unexpected=[]；逐日对比仅 11-20 变化。零改动清单全部核实：旧锚点 `fingerprint_after_de020.json` mtime 11-10 13:13:52 未改、src/ 最新 11-18 23:11:48、实时库 11-20 17:28:19、de038 报告 11-20 17:29:48、de038 脚本 11-20 17:27:20、资产台账 11-21 19:50:40、DS-QA-052 派单 21:04:37——均早于/独立于本单写库，零越权。
**影响范围**：生产库文件级 mtime 20:52:17 由本单授权写 `stock_daily` 引起（非 DS-DE-118、非他人并发）；DS-DE-118 写 `stock_disclosure_schedule` 引起的 mtime 更新在 20:19~20:21，两者先后清晰，归责分明。
**处置建议**：维持 PM-414/414-a 与 DS-QA-051 S-6 的因果澄清（mtime 硬编码锚点虚惊同一根因），无需新增动作。（注：索引 mtime 21:15:40 系 PM 并发维护，与本单无关。）

### S-6 · 新锚点有效性与旧锚点失效声明——裁定：**新锚点有效，旧锚点失效声明成立**

**结论**：新锚点 `fingerprint_after_dsde117_20261121_204402.json` 的 `stock_daily` rows/md5/data_sig 与当前生产库完全一致，可作后续基线；旧锚点本体未改未删（R7），后续依赖旧锚点的流程应按新锚点重取。

**依据**：`S6_anchor_valid=true`——锚点 `rows=14248799`、`data_sig=14248799|2026-11-20`、`md5=0469ec91f47ca9a481fa21ae40f0b34c`，与独立复算的 live 值逐项吻合；兼容副本 `fingerprint_after.json` 与主锚点内容完全相同（`S6_compat_copy_equal=true`）；旧锚点 `data/fingerprint_after_de020.json` 存在且 mtime 仍 11-10 13:13:52（`S6_old_anchor_exists=true`、`S5_old_anchor_unchanged=true`）。
**影响范围**：凡以"`stock_daily` 指纹"为准的下游（含 de038 若做指纹校验、对账基线）须改用新锚点；旧锚点因 11-20 写库在数据层面失效，但文件本体保留供追溯。
**处置建议**：交付 §六失效声明成立、无需订正；PM/架构在 R5 补跑链中引用指纹时以新锚点为准。

---

## 四、结论与边界

**三档结论：PASS_WITH_CAVEAT。**

**放行范围仅限**："11-20 原始 OHLCV 已正确增量导入 `stock_daily`（六步齐全、md5/指纹/逐日对比可复算、零造数零越权）" + "R11 三机械校验 + 常规六项全过"。

**CAVEAT（不予无条件 PASS 的实质点）**：
1. **S-1（范围声明，非本单缺陷）**：B 侧因子行仍只有 11-19、11-20 复权因子双侧全空、de038 二/三/四项仍 NOT_RUN/EXPECTED_GAP。本单解锁的只是原始收盘价数据基础，未解锁因子行/复权值/信号/de038 实测。**复核放行 ≠ 因子行已生成 ≠ de038 出实测 ≠ R5 闭环 ≠ DS-DE-108 结案 ≠ gate 解锁（0/23）**。
2. **S-2（数据缺口，需另核）**：sz.002122 11-20 上游 `.day` 无落盘（疑停牌），属真实缺口，R1 禁插值/禁 0 值成立，缺口处理不在本单。
3. **S-3/S-4（表述瑕疵，需 R7 追加注记、不改原文）**：交付 §五 3 处 code 简写、§四备份 mtime 继承说明。

**边界遵守**：全程 `mode=ro`，未重跑导入脚本、未跑 de038、未写库、未改计划任务、未改索引主表/交付件/脚本/DDL/资产台账/任何角色产出、不判 gate（0/23）、不触 OOS、不升 admission、不起子代理、未改任何证据时间戳（复跑结果另存 `data/dsqa052/`）。口径裁定（S1 门、阈值、DS-AR-052/053）归架构，本复核只裁定事实、证据与影响范围。

**依据**：派单 DS-QA-052 / DS-DE-117；交付 DS-DE-117；`data/dsde117/` 全量证据；`scripts/dsde117_import_1120.py` / `scripts/de038_parity_check.py`（只读）；`data/de038/parity_report_2026-11-20T17-28-51plus08-00.json`；`store_sys_realtime.db` / 生产库只读实测；`data/dsqa052/qa_evidence.json`；台账 DE-143 / PM-402/418/419/420；索引 #309/#318/#321/#322；`01-红线与约束.md` R1/R5/R7/R11。

---

*测试/质量真独立会话 · DS-QA-052 · 2026-11-21 · 复核放行仅限导入机械层与零越权，不等于 R5 闭环*
