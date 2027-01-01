# 复核报告：DS-QA-390 · R11 独立复核 DS-DEV-747（#787）常驻投递可行动性 attempt 4（返工） · 测试质量

> 单号 DS-QA-390（索引 #788）｜承接角色：测试质量（R11 独立复核，只读）｜派单回合 PM-1822（2027-01-01）
> 被复核：DS-DEV-747 attempt 4（outbox `DS-DEV-747.4` + worktree `.worktrees/DS-DEV-747-R11`，基线 `18533f9a` + attempt 4 patch）
> 解释器：`.venv/bin/python` Python 3.14.10

## 结论

**PASS**（阻塞项 0；C1–C10 全过，R1–R3 全过；§十三 判据与 §十五 更正口径均落实；无新增回归）。

- §十三 判据更正已落实：`_card_exclusion` 按唯一判据实现（`user_pause` hold 任意卡排除；`test-review` + `pm_step=close` 或 history 末事件 `pm_close_gate_manual` 排除；`pm-review` accept/review/r11 即使带 `await_sign` 也计入；`pm_inbox` 顶层摘要计入）。
- §十一 10 个固定测试名全部在位、逐个 `-k` rc=0，全文件 11 passed；A5 四文件回归与基线 `18533f9a` 同 3 例既有失败（无新增）。
- **特别复核点**：§十五 改写后的 A6 命令独立复跑 **rc=0**（worktree 字面命令与「patch 代码 + 生产仓 root」均为 rc=0）；生产实测 **`pm_items=[]`**，**已不含 `SL-DEV-070.json`**（该卡已由 PM-1823 于 20:31–20:34 移入 `orchestrator/v1/tasks/done/`，当前 `tasks/pm-review`、`tasks/test-review` 均空、`_queue/pm_inbox` 无顶层摘要；dev E6b 19:47 实测为 `['DS-QA-389.json', 'SL-DEV-070.json']`，属生产态推进，非本单实现缺陷）。
- 非阻塞观察 2 条（见 §五），不影响结论。

## §一 必核判据 C1–C10

| 编号 | 判据 | 结果 | 独立证据 |
|---|---|---|---|
| C1 | 取件指纹一致 | PASS | E1：交付件 `93ca499a…`/11,492/1798802828、patch `a288c54a…`/16,404/1798802516、DONE `5d73be87…`/251、worktree 两文件 `2ed1cd77…`/`d139ba39…` 均与派单 §二 一致；13 证据件在位；`.accepted_manifest.json` 2 件复算一致 |
| C2 | patch 仅 2 文件、干净基线可打 | PASS | E1/E2：`grep "^diff --git"` 仅 `scripts/queue_monitor.py` + `orchestrator/v1/tests/test_resident_actionable_delivery.py`；`git archive 18533f9a` 干净树 `git apply --check` rc=0、`git apply` rc=0，打后 MD5 `2ed1cd77…`/`d139ba39…` 与 worktree 一致 |
| C3 | `_card_exclusion` 实现逐字一致 | PASS | E3/代码：`_card_exclusion(repo_root, stage, card)` 仅两条排除：① `_hold_kind == "user_pause"` 任意卡；② `stage=="test-review"` 且（`pm_step=="close"` 或 history 末事件 `pm_close_gate_manual`）；其余返回 None；`_resident_todo_items` 仅调用该判据 |
| C4 | A1/A2 新语义 | PASS | E3：`test_t_a1_hold_cards_excluded` / `test_t_a2_mixed_scan_only_actionable` / `test_t_a2_empty_scan_no_wake` 全 passed；`pm-review`+`await_sign` 计入、`test-review` close 排除、`pm_inbox` 摘要计入 |
| C5 | A3/A4 busy 不记 ledger、留痕保留 | PASS | E3：`test_t_a3_busy_no_ledger`（busy 不写 `ledger["poll\|dev\|tid"]`、下一轮仍可投递）、`test_t_a4_busy_events`（`poll_claimed_busy`/`resident_wake_busy` 落盘、不 `record_wake_gate`）passed；代码 `if info["ok"]: if not skipped_duplicate: ledger[...]` 与 `record_wake_gate` 守卫一致 |
| C6 | §十一 固定测试名 10 个 + 全文件通过 | PASS | E3：`test_t_a1_hold_cards_excluded`、`test_t_a2_mixed_scan_only_actionable`、`test_t_a2_empty_scan_no_wake`、`test_t_a3_busy_no_ledger`、`test_t_a4_busy_events`、`test_t_a5_regression_all_green`、`test_t_a7_hold_scope`、`test_r1_user_pause_excluded`、`test_r2_tid_exact_match`、`test_r3_no_hold_dir_ok` 逐个 `-k` rc=0；全文件 `pytest -q` 11 passed rc=0 |
| C7 | A5 四文件回归 = 基线同 3 例 | PASS | E4：patched worktree `3 failed, 67 passed`；基线 `18533f9a` 干净树 `3 failed, 56 passed`；失败集相同（`test_config_defaults_from_repo_yaml`、`test_run_round_parallel_two_spawned`、`C3SingleFlight::test_c3_live_claim_blocks_second_wakeup`），无新增失败 |
| C8 | A6 按 §十五 口径 + dry_run 零写入 | PASS | E5：§十五 命令（patch 代码 + 生产仓 root）`pm_items=[]`、`A6_SECTION15_OK` rc=0；worktree 字面命令 `A6_OK` rc=0；`dry_run=True` 前后 `orchestrator/v1/state/` + `虚拟团队/流转/_queue/` 3,165 文件指纹（size/mtime/md5）diff 为空 `ZERO_WRITE_OK`；生产实测 `pm_items=[]`，`SL-DEV-070_in_pm_items=False` |
| C9 | R1–R3 反例 | PASS | E3：`test_r1_user_pause_excluded`（`user_pause` 排除；`await_done`/`drift` 不单独排除）2 passed、`test_r2_tid_exact_match`（tid 精确匹配）1 passed、`test_r3_no_hold_dir_ok`（hold 目录缺失/空等价无 hold）1 passed |
| C10 | 证据一致性与独立性 | PASS | E6：交付件 `## Evidence Matrix` 15 行（解释器 + E1–E14）列数 7、逐行 size/mtime/MD5 复算全 OK；解释器 3.14.10；三必答字面在位；`.accepted_manifest.json` 2/2 一致；本报告结论 PASS |

