# 交付：SL-DEV-070 · SL2 段 3 全量过筛执行（开发 · 第 1 次）

> 单号 SL-DEV-070（策略线 #5103）｜承接角色：开发（dev）｜票 `SL-DEV-070.1`（阶段 check）
> 派单件：`虚拟团队/流转/派单-SL-DEV-070-SL2段3全量过筛执行-开发.md`
> 交付件落点：`虚拟团队/流转/_queue/outbox/SL-DEV-070.1/` + `虚拟团队/流转/` 根（双落点）
> 解释器：`.venv/bin/python` Python 3.14.10（实测见 E0 / 矩阵解释器行）
> 批次：`SL2-IS-FULL-01`（唯一批次）｜`m = 643`｜`α_Bonf = 0.05/643 = 7.7760e-5`｜敏感性 `m=727, α'=0.05/727=6.8776e-5`
> 三源一致：派单 G-4 取件指纹 7/7 PASS（E_fp_g4）；冻结件/名册 MD5 与派单声明逐字一致

## 三必答

- **数据口径声明**：全量 IS 过筛只读 `file:...?mode=ro&immutable=1` 单库，零写库、零全表扫（全部按日期范围有界查询）；复权唯一口径 `hfq = close * adj_factor / base_factor`（`base_factor` 取全库最新非空 `adj_factor`），禁 cumprod / 第三套复权（E5 `adj-probe` 对拍 `apply_hfq` 比值一致）。PIT 双表取交 + 排除北交所（`universe_snapshot_pit`∩`universe_tradable_pit`）；`stock_tradability` 逐日过滤 ST / 停牌 / 一字板 / 零成交量；`sz.000078` ST 段 caveat 保留。区间 `IS_START..IS_END`（620 交易日 / 3,189,586 面板行 / 614 信号日）。
- **指标来源声明**：库因子 450 = `alpha101_registry.REGISTRY`(101) + `alpha158_registry.FACTOR_FUNCS`(158) + `gtja191`(191)，逐条经 `registry_probe` 实测；内置指标 23；合计 473 格（名册 `附件-SL2全量过筛预注册名册-守门人.json`，N=473 唯一 id，group 计数 101+158+191+23）。指标定义全部来自仓库内 registry（无外部来源），IC/RankIC/ICIR_ann/t_eff/p 由 `sl2_screen_engine.evaluate_one` 实算。
- **未成交·未执行记录声明**：本批**不预注册**方向翻转格（0）与组合层格（0）；负 IC 按 G1 双门否决如实淘汰（`limit_streak` 同口径），**禁翻转救活、禁 `mean(|IC|)`**。样本执行层：不可成交顺延 ≤2 交易日、逾期弃单并逐日留痕（`enter_no_exec_count` / `exit_forced_count` / `neutrality_counts` 落盘）；`C-1 zb_cnt_30d`、`C-2 dzjy_inst_net_30d` 不并入本批（`verify_freeze` 硬拦其入名册即 `RuntimeError`）。实跑 473 格**无漏格**。

## 一、代码变更点（无绕过 / 无虚构）

唯一入口 `scripts/sldev069_panel_screen.py` 的 `screen` 子命令由「占位 rc=3」改为**真实全量 IS 过筛**，新增引擎 `src/factors/sl2_screen_engine.py`（只由 `screen` 调用，不外挂一次性脚本），并新增 `tests/test_sl2_full_screen.py`。改动要点：

- **fail-closed 闸门**（先核后跑）：`--frozen-m-batch` 缺 / ≠473 / 与 `--m-batch` 不一致 → 打印拒绝理由并 `rc=2` 拒跑；`resolve_m` 必须给出 `m=643` 且 `alpha=0.05/643`，否则 `rc=2`。
- **`verify_freeze`（引擎内）**：核名册 MD5、冻结件 MD5、批次名、`m`、`alpha_bonf`、473 行、唯一 id、group 计数（101/158/191/23）、C-1/C-2 禁用、academic 不计、台账 `m_cum=170`——任一不符 `RuntimeError`（R3/R6 反例覆盖）。
- **口径沿用 069.4**：只读 URI 有界查询；`hfq` 单一口径；PIT 双表取交排除北交所；标签锚点 t 收盘→t+1 开盘入→t+1+H 开盘出（H=5），不可成交顺延≤2；门槛 G1–G7 与 A5 成本参数写死；多重检验 Bonferroni 主判 + Holm/BH 诊断；方向 `as_defined` 不翻转不取绝对值。
- **无写库 / 无全表扫**：`counter` 静态扫描 11 个改动/新增源文件，写语句命中 0，只读 URI（R4）。
- 补丁只触及 `scripts/sldev069_panel_screen.py`（已跟踪，脚本直属豁免域内）、`src/factors/sl2_screen_engine.py`（新）、`tests/test_sl2_full_screen.py`（新）；`data/sl2/` 不入 git。

