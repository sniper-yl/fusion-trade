# 交付：DS-DEV-735 · 骨架三缺陷治本（回执滞留 / 结论行识别 / 免复核来源）· 开发

> **单号** DS-DEV-735（#759，系统线）｜**基线** `master@1d812ba0`｜**施工 worktree** `.worktrees/DS-DEV-735`（独立隔离，未提交 git、未写台账/索引/流水）
> **产出会话声明**：本交付由开发角色按 `虚拟团队/流转/派单-DS-DEV-735-回执恢复与结论行识别及免复核来源三缺陷治本-开发.md` 独立施工；全部结论基于本 worktree 实跑与机出指纹，未代写 PM / R11 产出。
> **三必答**：
> - **数据口径声明**：本单为纯骨架代码整改，不写库、不碰 `data/`、不改票格式；全部单测在临时 V1 根目录沙箱内运行（safeio.V1_ROOT 与模块级常量一并 rebind），实盘 `tasks/state/sessions` 零触碰；回执恢复只做 `_move_keep`（guard_move + rename）逐字节搬移，不新写、不改写 DONE 内容；G-4 取件指纹三行主仓机核 PASS。
> - **指标来源声明**：无回测、无因子、无信号、无成交、无下单；指标仅为新单测 13 passed + 14 subtests、全量回归 761 passed / 2 skipped / 111 subtests、C5 点名四项 104 passed、G-4 3/3、patch 干净基线 `git apply --check` rc=0 与 6 交付文件实算 MD5。
> - **未成交·未执行记录声明**：本单无交易类动作，未成交、未执行、未下单，交易类记录 NA。
> **结论**：PASS（待 PM 粗评 / R11 DS-QA-372）——C1–C6 与 R1–R5 全部达成；D1 回执恢复仍过 C-6、D2 结论行行首锚定+引用块识别、D3 免复核只认派单显式声明、D5 多候选取 mtime 最新并打印全部候选，零回归绿。

---

## 一、判据对照（C1–C6 / R1–R5）

| 项 | 要求 | 状态 | 证据 |
|---|---|---|---|
| C1 | D1 回执恢复：`advance` 下次重新扫 `state/rejected_<tid>.json`，交付件在场且 front-matter `task_id/role/stage` 一致 → 逐字节恢复到 `sessions/<role>/DONE_<tid>.md`，打印 `♻ 回执恢复（原拒收 at=…，交付件已就位）` + history 事件 | 达成 | E1 `test_c1_recover_when_deliverable_arrives_keeps_bytes_and_c6`（字节与 mtime 不变、正常归档、卡片推进） |
| C2 | D2 结论行识别：允许引用块/列表前缀与组合、行首锚定、输出行号与原文；反例「本节结论如下」不识别 | 达成 | E1 `test_conclusion_line.py` 7 正例 + 4 反例；accept/close 输出 `🔎 … 结论行 L<n>：<原文>` |
| C3 | D3 免复核只认本单派单显式声明（`r11: exempt` / `R11 豁免：是`），不扫索引/台账/历史自由文本；无声明 → R11 适用 | 达成 | E1 `test_r11_exempt_source.py`：732 场景索引含「R11 仍适用（非免复核单）」仍走 R11；自由叙述不豁免；显式字段才免复核 |
| C4 | D5 同单多交付件打印全部候选并按 mtime 最新取件，不删不合并 | 达成 | E1 `TestDeliverableMultiCandidate`（选 mtime 最新、全部文件名可见、两件均保留） |
| C5 | 零回归：`orchestrator/v1/tests/` 全量绿 + C5 点名四项 + 三组新单测 | 达成 | E2：`761 passed, 2 skipped, 111 subtests passed`；点名四项 `104 passed`；E1 `13 passed, 14 subtests` |
| C6 | 精确 `## Evidence Matrix`（七列 + 首行 `解释器`）+ 三必答 + 数据口径段；解释器 3.14.10 | 达成 | 本件 §四 + `interpreter_version_check.py` PASS |
| R1 | 恢复不得放宽 C-6 | 达成 | `try_recover_receipt` 在恢复前调用同一 `find_role_artifact(min_size=200)`；E1 R1 反例 |
| R2 | 结论行不得全文搜索 | 达成 | `_CONCLUSION_LINE_RE.match` 行首锚定；E1 反例 |
| R3 | 不删除免复核机制、不默认豁免 | 达成 | 显式声明路径保留；E1 `test_r3_no_dispatch_file_not_default_exempt` |
| R4 | 恢复不得跳过 front-matter / mtime 校验 | 达成 | `_move_keep` 保留 mtime，恢复后仍走 `collect` 的 `validate`；E1 `test_r4_front_matter_mismatch_blocks_recovery` |
| R5 | 不改测试断言、不 skip/xfail 凑绿 | 达成 | 既有测试零改动（patch 仅 3 改 + 3 新）；E3 状态核对 |

