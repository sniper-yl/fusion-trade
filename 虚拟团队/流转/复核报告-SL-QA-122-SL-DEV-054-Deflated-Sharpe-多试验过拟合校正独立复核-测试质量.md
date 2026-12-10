# 复核报告 · SL-QA-122 · SL-DEV-054 Deflated Sharpe Ratio（DSCR）多试验过拟合校正独立复核

【复核报告】
产出会话：测试/质量（独立会话，接续） · 2026-12-10 18:43 +0800
复核对象：SL-DEV-054（索引 #5019）交付件 + 取证 `data/sldev054/` + 代码 + 库内只读实测
对应复核单：复核单-SL-QA-122-SL-DEV-054-Deflated-Sharpe-多试验过拟合校正独立复核-测试质量.md（mtime 2026-12-10 18:30:52 +0800）
本报告 mtime：写入时刻 2026-12-10 18:43 +0800（晚于复核单，满足 R11.1 时序）
独立复跑取证：`data/dsqa122/`（QA 独立目录，未覆盖开发取证）

> **独立性声明（R11）**：本报告由测试/质量会话独立产出，不采信守门人粗评、开发自检与 `counterexample_checks.json` / `no_auto_write_scan.json` 自报结论（仅作对照）；所有结论由 QA 自跑脚本、自写论文参考实现或 AST 探针得到。

---

## 三层结论

**事实（独立实测可证）**
1. **单测与主路径回归**：QA 自跑 `pytest tests/test_sldev054_deflated_sharpe.py -q` → `40 passed in 3.70s`；`pytest tests/test_b4_cross_section.py tests/test_factors_testing.py tests/test_s2_gates.py -q` → `36 passed, 14 warnings in 6.45s`（主路径零回归）。
2. **① DSCR 量纲 + 论文公式对拍**：QA 自写参考实现（Bailey & López de Prado 2014：`E[max SR]=σ[(1−γ)Φ⁻¹(1−1/N)+γΦ⁻¹(1−1/(N·e))]`、`PSR=Φ((SR−E[max])√(T−1)/√(1−γ₃SR+(γ₄−1)/4·SR²))`、`dscr=SR−E[max]`），对 4 组用例逐项比对模块输出 → `paper_all_match=[True,True,True,True]`（E[max]/dscr/PSR 全同，容差 1e-9）。`E[max SR]@N=135,σ=1.0` 模块=参考=`2.634443719668993`；`dscr` 为夏普点、`psr` 为 0~1 概率，字段分离明确；`is_admission_basis=False` 恒真。
3. **n_periods=2 短样本如实**：真实取证 `backtest_sharpe_dscr_qa.json` 中 `s3_threshold` `n_periods=2`、`e_max_sharpe=2.634444`、`psr=0.002551`、`significant=false`（未夸大）；`T=0` 行 notes 明示「T=0<2，PSR 退化为阶跃判定」。无「把 T=2 当充分样本」的呈现。
4. **② admission opt-in 合规（QA 自写 AST 探针）**：`admission.py` 顶层 dscr import `[]`（惰性导入仅在 `annotate_admission_dscr` 函数体 L74）；`run_admission` 参数 `['codes','db_path','csv_path','cross_section','cs_max_codes','cs_reb_dates']`，无 dscr 参数；`validation.py` 对 deflated_sharpe/dscr 零引用；`annotate_admission_with_dscr` 后入参 dict 未变、原字段逐一不变、仅新增 dscr 子 dict、`is_admission_basis=False`；无 sharpe 时记 `no_sharpe` 不造数。QA 自写 AST/SQL 禁写扫描对**新增算子模块** `deflated_sharpe.py` → `MODULE_VIOLATIONS=[]`。
   - 说明：`admission.py` 的 `archive_all_latest`（L28-29 `UPDATE ... SET` / `commit`）为**本单之前既有代码**；`git diff -- src/factors/admission.py` 显示本单仅 `97 insertions(+)`（全部 opt-in 增量），既有写路径零改动。故零写库断言针对本单新增代码成立，不成缺陷。
