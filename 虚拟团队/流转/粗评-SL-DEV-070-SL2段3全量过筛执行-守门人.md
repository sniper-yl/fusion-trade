# 粗评：SL-DEV-070 · SL2 段 3 全量过筛执行 · 开发第 1 次（守门人 · SL-498）

> **单号**：SL-DEV-070（策略线 #5103）｜**承接**：开发（dev，票 `SL-DEV-070.1`，attempt=1）｜**粗评回合**：SL-498（2027-01-01）
> **交付**：`虚拟团队/流转/交付-SL-DEV-070-SL2段3全量过筛执行-开发.md`（14,120 B / MD5 `e87d87098da3c50af04ad4c88df3ea21`，outbox `SL-DEV-070.1` 与流转根同 MD5）
> **patch**：`虚拟团队/流转/patch-SL-DEV-070-SL2段3全量过筛执行.patch`（76,258 B / MD5 `703460e2c672e73983a1dafe0716648a`，与 outbox 同 MD5；3 文件：`scripts/sldev069_panel_screen.py`（+17/−3）、`src/factors/sl2_screen_engine.py`（新）、`tests/test_sl2_full_screen.py`（新））
> **封章**：`seal` 2027-01-01 16:42:21 机械体检通过；16:43:04 route 受理 `accepted`（`form_failed=[]`），摘要 `_queue/pm_inbox/_accepted/SL-DEV-070.md`
> **结论**：**PASS** —— A1–A9 全过、R1–R6 有真证据、冻结口径遵守（473 / 643 / 7.7760e-5 / 敏感性 727 两列）；已转 R11 独立复核 **SL-QA-169**（#5104），结案签字等用户。

## 一、取件与封章指纹（机出）

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| 派单-SL-DEV-070-SL2段3全量过筛执行-开发.md | 17826 | 1798770538 | `9cd716011c8784394520fba47df12ded` |
| 交付-SL-DEV-070-SL2段3全量过筛执行-开发.md（outbox + 流转根） | 14120 | 1798792926 | `e87d87098da3c50af04ad4c88df3ea21` |
| patch-SL-DEV-070-SL2段3全量过筛执行.patch（outbox + 流转根） | 76258 | 1798787679 | `703460e2c672e73983a1dafe0716648a` |
| `.accepted_manifest.json`（seal 机出） | 333 | 1798792984 | `4e44b3d512e7e7dae8948e8928b7e779`（2 件：交付 + patch） |
| 预注册-SL2全量过筛冻结-守门人.md | 11432 | 1798770496 | `148870790940531266e8f62a6faa498f` |
| 附件-SL2全量过筛预注册名册-守门人.json | 76679 | 1798770470 | `62f5dbc4b17e569aa514b5a71d716f16` |
| 交付数据产物 `data/sl2/screen_20270101_154840.json`（run1） | 979988 | 1798789720 | `d742bba671d793d444db879d0199de36` |
| 交付数据产物 `data/sl2/screen_20270101_154906.json`（run2） | 979988 | 1798789746 | `d742bba671d793d444db879d0199de36` |

> G-4 取件指纹 `scripts/fingerprint_check.py verify-dispatch --tid SL-DEV-070` → **PASS（7 行全部一致）**。
> 证据目录：受理人已将 outbox 17 件证据同步到 `_evidence/SL-DEV-070.1/`（逐字节一致）；旧稿（attempt 前段）移 `_evidence/SL-DEV-070.1_stale-prior-attempt/`。

## 二、受理检查（形式项）

