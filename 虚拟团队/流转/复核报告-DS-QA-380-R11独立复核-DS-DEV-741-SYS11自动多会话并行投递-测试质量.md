# 复核报告：DS-QA-380 · R11 独立复核 DS-DEV-741 SYS-11 自动多会话并行投递 · 测试质量

> **单号** DS-QA-380（#774，系统线）｜**被复核** DS-DEV-741（#773，attempt 1）｜**基线** `master@a6e67e36` + patch `patch-DS-DEV-741-SYS11.patch`｜**施工 worktree** `.worktrees/DS-DEV-741-R11`（R11 只读复核，未改被复核代码）
> **本回合**：首次独立复核｜claim attempt 1｜证据目录 `虚拟团队/流转/_evidence/DS-QA-380/`

## §一 复核结论

结论：PASS_WITH_CAVEAT

> 复核结论：DS-DEV-741（SYS-11 自动多会话并行投递）通过 C1–C9 全部验收判据与 R1–R6 全部反例；沙箱回放证据本会话独立重跑与交付日志逐行一致（归一化时间戳后 diff 为空），25 项单测稳定通过（20 轮重复 0 失败），全量回归 4 failed / 889 passed / 3 skipped / 111 subtests 与基线逐条一致。Caveat（非阻塞）：`test_r5_concurrent_claim_single_winner` 在 20 轮重复中 13 次出现 `PytestUnhandledThreadExceptionWarning`——落败线程在 `queue_ticket.cmd_claim` 的 `iter_tickets` 扫 inbox 时偶发 `FileNotFoundError`（既有代码竞态，非本 patch 改动文件；磁盘断言恒为单 claimant、无双执行，C8 仍满足）；另 worktree 三文件 mtime 与派单 §二表不同（内容 MD5 完全一致，属指纹采集后 worktree 触碰）。

- **数据口径声明**：R11 只读复核，无数据口径变更；未导入/未改动任何业务数据，全流程沙箱在 /tmp 与 worktree 内完成，生产 `_queue`、`alarm.jsonl` 未改（测试副作用已清理并复原 worktree）。
- **指标来源声明**：本单不涉及业务指标来源；pytest 计数、回放日志与指纹核验均为本会话独立实跑，产物见 `虚拟团队/流转/_evidence/DS-QA-380/`。
- **未成交·未执行记录声明**：R11 不产交付代码、不改被复核 worktree 业务代码；除本报告与 `_evidence/DS-QA-380/` 取证外，未执行其他写操作；未扩围、未改灰度开关（`enabled: false` 保持不变）。

## §二 取件指纹与改动面（C1 / R6）

| 件 | 实算 size | 实算 mtime | 实算 MD5 | 结论 |
|---|---|---|---|---|
| `虚拟团队/流转/交付-DS-DEV-741-SYS11自动多会话并行投递-开发.md` | 9067 | 1798692401 | `f1b7c8138d62f9f2b02d4984595b8b3e` | 一致 |
| `虚拟团队/流转/patch-DS-DEV-741-SYS11.patch` | 39168 | 1798692343 | `0dd1c37c7e7d63550b20e40765e10418` | 一致 |
| `.worktrees/DS-DEV-741-R11/scripts/queue_monitor.py` | 92444 | 1798693018 | `aca20aeaf9be5b9eaa8476b443660d7a` | MD5 一致（mtime 为 1798693018，与 §二表 1798692198 不同，内容未变） |
| `.worktrees/DS-DEV-741-R11/config/parallel_dispatch.yaml` | 1088 | 1798693018 | `6a4a1bf49f7f55cf90d946618223303d` | MD5 一致（mtime 同上说明） |
| `.worktrees/DS-DEV-741-R11/orchestrator/v1/tests/test_sys11_parallel_dispatch.py` | 19446 | 1798693018 | `7fb22597efd05d81710a06bf22276667` | MD5 一致（mtime 同上说明） |
| `虚拟团队/流转/_queue/outbox/DS-DEV-741.1/repro_sys11.py` | 6732 | 1798691948 | `8233fce9a3084d15d61680ce24486460` | 一致 |
| `虚拟团队/流转/_queue/outbox/DS-DEV-741.1/logs/replay_sys11.txt` | 5466 | 1798691978 | `22fe3b8d6b9a8b29059fef6fffe7e5f0` | 一致 |

