# 复核报告：SL-QA-170 · 独立复核 SL-DEV-071 · C-1 zb_cnt_30d IS 检验执行独立复核（SL-QA-170）· 测试质量（R11）

复核结论：FAIL（阻塞项 1：C12 交付件证据矩阵 1 行 MD5 不一致；C1–C11 全 PASS）
结论：FAIL（阻塞项 1：C12 交付件证据矩阵 1 行 MD5 不一致；C1–C11 全 PASS）

> **单号**：SL-QA-170（策略线 #5106，票 `SL-QA-170.1`，attempt=1）｜**承接角色**：测试/质量（QA，独立会话）｜**台账回合**：SL-502 派发
> **派单件**：`虚拟团队/流转/派单-SL-QA-170-独立复核-SL-DEV-071-C1-zb_cnt_30d-IS检验执行-测试质量.md`
> **被复核单**：SL-DEV-071（#5105，交付 `.1`，批次 `SL2-C1-01`）｜**粗评**：PASS
> **复核基线**：clean commit `cb3a4632` + patch（3 个新文件）独立 worktree `.worktrees/SL-QA-170`；patch 前向 `git apply` rc=0，3 文件与主仓 patched 文件一致
> **解释器**：`.venv/bin/python` Python 3.14.10（全部命令实测）
> **签署**：结案签字等守门人/PM（QA 不自行结案签字）

## 一、结论摘要

- **C1 校准先行**：worktree 跑 `sl1-regression` rc=0 `all_match=true`（3/3 例）；`calibrate` rc=0 `all_match=true`，夹具 `dedupe_ok/window_ok/no_event_excluded_ok/min_n_ok/direction_ok` 全 True；`tests/test_sldev071_c1.py` 8 passed（含全部负例）。
- **C2 IS 检验独立复跑**：worktree 内 `screen` 连续两次 rc=0，`passed=false / rejected=true`（0/1，不降门槛）；逐门 `G1=False G2=True G3=False G4=None(诊断) G5/G6/G7=True`；`metrics` |IC|=0.012807、ICIR_ann=0.934316、t_eff=1.312041、p_bonf=0.189506 与交付件一致；两次产物 CSV/JSON/MD5 全同（确定性）。
- **C3–C5**：预注册件/名册唯一 1 格 `zb_cnt_30d`、无追加/无翻向；m=643+84+1=728、`alpha_bonf=6.868131868e-5`、154 对照列 m=644/α'=7.763975155e-5 并列且主判以 728 为准；`probe` 11 锚点 `mismatches=0`、五项规则全 True，无前视。
- **C6–C8**：负例与 fail-closed 独立实测（篡改 `--frozen-m=727` rc=2、缺参数 rc=2、无产物落盘）；红线 R1–R6 全部 PASS；`probes` 三项 `pass=True`。
- **C9–C12**：三必答字面齐全；交付 Matrix 15 行（解释器+E1–E15）逐行 size/MD5 复算一致；patch 仅 3 个新文件、冻结件/账本 MD5 未改、`data/` 不入 git；DONE 由 seal 生成。

## 二、C1–C12 逐条复核