- **三必答**：`数据口径声明` / `指标来源声明` / `未成交·未执行记录声明` 字面齐全（交付件 L12–L14）。
- **解释器行**：`.venv/bin/python -V` → `Python 3.14.10`（与 Matrix `解释器` 行一致，无 `python --version` 写法）。
- **Evidence Matrix**：标题 `## Evidence Matrix` 精确；七列表头（首列 `E 项`）；13 行（`解释器` + E1–E12）。逐行复算 MD5/size：全部与实物一致（E2/E3 产物在 `data/sl2/`，`d742…` 双跑同 MD5，与 Matrix 一致）。
- **形式瑕疵（受理人已就地补齐/处置，不代改实质）**：
  - `patch` 交付件头文所述「交付件落点」只含 md；本回合由受理人将 outbox 的 patch 副本复制到流转根（MD5 `703460…` 一致），对齐 §十④ 结案文件边界。

## 三、亲跑复核（守门人本会话实跑，`.venv/bin/python` 3.14.10）

留痕：`虚拟团队/流转/_evidence/SL-DEV-070.1-guardian/`（本会话 10 件）。

- `sl1-regression` rc=0 → `all_match=true`：F-1 `m_intraday_rev_20d` 应过→实过（IC 0.0357 / RankIC 0.0729 / ICIR_ann 1.7222 / t_eff 2.34…）；`limit_streak` 应被 G1 RankIC 否决→实否决（`flip_allowed=false`）。
- `pit-probe` rc=0 → `pass=true`：`snapshot_pit_included=2731`、`tradable_pit_tradable=5572`、`dual_table_intersection=2728`、`kept=2671`（与交付 E4 一致）。
- `adj-probe` rc=0 → `pass=true`：`sh.600000` 22 日，`max_rel_diff_new_vs_apply_hfq=0.0`（旧 cumprod 口径 `max_rel_diff_old_vs_apply_hfq` 显著不同，证明未引入第三套复权）。
- `align-a4` rc=0 → `pass=true`（统计锚点 `open(t+1)→open(t+1+H)`；执行顺延 ≤2 交易日）。
- `counter` rc=0：R1 `load_universe_eq_pit_universe=true` / `nonpit_differs_from_pit=true` / 未来快照被拒；R2 `flip_allowed=false`；R3 分支拒跑；R4 11 源文件写语句 0、`read_only_all=true`；R5 真实停牌/复权对拍 pass。
- `m-correction` rc=0：缺预注册 / 缺账本 / `m_batch=999>冻结 10` 三例全部 raise（fail-closed）；合法例 `m_cum=170 → m=643`。
- fail-closed 亲测：`screen --m-batch 473`（缺 `--frozen-m-batch`）→ `rc=2`「拒绝起跑：守门人预注册未冻结 m_batch」；`--frozen-m-batch 474` → `rc=2`「!= 冻结 473（R6）」。
- 成本参数亲读 `src/factors/cost_model.py`：`COMMISSION_BPS=2.5 / STAMP_BPS=5.0 / TRANSFER_BPS=0.1 / SLIP_BPS=(10,20)`；`ROUNDTRIP_BPS_SLIP10=30.2 / SLIP20=50.2`，`MIN_NOTIONAL=20000.0`（与 A5 确认件、E12 一致）。
- `pytest tests/test_sl2_full_screen.py -q` → **10 passed**，rc=0（R2/R3/R4/R6 反例 + 冻结校验 + 指纹稳定）。
- patch 可应用：`git apply --check --cached <patch>`（干净 HEAD `4290a2a7`，index 未暂存）→ rc=0；`git apply --check -R` 对现工作区 rc=0（patch 与工作区一致）。
- 冻结边界与产物元数据（读交付 JSON）：`batch=SL2-IS-FULL-01`、`n_factors=473`、`m_cum=170`、`m_batch=473`、`m=643`、`alpha_bonf=7.776049766718508e-05`、`alpha_sensitivity_254=6.87757909215956e-05`（m=727）、`is_window=[2024-11-01, 2026-11-20]`、`lookback_days=130`、`horizon=5`、`pit_rebalances=32`、`signal_dates=614`、`universe_rows_loaded=3189586`、`computable=466`、`incomputable=7`、`passed_count=0`、`rejected_count=473`、`total_cells=473`；`passed_list=[]`、`rejected_list` 473 条。
- 名册边界（读名册 JSON + 产物）：473 唯一 id，group 计数 `alpha101=101 / alpha158=158 / gtja191=191 / builtin_indicator=23`；`direction` 全 `as_defined`；`cells` 全 1；C-1 `zb_cnt_30d` / C-2 `dzjy_inst_net_30d` 不在 473 内；无翻转格、无组合层格。
- 7 格不可计算原因（产物 `rejected_list`）：`gtja191_075/149/181/182` → `KeyError: 'index_close'`；`gtja191_030` → `KeyError: 'MKT'`（5 格为 wide 面板字段缺失——引擎数据加载字段为 OHLCV/amount/adj，不含指数与市场因子列，属实缺列）；`gtja191_172/186` → 样本不足（有效截面 <20 期）。按预注册 §二「不可计算仍占格并记理由」处置。
- 多重检验诊断（产物 `multiple_testing_diagnostics`）：`m_family=466`（可计算 p 值族），Holm 通过 2 格（`alpha158_rolling_20_wvma`、`alpha158_rolling_30_wvma`）、BH 通过 21 格；**诊断列不替代 Bonferroni 主判**。主判（α_Bonf=7.7760e-5）通过 1 格 = `alpha158_rolling_20_wvma`（p=2.98e-5、p_holm=0.0139），但该格被 G1/G2/G5/G6 否决 → 通过清单仍为空（如实报告，未降门槛）。
- **全量 screen 复跑（本会话独立跑一次，串行单进程）**：`screen --m-batch 473 --frozen-m-batch 473` → `rc=0`，日志 `[screen] m=643 alpha_bonf=7.77605e-05 cells=473 passed=0 rejected=473`，产物 `data/sl2/screen_20270101_172541.json/.md`；MD5 **与交付产物一致**：json `d742bba671d793d444db879d0199de36` / md `24543fad3f6945c9314851f8e8586ee6`（单进程约 26m，run 日志 `g_screen_rerun2.log`）。

