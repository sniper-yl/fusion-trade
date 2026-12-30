# 复核报告：DS-QA-377 · R11 独立复核 DS-DEV-740（#769）骨架噪音治本（三读读③命名兼容 + 待转发清单 action_for）· 测试质量

> **单号** DS-QA-377（#770，系统线）｜**被复核单** DS-DEV-740（#769）｜**基线** `master@953a4c45`（PM-1780）｜**独立 worktree** `.worktrees/DS-DEV-740-R11`（detached@953a4c45 + patch 应用后，未提交 git）
> **复核角色声明**：本报告由测试质量角色按 `虚拟团队/流转/派单-DS-QA-377-R11独立复核-DS-DEV-740-骨架噪音治本-测试质量.md` 独立复核；全部结论基于本会话实跑与机出指纹，未采信开发/PM 自述，未代写开发/PM 产出。
> **三必答**：
> - **数据口径声明**：本单为 R11 独立复核，只读重跑被复核 worktree 内代码与测试，不写库、不碰 `data/`、不改源码、不写台账/索引/流水；数据口径仅涉及只读复核判据（`order_timing` 的 mtime 时序比较），无成交、无因子、无信号、无回测、无下单。
> - **指标来源声明**：无回测、无因子、无信号、无成交、无下单；指标仅为独立重跑 6 个测试文件 84 passed / 4 subtests（rc=0）、C1–C5 逐条独立复现（rc=0）、G-4 取件指纹 3/3 实核、worktree 相对基线改动范围核查（仅 2 源 + 1 新增测试）。
> - **未成交·未执行记录声明**：本单为纯复核，无任何成交、无任何订单执行、无任何库写入、无任何数据变更；仅只读取证与报告落盘，无成交记录可申报。
> **产出会话声明**：本报告由测试质量角色在本会话独立完成，未由 PM / 开发 / 守门人代写。

## 结论

**PASS_WITH_CAVEAT**。

C1–C4 全部达成，C5 部分达成（见下），R1–R4 零越界，反例门槛 ≥3 条全部消除。被复核交付 `DS-DEV-740` 骨架噪音治本（三读读③命名兼容 + 待转发清单 action_for）通过 R11 独立复核。

- **C1 PASS**：`three_read.read_artifacts` 在「按被审单号直接匹配」之外，能由 `派单-<QA号>-*<被审单号>*` 反解 QA 号补入 reports（去重、仅收同含两号）；复现 `SL-AR-041` reports=1（`qa_order=SL-QA-147`）；原直接匹配路径与时序/污染字段口径不变。
- **C2 PASS**：`_pending_digest.action_for` 按单号段 role 映射会话名（dev→开发会话、qa→测试/质量会话、ar→架构会话），无硬编码「数据工程会话」。
- **C3 PASS**：已认领判定查 `_queue/claimed/<role>/<tid>.*.md`，check/dev 已认领改出「等 DONE」（不再列「转发 PENDING」）。
- **C4 PASS**：inbox 分支用 `state_map` 兼容词表判兼容，兼容则判「—」（不列「注册推进」）；不兼容仍列「注册推进」。
- **C5 部分达成**：相关回归 84 passed / 4 subtests（rc=0）；`SL-AR-041` 不再判「读③ 无 复核报告」drift，但暴露**既有的** R11.1 亚秒时序倒挂（报告 mtime 早于复核单 mtime 同秒亚秒级，被 `order_timing` 严格 `>=` 判 `inverted`）。经实核：patch 仅将该判据代码块**挪位**，`>=` 公式在 `-`/`+` 两侧逐字一致，**未改变判据本身**；亚秒倒挂机制在隔离 flow 复现（report 早 0.2s → inverted），属既有数据侧/判据容差问题，非本单引入，不在本单返工范围，留待 PM 按派单 §四 两选项裁定（登记 SL-QA-147 豁免，或另立单修 R11.1 时序容差）。
- **R1–R4 PASS**：零越界——worktree 相对基线仅 `orchestrator/v1/three_read.py`（M）、`scripts/_pending_digest.py`（M）、`orchestrator/v1/tests/test_dev740_skeleton_noise.py`（新增），不碰 `data/`、不改 `纲领/`、不改票格式、不写台账/索引/流水；证据真实（实际运行输出，rc=0）。
- **反例门槛 PASS**：反例 1（按 QA 号命名 + 被审单号在派单文件名 → 仍判「无复核报告」）已消除；反例 2（`action_for` 硬编码「数据工程会话」/ 已认领仍报「注册推进」）已消除；反例 3（inbox 兼容词误列「注册推进」）已消除；反例 4（改动触及授权外文件）未发生。

