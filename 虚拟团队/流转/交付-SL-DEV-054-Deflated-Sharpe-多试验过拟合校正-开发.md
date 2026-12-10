# 交付：SL-DEV-054 · Deflated Sharpe 多试验过拟合校正（DSCR）· 开发

> **产出会话**：开发（真独立执行会话，非 PM/守门人/架构/数据工程/测试自兼、非编排子代理）
> **派单**：`虚拟团队/流转/派单-SL-DEV-054-Deflated-Sharpe-多试验过拟合校正-开发.md`（守门人派发，索引 #5019，台账 SL-305）
> **执行**：2026-12-10 · 开发会话
> **状态**：**E-1~E-4 全过、反例 R1~R3 全过、取证齐全、零越权**（自检；gate/admission/R11 归守门人，本单不判）
> **首屏结论**：新增独立算子 `src/factors/deflated_sharpe.py`（Bailey & López de Prado 2014 DSCR，口径锁定 + sha256 指纹）+ `admission.py` **opt-in 最小接入点**（不改 `run_admission` 主路径、六门槛 IC/ICIR 结论零改动）+ 只读取证脚本 `scripts/sldev054/run_dscr.py`。N **只从 R6 试验次数台账机械读取**（现行 135 格，SL-253 实定口径），缺 N 显式报错「试验次数未登记」、绝不默认/自造/反推。真实库实测：26 个截面因子 + 9 条策略回测夏普经 N=135、σ=1.0 校正后 **E[max SR]=2.634，全部不显著**——如实证明当前回测夏普确属「注水」；40 项单测全过，反例 R1~R3 程序化核验 PASS。

---

## 一、交付对照（派单 §三-A / §三-B）

| 门槛 | 结论 | 实现 / 证据 |
|---|---|---|
| **E-1 DSCR 算子** | ✅ | `src/factors/deflated_sharpe.py::deflated_sharpe_ratio`：输入回测夏普 SR + 试验次数 N + 试验分布参数（σ 试验夏普标准差、T 期数、偏度/峰度），输出 `dscr = SR − E[max SR]`、`psr`、`significant`（PSR≥0.95）。公式锁定：`E[max SR] = σ·[(1−γ)Φ⁻¹(1−1/N) + γΦ⁻¹(1−1/(N·e))]`，`PSR = Φ((SR−E[max])·√(T−1)/√(1−γ₃SR+(γ₄−1)/4·SR²))`；与论文公式独立对拍单测通过（`test_expected_max_sharpe_known_value`）。口径全部锁定在 `LOCKED_DSCR_CONFIG` + sha256 指纹 `sha256:c5c494d1…2bc5`。 |
| **E-2 接入验证引擎** | ✅ | 双通道接入，均**并存不替代**：① `admission.py::annotate_admission_dscr`（**opt-in**，CLI `--dscr` 旗标，默认关）——准入后对最新截面结果附加 DSCR 诊断，`run_admission` 签名/行为/六门槛 `passed` 字段**零改动**（AST 单测锁死：顶层不导入、导入只在 opt-in 函数体内、签名无 dscr 参数）；② `annotate_admission_with_dscr` 原语——把 DSCR 作为附加子 dict 挂到任意验证结果上，入参对象不被改动、无夏普时记 `no_sharpe` 不造数。显著判定恒 `is_admission_basis=False`，仅诊断，放行权在守门人。 |
| **E-3 试验次数来源** | ✅ | `resolve_n_trials(ledger_path)` **只读台账**（R6 死线）：按 `r6_ledger.trial_cells*` → `experiments*` → 顶层兜底顺序机械抽取；台账缺失/不可解析/无 N 字段/N<1 一律 raise `TrialCountNotRegistered`，错误消息含「**试验次数未登记**」；**不默认 N=1、不在代码写死 N、不从回测结果反推**。取证脚本缺台账时退出码 3、不落盘（`error_no_ledger.exit`/`.stderr` 实证）。 |
| **E-4 取证齐全** | ✅ | `data/sldev054/` **16 文件全部非零（112,464 B）**：逐因子 DSCR（JSON+CSV，26 因子，ICIR 代理口径显式标注）、策略级回测夏普 DSCR（JSON+CSV，9 行）、接入点诊断 `admission_dscr_annotation.json`（26 因子）、锁定口径快照、只读自证扫描（PASS）、反例程序化核验（R1~R3 PASS）、运行日志、源码快照 4 份、文件大小自检（PASS）、缺台账报错实证 2 件。`file_size_check.json` verdict=PASS。 |
| **R1 N 自造/非台账 → 拒绝** | ✅ | 缺台账 → `TrialCountNotRegistered`（含「试验次数未登记」）；台账无 N 字段 → 同报错；N<1/非整数 → 拒绝；CLI/取证脚本级退出码 3 不落盘；**仓库规范单点台账 `data/trials_ledger.json` 尚不存在时默认路径同样报错**（绝不回退伪造值）——单测 7 项 + `counterexample_checks.json` R1=PASS。 |
| **R2 公式/参数静默改判 → 拒绝** | ✅ | `ensure_config_locked` 对任何键值偏离/未知键 raise `DscrConfigDriftError`（阈值 0.95、偏度、峰度、σ 缺省、min N 全锁定）；算子入口每次调用先过锁定检查；单测 3 项 + `counterexample_checks.json` R2=PASS。 |
| **R3 DSCR 替代六门槛 → 拒绝** | ✅ | `validation.py`（六门槛主路径）对 deflated_sharpe **零引用**；`admission.py` 仅 opt-in 惰性接入、`run_admission` 签名/行为零改动；接入为**附加**（原字段逐一不变、入参不被改动、`is_admission_basis=False`）；单测 AST 锁 + `counterexample_checks.json` R3=PASS。 |

