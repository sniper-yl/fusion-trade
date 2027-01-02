# 复核报告：DS-QA-398 · 独立复核 DS-DEV-753（自流转自愈 1/2：死 claimant 回收）· 测试质量

结论：PASS——C1–C8 阻塞判据全通过、R1–R3 反例无违反、粗评 4 条 caveat 复核成立且均非阻断；父单交付可采信。

- 单号：DS-QA-398（#804）｜被复核单：DS-DEV-753（#803）｜attempt 1｜角色：测试质量（QA）｜R11 独立复核
- 复核对象：`scripts/queue_monitor.py`（改 5 个 hunk）+ `orchestrator/v1/tests/test_dev753_resident_claimant_reclaim.py`（新增 223 行）
- 复核方式：纯只读复跑 C1–C8 + 沙箱行为表 + 独立证据落 `虚拟团队/流转/_evidence/DS-QA-398-R11/`（只增不删）；未改代码、未写库、未 `git add`。
- 解释器：Python 3.14.10（E0）

## 一、G-4 在库交付物指纹（复核起点，6/6 一致，E1）

| 路径 | size（字节） | MD5 | 核对 |
|---|---|---|---|
| `虚拟团队/流转/_queue/outbox/DS-DEV-753.1/交付-DS-DEV-753-自流转自愈-死claimant回收-开发.md` | 11626 | `60efed0d87d1ef4991dc117399f1de53` | ✅ |
| `虚拟团队/流转/_queue/outbox/DS-DEV-753.1/patch-DS-DEV-753-自流转自愈-死claimant回收.patch` | 15435 | `ad6f9b2d466da5aa0b0f32e91aaca025` | ✅ |
| `虚拟团队/流转/_queue/outbox/DS-DEV-753.1/DONE_DS-DEV-753.md` | 255 | `deec43ff45a710dd7ba7fb4b831bcda0` | ✅ |
| `虚拟团队/流转/交付-DS-DEV-753-自流转自愈-死claimant回收-开发.md` | 11921 | `bbb7a7d3cc28f71c6564b2b78bfd413c` | ✅ |
| `虚拟团队/流转/patch-DS-DEV-753-自流转自愈-死claimant回收.patch` | 15435 | `ad6f9b2d466da5aa0b0f32e91aaca025` | ✅ |
| `虚拟团队/流转/粗评-DS-DEV-753-自流转自愈-死claimant回收-PM.md` | 3528 | `66da752fe562c02135e9f860db9617ee` | ✅ |

## 二、C1–C8 阻塞判据（E1–E10）