**残余观察（不阻塞，留 PM 裁定）**：`SL-AR-041` 整单 drift 原因由「读③ 无 复核报告」变为「R11.1 时序倒挂未在豁免名单」，前者（本单目标）已消除，后者为既有数据侧/判据容差问题（详见 §四-C5）。

## 一、被复核交付边界与指纹

被复核交付件（`_queue/outbox/DS-DEV-740.2/` 4 件）与 worktree 取件 3 件，G-4 逐件实核一致：

| 取件 | size | md5 | 实核 |
|---|---|---|---|
| `.worktrees/DS-DEV-740-R11/orchestrator/v1/three_read.py` | 37995 | `a22169797e4d91fdc8c23dabac9b9804` | ✓ 一致 |
| `.worktrees/DS-DEV-740-R11/scripts/_pending_digest.py` | 13814 | `42625e636b67c878e9a955a8e82aca25` | ✓ 一致 |
| `.worktrees/DS-DEV-740-R11/orchestrator/v1/tests/test_dev740_skeleton_noise.py` | 8040 | `9562ae786482d4074a5c802f38e2846c` | ✓ 一致 |
| `_queue/outbox/DS-DEV-740.2/交付-DS-DEV-740-骨架噪音治本-开发.md` | 8458 | `bce40179eb2a764beaf606d5e470aaf4` | ✓ 一致 |
| `_queue/outbox/DS-DEV-740.2/patch-DS-DEV-740-20261230.patch` | 17795 | `2ab3b76dfb78c3fda120e03a50af1722` | ✓ 一致 |
| `_queue/outbox/DS-DEV-740.2/DONE_DS-DEV-740.md` | 255 | `3de42bc30ecbfedadd4bd01b9c081ab8` | ✓ 一致 |
| `_queue/outbox/DS-DEV-740.2/evidence-DS-DEV-740-tests.log` | 194 | `48073d0ed28d9021ef503e5b17cd5d8d` | ✓ 一致 |
| `虚拟团队/流转/粗评-DS-DEV-740-骨架噪音治本-PM.md` | 2312 | `4032ec7e9ac5ee716815b8bfe370549f` | ✓ 一致 |

worktree 基线确认：`git -C .worktrees/DS-DEV-740-R11 log --oneline -1` → `953a4c45 PM-1780 DS-DEV-733 结案（R11 DS-QA-376 PASS_WITH_CAVEAT）+ #767 结案：05 §十二 形式补齐 + 手工移卡 + 台账/索引`。

## 二、独立重跑与判据复现

### C1–C5 逐条独立复现（隔离 flow，不依赖开发/PM 自述）

全部通过，rc=0（证据 `_evidence/DS-QA-377/qa377_c1c5_run.log`）：

| 项 | 复现结果 | 判据 |
|---|---|---|
| C1 反解 | `SL-AR-041` reports=1，`qa_order=SL-QA-147`（由派单文件名反解） | 通过 |
| C1 反例 | 无派单（仅有复核报告-SL-QA-999）→ reports=0 | 通过（不误吞） |
| C2 映射 | dev→转发 PENDING→开发会话；qa→测试/质量会话；ar→架构会话 | 通过（无硬编码） |
| C3 已认领 | `_queue/claimed/dev/SL-DEV-066.1.md` 存在 → 等 DONE | 通过 |
| C4 inbox | 兼容（暂缓+inbox 对齐）→「—」；不兼容（已派发+未对齐）→「注册推进」 | 通过 |
| C5 亚秒 | report mtime 早 dispatch 0.2s（同秒）→ `order_timing=inverted` | 通过（机制复现） |

### 回归重跑

独立重跑 6 个测试文件（worktree `.worktrees/DS-DEV-740-R11`）：

```
.................................................................... [ 80%]
................                                                         [100%]
84 passed, 4 subtests passed in 1.35s
rc=0
```

（证据 `_evidence/DS-QA-377/qa377_pytest_run.log`；文件：test_three_read_077 / test_three_read_078 / test_three_read_085_shorthand / test_three_read_344 / test_pending / test_dev740_skeleton_noise）

## 三、R11.1 亚秒时序倒挂（既有，非本单引入）——C5 残余观察

被复核交付 §四-C5 记录：修复后 `SL-AR-041` 不再报「无 复核报告」，转而命中 `R11.1 时序倒挂未在豁免名单`。

本会话实核（只读，真实 flow `虚拟团队/流转/`）：