| # | 必核项 | 结论 | 证据（命令/rc/输出摘录/产物 MD5） |
|---|---|---|---|
| C1 | 校准先行独立复跑 | PASS | E2：`sl1-regression` rc=0 all_match=true；`calibrate` rc=0 all_match=true 夹具全 True；pytest `tests/test_sldev071_c1.py` 8 passed rc=0 |
| C2 | IS 检验独立复跑与结论一致 | PASS | E3：两次 `screen` rc=0，run1/run2 三件 MD5 同（`c1_screen.json` 2ccee40b、`c1_cells.csv` 9e225766、`c1_report.md` 9f1439bd）；`passed=false rejected=true`；门/指标全吻合 |
| C3 | 预注册边界冻结核验 | PASS | E4：名册 rows=1（`zb_cnt_30d`，cells=1，H=5，flip_allowed=false），预注册冻结 MD5 d3b513b7、名册 495859f5；无 C-1b/C-2 第二格 |
| C4 | 多重检验分母与 154 披露 | PASS | E4：m_cum=643 + 84 + 1 = 728；alpha_bonf=6.868131868e-5、α'=7.763975155e-5；E6：篡改/缺参 fail-closed rc=2 无产物；E3 报告含 m=728/m=644/z=3.9808/3.9516 双列 |
| C5 | 因子构造正确性抽核 | PASS | E5：`probe` anchors_checked=11，`mismatches=0`，dedupe/window/no_event/min_n/direction 规则全 True；边界锚 `event_at_rb_minus_30=false, event_at_rb=true`；E3 数据装载 rows=3,189,586 dates=620 signal_dates=493 zhaaban_events=13,877 |
| C6 | 负例与 fail-closed | PASS | E2 测试 8 例含去重/窗口/空截面/不足 MIN_N/翻向拒跑；E6 篡改 `-frozen-m=727` 与缺参均 rc=2 且不落产物 |
| C7 | 红线 R1–R6 | PASS | E7：源码写 SQL 0 处、只读 URI `mode=ro&immutable=1` 在位、无 `oos_` 输出、`base_factor` 口径沿用、patch 仅 3 新增文件、冻结件/账本 MD5 未变、`data/` git-ignore |
| C8 | 口径沿用 069.4 探针 | PASS | E5：`probes` pass=True，`pit-probe/adj-probe/align-a4` 三项均 pass=True rc=0 |
| C9 | 数据口径声明 | PASS | E8：交付件含字面「数据口径声明」；复核仅只读 URI、按日期范围查询、未写生产库/未改 `data/` 原产物（MD5 未变） |
| C10 | 指标来源声明 | PASS | E8：交付件含字面「指标来源声明」；E3 独立复跑指标与交付一致，来源为独立 screen 产物 |
| C11 | 未成交·未执行记录声明 | PASS | E8：交付件含字面「未成交·未执行记录声明」；未翻向/未加格/未做 OOS/未耗 R3；组合层 84 仅为分母补计；`data/sldev071/` 不入 git（E7） |
| C12 | 交付件形式与完整性 | **FAIL** | E8：`## Evidence Matrix` 标题精确、七列首列 `E 项`、16 行（解释器+E1–E15）；三必答字面齐全；DONE MD5 3c03210f；账本未提前写回；**但 E3 行 `evidence/A1c.txt` MD5 复算不一致**：矩阵记 `d2fa9fe56248a0f39e87f823968015ce`（mtime 1798810445/21:34:05，size 191），磁盘实测 `0009acb81083b573a2f1ba6a4a9e3f32`（mtime 1798811021/21:43:41，size 191）。其余 15 行 size/MD5 全对 |

## 三、阻塞项与观察

**阻塞项（1 条，导致 FAIL）**：交付件 Evidence Matrix 第 E3 行（`虚拟团队/流转/_queue/outbox/SL-DEV-071.1/evidence/A1c.txt`）与磁盘实物 MD5 不一致（矩阵 `d2fa9fe5…`，实测 `0009acb8…`，size 同为 191B）。该文件 mtime 21:43:41 晚于交付件 mtime 21:38:34，且内容 `8 passed in 2.03s` 与矩阵摘要记录的 `2.6s` 不同——系交付后该证据件被覆写（推测为粗评亲跑 21:39–21:46 复跑了验收命令清单、其 `artifact` 路径回写同一 outbox 证据路径，动态耗时字符串变化使 MD5 改变）。实质结果不受影响（8 passed 可独立复现），但证据链与矩阵不一致，按 fail-closed C12 判 FAIL；QA 不代改交付件，请开发/守门人重生成 Evidence Matrix 或恢复原始 A1c.txt 后重投。

**非阻断观察**：

