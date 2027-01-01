# 复核报告：SL-QA-169 · 独立复核 SL-DEV-070 SL2 段3 全量过筛执行 · 测试质量（R11）

> **单号**：SL-QA-169（策略线 #5104，票 `SL-QA-169.1`，attempt=1）｜**承接角色**：测试/质量（QA）｜**台账回合**：SL-498 派发
> **派单件**：`虚拟团队/流转/派单-SL-QA-169-独立复核-SL-DEV-070-SL2段3全量过筛执行-测试质量.md`（09,878 B / MD5 见 E1 前取件指纹）
> **被复核单**：SL-DEV-070（#5103，交付 `.1`，预注册冻结 SL2-IS-FULL-01）｜**粗评**：PASS
> **复核基线**：clean commit `4290a2a7` + patch `虚拟团队/流转/patch-SL-DEV-070-SL2段3全量过筛执行.patch`（MD5 `703460e2c672e73983a1dafe0716648a`，3 文件）；独立 worktree `.worktrees/SL-QA-169`（HEAD `4290a2a7`，patch 前向 apply rc=0；3 文件 MD5 与主仓 patched 文件一致）
> **解释器**：`.venv/bin/python` Python 3.14.10（全部命令实测）
> **结论**：**PASS_WITH_CAVEAT** —— C1–C12 全 PASS，**0 阻断项**；非阻断观察 4 条见 §五
> **签署**：结案签字等用户/PM（QA 不自行结案签字）

## 一、结论摘要

- **C1 校准先行（独立复跑）**：worktree 内 `.venv/bin/python scripts/sldev069_panel_screen.py sl1-regression` → `rc=0`、`all_match=true`。F-1 `m_intraday_rev_20d` 463 期 IC 0.0357 / RankIC 0.0729 / ICIR_ann 1.7222 / t_eff 2.3437（G1/G2/G3/G6 全过）；F-6 `m_amihud_20d` 463 期 IC 0.0316 / RankIC 0.0527 / ICIR_ann 2.2831 / t_eff 3.107（全过）；`limit_streak` 194 期 / 313,984 样本 IC +0.0361 / RankIC −0.0011 / G1 false / `flip_allowed=false` 被 G1 RankIC 否决。与预注册 §五 锁定值一致，未改预期/门槛。
- **C2 全量过筛（QA 独立起跑两次）**：worktree 内 `screen --m-batch 473 --frozen-m-batch 473` 连跑两次均 `rc=0`，产物 `m=643`、`alpha_bonf=7.776049766718508e-05`、`cells=473`、`computable=466`、`incomputable=7`、`passed=0`、`rejected=473`、`signal_dates=614`、`pit_rebalances=32`、`universe_rows_loaded=3189586`、`seed=20270101`、`base_factor=6.061306715274403`。两次 QA 运行 MDA5 对拍一致（JSON `69acaaafc04979b1228ed4644d85a2ce`、MD `24543fad3f6945c9314851f8e8586ee6`）；`screen_*.md` 与 DE 交付产物 MD5 **完全一致**（`24543fad3f6945c9314851f8e8586ee6`）；`screen_*.json` 与 DE 产物 `d742bba671d793d444db879d0199de36` 仅差 4 个检出依赖字段（`code_path`/`frozen_doc_path`/`roster_path` 3 个绝对路径 + `freeze.roster.mtime`/`freeze.frozen_doc.mtime` 2 个文件 mtime，系 worktree 检出副本路径与 mtime 所致），将这 4 处还原为主仓值后与 DE JSON **逐字节一致**（见 §五-1）。
- **C3 名单冻结边界**：名册 `虚拟团队/流转/附件-SL2全量过筛预注册名册-守门人.json`（76,679 B / MD5 `62f5dbc4b17e569aa514b5a71d716f16`）：473 条唯一 factor_id（无重复）；group 101/158/191/23（sum=473，builtin 23）；`direction` 473/473 `as_defined`；`cells` 全 1；`horizon` 全 5；无 C-1 `zb_cnt_30d`/C-2 `dzjy_inst_net_30d`；`academic_*` 不入册（`excluded` 4 条）；无翻转/组合层格；`gtja191_171` 单格。
- **C4 累计试验数与分母**：`data/trials_ledger.json` `r6_ledger.trial_cells=170`（1,836 B / mtime 1798534106 / MD5 `d50a2b4f7584a39c0423cfbdc8dd45cc`）；`m_batch=473`（冻结）；`m=643=170+473`；`alpha_bonf=0.05/643=7.77605e-05`（复算 7.776049766718508e-05）；敏感性 `m=254+473=727`、`alpha'=0.05/727=6.87758e-05`（JSON `alpha_sensitivity_254=6.87757909215956e-05`，同列 `sensitivity_downgrade`/`pass_sensitivity_254` 字段齐全）。fail-closed 闸门独立复跑：缺 `--frozen-m-batch` → rc=2；`--m-batch 454 --frozen-m-batch 454` → rc=2；`--frozen-m-batch 474` → rc=2（另 `--frozen-m-batch 473 --m-batch 474` 由单测覆盖 rc=2）；`verify_freeze` 在 worktree 名册/冻结件 MD5 校验通过（m=643）。
- **C5 抽样复算（3 格，从生产库只读独立复算）**：用自写脚本（`虚拟团队/流转/_queue/outbox/SL-QA-169.1/_evidence/SL-QA-169/C5_recompute_script.py`）从生产库只读加载面板，自实现 IC/RankIC/ICIR/t_eff/p 聚合与 G1/G2/G3/G5/G6 门槛，对 3 格逐项对拍 DE 产物：
  - `gtja191_172`（不可计算）：复算有效截面 0 期（<20 期阈值）→「样本不足（有效截面 <20 期）」，与 DE `computable=false` + `error` 一致；
  - `alpha158_rolling_20_wvma`（主判通过但被四门否决）：595 期，IC −0.0187560696 / RankIC −0.0280508822 / ICIR_ann −2.7062032 / t_eff −4.1749269 / p=2.9830e-5 ≤ α_Bonf（`pass_main=true`），但 G1（IC、RankIC 双 >=0.03）false、G2（ICIR_ann>=0.5）false、G3 true、G5（g5_ret>0）false、G6（decay>=0.5）false → `passed=false`，与 DE 逐项一致；
  - `alpha101_001`（常规淘汰）：595 期，IC −0.0128772492 等与 DE 逐项一致（差 <1e-9），`passed=false`。