| 判据 | 实测 | 判定 |
|---|---|---|
| C1 manifest/DONE/证据在位 | manifest 2/2 与 §一一致（交付 11626/`60efed0d…`、patch 15435/`ad6f9b2d…`）；DONE 在位（255 B）；`_evidence/DS-DEV-753/` 10/10（E1–E7 + e1_root_cause.py / replay_dead_reclaim.py / e7_patch_apply_check.py）；E1 `ALL_OK=True` | PASS |
| C2 patch 基线 & 范围 | 干净 HEAD（`8e1b52fa`）导出后 `git apply --check` rc=0；patch 恰 2 文件（queue_monitor 脚本 + 新增测试）；应用后新测试与工作区逐字节一致；5 个 hunk 的「新侧连续块」在工作区全部 `found=True`；`diff(patched, workspace)` 恰 3 个 hunk（他单改动），与 patch 新增行 overlap=0；E2 `ALL_OK=True` | PASS |
| C3 根因证据 | 复跑父单 e1_root_cause 脚本 rc=0；HEAD 版 `probe_claimant` 对 `dev-resident-1516/0600/0654`、`de-main-20270102`（租约未到期）全部返回 `None`（`HEAD_all_None=True`），HEAD `SESSION_CLAIMANT_RE` 对四形态均 `False`（不可判→保留租约）；claim 日志常驻 claimant 实样 27 条（含 `dev-resident-1516`、`de-main-20270102`）；E3 `ALL_OK=True` | PASS |
| C4 修复正确性 & 契约不变 | 独立沙箱行为表 29 项 0 失败（E4）：死 claimant（心跳缺失/过期或租约过期）→ False；活会话（role 心跳新鲜）→ True；`hand@*`→None、`sid-*`/`codebuddy-*` 心跳+租约、`pid-*` cmdline、空→None 逐条不变；`lease_renew_round` 对 resident 新鲜心跳续期、心跳过期不续期（与 `sid-*` 一致）；`reclaim_dead_round` 死→回 inbox（attempt 不变、claimant 清除）、活→不回收 | PASS |
| C5 测试与自跑 | 新测试 `pytest … test_dev753_resident_claimant_reclaim.py -q` → 15 passed（rc=0，0.14s）；既有 `test_codebuddy_wakeup_hardening.py -q -k 'not live_claim_blocks_second_wakeup'` → 26 passed, 1 deselected（rc=0）；独立复跑 `replay_dead_reclaim.py` → `[replay] OK: dead reclaimed / alive kept`（死：probe=False → 回 inbox、claimant_present=False、attempt=1；活：probe=True → recs=[]、claimed_kept=True） | PASS |
| C6 只读零触碰 & 边界 | patch 仅 2 文件；patch 内无 orchestrator/v1/orchestrator.py / 台账 / 索引 / 纲领 / SL- 引用；测试与 replay 均 `TemporaryDirectory` + `FT_CODEBUDDY_STATE_DIR`，无生产 `_queue/`/`state/`/`data/` 写模式；声明改动工作区状态 = `M scripts/queue_monitor.py` + `?? …/test_dev753_resident_claimant_reclaim.py`；orchestrator/v1/orchestrator.py、台账、索引均干净；E9 `ALL_OK=True` | PASS |
| C7 报告规范 | 父单 outbox + 根交付件：首行 `# 交付：`、行首 `结论：`、三必答齐、矩阵标记 `rows=7 fp=d77f796daeb686f684646e71e23885f6`；`evidence_gen.py --check` rc=0；矩阵 E1–E7 逐项 mtime/size/MD5 与实物一致（7/7）；E8 `ALL_OK=True` | PASS |
| C8 caveat 核对 | 4 条 caveat 全部复核成立（见 §四，E10 `ALL_OK=True`），均不影响实质结论 | PASS |

## 三、R1–R3 反例（无违反）

| 反例 | 核对 | 结果 |
|---|---|---|
| R1 不覆写原件 | 复核全程只读；父单 outbox 交付/patch/DONE、根交付/patch/粗评 6 个 G-4 原件在复核结束时 MD5 仍与 §一一致；本次复跑输出全部落独立目录 `虚拟团队/流转/_evidence/DS-QA-398-R11/` | 无违反 |
| R2 不碰生产 | 测试/replay 全沙箱（`FT_CODEBUDDY_STATE_DIR` + 临时 Queue）；未动 `orchestrator/v1/orchestrator.py`（patch 不含、工作区干净）与 cron/systemd；未写生产 `_queue/`/`state/`/`data/` | 无违反 |
| R3 不改件 | 未 `git add`/`commit`（staged 列表空）；未改交付/复核/派单字节；未修代码/文档 | 无违反 |

## 四、粗评 §四 caveat 复核（4/4 成立，均非阻断，E10）

