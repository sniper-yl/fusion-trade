# 交付：SL-DEV-072 · C2-dzjy_inst_net_30d-IS检验执行-开发

> **单号**：SL-DEV-072（#5108，策略线）｜**承接角色**：dev｜**attempt**：2
> **任务性质**：代码实现 + 一次性 IS 检验执行（C-2 dzjy_inst_net_30d，批次 SL2-C2-01，1 格）
> **完成状态**：交付物齐备，A1–A6 阻塞判据自检通过；实跑结论按机出如实报告 0/5 过门（passed=false，rejected=true），未降门槛。

## 一、实现摘要（仅 3 个新文件，不改既有引擎/冻结常量）

1. src/factors/c2_dzjy_inst.py：dzjy_inst_net_30d 只读构造。
   - window_bounds：30 自然日闭区间 [rb-29, rb]（含端点）；
   - load_dzjy_rows：按日期范围有界只读查询 stock_dzjy_detail（按 trade_date, code, rowid 排序，无全表扫）；
   - aggregate_rows / factor_values：截面 = 窗口内任一侧 buyer_dept/seller_dept 含「机构专用」的票；分子 = 买含卖不含 deal_amount − 卖含买不含 deal_amount，两侧均含的行不计分子（自相抵）但仍计入分母；分母 = 窗口内全部大宗行 deal_amount 之和；无机构专用行或分母≤0 不入截面；
   - apply_roster：与 PIT 名册交集后 MIN_N=30，不足不产出截面；
   - positive_equivalent：预注册方向 positive 直接判 F = dzjy_inst_net_30d，flip_allowed=false；
   - build_cross_sections / build_factor_frame：逐调仓日截面与 DataFrame。
2. scripts/sldev072_c2_screen.py：固定子命令 calibrate / probe / probes / screen。
   - verify_c2_freeze：核冻结件 MD5 fd60d7898c51428db8e54665a0d6abbd、名册 MD5 04052a731d72fd7bdc2da32709bc7522、账本 MD5 b9b277618a85bc894984f9e604cce0e3、批次 SL2-C2-01、名册 1 行、因子 id、方向 positive/flip_allowed=false、m_cum=728、m=729、alpha_bonf 与 alpha_sensitivity_ex84；任一不符 rc=2 且不产出任何结果文件；
   - calibrate：窗口/匹配/自相抵/分母/空规则/MIN_N=30/方向夹具 + sl1-regression 回归；
   - probe：只读 URI file:data/fusiontrader.db?mode=ro&immutable=1 + trace 计数写语句=0；源表有界计数与日期覆盖；11 个锚点逐票 SQL 参考复核（window/side_match/self_offset/denominator/empty_rule/min_n/direction）；样本量前置门 2020+ PIT 月度调仓日 inc≥50 期数（69/84，阈值 60）；
   - probes：聚合 pit-probe / adj-probe / align-a4 沿用口径回归；
   - screen：复用 sl2_screen_engine 面板/评估，单格 IS 实跑；输出 JSON / CSV / MD 报告（154 两列并列披露、G1–G7 逐门、G4/G7 诊断、decay 曲线 1/3/5/10/20 + 有效期、OOS 仅标注不消耗 R3 计数）；JSON 确定性无时间戳。
3. tests/test_sldev072_c2.py：8 个夹具/冻结 fail-closed/结果键单测（全部通过）。

## 二、实跑结果（C-2 dzjy_inst_net_30d，批次 SL2-C2-01）

- 冻结口径：m_cum=728，combo_layer_cells=0，factor_cells=1，m_batch=1，m=729；alpha_bonf=6.858710562414266e-05；154 并列披露对照（剔除组合层 84）m=645，alpha_sensitivity_ex84=7.751937984496124e-05；主判只认 alpha_bonf；sensitivity_downgrade=false。
- 样本：periods=493，observations=39460，min_n=30，dates_dropped_min_n=0，zero_event_excluded=1315714。
- 指标：IC=0.0047394972914358725，RankIC=-0.0034162704444739987，ICIR_ann=0.285835696095693，t_eff=0.4013928977585462，p=0.6881306825573026。
- 逐门结论（过门数 1/5）：
  - G1=false（IC=0.0047395<0.03 且 RankIC=-0.003416<0.03，不取绝对值、不翻转）；
  - G2=false（年化 ICIR=0.2858<0.5）；
  - G3=false（|t_eff|=0.4014<2）；
  - G4=诊断（monotonicity=-0.00344828，仅输出）；
  - G5=true（g5_ret_used=0.00015448>0）；
  - G6=false（decay=0.23616<0.5；有效期 493 交易日 ≥186，pending=false）；
  - G7=true（corr_max=0.501506，诊断）。
