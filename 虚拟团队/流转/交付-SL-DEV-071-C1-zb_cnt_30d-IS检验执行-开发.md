# 交付：SL-DEV-071 · C1-zb_cnt_30d-IS检验执行-开发

> **单号**：SL-DEV-071（#5105，策略线）｜**承接角色**：dev｜**回合**：SL-DEV-071 执行回合
> **任务性质**：代码实现 + 一次性 IS 检验执行（C-1 `zb_cnt_30d`，批次 `SL2-C1-01`，1 格）
> **完成状态**：交付物齐备，A1–A6 阻塞判据全部自检通过；C-1 实跑结论按机出如实报告 0/1 通过（`passed=false`，`rejected=true`）。

## 一、实现摘要（仅 3 个新文件，不改既有引擎/冻结常量）

1. `src/factors/c1_zhaaban.py`：`zb_cnt_30d` 只读构造。
   - `load_events`：对 `stock_zhaaban` 按日期范围有界只读查询，按 `(code, trade_date)` 去重；
   - `window_bounds` / `count_in_window`：窗口 `[rb-29, rb]` 含端点（30 自然日），同日同码多行去重计 1；
   - `apply_roster`：无事件票不入截面（不以 0 填充），与 PIT 名册交集后不足 `MIN_N=30` 返回空截面；
   - `positive_equivalent`：预注册方向 `negative`，检验用正向等价 `F = -zb_cnt_30d`，`flip_allowed=false` 禁止翻向。
2. `scripts/sldev071_c1_screen.py`：固定子命令 `calibrate`、`probe`、`probes`、`screen`。
   - 复用 `src/factors/sl2_screen_engine.py`（`_ro_conn`/`_load_daily`/`_calendar`/`_tradability`/`_pit_snapshots`/`WideFrame`/`prepare_eval`/`evaluate_one`/`_holm_bh_diagnostics`）与 `scripts/sldev069_panel_screen.py`（`a1_regression`/`pit_probe`/`adj_probe`/`align_a4`）；
   - `screen` 起跑前逐项校验冻结件 MD5 `d3b513b7e01930a34c26dfc67d44bc39`、名册 MD5 `495859f555184501cedfc76ae306d908`、账本只读 MD5 `8d92a57f9b92ae3a32f86b1cc101c844`、`r6_ledger.trial_cells=643` 及四个 `--frozen-*` 参数；任一不符 fail-closed `rc=2` 且不写任何产物；
   - 产物落 `data/sldev071/`（不入 git）；只读 URI，无写库语句。
3. `tests/test_sldev071_c1.py`：8 条单测覆盖去重计 1、窗口端点、无事件不入截面、MIN_N=30、方向不可翻、m=728 冻结与错参 fail-closed、缺失参数 fail-closed、结果 JSON 键齐全与装配确定性。

## 二、冻结口径与结果（批次 `SL2-C1-01`，1 格）

- IS 窗口：`2024-11-01` ~ `2026-11-20`；数据起点 `2024-05-01`；持有期 `H=5`；`MIN_N=30`。
- 格数：`factor_cells=1`、`combo_layer_cells=84`、`m_batch=85`、`m_cum=643`、`m=728`。
- 多重检验（154 裁定强制双列披露，主判不替代、不事后改口径）：
  - 主判列（计入组合层 84）：`m=728`，`alpha_Bonf=0.05/728=6.868131868e-5`（z≈3.9808）；
  - 对照列（不计组合层 84，仅披露）：`m=644`，`alpha_sensitivity_ex84=0.05/644=7.763975155e-5`（z≈3.9516）；
  - 本格主判与对照均未过（`bonferroni_pass=false`），`sensitivity_downgrade=false`；
  - Holm / BH（FDR 0.05）仅诊断输出，不替代主判。
- 样本：IS 内 `periods=493`，`observations=105085`，`signal_dates=493`，不足 `MIN_N` 被丢弃日期 0 个，无事件票排除累计 `1250089`。
- 主检验列（`F = -zb_cnt_30d` 入 G1–G7；raw `zb_cnt_30d` 并列报告）：
  - `F = -zb_cnt_30d`：IC=`0.01281`，RankIC=`0.02608`，ICIR_ann=`0.9343`，t_eff=`1.3120`，p=`0.1895`；
  - raw `zb_cnt_30d`：IC=`-0.01281`，RankIC=`-0.02608`，ICIR_ann=`-0.9343`，t_eff=`-1.3120`；
  - 逐门：G1=false（IC/RankIC<0.03）、G2=true、G3=false（|t_eff|<2）、G4=诊断（monotonicity=-0.03732，仅输出）、G5=true（net_ret_slip10≈0.004143）、G6=true（decay=61.52，引擎 60/126 窗口比值）、G7=true（corr_max=0.2614，诊断）；
  - 淘汰理由：G1 否决（IC≥0.03 且 RankIC≥0.03，不取绝对值、不翻转）；G3 否决（|t_eff|<2）。