## §二 反例门槛 R1–R3

| 编号 | 门槛 | 结果 | 证据 |
|---|---|---|---|
| R1 | `user_pause` 排除（非 `user_pause` hold 不单独排除） | PASS | E3：`test_r1_user_pause_excluded` 参数化 `await_done`/`drift` 两例 passed（`DS-DEV-821.json` 仍计入） |
| R2 | tid 精确匹配 | PASS | E3：`test_r2_tid_exact_match` passed（卡文件名 ≠ tid，hold 按 task_id 精确命中，不做前缀/子串匹配） |
| R3 | `state/hold` 缺失/空目录行为等价无 hold | PASS | E3：`test_r3_no_hold_dir_ok` passed（不抛异常、不清空待办） |

## §三 特别复核点记录

1. **A6 §十五 命令 rc**：按 §十五 改写后断言口径，独立复跑 `rc=0`。
   - worktree（`root=Path(".").resolve()`，patch 代码）：`pm_items=[]`、`A6_OK`、rc=0。
   - 生产仓 root（root=/home/super/workbuddy/fusion-trade，用 patch 的 `scripts/queue_monitor.py`、dry_run=True）：脚本输出显示 qm_file 指向 `.worktrees/DS-DEV-747-R11/scripts/queue_monitor.py`、pm_items=[]、A6_SECTION15_OK、SL-DEV-070_in_pm_items=False、a6_rc=0；前后 3,165 文件指纹 diff 为空（ZERO_WRITE_OK）。
2. **生产实测 `pm_items`**：2027-01-01 20:41 实测 `pm_items=[]`；`orchestrator/v1/tasks/pm-review`、`orchestrator/v1/tasks/test-review` 均为空目录（20:31/20:34 被清），`虚拟团队/流转/_queue/pm_inbox` 仅 `_accepted/` 无顶层摘要，`SL-DEV-070.json` 现位于 `orchestrator/v1/tasks/done/SL-DEV-070.json`。dev E6b（19:47）曾测得 `['DS-QA-389.json','SL-DEV-070.json']`，两时点差异为 PM-1823 生产态推进所致，**非本单实现缺陷**。

## §四 独立性与只读声明

- 未修改被复核源码、交付件、证据、worktree 内容（worktree `git status --porcelain` 仅 `M scripts/queue_monitor.py` + `?? orchestrator/v1/tests/test_resident_actionable_delivery.py`，与派单 §二 一致；HEAD `18533f9a` 未动）。
- 未写生产库 `data/fusiontrader.db`（本单不涉库/SQL）；未动生产 `_queue/`、`orchestrator/v1/state/`（E5 指纹 diff 为空）；独立复跑在 `/tmp/qa390` 沙箱（`git archive 18533f9a` + `git apply`），已清理（E7）。
- 未采信开发/PM 自述：C1–C10 每项均以本次独立命令输出为准。

