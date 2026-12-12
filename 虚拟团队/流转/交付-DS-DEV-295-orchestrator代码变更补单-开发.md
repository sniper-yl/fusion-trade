# 交付：DS-DEV-295 · orchestrator代码变更补单-开发

## 0. 摘要（事实）
- 承接派单：`虚拟团队/流转/派单-DS-DEV-295-orchestrator代码变更补单-开发.md`（#618 / PM-1297 / msg_f700a5f92072）。
- 本回合实际完成：覆盖检查 + 最小代码修复 + 自动化回归 + 取证落盘 + 交付件落盘；已向 PM reply（见“回复”节）。
- 未完成/未声称：未做 R11 独立复核（预取 DS-QA-268）、未做 PM 验收/结案（预取 PM-1298）、未 commit/push、未改库/未改 data 生产数据、未改纲领正文/既有结案记录。

## 1. 数据口径声明
- 本单为 orchestrator/文档自检代码补单，不涉及交易、行情、资金、持仓、回测收益等业务数据口径。
- “台账新鲜度”仅指 `scripts/doc_maintenance_check.py` 对 `虚拟团队/05-台账.md` 回合标题日期的只读判断；不代表业务数据新鲜度。
- 测试夹具中的日期/单号/结论文本为构造样本，仅用于回归断言，不作为生产事实。

## 2. 指标来源声明
- 代码/测试结果来源：本地实际执行命令输出，原样日志见 `data/dsdev295/*.log`（见 §6）。
- 基线/回归范围：`orchestrator/v1` 受影响测试 + `orchestrator/v1` 全量 + 新增 doc_maintenance_check 回归；命令与退出结果见证据。
- `doc_maintenance_check` 结果来源：实际执行 `.venv/bin/python scripts/doc_maintenance_check.py`（只读）；输出见 `data/dsdev295/final-doc-maintenance-check.log`。
- 未执行/未验证：未执行 R11 独立复核；未执行 PM 五步/close；未对非本单作用域模块做额外业务验证。

## 3. 未成交未执行记录
- 未成交：无（非交易任务）。
- 未执行：R11 独立复核（DS-QA-268）未执行；PM 受理/粗评/R11 派发/结案评审/close 未执行；git commit/push 未执行；任何生产库/数据写入未执行。
- 若后续 PM/QA 复核发现未覆盖项，按打回处理；本交付不构成验收通过。

## 4. 范围清单（E1）

### 4.1 本单实际纳入（本回合改动）
| 文件 | 目的 | 与既有结案单关系 |
|---|---|---|
| `orchestrator/v1/sign_gate.py` | 新增结构化 R11 结论判定 `has_blocking_verdict` / `_conclusion_value`：只读取约定“结论”字段/段落；仅 `FAIL/BLOCK` 明确结论值阻断；PASS 后正文说明性 FAIL/BLOCK 不阻断。 | 修复 #616/PM-1295 同类误拦风险（监督轮次13第2项）；不改变既有三必答/受理分流契约。 |
| `orchestrator/v1/orchestrator.py` | `sign --step close` 最小收口：所有 close 路径先校验交付件在场；非免复核单再校验 R11 报告在场并用结构化结论判定；明确拒绝原因（交付缺失/复核缺失/FAIL/BLOCK）。 | 承接监督轮次13第1项+第2项；保留既有 r11_exempt/闸门/hold/advance 语义。 |
| `orchestrator/v1/test_sign_gate.py` | 新增 sign_gate 结论判定回归：PASS+说明性 FAIL/BLOCK 不阻断；显式 FAIL/BLOCK 阻断；无结论字段正文不阻断。 | 为 R1/R2 提供纯逻辑证据。 |
| `orchestrator/v1/tests/test_min_loop_contract.py` | 新增 R1/R2/R3 及 close 证据缺失回归；保留原 K2/K2b/K5 等契约。 | 覆盖 close 主链、#616 误拦样本、真实 FAIL/BLOCK、缺交付/缺复核、免复核缺交付。 |
| `scripts/doc_maintenance_check.py` | 台账新鲜度日期解析改为仅取最后一条约定回合标题 `## 回合 <...> · YYYY-MM-DD ...` 的日期；正文历史日期不参与。 | 承接监督轮次13第3项；保持只读检查，不改文件。 |
| `tests/test_doc_maintenance_check_dsdev295.py` | 新增 R4 回归：正文历史日期/伪标题不污染；标题缺约定日期时不误采信正文日期。 | 监督轮次13第3项证据。 |
| `data/dsdev295/*` | 本单取证（命令日志、diff、summary、stat）。 | 派单 §六要求；非生产数据。 |

