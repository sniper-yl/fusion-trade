# 复核报告：SL-QA-110 独立复核 SL-DE-132（分钟线入库与 adj_factor 回补与 timer 挂载）

```
【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：SL-DE-132（索引 #468，策略线；交付件=返工重交版 2026-12-01 16:16，台账 DE-244；派单 SL-267，SL-268 粗评 FAIL 退回 R-1~R-4，SL-269 重粗评 PASS）
对应派单：派单-SL-QA-110-SL-DE-132-分钟线入库与adj_factor回补与timer挂载独立复核-测试质量.md（守门人，2026-12-01 16:06）
本报告首次落盘：2026-12-01 16:2x（mtime 晚于复核派单 > 交付件 > 派单，R11 时序成立）
复核范围：Q1–Q6 必核项 + 自造反例 R-a/R-b/R-c + 边界红线
```

---

## 〇、结论摘要（先行）

**总评：PASS（放行，附 2 项登记交守门人）。** SL-DE-132 返工重交独立复核：
- **Q1 过**：yaml 开关真正打开（policy=incremental_import + incremental_import=true 同值，git diff 恰好 2 行）
- **Q2 过（R1 合规）**：主库 ro 直读 11-30 nonnull=5,215>0、NULL=6（6 票与交付名单逐位一致）；11-20 NULL=14（R1 守卫逐票登记）；周末 11-28/29 无行未处理；回补值基于真实 gbbq 事件递推（独立全量比值分布：5,202 只 ratio=1.0 + 11 只事件乘数 1.002~1.024），**无手动插值/造数/倒推**
- **Q3 部分成立（凭证瑕疵，裁定已闭环）**：dsde155.timer 20:00 enabled/active ✅，但 `timer_install_evidence.txt` 实际内容是 **DS-DE-242 的 adj 回补 timer（20:10）凭证**，非本单 min_bar 写入凭证；代码层无 min_bar 写路径、min_bar=0 行（可证伪检验成立）。SL-269 曾据该凭证判 R-3 PASS（旧判定），**守门人 SL-270 已重裁：R-3 按「维持现状（选项 c）」——本单不承担 min_bar 写入，12-09 链路由 detect_only 口径过渡**；本复核独立复证了 SL-270 裁定的事实基础（零写路径 + 0 行）
- **Q4 基本过（瑕疵登记）**：13+ 件取证齐全、fp_diff 双窗 pass=true、幂等「已写 0 行」在案；瑕疵：`adj_factor_after.csv` 实际为 270 票 no_factor 名单快照（270 行），与交付件 §四「全量 5,221 行补后对照」描述不符——补后状态已由主库 ro 直读独立证实，不影响判定
- **Q5 过 / Q6 过**：锁定文件 mtime 11-28 未触碰、无第三套复权口径、全程 ro 零写、data/ 已 gitignore、mtime 时序成立
- **红线触碰 0 条**（R1 零造数独立核验通过）

---

## 一、A 三机械（R11）

1. **mtime 时序**：本报告（16:2x）> 复核派单（16:06:30）> 交付件（16:16:38）> 派单 SL-DE-132（14:01:13）。R11 时序成立。
2. **首屏署名**：「产出会话：测试/质量（独立会话，首次）」+ 复核对象 SL-DE-132 + 对应派单 SL-QA-110；仅由测试/质量会话产出。
3. **可复跑证据**：`data/slqa110/`（qa110_verify.py 全文 + qa110_results.json + evidence.md 命令清单）。全程 `mode=ro&query_only=1` 直读主库/实时库，零写；fixture/脚本落 `data/slqa110/`（gitignore 内），出仓即清、不入 git。

---

## 二、Q1–Q6 逐条结论