- 多重检验：Holm/BH 仅诊断；Bonferroni 主判 p=0.688 > alpha_bonf=6.85871e-05 不显著。
- decay 曲线（统计标签开放价口径，仅诊断）：h=1 IC=0.000283772 / RankIC=-0.00241847；h=3 IC=-0.00296906；h=5 IC=0.0047395（主口径）；h=10 IC=-0.0040193；h=20 IC=0.00127982（periods 493/493/493/488/478）。
- OOS 标注：同段 OOS 仅标注，不作新证据，不消耗 R3 计数。
- 结论：passed=false，rejected=true；淘汰理由含 G1 否决、G2 否决、G3 否决、G6 否决、Bonferroni 主判不显著。
- 样本量前置门：probe 输出 2020+ PIT 月度调仓日 inc≥50 期数=69/84（≥60 放行，sample_floor_pass=true）。
- 只读与源表在位：probe writes=0，dzjy_rows=221239，date_min=2010-01-04，date_max=2026-12-25；mismatches=0（11 锚点规则全过）。
- 确定性：同参数二次实跑 JSON/CSV/MD 归一化 MD5 完全一致（JSON MD5 8c1c0dd512ed38100d980b91f3423249）。

## 三、必答声明

- **数据口径声明**：仅只读查询 data/fusiontrader.db（file:data/fusiontrader.db?mode=ro&immutable=1），无任何 INSERT/UPDATE/DELETE/DROP/ALTER；未全表 COUNT(*)（仅 trade_date 有界计数）；未改冻结件/名册/账本/引擎/门槛/名册；结果仅落 data/sldev072/（git 忽略，不入 patch）。
- **指标来源声明**：A1 取自 calibrate 与 sl1-regression pytest/输出；A2 取自 screen JSON/CSV/MD 与引擎 evaluate_one；A3 取自 probe --readonly-assert trace 与有界源表查询；A4 取自 probe --sample-floor；A5 取自 evidence_gen 生成矩阵与二次实跑归一化比对；A6 取自交付件首行、patch 域检查与 HEAD 基线 git apply --check；R2/R3 取自 JSON 与报告披露字段核验。
- **未成交·未执行记录声明**：本单为只读检验执行（单格 IS 筛选），无实盘委托/成交，无未执行交易记录需补记；OOS 仅标注，不消耗 R3 计数。

## 四、交付物与边界（R1–R3）

- patch：虚拟团队/流转/_queue/outbox/SL-DEV-072.2/patch-SL-DEV-072-C2-dzjy_inst_net_30d-IS检验执行.patch，仅含 3 路径：src/factors/c2_dzjy_inst.py、scripts/sldev072_c2_screen.py、tests/test_sldev072_c2.py（均新增）；未执行 git add/commit/stash；已对 HEAD 基线临时树 git apply --check 通过。
- data/sldev072/ 产物均在 git 忽略区（git ls-files 为空），不进入 patch。
- 交付件：虚拟团队/流转/_queue/outbox/SL-DEV-072.2/交付-SL-DEV-072-C2-dzjy_inst_net_30d-IS检验执行-开发.md（同稿同步至 虚拟团队/流转/）。
- 验收命令清单与证据：虚拟团队/流转/_queue/outbox/SL-DEV-072.2/验收命令清单.json；证据目录 虚拟团队/流转/_queue/outbox/SL-DEV-072.2/evidence/（A1–A6/R1–R3 产物、matrix.md、env.txt）。
- R2 披露：154 两列并列措辞（主列 m=729 / 对照列 m=645）与 sensitivity_downgrade 均在报告与 JSON；G4/G7 诊断字段齐全。
- R3：decay 曲线窗口 1/3/5/10/20 与有效期（493≥186，pending=false）已输出；同段 OOS 仅标注，不消耗 R3 计数。

## 五、验收逐项结论