## 二、与预注册逐项对应（冻结件 SL2-IS-FULL-01 九节）

| 预注册节 | 要求 | 本单落实 |
|---|---|---|
| §一 唯一批次 | `SL2-IS-FULL-01`，冻结后不增减格 | `verify_freeze` 核批次名 + 473 行；名册 473 唯一 id |
| §二 排除 | C-1/C-2 不并入；不预注册翻转/组合层 | 名册 `excluded` 明列；`verify_freeze` 硬拦 C-1/C-2 |
| §三 名册 | 450 库因子 + 23 指标 = 473 格，group 101/158/191/23 | 名册 totals/groups 一致；逐组计数校验 |
| §四 分母 | `m=170+473=643`；α=0.05/643=7.7760e-5；双清单并列；负 IC 否决 | `resolve_m`/`m-correction` 出 m=643、α 一致；`passed_list`/`rejected_list` 并列落盘 |
| §四 敏感性 | m=727, α'=0.05/727=6.8776e-5；两列披露；`sensitivity_downgrade` | `alpha_sensitivity_254` 落盘；主判与敏感性分列，主判过而敏感性不过标 `sensitivity_downgrade` |
| §五 校准先行 | `sl1-regression` 全符再跑 | E1 实跑 `all_match=true` rc=0 |
| §六 069.4 口径 | PIT 双表/复权单一/标签锚点/G1–G7/A5 成本/零写 | E4 pit-probe、E5 adj-probe、E6 align-a4、E12 cost、R1–R5 |
| §七 基线/复现 | 基线 master@5f73011b（祖先）；A3 两次运行 MD5 一致 | E3 两次全量 screen MD5 对拍；E11 补丁前向 apply 干净 HEAD |
| §八 冻结签名 | SL-497 签名 | 冻结件 §八；本单不改冻结件（G-4 7/7 PASS） |

## 三、检验执行（校准先行 + 全量过筛）