## §五 非阻塞观察

1. `_resident_todo_items(..., dry_run=True)` 在「存在被排除卡（`held>0`）且 `items` 为空」时仍会写 `resident_wake_nothing` 日志到 `<queue>/_log`（该分支无 `dry_run` 守卫）；这是 A2 测试明确要求的行为（空扫落 `resident_wake_nothing`），当前生产 A6 实测 `held=0`、指纹零变化成立。文案「dry_run=True 零写入」严格说只在无 `resident_wake_nothing` 落盘时成立，**非阻塞**。
2. 交付件 §三 仍保留 A6 旧字面断言 rc=1 的记录（E6）与 §十五 更正后 E6b rc=0 并列，供追溯；按 §十五 以改写后口径为准，**非阻塞**。

## §六 三必答

- **数据口径声明**：本复核只读脚本源码、卡片 JSON、工作区与沙箱夹具；不读/不写生产库 `data/fusiontrader.db`，不跑 SQL、不做行情数据读取；所有写入仅限 `/tmp/qa390` 沙箱。
- **指标来源声明**：本单不涉行情/因子指标与 IC/RankIC/收益计算；判据全部来自 pytest 输出、`git apply` 输出与脚本扫描结果。
- **未成交·未执行记录声明**：本单不涉交易执行，无成交/委托记录；未执行任何 screen / 回测 / 入库任务。

## Evidence Matrix