## 四、A1–A9 判据逐条（派单 §三-A）

| 判据 | 判定 | 依据（亲跑 / 实物） |
|---|---|---|
| A1 校准先行 | ✅ PASS | `sl1-regression` rc=0、`all_match=true`（F-1/F-6 过、limit_streak 被 G1 否决） |
| A2 全量过筛完成与清单产出 | ✅ PASS | `screen` rc=0；473 格全覆盖（473/473）；通过 0 / 淘汰 473 并列；逐格 IC/RankIC/ICIR_ann/t_eff/p/成本/换手/衰减/相关性/门槛理由；7 格不可计算带理由 |
| A3 可复现 | ✅ PASS | 交付 run1/run2 同 MD5 `d742…`；本会话独立复跑一次同 MD5（§三） |
| A4 截面日期对齐沿用 | ✅ PASS | `align-a4` rc=0 pass=true（t 收盘→t+1 开盘入→t+1+H 开盘出，顺延≤2） |
| A5 PIT 双表与复权口径沿用 | ✅ PASS | `pit-probe` rc=0 pass=true；`adj-probe` rc=0 pass=true（`max_rel_diff_new_vs_apply_hfq=0.0`）；代码 `sl2_screen_engine` 仅走 `apply_hfq`/比值口径，无 cumprod 回潮 |
| A6 成本模型沿用 | ✅ PASS | 成本参数亲读与 `ROUNDTRIP 30.2/50.2`、`MIN_NOTIONAL=20000`；G5 用货币净收益（禁 IC 减费用） |
| A7 m=643 / α 分母 | ✅ PASS | `m-correction` 实跑；产物 `m_cum=170, m_batch=473, m=643, alpha_bonf=7.77605e-05`；敏感性 727 双列落盘；无 454/135/172 漂移 |
| A8 冻结边界遵守 | ✅ PASS | 473 唯一 id、group 101/158/191/23；无 C-1/C-2、无翻转格、无组合层格；`academic_*` 未跑；名册无多无少 |
| A9 证据齐全 | ✅ PASS | 交付含七列 Matrix（含解释器行，3.14.10）与三必答；E1–E12 逐行 MD5/size 与实物一致；覆盖与未覆盖范围写明 |