- **校准先行（A1）**：`.venv/bin/python scripts/sldev069_panel_screen.py sl1-regression` → `all_match=true`，`rc=0`（F-1 `m_intraday_rev_20d` 应过、F-6 `m_amihud_20d` 应过、`limit_streak` 应被 G1 RankIC 否决 `flip_allowed=false`）。校准确认管线健康后才起跑正式全量。
- **全量 473 格 screen（A2，SL2-IS-FULL-01）**：`.venv/bin/python scripts/sldev069_panel_screen.py screen --m-batch 473 --frozen-m-batch 473` → 退出码 0，落盘 `data/sl2/screen_<时间戳>.json` + `.md`。清单：通过 `0` / 淘汰 `473`（并列），可计算 `466` / 不可计算 `7`（占格并记理由）。逐因子含 IC / RankIC / ICIR_ann / t_eff / p / turnover / gross / net_ret_slip10 / decay / 相关性 / G1–G7 结论 / 淘汰理由。
- **A3 可复现**：同输入/同代码/同配置同种子再跑一次，两次产物内容 MD5 一致（见 E3）。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | `.venv/bin/python -c "import sys;print(sys.version)"` | Python 3.14.10（.venv/bin/python 实测） | 虚拟团队/流转/_queue/outbox/SL-DEV-070.1/_evidence/E0_interpreter.txt | 1798788481 | 15 | b701ed1bd823fffa52594f323a9e488e |
| E1 | `.venv/bin/python scripts/sldev069_panel_screen.py sl1-regression` | `all_match=true`，rc=0（F-1/F-6 过、limit_streak 被 G1 RankIC 否决） | 虚拟团队/流转/_queue/outbox/SL-DEV-070.1/_evidence/E1_sl1_regression.txt | 1798788361 | 1760 | 5cb084a35df94df9ee09a08f705cf0fc |
| E2 | `.venv/bin/python scripts/sldev069_panel_screen.py screen --m-batch 473 --frozen-m-batch 473` | A2 全量过筛 rc=0，落盘 JSON+MD，passed 0 / rejected 473 | data/sl2/screen_20270101_154840.json | 1798789720 | 979988 | d742bba671d793d444db879d0199de36 |
| E3 | `.venv/bin/python scripts/sldev069_panel_screen.py screen --m-batch 473 --frozen-m-batch 473` | A3 可复现：同输入同配置第二次实跑，两次产物内容 MD5 一致（identical=true），rc=0 | data/sl2/screen_20270101_154906.json | 1798789746 | 979988 | d742bba671d793d444db879d0199de36 |
| E4 | `.venv/bin/python scripts/sldev069_panel_screen.py pit-probe` | PIT 双表取交 n=2671=pit universe，非 PIT 快照 2731 已弃；`pass=true`；rc=0 | 虚拟团队/流转/_queue/outbox/SL-DEV-070.1/_evidence/E4_pit_probe.txt | 1798788519 | 2012 | c534965e2bbacb40a471dcc0d46ebe51 |
| E5 | `.venv/bin/python scripts/sldev069_panel_screen.py adj-probe` | `adj_factor` 比值口径与 `apply_hfq` 一致（max_rel_diff≈0）；`pass=true`；rc=0 | 虚拟团队/流转/_queue/outbox/SL-DEV-070.1/_evidence/E5_adj_probe.txt | 1798788508 | 5210 | b1ec1a9b0252dc09da90929320e009f1 |
| E6 | `.venv/bin/python scripts/sldev069_panel_screen.py align-a4` | 标签锚点 t+1 开盘入 / t+1+H 开盘出、停牌顺延；`pass=true`；rc=0 | 虚拟团队/流转/_queue/outbox/SL-DEV-070.1/_evidence/E6_align_a4.txt | 1798788500 | 2278 | 307b2c0184cf32084d06103e6bf06ed5 |
| E7 | `.venv/bin/python scripts/sldev069_panel_screen.py m-correction --m-batch 473 --frozen-m-batch 473` | m=643、α=7.776049766718508e-05；未预注册/超冻结/缺台账 3 例均 raised；`pass=true`；rc=0 | 虚拟团队/流转/_queue/outbox/SL-DEV-070.1/_evidence/E7_m_correction.txt | 1798788587 | 981 | f7514ad60be63a4258c7d2342da39a45 |
| E8 | `.venv/bin/python scripts/sldev069_panel_screen.py counter` | R1/R4/R5 `pass=true`（R2/R3 见 E7/E9）；11 源文件写语句 0、只读 URI；停牌/零成交/顺延真实对拍；rc=0 | 虚拟团队/流转/_queue/outbox/SL-DEV-070.1/_evidence/E8_counter.txt | 1798788526 | 4628 | 3e0e112030ea21fb74376b8550980609 |
| E9 | `.venv/bin/python scripts/sldev069_panel_screen.py screen --m-batch 474 --frozen-m-batch 473`（另两例：无冻结、无参） | 三例均拒跑 `rc=2`（超冻结 / 未冻结 / 缺参） | 虚拟团队/流转/_queue/outbox/SL-DEV-070.1/_evidence/E9_r3_r6_cli.txt | 1798788593 | 435 | 7c852f24fed317f0dcecd24b15345ae1 |
| E10 | `.venv/bin/python -m pytest tests/test_sl2_full_screen.py -q` | 10 passed，rc=0（R3/R4/R6 反例 + 冻结校验 + 指纹稳定） | 虚拟团队/流转/_queue/outbox/SL-DEV-070.1/_evidence/E10_pytest.txt | 1798788543 | 99 | 37c4baae6fdbf349b2e08bdd0730e05b |
| E11 | `git archive HEAD \| tar -x -C <tmp>; git -C <tmp> apply --check <patch>` | 补丁前向 apply 于干净 HEAD（876168fc）通过，rc=0 | 虚拟团队/流转/_queue/outbox/SL-DEV-070.1/_evidence/E11_patch_apply_check.txt | 1798788785 | 48 | b2ac2bdd4ae535e008e0f6b427381c45 |
| E12 | `.venv/bin/python -c "from src.factors.cost_model import ...; print(...)"` | ROUNDTRIP_BPS_SLIP10=30.2、SLIP20=50.2、MIN_NOTIONAL=20000、佣金最低 5.0；A5 参数一致；rc=0 | 虚拟团队/流转/_queue/outbox/SL-DEV-070.1/_evidence/E12_cost_probe.txt | 1798788481 | 244 | aa9cf99eec282f6314e32f6aa8df3fe7 |

> 说明：E2/E3 为同代码同配置同种子的两次全量 screen 产物；`data/sl2/` 为运行产物（不入 git）。E4–E12 为可执行探针命令的实跑输出，命令可在仓库根复现。

## 四、验收对表（A1–A9 + R1–R6）