- patch 仅触及 3 个文件（`config/parallel_dispatch.yaml` 新增、`orchestrator/v1/tests/test_sys11_parallel_dispatch.py` 新增、`scripts/queue_monitor.py` 修改）；`git -C .worktrees/DS-DEV-741-R11 apply --check -R` 反打 rc=0；对基线 `a6e67e36` 干净树正打 `apply --check` rc=0。
- 禁改面零改动（worktree `git diff --quiet HEAD` + MD5）：`scripts/model_health.py` `194b697a...`、`config/model_health.yaml` `0a78a61d...`、`scripts/conflict_check.py` `ff9e986d...`、`scripts/queue_ticket.py` `4b59dc07...`、`orchestrator/v1/orchestrator.py` `4b987c93...` 均 UNCHANGED；`data/`、`纲领/`、台账、索引未触。
- 证据：`_evidence/DS-QA-380/E5_fingerprints.txt`。

## §三 C1–C9 逐项复核

| 编号 | 复核结果 | 独立证据 |
|---|---|---|
| C1 | PASS | 7 件指纹逐件实算，6 件 mtime 完全一致、3 件 worktree 文件仅 mtime 差异（MD5 一致）；改动面仅 §二所列 3 文件；patch 正/反打 rc=0 |
| C2 | PASS | `config/parallel_dispatch.yaml` 给 `de 2 / dev 2 / qa 2 / ar 1`、`pm/guardian/supervisor 0`；代码 `PARALLEL_NO_MULTI_ROLES` 硬编码恒 0（配 5 也无效，单测覆盖）；改配置不改代码 |
| C3 | PASS | 并行分支调 `_import_conflict_check`→`pair_conflict`/`load_dispatch`；缺块/非法块 fail-closed 不并行；回放 E2 `skipped.conflict=["DS-QA-902"]` |
| C4 | PASS | 并行规划前调 `apply_circuit`：open → `skipped.circuit` 全落、new_opened=0；half_open → `poll_half_open` 仅放 1 条探活；解除后恢复（回放 E4、E6） |
| C5 | PASS | `enabled: false` 默认关；灰度白名单先 `qa`（`gray_roles: [qa]`）；回放 E5 三票仅投 1 条且 `skipped.gray_off`，与基线单飞一致；未扩围 |
| C6 | PASS | 并行分支冷却 key=`poll\|role\|tid\|attempt` 逐票；单飞路径 `poll_claimed_busy` / `poll_cooldown` 保留；单测覆盖逐票冷却 |
| C7 | PASS | `poll_parallel` 日志含 `role/claimed_live/limit/new_opened/inbox_count/skipped`，跳过原因显式含 `limit/conflict/circuit/cooldown/gray_off`；另有 `poll_parallel_conflict` 留痕 |
| C8 | PASS（附 caveat） | 4 线程并发 claim 同一票 → 磁盘恒单 claimant、无双执行；`test_r5_concurrent_claim_single_winner` 20 轮 0 失败（见 §六 caveat：落败线程偶发 FileNotFoundError 警告） |
| C9 | PASS | 本会话独立重跑 `repro_sys11.py .worktrees/DS-DEV-741-R11`，与交付 `logs/replay_sys11.txt` 归一化时间戳后 diff 为空（`REPLAY_DIFF=IDENTICAL`）：① 2 张不冲突单并行投递 2 条；② 写库重叠冲突串行只投 1 条；③ 上限=2 第 3 张 `skipped.limit`；④ 熔断 open 投递数=0；⑤ 灰度关（enabled:false）3 票只投 1 条零变化对照；另覆盖 half_open 只探活 1 条 |

## §四 R1–R6 反例复核

| 编号 | 反例场景 | 复核结果 |
|---|---|---|
| R1 | 灰度 `enabled: false` 同角色 3 票 | PASS：只投 1 条，`gray_off` 留痕，与基线一致 |
| R2 | 上限=2 时 inbox 3 张不冲突票 | PASS：只投 2 条，第 3 张 `skipped.limit`，不超上限 |
| R3 | 冲突单（writes_tables/external_source/workspace_paths 重叠、`parallel_ok: false`） | PASS：不并行；`poll_parallel_conflict` 留痕；缺/非法 conflict 块 fail-closed |
| R4 | 角色熔断 open 后本轮投递 | PASS：new_opened=0，全票 `skipped.circuit` |
| R5 | 两会话并发认领同一票 | PASS（附 caveat）：单 claimant、无双执行；见 §六 caveat |
| R6 | 改动触及禁改面 | PASS：禁改面零改动，patch 仅 3 文件 |

## §五 全量回归与基线对比