5. **③ N=135 台账来源**：QA 独立调 `resolve_n_trials('data/sl-dev025/trials_ledger.json')` → **135**；规范单点台账 `data/trials_ledger.json` 不存在（遗留项，如实）。缺台账自构用例 → `TrialCountNotRegistered`，消息含「试验次数未登记」；无 N 字段台账同样拒绝；CLI 实跑缺台账 → `exit=3`、输出文件不存在、stderr 含「试验次数未登记」。N 机械读取、未默认/未反推。
6. **④ σ=1.0 缺省 + ICIR 代理量纲**：取证顶层 `sr_std=1.0`、`sharpe_source='icir'`、`note` 明示「icir 源=截面 ICIR 作夏普代理；sharpe 源=策略级回测夏普」；`scripts/sldev054/run_dscr.py --help` 标注「缺省用锁定缺省 1.0，仅诊断」；交付 §八-2/3 将 σ 缺省与 ICIR→夏普量纲近似列为遗留、并建议正式判定前以策略级真实夏普复核。QA 判定标注**成立**（详见登记项 2 的精确口径）。
7. **⑤ 口径锁定 + 可复现**：QA 自写重算指纹 `sha256:c5c494d1843161fd9258c7fd37814ba3032fb66bd870d986d96205c706a72bc5`，与模块常量、`dscr_config_locked.json`、复核单期望四者逐字一致。QA 独立重跑两份取证 JSON 至 `data/dsqa122/` → 与开发取证**除 `generated_at` 外逐字一致**（`per_factor_dscr.json` 26 因子、`backtest_sharpe_dscr.json` 9 因子，N=135、fp 同）。PROD md5 复核前后均 `2bfe5705c132037b8e90a7044e86991a`（未写）。
8. **⑥ 反例 R1~R3 自构全拒**：R1 缺台账/无 N 字段/CLI exit 3 全拒；R2 `psr_threshold 0.95→0.5`、未知键、算子里带漂移 config 三类全抛 `DscrConfigDriftError`；R3 无准入判决函数定义、validation 主路径零引用、入参不被改动。
9. **交付首屏主体口径**：交付首屏「非 PM/守门人/架构/数据工程/测试自兼」成立（R11 必派、QA 独立全部重跑）；「非编排子代理」表述偏宽（复核单要求 7 已列明），QA 不凭首屏声明采信，据实记录为登记项。

**推断（基于事实的分析，非实测结论）**
1. 公式对拍 4 组（含 N=135/T=2、N=135/T=252、N=10/σ=0.5、N=454/σ=1.2）全同，DSCR 量纲区分与论文口径一致；PSR≥0.95 判定仅诊断。
2. `sharpe_proxy='icir'` 字段显式出现在 `admission_dscr_annotation.json`（顶层 + 26 行），而 `per_factor_dscr.json` 以顶层 `sharpe_source='icir'` + `note` 表达同一口径——两种呈现均明确代理性质，不构成口径隐瞒。
3. σ=1.0 缺省的「无真实试验夏普分布」提示落在 CLI help / 配置注释 / 交付遗留段，逐行 `notes` 未重复；不影响数值正确性，但可强化可追溯性（登记项）。

**未知（未实测/不在本单范围）**
1. 规范单点台账 `data/trials_ledger.json` 尚未固化，现行 N 取自 sl-dev025（135）；固化后 resolver 兼容、落位即生效——来源可接受性由守门人 gate 裁定。
2. 真实试验夏普分布尚无登记（σ=1.0 仅诊断）；ICIR→夏普为量纲近似，正式显著判定前以策略级真实夏普复核——属遗留建议，非本单缺陷。
3. #409 OOS 一次性行使权（12-11~12-18）属守门人，本复核不触碰、不预判；QA 不判 gate/admission。

---

## 一、判据逐条（6 项重点核）

| 重点核 | 结论 | 关键独立实证 |
|---|---|---|
| ① DSCR 量纲 + 论文对拍 + E[max]/T=2 | PASS | 4 组论文参考实现逐项一致；E[max]=2.634443719668993；T=2 行 psr=0.002551/significant=false 未夸大 |
| ② admission opt-in | PASS | 顶层零 import、惰性导入、run_admission 签名无 dscr、validation 零引用、入参不变、is_admission_basis=False |
| ③ N=135 台账来源 | PASS | resolve_n_trials=135；缺台账/无 N/CLI 全拒（exit 3 + 「试验次数未登记」+ 不落盘）；单点台账缺失如实登记 |
| ④ σ=1.0 缺省 + ICIR 代理 | PASS（含登记） | 顶层 sr_std=1.0 / sharpe_source=icir / note 明示；CLI help + 交付遗留标注；建议策略级真实夏普复核保留 |
| ⑤ 指纹 + 复现 + 零写库 | PASS | 指纹四重一致；两份 JSON 除 generated_at 外逐字复现；新算子 AST 零写违规；PROD md5 未变 |
| ⑥ 反例 R1~R3 | PASS | QA 自构三类反例全拒（详见事实 8） |

**功能缺陷**：无阻断级缺陷。

---

## 二、红线与约束（独立复核）

**红线逐条（R1–R12 + R11.1）**：R1 通过（无造数；N 不自造、σ 缺省仅诊断）/ R2 通过（N 台账来源、缺 N 显式拒绝，未触 OOS）/ R3 通过（N/A，未消耗 OOS 与迭代轮次）/ R4 通过（仅诊断，不替代六门槛/IC-ICIR 主路径）/ R5 通过（口径指纹四重一致、偏离即 raise）/ R6 通过（N 机械读台账，R6 格数零消耗）/ R7 通过（取证齐全、可复跑）/ R8 通过（N/A）/ R9 通过（N/A，无成交/信号）/ R10 通过（N/A）/ R11 通过（本报告独立产出，mtime 18:43 > 复核单 18:30:52）/ R11.1 通过（首屏三要素齐 + 时序成立）/ R12 通过（策略线 SL 前缀正确）。**红线触碰：0 条。**
**约束逐条 C1–C8**：全部符合（未改指标/因子既有逻辑、未引入规范外依赖、零写库）。**约束违反：0 条。**

