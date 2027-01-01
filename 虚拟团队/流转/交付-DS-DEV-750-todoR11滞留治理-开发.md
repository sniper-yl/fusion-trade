# 交付：DS-DEV-750-todoR11滞留治理-开发

> **单号**：DS-DEV-750（#792）｜**承接角色**：dev｜**attempt**：2
> **任务性质**：运行时状态治理 + 存量清扫工具 + 沙箱单测
> **完成状态**：实现与清扫完成，6 条阻塞判据（A1–A3 + R1–R3）自检通过；10/10 单测全绿。

## 一、实现摘要

1. **结案即清理**（`orchestrator/v1/orchestrator.py`）：
   - 新增常量 TERMINAL_STATES = done / archive / rejected。
   - `move_task()` 在任务卡迁入终态后调用新增 `cleanup_todo_r11(task_id)`：把 state/todo/R11_{tid}.md 及 R 变体 R11_{tid}R.md 移入 state/todo/_done/（目录不存在则创建），不直接删除；同名已存在时加时间戳后缀，不覆盖；幂等（无对应 todo 时零动作）；每次移动记 log_event event=todo_r11_cleaned。
   - 落点在 `move_task()` 统一收尾（含 sign close 成功路径 writeback done 之后及 archive/rejected/sync 映射路径），不影响非终态迁移。
2. **存量扫描/清扫工具**（新增 `scripts/todo_stale_scan.py`）：
   - 默认只读报告：逐个 `state/todo/R11_*.md` 比对 `orchestrator/v1/tasks/<state>/` 任务卡，输出 STALE_DS / STALE_SL / LIVE 三段（含每项 tid 与卡状态），末行汇总 total=… stale_ds=… stale_sl=… live=…；rc=0。
   - `--apply --yes`：只移动 STALE_DS 到 `state/todo/_done/`，SL 只列出不动；manifest 先落盘（写失败零移动），移动后逐条自检 dest 存在 + MD5 一致 + 原位无残留；manifest 为 `_done/sweep_manifest_<ts>.json`，字段含 file（原文件名）/ tid / card_state（卡状态）/ mtime / md5 / size / dest / moved / verified，total 与 moved 一致。
   - `--apply` 缺 `--yes`：fail-closed，rc=2，零移动（按 R3 允许的 rc≠0 分支，明示于本交付件）；`--root` 支持沙箱根。
3. **沙箱单测**（新增 `orchestrator/v1/tests/test_dev750_todo_stale.py`，10 用例）：
   - close(done) 清理与字节不变、archive/rejected 清理、R 变体、非终态保留；
   - 扫描三段分类与汇总、--apply 只动 STALE_DS、SL/非 R11 零触碰、LIVE 保留、manifest 记录数=移动数且含 MD5/card_state/mtime、缺 --yes fail-closed、manifest 写失败零移动。

## 二、清扫事实与前后对照

- 清扫前（只读扫描）：total=97 stale_ds=81 stale_sl=16 live=0（与 PM-1827 实测一致）。
- 清扫命令：`.venv/bin/python scripts/todo_stale_scan.py --apply --yes`，rc=0，moved=81。
- manifest：`orchestrator/v1/state/todo/_done/sweep_manifest_20270102-002337.json`，total=81、moved=81、verified=true，81 条均有原文件名/card_state/mtime/MD5，逐条复核 MD5 与 _done 实物一致、原位无残留。
- 清扫后即时（只读扫描）：total=16 stale_ds=0 stale_sl=16 live=0；`state/todo/` 原位 R11 仅剩 16 个 SL 文件，`R11_SL-*` 文件字节与清扫前 md5 清单逐条一致（diff 为空）；非 R11 前缀条目仍只有 done/ 目录（_done/ 为本单新增），未触碰。
- 后续复扫（证据期）：出现 1 个在办 todo `R11_DS-DEV-749.md`（卡 DS-DEV-749 在 test 段，R11 待办在办），扫描归入 LIVE 且 --apply 未移动，正向验证活 todo 保留；汇总为 total=17 stale_ds=0 stale_sl=16 live=1。