**判定（派单 §三-B）**：三条反例全过。

---

## 二、实现要点

1. **算子本体（纯函数，无 I/O）**：`src/factors/deflated_sharpe.py` 只做数学与台账解析，**不建库连接、不写文件、无 SQL**——AST+SQL 字面量扫描自证（`no_auto_write_scan.json` verdict=PASS），对齐 SL-DEV-053 的锁定模式。
2. **N 的台账解析**：`resolve_n_trials` 兼容 `trial_cells`/`trial_cells_after`（含 `{before,after}` 字典写法）、`experiments*`、顶层 `trial_count`/`n_trials` 多种登记形态；真实台账 `data/sl-dev025/trials_ledger.json` 机械读出 **N=135**（R6 检验格数，SL-253 实定，sl-dev022→024→025 维持），**非手写、非硬编码**。
3. **口径不漂移（R5）**：`LOCKED_DSCR_CONFIG`（psr_threshold=0.95 / 偏度 0 / 峰度 3 / min N=1 / σ 缺省 1.0）+ sha256 指纹；每次算子输出携带 `config_fingerprint` 留痕；改口径须守门人裁定并更新指纹。
4. **接入边界**：`admission.py` 只加 opt-in 函数 + CLI 旗标（`--dscr/--dscr-ledger/--dscr-sr-std/--dscr-output`），`--dscr` 未开启时主路径与改动前逐字节同行为；缺台账时 opt-in 诊断**显式报错不静默降级**。
5. **代理口径显式标注**：因子级无真实回测夏普，逐因子 DSCR 以截面 ICIR 作夏普代理，输出强制携带 `sharpe_proxy="icir"`；策略级用 `backtest_results.sharpe` 真实夏普。两者分文件落盘、不混算。

---

## 三、真实数据实测结果（可复跑）

只读库 `data/fusiontrader.db`（`file:...?mode=ro` URI），N=135（台账机械读取），σ=1.0（锁定缺省，仅诊断）：

| 源 | 行数 | E[max SR] | 校正后显著数 | 说明 |
|---|---|---|---|---|
| 截面因子 ICIR 代理（26 因子，逐因子去重取最新 window_end） | 26 | 2.634444 | **0** | 最高 abs(ICIR)=0.676（gtja191_171），dscr=−1.99，PSR≈0 |
| 策略级回测夏普（`backtest_results` 全量） | 9 | 2.634444 | **0** | 最高 SR=0.44（ma_cross），dscr=−2.19，PSR≈0 |

**结论（如实）**：在 R6 台账 N=135 次试验口径下，当前**没有任何**因子/策略的夏普能扛住多试验校正——这正是派单 §一「回测夏普是注水的」的量化实证。此结果**不构成准入否决**（显著判定仅诊断，admission 归守门人）；它量化了「若要显著，夏普需要多高」：SR 须 > E[max SR]≈2.63 且 PSR≥0.95。

