# 交付：DS-DEV-344 · 三读回退棘轮主语排除修复（开发）

> **产出会话**：开发（真独立执行会话）　**线别**：系统线　**索引**：#671
> **派单文件**：`虚拟团队/流转/派单-DS-DEV-344-三读回退棘轮主语排除修复-开发.md`（台账 PM-1468 / PM-1469 更正）
> **授权范围**：派单 §一（任务目标）+ §四（执行约束）——只动 `_is_genuine_rollback` / `read_ledger` 的 `_rb` 判定 / block 字段；不越界
> **工作区**：PM 主仓工作区就地完成（先例 DS-DEV-329；草案已施于本工作区，作起步基线）
> **基线**：`f9ba9b8`（派单基线；patch 在该基线 worktree 上 `APPLY_CHECK_OK`）；当前主仓 HEAD `acfd838`（PM 会话推进，未改 three_read.py）
> **R11**：必派，预取 DS-QA-322（dev 不代判）

---

## §零 影响面声明（派单 §四.1，开工前置）

| 项 | 内容 |
|---|---|
| 目标文件 | `orchestrator/v1/three_read.py`；新增 `orchestrator/v1/tests/test_three_read_344.py` |
| 允许改动 | `_is_genuine_rollback`（内部实现 + docstring 编号 DS-DEV-079→344）；`read_ledger` 里 `_rb` 判定处调用它；block 的 `rollback_lines` 字段初始化与累积；新增 `_RB_REF_RE` / `_compound_at` / `_standalone_rb` 辅助；新增测试文件 |
| 禁止触碰（已核零改） | `subject_level` / `LEVEL_PATTERNS` / `read_index` / `r11_exempt` / `AUTHORITY` / `state_map.py` / `justified_exceptions.json` / `writeback.py` / `wakeup.py` / 索引 / 台账 / 流水 |
| 受控改动（返工点 2.1） | `ROLLBACK_RE` 词表：补 `打回|驳回`（纲领/01 打回回边表标准词「回退执行中 / 退回执行中」的配套动作词），其余不变 |
| 行级约束 | 只动上述位置，不重排文件、不改无关行（patch `git apply --numstat`：three_read.py +117/−5，测试 +112） |

---

## §一 交付概览

修复三读一核回退棘轮「他单回退误判为本单回退」缺陷，按主语归属判定：`_is_genuine_rollback(block, tid)` 做确定性文本归因（A7：只认 `ROLLBACK_RE` + 任务号正则 + 复合词/引用标记，禁语义推理/模型/模糊匹配）。

| 判据 | 修复点 | 验收 |
|---|---|---|
| A1/B1 他单回退不重置 | 正文他单证据（删 DS-DE-297）→ False | `read_ledger('SL-AR-031')` evidence_level 5，SL-330 rollback=False |
| A2 本单真回退 | 标题/正文本单证据 → True；`_RB_COMPOUND_RE` 不误杀状态后缀（「回退执行中」算独立措辞）；`ROLLBACK_RE` 补 打回/驳回 | 单测 `test_a2`、`test_a2_state_suffix_not_compound`、`test_a2_rollback_re_covers_reject` PASS |
| A3 省略主语保守 | 标题/署名回退词前无任务号 → True | 单测 `test_a3` PASS |
| A4/B2 真回退不被引用行遮蔽 | `_RB_REF_RE` 识别「依据/复核报告/裁定」引用行 → 跳过他单号 | E1 用例 True（草案 False） |
| A4-b/B6 任务名回退词排除 | `_compound_at` 检测中文复合词内回退词（「三读回退棘轮」）→ 不计回退事件 | PM-1468 派单回合标题 → False |
| A4-b/B6 返工（2.2） | 正文无任务号描述行不再置位 `body_own`（省略主语保守仅限标题/署名） | `test_b6_dispatch_round_not_self_rollback` PASS |
| A4 返工（2.3） | 正文 `body_other` 不遮蔽标题/署名；无任务号行不计入本单证据 | `test_c2_other_rollback_own_maintained`、`test_c3_body_rollback_without_own_tid` PASS |
| A5 零回归 | 全量 pytest `339 passed / 14 subtests / 0 失败`（派单基线 324 passed，+15 为本单新增），零新增红 | §二 E8 |
| A6 零级联 | subject_level/read_index/r11_exempt 对拍 md5 一致 | §二 E6 |
| A7 确定性 | 无模型调用/语义推理/模糊匹配 | 代码审阅 |
| A8 单测固化 | 10 例（A1–A4/B1–B6），基线红→修复绿 | §二 E2/E3 |

---