- **C6 不可计算 7 格**：`gtja191_030` KeyError `'MKT'`；`gtja191_075`/`149`/`181`/`182` KeyError `'index_close'`；`gtja191_172`/`186` 样本不足（有效截面 <20 期，0 期）——均占 1 格并记淘汰理由，`rejected=473` 守恒（473 唯一 id）。
- **C7 反例与单测**：worktree 内 `counter` rc=0，R1 `selector_future_rejected=true`、R2 `flip_allowed=false, rejected=true`、R3 缺账本 raised、R4 `pass=true`（静态扫 11 个改动/新增文件写 SQL 命中 0、只读 URI）、R5 `pass=true`；`m-correction` rc=0（`no_prereg`/`missing_ledger`/`over_frozen` 均 raised，`ok_m_batch_6` m=176=170+6 pass）；pytest 新单测 `tests/test_sl2_full_screen.py` 10 passed，既有 `tests/test_sl2_copy_gate.py`+`tests/test_sl2_pipeline.py` 20 passed；`screen` 三道 CLI 闸门 rc=2。
- **C8 069.4 口径保持**：`pit-probe` rc=0 pass（kept=2671，双表取交）；`adj-probe` rc=0 pass（`max_rel_diff_new_vs_apply_hfq=0.0`、old=1.0，`hfq = close * adj_factor / base_factor`）；`align-a4` rc=0 pass；`cost_model` 往返成本 30.2/50.2 bps 未改；引擎写 SQL 命中 0（`_ro_conn` 为 `mode=ro&immutable=1` + `query_only`）；不触分钟线库（0 命中）、无 OOS/回测（0 命中）。
- **C9 数据口径声明 / C10 指标来源声明 / C11 未成交声明**：DE 交付件（`虚拟团队/流转/交付-SL-DEV-070-SL2段3全量过筛执行-开发.md`，14,120 B / `e87d87098da3c50af04ad4c88df3ea21`）三必答字段字面齐全；473 因子 id 在仓内 registry 全覆盖（alpha101 101/101、alpha158 158/158、gtja191 191/191 键全在 `FACTOR_FUNCS`，builtin_indicator 23 由 `_compute_builtin` 计算）；抽样复算见 C5。
- **C12 交付件形式与补丁域**：DE 交付件三必答字面齐全、`## Evidence Matrix` 13 行 7 列（解释器 + E1–E12，其中 E11 命令格以 `\|` 转义管道）、13/13 行 size/mtime/MD5 复算全部一致、解释器 3.14.10；patch 只触 3 文件（`scripts/sldev069_panel_screen.py` 改 + `src/factors/sl2_screen_engine.py`、`tests/test_sl2_full_screen.py` 新），干净 HEAD `4290a2a7` 前向 apply rc=0、`verify_freeze`/`resolve_m` 闸门在位；`passed=0`/`rejected=473`/`cells=473` 与实测 JSON 一致。
- **范围与独立性**：纯只读复核；生产库零写入（size 9,380,708,352 / mtime 1798725917 前后一致）；`data/trials_ledger.json` 未改；未跑回测/OOS、未耗试验格（R3 +0）；未改被复核源码/交付/证据；临时物清在 `/tmp/qa169/`，worktree 内自产 `__pycache__`/`.pytest_cache` 已清。

