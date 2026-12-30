# 复核报告：DS-QA-373 · R11 独立复核 DS-DEV-735（#759）骨架三缺陷治本 · 测试质量

> **单号** DS-QA-373（#764，系统线）｜**派发** PM-1771（2026-12-30）｜**承接** 测试质量（R11 独立复核，只读）
> **被复核单** DS-DEV-735（#759）attempt 2（outbox `DS-DEV-735.2`，DONE 已盖章；PM 粗评通过）
> **基线** `master@1d812ba0`｜**沙箱** `/tmp/qa_735_wt`（worktree 只读副本）+ `/tmp/qa_735_base`（干净基线）+ `/tmp/qa_735_e4`（patch 应用）｜**性质** 只读复核（不写库 / 不改码 / 不 commit / 不代签）

## 结论：PASS_WITH_CAVEAT

C1–C6 与 R1–R5 逐项见 §二/§三。生产路径的免复核判定已改为只认本单派单文件的显式结构化声明；遗留的沙箱夹具分支仍保留索引备注豁免（仅 `index_override` + 无派单文件，生产卡片不设置该字段），作为 CAVEAT-1 登记，不阻断本单结案。

## 独立性声明（R11）

本报告由测试/质量会话独立产出，不采信开发/PM/守门人自述；所有数字/结论均由复核方独立重跑或构造探针得到，附可复跑证据 E1–E8。未改动 worktree、库、票与任何交付件，只在 `虚拟团队/流转/_queue/outbox/DS-QA-373.1/` 写本报告与证据。

## 三必答

1. **数据口径声明**：本单为纯骨架代码复核，不写任何 DB、不碰 `data/`、不改票格式；全部实跑在 `/tmp` 沙箱副本内，实盘 `orchestrator/v1/tasks|state|sessions` 仅只读。
2. **指标来源声明**：pytest 计数、patch/MD5、D1–D5 代码证据全部来自本报告独立重跑（命令与输出见 E1–E8）；未引用开发 E 表数字作为结论依据。
3. **未成交·未执行记录声明**：本单无交易类动作，未成交、未执行、未下单，交易类记录 NA。

## 一、复核对象与指纹（独立实算，E4/E8）

| 项 | size(B) | MD5 |
|---|---|---|
| `outbox/DS-DEV-735.2/交付-DS-DEV-735-骨架三缺陷治本-开发.md` | 9,416 | `37418b867ade526a9bf92f83d1aefc65` |
| `outbox/DS-DEV-735.2/DONE_DS-DEV-735.md` | 255 | `d6ee62158869cd0e89608e90edbc50d1` |
| `虚拟团队/流转/patch-DS-DEV-735-骨架三缺陷治本.patch` | 31,036 | `84783e741adb90ccde7e07185a316859` |
| `.worktrees/DS-DEV-735/orchestrator/v1/v1bridge.py` | 20,623 | `9e1096b1934030ae9c1f7994aa6426dc` |
| `.worktrees/DS-DEV-735/orchestrator/v1/sign_gate.py` | 16,729 | `31e9f3cb80ec6f5cf96fa61823f807ba` |
| `.worktrees/DS-DEV-735/orchestrator/v1/orchestrator.py` | 76,139 | `d3f98074400453eb8f4f6770008cd9f5` |
| `.worktrees/DS-DEV-735/orchestrator/v1/tests/test_receipt_recovery.py` | 9,066 | `26c16e64ed34d302fca2001d02035273` |
| `.worktrees/DS-DEV-735/orchestrator/v1/tests/test_conclusion_line.py` | 3,202 | `01569e486da3bdd66d1d00b68fb169e0` |
| `.worktrees/DS-DEV-735/orchestrator/v1/tests/test_r11_exempt_source.py` | 6,688 | `057c7f3af7ee3892343bb779ab8a13a4` |

基线三源码指纹（`git show 1d812ba0:<path>`）：v1bridge `1b0d8f48…`、sign_gate `3ab22dfa…`、orchestrator `12c80409…`，与交付声明的施工基线一致。patch 在干净基线 `git apply --check` rc=0，`git apply` rc=0，应用后三源码 MD5 与 worktree 实算逐字一致（E4）。

## 二、派单验收项 C1–C6 逐项