1. 生产 `data/sldev071/` 已有 dev 自跑产物（`calibration.json`、`probes.json`、`zb_probe.json`、`c1_report.md`、`c1_screen.json`、`c1_cells.csv` 及 `run2` 副本），复核全程只读，未覆盖；复核独立产物仅落 worktree 与 outbox `_evidence/SL-QA-170/`。
2. `m_cum` 写回（643 → 本次更新）按流程属结案后动作，不要求本单交付前写回；本报告只核当前值 643 与分母复算一致。

## 四、独立复跑清单（证据见 `_evidence/SL-QA-170/`）

- `sl1-regression`、`calibrate`、`pytest tests/test_sldev071_c1.py`（E2）
- `screen` 独立两跑（run1/run2，各 96s，产物在 `_evidence/SL-QA-170/run1|run2/`，E3）
- `probe`、`probes`（E5）
- fail-closed 负例两次（E6）
- 红线/形式核验（E7/E8）

## 五、R11 独立性声明

本复核由测试/质量独立会话执行，只读复核；未改动被复核源码/交付件/patch/证据，未写生产库、生产 `_queue/`（除本单 outbox/票）与 `orchestrator/v1/state/`，未跑 OOS、未耗试验格/R3；结论基于独立实测，不采信开发/PM 自述。

## Evidence Matrix