## 二、§二 四缺陷证据复现（只读命令与实测输出，E5）

```text
[D1] rejected_DS-QA-371.json
rejected_no_artifact 2026-12-30T03:50:03Z ['交付件缺失或 ≤200B（落盘闸门 C-6）：DONE 不能证明交付']
[D2] 旧结论行正则 (1d812ba0:orchestrator/v1/sign_gate.py:152)
        r"(?m)^\s*(?:\*\*)?结论(?:\*\*)?\s*[:：]\s*(?P<value>.*)$",
[D3] 索引 #751 历史文本（含「R11 仍适用（非免复核单）」）
[D5] 旧 find_deliverable 取件 (1d812ba0:orchestrator/v1/orchestrator.py:798)
            return cands[-1]
```

复现命令：`cat orchestrator/v1/state/rejected_DS-QA-371.json`、`git show 1d812ba0:orchestrator/v1/sign_gate.py | grep -n '结论'`、`grep -n '^| \*\*751 ' 虚拟团队/流转/00-任务闭环索引.md`、`git show 1d812ba0:orchestrator/v1/orchestrator.py | grep -n 'return cands\[-1\]'`（详见 E5）。

## 三、改动清单（6 件，仅 `orchestrator/v1/`）

1. `orchestrator/v1/v1bridge.py`（+47/−0）：新增 `try_recover_receipt(task)`——条件恢复 `rejected_no_artifact` 归档回执，仍过 C-6、front-matter 三字段一致、逐字节搬移。
2. `orchestrator/v1/sign_gate.py`（+22/−6）：新增 `conclusion_line(text)` 与 `_CONCLUSION_LINE_RE`（行首锚定、引用块/列表前缀）；`_conclusion_value` / `_qa_report_has_conclusion` 复用；输出行号与原文。
3. `orchestrator/v1/orchestrator.py`（+69/−11）：`cmd_advance` 接线 D1（打印 `♻ 回执恢复` + history/log_event）；新增 `r11_exempt_from_dispatch`（D3，派单显式声明；沙箱 `index_override` 且无派单文件时保留 083 夹具兼容）；`cmd_sign` accept/close 打印结论行；`find_deliverable` 打印全部候选并按 mtime 最新取件（D5）。
4. `orchestrator/v1/tests/test_receipt_recovery.py`（新，154 行）：C1 + R1/R4 反例 + C4/D5。
5. `orchestrator/v1/tests/test_conclusion_line.py`（新，61 行）：C2 正例/反例/行号。
6. `orchestrator/v1/tests/test_r11_exempt_source.py`（新，138 行）：C3 732 场景 + 显式声明 + R3。