## 二、取件指纹（G-4，本会话机出复算 12/12 一致，详见 E1）

| 件 | 实测结果 |
|---|---|
| 派单-SL-DEV-070（17826 B / 1798770538 / `9cd716011c8784394520fba47df12ded`） | OK |
| 交付-SL-DEV-070 流转根 + outbox 两处（14120 B / 1798792926 / `e87d87098da3c50af04ad4c88df3ea21`） | OK ×2 |
| patch 流转根 + outbox 两处（76258 B / 1798787679 / `703460e2c672e73983a1dafe0716648a`） | OK ×2 |
| DONE_SL-DEV-070（255 B / 1798792941 / `04e9ce5a2b3b55e2f0bdfb592b88ab84`） | OK |
| 粗评-SL-DEV-070（12288 B / 1798795799 / `02411463959fa14ba80fe0c1eada7d1a`） | OK |
| 预注册-SL2 冻结（11432 B / 1798770496 / `148870790940531266e8f62a6faa498f`） | OK |
| 附件-SL2 名册（76679 B / 1798770470 / `62f5dbc4b17e569aa514b5a71d716f16`） | OK |
| DE 产物 `data/sl2/screen_20270101_154840.json` + `.md`、`screen_20270101_154906.json`（`d742bba671d793d444db879d0199de36` / `24543fad3f6945c9314851f8e8586ee6`） | OK ×3 |

## 三、C1–C12 逐项复核

| # | 结果 | 复核方式与要点 | 证据 |
|---|---|---|---|
| C1 | PASS | worktree clean HEAD+patch 独立复跑 `sl1-regression` rc=0、`all_match=true`（F-1/F-6 过、limit_streak G1 否决） | E3 |
| C2 | PASS（附注） | worktree 独立 `screen` 两次 rc=0；`m=643`/`alpha_bonf=7.77605e-05`/`cells=473`/`passed=0`/`rejected=473`；MD MD5 与 DE 一致，JSON 仅差 3 路径+2 mtime（还原后逐字节一致，§五-1） | E7 |
| C3 | PASS | 名册 473 唯一 id；group 101/158/191/23；全 as_defined/1 格/H=5；无 C-1/C-2、无翻转/组合、academic 不入册 | E6 |
| C4 | PASS | m_cum=170（ledger）、m_batch=473、m=643、α=7.77605e-5；敏感性 m=727/α'=6.8776e-5；三道 CLI fail-closed rc=2；verify_freeze 通过 | E10 / E9 / E5 |
| C5 | PASS | 3 格（不可计算 / 主判过但四门否决 / 常规淘汰）从真实库独立复算逐项 match；`alpha158_rolling_20_wvma` `pass_main=true` 但 G1/G2/G5/G6 否决 | E8 |
| C6 | PASS | 7 不可计算格理由与格数守恒（473=466+7），逐格与预注册口径/产物一致 | E10 / E8 |
| C7 | PASS | counter R1–R5 pass；m-correction pass；pytest 10+20 passed；screen 闸门 rc=2；门槛 G1–G7 与预注册 §六一致 | E4 / E5 / E9 |
| C8 | PASS | pit-probe pass kept=2671；adj-probe pass max_rel_diff 0.0（hfq 比值口径）；align-a4 pass；成本参数 30.2/50.2 bps；零写 SQL、只读 URI、不触分钟库/OOS | E4 / E10 |
| C9 | PASS | DE 交付件数据口径声明齐全；抽样复算自真实库核对 | E11 / E8 |
| C10 | PASS | 473 id 仓内 registry 全覆盖（101/158/191 FACTOR_FUNCS + 23 builtin）；指标来源声明齐全 | E11 / E10 |
| C11 | PASS | 未成交·未执行记录声明齐全；本复核无任何交易/回测/试验格动作 | E11 / E12 |
| C12 | PASS | DE 交付件三必答 + Evidence Matrix 13 行复算全中 + 解释器 3.14.10；patch 3 文件、前向 apply rc=0 | E11 / E2 |

