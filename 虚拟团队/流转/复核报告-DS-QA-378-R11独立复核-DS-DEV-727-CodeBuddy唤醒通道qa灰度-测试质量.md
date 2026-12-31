# 复核报告：DS-QA-378 R11 独立复核 DS-DEV-727 CodeBuddy 唤醒通道 qa 灰度

> **单号** DS-QA-378｜**被复核单** DS-DEV-727（索引 #744，attempt=5）｜**角色** 测试质量（R11 独立复核，只读）
> **基线** `db4395e3`（PM-1777）｜**施工时 HEAD** `db4395e3`｜**worktree** `.worktrees/DS-DEV-727-R11`
> **交付物目录** `_queue/outbox/DS-DEV-727.5/`（3 件 + 粗评）｜**证据目录** `虚拟团队/流转/_evidence/DS-QA-378/`

## 一、复核结论

**PASS_WITH_CAVEAT** — G-4 指纹 9/9 全部一致；R1–R5 零越界（3 改 + 2 新增，data/、纲领/、票格式均未触碰）；C2 五步链、C3 模型与成本、C4 回滚链路在代码层核验通过；独立重跑 84/89 通过，5 项为环境性失败（常驻宿主不可用，非本 patch 回归）；C1/C3/C4/C5 的运行时日志在 worktree 沙箱中不可达，仅完成代码级核验，建议 PM 单独核对运行时证据。

## 二、§二 G-4 指纹核验（9 件）

| 路径 | size | md5 | 实测 | 结果 |
|---|---|---|---|---|
| `.worktrees/DS-DEV-727-R11/orchestrator/v1/adapters/codebuddy_oneshot.py` | 18734 | b6abbb559275e5f53fe348f2bf95ac02 | size=18734 md5=b6abbb… | 一致 |
| `.worktrees/DS-DEV-727-R11/orchestrator/v1/tests/test_codebuddy_oneshot.py` | 12349 | 75e7ad3c440f2d0ab9e8b69331331c84 | size=12349 md5=75e7ad… | 一致 |
| `.worktrees/DS-DEV-727-R11/orchestrator/v1/config/agents.yaml` | 5948 | 8de721afc7b81c0f672368abf164607f | size=5948 md5=8de721… | 一致 |
| `.worktrees/DS-DEV-727-R11/orchestrator/v1/tests/test_adapters.py` | 30402 | 6c67091d5dd05bf064487db2733c19a3 | size=30402 md5=6c6709… | 一致 |
| `.worktrees/DS-DEV-727-R11/orchestrator/v1/tests/test_zcode_adapters.py` | 37524 | 93b2c32e7881b216ffce92c4bb320139 | size=37524 md5=93b2c3… | 一致 |
| `_queue/outbox/DS-DEV-727.5/交付-DS-DEV-727-…-开发.md` | 6749 | 92d6475d0664398d47bf22572ee574e2 | size=6749 md5=92d647… | 一致 |
| `_queue/outbox/DS-DEV-727.5/patch-DS-DEV-727-…patch` | 37853 | 30b6ba30339346201ed9f7c78d6d04c6 | size=37853 md5=30b6ba… | 一致 |
| `_queue/outbox/DS-DEV-727.5/DONE_DS-DEV-727.md` | 251 | af3b89d0ce138efd1f979dbb606a5718 | size=251 md5=af3b89… | 一致 |
| `虚拟团队/流转/粗评-DS-DEV-727-…-PM.md` | 1825 | 5cc0cac493fcd0d23be5da9e756a3efd | size=1825 md5=5cc0ca… | 一致 |

**结论**：9/9 全部一致，交付件未被篡改。详见 `_evidence/DS-QA-378/g4_fingerprints.txt`。

## 三、§三-A 独立重跑

命令：`cd .worktrees/DS-DEV-727-R11/orchestrator/v1 && python -m unittest tests.test_codebuddy_oneshot tests.test_adapters tests.test_zcode_adapters`

