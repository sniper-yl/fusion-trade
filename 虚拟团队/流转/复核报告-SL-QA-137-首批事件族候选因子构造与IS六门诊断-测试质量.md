# 复核报告 · SL-QA-137 · SL-DEV-057 首批事件族候选因子构造与 IS 六门诊断 · R11 独立复核 · 测试/质量

> **单号**：SL-QA-137（#5043，已派发）｜ **被复核**：SL-DEV-057（#5042，待复核）｜ **复核人**：测试/质量（真独立会话，非守门人 / PM / 开发 / 架构）
> **复核对象**：`交付-SL-DEV-057-首批事件族候选因子构造与IS六门诊断-开发.md`（19,420B / 2026-12-23 00:21:37）＋ `patch-SL-DEV-057-…-开发.patch`（35,322B）＋ `scripts/sldev057_pead_margin_is.py`（34,346B / 774 行）＋ `data/sldev057/is_matrix_20261222_230521.json/.csv`
> **原始派单**：`派单-SL-DEV-057-…-PEAD与两融-开发.md`（2026-12-22 21:34:41）｜ **粗评**：`粗评-SL-DEV-057-…-守门人.md`（AR-125，2026-12-23 00:45:49）
> **本报告 mtime**：2026-12-23 01:3x（晚于交付 00:21:37、粗评 00:45:49、原始派单 21:34:41，满足 R11.1）
> **取证**：`python3 -I` / `.venv/bin/python -I` + `mode=ro&query_only=ON`（主库）/ `mode=ro&immutable=1&query_only=ON`（两融库）；全量独立复跑至 `/tmp/slqa137/`（隔离输出目录，生产零写）。

## 〇、独立性声明与三必答

**独立性声明（R11 必填）**：全部数字由复核方独立复跑与只读直查产出，**不采信开发自述、守门人粗评与派单转述**。按粗评 AR-125 §三「必核六项」逐条独立实测，并**超出最低要求做了 9/9 因子全量独立复跑**（要求 ≥3 因子）；唯一证据来源为本报告 §四 Evidence Matrix 所列命令与原始 stdout。

1. **数据口径声明**：本单为策略线 IS 诊断（PEAD P-1~P-4 + 两融 M-1~M-5），主口径 = `universe_snapshot_pit` 全名册（756,951 行 / 204 期 / `research_universe_v1_pit`），`included=1` 仅作敏感性；信息到达日 `announce_date`，30 日 as-of，>180 天标迟披露；前向收益沿用 `src/factors/cross_section.py::build_period_frame`（HFQ close，5 日），未引入第三套复权口径；R3 路径 (b)（IS + 多重检验标注），2026-10-30 期只作 IS 截面之一，不构成新 OOS 使用。
2. **指标来源声明**：全部 IC / RankIC / ICIR / t / p / 门控 / 敏感性 / 事件计数 / 两融覆盖 / 跳变计数由复核方独立复跑 `scripts/sldev057_pead_margin_is.py --out-dir /tmp/slqa137`、`/tmp/slqa137/indep_probes.py`、`gate_recompute.txt`、`c1_probes.txt` 产出；CSV MD5 与交付件逐字节相等，JSON 深层 diff 仅 3 个 `meta` 运行态字段。
3. **未成交 / 未执行记录**：本单**无交易下单、无成交、无 `--official` / `--confirm-execute`、未消耗 R3**；未执行任何生产库 `UPDATE/INSERT/DELETE/DDL`、未回补、未改表、未改索引状态、未判 gate、未签字、未派单、未提交 git；临时核验 worktree `/tmp/slqa137_wt` 已删除。

> **派单形态说明（C-3）**：流转目录无独立 `派单-SL-QA-137-*` 文件；依用户指令「执行：SL-QA-137」开工，复核判据由索引 #5043、原始派单 `派单-SL-DEV-057`、交付件 §二–§八 与粗评 AR-125 §三「必核六项」重建覆盖（与 DS-QA-330 同形态）。

---

## 一、结论摘要