### 4.2 已存在未入单改动（本回合前已在工作区，未回退/未扩写）
按 `data/dsdev295/scope-diff-before.patch`（本回合取证前快照）可见的作用域内 pre-existing diff：
- `orchestrator/v1/orchestrator.py`（含本单前已有未提交改动；本回合仅在 close/相关最小区域追加 DS-DEV-295 修复）
- `orchestrator/v1/state_map.py`（pre-existing，未再改）
- `orchestrator/v1/three_read.py`（pre-existing，未再改）
- `orchestrator/v1/tests/fixtures/dsdev077/索引样例-077.md`（pre-existing，未再改）
- `orchestrator/v1/tests/fixtures/dsdev078/索引样例-078.md`（pre-existing，未再改）
- `orchestrator/v1/tests/test_r11_exempt_channel_083.py`（pre-existing，未再改）
- `orchestrator/v1/tests/test_three_read_077.py`（pre-existing，未再改）

未跟踪但作用域相关（未纳入本单修改/未删除）：`orchestrator/v1/tests/test_min_loop_contract.py`、`orchestrator/v1/tests/test_three_read_085_shorthand.py`（本回合仅在 test_min_loop_contract.py 新增 DS-DEV-295 用例；test_three_read_085_shorthand.py 未改动）。

### 4.3 明确排除（未纳入/未改）
- `*.bak*`、`*.bak-20261211`、`*_old_tmp.py`、`__pycache__`：未删除未修改。
- `data/` 生产数据、DB、凭证、web/、tmp/、D:/、策略线文件、无关 docs/state/workspace 文件：未修改。
- `orchestrator/v1/sessions/*`、`orchestrator/v1/tasks/*`、`orchestrator/v1/state/*` 下现存工作区变动：非本单产生，不纳入、不回退、不提交。
- 既有结案记录、纲领正文、台账历史回合：未改写。

## 5. 监督三项逐项闭合（E2）

| 项 | 派单要求 | 判定 | 证据/位置 |
|---|---|---|---|
| 1 | `sign close` 交付在场校验 | 本单已覆盖/补齐 | `orchestrator/v1/orchestrator.py` `cmd_sign` close 分支：先 `find_deliverable(...)`；缺失则 `close_rejected_no_delivery` 打回 test。测试：`test_dsdev295_r3_close_requires_delivery_and_review_evidence`（缺交付+缺复核、缺交付免复核）均拒绝且不进 done。 |
| 2 | `sign_gate` 结构化判定（避免 PASS 后说明性 FAIL/BLOCK 误拦） | 本单已覆盖/补齐 | `orchestrator/v1/sign_gate.py` 新增 `_conclusion_value` + `has_blocking_verdict`；只读“## 结论/结论字段”结论值，`FAIL/BLOCK` 明确值才阻断。`orchestrator.py` close 用 `sign_gate.has_blocking_verdict(text)` 替代旧 `re.search(r"FAIL|BLOCK", verdict_blk)`。测试：`TestR11Verdict.*`、`test_dsdev295_r1_*`、`test_dsdev295_r2_*`。 |
| 3 | `doc_maintenance_check` 日期解析（回合标题行解析，避免正文历史日期污染） | 本单已覆盖/补齐 | `scripts/doc_maintenance_check.py` `_last_round_date` 仅匹配 `^## 回合 <...> · YYYY-MM-DD ...` 标题行；`check_ledger` 不再扫描正文日期。测试：`tests/test_doc_maintenance_check_dsdev295.py` 两个用例（正文/伪标题污染、标题无日期不误采信正文）。 |