1. **queue_monitor.py 工作区混有他单未提交改动**：`git diff HEAD -- scripts/queue_monitor.py` 8 个 hunk vs 本单 patch 5 个 hunk（多 3 个，属 `_batch_content`/`BATCH_ROLES`/`_batches` 批唤醒扩围）；E2 显示这 3 个他单 hunk 与 patch 新增行无重叠 → 本单改动面清晰可分离。
2. **既有测试 1 例环境既败**：`pytest test_codebuddy_wakeup_hardening.py -q` → `1 failed, 26 passed`，失败例正是 `C3SingleFlight::test_c3_live_claim_blocks_second_wakeup`（断言 `poll_single_flight` 不在事件列表，实际出现 `poll_parallel`/`poll_parallel_conflict`）；`config/parallel_dispatch.yaml` `enabled: true` 且 `gray_roles` 含 `qa` → 属并行灰度环境所致，与本单无关。
3. **修复选识别侧 (a)、未改命名侧 (b)**：`RESIDENT_CLAIMANT_RE = r"^(pm|dev|qa|de|ar|guardian|supervisor)-(?:resident|main)-"` 覆盖 `dev-resident-*` 与 `de-main-*`；新测试含 `de-main` 用例 → 识别侧方案成立。
4. **证据归档在 `_evidence/DS-DEV-753/`**：E1–E7 + 3 脚本 10/10 在位，且 E8 复核父单矩阵 7 行指纹与实物一致。

## 五、观察（非阻断）

- `RESIDENT_CLAIMANT_RE` 的角色备选集（`pm|dev|qa|de|ar|guardian|supervisor`）是 `qt.ROLES = ("dev","qa","de","ar")` 的超集，多出角色不影响正确性（无害超集）。
- 未发现阻断性缺陷；C1–C8 全部通过。

## 六、覆盖声明

- 覆盖：C1–C8 全部阻塞判据、R1–R3 反例；证据 E1–E10 覆盖 G-4/基线/根因/行为表/测试/replay/报告规范/边界/caveat。
- 未覆盖：`scripts/queue_monitor.py` 他单 hunk（非本单范围）不做实质复核；未复核 cron/systemd 运行态。

## 七、三必答声明

- **数据口径声明**：只读访问 queue_monitor 脚本、orchestrator/v1/tests/test_dev753_resident_claimant_reclaim.py、父单 outbox 的 _evidence / 粗评 / 交付 / patch（md5 核验）与 `_queue/_log/2027-01-02.jsonl`；沙箱行为表在临时目录（`tempfile.TemporaryDirectory` + `FT_CODEBUDDY_STATE_DIR`）构建 Queue 与心跳文件；未写库、未改表、未写生产 `_queue/`/`state/`/`data/`。
- **指标来源声明**：`6/6`、`2/2`、`10/10`、`15 passed`、`26 passed, 1 deselected`、`29 checks / 0 failed`、`git apply --check rc=0`、`evidence_gen --check rc=0` 均为 `.venv/bin/python` 实跑输出原文（E1–E10 产物）；矩阵由 evidence_gen 脚本实跑 commands.json 生成（含解释器行 3.14.10）。
- **未成交·未执行记录声明**：本复核为只读复核，无交易/委托/成交；未执行任何下单、写库或生产写入动作；未改 `data/trials_ledger.json`。

## Evidence Matrix