| 必核项（AR-125 §三） | 复核实测 | 判 |
|---|---|---|
| 1. ≥3 因子全量重算（M-5/P-1/M-2） | **9/9 因子全量独立复跑**（1,170.9s）；输出 CSV MD5 `aa29232a…` 与交付**逐字节相等**；JSON 深层 diff 仅 `meta.generated_at`/`elapsed_s`/`head_commit_at_run` 3 项（运行态），**全部 9 因子指标、gates、敏感性、sample_sizes、thin_periods、group_diagnostics 零差异** | ✅ PASS |
| 2. P-1 降级 73.2% 与事件计数 | `events=140165`、`event_selected=121227`、`p1_sigma_fallback=88695`（**73.16% ≈ 73.2%**）、`p1_undefined=24047`、`multi_event_codes=12639`、`late_disclosure_events=16759` —— 与交付逐项相等；独立直查 `stock_pead_factor` 140,165 行 / 2007-10-30~2026-11-18 / stage1 105,253 + stage2 34,912 | ✅ PASS |
| 3. 两融 199 期 / 5 剔 / 2 薄期 | `periods_evaluated=199`、`period_excluded_outside_margin_range=5`、`m5_join_fail_or_zero_mv=5008`、2 薄期（2026-09-30 n=19、2026-10-30 n=26）、`margin_dates=4019` / 2010-04-20~2026-11-06；独立直查 09-30=166 / 10-30=366 / 11-04=500 / 11-05=2,321 / 11-06=3,539 / 11-09=0 | ✅ PASS |
| 4. 零写库与 R3 未消耗 | 脚本两处 `sqlite3.connect` 全为 `mode=ro&query_only`；无 `--official`；主库 mtime 2026-12-22 23:32:44、两融库 11-27 10:24:35、validation.py 11-26 22:53:08 全未变；`factor_validation_results` 1944/676/3/3 未变；9/9 行 recommendation 均标「未经新样本外验证」 | ✅ PASS |
| 5. MD5 与 patch apply | 4 件 MD5 与交付 §七逐一相等；baseline `2776240` 干净 worktree `git apply --check` rc=0、`git apply` 774 行解出 MD5 `476cd4f0…` = 脚本、`git apply -R --check` rc=0 | ✅ PASS |
| 6. 敏感性抽核 | 全量复跑逐字节复现 `included=1` 与「剔除复权跳变窗口」两套敏感性（M-5 主口径 IC 0.0348/t 3.58 → included 子集 0.0179/t 2.15 G1 未过；P-1~P-4 全部转负；无口径把 8 个淘汰因子翻正） | ✅ PASS |

**裁定：PASS_WITH_CAVEAT** —— 六项必核全 PASS、9/9 因子全量独立复跑确定性复现；CAVEAT 为继承粗评 AR-125 的既有边界（C1–C6，R3 路径 b 不得送验）+ 复核新发现 C-1（交付 §五-1 对 `sh.6000xx` 跳变只数 13，实为 14；**不影响结论**）+ C-3（无独立复核派单文件）。交付可放行守门人 gate → #5042/#5043 结案链；**不得送验/不得接 OOS**（R3 已由 #409 消耗）。

---

## 二、口径逐条与独立门控复算

- **as-of / 多事件 / 迟披露**：`announce_date ≤ reb` 且 `reb − announce_date ≤ 30 天`；多事件取最新 `announce_date`、同日 tie-break 取 |SUE|/|change_pct| 更大者（实现二选一已登记）；`announce_date − report_period > 180 天` 标 `late_disclosure=1` 单独分组诊断（全表 24,736 行，选中事件内 16,759 条）；负滞后保留。与交付 §一.1 一致。
- **P-1 σ 降级**：`sigma_delta` 缺失/0 降级 `change_pct` 并打 `sigma_fallback` 标记（88,695 / 121,227 = 73.16%）；`p1_undefined` 24,047 未伪造 σ。与交付一致。
- **两融剔期**：`sys_margin_stock_daily_hist` 4019 个日期（2010-04-20~2026-11-06），204 期中 5 期超出覆盖剔除、199 期入评；缺期跳过不填充，`m5_join_fail_or_zero_mv=5008`。与交付一致。
- **HFQ / 前向收益**：`codes_total=5561`、`codes_loaded=5489`、`code_load_failed=72`、`no_bar_at_reb=35160`、`adj_jump_fwd_window=1804` —— 与交付 §五 72 码加载失败、5,008 条 join 失败如实登记一致。
- **门控独立复算**（`.venv/bin/python` + `scipy.stats.t.sf(df=n−1)`，对交付 CSV 9 行逐行复算）：9/9 `t_pvalue` 与独立复算误差 <1e-9（如 M-5 `p=0.00043012415`）；G1/G2/G3/G4 布尔值与 CSV 全等；`bonferroni9` 全 False（M-5 `0.0004301×9=0.00387 < 0.01` 但 G2/G6 未过）；按守门人粗评 R6 `m=454` 口径，`0.0004301×454=0.1953 > 0.01` **不过多重检验线**。9/9 均标「未经新样本外验证」。