## Evidence Matrix（七列 · C6）

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | .venv/bin/python -c "import sys; print(sys.version.split()[0])" | 3.14.10 | 虚拟团队/流转/_queue/outbox/DS-DEV-735.2/evidence/E5_defects_scope.txt | 1798617892 | 983 | 9a0a83a2eba0c2f71ca318ee2a1a04a7 |
| E1 | PYTHONPATH=scripts:orchestrator/v1 .venv/bin/python -m pytest <三组新单测> -q | 13 passed, 14 subtests passed | 虚拟团队/流转/_queue/outbox/DS-DEV-735.2/evidence/E1_new_tests.txt | 1798617892 | 197 | 492a9d4a263bef52582a443bbd658713 |
| E2 | PYTHONPATH=scripts:orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests -q + C5 四项 | 761 passed / 2 skipped / 111 subtests；104 passed | 虚拟团队/流转/_queue/outbox/DS-DEV-735.2/evidence/E2_full_regression.txt | 1798617892 | 1298 | 8ce1fa9ac09118c0394349df05a12698 |
| E3 | .venv/bin/python scripts/fingerprint_check.py verify-dispatch --tid DS-DEV-735 + 基线/状态核对 | PASS：3 行全部一致；仅 6 授权代码改动 | 虚拟团队/流转/_queue/outbox/DS-DEV-735.2/evidence/E3_g4_scope.txt | 1798617892 | 1010 | 9fa0361f043121719709e693bbcb9cc2 |
| E4 | git apply --check + apply on clean 1d812ba0 + py_compile + 新单测 | APPLY_CHECK_OK / APPLY_OK / PY_COMPILE_OK / 13 passed | 虚拟团队/流转/_queue/outbox/DS-DEV-735.2/evidence/E4_patch_smoke.txt | 1798617892 | 525 | e3e8766d7efaac80f3f7179388cf21a8 |
| E5 | §二 四缺陷只读复现 + 解释器 + 6 文件 MD5 | D1/D2/D3/D5 全部复现；3.14.10 | 虚拟团队/流转/_queue/outbox/DS-DEV-735.2/evidence/E5_defects_scope.txt | 1798617892 | 983 | 9a0a83a2eba0c2f71ca318ee2a1a04a7 |

## 四、交付件与 patch 指纹

| 件 | size(B) | MD5 |
|---|---|---|
| `orchestrator/v1/v1bridge.py` | 20623 | `9e1096b1934030ae9c1f7994aa6426dc` |
| `orchestrator/v1/sign_gate.py` | 16729 | `31e9f3cb80ec6f5cf96fa61823f807ba` |
| `orchestrator/v1/orchestrator.py` | 76139 | `d3f98074400453eb8f4f6770008cd9f5` |
| `orchestrator/v1/tests/test_receipt_recovery.py` | 8075 | `26c16e64ed34d302fca2001d02035273` |
| `orchestrator/v1/tests/test_conclusion_line.py` | 2567 | `01569e486da3bdd66d1d00b68fb169e0` |
| `orchestrator/v1/tests/test_r11_exempt_source.py` | 6688 | `057c7f3af7ee3892343bb779ab8a13a4` |
| `虚拟团队/流转/patch-DS-DEV-735-骨架三缺陷治本.patch` | 31036 | `84783e741adb90ccde7e07185a316859` |

## 五、边界与零越权

- 仅 `.worktrees/DS-DEV-735` 施工；未改 `scripts/queue_ticket.py`、`scripts/queue_monitor.py`、`scripts/model_health.py`（733 在途）、`data/`、`虚拟团队/纲领/*.md`、`dispatch_template.md`；patch 6 文件逐件核对，干净基线 `1d812ba0` `git apply --check` rc=0（E4）。
- 交付件与 patch 同稿导出主仓 `虚拟团队/流转/`，并落 `_queue/outbox/DS-DEV-735.2/`；不写台账/索引/流水、不提交 git；等 PM 粗评。
- 备注：全量回归中 `test_g4_fingerprint_check.py` 依赖真实 outbox `DS-DEV-721.1` 夹具，在 worktree 取证时只读复制该目录供夹具使用（gitignored，不入 patch）；worktree 实盘 monitor 曾向 `state/alarm.jsonl` 追加 3 行 SYS-9 告警，已恢复基线，patch 零包含。