## 6. 测试与命令证据（E3/E4）

### 6.1 基线（修复前）
- 命令：`.venv/bin/python -m pytest -q orchestrator/v1/test_sign_gate.py orchestrator/v1/test_state_map.py orchestrator/v1/test_done_guard.py orchestrator/v1/tests/test_accept_routing_079.py orchestrator/v1/tests/test_three_read_077.py orchestrator/v1/tests/test_three_read_078.py orchestrator/v1/tests/test_three_read_085_shorthand.py orchestrator/v1/tests/test_r11_exempt_channel_083.py orchestrator/v1/tests/test_min_loop_contract.py`
- 结果：`117 passed, 4 subtests passed in 1.41s`
- 日志：`data/dsdev295/baseline-affected-tests-venv.log`

环境说明（原样）：`python3 -m pytest ...` 在系统 python3 下失败（`No module named pytest`），日志见 `data/dsdev295/baseline-affected-tests-python3.log`；`python` 不存在，见 `data/dsdev295/baseline-affected-tests.log`。后续按仓库现有 `.venv` 执行 pytest。

### 6.2 红测（先暴露缺口）
- 命令：`.venv/bin/python -m pytest -q orchestrator/v1/test_sign_gate.py orchestrator/v1/tests/test_min_loop_contract.py tests/test_doc_maintenance_check_dsdev295.py`
- 结果：`10 failed, 26 passed, 4 subtests passed in 0.99s`
- 失败点：缺少 `sign_gate.has_blocking_verdict`（预期红测）；close 仍被 PASS 后说明性 FAIL/BLOCK 误拦；R2 测试先暴露测试夹具问题后已修正；R3 缺交付未拦；doc_maintenance_check 被正文/伪标题日期污染。
- 日志：`data/dsdev295/red-tests-before-fixes.log`

### 6.3 绿测（修复后）
- 命令：`.venv/bin/python -m pytest -q orchestrator/v1/test_sign_gate.py orchestrator/v1/tests/test_min_loop_contract.py tests/test_doc_maintenance_check_dsdev295.py`
- 结果：`32 passed, 8 subtests passed in 0.81s`
- 日志：`data/dsdev295/final-targeted-tests.log`

- 命令：`.venv/bin/python -m pytest -q orchestrator/v1/test_sign_gate.py orchestrator/v1/test_state_map.py orchestrator/v1/test_done_guard.py orchestrator/v1/tests/test_accept_routing_079.py orchestrator/v1/tests/test_three_read_077.py orchestrator/v1/tests/test_three_read_078.py orchestrator/v1/tests/test_three_read_085_shorthand.py orchestrator/v1/tests/test_r11_exempt_channel_083.py orchestrator/v1/tests/test_min_loop_contract.py tests/test_doc_maintenance_check_dsdev295.py`
- 结果：`125 passed, 8 subtests passed in 1.21s`
- 日志：`data/dsdev295/affected-tests-after-fixes.log`

- 命令：`.venv/bin/python -m pytest -q orchestrator/v1 tests/test_doc_maintenance_check_dsdev295.py`
- 结果：`135 passed, 8 subtests passed in 1.53s`
- 日志：`data/dsdev295/full-orchestrator-and-doc-tests.log`

### 6.4 只读 doc_maintenance_check
- 命令：`.venv/bin/python scripts/doc_maintenance_check.py`
- 结果（摘录）：`【3. 台账新鲜度】✅ OK`；`结论：台账末回合 2026-12-11（0 天前），新鲜`；总计 `2 项需处理 / 3 项正常`（另两项 WARN 为既有索引差异/工作区未提交变动提示，非本单引入）。
- 日志：`data/dsdev295/final-doc-maintenance-check.log`

## 7. 反例/风险门槛（R1-R4）

