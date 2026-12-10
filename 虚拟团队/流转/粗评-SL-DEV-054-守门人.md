# 粗评 · SL-DEV-054 · Deflated Sharpe Ratio（DSCR）多试验过拟合校正 · 守门人

【粗评】
产出会话：策略线守门人 · 2026-12-10
粗评对象：SL-DEV-054（索引 #5019）交付件 + 取证 `data/sldev054/` + 代码 + 库内只读实测
交付件：虚拟团队/流转/交付-SL-DEV-054-Deflated-Sharpe-多试验过拟合校正-开发.md
对应派单：派单-SL-DEV-054-Deflated-Sharpe-多试验过拟合校正-开发.md

> **独立性声明**：本粗评不采信开发自述与自检结论。下列数字均为守门人本轮在共享工作区独立实跑/独立重算得到；自报 JSON 仅作对照。

## 一、受理检查（交付件齐全 + 三必答）

- 交付件首行 `# 交付：SL-DEV-054 · …` ✅；**数据口径 / 指标来源 / 未成交未执行** 三必答齐 ✅。
- data/sldev054/ 顶层 12 项、递归 **16 文件、112464 B、零空文件** ✅（含 per_factor_dscr.json+csv、backtest_sharpe_dscr.json+csv、admission_dscr_annotation.json、dscr_config_locked.json、no_auto_write_scan.json、counterexample_checks.json、run_log.txt、error_no_ledger.exit(=3)+.stderr、source_snapshot/×4、file_size_check.json）。
- 卡片 stage_done[dev] 已落、hold 已解、DONE 回执已归档、无 await_done、rejected 无本单 ✅。

## 二、独立核验（不采信自述）

| 项 | 独立实证 | 结论 |
|---|---|---|
| 单测 | `.venv/bin/python -m pytest tests/test_sldev054_deflated_sharpe.py -q` → **40 passed in 3.72s** | ✅ |
| 回归 | `pytest test_b4_cross_section + test_factors_testing + test_s2_gates -q` → **36 passed**（14 warnings 为精度 loss，非失败） | ✅ 主路径零回归 |
| 论文对拍 | `-k paper/reference/expected_max/dscr_known` → **5 passed**；公式 `E[max SR]=σ[(1−γ)Φ⁻¹(1−1/N)+γΦ⁻¹(1−1/(Ne))]`、`PSR=Φ((SR−E[max])√(T−1)/√(1−γ₃SR+(γ₄−1)/4·SR²))` 与 Bailey & López de Prado (2014) 独立参考实现一致 | ✅ |
| 口径指纹 | 由 LOCKED_DSCR_CONFIG（psr_threshold=0.95/skew=0/kurt=3/min_n=1/sr_std_fallback=1.0）按默认 json.dumps(sort_keys) 独立重算 → `sha256:c5c494d1…2bc5`，与 dscr_config_locked.json / 产物 config_fingerprint / 复核单期望三者逐字一致 | ✅ |
| N 来源（R6） | `resolve_n_trials('data/sl-dev025/trials_ledger.json')` → **135**（SL-253 实定口径）；缺台账实体命令实测 **exit=3** + 「试验次数未登记」+ 不落盘 | ✅ 不默认/不自造/不反推 |
| 反例 R1~R3 | counterexample_checks.json：R1 缺台账 raise TrialCountNotRegistered / R2 口径漂移 raise DscrConfigDriftError（0.95→0.5 被拒）/ R3 annotate 入参不改+主路径零引用+is_admission_basis=False，**PASS** | ✅ |
| 无写扫描 | no_auto_write_scan.json：db_write_paths=[]、admission_judgement_funcs=[]、has_auto_write_path=false、readonly=true；源码写路径 regex（UPDATE/INSERT/DELETE/to_sql…）仅用于**扫描**，非调用 | ✅ |
| 只读连接 | `run_dscr.py:42` `sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)` | ✅ |
| opt-in 默认关 | `inspect.signature(run_admission)` 无 dscr 参数；admission.py 顶层零 dscr import（导入仅在 opt-in 函数体内）；六门槛/IC/ICIR 零改动 | ✅ |
| admission 增量 | `git diff --stat HEAD -- src/factors/admission.py` = **97 +/0 −**；其余 src/factors/ 全零改动；新增 3 件（deflated_sharpe.py、scripts/sldev054/、test_sldev054）未跟踪 | ✅ 纯增量 |
| 产物可复现 | 带正确 ledger 重跑 per_factor（26 因子）与 backtest_sharpe（9 因子）→ 两份 JSON **逐字复现（除 generated_at）** | ✅ |
| 库未被写 | data/fusiontrader.db 现 md5 `2bfe5705c132037b8e90a7044e86991a`（只读连接 + 零写路径 + 重跑前后 mtime 未变，全程未写库） | ✅ |

## 三、粗评结论：PASS 档①（E1~E4 全过 / 反例 R1~R3 全拒 / 红线0 约束0）

判定：交付齐全、独立实证与自报一致、口径锁定、N 台账来源合规、opt-in 不替代主路径、零写库零触 OOS 零判 gate/admission。**放行，派 R11 独立复核**（复核单 SL-QA-122，测试/质量），gate 复裁待报告到账后由守门人做。

## 四、登记项（不阻断粗评，转 R11 重点核 / 后续）

1. **DSCR 量纲表述**：`dscr=SR−E[max SR]`（量纲=夏普点）与 `psr`（0~1 概率）两个字段口径须在报告明确区分；E[max SR]=2.634、n_periods=2 的样本期偏短须如实呈现（R11 重点核①）。
2. **admission opt-in 合规**：默认关、`--dscr*` 旗标、六门槛与 IC/ICIR 未被替代、入参不改——已初核通过，R11 再独立确认（重点核②）。
3. **N=135 台账来源认可**：R6 台账机械读取已核；规范单点台账 `data/trials_ledger.json` 尚未固化（遗留①），R11 确认来源口径（重点核③）。
4. **σ=1.0 缺省 + ICIR→夏普代理量纲近似**：σ 无真实试验夏普分布（锁定缺省 1.0，仅诊断）；逐因子 sharpe_source=icir 为量纲近似，正式显著判定前建议策略级真实夏普复核（重点核④ + 遗留②③）。
5. **交付件首屏「产出会话」口径（开发会话 msg_139b24ed81bf 补充登记）**：交付件首屏写「非 PM/守门人/架构/数据工程/测试自兼、非编排子代理」；开发会话如实说明——实现与取证由开发 worker 在共享工作区完成、交付件/DONE 由 worker 落盘，内容经开发会话本人独立复核后采信（40/36/对拍/重跑/md5 均其自跑，未采信 worker 自述）。故「非 PM/守门人/QA 自兼」成立，「非编排子代理」表述偏宽。守门人粗评已全程独立实跑、不采信任何自述；R11 复核单 SL-QA-122 已要求 QA 独立重跑核一遍、不凭首屏声明采信。本条为口径如实登记，不改变粗评 PASS 档①结论。

## 五、边界

- 本粗评未执行写库、未改码、未判 gate/admission、未触 OOS、未消耗 R3/R6；#409 OOS 一次性行使权完整保留 12-18 窗口，本单未触碰。
- 四步签字 accept→review→r11 均 who=gk（`SIGN_ROLE SL→gk`）；卡片 test，QA PENDING + R11 todo 已投。

*策略线守门人 · 2026-12-10 · SL-DEV-054 粗评 PASS 档① · 派 R11 SL-QA-122*