## 三、必答声明

- **数据口径声明**：本单不读写业务数据库；测试全程 tempfile 沙箱并通过 monkeypatch 注入 V1_ROOT/TASKS/STATE/HOLD/SESSIONS，实盘 tasks/state/sessions 零触碰；生产清扫仅移动 81 个 DS- 滞留 R11 todo 文件到 `_done/`，未删除任何文件，未改 SL todo，未改任务卡、索引、台账。
- **指标来源声明**：A1 取自 pytest -k "close or cleanup or archive" 输出（5 passed）；A2 取自只读扫描输出（total=16 stale_ds=0 stale_sl=16 live=0，rc=0）；A3 取自 sweep_manifest 与 _done 实物逐条 MD5/mtime/card_state 核验；R1 取自 pytest -k "live or keep" 输出（3 passed）；R2 取自 SL todo 数量/MD5 与扫描输出核验；R3 取自 pytest -k "without_yes or manifest_write_failure" 输出（2 passed）。
- **未成交·未执行记录声明**：本单为本地 orchestrator 状态治理与清扫，不涉及实盘委托/成交，无未执行交易记录需补记。

## 四、交付物与边界

- patch：`虚拟团队/流转/patch-DS-DEV-750-todoR11滞留治理.patch`，仅含 3 个文件：`orchestrator/v1/orchestrator.py`（+30 行）、`scripts/todo_stale_scan.py`（新增）、`orchestrator/v1/tests/test_dev750_todo_stale.py`（新增）；已对 HEAD 基线临时树 `git apply --check` 通过；未执行 `git add/commit/stash`。
- 验收命令清单：`虚拟团队/流转/_queue/outbox/DS-DEV-750.2/验收命令清单.json`（同稿副本 `虚拟团队/流转/_evidence/DS-DEV-750/commands.json`）。
- 证据目录：`虚拟团队/流转/_evidence/DS-DEV-750/`（A1–R3 产物、matrix.md、env.txt、sweep_manifest 副本）。
- 生产变化（已落盘）：orchestrator.py 改动；`_done/` 新增 81 个 R11_DS-*.md 与 sweep_manifest_20270102-002337.json；`state/todo/` 原位剩 16 个 R11_SL-*.md。

## 五、验收逐项结论

- A1（阻塞）：PASS——close(done)/archive/rejected 迁移后 R11 todo 移入 `_done/`、原位无残留、字节不变；pytest 过滤 5 passed。
- A2（阻塞）：PASS——只读扫描三段分类正确，清扫后即时 total=16 stale_ds=0 stale_sl=16 live=0（与 PM-1827 实测一致），rc=0；证据期复扫 stale_ds=0，新增 1 个在办 DS-DEV-749 todo 归 LIVE 未被移动。
- A3（阻塞）：PASS——--apply --yes 移动 81 个 STALE_DS，全部在 `_done/`、原位无残留；manifest total=moved=81、verified=true、条目含原文件名/卡状态/mtime/MD5 且逐条一致。
- R1（阻塞）：PASS——沙箱活态 todo 在 --apply 下原位不动，只移动 done/缺失卡；pytest 过滤 3 passed。
- R2（阻塞）：PASS——生产 SL todo 数量 16 不变且 md5 清单 diff 为空，STALE_SL 只列出不动；非 R11 前缀文件零触碰。
- R3（阻塞）：PASS——`--apply` 缺 `--yes` 零移动 rc=2（fail-closed，本交付件明示）；manifest 写失败零移动 rc=2。pytest 过滤 2 passed。

## Evidence Matrix