| 项 | 结果 | 证据 |
|---|---|---|
| R1 PASS 后说明性 FAIL/BLOCK 不误拦（#616/PM-1295） | PASS | `test_dsdev295_r1_pass_with_explanatory_fail_block_not_blocked`；`sign_gate` 纯逻辑 `test_pass_with_post_conclusion_explanation_not_blocking`。 |
| R2 真实 FAIL/BLOCK 结论必须阻断 | PASS | `test_dsdev295_r2_real_fail_or_block_verdict_is_blocked`（FAIL/BLOCK 两子例）；`sign_gate` 纯逻辑 `test_explicit_fail_or_block_verdict_is_blocking`。 |
| R3 缺交付/缺复核证据必须拒绝且不假结案 | PASS | `test_dsdev295_r3_close_requires_delivery_and_review_evidence`（缺交付+缺复核；有交付缺复核；免复核缺交付）；`test_k2b_close_without_report_is_rejected` 原有契约仍过。 |
| R4 台账正文历史日期不污染回合日期判断 | PASS | `tests/test_doc_maintenance_check_dsdev295.py::test_check_ledger_uses_last_round_heading_date_not_body_dates`；`test_check_ledger_warns_when_only_body_has_dates`；实跑 doc_maintenance_check 台账新鲜度 OK。 |

## 8. 无行为回退说明（E4）
- three_read / r11_exempt / sign / accept 路由 / state_map 既有受影响测试全部通过（见 6.3）。
- r11_exempt 免复核链路：`test_r11_exempt_channel_083.py` 通过；新增“免复核但缺交付仍拒绝”用例通过（不放宽为无证据结案）。
- close 既有链路：`test_min_loop_contract.py` 原 K2（PASS 放行）与 K2b（缺复核拒绝）通过。
- doc_maintenance_check 仍为只读脚本；本单只收窄日期来源（标题行）不改变其它检查项输出结构。

## 9. 文档/契约同步（E5）
- 已同步代码内契约注释：`sign_gate.has_blocking_verdict` docstring 明确“只读约定结论字段/段落，不扫正文”；`orchestrator.cmd_sign` close 注释明确“先交付件、后复核报告与结构化结论”。
- 未修改纲领正文/流程定义；本单交付件记录行为收口与证据。

## 10. 证据清单（data/dsdev295，非空）
- `baseline-affected-tests-venv.log` / `baseline-affected-tests-python3.log` / `baseline-affected-tests.log`
- `red-tests-before-fixes.log`
- `partial-tests-orchestrator-sign-gate.log` / `partial-tests-doc-maintenance.log`
- `final-targeted-tests.log` / `affected-tests-after-fixes.log` / `full-orchestrator-and-doc-tests.log` / `final-test-summary.txt`
- `baseline-doc-maintenance-check.log` / `final-doc-maintenance-check.log`
- `scope-diff-before.patch` / `final-scope-diff.patch` / `scope-status.txt` / `scoped-name-status.txt`
- `command-index.txt` / `coverage-notes.txt` / `evidence-ls.txt` / `evidence-stat.txt`

## 11. Git/环境事实
- 未执行 `git add/commit/push`，未回退他人改动。
- `git diff --name-only`（作用域内）显示 pre-existing：`orchestrator/v1/orchestrator.py state_map.py three_read.py test_sign_gate.py tests/test_r11_exempt_channel_083.py tests/test_three_read_077.py`；本单新增未跟踪：`tests/test_doc_maintenance_check_dsdev295.py`、`data/dsdev295/` 证据。
- `scripts/doc_maintenance_check.py` 在本单修复后出现在作用域 diff（本单改动）。
- 工作区另有大量与本单无关的未提交/未跟踪变更（含 orchestrator/v1/sessions PENDING 删除等）；本单未触碰。

## 12. 回复
- 已通过 `orca orchestration reply --id msg_f700a5f92072` 回复 PM，摘要含交付件路径、证据目录、实测结果与 R11/PM 待办边界。