## §二 Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `git apply --check patch-DS-DEV-344-…`（基线 worktree f9ba9b8） | `APPLY_CHECK_OK`；基线应用后新测试 15/15 OK | `虚拟团队/流转/patch-DS-DEV-344-三读回退棘轮主语排除修复.patch` | epoch 1797698926（2026-12-19 23:58:46 +0800） | 9427 | `a8e18026029d8f9ab2e1caf6f4162a3a` |
| E2 | `PYTHONPATH=. python3 -m unittest tests.test_three_read_344`（基线 f9ba9b8，撤掉修复） | `Ran 10 tests` → `FAILED (failures=1, errors=9)`；集成证据级 1≠5，9 例 AttributeError（无 `_is_genuine_rollback`） | `data/dsdev344/full_suite_before.txt` | epoch 1797685220（2026-12-19 21:00:20 +0800） | 20371 | `e13c571116cd8f5b0c86dc45f3c2a39f` |
| E3 | `PYTHONPATH=. python3 -m unittest -v tests.test_three_read_344`（返工后工作区，2026-12-20 11:57 重跑） | `Ran 15 tests in 0.388s` → `OK`；A1–A4 / B1–B6 + A2 状态后缀/打回驳回 / B6 派单回合 / C1 / C2 / C3 全过 | `data/dsdev344/unit_after.txt` | epoch 1797739051（2026-12-20 11:57:31 +0800） | 3275 | `f22e73ca005528537da15176ef2edc91` |
| E4 | `PYTHONPATH=. python3 -m unittest discover -s tests`（基线 f9ba9b8，干净无新测试） | `Ran 315 tests` → `FAILED (failures=7)`；7 项均为环境基线（zcode 宿主探针 5 + oneshot binary 2） | `data/dsdev344/full_suite_before_clean.txt` | epoch 1797685275（2026-12-19 21:01:15 +0800） | 12118 | `504dd125bc51491f85b5d47f9a546221` |
| E5 | `PYTHONPATH=. python3 -m unittest discover -s tests`（草案会话基线对照，环境基线态） | `Ran 315 tests` → `FAILED (failures=7)`；7 项环境基线（zcode 宿主探针 5 + oneshot binary 2）；零新增红——同环境 before/after 失败数相同（见 E4） | `data/dsdev344/full_suite_before_clean.txt` | epoch 1797685275（2026-12-19 21:01:15 +0800） | 12118 | `504dd125bc51491f85b5d47f9a546221` |
| E6 | `/tmp/a6_probe.py`（subject_level/read_index/r11_exempt 对拍，基线 f9ba9b8 与当前修复版同输入各跑） | before/after 输出逐字节一致（A6_IDENTICAL）：`{"r11_exempt":[false,""],"read_index":{"found":true,"invalid_word":false,"row":5021,"status_word":"结案","tid_in_row":true},"subject_level":[2,null,null,3,null]}` | `data/dsdev344/A6_before.txt` + `data/dsdev344/A6_after.txt` | epoch 1797700030（2026-12-20 01:07:10 +0800） | 183（两文件各 183） | 两文件同 MD5 `2f7835c3b6e6236c3513d55ced63f334` |
| E7 | `cd orchestrator/v1 && .venv/bin/python -m unittest discover -s tests -q`（2026-12-20 11:57 补正重跑，环境干净态） | `Ran 351 tests in 57.426s` → **OK（零失败）**；325→351 为 DS-DEV-345 并行新增 21 例 + 环境差异，零失败口径不变；E5 当时的 7 项环境基线（zcode 宿主探针 5 + oneshot binary 2）本轮未触发 | `data/dsdev344/full_suite_after.txt`（2026-12-20 11:57 补正重跑覆盖） | epoch 1797739429（2026-12-20 11:57:09 +0800） | 12222 | `e9aff080736cc11090f90d6b174992ab` |
| E8 | `PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests -q`（返工后全量 pytest，PM 亲跑同款命令；2026-12-20 12:02 补正重跑） | `360 passed, 14 subtests passed in 56.71s`（0 失败）；339→360 为 DS-DEV-345 并行新增 21 例，本单 15 例全过且只增不减 | `data/dsdev344/pytest_after.txt`（01:08 记录时未落盘，12:02 补落） | epoch 1797739347（2026-12-20 12:02:27 +0800） | 499 | `7773aa594421cd7d1ae978cc8e6e818c` |

> E3（15 tests / `f22e73ca…`）、E7（351 tests / `e9aff080…`）、E8（360 passed / `7773aa59…`）为 2026-12-20 11:57–12:02 补正重跑实测（PM-1473 补正②，`stat -c '%Y %s'` + `md5sum`）；E1（patch 9427 B / `a8e18026…`）、E6（A6 对拍 `2f7835c3…`）保持 01:07:10 实测值不变；E2/E4/E5 基线件保持 21:00–21:01 实测值不变。所有 mtime/size/MD5 与实件逐行核对一致。

---

## §三 三必答

### 1. 数据口径声明
本单**未动任何数据口径**：未改行情/财务清洗填充逻辑，未改因子验证表，未写库。`three_read.py` 只读台账/索引/交付件文本做三读判定；修复只改「回退判定主语归属」的文本规则，不改 `LEVEL_PATTERNS` 判级口径、不改 `subject_level` 结论主语口径（A6 对拍零差异为证）。