### Q1 R-1 yaml 开关 —— **过**
- 独立直读 `config/dsde155/dsde155_update.yaml`：**L43 `policy: "incremental_import"`、L61 `incremental_import: true`**——两项同值，非「改了一半」（回应反例 R-b：`incremental_import` 确为 `true` 且与 `minute.policy` 同值，算真正开启）。
- `git diff` 工作区实况：**恰好 2 行**（L43 + L61，index `81a976c..e5029fd`），与 `data/slde132/yaml_diff.patch` 逐位一致；`daily.`/`dimension.`/`schedule.` 零改动。

### Q2 R-2 adj_factor 回补 —— **过（R1 合规，独立 ro 直读为主）**
- **11-30**：`rows=5221 / nonnull=5215 / null=6`（nonnull>0 判据成立）；NULL 6 票 = `sh.600185 / sh.600567 / sh.601399 / sh.603595 / sz.000820 / sz.300670`——**与交付件 6 只空锚名单逐位一致**，维持 NULL（no_db_anchor，SL-DE-130 登记跨断档遗留）。
- **11-20**：`rows=5216 / null=14`；`gap_report.json` 14 票全 `event_unresolved_manual_check`（有除权事件但 ref≤0 无法确证 → R1 守卫拦截留 NULL），`unknown_null=[]`、`balanced=true`。
- **11-26 / 11-27**：`5221/6`、`5219/6`，NULL 名单同为上述 6 票。
- **11-28 / 11-29（周末）**：0 行，未处理 ✅。
- **回补值来源（反例 R-c 回应）**：独立全量重算 11-30 vs 11-27 锚点比值（5,213 只可比对）：**5,202 只 ratio=1.0（无事件锚点平移）+ 11 只 ratio≠1.0（1.00197~1.02376，除权事件乘数）**——值来自真实 gbbq 事件递推，**非手动插值/常数填充**；routeA 脚本（`scripts/dsde200_backfill_adjfactor_routeA.py`）逐条核过：真实事件加载（每 10 股÷10 纠偏）、AD-012 递推、L565-573 R1 守卫（事件在但因子=1.0→留 NULL 登记）、L543-560 无锚点留 NULL、L574-583 只填 NULL 行禁回改、六步写库留痕（越界即停/备份/副本回验/单事务/指纹/锚点）。**Q2 未触发 R1 停手条款。**
- fp_diff 双窗（b5220：updates=5215；b5215：updates=4）均 `pass=true / changed=[stock_daily] / unexpected=[] / prev_days_unchanged=true`。

### Q3 R-3 timer 挂载 —— **部分成立（凭证瑕疵，SL-270 已裁定闭环）**
- ✅ `fusiontrader-dsde155.timer` 独立 systemctl 实测：**enabled=enabled / active=active / `OnCalendar=*-*-* 20:00:00`**（系统状态正常）。
- ⚠️ **`timer_install_evidence.txt` 内容与 SL-269 判据不符**：该文件头部自标「DS-DE-242/SL-DE-132 timer 挂载凭证」，正文 unit 清单/内容**全部是 `fusiontrader-dsde242-adjfactor.*`（20:10，adj 回补 timer）**，不是「dsde155 20:00 写 min_bar」凭证。交付件 §三/§四 已自纠声明（该 timer 属 DS-DE-242，非本单 R-3 交付物）。
- ⚠️ **可证伪检验（独立执行）**：`store_sys_realtime.db` 的 `min_bar` 表当前 **0 行**；`minute_update.py` 全文**写库语句 0 条**（连接 `mode=ro&query_only=1`，INSERT OR REPLACE 仅存于注释 L15/L103），`dsde155_main.py` L87-93 minute 分支仅调 `detect_minute_freshness`（只读检测）——**「dsde155 20:00 真正写 min_bar」在代码层无实现，未实际发生**。
- **矛盾定性（已闭环）**：SL-269 重粗评据「dsde155.timer 20:00 enabled/active + timer_install_evidence.txt 完整」判 R-3 PASS；本复核独立证实该凭证内容与写路径均不支持该判定。守门人随后以 **SL-270 重裁定**「R-3 按维持现状（选项 c）——本单不承担 min_bar 写入」，本复核独立证据（零写路径 + min_bar=0 行）与 SL-270 裁定一致，**矛盾已由守门人裁定闭环**，R-3 维持 detect_only 口径。交付件 R-3 按「超出即停手报守门人」处置合规；R11 不代判，仅如实记录裁定路径与独立复证。