## 三、CAVEAT 与观察项

- **C-1（本复核新发现 · 数据侧枚举笔误，不影响结论）**：交付 §五-1 称 2026-11-02 `adj_factor` 跳变 15 只中「**13 只 `sh.6000xx`**」并列举 13 码；独立窗口函数复算（`|adj_factor_t/adj_factor_{t−1}−1| > 1%`）得 **15 只票、其中 14 只 `sh.6000xx` + 1 只 `sz.001393`**，交付枚举漏列 **`sh.600052`**。交付「15 只票总」与「该批 15 码在 2026-10-30 PEAD 截面 166 只中为 0 只」均成立（独立核验：2026-10-30 前 30 日 PEAD 事件代码并集 175 只 ∩ 跳变 15 码 = **空集**）。建议移交数据侧观察项时按 14 只更正枚举，不影响 IS 结论与「剔除跳变窗口」敏感性。
- **C-2（继承粗评 AR-125）**：① R3 路径 (b)，2020+ 重算/正交/换持有期任一变更须新预注册 + 记试验次数，本轮不得直接送验；② PEAD 当前混合定义淘汰、重试须分族；③ M-5 唯一正向 IS 证据但 G2/G6 未过、2020+ 段不显著，建议改造而非送验；④ R6 `m=454` 下 p=0.00043 不过线；⑤ 两融有效覆盖止 2026-08-31、数据止 2026-11-06；⑥ 72 码加载失败 / 5,008 条 join 失败 / 2 薄期如实登记。
- **C-3**：无独立 `派单-SL-QA-137-*` 文件；判据按索引 #5043 + AR-125 §三重建覆盖。
- **C-4**：交付实跑 HEAD `3bfeb71`，复核复跑 HEAD `16f8049`（期间 PM 并发推进），因 `validation.py` 与因子模块文件域零交集，9/9 结果与敏感性逐字节相等，**并发提交未污染结果**。
- **C-5（复核自身边界）**：全程只读 + `/tmp` 隔离输出，零写库、零代码改动、零索引/台账他处改动；staged = 0。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `.venv/bin/python scripts/sldev057_pead_margin_is.py --out-dir /tmp/slqa137` | 9/9 因子全量独立复跑 EXIT=0；CSV MD5 与交付逐字节相等；JSON 深层 diff 仅 3 meta 字段 | `/tmp/slqa137/rerun.log` | 2026-12-23 01:29:14 | 4883 | `cf30b0c5422d1f3173664d80d5b3745d` |
| E2 | `python3 -I /tmp/slqa137/indep_probes.py` | PEAD 140,165 行 / PIT 756,951/204 / 两融 4019 日期与 09-30~11-09 逐日行数 / 跳变 15 只 / 库与 validation.py mtime | `/tmp/slqa137/indep_probes.txt` | 2026-12-23 01:11:52 | 975 | `0df965dcb6d779223f67997f637990ff` |
| E3 | `grep` 边界审计（只读 URI / 写 SQL / `--official`）+ `md5sum` 4 件 + `stat`（详见产物） | 两处只读 URI、无写 SQL/无 `--official`；4 件 MD5 与交付 §七逐一相等；patch baseline `2776240` apply/reverse rc=0 | `/tmp/slqa137/boundary_md5.txt` | 2026-12-23 01:12:58 | 1704 | `13fd391b9a10654af94d13882afe8c5c` |
| E4 | `.venv/bin/python -I` 对 CSV 9 行用 `scipy.stats.t.sf(df=n−1)` 复算门控 | 9/9 p 值误差 <1e-9；G1–G4 全等；R3 标签 9/9；M-5 `p=0.00043` 在 m=454 下不过线 | `/tmp/slqa137/gate_recompute.txt` | 2026-12-23 01:14:28 | 1726 | `afc4f4ea3534e591fdfee69ee3442e3d` |
| E5 | `python3 -I` 跳变窗口 + PEAD 30 日并集交 + JSON 薄期/敏感性 | C-1：15 只（14 `sh.6000xx` + 1 `sz.001393`，漏 `sh.600052`）；PEAD 30 日并集 175 ∩ 跳变 = 0；薄期 09-30 n=19 / 10-30 n=26 | `/tmp/slqa137/c1_probes.txt` | 2026-12-23 01:23:22 | 668 | `e8247c3cefd1cf314994c76bde5f12c7` |

*测试/质量（真独立会话） · 2026-12-23 · SL-QA-137 · 9/9 因子全量独立复跑 PASS_WITH_CAVEAT*