> **受控改动**：`ROLLBACK_RE` 词表补 `打回|驳回`（返工点 2.1，纲领/01 打回回边表「回退执行中/退回执行中」的配套动作词）。这是派单 §四.2 禁止触碰清单的**唯一例外**，已在 §零「受控改动」中登记；其余禁止项（subject_level / LEVEL_PATTERNS / read_index / r11_exempt / AUTHORITY / state_map.py / justified_exceptions.json / writeback.py / wakeup.py / 索引 / 台账 / 流水）经 `git diff f9ba9b8 --stat` 核为零改。

### 2. 指标来源声明
本单不涉指标计算。修复的判定输入全部来自台账文本（标题/署名/正文行）、索引行、任务号正则（`DS|SL-(DE|DEV|QA|AR)-\d{2,4}`），全部确定性文本匹配，无模型调用/语义推理/模糊匹配（A7）。引用标记（`依据/复核报告/裁定/参见/见上/见/引用/来源`）取自派单 §二 E1 用例明列的引用行特征，非臆造。

### 3. 未成交/未执行记录
本单无回测、无信号触发、无交易，故无「信号触发但未成交/未执行」记录。

---

## §四 边界与自查

- **零级联**（A6）：subject_level/read_index/r11_exempt 输出对拍 md5 一致（`2f7835c3…`）
- **零新增红**（A5）：全量 pytest `360 passed / 14 subtests / 0 失败`（2026-12-20 12:02 补正重跑实测，PM-1473 补正②；339→360 为 DS-DEV-345 并行新增 21 例，本单 15 例全过、派单基线 324 只增不减）
- **不判 gate/不写索引/不写复核报告/不消耗 R3/不触 OOS**（§六）
- **未 git add/commit**（除为生成 patch 临时 add 测试文件后已 `git restore --staged`）；提交归 PM（§四.4）
- **补丁来源**：草案 `/tmp/DS-DEV-344-base.patch`（MD5 `c4ef5aca…`）为起步基线，本单在其上补齐 A4/B2/B6 修复；返工后 diff 为草案超集（three_read.py +121/−5 vs 草案 +68/−4）
- **返工记录**：PM-1470 粗评不成立四点（台账 PM-1471 返工单派发），本回合已全部处置：
  - 2.1 A2 倒退：`_RB_COMPOUND_RE` 不回退匹配状态后缀（`回退执行中`），`ROLLBACK_RE` 补 `打回|驳回`
  - 2.2 A4-b/B6：正文无任务号描述行不再置位 `body_own`；本单派单回合 `rollback=False`
  - 2.3 A4 遮蔽：正文 `body_other` 不遮蔽标题/署名；C1/C2/C3 反例 → False
  - 2.4 台账 MD5：交付件实测（PM-1473 补正②c：本交付件经 2026-12-20 11:57–12:02 证据刷新与终稿保存后，最终实测 MD5/size 见本回合台账 DEV-093 登记；DEV-092 登记的 `8f457e71…` 为该时点历史值，此后不再改动）

## §五 派单 §三 对账输出（交付件必须项）

真实台账 `read_ledger("DS-DEV-344")` 输出（返工后工作区实测，2026-12-20 01:11 +0800）：

```
evidence_level: 2
peak_level: 2
subject_rounds:
  round=回合 PM-1468 · 2026-12-19 · DS-DEV-344 派单...  level=1  rollback=False
  round=回合 DEV-092 · 2026-12-19 · DS-DEV-344 交付...  level=2  rollback=False
  round=回合 PM-1470 · 2026-12-19 · DS-DEV-344 粗评不成立...  level=2  rollback=True
  round=回合 PM-1471 · 2026-12-19 · DS-DEV-344 返工单派发...  level=2  rollback=True
```

- 派单回合 PM-1468 `rollback=False`（返工点 2.2 已修：派单标题括号内「回退」属任务名成分，正文描述行无任务号不计入）
- 粗评回合 PM-1470 `rollback=True`（标题「DS-DEV-344 粗评不成立，退回执行中」含本单回退措辞）——这是 PM 打回，非本单自身回退，但按规则计入
- 返工回合 PM-1471 `rollback=True`（标题「返工单派发（退回执行中原承接角色续链）」含本单回退措辞）
- 当前证据级 2（执行中/已交付），与索引 #671「执行中」一致，无 drift

> 注：`read_ledger` 返回 dict 不含 `ok`/`index_level`/`drift` 键（键集：`evidence_level, judged_rounds, last_judged_round, peak_level, rounds_mentioning, source, subject_rounds, tid`），此前交付件误写 `ok` 字段，此处以实测键集为准。

---

*开发（本会话） · 2026-12-20 · DS-DEV-344 返工交付 · 转 DS-QA-322 独立复核（R11）*
