# 复核报告：DS-QA-367 · R11 独立复核 DS-DEV-731 queue_monitor 接 CodeBuddy 通道 + CODEBUDDY_BIN 注入

> **单号** DS-QA-367｜**索引** #753｜**被复核单** DS-DEV-731（#749）· 第 1 次
> **复核人** 测试质量（R11 独立复核，只读）｜**日期** 2026-12-29
> **独立性声明**：本报告由测试/质量会话独立产出，不采信开发/PM/守门人自述；所有数字/结论均由复核方独立重跑或构造探针得到，附可复跑证据。
> **结论**：**PASS_WITH_CAVEAT** —— C1–C5 与反例 R1–R5 独立复算全部通过；6 条记录性 CAVEAT / 残留风险，均非交付功能缺陷，不阻断。

## 三必答声明

- **数据口径声明**：本次复核只读仓库内文件与 commit `c9c64fee` 干净 worktree 快照，未触碰生产库、未写 `data/`、未改任何在办任务副本；本单不涉及行情/复权字段。
- **指标来源声明**：C1–C5 / R1–R5 判据取 `派单-DS-QA-367` §二原文；所有单测与 A/B 回归均在临时 worktree（`git worktree add --detach /tmp/qa367/...`，复核后已 remove）实跑，结果如下。
- **未成交·未执行记录声明**：本单为只读复核，无交易/下单动作；唯一写盘为本复核报告（outbox）与 seal 盖章。

## 一、功能与测试（独立复算）

复跑环境：`.venv/bin/python` → `3.14.10`；`interpreter_version_check.py` 对交付件 PASS。

| 判据 | 独立复算 | 判定 |
|---|---|---|
| C1 通道接线 | commit `c9c64fee` 仅 5 文件（`scripts/queue_monitor.py` +94 行、`orchestrator/v1/tests/test_codebuddy_poll_channel.py` 新增 12 用例、patch、交付件、建议件）；干净 worktree 定向 `pytest tests/test_codebuddy_poll_channel.py -q` → `12 passed`；`poll_role` 对链首 `codebuddy_oneshot` 先走 `_codebuddy_spawn`，失败追加 zcode 链；非 qa 角色当前 agents.yaml 仅 qa 有 `codebuddy_oneshot`（grep 仅 line 50），`test_c1_non_qa_chain_unchanged`/`test_r3_non_qa_never_codebuddy` 通过 | PASS |
| C2 CODEBUDDY_BIN 注入 | `_resolve_codebuddy_bin` env→`_CODEBUDDY_KNOWN_BIN`→`shutil.which`；`_spawn_env` 仅在未设时注入，显式指名（含坏路径）不覆盖；`_spawn_env` 保留 729 的 `.venv/bin` 最前；C2/C4 四个用例通过 | PASS |
| C3 真实唤醒实测 | E1–E6 逐件实算 MD5/size 与交付件证据矩阵一致；E4 `poll-qa-real.log`（103 B，`88ecd455…`）为真实会话回复「没有待领的票…待命」；E5 会话 jsonl 真实落盘于 `~/.codebuddy/projects/.../qa-poll-20261229T200553.jsonl`（7 行，无 `cost` 字段，`model=never-stuck`），会话目录含 `tool-results/`；E6 `poll-qa-fallback.log`（202 B，`bc20448f…`）存在 | PASS_WITH_CAVEAT（见 CAVEAT 1/2） |
| C4 证据矩阵与解释器 | 证据矩阵七列完整，含 `解释器` 行 `3.14.10`；E1 `7f183a0e…`/62525 与 `git show c9c64fee:scripts/queue_monitor.py` 实算一致；E2 `966b8128…`/10774；E3 `d4edb3c5…`/2313；E4 `88ecd455…`；E5/E6 一致 | PASS |
| C5 全量回归与边界 | 干净 A/B：父提交 `beb90f80` → `8 failed / 719 passed / 3 skipped`；`c9c64fee` → `8 failed / 731 passed / 3 skipped`；两侧失败集逐条相同（`test_g4_fingerprint_check` 3 条 + `test_zcode_adapters` 5 条，均为 worktree 环境既有失败），净增 +12 通过（= 新测试文件 12 条）；commit 未改 `codebuddy_oneshot.py` / `agents.yaml` / `loader.py`（`git diff 0f68ade6 c9c64fee --` 三文件 0 行），未写 `data/`、未改纲领正文 | PASS |

### A/B 失败集（逐条相同）

- `test_g4_fingerprint_check.py::test_dump_existing_tid`
- `test_g4_fingerprint_check.py::test_verify_pass`
- `test_g4_fingerprint_check.py::test_verify_size_mismatch`
- `test_zcode_adapters.py::TestZcodeApp::test_e5_deliver_accepted`
- `test_zcode_adapters.py::TestZcodeApp::test_e6_approval_signal`
- `test_zcode_adapters.py::TestZcodeApp::test_e6_session_not_found_permanent`
- `test_zcode_adapters.py::TestZcodeApp::test_hold_after_delivery_max_is_bounded`
- `test_zcode_adapters.py::TestZcodeApp::test_hold_after_delivery_waits_for_idle`

## 二、红线与约束（独立复核）