## 四、阻断项

无。

## 五、非阻断观察（不影响 PASS 判定）

1. **`screen_*.json` 内嵌检出依赖字段，跨路径/跨 mtime 复现时 JSON MD5 不可直接相等（可复现性注记）**：JSON 记录 `code_path`/`frozen_doc_path`/`roster_path`（绝对路径）与 `freeze.frozen_doc.mtime`/`freeze.roster.mtime`。QA 在 `.worktrees/SL-QA-169` 独立运行的 JSON MD5 为 `69acaaafc04979b1228ed4644d85a2ce`（与 DE 的 `d742bba671d793d444db879d0199de36` 不同）；逐字段 diff 仅 4 处（3 路径 + 2 mtime）且 473 格数值/门槛/清单全部一致，还原这 4 处为主仓值后与 DE JSON 逐字节一致；`screen_*.md`（无路径字段）MD5 与 DE 完全一致 `24543fad3f6945c9314851f8e8586ee6`。建议后续把产物中的路径字段改为相对路径或从统计哈希口径剔除；当前同环境两次运行 MD5 一致（A3 成立），不阻断。
2. **DE 交付件 Evidence Matrix E11 行命令格以 `\|` 转义管道**：按 GFM 表格解析为 7 列、13/13 行 size/mtime/MD5 复算全中；仅提示部分简易解析器需处理转义管道，不阻断。
3. **dispatch §一 估计的「单次实跑 25–45 分钟」偏保守**：本会话实测单次 `screen` 约 14–25 分钟（两次 QA 独立运行分别约 14.5 min 与 23 min，受主机并发负载影响），`data/sl2/` 产物仅按时间戳新增，不覆盖他件；不阻断。
4. **预注册 §二 未逐一点名 7 个不可计算因子**：冻结件只写「不可计算因子仍占 1 格并记淘汰理由」，未列具体名单；产物逐格记录了 7 个理由（与实现一致），且 473 格守恒；如同类批次需事前点名可后续补机制，不阻断。

## 六、独立性与范围声明

- 本复核由测试/质量（QA）角色独立执行，未参与 SL-DEV-070 的开发、粗评或交付编写。
- 复核代码来自 clean HEAD `4290a2a7` + patch `703460e2c672e73983a1dafe0716648a` 的独立 worktree `.worktrees/SL-QA-169`（3 个 patched 文件 MD5 与主仓 patched 文件一致：`scripts/sldev069_panel_screen.py` `0b06b122966550613a006fee1c443460`、`src/factors/sl2_screen_engine.py` `3741b35b66c6d655d19520cbd7284e67`、`tests/test_sl2_full_screen.py` `f4ecd3bf5f48998434e6b1c59f201d75`）；不以主仓工作区现值作为复核依据（主仓 3 文件未改动，复核前后 MD5 相同）。
- 未改被复核源码、交付件、证据、冻结件、名册、台账；生产库只读 URI `file:data/fusiontrader.db?mode=ro&immutable=1`，未写库（writes_tables: []）。
- `data/sl2/` 仅新增本会话两次 `screen` 运行产物：`data/sl2/screen_20270101_181751.json`/`.md` 与 `data/sl2/screen_20270101_185526.json`/`.md`（各 980,051 B / 122,690 B）；未删除或改动既有文件（154840/154906/172541 等原样）。
- 临时工作目录 `/tmp/qa169/`；worktree 内自产 `__pycache__`/`.pytest_cache` 已清理（worktree 仅余 patch 3 文件 + `data` 软链）。
- 结案签字等用户/PM，QA 不自行签字。