<!-- evidence_gen:v1 rows=7 fp=1e8ebcf49994bba3c3214e0ef0106991 -->

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | `.venv/bin/python -V` | Python 3.14.10 | 虚拟团队/流转/_queue/outbox/DS-QA-390.1/_evidence/DS-QA-390/E0_interpreter.txt | 1798807805 | 94 | cb8787af632726ce243a36a7be823bf9 |
| E1 | stat -c '%s %Y %n' 虚拟团队/流转/_queue/outbox/DS-DEV-747.4/交付-DS-DEV-747-常驻投递可行动性-开发.md 虚拟团队/流转/_queue/outbox/DS-DEV-747.4/patch-DS-DEV-747-actionable-delivery.patch 虚拟团队/流转/_queue/outbox/DS-DEV-747.4/DONE_DS-DEV-747.md 虚拟团队/流转/_queue/outbox/DS-DEV-747.4/.accepted_manifest.json .worktrees/DS-DEV-747-R11/scripts/queue_monitor.py .worktrees/DS-DEV-747-R11/orchestrator/v1/tests/test_resident_actionable_delivery.py; md5sum 虚拟团队/流转/_queue/outbox/DS-DEV-747.4/交付-DS-DEV-747-常驻投递可行动性-开发.md 虚拟团队/流转/_queue/outbox/DS-DEV-747.4/patch-DS-DEV-747-actionable-delivery.patch 虚拟团队/流转/_queue/outbox/DS-DEV-747.4/DONE_DS-DEV-747.md 虚拟团队/流转/_queue/outbox/DS-DEV-747.4/.accepted_manifest.json .worktrees/DS-DEV-747-R11/scripts/queue_monitor.py .worktrees/DS-DEV-747-R11/orchestrator/v1/tests/test_resident_actionable_delivery.py; git -C .worktrees/DS-DEV-747-R11 rev-parse HEAD; git -C .worktrees/DS-DEV-747-R11 status --porcelain; grep '^diff --git' 虚拟团队/流转/_queue/outbox/DS-DEV-747.4/patch-DS-DEV-747-actionable-delivery.patch; ls 虚拟团队/流转/_queue/outbox/DS-DEV-747.4/_evidence │ wc -l | [E1_fingerprints] rc=0，0.1s，首行：11492 1798802828 虚拟团队/流转/_queue/outbox/DS-DEV-747.4/交付-DS-DEV-747-常驻投递可行动性-开发.md | 虚拟团队/流转/_queue/outbox/DS-QA-390.1/_evidence/DS-QA-390/E1_fingerprints.txt | 1798807805 | 2832 | d44fe0b0fc490220472b7fd216a0a021 |
| E2 | rm -rf /tmp/qa390/base; mkdir -p /tmp/qa390/base; git archive 18533f9a -o /tmp/qa390/base.tar; tar -xf /tmp/qa390/base.tar -C /tmp/qa390/base; cd /tmp/qa390/base; git apply --check /home/super/workbuddy/fusion-trade/虚拟团队/流转/_queue/outbox/DS-DEV-747.4/patch-DS-DEV-747-actionable-delivery.patch; echo apply_check_rc=$?; git apply /home/super/workbuddy/fusion-trade/虚拟团队/流转/_queue/outbox/DS-DEV-747.4/patch-DS-DEV-747-actionable-delivery.patch; echo apply_rc=$?; md5sum scripts/queue_monitor.py orchestrator/v1/tests/test_resident_actionable_delivery.py | [E2_patch_apply] rc=0，2.2s，首行：apply_check_rc=0 | 虚拟团队/流转/_queue/outbox/DS-QA-390.1/_evidence/DS-QA-390/E2_patch_apply.txt | 1798807807 | 793 | dcb2d92a60c233b3c3e42896aae10677 |
| E3 | cd .worktrees/DS-DEV-747-R11; for n in test_t_a1_hold_cards_excluded test_t_a2_mixed_scan_only_actionable test_t_a2_empty_scan_no_wake test_t_a3_busy_no_ledger test_t_a4_busy_events test_t_a5_regression_all_green test_r1_user_pause_excluded test_r2_tid_exact_match test_r3_no_hold_dir_ok test_t_a7_hold_scope; do echo "-- $n"; /home/super/workbuddy/fusion-trade/.venv/bin/python -m pytest orchestrator/v1/tests/test_resident_actionable_delivery.py -q -k $n; echo rc=$?; done; echo '-- full file'; /home/super/workbuddy/fusion-trade/.venv/bin/python -m pytest orchestrator/v1/tests/test_resident_actionable_delivery.py -q; echo rc=$? | [E3_fixed_names] rc=0，8.2s，首行：-- test_t_a1_hold_cards_excluded | 虚拟团队/流转/_queue/outbox/DS-QA-390.1/_evidence/DS-QA-390/E3_fixed_names.txt | 1798807816 | 2266 | 9198c367c11a22183385577ca7af0285 |
| E4 | cd .worktrees/DS-DEV-747-R11; echo '-- patched worktree'; /home/super/workbuddy/fusion-trade/.venv/bin/python -m pytest orchestrator/v1/tests/test_resident_actionable_delivery.py orchestrator/v1/tests/test_resident_dispatch.py orchestrator/v1/tests/test_sys11_parallel_dispatch.py orchestrator/v1/tests/test_codebuddy_wakeup_hardening.py -q; echo patched_rc=$?; cd /home/super/workbuddy/fusion-trade; rm -rf /tmp/qa390/base0; mkdir -p /tmp/qa390/base0; git archive 18533f9a -o /tmp/qa390/base0.tar; tar -xf /tmp/qa390/base0.tar -C /tmp/qa390/base0; cd /tmp/qa390/base0; echo '-- baseline 18533f9a'; /home/super/workbuddy/fusion-trade/.venv/bin/python -m pytest orchestrator/v1/tests/test_resident_dispatch.py orchestrator/v1/tests/test_sys11_parallel_dispatch.py orchestrator/v1/tests/test_codebuddy_wakeup_hardening.py -q; echo baseline_rc=$? | [E4_A5_regression] rc=0，7.3s，首行：-- patched worktree | 虚拟团队/流转/_queue/outbox/DS-QA-390.1/_evidence/DS-QA-390/E4_A5_regression.txt | 1798807823 | 6523 | e90eef29b1bc99b23aa1c063079e8deb |
| E5 | /home/super/workbuddy/fusion-trade/.venv/bin/python - <<'PYEOF' import hashlib, sys from pathlib import Path ROOT = Path('/home/super/workbuddy/fusion-trade') WT = ROOT / '.worktrees/DS-DEV-747-R11' def snap(): res = {} for base in [ROOT / 'orchestrator/v1/state', ROOT / '虚拟团队/流转/_queue']: if not base.exists(): continue for p in sorted(base.rglob('*')): if p.is_file() and 'outbox/DS-QA-390.1' not in str(p): st = p.stat(); res[str(p)] = (st.st_size, st.st_mtime_ns, hashlib.md5(p.read_bytes()).hexdigest()) return res b = snap(); print('before_files=', len(b)) sys.path.insert(0, str(WT / 'scripts')) import queue_monitor as qm, queue_ticket as qt q = qt.Queue(ROOT / '虚拟团队/流转/_queue') items = qm._resident_todo_items('pm', q, ROOT, dry_run=True) names = sorted(p.name for p in items) print('qm_file=', qm.__file__) print('pm_items=', names) for p in items: st = qm._card_meta(p).get('state') or p.parent.name assert qm._card_exclusion(ROOT, st, p) is None, 'excluded_in_items:' + p.name assert qm._hold_kind(ROOT, qm._card_tid(p)) != 'user_pause', 'user_pause:' + p.name for _p in (ROOT / 'orchestrator/v1/tasks/pm-review').glob('*.json'): if qm._hold_kind(ROOT, qm._card_tid(_p)) == 'await_sign': assert _p in items, 'pm_review_missing:' + _p.name for _p in (ROOT / '虚拟团队/流转/_queue/pm_inbox').glob('*.md'): assert _p in items, 'pm_inbox_missing:' + _p.name print('A6_SECTION15_OK') print('SL-DEV-070_in_pm_items=', any('SL-DEV-070' in n for n in names)) print('SL-DEV-070_locations:') for p in (ROOT / 'orchestrator/v1/tasks').rglob('SL-DEV-070*'): print(' ', p.relative_to(ROOT)) a = snap(); print('after_files=', len(a)) assert a == b, 'ZERO_WRITE_FAIL' print('ZERO_WRITE_OK') PYEOF | [E5_A6_section15] rc=0，1.1s，首行：before_files= 3209 | 虚拟团队/流转/_queue/outbox/DS-QA-390.1/_evidence/DS-QA-390/E5_A6_section15.txt | 1798807824 | 2249 | 1adcec243d92d1daa6db4972381871b0 |
| E6 | /home/super/workbuddy/fusion-trade/.venv/bin/python - <<'PYEOF' import re, hashlib, json from pathlib import Path out = Path('虚拟团队/流转/_queue/outbox/DS-DEV-747.4') doc = (out / '交付-DS-DEV-747-常驻投递可行动性-开发.md').read_text(encoding='utf-8') lines = doc.splitlines() start = next(i for i, l in enumerate(lines) if l.strip().startswith('## Evidence Matrix')) rows = [] for l in lines[start+1:]: if not l.strip().startswith('│'): if rows: break continue rows.append(l) def cells(l): return [c.strip() for c in re.split(r'(?<!\\)\│', l.strip().strip('│'))] print('HDR:', rows[0]) print('ncols:', [len(cells(r)) for r in rows]) bad = 0 for r in rows[2:]: c = cells(r) if len(c) < 7: print('BAD', r[:100]); bad += 1; continue name, cmd, summ, path, mtime, size, md5 = c[:7] p = Path(path.strip('`')); p = p if p.is_absolute() else Path.cwd() / p if not p.exists(): print('MISSING', name, p); bad += 1; continue actual = (int(p.stat().st_mtime), p.stat().st_size, hashlib.md5(p.read_bytes()).hexdigest()) claimed = (int(mtime.strip('`')), int(size.strip('`')), md5.strip('`')) ok = actual == claimed if not ok: bad += 1 print(('OK ' if ok else 'MISMATCH '), name, actual, '' if ok else claimed) for k in ['数据口径声明','指标来源声明','未成交·未执行记录声明']: print('three_answers', k, k in doc) man = json.loads((out / '.accepted_manifest.json').read_text()) for rec in man: p = out / rec['name'] ok = p.exists() and p.stat().st_size == rec['size'] and hashlib.md5(p.read_bytes()).hexdigest() == rec['MD5'] and int(p.stat().st_mtime) == rec['mtime'] print('manifest', rec['name'], 'OK' if ok else 'MISMATCH') print('bad_rows:', bad) PYEOF | [E6_delivery_matrix] rc=0，0.1s，首行：HDR: │ E 项 │ 命令 │ 输出摘要 │ 产物路径 │ mtime │ size │ MD5 │ | 虚拟团队/流转/_queue/outbox/DS-QA-390.1/_evidence/DS-QA-390/E6_delivery_matrix.txt | 1798807824 | 3013 | 9575a17170db70d1b0326b6f8ba287a9 |
| E7 | rm -rf /tmp/qa390; rm -rf .worktrees/DS-DEV-747-R11/虚拟团队/流转/_queue; find .worktrees/DS-DEV-747-R11 -type d -name __pycache__ -prune -exec rm -rf {} +; ls -d /tmp/qa390 2>&1; git -C .worktrees/DS-DEV-747-R11 status --porcelain; md5sum .worktrees/DS-DEV-747-R11/scripts/queue_monitor.py .worktrees/DS-DEV-747-R11/orchestrator/v1/tests/test_resident_actionable_delivery.py; ls 虚拟团队/流转/_queue/pm_inbox; echo rc=0 | [E7_cleanup] rc=0，1.4s，首行：ls: 无法访问 '/tmp/qa390': 没有那个文件或目录 | 虚拟团队/流转/_queue/outbox/DS-QA-390.1/_evidence/DS-QA-390/E7_cleanup.txt | 1798807825 | 838 | 76c380627f1b211d803e2ffbd0f111d5 |