- 结论：`bonferroni_pass=false`、`passed=false`、`rejected=true`（0/1 通过，如实报告，未做任何翻向或口径改写）。

### R3 披露与诊断输出

- 154 披露两列措辞已写入报告 `data/sldev071/c1_report.md` 与结果 JSON（`alpha_bonf` / `alpha_sensitivity_ex84` / `multiple_testing`），并给出 `sensitivity_downgrade=false` 判定。
- G4 单调性诊断与 G7 相关性/中性化诊断（对照 `custom_factor_registry` 唯一登记行 `gtja191_171`）均在报告「G4 / G7 诊断输出（非阻塞）」与 `gate_details` 中输出。

## 三、必答声明

- **数据口径声明**：仅只读访问主库（URI `file:...?mode=ro&immutable=1`），读取 `stock_zhaaban`、`stock_daily`、`stock_tradability`、`universe_snapshot_pit`、`universe_tradable_pit`、`trade_calendar` 等；未写库、未改 `data/trials_ledger.json`、未写 `_queue/` 生产票盘或 `orchestrator/v1/state/`；产物仅落 `data/sldev071/`（不入 git），`writes_tables=[]`。
- **指标来源声明**：`m_cum=643` 取自 `data/trials_ledger.json` 的 `r6_ledger.trial_cells`（只读）；`combo_layer_cells=84` 来自守门人预注册名册 `totals.combo_layer_cells_backfill`；`alpha_bonf=0.05/728`、`alpha_sensitivity_ex84=0.05/644` 由冻结名册与派单取件指纹核定；检验指标由 `src/factors/sl2_screen_engine.py` 的 `evaluate_one` 按冻结 G1–G7 门槛计算，Holm/BH 仅诊断。
- **未成交·未执行记录声明**：本单为 IS 检验执行，不产生实盘委托/成交；执行层不可成交顺延 ≤2 交易日与逾期弃单留痕沿用 SL-2 引擎 `exec_stats`/`logs`（`dropped_untradable`、`executed_count` 已写入结果 JSON），无未执行的真实交易记录需补记。

## 四、交付物与边界（R1–R3）

- 交付件：本件（outbox 与 `虚拟团队/流转/` 根同稿同 MD5）。
- patch：`虚拟团队/流转/patch-SL-DEV-071-C1-zb_cnt_30d-IS检验执行.patch`，仅含三个新文件 `src/factors/c1_zhaaban.py`、`scripts/sldev071_c1_screen.py`、`tests/test_sldev071_c1.py`，`git diff` 格式，已对 HEAD 基线导出临时树 `git apply --check` 通过；未执行任何 `git add/commit/stash`。
- 验收命令清单：`虚拟团队/流转/_queue/outbox/SL-DEV-071.1/验收命令清单.json`，由 `delivery_selfcheck.py --commands ... --write-matrix-into-delivery` 实跑生成矩阵并自检 rc=0。
- 证据产物：`虚拟团队/流转/_queue/outbox/SL-DEV-071.1/evidence/`（各验收命令 stdout 留痕，详见 Evidence Matrix）。
- 参考产物：`data/sldev071/`：`calibration.json`、`zb_probe.json`、`probes.json`、`c1_screen.json`、`c1_cells.csv`、`c1_report.md`，以及确定性复跑的 `c1_screen_run2.json` / `c1_cells_run2.csv` / `c1_report_run2.md`（两次运行字节一致：`c1_screen.json` 与 `c1_screen_run2.json` 相同，CSV/MD 亦相同）。无 `_neg_c1.*` 残留。
- R1：patch 仅含边界内三路径，无他文件改动。
- R2：CSV/报告列名可读；无多余临时文件；`data/sldev071/` 未被 git 跟踪。
- R3：154 两列措辞与 `sensitivity_downgrade` 判定、G4/G7 诊断输出均已写入报告与 JSON。

## 五、范围外说明与发现

- `stock_zhaaban` 主键为 `(code, trade_date)`，真实数据无同日同码多行；真实数据探针仍以「`COUNT(DISTINCT code, trade_date)` vs 构造计数」逐锚点复核去重规则（`mismatches=0`），并以合成夹具额外验证多行去重计 1。
- 未修改 `src/factors/sl2_screen_engine.py`、`scripts/sldev069_panel_screen.py` 既有行为或其 SL2 冻结常量（170/473/643）；`sl1-regression` 仍 all_match=true。
- 未修改 `data/trials_ledger.json`（本批 delta 85 = 1 因子格 + 84 组合层补计，留待守门人结案签字后写回）。
- 未预写 `DONE_SL-DEV-071.md`，交付后由 `queue_ticket.py seal` 自动生成。

## Evidence Matrix