- 主仓真实 flow 两证据件：`复核报告-SL-QA-147-…-测试质量.md` mtime=`1798361879.705928`（12-27 16:57:59），`派单-SL-QA-147-独立复核-SL-AR-041-…-测试质量.md` mtime=`1798361117.881787`（12-27 16:45:17）→ 报告 mtime **晚于** 派单 mtime，`order_timing=ok`（主仓当前未倒挂）。
- 被复核 worktree 内复现（开发 `advance --only SL-AR-041` 同批落盘）：worktree 自身 flow 副本两证据件 mtime 报告 `1798645199.822801` 早于派单 `1798645199.981801`（同秒亚秒，早 0.16s）→ `order_timing=inverted`。
- 机制复现（隔离 flow）：report mtime 早 dispatch 0.2s → `inverted`（严格 `>=` 判据）。

**关键判定**：patch 对该判据仅做**代码块挪位**，`>=` 公式在 `-`/`+` 两侧逐字一致（`item["epoch"] >= o.stat().st_mtime else "inverted"`），**未改变判据本身**。亚秒倒挂属同批落盘时文件系统 mtime 粒度/时序容差问题，**非本单引入**。不阻塞本单通过；留待 PM 按派单 §四 两选项裁定（① 在 `justified_exceptions.json` 登记 `SL-QA-147` 豁免；② 另立单修 R11.1 时序容差，本单不动）。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | `.venv/bin/python -V` | 3.14.10 | `.venv/bin/python` | — | — | — |
| E1 | `.venv/bin/python -m pytest <6 测试文件> -q` | 84 passed, 4 subtests passed；rc=0 | `虚拟团队/流转/_evidence/DS-QA-377/qa377_pytest_run.log` | 1798649891 | 199 | 44110d1851937bb5eb50521c49384822 |
| E2 | `.venv/bin/python` 隔离 flow C1–C5 脚本 | ALL C1-C5 PASS；rc=0 | `虚拟团队/流转/_evidence/DS-QA-377/qa377_c1c5_run.log` | 1798649913 | 706 | b507384007985c9812c6c2aa0f34b584 |
| E3 | `git -C .worktrees/DS-DEV-740-R11 status --short` | `M three_read.py` `M _pending_digest.py` `?? test_dev740_skeleton_noise.py`（仅 2 源+1 测试） | `.worktrees/DS-DEV-740-R11` | 1798645229 | 37995 | a22169797e4d91fdc8c23dabac9b9804 |
| E4 | 只读 `read_artifacts("SL-AR-041")` 主仓真实 flow | reports=1，`order_timing=ok`（主仓 mtime 报告晚于派单） | `虚拟团队/流转/复核报告-SL-QA-147-…-测试质量.md` | 1798361879 | 13282 | 65d9c25bd2531c1a84737b7e00ad75ea |
| E5 | 隔离 flow 亚秒倒挂机制复现 | report 早 dispatch 0.2s → `inverted`（严格 `>=`） | `虚拟团队/流转/_evidence/DS-QA-377/qa377_c1c5_run.log` | 1798649913 | 706 | b507384007985c9812c6c2aa0f34b584 |

> E3–E5 的 mtime/size/MD5 均取实际文件真实值；E3 行 size/MD5 列取 `three_read.py`（与 G-4 一致），mtime 取 worktree 三件共同值。

## 四、零越界与反例

- **R1** 改动范围：worktree 相对基线仅 2 源 + 1 新增测试，无 `data/`、无 `纲领/`、无票格式、无台账/索引/流水改动。
- **R2** 不写台账/索引/流水：本复核未写任何台账/索引/流水。
- **R3** 只读复核：未改源码，未动被复核文件。
- **R4** 证据真实：全部证据为本会话实际运行输出，rc=0（`qa377_pytest_run.log`、`qa377_c1c5_run.log`）。
- **反例 1** 消除：C1 反例复现 reports=0（无派单不误吞）。
- **反例 2** 消除：C2/C3 无硬编码「数据工程会话」、已认领报「等 DONE」。
- **反例 3** 消除：C4 兼容词判「—」不列「注册推进」。
- **反例 4** 未发生：改动未触及授权外文件。

## 五、裁决与后续

- **裁决**：PASS_WITH_CAVEAT。C1–C4 达成、R1–R4 零越界、反例门槛满足；C5 部分达成（「无报告 drift 消除」已达成，R11.1 亚秒时序倒挂为既有问题，非本单引入）。
- **后续**：R11.1 亚秒时序倒挂由 PM 按派单 §四 两选项裁定；本单不返工、不另行修判据。
- **交付边界**：复核报告 + DONE（由 seal 生成）+ 证据目录 `_evidence/DS-QA-377/`，不进 `data/`。

## 六、复核人与时间

- **复核角色**：测试质量（QA）｜**会话**：sid-qa-poll-20261231T004701-674896
- **复核时间**：2026-12-31 00:47（claim）～00:58（本报告）