<!-- evidence_gen:v1 rows=6 fp=a2a988cc4ae7e39e17e11eb017b78568 -->

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | .venv/bin/python -m pytest orchestrator/v1/tests/test_dev750_todo_stale.py -q -k "close or cleanup or archive" | [A1] rc=0，1.1s，首行：..... [100%] | 虚拟团队/流转/_evidence/DS-DEV-750/A1.txt | 1798820797 | 260 | 4dd137ca8e11e5f3d8861582ab429674 |
| E2 | .venv/bin/python scripts/todo_stale_scan.py | [A2] rc=0，0.1s，首行：STALE_DS (0) | 虚拟团队/流转/_evidence/DS-DEV-750/A2.txt | 1798820797 | 990 | 8716823aadfdc15891f58844b9b951f0 |
| E3 | .venv/bin/python -c "import json,hashlib,pathlib;base=pathlib.Path('orchestrator/v1/state/todo');m=json.loads(next((base/'_done').glob('sweep_manifest_*.json')).read_text(encoding='utf-8'));assert m['total']==81 and m['moved']==81 and m['verified'];assert len(m['entries'])==81;ok=all(hashlib.md5((base/'_done'/pathlib.Path(e['dest']).name).read_bytes()).hexdigest()==e['md5'] and (base/e['file']).exists() is False and e['moved'] and e['verified'] and e['card_state'] and e['mtime']>0 for e in m['entries']);assert ok;assert len(list((base/'_done').glob('R11_*.md')))==81;print('A3 MANIFEST OK total=81 moved=81 verified=True entries_all_md5_match=True done_r11=81')" | [A3] rc=0，0.1s，首行：A3 MANIFEST OK total=81 moved=81 verified=True entries_all_md5_match=True done_r11=81 | 虚拟团队/流转/_evidence/DS-DEV-750/A3.txt | 1798820798 | 792 | 1ceb9379d99c47dfe493425ef0eb4605 |
| E4 | .venv/bin/python -m pytest orchestrator/v1/tests/test_dev750_todo_stale.py -q -k "live or keep" | [R1] rc=0，0.9s，首行：... [100%] | 虚拟团队/流转/_evidence/DS-DEV-750/R1.txt | 1798820798 | 245 | 91a0ee84c6f2139563bdcd0638c25e64 |
| E5 | .venv/bin/python -c "import pathlib,subprocess,hashlib;base=pathlib.Path('orchestrator/v1/state/todo');sl=sorted(base.glob('R11_SL-*.md'));assert len(sl)==16;assert len(list((base/'_done').glob('R11_SL-*.md')))==0;assert sorted(p.name for p in base.iterdir() if not p.name.startswith('R11_'))==['_done','done'];out=subprocess.check_output(['.venv/bin/python','scripts/todo_stale_scan.py'],text=True);assert 'STALE_SL (16)' in out and 'stale_ds=0' in out;h=hashlib.md5(b''.join(p.read_bytes() for p in sl)).hexdigest();print('R2 SL count=16 in-todo moved=0 nonR11=only_done_and__done total_sl_md5='+h+' │ scan_summary='+out.strip().splitlines()[-1])" | [R2] rc=0，0.3s，首行：R2 SL count=16 in-todo moved=0 nonR11=only_done_and__done total_sl_md5=875aa8d65fac2496a36019ebd99584a1 │ scan_summary=t | 虚拟团队/流转/_evidence/DS-DEV-750/R2.txt | 1798820799 | 845 | 215490a9b91f25b2d0e51a3beb8813c4 |
| E6 | .venv/bin/python -m pytest orchestrator/v1/tests/test_dev750_todo_stale.py -q -k "without_yes or manifest_write_failure" | [R3] rc=0，1.4s，首行：.. [100%] | 虚拟团队/流转/_evidence/DS-DEV-750/R3.txt | 1798820800 | 270 | 656cd0b9b7d8dbec1ff661a2e1176360 |
| 解释器 | .venv/bin/python -V | 3.14.10 | 虚拟团队/流转/_evidence/DS-DEV-750/env.txt | 1798820770 | 72 | e7b5af17318853f8de8047fa7d836412 |