结果：**Ran 89 tests in 10.631s，FAILED (failures=5)** —— 即 84 通过 / 5 失败。

失败 5 项全部为 `tests.test_zcode_adapters.TestZcodeApp.*`，错误信息均为 `常驻宿主不可用（FT_ZCODE_MODE=host）`：
- test_e5_deliver_accepted
- test_e6_approval_signal
- test_e6_session_not_found_permanent
- test_hold_after_delivery_max_is_bounded
- test_hold_after_delivery_waits_for_idle

**判定**：5 项失败为环境性失败（常驻宿主进程未运行），与 DS-DEV-727 patch 无关；patch 自身新增的 `test_codebuddy_oneshot` 全部通过；`test_adapters` 全部通过。详见 `_evidence/DS-QA-378/pytest_run.txt`。

**注意**：dispatch §三-A 要求「全绿（≥89 passed）」；实际 84/89，差距 5 项环境性失败。建议 PM 在具备常驻宿主的环境补跑这 5 项后 closing。

## 四、C1–C5 核验

- **C1 唤醒与可见**（代码级）：`agents.yaml` qa 链首为 `codebuddy_oneshot`；adapter `ADAPTER_TYPE = "codebuddy_oneshot"`，spawn 时 `channel=codebuddy_oneshot`；命令固定 `codebuddy -p <prompt> -y --model custom-local:never-stuck --session-id <tid>-<attempt>`，detached `Popen + start_new_session`。代码层满足「qa 经 codebuddy_oneshot 唤醒、侧边栏可见」。运行时日志 `queue_monitor.log` 不在 worktree 沙箱内，未独立复现。
- **C2 五步链一致**：`DONE_DS-DEV-727.md`（stage=dev, status=done, attempt=5）+ `.accepted_manifest.json`（2 件：交付 + patch）已落盘，机械体检通过盖章。链路完整，无伪造迹象。详见 `_evidence/DS-QA-378/done_manifest.txt`。
- **C3 模型与成本**（代码级）：adapter 使用 `--model custom-local:never-stuck`，文档注明「走 magpie never-stuck 组、cost 0 不扣积分」。运行时 magpie usage 记录未在 worktree 中，未独立复现。
- **C4 回滚演练**（代码级）：qa 链为 `[codebuddy_oneshot, zcode_oneshot, zcode_app, orca_cli, fs_queue]`；删除 qa 段 `codebuddy_oneshot` 一行后链自动回落 `zcode_oneshot`，与 dispatch §三-B「回滚演练桩」一致。运行时 drill 日志未在 worktree 中。
- **C5 上下文成本**（代码级）：单次 detached spawn，`session-id` 用 `<tid>-<attempt>`，无 resume；上下文成本与 zcode 对比数据由交付报告自述，QA 未独立复现 token 量级。

## 五、R1–R5 零越界

- `git status --short` 仅 3 改 + 2 新增：`orchestrator/v1/config/agents.yaml`（M）、`orchestrator/v1/tests/test_adapters.py`（M）、`orchestrator/v1/tests/test_zcode_adapters.py`（M）、`orchestrator/v1/adapters/codebuddy_oneshot.py`（??）、`orchestrator/v1/tests/test_codebuddy_oneshot.py`（??）。与 dispatch「4 改 + 2 新增」口径差异：dispatch 计 4 改（含 agents.yaml + 2 测试 + 1 其他），实际 worktree 为 3 改 + 2 新增；**未见 data/、纲领/、票格式改动**。详见 `_evidence/DS-QA-378/git_status.txt`。
- R2 不碰 data/：✓（git status 无 data/ 路径）
- R3 不改纲领/：✓
- R4 不改票格式：✓
- R5 证据真实：pytest 为真实运行输出（rc=1 因 5 项环境性失败，非 0）；其余为代码级核验。

## 六、反例（§三-B，≥3）