<!-- evidence_gen:v1 rows=15 fp=9f8d0695a6afe771e3b99ff5185e4b1d -->

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | .venv/bin/python scripts/sldev069_panel_screen.py sl1-regression | [A1] rc=0，2.6s，首行：{ | 虚拟团队/流转/_queue/outbox/SL-DEV-071.2/evidence/A1.txt | 1798814663 | 1855 | d44cb591bb6b256f3d408ede4b724eb3 |
| E2 | .venv/bin/python scripts/sldev071_c1_screen.py calibrate --json-out data/sldev071/calibration.json | [A1b] rc=0，2.2s，首行：[calibrate] all_match=True dedupe_ok=True window_ok=True no_event_excluded_ok=True min_n_ok=True direction_ok=True sl1_r | 虚拟团队/流转/_queue/outbox/SL-DEV-071.2/evidence/A1b.txt | 1798814665 | 281 | f4df1422d1445112983f125da44a90fc |
| E3 | .venv/bin/python -m pytest tests/test_sldev071_c1.py -q | [A1c] rc=0，2.7s，首行：........ [100%] | 虚拟团队/流转/_queue/outbox/SL-DEV-071.2/evidence/A1c.txt | 1798814668 | 191 | 73f6599eb47eb82000816b180c0beb46 |
| E4 | .venv/bin/python scripts/sldev071_c1_screen.py screen --frozen-batch SL2-C1-01 --frozen-m-cum 643 --frozen-combo-cells 84 --frozen-factor-cells 1 --frozen-m 728 --json-out data/sldev071/c1_screen.json --csv-out data/sldev071/c1_cells.csv --md-out data/sldev071/c1_report.md | [A2] rc=0，114.0s，首行：[screen] data loaded rows=3189586 dates=620 signal_dates=493 zhaaban_events=13877 | 虚拟团队/流转/_queue/outbox/SL-DEV-071.2/evidence/A2.txt | 1798814782 | 606 | 28e31d9d7ac235ea1b3ddde0e6a6b165 |
| E5 | .venv/bin/python scripts/sldev071_c1_screen.py probe --json-out data/sldev071/zb_probe.json | [A3] rc=0，14.0s，首行：[probe] mismatches=0 anchors=11 rules={'dedupe': True, 'window': True, 'no_event': True, 'min_n': True, 'direction': Tru | 虚拟团队/流转/_queue/outbox/SL-DEV-071.2/evidence/A3.txt | 1798814796 | 252 | 53dda66b61819905da391a536b958052 |
| E6 | .venv/bin/python scripts/sldev069_panel_screen.py pit-probe | [A4a] rc=0，10.8s，首行：{ | 虚拟团队/流转/_queue/outbox/SL-DEV-071.2/evidence/A4a.txt | 1798814807 | 2109 | fc523cf770500a53938fdfc1543709e5 |
| E7 | .venv/bin/python scripts/sldev069_panel_screen.py adj-probe | [A4b] rc=0，2.1s，首行：{ | 虚拟团队/流转/_queue/outbox/SL-DEV-071.2/evidence/A4b.txt | 1798814809 | 5307 | e9b295861615a7a163f83428c0776662 |
| E8 | .venv/bin/python scripts/sldev069_panel_screen.py align-a4 | [A4c] rc=0，3.3s，首行：{ | 虚拟团队/流转/_queue/outbox/SL-DEV-071.2/evidence/A4c.txt | 1798814812 | 2374 | 2e45cfe58b20c8a96f2affd46e3b77d4 |
| E9 | .venv/bin/python scripts/sldev071_c1_screen.py probes --json-out data/sldev071/probes.json | [A4] rc=0，11.2s，首行：[probes] pass=True rc=0 subcommands={'pit-probe': {'rc': 0, 'pass': True, 'mode': 'pit-probe', 'as_of': None}, 'adj-prob | 虚拟团队/流转/_queue/outbox/SL-DEV-071.2/evidence/A4.txt | 1798814823 | 2062 | a65d59635dfcb5adac71bbb1679a0fa5 |
| E10 | .venv/bin/python -c "import re,pathlib; fs=['src/factors/c1_zhaaban.py','scripts/sldev071_c1_screen.py']; pat=re.compile(r'(INSERT\s+INTO│UPDATE\s+\w+\s+SET│DELETE\s+FROM│DROP\s+TABLE│ALTER\s+TABLE)',re.I); bad=[(f,i+1) for f in fs for i,l in enumerate(pathlib.Path(f).read_text(encoding='utf-8').splitlines(),1) if pat.search(l) and not l.lstrip().startswith('#')]; assert not bad, bad; print('NO_WRITE_SQL_OK')" | [A5a] rc=0，0.1s，首行：NO_WRITE_SQL_OK | 虚拟团队/流转/_queue/outbox/SL-DEV-071.2/evidence/A5a.txt | 1798814823 | 467 | 35666a93d09c78c7f6d0104669f9aa3d |
| E11 | rm -f data/sldev071/_neg_c1.json data/sldev071/_neg_c1.csv data/sldev071/_neg_c1.md; .venv/bin/python scripts/sldev071_c1_screen.py screen --frozen-batch SL2-C1-01 --frozen-m-cum 643 --frozen-combo-cells 84 --frozen-factor-cells 1 --frozen-m 727 --json-out data/sldev071/_neg_c1.json --csv-out data/sldev071/_neg_c1.csv --md-out data/sldev071/_neg_c1.md >/dev/null 2>&1; rc=$?; if [ $rc -ne 0 ] && [ ! -f data/sldev071/_neg_c1.json ] && [ ! -f data/sldev071/_neg_c1.csv ] && [ ! -f data/sldev071/_neg_c1.md ]; then echo NEG_FAIL_CLOSED_OK; else echo NEG_FAIL; exit 1; fi | [A5b] rc=0，2.2s，首行：NEG_FAIL_CLOSED_OK | 虚拟团队/流转/_queue/outbox/SL-DEV-071.2/evidence/A5b.txt | 1798814825 | 627 | ef8f10bb2f62878c24c4df1daad914f9 |
| E12 | .venv/bin/python scripts/sldev071_c1_screen.py screen --frozen-batch SL2-C1-01 --frozen-m-cum 643 --frozen-combo-cells 84 --frozen-factor-cells 1 --frozen-m 728 --json-out data/sldev071/c1_screen_run2.json --csv-out data/sldev071/c1_cells_run2.csv --md-out data/sldev071/c1_report_run2.md && cmp data/sldev071/c1_screen.json data/sldev071/c1_screen_run2.json && echo DETERMINISTIC | [A5c] rc=0，92.0s，首行：[screen] data loaded rows=3189586 dates=620 signal_dates=493 zhaaban_events=13877 | 虚拟团队/流转/_queue/outbox/SL-DEV-071.2/evidence/A5c.txt | 1798814917 | 727 | a2ff0cf9581da8a02a07fdb9843fe98a |
| E13 | .venv/bin/python -c "import pathlib,re; p=pathlib.Path('虚拟团队/流转/_queue/outbox/SL-DEV-071.2/patch-SL-DEV-071-C1-zb_cnt_30d-IS检验执行.patch').read_text(encoding='utf-8'); fs=re.findall(r'^diff --git a/(\S+) b/',p,re.M); assert set(fs)=={'src/factors/c1_zhaaban.py','scripts/sldev071_c1_screen.py','tests/test_sldev071_c1.py'},fs; print('PATCH_PATHS_OK',sorted(fs))" | [R1] rc=0，0.1s，首行：PATCH_PATHS_OK ['scripts/sldev071_c1_screen.py', 'src/factors/c1_zhaaban.py', 'tests/test_sldev071_c1.py'] | 虚拟团队/流转/_queue/outbox/SL-DEV-071.2/evidence/R1.txt | 1798814918 | 525 | 751f66dc64fd24e9881b8a0512641f1b |
| E14 | .venv/bin/python -c "import subprocess,pathlib; tracked=subprocess.check_output(['git','ls-files','data/sldev071']).decode().strip(); assert not tracked,tracked; files=sorted(p.name for p in pathlib.Path('data/sldev071').iterdir()); assert files==['c1_cells.csv','c1_cells_run2.csv','c1_report.md','c1_report_run2.md','c1_screen.json','c1_screen_run2.json','calibration.json','probes.json','zb_probe.json'],files; print('R2_OK',files)" | [R2] rc=0，0.1s，首行：R2_OK ['c1_cells.csv', 'c1_cells_run2.csv', 'c1_report.md', 'c1_report_run2.md', 'c1_screen.json', 'c1_screen_run2.json' | 虚拟团队/流转/_queue/outbox/SL-DEV-071.2/evidence/R2.txt | 1798814918 | 647 | 67f337d53c68c9eb437605d682e6b63f |
| E15 | .venv/bin/python -c "t=open('data/sldev071/c1_report.md',encoding='utf-8').read(); assert all(k in t for k in ('sensitivity_downgrade','alpha_sensitivity_ex84','G4','G7')); print('R3_OK')" | [R3] rc=0，0.1s，首行：R3_OK | 虚拟团队/流转/_queue/outbox/SL-DEV-071.2/evidence/R3.txt | 1798814918 | 232 | 52037e085937c5b49a97e727cf1a2502 |
| 解释器 | .venv/bin/python -V | Python 3.14.10（rc=0） | 虚拟团队/流转/_queue/outbox/SL-DEV-071.2/evidence/env.txt | 1798814930 | 15 | b701ed1bd823fffa52594f323a9e488e |