| 项 | 派单判据 | 结果 | 独立证据 |
|---|---|---|---|
| C1 回执恢复 | `rejected_no_artifact` 归档回执在交付件已就位时可条件恢复；恢复仍过 C-6（交付件在场 ≥200B）与正常 front-matter/mtime 校验；不改写回执字节 | 达成 | `v1bridge.try_recover_receipt()`（L284–342）四条件：rejected json verdict、C-6 `min_size=200`、fm task_id/role/stage、目标无冲突；`_move_keep` 仅 rename，恢复后 `collect()` 继续走 `validate()`（front-matter + pending mtime）；新测 `test_c1…`/`test_r4…` 断言归档件 MD5/mtime 不变、front-matter 不符不恢复（E1） |
| C2 结论行 | 允许引用块/列表前缀（`>`/`-`/`*`/`+` 及组合）与行首空白；行首锚定；输出行号与原文；正例 5 类 + 反例「本节结论如下」不识别；heading 优先级 | 达成 | 探针：DS-QA-371 实际行 `> **结论**：**FAIL（证据缺口）**` 在基线正则 `old_regex_match: False`，新 `conclusion_line` 返回 `(5, '> **结论**：**FAIL（证据缺口）**', '**FAIL（证据缺口）**')`，`has_blocking_verdict=True`；7 正例、4 反例全通过（E6）；heading 段优先于孤立结论行（E1） |
| C3 免复核来源 | 只认本单派单文件的显式结构化声明（`r11: exempt` / `R11 豁免：是`），不扫索引/台账/历史自由文本；无声明 → 一律 R11 适用 | **PASS_WITH_CAVEAT** | 生产路径 `r11_exempt_from_dispatch()`（L830–853）只读 `_flow_dir(task)` 的 `派单-<tid>-*.md`，正则仅接受 3 种结构化声明；无声明/无派单件 → False（fail-closed）。**遗留**：L848–853 有沙箱夹具分支，当 `index_override` 存在且无派单件时回落 `three_read.r11_exempt()`（扫索引备注）。`queue_ticket.py` 不写 `index_override`，生产卡片不触发；仅旧用例 `test_r11_exempt_channel_083` 依赖该分支保留其断言（R5）。见 CAVEAT-1 |
| C4 多候选取件 | 同前缀多件时打印全部候选，取 mtime 最新（并列按文件名序），不删除/不合并 | 达成 | `find_deliverable()`（L804–827）对 `cands` 全量打印，`max(cands, key=lambda p: p.stat().st_mtime)`；新测 `test_d5…` 断言打印 2 候选并取新 mtime（E1） |
| C5 回归 | C5 点名四文件全绿；全量测试绿；新增 3 组单测覆盖 C1–C4 | 达成 | C5 四文件逐跑：`test_dev356_auto_flow.py` 43、`test_dev360_fixes.py` 30、`test_dev357_fixes.py` 16、`test_accept_routing_079.py` 15，合计 **104 passed**（E3）；全量 `orchestrator/v1/tests` **761 passed / 2 skipped / 111 subtests**（E2）；三组新单测 **13 passed / 14 subtests**（E1）。`git diff --name-only` 仅 3 源码 + alarm（monitor 副作用），既有测试文件零改动（E5） |
| C6 证据矩阵 | 交付件 `## Evidence Matrix` 七列 + `解释器` 行 3.14.10；patch 可应用、文件指纹可核 | 达成 | 开发交付件矩阵 7 列、E1–E5 行齐全、`解释器` 行 `Python 3.14.10`；patch 干净基线双向 rc=0、6 文件应用后 MD5 与 worktree 一致；开发件/回执/patch 实算 size+MD5 见 §一（E4/E8） |

## 三、红线与约束

| 红线 | 判据 | 结果 | 证据 |
|---|---|---|---|
| R1 数据完整性 | 不填充/插值/改数；本单无数据改动 | 达成 | patch 仅 `orchestrator/v1` 3 源码 + 3 新测；无 `data/`、无 `*_backfill`/`*_patch` 类改动（E4/E5） |
| R2 禁止全文搜索式判据 | 结论行必须行首锚定，不得全文 grep | 达成 | `_CONCLUSION_LINE_RE` 以 `^[ \t]*…` 锚定；反例「分析结果见结论：PASS」「## 结论段说明」「本节结论如下」均不识别（E6） |
| R3 不得默认豁免 | 免复核必须显式声明，不得默认 True | 达成 | 无声明 → False；`test_r3_no_dispatch_file_not_default_exempt` 与派单自由叙述反例均 fail-closed（E1） |
| R4 恢复不得跳校验 | 恢复回执仍须 front-matter + mtime + C-6 | 达成 | 恢复后统一走 `collect()`；`validate()` 校验 task_id/role/stage/mtime；C-6 仍 `min_size=200`；`test_r4_front_matter_mismatch_blocks_recovery` 通过（E1/E5） |
| R5 不得改既有断言 | 不改测试、不 skip/xfail 凑绿 | 达成 | patch 仅新增 3 个测试文件；`git diff --name-only` 无既有测试文件；C5 104 passed（E3/E5） |
| R11.1 独立复核 | 复核方独立重跑，不采信自述 | 达成 | 本报告 E1–E8 均由 QA 会话独立执行；开发 E 表仅作对照，不进入结论 |

## 四、发现、Caveat 与建议

**CAVEAT-1（P2，C3 遗留夹具分支）**：`orchestrator.py:848–853` 在 `index_override` 存在且无派单件时回落 `three_read.r11_exempt()`，即仍会扫索引备注。该分支是旧用例 `test_r11_exempt_channel_083` 为保留其「索引备注免复核」断言而存在；生产卡片由 `queue_ticket.py` 写入、不带 `index_override`，且 `FLOW_DIR` 下派单件正常在场，故生产路径不命中。建议在后续单（或本单收口）中以显式沙箱标记/测试专用单号段替代 `index_override` 判定，或迁移该旧用例断言后删除分支，使 C3 在代码层无例外。