## 七、三必答声明

- **数据口径声明**：全量 IS 过筛只读生产库（`mode=ro&immutable=1`，零写库、零全表扫——全部查询按 `trade_date BETWEEN ? AND ?` 日期范围有界）；复权唯一口径 `hfq = close * adj_factor / base_factor`（`base_factor` 取全库最新非空 `adj_factor`，本次实测 6.061306715274403；禁 cumprod/第三套）；PIT 双表 `universe_snapshot_pit ∩ universe_tradable_pit` 取交（`pit-probe` kept=2671）；`stock_tradability` 逐日过滤；窗口 `IS_START=2024-11-01`~`IS_END=2026-11-20`、`DATA_START=2024-05-01` lookback、H=5、`seed=20270101`；主判 `m=643`、`α_Bonf=0.05/643`、敏感性 `m=727`、`α'=0.05/727` 并列披露。
- **指标来源声明**：473 因子全部来自仓内 registry（`alpha101` 101 + `alpha158` 158 + `gtja191` 191 + `builtin_indicator` 23，名册 `虚拟团队/流转/附件-SL2全量过筛预注册名册-守门人.json`，N=473 唯一 id）；IC/RankIC/ICIR_ann/t_eff/p 与 G1–G7 由 `.worktrees/SL-QA-169/src/factors/sl2_screen_engine.py` 实算，本汇报所有数字来自本会话独立实跑/实算（E3/E4/E7/E8/E9/E10/E11）与仓内锁定原件，无外部来源。
- **未成交·未执行记录声明**：本复核为纯只读 R11 复核，未下单、未成交、未执行任何交易或回测/OOS，未耗试验格（R3 新增 0 格），未写生产库（`writes_tables: []`），生产库 size/mtime 前后一致（9,380,708,352 / 1798725917），`data/trials_ledger.json` 未改（1,836 B / 1798534106 / `d50a2b4f7584a39c0423cfbdc8dd45cc`）；`screen` 为 IS 统计检验，不产生交易指令。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | `.venv/bin/python -V` | 3.14.10 | _evidence/SL-QA-169/E0_interpreter.txt | 1798798374 | 89 | 9f6965c94ca148bae163d173801b2b94 |
| E1 | `.venv/bin/python -c 'G-4 12 files: size/mtime/MD5'` | 12/12 指纹一致，rc=0 | _evidence/SL-QA-169/E1_fingerprints.txt | 1798798374 | 1720 | e35e4a2dd2e63c41d2c6b8ef2e4b9f55 |
| E2 | `git -C .worktrees/SL-QA-169 rev-parse HEAD; git -C .worktrees/SL-QA-169 apply --reverse --check 虚拟团队/流转/patch-SL-DEV-070-SL2段3全量过筛执行.patch; md5sum .worktrees/SL-QA-169/scripts/sldev069_panel_screen.py .worktrees/SL-QA-169/src/factors/sl2_screen_engine.py .worktrees/SL-QA-169/tests/test_sl2_full_screen.py` | HEAD=4290a2a7；patch 3 文件；reverse check 与 3 文件 MD5 对拍 rc=0 | _evidence/SL-QA-169/E2_patch_apply.txt | 1798798397 | 947 | a6e71771fca0105765737a6359cd3af6 |
| E3 | `.venv/bin/python scripts/sldev069_panel_screen.py sl1-regression` | all_match=true（F-1/F-6 过、limit_streak G1 否决 flip_allowed=false），rc=0 | _evidence/SL-QA-169/E3_sl1_regression.txt | 1798798397 | 1915 | 8dcfbac1b4e55ff2f24eb4d0c64f4460 |
| E4 | `.venv/bin/python scripts/sldev069_panel_screen.py m-correction; .venv/bin/python scripts/sldev069_panel_screen.py counter; .venv/bin/python scripts/sldev069_panel_screen.py pit-probe; .venv/bin/python scripts/sldev069_panel_screen.py adj-probe; .venv/bin/python scripts/sldev069_panel_screen.py align-a4` | m-correction pass；counter R1-R5 pass；pit-probe pass kept=2671；adj-probe pass max_rel_diff=0.0；align-a4 pass；rc=0 | _evidence/SL-QA-169/E4_probes.txt | 1798798397 | 3530 | dd9b505b24b46f418313637e784ca48a |
| E5 | `.venv/bin/python -m pytest tests/test_sl2_full_screen.py tests/test_sl2_copy_gate.py tests/test_sl2_pipeline.py -q; .venv/bin/python scripts/sldev069_panel_screen.py screen --m-batch 454 --frozen-m-batch 454` | 10+20 passed；screen 三道 fail-closed 闸门 rc=2；rc=0 | _evidence/SL-QA-169/E5_tests_gates.txt | 1798798397 | 627 | f4c619ea5a04bd9f020cb4c205fe646b |
| E6 | `.venv/bin/python -c 'roster boundary check' && grep -c as_defined 虚拟团队/流转/附件-SL2全量过筛预注册名册-守门人.json` | 473 唯一 id；group 101/158/191/23；direction 全 as_defined；cells=1；horizon=5；无 C-1/C-2；academic 排除；rc=0 | _evidence/SL-QA-169/E6_roster_freeze.txt | 1798798412 | 994 | caa3516f77e8db664019141df983c284 |
| E7 | `.venv/bin/python scripts/sldev069_panel_screen.py screen --m-batch 473 --frozen-m-batch 473`（worktree 两次） | run1/run2 rc=0；两次 JSON MD5=69acaaaf…、MD MD5=24543fad…（=DE）；JSON 与 DE 仅差 3 绝对路径+2 mtime，还原后逐字节一致 | _evidence/SL-QA-169/E7_screen_runs.txt | 1798800940 | 2597 | 19c26d5dfdb397cebbc62e98ffb38a42 |
| E8 | `.venv/bin/python -c 'C5 recompute 3 cells from production DB read-only'`（脚本副本 _evidence/SL-QA-169/C5_recompute_script.py） | 3 格 IC/RankIC/ICIR_ann/t_eff/p 逐项 match；gtja191_172 有效截面 0 期<20 样本不足；rc=0 | _evidence/SL-QA-169/E8_recompute_C5.txt | 1798799199 | 2822 | 9bb4eba95aae57274bc606f3863efd6c |
| E9 | `.venv/bin/python -c 'from src.factors import sl2_screen_engine as E; E.verify_freeze()'` | verify_freeze m=643 alpha_bonf=7.77605e-05；名册/冻结件 MD5 校验通过；counter R1-R5 pass；rc=0 | _evidence/SL-QA-169/E9_freeze_and_counter.txt | 1798799244 | 6458 | 7f6b88432a2ea424aae7709a392f8ded |
| E10 | `.venv/bin/python -c 'contract numbers + static SQL grep'`; grep -nE 'INSERT|UPDATE|DELETE' .worktrees/SL-QA-169/src/factors/sl2_screen_engine.py` | m=643=170+473；alpha=0.05/643=7.77605e-5；sens m=727；cells=473 passed=0 rejected=473；写 SQL 0；只读 URI；rc=0 | _evidence/SL-QA-169/E10_contract_checks.txt | 1798799257 | 4021 | 4a87ccaf38940825572c88eeb5209339 |
| E11 | `.venv/bin/python -c 'DE deliverable: 3 answers + Evidence Matrix 13 rows recompute'`; grep -c '^diff --git' 虚拟团队/流转/patch-SL-DEV-070-SL2段3全量过筛执行.patch` | 三必答齐全；Matrix 13/13 复算一致；解释器 3.14.10；patch 3 文件；rc=0 | _evidence/SL-QA-169/E11_deliverable_form.txt | 1798799348 | 588 | 3873d94b6370c9da86330b7dfe95944e |
| E12 | `stat -c '%s %Y' 'data/fusiontrader.db'; stat -c '%s %Y' data/trials_ledger.json; git -C .worktrees/SL-QA-169 status --porcelain` | 生产库 size/mtime 前后一致；ledger 未改；主仓 3 code MD5 未变；worktree 仅 patch 3 文件；pycache 已清；rc=0 | _evidence/SL-QA-169/E12_nowrite_cleanup.txt | 1798800960 | 947 | 176a84de2cb35c3adfcaf9cf3bf90575 |