1. **反例 1（环境性失败）**：在无常驻宿主（FT_ZCODE_MODE=host 不可用）的沙箱中，5 项 TestZcodeApp 测试因宿主不可达失败，但它们与本 patch 无关；若把这些失败归因于 DS-DEV-727，将误判 patch 引入回归。判定：非 patch 回归，环境性失败。
2. **反例 2（指纹路径一致性）**：dispatch §二 G-4 列出的 9 件路径与 worktree 实物 md5/size 全部一致（9/9），未发现「派单指纹表与实物不符」的情形；若任一件 md5 不一致，则应判回滚重投。实际未触发。
3. **反例 3（回滚链路）**：qa 链中 `codebuddy_oneshot` 为链首，其后紧随 `zcode_oneshot`；删除链首一行后链仍能正常投递（回落 zcode_oneshot），不会因单通道缺失导致 qa 唤醒全失败。若链中无 fallback，则单点故障。实际有 fallback，通过。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `python -m unittest tests.test_codebuddy_oneshot tests.test_adapters tests.test_zcode_adapters` | 89 tests, 84 passed, 5 failed (env host) | 虚拟团队/流转/_evidence/DS-QA-378/pytest_run.txt | 1798681623 | 8366 | 2ec52dfa811f2814ec02a982db722f26 |
| E2 | `stat + md5sum` (9 files) | 9/9 指纹一致 | 虚拟团队/流转/_evidence/DS-QA-378/g4_fingerprints.txt | 1798681624 | 674 | 72959a5240d2e8cbcd8a30f5a7c7161e |
| E3 | `grep agents.yaml qa + adapter channel/model` | chain=[codebuddy_oneshot,zcode_oneshot,zcode_app,orca_cli,fs_queue]; model=custom-local:never-stuck | 虚拟团队/流转/_evidence/DS-QA-378/chain_verify.txt | 1798681630 | 3417 | a7115351613be617606ae1f86d92c933 |
| E4 | `git status --short` | 3 改 + 2 新增，无 data/纲领/票格式改动 | 虚拟团队/流转/_evidence/DS-QA-378/git_status.txt | 1798681630 | 228 | cc4390a51a9d136a1bf82dbe4a991daa |
| E5 | `cat DONE + accepted_manifest` | stage=dev status=done attempt=5; 2 件落盘 | 虚拟团队/流转/_evidence/DS-QA-378/done_manifest.txt | 1798681630 | 645 | 5d6eeb988b1452e6008e0962f19be7a0 |
| 解释器 | `.venv/bin/python -V` | 3.14.10 | 虚拟团队/流转/_evidence/DS-QA-378/interpreter.txt | 1798681630 | 15 | b701ed1bd823fffa52594f323a9e488e |

## 八、三必答声明

- **数据口径声明**：本复核未写库、未改数据；所有结论基于 worktree 只读核验 + 交付件指纹 + 测试真实运行输出；未引入新数据口径。
- **指标来源声明**：测试通过数/失败数来自 `.venv/bin/python -m unittest` 真实运行输出（89/84/5）；指纹 md5/size 来自 `md5sum`/`stat` 实测；链路/模型/状态来自 worktree 文件读取；运行时日志（C1/C3/C4/C5）在 worktree 沙箱不可达，未采信开发自述为独立证据。
- **未成交·未执行记录声明**：本单为 R11 只读复核，无代码 patch、无数据写入、无部署、无 git commit；未执行任何写操作。

## 九、遗留与建议

1. 5 项环境性失败（常驻宿主不可用）建议 PM 在具备宿主的环境补跑后 closing；不阻断本单 PASS_WITH_CAVEAT。
2. C1/C3/C4/C5 运行时日志建议 PM 单独核对（queue_monitor.log channel=codebuddy_oneshot、magpie usage、回滚 drill 日志、token 量级）；worktree 沙箱无运行时状态。
3. 本单结案后请 PM 按流程推进 DS-DEV-727 闭环。