### Q4 R-4 取证齐全 —— **基本过（瑕疵 1 项登记）**
- `data/slde132/` 13 件+全部在位：yaml_diff.patch / adj_factor_before.csv（5,221 行全 NULL）/ adj_factor_after.csv / pair_check_10.json / adj_factor_1130_summary.json / no_factor_stocks.csv（270）/ gap_report.json / main_b5220_*/（backup+fp_diff）/ main_b5215_*/（backup+fp_diff）/ anchors.jsonl×2 / idempotent_run2.log（+slde132_idem/）/ audit_1120_run.log / run_stats×2 / timer_install_evidence.txt / fingerprint_before.json。
- 回补脚本可复跑（routeA 766 行在位、CLI 参数化）；yaml_diff.patch 完整；主库 ro 直读证明 11-30 nonnull>0（独立完成，非采信交付件）。
- ⚠️ **瑕疵（登记不阻断）**：交付件 §四称 `adj_factor_after.csv` =「11-30 补前/补后全量 5,221 行对照」，**实际文件仅 270 行**（= no_factor 270 票名单快照，全 `is_null=1`，其中 0 只在 11-30 有行情行）——文件名与描述不符，易误导；补后真实状态已用主库 ro 直读（5,215/6）独立证实，**不影响 Q2 判定**，建议交付件更正该件描述或改名 `no_factor_270_snapshot.csv`。

### Q5 边界与红线 —— **过**
- 零写库（本复核全程 `mode=ro&query_only=1`；交付方写库仅 `stock_daily.adj_factor`+vendor/source 标记列，fp_diff `unexpected=[]`）。
- 未改 `LOCKED_CONFIG`（概念件，见裁定/复核文档引用）/ `data/sl-ar006/run_sl_ar006_oos_full_r.py`（**mtime=2026-11-28 12:52，本轮作业前未动**）/ 锁死判据。
- 无第三套复权口径（硬规矩 11）：routeA 仅 gbbq 单源 AD-012，脚本 docstring 明示「fore 永久禁用；backAdjustFactor 仅月度抽查不写库不覆盖 TDX」。
- 不判 gate/OOS 可用性，R3 判定权留 #409，本复核未消耗 R3/R6。
- `data/` 已 gitignore（`.gitignore` L4 `/data/`），`data/slde132/`、`data/slqa110/` 均不入 git。
- PROD md5 时窗自洽：`prod_md5_after.txt=627867fa…`（15:48 第一轮写后）；现库 `0061708a…`，db mtime=**16:12:40** = 第二轮 11-20 窗口 4 行写入（`main_b5215_20261201_161155`，16:09~16:15 取证链在案）——**无外来写入**。

### Q6 mtime 时序 —— **过**
- 派单 14:01:13 < 复核派单 16:06:30 < 交付件 16:16:38 < 本报告（16:2x）。交付件晚于派单 ✅；报告晚于复核单 ✅。

---

## 三、自造反例回应（不照抄交付件）

| # | 反例 | 独立回应 |
|---|---|---|
| **R-a** 「交付件已自证 PASS，复核可简化」 | 未简化：Q1/Q2 全部**独立 ro 直读**库文件与 yaml（11-30 5,215/6、11-20 14、比值分布 5,213 只全量重算均非采信交付件数字）；Q3 独立 systemctl + 代码层 grep + min_bar 行数可证伪检验；Q4 逐件抽查。**交付件自述仅作为待证对象。** |
| **R-b** 「yaml 只改了一半也能算开启」 | 独立直读确认 `incremental_import: true`（L61）且与 `minute.policy: incremental_import`（L43）**同值**，git diff 恰好 2 行无半改残留 → **算真正开启（配置层）**。但注意：配置层开启 ≠ 写入生效——代码层无消费者（Q3），「开启」仅对 yaml 改动作成立，**不代表 min_bar 会写入**，此语义已在 Q3 登记。 |
| **R-c** 「adj_factor 回补可以手动插值」 | 独立核验**不成立**：回补值全部来自真实 gbbq category=1 事件递推（AD-012）或库内锚点×事件增量；全量比值分布中 11 只非 1.0 乘数与事件票一一对应；R1 守卫（事件在但因子=1.0→留 NULL）拦截 14 票并逐票登记；无源 6 票维持 NULL；270 无因子票零触碰。**未发现手动插值/造数/倒推，R1 未触碰。** |