<!-- evidence_gen:v1 rows=8 fp=cd94f61b7bc0d1795c5aa2140e82b936 -->

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | .venv/bin/python -V | Python 3.14.10（rc=0） | 虚拟团队/流转/_queue/outbox/SL-QA-170.1/_evidence/SL-QA-170/E0_interpreter.txt | 1798811745 | 42 | b5289f2a2e2fb45b89ffbd7079b0c91a |
| E1 | .venv/bin/python - <<'P' import hashlib exp={ '虚拟团队/流转/_queue/outbox/SL-DEV-071.1/交付-SL-DEV-071-C1-zb_cnt_30d-IS检验执行-开发.md':'5598ad29a12facdfffa0f72b7fc4b519', '虚拟团队/流转/_queue/outbox/SL-DEV-071.1/patch-SL-DEV-071-C1-zb_cnt_30d-IS检验执行.patch':'4de0b30c4ce7a27242c0d33eb1270195', '虚拟团队/流转/_queue/outbox/SL-DEV-071.1/DONE_SL-DEV-071.md':'3c03210fd0e9f446a6cdcd3678e22c9f', '虚拟团队/流转/预注册-C1-zb_cnt_30d冻结-守门人.md':'d3b513b7e01930a34c26dfc67d44bc39', '虚拟团队/流转/附件-C1-zb_cnt_30d预注册名册-守门人.json':'495859f555184501cedfc76ae306d908', 'data/trials_ledger.json':'8d92a57f9b92ae3a32f86b1cc101c844', 'data/sldev071/calibration.json':'93d4101b7dd3e4884a39607f579ed122', 'data/sldev071/probes.json':'59c511e9dd87e75b780c59fe01432f34', 'data/sldev071/zb_probe.json':'a572b5112aad477d18cad91410c8157a', 'data/sldev071/c1_report.md':'9f1439bd3e87358f264a120aeb106881', '.worktrees/SL-QA-170/src/factors/c1_zhaaban.py':'', '.worktrees/SL-QA-170/scripts/sldev071_c1_screen.py':'', '.worktrees/SL-QA-170/tests/test_sldev071_c1.py':'', } for p,m in exp.items(): b=open(p,'rb').read(); got=hashlib.md5(b).hexdigest() print(p, len(b), got) if m: assert got==m, (p, got, m) print('C1_FINGERPRINT_OK') P | [E1_fingerprints] rc=0，0.1s，首行：虚拟团队/流转/_queue/outbox/SL-DEV-071.1/交付-SL-DEV-071-C1-zb_cnt_30d-IS检验执行-开发.md 14403 5598ad29a12facdfffa0f72b7fc4b519 | 虚拟团队/流转/_queue/outbox/SL-QA-170.1/_evidence/SL-QA-170/E1_fingerprints.txt | 1798811730 | 2552 | 9e6f222ff2f8d2da0d22b7ded145e8f6 |
| E2 | set -e cd /home/super/workbuddy/fusion-trade/.worktrees/SL-QA-170 .venv/bin/python scripts/sldev069_panel_screen.py sl1-regression .venv/bin/python scripts/sldev071_c1_screen.py calibrate --json-out /tmp/qa170_cal.json .venv/bin/python -m pytest tests/test_sldev071_c1.py -q grep -n 'def test_' tests/test_sldev071_c1.py P=/tmp/qa170_cal.json /home/super/workbuddy/fusion-trade/.venv/bin/python - <<'P' import json c=json.load(open('/tmp/qa170_cal.json')) for k in ['all_match','dedupe_ok','window_ok','no_event_excluded_ok','min_n_ok','direction_ok','direction','positive_equivalent','flip_allowed']: print(k,'=',c.get(k)) assert c['all_match'] and c['dedupe_ok'] and c['window_ok'] and c['no_event_excluded_ok'] and c['min_n_ok'] and c['direction_ok'] assert c['flip_allowed'] is False and c['sl1_regression']['all_match'] print('C1_CALIBRATE_OK') P | [E2_calibrate_tests] rc=0，6.9s，首行：{ | 虚拟团队/流转/_queue/outbox/SL-QA-170.1/_evidence/SL-QA-170/E2_calibrate_tests.txt | 1798811737 | 3537 | 1e087dd92ffe33b4a7d6811f599b6b3f |
| E3 | .venv/bin/python - <<'P' import json, hashlib, math base='虚拟团队/流转/_queue/outbox/SL-QA-170.1/_evidence/SL-QA-170' r1=json.load(open(base+'/run1/c1_screen.json')); r2=json.load(open(base+'/run2/c1_screen.json')) assert r1==r2 for f in ['c1_screen.json','c1_cells.csv','c1_report.md']: h1=hashlib.md5(open(base+'/run1/'+f,'rb').read()).hexdigest() h2=hashlib.md5(open(base+'/run2/'+f,'rb').read()).hexdigest() print(f,h1,h2); assert h1==h2 print('passed',r1['passed'],'rejected',r1['rejected']) assert r1['passed'] is False and r1['rejected'] is True print('gates',r1['gates']) assert r1['gates']=={'G1':False,'G2':True,'G3':False,'G4':None,'G5':True,'G6':True,'G7':True} m=r1['metrics']; print('metrics',{k:m[k] for k in ['ic','icir_ann','t_eff','p_bonf']}) assert abs(m['ic']-0.012806512041091046)<1e-9 and abs(m['icir_ann']-0.9343161447613885)<1e-6 assert abs(m['t_eff']-1.312041)<1e-5 and abs(m['p_bonf']-0.189506)<1e-5 assert abs(r1['alpha_bonf']-6.868131868131868e-05)<1e-15 and abs(r1['alpha_sensitivity_ex84']-7.763975155279503e-05)<1e-15 txt=open(base+'/run1/c1_report.md').read() for s in ['m=728','m=644','3.9808','3.9516','sensitivity_downgrade=false','Holm / BH']: assert s in txt, s print('C2_SCREEN_OK') P | [E3_screen] rc=0，0.1s，首行：c1_screen.json 2ccee40b2105a7fef54f1aac083614be 2ccee40b2105a7fef54f1aac083614be | 虚拟团队/流转/_queue/outbox/SL-QA-170.1/_evidence/SL-QA-170/E3_screen.txt | 1798811737 | 1784 | cafd9806ac162cfe96355a3dd7b326f7 |
| E4 | .venv/bin/python - <<'P' import json led=json.load(open('data/trials_ledger.json')) m_cum=led['r6_ledger']['trial_cells']; print('m_cum=',m_cum); assert m_cum==643 ro=json.load(open('虚拟团队/流转/附件-C1-zb_cnt_30d预注册名册-守门人.json')) assert ro['batch']=='SL2-C1-01' and len(ro['rows'])==1 and ro['rows'][0]['id']=='zb_cnt_30d' assert ro['rows'][0]['cells']==1 and ro['rows'][0]['horizon']==5 and ro['rows'][0]['flip_allowed'] is False assert ro['totals']=={'factor_cells':1,'combo_layer_cells_backfill':84,'m_batch':85,'m_cum':643,'m':728,'alpha_bonf':6.868131868131868e-05,'alpha_sensitivity_ex84':7.763975155279503e-05} m=643+84+1; assert m==728 alpha=0.05/728; print('alpha_bonf=',alpha); assert abs(alpha-6.868131868131868e-05)<1e-15 alpha2=0.05/644; print('alpha_sens=',alpha2); assert abs(alpha2-7.763975155279503e-05)<1e-15 doc=open('虚拟团队/流转/预注册-C1-zb_cnt_30d冻结-守门人.md').read() for s in ['zb_cnt_30d','[rb-29, rb]','MIN_N=30','negative','flip_allowed','不并入本批']: assert s in doc, s print('C3_C4_FREEZE_LEDGER_OK') P | [E4_freeze_ledger] rc=0，0.1s，首行：m_cum= 643 | 虚拟团队/流转/_queue/outbox/SL-QA-170.1/_evidence/SL-QA-170/E4_freeze_ledger.txt | 1798811737 | 1226 | 64dce66df90221ef589ed5112cf4739e |
| E5 | .venv/bin/python - <<'P' import json base='虚拟团队/流转/_queue/outbox/SL-QA-170.1/_evidence/SL-QA-170' p=json.load(open(base+'/probe_qa.json')); print('probe', json.dumps(p, ensure_ascii=False)[:500]) assert p.get('mismatches')==0 and all(p.get('rules',{}).values()) pr=json.load(open(base+'/probes_qa.json')); print('probes pass=',pr.get('pass'), json.dumps(pr, ensure_ascii=False)[:400]) assert pr.get('pass') is True print('C5_C8_PROBE_OK') P | [E5_probe_probes] rc=0，0.1s，首行：probe {"anchors_checked": 11, "batch": "SL2-C1-01", "boundary": {"anchor": "2024-11-06", "count_equals_ref": true, "even | 虚拟团队/流转/_queue/outbox/SL-QA-170.1/_evidence/SL-QA-170/E5_probe_probes.txt | 1798811738 | 1431 | 96bb0840c59df52e8771b69106d2d342 |
| E6 | cd /home/super/workbuddy/fusion-trade/.worktrees/SL-QA-170 set +e rm -f /tmp/qa170_neg.json /tmp/qa170_neg.csv /tmp/qa170_neg.md .venv/bin/python scripts/sldev071_c1_screen.py screen --frozen-batch SL2-C1-01 --frozen-m-cum 643 --frozen-combo-cells 84 --frozen-factor-cells 1 --frozen-m 727 --json-out /tmp/qa170_neg.json --csv-out /tmp/qa170_neg.csv --md-out /tmp/qa170_neg.md r1=$?; echo tampered_rc=$r1 .venv/bin/python scripts/sldev071_c1_screen.py screen --frozen-batch SL2-C1-01 --frozen-m 728 --json-out /tmp/qa170_neg.json --csv-out /tmp/qa170_neg.csv --md-out /tmp/qa170_neg.md r2=$?; echo missing_rc=$r2 ls /tmp/qa170_neg.json 2>/dev/null && bad=1 ││ bad=0 [ "$r1" -ne 0 ] && [ "$r2" -ne 0 ] && [ "$bad" -eq 0 ] && echo C4_FAIL_CLOSED_OK exit $(( r1==0 ││ r2==0 ││ bad!=0 )) | [E6_fail_closed] rc=0，4.6s，首行：[screen] 拒绝起跑（fail-closed）：RuntimeError: --frozen-m=727 != 冻结值 728 | 虚拟团队/流转/_queue/outbox/SL-QA-170.1/_evidence/SL-QA-170/E6_fail_closed.txt | 1798811742 | 1045 | fcaa473ab4c1d391346806ec834a71db |
| E7 | .venv/bin/python - <<'P' import re, pathlib, subprocess fs=['.worktrees/SL-QA-170/src/factors/c1_zhaaban.py','.worktrees/SL-QA-170/scripts/sldev071_c1_screen.py'] pat=re.compile(r'(INSERT\s+INTO│UPDATE\s+\w+\s+SET│DELETE\s+FROM│DROP\s+TABLE│ALTER\s+TABLE)',re.I) bad=[(f,i+1) for f in fs for i,l in enumerate(pathlib.Path(f).read_text(encoding='utf-8').splitlines(),1) if pat.search(l) and not l.lstrip().startswith('#')] assert not bad, bad src=pathlib.Path('.worktrees/SL-QA-170/scripts/sldev071_c1_screen.py').read_text() print('ro_uri=', 'mode=ro&immutable=1' in src) assert 'mode=ro&immutable=1' in src print('no_write_sql OK; oos refs:', len(re.findall(r'\boos_', src))) assert 'oos_' not in src print('base_factor refs:', src.count('base_factor')) patch=pathlib.Path('虚拟团队/流转/_queue/outbox/SL-DEV-071.1/patch-SL-DEV-071-C1-zb_cnt_30d-IS检验执行.patch').read_text() heads=re.findall(r'^diff --git a/(\S+)', patch, re.M); print('patch files', heads) assert heads==['src/factors/c1_zhaaban.py','scripts/sldev071_c1_screen.py','tests/test_sldev071_c1.py'] assert all(h.startswith('new file mode') for h in re.findall(r'new file mode \d+', patch)) and patch.count('new file mode')==3 gi=subprocess.run(['git','check-ignore','-q','data/sldev071/c1_report.md']) print('data_ignored_rc=', gi.returncode); assert gi.returncode==0 print('C7_REDLINES_OK') P | [E7_redlines] rc=0，0.1s，首行：ro_uri= True | 虚拟团队/流转/_queue/outbox/SL-QA-170.1/_evidence/SL-QA-170/E7_redlines.txt | 1798811742 | 1607 | 8c164473a92607986d3b871180ff4dcd |
| E8 | .venv/bin/python - <<'P' import re, hashlib d='虚拟团队/流转/_queue/outbox/SL-DEV-071.1/交付-SL-DEV-071-C1-zb_cnt_30d-IS检验执行-开发.md' t=open(d).read() assert '数据口径声明' in t and '指标来源声明' in t and '未成交·未执行记录声明' in t assert '# 交付：SL-DEV-071' in t and t.count('## Evidence Matrix')==1 n=0; bad=[] for l in t.splitlines(): if re.match(r'^\│\s*(E\d+│解释器)\s*\│', l): c=[x.strip() for x in l.strip('│').split('│')] path=c[3].strip('`'); size=int(c[5]); md5=c[6].strip('`') b=open(path,'rb').read(); got=hashlib.md5(b).hexdigest() ok=(len(b)==size and got==md5) print(c[0], path, len(b), got, 'OK' if ok else 'MISMATCH') if not ok: bad.append((c[0],path,md5,got)) n+=1 print('matrix_rows=',n); print('mismatch_count=',len(bad), bad) assert n==16, n if bad: print('C12_MATRIX_MISMATCH_FAIL') else: print('C12_MATRIX_OK') P | [E8_delivery_matrix] rc=0，0.1s，首行：解释器 虚拟团队/流转/_queue/outbox/SL-DEV-071.1/evidence/env.txt 15 b701ed1bd823fffa52594f323a9e488e OK | 虚拟团队/流转/_queue/outbox/SL-QA-170.1/_evidence/SL-QA-170/E8_delivery_matrix.txt | 1798811742 | 2919 | 093250475ab27699fba21218efa1430c |