**CAVEAT-2（P2，证据可复现性）**：本会话环境继承 `FT_ZCODE_MODE=host`；`test_zcode_adapters.py` 在补丁 worktree 与干净基线上均出现同样的 5 例 `常驻宿主不可用` 失败。执行 `env -u FT_ZCODE_MODE` 后 34 passed，全量恢复 761 passed。开发 E2 的 761 绿在该环境下可复现，但交付件未记录该环境前置；建议后续证据命令显式 `env -u FT_ZCODE_MODE` 或记录宿主可用性，避免 R11 复跑误判回归（E7）。

**P3（文档口径）**：开发交付件结论行写「待 PM 粗评 / R11 **DS-QA-372**」，本单 R11 实为 **DS-QA-373**（#764）；建议 PM 收口时就地更正该引用（不影响代码与证据）。

**P3（worktree 现场）**：worktree `orchestrator/v1/state/alarm.jsonl` 在交付后由 monitor 追加 1 行（16:08），与交付 6 文件无关；patch 为准，worktree 已在 PM 收口前保持未提交。不影响本单结论。

## 五、结论与放行意见

- **结论：PASS_WITH_CAVEAT**（C1–C6 生产判据达成；CAVEAT-1/2 已登记，P3 两项建议收口时处理）。
- 建议 PM 在结案评审中把 CAVEAT-1 转为后续治本单或明确接受「沙箱夹具例外」的书面口径；CAVEAT-2 作为证据环境规范记入台账。
- 本复核未改写开发交付件、未改代码、未写库、未 commit；所有证据落 `outbox/DS-QA-373.1/evidence/`。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | .venv/bin/python -V | Python 3.14.10 | - | - | - | - |
| E1 | `env -u FT_ZCODE_MODE PYTHONPATH=scripts:orchestrator/v1 .venv/bin/python -m pytest <三组新单测> -q` | 13 passed, 14 subtests passed | `虚拟团队/流转/_queue/outbox/DS-QA-373.1/evidence/E1_new_tests.txt` | 1798619098 | 353 | 59dbae164fe6e133b2161439b8da2724 |
| E2 | `env -u FT_ZCODE_MODE PYTHONPATH=scripts:orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests -q` | 761 passed, 2 skipped, 111 subtests passed | `虚拟团队/流转/_queue/outbox/DS-QA-373.1/evidence/E2_full_regression.txt` | 1798619199 | 8108 | 97238c7a11fa2295b837fa79689fa30d |
| E3 | 逐文件 pytest `test_dev356_auto_flow.py` / `test_dev360_fixes.py` / `test_dev357_fixes.py` / `test_accept_routing_079.py` | 43 + 30 + 16 + 15 = 104 passed | `虚拟团队/流转/_queue/outbox/DS-QA-373.1/evidence/E3_c5_four_files.txt` | 1798619203 | 485 | 3a313a97e6595d82c72d5593c24da83a |
| E4 | `git apply --check` / `git apply` + `md5sum`（干净基线 1d812ba0） | apply_check rc=0、apply rc=0、6 文件 MD5 与 worktree 一致 | `虚拟团队/流转/_queue/outbox/DS-QA-373.1/evidence/E4_patch_fingerprint.txt` | 1798619231 | 4407 | a1fe9899b313cc6b2999565d474dec90 |
| E5 | `grep`/`sed`/`git show` 只读核对 D1/D2/D3/D5 代码与基线 | D1 恢复函数在位；D2 旧正则 False/新行首锚定；D3 生产只认派单 + 沙箱残留分支；D5 全候选打印取 mtime 最新 | `虚拟团队/流转/_queue/outbox/DS-QA-373.1/evidence/E5_defects_scope.txt` | 1798619242 | 7606 | 7e390b59979728760e0c16f7af9c3bda |
| E6 | `python` 探针（旧/新结论正则对照） | old_regex_match False；新 `conclusion_line` 行 5 原文；正例 5/反例 4 通过 | `虚拟团队/流转/_queue/outbox/DS-QA-373.1/evidence/E6_c2_probe.txt` | 1798619302 | 1005 | 8e9211f57f26bd0c4413a7a6579b04c9 |
| E7 | 补丁/基线 `test_zcode_adapters.py`，继承 vs `env -u FT_ZCODE_MODE` | 继承 host 5 failed（基线同样 5 failed）；unset 后 34 passed | `虚拟团队/流转/_queue/outbox/DS-QA-373.1/evidence/E7_env_caveat.txt` | 1798619305 | 918 | 3350be9d9fc5f7d497a220a22150a63e |
| E8 | `stat`/`md5sum` 交付件 + E1–E7 | 交付件/回执/patch 与 E1–E7 的 size+mtime+MD5 逐项落账 | `虚拟团队/流转/_queue/outbox/DS-QA-373.1/evidence/E8_artifact_hashes.txt` | 1798619312 | 2431 | 756da37dafc7feb782547efdf47a1cb1 |