- worktree 修复版全量：`PYTHONPATH=orchestrator/v1:scripts FT_ZCODE_MODE=inline .venv/bin/python -m pytest orchestrator/v1/tests/ -q` → `4 failed, 889 passed, 3 skipped, 1 warning, 111 subtests passed`（113.40s）。
- 4 失败项：`test_done_stage_352.py::TestA4YamlChains::test_a4_agents_yaml_chain_heads`、`test_g4_fingerprint_check.py` 3 项（`verify_pass` / `verify_md5_mismatch` / `verify_size_mismatch`）。
- 基线对照：本会话在 `/tmp` 用 `git archive a6e67e36` 干净树副本（及 worktree 副本回退 3 文件）独立复跑同 2 个测试文件，同为这 4 项失败（4 failed / 17 passed），确认与基线逐条一致、非本单缺陷。
- 25 项 SYS-11 单测：`25 passed`（本会话 20 轮重复 0 失败）。
- 证据：`E2_pytest_sys11.txt`、`E3_pytest_full.txt`、`E4_baseline_4fail.txt`、`E6_concurrency_stability.txt`。

## §六 Caveat 与观察项（非阻塞）

1. **并发 claim 落败线程异常警告（既有竞态，建议另单）**：`test_r5_concurrent_claim_single_winner` 20 轮重复中 13 次出现 `PytestUnhandledThreadExceptionWarning`，落败线程在 `scripts/queue_ticket.py` 的 `iter_tickets(q.inbox)` 读文件时遇 `FileNotFoundError`（另一线程已 `os.replace` 移走票）。磁盘断言每次均只有 1 个 claimant、无双执行，C8 判据满足；但 SYS-11 开启同角色并发认领后该竞态暴露概率上升，建议后续单加固 `iter_tickets`/`cmd_claim`（跳过已移走票而非抛异常）。`queue_ticket.py` 不在本 patch 改动面，不构成打回理由。
2. **worktree 文件 mtime 差异**：派单 §二表记 worktree 三文件 mtime=1798692198，本会话实算 1798693018（内容 MD5 完全一致）。属指纹表采集后 worktree 触碰，不影响 C1 取件一致性判定。
3. **灰度开关**：复核期间未开启灰度、未扩围；`enabled: false` 保持原状。

## §七 复核口径

- 只读复核：未改被复核代码、未判 gate、未签字放行；不把开发自述当独立证据（回放/单测/全量回归均本会话重跑）。
- 全流程沙箱：回放脚本 queue 根建在 /tmp；全量回归产生的 worktree 侧测试副作用（`alarm.jsonl` 追加行、`codebuddy_oneshot/`、`.pytest_tmp`）已复原/清理，worktree 恢复为仅 3 个交付改动文件。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | `.venv/bin/python -V` | 3.14.10 | 虚拟团队/流转/_evidence/DS-QA-380/interpreter.txt | 1798693420 | 7 | 45038e2095c6dfda2831a0faebcf4c87 |
| E1 | `.venv/bin/python .../repro_sys11.py .worktrees/DS-DEV-741-R11 /tmp/qa380_replay.txt` | 6 节回放 PASS，与交付日志 diff 为空 | 虚拟团队/流转/_evidence/DS-QA-380/E1_replay_sys11.txt | 1798693420 | 5466 | 83e39c95584fd4d38e27eb3db2404676 |
| E2 | `pytest orchestrator/v1/tests/test_sys11_parallel_dispatch.py -q` | 25 passed | 虚拟团队/流转/_evidence/DS-QA-380/E2_pytest_sys11.txt | 1798693421 | 2938 | 46d724449b81d4ca23bd4e06ef23e523 |
| E3 | `pytest orchestrator/v1/tests/ -q`（worktree） | 4 failed, 889 passed, 3 skipped | 虚拟团队/流转/_evidence/DS-QA-380/E3_pytest_full.txt | 1798693420 | 8306 | 22a8f9fe8484aaa29eee1b4358f144c6 |
| E4 | `pytest test_done_stage_352.py test_g4_fingerprint_check.py`（基线副本） | 4 failed, 17 passed，与 worktree 4 失败同项 | 虚拟团队/流转/_evidence/DS-QA-380/E4_baseline_4fail.txt | 1798693424 | 4193 | 6dd5d570567b3dd51407cbd163b0136e |
| E5 | 指纹/禁改面/patch 正反打核验 | 7 件 MD5 实算、禁改面 UNCHANGED、正反打 rc=0 | 虚拟团队/流转/_evidence/DS-QA-380/E5_fingerprints.txt | 1798693439 | 1648 | 7e99b9dd840c7127648f6e5035f80f43 |
| E6 | `test_sys11_parallel_dispatch.py -q` ×20 轮 | 0 失败；13/20 轮线程异常警告，恒单 claimant | 虚拟团队/流转/_evidence/DS-QA-380/E6_concurrency_stability.txt | 1798693430 | 450 | 0cdce7ff8c4d6928d21e82a2b1a9e0c4 |

*测试质量 · 2026-12-31 · DS-QA-380 · attempt 1*