**数据抽查**：QA 独立对拍 4 组 DSCR 公式 + N=135 台账 + 指纹四重 + 两份 JSON 逐字复现 + AST 扫描（6+ 项），未发现造数/口径漂移/主路径替代。
**指标抽查**：DSCR 为既有夏普/ICIR 的呈现层校正，未改 `src/indicators/`、`src/factors/` 既有计算（admission 仅 opt-in 增量）。
**口径校验抽查**：论文参考实现逐项吻合；E[max]=2.634 与 N=135/σ=1.0 自洽；T=2 短样本 PSR 未夸大。

**产品视角评审**：是否符合产品定义：是（DSCR 多试验校正按派单实现、仅诊断不替代准入）；业界最佳实现对照：【照搬】Bailey & López de Prado (2014) 原公式 + opt-in 惰性接入 + 台账机械读取；易用性/可用性：达标（量纲分离、短样本如实、代理口径标注、缺 N 显式报错）。

---

## 结论

**PASS（放行，供守门人 gate 复裁）** —— 6 项重点核全过；DSCR 公式与论文参考实现 4 组逐项一致，admission opt-in 零替代主路径，N=135 机械读台账且缺 N 全拒，指纹四重一致、两份 JSON 逐字复现，R1~R3 自构全拒，红线 0 触碰、约束 0 违反。

**登记项 / 观察（不阻断，供 gate 复裁）**
1. 规范单点台账 `data/trials_ledger.json` 未固化；现行 N=135 取自 sl-dev025 机械读取，来源可接受性归 gate 裁定。
2. σ=1.0 缺省的「无真实试验夏普分布、仅诊断」标注位于 CLI help / 配置注释 / 交付遗留；`per_factor_dscr.json` 以 `sharpe_source='icir'` + note 表代理口径，`sharpe_proxy='icir'` 显式字段在 `admission_dscr_annotation.json`；逐行 notes 未重复 σ 提示（可强化，不影响正确性）。
3. 交付首屏「非编排子代理」表述偏宽；QA 不凭声明采信，全部结论已独立重跑（R11 必派成立）。
4. `admission.py` 既有 `archive_all_latest` 写路径（L28-29）属本单前既有代码，本单 diff 仅 97 行 opt-in 增量；零写库断言针对新增代码成立。

本复核**不判 gate/admission**、**不触 #409 OOS 一次性判定权**、不改索引/台账/复核单/粗评；仅出本报告与 QA DONE 回执。

---

## 附录：命令与输出（独立实测原文摘录）

```
$ .venv/bin/python -m pytest tests/test_sldev054_deflated_sharpe.py -q → 40 passed in 3.70s
$ .venv/bin/python -m pytest tests/test_b4_cross_section.py tests/test_factors_testing.py tests/test_s2_gates.py -q → 36 passed, 14 warnings in 6.45s

$ .venv/bin/python data/dsqa122/qa_probe.py   # QA 自写探针
paper_all_match [True, True, True, True]   emax_135 module=ref=2.634443719668993
fingerprint all_match true  sha256:c5c494d1843161fd9…c5c494d1…2bc5（四重一致）
ledger n_from_ledger=135  canonical_single_ledger_absent=true
       missing_raises=true  msg_has_required_phrase=true  no_n_raises=true
       cli_exit=3  cli_no_output=true  cli_stderr_has_phrase=true
optin top_level_dscr_import=[]  lazy_import_in_optin=true
      run_admission_params=['codes','db_path','csv_path','cross_section','cs_max_codes','cs_reb_dates']
      run_admission_has_dscr_param=false  validation_zero_reference=true
      input_unchanged=true  original_fields_unchanged=true  dscr_added=true
      is_admission_basis_false=true  no_sharpe_honest=true
own_ast_scan MODULE_VIOLATIONS=[]（新增算子模块；admission.py L28-29 为既有写路径）
R2 threshold_drift/unknown_key/operator_drift raises 全 true
R3 no_decision_func_defined=true  main_path_zero_reference=true

$ .venv/bin/python scripts/sldev054/run_dscr.py … --output data/dsqa122/per_factor_dscr_qa.json → EXIT=0 26 因子 N=135
$ .venv/bin/python scripts/sldev054/run_dscr.py … --output data/dsqa122/backtest_sharpe_dscr_qa.json --sharpe-source sharpe → EXIT=0 9 因子
$ per_factor_dscr.json EQUAL_EXCEPT_GENERATED_AT True / backtest_sharpe_dscr.json EQUAL_EXCEPT_GENERATED_AT True
$ backtest T=2 行：e_max=2.634444 psr=0.002551 significant=false；T=0 行 notes「PSR 退化为阶跃判定」
$ md5sum data/fusiontrader.db → 2bfe5705c132037b8e90a7044e86991a（复核前后未变）
```

**QA 改动文件清单**：新增本报告；`orchestrator/v1/sessions/qa/DONE_SL-DEV-054.md`；台账 SL-QA-122 回合；`data/dsqa122/`（独立取证 + qa_probe.py）。未改代码/交付件/复核单/粗评/索引/流水；未判 gate；未 commit/push。