<!-- evidence_gen:v1 rows=10 fp=c75c7499a3ef6add16a24cde98d0081d -->

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | .venv/bin/python -V | 3.14.10 | 虚拟团队/流转/_evidence/DS-QA-398-R11/E0_interpreter.txt | 1798877740 | 42 | b5289f2a2e2fb45b89ffbd7079b0c91a |
| E1 | .venv/bin/python 虚拟团队/流转/_evidence/DS-QA-398-R11/e1_g4_manifest.py | [E1_g4_manifest] rc=0，0.1s，首行：OK 虚拟团队/流转/_queue/outbox/DS-DEV-753.1/交付-DS-DEV-753-自流转自愈-死claimant回收-开发.md size=11626 md5=60efed0d87d1ef4991dc117399f | 虚拟团队/流转/_evidence/DS-QA-398-R11/E1_g4_manifest.txt | 1798877781 | 1551 | e4c2aa7938d79f99d9963faf0d56dc90 |
| E2 | .venv/bin/python 虚拟团队/流转/_evidence/DS-QA-398-R11/e2_patch_baseline.py | [E2_patch_baseline] rc=0，0.4s，首行：patch file list: ['orchestrator/v1/tests/test_dev753_resident_claimant_reclaim.py', 'scripts/queue_monitor.py'] | 虚拟团队/流转/_evidence/DS-QA-398-R11/E2_patch_baseline.txt | 1798877781 | 1000 | 7adb79f323556aa8d2e9968408a0b89b |
| E3 | .venv/bin/python 虚拟团队/流转/_evidence/DS-QA-398-R11/e3_root_cause.py | [E3_root_cause] rc=0，0.5s，首行：== 1) re-run parent e1_root_cause.py rc= 0 | 虚拟团队/流转/_evidence/DS-QA-398-R11/E3_root_cause.txt | 1798877782 | 4135 | 2bff1ecdab891ab75c786796ddbecb15 |
| E4 | .venv/bin/python 虚拟团队/流转/_evidence/DS-QA-398-R11/e4_behavior.py | [E4_behavior] rc=0，0.3s，首行：PASS None->None: got=None want=None | 虚拟团队/流转/_evidence/DS-QA-398-R11/E4_behavior.txt | 1798877782 | 1812 | 2fabbae456e4c417298836c8229dff57 |
| E5 | .venv/bin/python -m pytest orchestrator/v1/tests/test_dev753_resident_claimant_reclaim.py -q | [E5_new_tests] rc=0，0.9s，首行：............... [100%] | 虚拟团队/流转/_evidence/DS-QA-398-R11/E5_new_tests.txt | 1798877783 | 229 | aec86d6835a78f1ef14484fe67a3dbf3 |
| E6 | .venv/bin/python -m pytest orchestrator/v1/tests/test_codebuddy_wakeup_hardening.py -q -k 'not live_claim_blocks_second_wakeup' | [E6_existing_tests] rc=0，1.1s，首行：.......................... [100%] | 虚拟团队/流转/_evidence/DS-QA-398-R11/E6_existing_tests.txt | 1798877784 | 278 | e087f7f9308a2caf5dcbbeb577ef1b15 |
| E7 | .venv/bin/python 虚拟团队/流转/_queue/outbox/DS-DEV-753.1/_evidence/DS-DEV-753/replay_dead_reclaim.py | [E7_replay] rc=0，0.2s，首行：[dead] probe_claimant(dev-resident-1516, lease+2h) = False | 虚拟团队/流转/_evidence/DS-QA-398-R11/E7_replay.txt | 1798877784 | 607 | daceaf7b881fef59b94ecdb102a5b8d0 |
| E8 | .venv/bin/python 虚拟团队/流转/_evidence/DS-QA-398-R11/e8_report_spec.py | [E8_report_spec] rc=0，0.2s，首行：== outbox file=交付-DS-DEV-753-自流转自愈-死claimant回收-开发.md | 虚拟团队/流转/_evidence/DS-QA-398-R11/E8_report_spec.txt | 1798877785 | 2338 | b8f2fd666ae4d82bc46f11aa6b067a6a |
| E9 | .venv/bin/python 虚拟团队/流转/_evidence/DS-QA-398-R11/e9_zero_touch.py | [E9_zero_touch] rc=0，0.2s，首行：patch_files= ['orchestrator/v1/tests/test_dev753_resident_claimant_reclaim.py', 'scripts/queue_monitor.py'] | 虚拟团队/流转/_evidence/DS-QA-398-R11/E9_zero_touch.txt | 1798877785 | 899 | d39df16689c6bd496a90f464689636ea |
| E10 | .venv/bin/python 虚拟团队/流转/_evidence/DS-QA-398-R11/e10_caveats.py | [E10_caveats] rc=0，1.3s，首行：caveat1 patch_hunks=5 workspace_hunks=8 extra=3 | 虚拟团队/流转/_evidence/DS-QA-398-R11/E10_caveats.txt | 1798877786 | 988 | d302efd60dec55fa8fc14f409f7eacb5 |
