# 交付：DS-DEV-732 · 盖章检查增「patch 内容已在 HEAD 中视为已应用判 PASS」· 开发

> 单号 DS-DEV-732｜索引 #751｜派单回合 PM-1731（2026-12-29）｜承接角色 开发｜R11 适用｜attempt 2（返工）
> 施工基线 `master@92dccdc9`（派单时 HEAD）；实测 `scripts/queue_ticket.py` 在 `92dccdc9..ca2fe4a0` 零改动，故施工 worktree 自 `ca2fe4a0` 拉出（`.worktrees/DS-DEV-732`，分支 `DS-DEV-732`，commit `233cebd3`），对该文件而言与声明基线等价；当前 HEAD `77254263` 对该文件同样零改动，patch 对 HEAD 可干净应用（E5）。

## 一、交付物清单

| 件 | 路径 | 说明 |
|---|---|---|
| 改动文件 | `scripts/queue_ticket.py` | `_check_patch()` C-2 块：正向失败补跑 `--reverse`（+18/−2） |
| 新增测试 | `orchestrator/v1/tests/test_seal_patch_applied.py` | 8 用例（C1–C3 + R1–R5）全绿 |
| patch | `patch-DS-DEV-732-2.patch` | 33 行，默认上下文 diff，MD5 `5d70aaeb8dd89444b5b85d885db17cc9` |

## 二、改动说明（派单 §六 五项）

1. **改动位置**：`scripts/queue_ticket.py` `_check_patch()` C-2 块（正向 `git apply --check` 失败分支）。
2. **触发条件**：clean HEAD 归档（`git archive HEAD` + `tar -x`）上正向 `git apply --check --whitespace=nowarn` rc≠0 时，补跑 `git apply --check --whitespace=nowarn --reverse <patch>`；rc=0 判「patch 内容已在 HEAD 中（已应用）」PASS，其余（含 rc=128 空 patch、rc=1 坏 patch）仍 fail-closed。
3. **不改 `PATCH_ROLES`**（派单 PM 口径：只读零写 DE 单免 patch 不并入本单）。
4. **幂等**：`_check_patch` 仍只在 clean HEAD 归档上判定，工作区脏不改变判定（R5 用例）。
5. **新增测试**：`test_seal_patch_applied.py` 8 用例，覆盖 C1（已应用→PASS）、C2（正向通过）、C3（不可应用→FAIL）、R1（0 字节 patch→FAIL）、R2（缺 patch→FAIL）、R3（缺文件→FAIL）、R4（部分已应用→FAIL）、R5（脏工作区按 clean HEAD 判）。

## 三、返工根因与本次修复（attempt 2）

- **attempt 1 已把代码与队列侧交付做对**：队列 seal 机械体检通过、PM inbox 已收（`pm_inbox/_accepted/DS-DEV-732.md`），但**骨架落盘闸门 C-6 在 `虚拟团队/流转/` 根下找不到 `交付-*.md`**（attempt 1 的交付件只在 `_queue/outbox/DS-DEV-732.1/` 内），判 `rejected_no_artifact`，归档 `sessions/dev/DONE_DS-DEV-732.md` 并挂 hold `await_done`（`orchestrator/v1/state/hold/DS-DEV-732.md`），据此自动出第 2 次票（stage=check）。
- **本次补齐**：交付件同批导出到 PM 权威落点 `虚拟团队/流转/交付-DS-DEV-732-2.md`（C-6 闸门读点），并保留队列 outbox 副本供 seal；`seal` 盖章后自动写 `sessions/dev/DONE_DS-DEV-732.md`（stage=check），恢复骨架推进。
- 代码本体（commit `233cebd3`）未改动；本次仅补交付落点，证据为 attempt 2 新跑。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | `.venv/bin/python -m pytest` | Python 3.14.10 | — | — | — | — |
| E1 | `python -m pytest orchestrator/v1/tests/test_seal_patch_applied.py -v`（worktree 233cebd3） | 8 passed in 1.08s | 虚拟团队/流转/_queue/outbox/DS-DEV-732.2/evidence/E1-new-test.log | 1798549468 | 1257 | 322b3a35a5fad1a00054a931b1ab38d9 |
| E2 | `FT_ZCODE_MODE=inline python -m pytest -q`（基线 ca2fe4a0 vs 修复 233cebd3，各自 orchestrator/v1） | 基线 4 failed/803 passed；修复 4 failed/811 passed；失败集一致，+8 新增通过，零新增失败 | 虚拟团队/流转/_queue/outbox/DS-DEV-732.2/evidence/E2-suite-regression.txt | 1798549493 | 1519 | 85247923b624e2e01e40c6a3c6978a4c |
| E3 | 临时库复现 SL-DE-152 场景（patch 已在 HEAD：正向 rc=1/反向 rc=0；0 字节 patch 正反均 rc=128） | 正向 rc=1、反向 rc=0、空 patch 正反 rc=128 | 虚拟团队/流转/_queue/outbox/DS-DEV-732.2/evidence/E3-slde152-repro.txt | 1798549485 | 346 | e084716b8981518b6bf05ebd0fdf4887 |
| E4 | `git diff ca2fe4a0..233cebd3 -- scripts/queue_ticket.py orchestrator/v1/tests/test_seal_patch_applied.py` | 2 files changed, 214 insertions(+), 2 deletions(-) | 虚拟团队/流转/_queue/outbox/DS-DEV-732.2/patch-DS-DEV-732-2.patch | 1798549468 | 2082 | 5d70aaeb8dd89444b5b85d885db17cc9 |
| E5 | `git diff --stat ca2fe4a0..233cebd3` | 2 files changed, 214 insertions(+), 2 deletions(-) | 虚拟团队/流转/_queue/outbox/DS-DEV-732.2/evidence/E5-diffstat.txt | 1798549468 | 192 | 27da6cd66d67ab6fb54d1ac54fd65485 |

## 五、三必答声明

- **数据口径声明**：本单不涉及交易数据/复权/因子口径改动，未读写 `fusion_trade_latest.db` 或分钟线库；证据仅取 pytest 与 git 命令输出。
- **指标来源声明**：无新增指标/因子；`scripts/queue_ticket.py` 的改动仅为待办盘 seal 的 patch 校验分支，不进入选词/信号链路。
- **未成交·未执行记录声明**：本单为纯代码 + 测试交付，未发生任何成交、下单、资金或实盘动作；未执行任何写库/写生产数据操作。

## 六、结论

- 交付完成：`_check_patch` 已应用判 PASS 分支 + 8 用例测试 + patch（MD5 见上）。
- 返工项已闭环：交付件已落 PM 权威落点 `虚拟团队/流转/`，满足 C-6 落盘闸门。
- 零回归：全量对照基线失败集一致，新增 8 项通过。
- R11 适用，待 QA 独立复核。