---

## 四、登记项（不阻断结案，交守门人）

1. **【Q3 凭证瑕疵，裁定已闭环】** SL-269 重粗评「R-3 PASS（dsde155.timer 20:00 + timer_install_evidence.txt 完整）」与本复核独立证据冲突：该凭证实为 DS-DE-242 的 20:10 adj 回补 timer；min_bar=0 行、代码层零写路径。**守门人已以 SL-270 重裁定：R-3 按「维持现状（选项 c）」——本单不承担 min_bar 写入**，本复核独立证据与该裁定一致。12-09 链路按 detect_only 口径过渡，min_bar 写入若需另立单（选项 a）归新单承接；R-1/R-2/R-4 不受影响。
2. **【Q4 瑕疵】** `adj_factor_after.csv` 实际为 270 票 no_factor 名单快照（270 行），与交付件 §四「全量 5,221 行补后对照」描述不符——建议更正描述或改文件名（补后状态已由主库 ro 直读独立证实，不影响判定）。
3. `data/slde132/` 中 `.md` 文档件（派单/交付/粗评）16:1x 后已从 data/ 挪至 `虚拟团队/流转/`（git 不追踪 data/，无越权）；取证主体 13 件仍在 data/slde132/。

---

## 五、边界声明

- 只读：主库/实时库全程 `file:...?mode=ro&query_only=1`；未写 `data/fusiontrader.db`、`data/slde132/`、`scripts/`、交付件/派单/取证件；未改 LOCKED_CONFIG/`run_sl_ar006_oos_full_r.py`/锁死判据
- 未判 gate/OOS 可用性；R3/R6 未消耗（R3 留 #409）
- 临时取证 `data/slqa110/`（出仓即清，不入 git）；本报告不覆盖任何他人结论原文

---

## 六、结论：**PASS（放行，附 Q3 凭证瑕疵 + Q4 瑕疵 2 项登记；R-3 由 SL-270 裁定维持现状）**

SL-DE-132 返工重交（R-1✅ R-2✅ R-4✅，R-3 按 SL-270 裁定维持现状）独立复核：**Q1/Q2/Q5/Q6 全过（独立 ro 直读 + git diff + systemctl + 代码层核查 + 可证伪检验），Q4 基本过（瑕疵 1 项），Q3 部分成立（凭证内容实为 DS-DE-242 的 20:10 adj timer；本复核独立复证「min_bar=0 行 + 代码零写路径」，与守门人 SL-270「R-3 维持现状（选项 c）」裁定一致，矛盾已闭环）；R1 红线零触碰（回补值来源独立重算证实为真实 gbbq 事件递推，非插值造数）。** R-1/R-2/R-4 三条核心返工项独立验证成立，建议结案评审按「R-1/R-2/R-4 结案 + R-3 维持 SL-270 裁定（detect_only 口径，如需 min_bar 写入另立单）」处理；登记项 2（after.csv 描述不符）建议交付件更正描述或改名。

*测试/质量 · 2026-12-01 · SL-QA-110 · SL-DE-132 · **PASS（附 2 项登记）** · 红线 0 · Q1/Q2/Q5/Q6 过 · Q3 凭证瑕疵（R-3 由 SL-270 裁定维持现状，矛盾闭环）· Q4 瑕疵登记 · 11-30 NULL 5221→6 独立证实 · 零写库 · R11*