对照样例（`per_factor_dscr.csv` 摘录，校正前 vs 校正后）：

```
factor,sharpe_before,n_trials,e_max_sharpe,dscr_after,psr,significant
gtja191_171,0.646295,135,2.634444,-1.988149,0.000000,False
alpha101_040,0.528107,135,2.634444,-2.106337,0.000000,False
ma_cross(SR源),0.258728,135,2.634444,-2.375716,0.000000,False
```

---

## 四、反例与闭环夹具（R1~R3）

`data/sldev054/counterexample_checks.json`（程序化核验，verdict=PASS）+ 单测夹具：

- **R1**：`resolve_n_trials("<不存在路径>")` → `TrialCountNotRegistered`，消息含「试验次数未登记」；台账无 N 字段 / N=0 / N="not_a_number" / 缺省路径无规范台账 → 全部拒绝；取证脚本级：退出码 3、输出文件不存在（`error_no_ledger.exit`=3、`error_no_ledger.stderr` 原文留痕）。
- **R2**：`psr_threshold` 0.95→0.5、未知键、`default_skewness`→−99 三种漂移 → `DscrConfigDriftError`；算子入口带漂移 config 调用同样拒绝。
- **R3**：`annotate_admission_with_dscr` 后六门槛字段逐一不变、入参 dict 不被改动、`is_admission_basis=False`；`validation.py` 零引用；`run_admission` 签名无 dscr 参数（AST 检查）。

---

## 五、改动文件清单（未提交，供结案人统一提交）

**新增代码/测试（进 git）**：
- `src/factors/deflated_sharpe.py`（新增独立算子模块；纯函数，无 I/O）
- `scripts/sldev054/run_dscr.py`（只读取证脚本，可复跑）
- `tests/test_sldev054_deflated_sharpe.py`（**40 项单测**，E-1~E-4 + R1~R3）

**修改（进 git，仅增量）**：
- `src/factors/admission.py`（+opt-in：`annotate_admission_dscr` 函数 + `--dscr*` CLI 旗标；`run_admission`/`write_csv`/`archive_all_latest` 零改动）

**新增取证（`data/` 不入 git，`.gitignore:4 /data/` 已验证 `git check-ignore` 命中）**：
- `data/sldev054/`（16 文件、112,464 B、逐文件非零）：`per_factor_dscr.json/.csv`、`backtest_sharpe_dscr.json/.csv`、`admission_dscr_annotation.json`、`dscr_config_locked.json`、`no_auto_write_scan.json`、`counterexample_checks.json`、`run_log.txt`、`file_size_check.json`、`error_no_ledger.exit/.stderr`、`source_snapshot/`（4 份源码快照）

**未改动**：`src/factors/validation.py`、`src/factors/testing.py`、`src/backtest/`、`config/`、PROD 库、台账/索引/角色文件/其他任务单。

---

## 六、怎么验收（可复跑）

1. `git status --short`：期望新增 `src/factors/deflated_sharpe.py`、`scripts/sldev054/`、`tests/test_sldev054_deflated_sharpe.py`，修改 `src/factors/admission.py`；`data/sldev054/` 被忽略。
2. 单测：`.venv/bin/python3 -m pytest tests/test_sldev054_deflated_sharpe.py -q` → 期望 **40 passed**。
3. 回归：`.venv/bin/python3 -m pytest tests/test_b4_cross_section.py tests/test_factors_testing.py tests/test_s2_gates.py -q` → 期望 **36 passed**（主路径零回归）。
4. 复跑取证（N 从真实 R6 台账）：
   ```bash
   .venv/bin/python3 scripts/sldev054/run_dscr.py --db data/fusiontrader.db \
       --ledger data/sl-dev025/trials_ledger.json \
       --output data/sldev054/per_factor_dscr.json            # 期望 26 因子、N=135、退出码 0
   .venv/bin/python3 scripts/sldev054/run_dscr.py --db data/fusiontrader.db \
       --ledger data/sl-dev025/trials_ledger.json \
       --output data/sldev054/backtest_sharpe_dscr.json --sharpe-source sharpe   # 期望 9 行
   .venv/bin/python3 scripts/sldev054/run_dscr.py --ledger /nonexistent.json \
       --output /tmp/x.json                                    # 期望退出码 3 + 「试验次数未登记」
   ```