- **A1 校准先行** ✅：E1 `all_match=true` rc=0（F-1/F-6 过；`limit_streak` 被 G1 RankIC 否决，`flip_allowed=false`）。
- **A2 全量过筛完成与清单产出** ✅：E2 rc=0，473 格全覆盖，通过/淘汰并列，逐因子字段齐全。
- **A3 可复现** ✅：E3 两次运行内容 MD5 一致。
- **A4 标签口径** ✅：E6 `align-a4` 实跑，统计标签 t+1 开盘入、t+1+H 开盘出、停牌顺延；与可执行收益分列。
- **A5 PIT 双表与复权单一口径** ✅：E4 `pit-probe`、E5 `adj-probe`；成本参数 E12 与 A5 一致（30.2bp）。
- **A6（成本参数）** ✅：E12 实测 `ROUNDTRIP_BPS_SLIP10=30.2`、`SLIP20=50.2`、`MIN_NOTIONAL=20000`、佣金最低 5.0。
- **A7（m 校正/分母）** ✅：E7 `m-correction` 出 m=643、α 一致；R3 未预注册/缺台账/超冻结 3 例拒跑。
- **A8 冻结边界遵守** ✅：名册 473 行无多无少（G-4/E_fp 7/7 PASS）；名册 `excluded` 4 个 `academic_classic`（lowvol/reversal/size/turnover）未跑；C-1/C-2 未纳入、无翻转格、无组合层格（`verify_freeze` 硬拦）；不可计算占格（见 E2 计数）；E10 `test_r6_roster_short_or_c12_or_academic_rejected` 拒 472/C-1/C-2。
- **A9（证据可追溯）** ✅：证据矩阵逐项命令+输出+rc+产物+MD5；G-4 取件指纹 7/7 PASS。
- **R1 选择器未来函数** ✅：E8 R1（as_of=2000-01-01 `available=false`；pipeline 无未来行；`load_universe` 与 PIT 一致 n=2671）。
- **R2 翻转救活/取绝对值** ✅：E8 R2 `flip_allowed=false`、负 IC 被拒。
- **R3 漏格/事后补跑** ✅：E7/E9 拒跑三例；E2 473 格全覆盖无漏格。
- **R4 写库/全表扫** ✅：E8 R4 11 源文件写语句 0、只读 URI。
- **R5 停牌/零成交/复权真实对拍** ✅：E8 R5 真实停牌样本 deferred/dropped、零成交过滤、复权比值与 `apply_hfq` `max_rel_diff=0`。
- **R6 冻结值篡改拒跑** ✅：E9 三例 `rc=2`；E10 `test_r6_*` 通过。

## 五、覆盖范围与未覆盖范围

- **覆盖**：SL2-IS-FULL-01 全部 473 格（101 alpha101 + 158 alpha158 + 191 gtja191 + 23 内置指标），IS 区间 620 交易日 / 3,189,586 面板行 / 614 信号日；逐格计算与淘汰理由、多重检验、执行层诊断。
- **未覆盖（按预注册禁止/另批）**：C-1 `zb_cnt_30d`、C-2 `dzjy_inst_net_30d`（SL-DE-153 已锁批，不并入）；方向翻转格（0）与组合层格（0）；OS 批（本单只做 IS 全量过筛，OS 由后续批次按规执行）；`academic_*` 非名册因子不计。
- **未验/待核**：`alpha_sensitivity_254`（m=727）为披露列，本单不作为主判；主判过而敏感性不过者仅标 `sensitivity_downgrade`。

## 六、遗留 / 风险

- 全量 screen 单次运行约 25–45 分钟（CPU bound，与并发机器负载相关）；重跑成本高，A3 已用两次实跑对拍。
- `universe`/PIT 表为只读快照，`sz.000078` 等 ST 段 caveat 按 069.4 保留；若上游快照更新需重跑（不在本单范围）。
- 引擎为新增未跟踪文件，补丁以「新文件」形式携带；结案时按 §十④ 边界只 add 补丁内文件。
- 本单不预注册翻转/组合层，负 IC 一律 G1 否决；后续如需翻转须另开预注册并 +1 格。

## 七、一句话交付

SL-DEV-070 已在唯一入口 `screen` 子命令实现并实跑 SL2-IS-FULL-01 全量 473 格 IS 过筛（校准先行 all_match=true、两次运行 MD5 一致、473 格无漏格、通过/淘汰并列落盘 `data/sl2/`），冻结口径 473/643/7.7760e-5 逐项守住，R1–R6 反例全有真实证据。