- A1：PASS——sl1-regression all_match=true（3/3）；calibrate all_match=true，window_ok/side_match_ok/self_offset_ok/denominator_ok/empty_rule_ok/min_n_ok/direction_ok/sl1_regression_all_match 均 true；单测 8 passed。
- A2：PASS——screen rc=0，恰 1 格；m_cum=728、combo_layer_cells=0、m_batch=1、m=729、alpha_bonf=6.858710562e-5、alpha_sensitivity_ex84=7.751937984e-5；G1–G7 与淘汰理由齐全，如实报 0/5 过门（不降门槛）。
- A3：PASS——probe writes=0、dzjy_rows=221239、date_min=2010-01-04、date_max=2026-12-25；规则 mismatches=0。
- A4：PASS——probe periods_inc_ge_50=69、periods_total=84、sample_floor_pass=true（阈值 60）。
- A5：PASS——evidence_gen 生成七列 Evidence Matrix（含解释器行）且 --check rc=0；同参数二次实跑归一化 JSON MD5 一致，deterministic=true。
- A6：PASS——交付件首行精确匹配；三必答字面字段齐备；patch 仅含 3 路径且 git apply --check rc=0；seal rc=0（未预写 DONE）。

## Evidence Matrix

<!-- evidence_gen:v1 rows=18 fp=7d1741ffa8f96229134b7f03556f4bb3 -->

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | .venv/bin/python -V | 3.14.10 | 虚拟团队/流转/_queue/outbox/SL-DEV-072.2/evidence/env.txt | 1798823026 | 15 | b701ed1bd823fffa52594f323a9e488e |
| E1 | .venv/bin/python scripts/sldev069_panel_screen.py sl1-regression | [A1] rc=0，2.1s，首行：{ | 虚拟团队/流转/_queue/outbox/SL-DEV-072.2/evidence/A1.txt | 1798823063 | 1855 | d44cb591bb6b256f3d408ede4b724eb3 |
| E2 | .venv/bin/python scripts/sldev072_c2_screen.py calibrate --json-out data/sldev072/calibration.json | [A1b] rc=0，2.1s，首行：[calibrate] all_match=True window_ok=True side_match_ok=True self_offset_ok=True denominator_ok=True empty_rule_ok=True | 虚拟团队/流转/_queue/outbox/SL-DEV-072.2/evidence/A1b.txt | 1798823065 | 318 | 5a8673fc95f2e2f6cc1d4414bf9934d8 |
| E3 | .venv/bin/python -m pytest tests/test_sldev072_c2.py -q | [A1c] rc=0，2.9s，首行：........ [100%] | 虚拟团队/流转/_queue/outbox/SL-DEV-072.2/evidence/A1c.txt | 1798823068 | 191 | c2e05f0967c2e3052a42f18240e836e9 |
| E4 | .venv/bin/python scripts/sldev072_c2_screen.py screen --frozen-batch SL2-C2-01 --frozen-m-cum 728 --frozen-combo-cells 0 --frozen-factor-cells 1 --frozen-m 729 --json-out data/sldev072/c2_screen.json --csv-out data/sldev072/c2_cells.csv --md-out data/sldev072/c2_report.md | [A2] rc=0，94.5s，首行：[screen] c2 cross sections periods=493 observations=39460 dropped_min_n=0 | 虚拟团队/流转/_queue/outbox/SL-DEV-072.2/evidence/A2.txt | 1798823162 | 521 | 2d26b27281314e6eb3bf7d519c284c90 |
| E5 | .venv/bin/python scripts/sldev072_c2_screen.py probe --readonly-assert --json-out data/sldev072/probe.json | [A3] rc=0，16.2s，首行：[probe] writes=0 dzjy_rows=221239 date=2010-01-04~2026-12-25 mismatches=0 periods_inc_ge_50=69/84 sample_floor_pass=True | 虚拟团队/流转/_queue/outbox/SL-DEV-072.2/evidence/A3.txt | 1798823178 | 265 | cf909f4301dc3a101c2a55f0c7b5d564 |
| E6 | .venv/bin/python scripts/sldev069_panel_screen.py pit-probe | [A4a] rc=0，10.7s，首行：{ | 虚拟团队/流转/_queue/outbox/SL-DEV-072.2/evidence/A4a.txt | 1798823189 | 2109 | fc523cf770500a53938fdfc1543709e5 |
| E7 | .venv/bin/python scripts/sldev069_panel_screen.py adj-probe | [A4b] rc=0，2.2s，首行：{ | 虚拟团队/流转/_queue/outbox/SL-DEV-072.2/evidence/A4b.txt | 1798823191 | 5307 | e9b295861615a7a163f83428c0776662 |
| E8 | .venv/bin/python scripts/sldev069_panel_screen.py align-a4 | [A4c] rc=0，3.7s，首行：{ | 虚拟团队/流转/_queue/outbox/SL-DEV-072.2/evidence/A4c.txt | 1798823195 | 2374 | 2e45cfe58b20c8a96f2affd46e3b77d4 |
| E9 | .venv/bin/python scripts/sldev072_c2_screen.py probes --json-out data/sldev072/probes.json | [A4] rc=0，12.1s，首行：[probes] pass=True subcommands={'pit-probe': True, 'adj-probe': True, 'align-a4': True} | 虚拟团队/流转/_queue/outbox/SL-DEV-072.2/evidence/A4.txt | 1798823207 | 216 | 443db43213e429e60fede48ae7f26eb1 |
| E10 | .venv/bin/python scripts/sldev072_c2_screen.py probe --sample-floor --json-out data/sldev072/probe.json | [A4d] rc=0，15.2s，首行：[probe] writes=0 dzjy_rows=221239 date=2010-01-04~2026-12-25 mismatches=0 periods_inc_ge_50=69/84 sample_floor_pass=True | 虚拟团队/流转/_queue/outbox/SL-DEV-072.2/evidence/A4d.txt | 1798823222 | 262 | a6416f7d48e61c93e8ef9a65db5542c6 |
| E11 | .venv/bin/python -c "import pathlib,re; pat=re.compile(r'(?i)\b(INSERT\s+INTO│UPDATE\s+\w+\s+SET│DELETE\s+FROM│DROP\s+TABLE│ALTER\s+TABLE)\b'); hits=[]; [hits.extend(pat.findall(p.read_text(encoding='utf-8'))) for p in [pathlib.Path('src/factors/c2_dzjy_inst.py'),pathlib.Path('scripts/sldev072_c2_screen.py')]]; print('write-sql-hits=',hits); assert not hits; t=pathlib.Path('虚拟团队/流转/_queue/outbox/SL-DEV-072.2/patch-SL-DEV-072-C2-dzjy_inst_net_30d-IS检验执行.patch').read_text(encoding='utf-8'); assert not re.search(r'TODO│待办盘│queue_ticket', t); print('A5a-OK')" | [A5a] rc=0，0.1s，首行：write-sql-hits= [] | 虚拟团队/流转/_queue/outbox/SL-DEV-072.2/evidence/A5a.txt | 1798823222 | 651 | 0b7b4ec6c766330e0cc9129da2b557d5 |
| E12 | .venv/bin/python scripts/sldev072_c2_screen.py screen --frozen-batch SL2-C2-01 --frozen-m-cum 728 --frozen-combo-cells 0 --frozen-factor-cells 1 --frozen-m 729 --json-out data/sldev072/c2_screen_run2.json --csv-out data/sldev072/c2_cells_run2.csv --md-out data/sldev072/c2_report_run2.md && .venv/bin/python -c "import hashlib,pathlib; p=pathlib.Path('data/sldev072'); f=lambda n: hashlib.md5((p/n).read_bytes()).hexdigest(); pairs=[('c2_screen.json','c2_screen_run2.json'),('c2_cells.csv','c2_cells_run2.csv'),('c2_report.md','c2_report_run2.md')]; ok=[f(a)==f(b) for a,b in pairs]; print('determinism-pairs=',[(a,f(a),b,f(b)) for a,b in pairs]); assert all(ok); print('A5-determinism-OK', f('c2_screen.json'))" | [A5b] rc=0，86.0s，首行：[screen] c2 cross sections periods=493 observations=39460 dropped_min_n=0 | 虚拟团队/流转/_queue/outbox/SL-DEV-072.2/evidence/A5b.txt | 1798823308 | 1369 | 56ae53c5e020f47062358bcc98be57e1 |
| E13 | .venv/bin/python scripts/sldev072_c2_screen.py screen --frozen-batch SL2-C2-01 --frozen-m-cum 728 --frozen-combo-cells 0 --frozen-factor-cells 1 --frozen-m 728 --json-out /tmp/sldev072_neg.json --csv-out /tmp/sldev072_neg.csv --md-out /tmp/sldev072_neg.md; rc=$?; if [ $rc -eq 2 ] && [ ! -e /tmp/sldev072_neg.json ]; then echo A5-negative-rc=$rc-OK; else exit 1; fi | [A5c] rc=0，1.9s，首行：[screen] 拒绝起跑（fail-closed）：RuntimeError: frozen_m=728 != 冻结值 729 | 虚拟团队/流转/_queue/outbox/SL-DEV-072.2/evidence/A5c.txt | 1798823310 | 508 | 80aebdcae3d0f3e51cd40156362202db |
| E14 | head -1 '虚拟团队/流转/_queue/outbox/SL-DEV-072.2/交付-SL-DEV-072-C2-dzjy_inst_net_30d-IS检验执行-开发.md' | [A6] rc=0，0.0s，首行：# 交付：SL-DEV-072 · C2-dzjy_inst_net_30d-IS检验执行-开发 | 虚拟团队/流转/_queue/outbox/SL-DEV-072.2/evidence/A6.txt | 1798823310 | 226 | ee5ff166fd5b7aca09b6c187de650771 |
| E15 | .venv/bin/python -c "import pathlib; t=pathlib.Path('虚拟团队/流转/_queue/outbox/SL-DEV-072.2/patch-SL-DEV-072-C2-dzjy_inst_net_30d-IS检验执行.patch').read_text(encoding='utf-8'); ps=[l[6:] for l in t.splitlines() if l.startswith('+++ b/')]; exp=['src/factors/c2_dzjy_inst.py','scripts/sldev072_c2_screen.py','tests/test_sldev072_c2.py']; print('patch-paths=',ps); assert ps==exp, ps; print('R1-OK')" | [R1] rc=0，0.0s，首行：patch-paths= ['src/factors/c2_dzjy_inst.py', 'scripts/sldev072_c2_screen.py', 'tests/test_sldev072_c2.py'] | 虚拟团队/流转/_queue/outbox/SL-DEV-072.2/evidence/R1.txt | 1798823310 | 561 | 0acb75b385ec2741bfc2ac2cbbc87e29 |
| E16 | .venv/bin/python -c "import csv,pathlib,subprocess; root=pathlib.Path('data/sldev072'); exp={'calibration.json','probe.json','probes.json','c2_screen.json','c2_screen_run2.json','c2_cells.csv','c2_cells_run2.csv','c2_report.md','c2_report_run2.md'}; fs={p.name for p in root.iterdir() if p.is_file()}; print('data-files=',sorted(fs)); assert fs==exp, sorted(fs); assert subprocess.run(['git','ls-files','data/sldev072'],capture_output=True,text=True).stdout.strip()==''; h=(root/'c2_report.md').read_text(encoding='utf-8'); assert '剔除组合层 84' in h and 'G4 / G7 诊断' in h and 'OOS 标注' in h and 'decay' in h.lower(); rows=list(csv.DictReader(open(root/'c2_cells.csv',encoding='utf-8'))); assert len(rows)==1 and 'decay_h1_ic' in rows[0] and rows[0]['passed']=='False' and rows[0]['alpha_sensitivity_ex84']=='7.751937984496124e-05'; print('R2-OK', len(rows))" | [R2] rc=0，0.1s，首行：data-files= ['c2_cells.csv', 'c2_cells_run2.csv', 'c2_report.md', 'c2_report_run2.md', 'c2_screen.json', 'c2_screen_run2 | 虚拟团队/流转/_queue/outbox/SL-DEV-072.2/evidence/R2.txt | 1798823310 | 1095 | 8e4a692700a1da6c3c1611288b0260a5 |
| E17 | .venv/bin/python -c "import json; j=json.load(open('data/sldev072/c2_screen.json',encoding='utf-8')); d=j['decay_curve']; assert d['horizons']==[1,3,5,10,20] and len(d['curve'])==5; assert d['validity_periods']>=186 and d['validity_pending']==False; assert d['oos_annotation']['consumed_r3_count']==False; assert j['passed']==False and j['rejected']==True and j['bonferroni_pass']==False; assert j['m']==729 and j['m_cum']==728 and j['alpha_sensitivity_ex84']==7.751937984496124e-05; print('R3-OK', d['validity_periods'], sorted(d['oos_annotation'].keys()))" | [R3] rc=0，0.1s，首行：R3-OK 493 ['consumed_r3_count', 'note'] | 虚拟团队/流转/_queue/outbox/SL-DEV-072.2/evidence/R3.txt | 1798823310 | 636 | ca1b9ffe92b2d30aec101e1c0ffb63f1 |
| E18 | tmp=$(mktemp -d); git archive HEAD │ tar -x -C "$tmp"; cp '虚拟团队/流转/_queue/outbox/SL-DEV-072.2/patch-SL-DEV-072-C2-dzjy_inst_net_30d-IS检验执行.patch' "$tmp/patch.patch"; (cd "$tmp" && git apply --check patch.patch) && echo A7-apply-check-OK; rc=$?; rm -rf "$tmp"; exit $rc | [A7] rc=0，2.2s，首行：A7-apply-check-OK | 虚拟团队/流转/_queue/outbox/SL-DEV-072.2/evidence/A7.txt | 1798823313 | 344 | 5b7551d10099af414768c10753a56793 |