红线逐条：R1 通过（单测沙箱 tempfile，真实 `虚拟团队/`、`data/` 零写入）/ R2 通过（坏 bin 不覆盖，`test_r2_bad_bin_falls_back_with_trace` 留 attempts 痕迹）/ R3 通过（非 qa 链路不变）/ R4 通过（真实会话落盘，E5 可证侧边栏可见）/ R5 通过（`ok=True` 仅在 codebuddy 通道成功时返回，`test_r5_ok_implies_codebuddy_channel`）/ R6 通过 / R7 通过（无库副本、无快照操作）/ R8 通过 / R9 通过 / R10 通过 / R11 通过（本报告独立产出）/ R11.1 通过 / R12 通过。
约束逐条：C1 符合 / C2 符合 / C3 符合 / C4 符合 / C5 符合 / C6 符合 / C7 符合 / C8 符合。
数据抽查：本单不涉及数据填充/插值，无库写。
指标抽查：不涉及。
口径校验抽查：不涉及复权。

## CAVEAT（记录性，不阻断）

1. **E4 日志本身不含通道字样**：`poll-qa-real.log`（103 B）只有会话回复文本，「channel=codebuddy_oneshot」来自 `poll_role` 返回值（单测 + 交付件自述）；真实唤醒由 E5 会话落盘文件与目录佐证，证据链成立但日志不能单独证明通道。
2. **E6 回退日志偏弱**：`poll-qa-fallback.log`（202 B）只含 node ExperimentalWarning 与 `ZCode Built-in skipped (not-due)`，未见 codebuddy 失败详情/attempts 留痕；R2 真实回退证据主要靠单测 `test_r2_bad_bin_falls_back_with_trace`。
3. **交付件 §五 md5 表失真**：施工后写 `7cd43d48…`，E1/独立实算为 `7f183a0e…`；施工前写 `27014482…`，baseline `0f68ade6` 实算为 `0c19978a…`。以 E1/独立复算为准（PM 粗评已记）。
4. **C5 绝对数字与独立复算不一致**：交付件写 `744 passed, 0 failed`，PM 粗评 `3 failed/724P → 3 failed/736P`，独立 worktree 为 `8 failed/719P → 8 failed/731P`；差异属运行环境（干净 worktree 缺部分仓库态），但两侧失败集逐条相同、净增 +12，结论「无新增失败」独立成立。
5. **主仓工作区 `scripts/queue_monitor.py` 已被其他在办任务未提交改动污染**：当前工作区 md5 `e08dd12f…`（含 heartbeat 相关逻辑，92+/20−），与 E1 `7f183a0e…` 不符；本复核基于 commit `c9c64fee` 干净快照，后续提交须避免夹带。
6. **实现为配置驱动而非硬编码 qa**：`_role_poll_head_type` 读 agents.yaml 链首，任意角色链首设为 `codebuddy_oneshot` 即走该通道；当前仅 qa 符合，非 qa 行为不变，与派单「仅 qa」语义等价但范围由配置决定。另 `POLL_CHANNELS_QA` 声明未被 `poll_role` 引用（死声明，无害）；patch 相对 `0f68ade6` 同时包含 729 改动（因基线早于 729），应用到 master 时上下文已含 729。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `git show c9c64fee:scripts/queue_monitor.py` 后 `md5sum` | 62525 B，md5 7f183a0e 与交付一致 | scripts/queue_monitor.py | 1798546377 | 62525 | 7f183a0e0b82fcaa352e642d87df2b45 |
| E2 | `.venv/bin/python -m pytest orchestrator/v1/tests/test_codebuddy_poll_channel.py -q` | 12 passed | orchestrator/v1/tests/test_codebuddy_poll_channel.py | 1798546388 | 10774 | 966b8128cd43a5db305665dfab5481be |
| E3 | `md5sum 虚拟团队/流转/建议-wakeup_env注入CODEBUDDY_BIN-PM落笔.md` | md5 d4edb3c5 一致 | 虚拟团队/流转/建议-wakeup_env注入CODEBUDDY_BIN-PM落笔.md | 1798545683 | 2313 | d4edb3c5dcc11453197e841e2d248c15 |
| E4 | `md5sum outbox/DS-DEV-731.1/evidence/poll-qa-real.log` | 103 B，md5 88ecd455 一致 | outbox/DS-DEV-731.1/evidence/poll-qa-real.log | 1798546240 | 103 | 88ecd4559db4e440ab2a2a8066f9ff29 |
| E5 | 读 `~/.codebuddy/projects/home-super-workbuddy-fusion-trade/qa-poll-20261229T200553.jsonl` | 7 行，无 cost 字段，model=never-stuck，会话目录含 tool-results | outbox/DS-DEV-731.1/evidence/qa-poll-real-session.jsonl | 1798546240 | 7676 | 2a21d0df3c939bd98a6a2bfb2fe91add |
| E6 | `md5sum outbox/DS-DEV-731.1/evidence/poll-qa-fallback.log` | 202 B，md5 bc20448f 一致 | outbox/DS-DEV-731.1/evidence/poll-qa-fallback.log | 1798546240 | 202 | bc20448f5b0874fca6c5d98dc1fe3985 |
| E7 | 干净 A/B：`pytest tests -q` 于 beb90f80 与 c9c64fee | 8F/719P 到 8F/731P，失败集逐条相同，净增 +12 | /tmp/qa367 已 remove | — | — | — |
| 解释器 | `.venv/bin/python -c "import sys;print(sys.version.split()[0])"` | 3.14.10 | — | — | — | — |

## 结论

**PASS_WITH_CAVEAT**：C1–C5、R1–R5 独立复算全部通过；6 条记录性 CAVEAT 不阻断放行结案。