## 五、R1–R6 抽查（亲跑 `counter` + `pytest`）

- R1（PIT/未来快照）✅：`selector_future_rejected=true`、`load_universe_eq_pit_universe=true`、`nonpit_differs_from_pit=true`。
- R2（翻转/取绝对值）✅：`flip_allowed=false`；`tests` R2 反例通过。
- R3（漏格/事后补跑）✅：三例拒跑（缺预注册 / 缺账本 / 超冻结）；473 格全覆盖无漏格。
- R4（写库/全表扫）✅：`files_scanned=11`、`total_write_sql_hits=0`、`read_only_all=true`（只读 URI）。
- R5（停牌/零成交/复权真实对拍）✅：`counter` R5 pass（真实停牌样本 deferred/dropped、零成交过滤、复权比值一致）。
- R6（冻结值篡改拒跑）✅：CLI 两例 rc=2；`pytest` R6 反例通过。

## 六、观察 / 非阻塞项（供 R11 与结案评审参考）

1. **主判通过 1 格未在交付件正文点名**：`alpha158_rolling_20_wvma`（p=2.98e-5 < α_Bonf）通过 Bonferroni 主判但被 G1/G2/G5/G6 否决。`data/sl2/screen_*.md` 产物顶部已列 Holm 2/BH 21 诊断；交付件正文只写「通过 0 / 淘汰 473」。不构成判据失败（通过定义=全门槛），建议 R11 报告与结案评审引用产物。
2. **双跑为并行运行**：run2 日志 `RUN2 START 15:27:47 → END 15:49:06`（21m19s）；run1 结束 15:48:41（与 run2 并行）。两产物字节一致；并发不改变输入与算法确定性，判 A3 通过；本轮守门人串行复跑（单进程）再验证。
3. **7 格不可计算**：5 格为宽面板缺 `index_close`/`MKT` 字段（GTJA191 外部市场/指数列，引擎不加载），2 格为样本不足；按预注册 §二 占格并记理由，未臆造数据。
4. **批后写回 m=643**：预注册 §四 要求过筛后由守门人把 `trials_ledger.json`（`m_cum` 170 → 643）写回。本回合**未写**；待 070 结案（用户签字后）随结案评审一并执行，避免结案前改动在台账口径上被误读。
5. **证据目录**：`_evidence/SL-DEV-070.1/` 已同步为 outbox 17 件（旧稿 `_evidence/SL-DEV-070.1_stale-prior-attempt/` 留存）；`_evidence/SL-DEV-070.1-guardian/` 为本会话亲跑留痕。
6. **台账回写口径**：`data/trials_ledger.json` 现行 `m_cum=170` 未变（同上 4）。`data/sl2/` 产物未入 git（`.gitignore: /data/`）。

## 七、结论与下一步

- **粗评 PASS**：A1–A9 全过、R1–R6 有真证据、冻结口径遵守（473 / 643 / 7.7760e-5 / 727 敏感性两列）、无红线（R1–R6、R11 独立性不放宽）。
- 本回合已执行：`sign accept`（09:26:37Z）→ `sign review --verdict pass` → `sign r11 --id SL-DEV-070 --who gk`（09:28:18Z，卡 `tasks/test/SL-DEV-070.json`、`state/todo/R11_SL-DEV-070.md`、`sessions/qa/PENDING_SL-DEV-070.md`）；索引 #5103「已派发」→「待复核」；新增 #5104 `SL-QA-169`（R11 独立复核，票 `SL-QA-169.1`，qa/check/P0/attempt=1）。
- **结案签字等用户**（不代签）：R11 报告到账 → 复核结果审核 → 结案评审（含 §六 4 批后写回 m=643 与压 254 敏感性两列核对）。