5. 接入点复跑（**只读**，不走 `run_admission`——其内含归档写库步骤，复核时请勿直接跑 CLI 全路径）：
   ```bash
   .venv/bin/python3 -c "
   from src.factors import admission
   ann = admission.annotate_admission_dscr(
       db_path='data/fusiontrader.db',
       ledger_path='data/sl-dev025/trials_ledger.json',
       output_path='/tmp/sldev054_review_annotation.json')
   print(ann['n_factors'], 'factors, N =', ann['n_trials_from_ledger'])"
   # 期望：26 factors, N = 135；产物仅 /tmp，不落库
   ```
6. `find data/sldev054 -type f -size 0` → 期望无输出。

---

## 七、三必答声明

**数据口径声明**：本轮**未动任何数据清洗/填充逻辑，未写库**。全部数据访问为只读 URI（`sqlite3.connect("file:...?mode=ro", uri=True)`）；仅读 `factor_validation_results`（is_latest=1 且 CALIBRATED_CROSS_SECTIONAL）与 `backtest_results`；不回写任何表、不触 `factor_pool_scale`/`strategy_iteration_count`；未触 OOS 一次性判定权（#409，窗口 12-18 留守门人）；R6 试验格数**零消耗**（本单为算子与诊断，不产生新检验格）。

**指标来源声明**：本轮**未改指标计算，未新增/复制指标口径**。DSCR 公式为 Bailey & López de Prado (2014) 原论文公式（锁定、可复跑、与独立对拍单测吻合）；因子级夏普代理 = 既有 `factor_validation_results.icir`（显式标注 `sharpe_proxy="icir"`，不冒充真实回测夏普）；策略级 = 既有 `backtest_results.sharpe`。**N 的唯一来源 = R6 试验次数台账**（现行 135 格，SL-253 实定口径，经 `resolve_n_trials` 机械读取）；术语表 m=454 是 gate1 Bonferroni 多重检验分母（另一套校正机制），**本单未与之混用**，DSCR 的 N 语义 = 产生该夏普的试验次数（R6 检验格数口径）。

**未成交/未执行记录**：本单**不产生任何交易信号、不执行任何成交、不写任何参数**，因此无「信号触发但未成交」记录。DSCR 显著判定 35 条（26 因子 + 9 策略）全部 `is_admission_basis=False`、**未据此否决或放行任何因子**；`--dscr` 旗标默认关，gate1 主路径行为与改动前一致；取证落盘仅 `data/sldev054/`（不入 git）。

---

## 八、边界、遗留与交接

- **零越权**：未判 gate/admission、未判因子准入、未触 OOS 一次性判定权、未改 `src/factors/` 既有因子逻辑（validation/testing/pipeline 零改动；admission 仅 opt-in 增量）、未碰 PROD 写库、未写 `复核报告-*.md`、未自行 commit/push、未消耗 R6 试验格。
- **遗留（非本单缺陷，需守门人裁定）**：
  1. **规范单点台账 `data/trials_ledger.json` 尚不存在**——现行 N 只能从各任务 `trials_ledger.json` 末值机械读取（sl-dev025=135）。若要 DSCR 常备化，建议守门人立单固化单点台账（本单 resolver 已兼容其格式，落位即生效）。
  2. **σ（试验夏普标准差）暂无真实分布**——仓库无逐试验夏普序列，现用锁定缺省 σ=1.0（仅诊断、显式留痕）；若守门人认定正式口径，需先建立试验夏普序列登记。
  3. 因子级 ICIR→夏普代理为**量纲近似**（截面 IC 的 ICIR ≠ 年化夏普），正式显著判定前建议以策略级真实夏普复核。
- **交接**：请守门人受理 → 粗评 → 派 R11 独立复核（有代码改动，R11 必派）→ gate 复裁「DSCR 算子正确性、接入是否合规（opt-in 不替代主路径）、N 台账来源是否认可」。
- **交付结论（自检，不判 gate）**：档① 条件满足（E-1~E-4 全过 + R1~R3 全过 + 取证齐 + 零越权），**待独立复核与守门人 gate 复裁**。

---

*开发会话交付 · 2026-12-10 · SL-DEV-054 · 索引 #5019 · 台账 SL-305*