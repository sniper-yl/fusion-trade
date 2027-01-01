# 复核报告：DS-QA-389 · R11 独立复核 DS-DEV-746（#784）遗留单自动建单机制 attempt 2（返工） · 测试质量

> 单号 DS-QA-389（索引 #786）｜承接角色：测试质量（R11 独立复核，只读）｜派单回合 PM-1815（2027-01-01）
> 被复核：DS-DEV-746 attempt 2（outbox `DS-DEV-746.2` + worktree `.worktrees/DS-DEV-746-R11b`，基线 `6d25d1de` + patch）
> 解释器：`.venv/bin/python` Python 3.14.10

## 结论

**PASS**（阻塞项 0；C1–C10 全过，R1–R3 全过；无回归，无阻塞遗留项）。

- §十一 三条更正全部到位：① R2 期限严格校验（非法样本 4 条均 `ALERT … missing=期限` 且不建票）；② stdout 字面契约 `ISSUED <单号> -> <票路径>` / `SKIP_DUPLICATE <单号>`；③ ALERT 仅 basename。
- 独立重跑（不采信开发/PM 自述）：patch 在干净基线 `6d25d1de` 上 `git apply --check` rc=0，打后两文件 MD5 与 worktree/主仓一致；pytest 11 passed；`-k overdue` 1 passed；`--once` 默认目录干跑 `scanned=0` rc=0；生产 `inbox/` 与 `orchestrator/v1/state/legacy/` 前后零变化。
- 非阻塞观察 2 条（见 §五），不影响结论。

## §一 取件指纹与改动面（C1）

| 件 | size(B) | mtime | MD5 | 判定 |
|---|---|---|---|---|
| `虚拟团队/流转/_queue/outbox/DS-DEV-746.2/交付-DS-DEV-746-遗留单自动建单-开发.md` | 8359 | 1798796194 | `e88cb9904434c7faa73029d318689166` | 与派单 §二 一致 |
| `scripts/legacy_auto_issue.py`（主仓 = patch 内容） | 8404 | 1798796090 | `05e4c430537215d01d502aae7bb1f23a` | 一致 |
| `tests/test_legacy_auto_issue.py`（主仓 = patch 内容） | 8312 | 1798796138 | `000c259ed41ed4d949456d656b0c9cf3` | 一致 |
| `虚拟团队/流转/_queue/outbox/DS-DEV-746.2/patch-DS-DEV-746-legacy-auto-issue.patch` | 17584 | 1798796164 | `123a096b3e99fa941071d898db42a23b` | 一致 |
| `.worktrees/DS-DEV-746-R11b/scripts/legacy_auto_issue.py` | 8404 | 1798797334 | `05e4c430537215d01d502aae7bb1f23a` | 一致 |
| `.worktrees/DS-DEV-746-R11b/tests/test_legacy_auto_issue.py` | 8312 | 1798796138 | `000c259ed41ed4d949456d656b0c9cf3` | 一致 |

- 改动面：patch 仅 `scripts/legacy_auto_issue.py` + `tests/test_legacy_auto_issue.py` 两个新增文件（`grep "^diff --git"` 2 行）；worktree `git status --porcelain` 仅这两文件 untracked（未跟踪），HEAD `6d25d1dee1399b40d2e9b3019ef7d22940c20323`。
- 10 证据件（E0_interpreter + E1–E9）与 `.accepted_manifest.json`、`DONE_DS-DEV-746.md` 逐件复算一致（见 E1 证据）。

## §二 必核判据 C1–C10

| 编号 | 判据 | 结果 | 独立证据 |
|---|---|---|---|
| C1 | 取件指纹与改动面 | PASS | E1 / E2：逐件 size/mtime/MD5 一致；patch 仅两新增；干净基线 `git apply --check` rc=0、apply rc=0，打后 MD5 `05e4c430…`/`000c259e…` |
| C2 | 接口契约（§一） | PASS | E3：`--once` 必填；`--legacy-dir/--queue-root/--alerts-file` 可用；票面七要素（遗留单号/来源单/遗留项/验收命令/关闭条件/期限/承接角色）齐全、正文标题含「遗留」；幂等键 `<queue-root>/_state/legacy_issued.jsonl` 路径与记录格式未变 |
| C3 | §十一 更正② stdout 字面契约 | PASS | E3：首扫逐字 `ISSUED LEG-900-001 -> <票路径>`；重扫逐字 `SKIP_DUPLICATE LEG-900-001`（无 `legacy=`/`ticket=` 后缀） |
| C4 | §十一 更正③ ALERT 文件名口径 | PASS | E3：`ALERT LEG-901-000.md: missing=期限` 等均仅 basename，无绝对路径 |
| C5 | §十一 更正① R2 期限校验 | PASS | E3：`下周五`、`2027-13-40`、`2027-2-3`、`2027-02-30` 4 条非法样本 → 0 票 + `ALERT … missing=期限` + 报警 JSONL `missing:["期限"]`；合法 `2027-02-01` → 1 票 `ISSUED` |
| C6 | 幂等 | PASS | E3：重扫 `SUMMARY scanned=1 issued=0 skipped=1 alerts=0`，inbox 仍 1 张；`legacy_issued.jsonl` 含 `legacy_id/ticket/at` 记录可查 |
| C7 | 缺字段报警（R1/R2） | PASS | E3：缺 `验收命令`/缺 `承接角色`/缺 `期限` → 0 票 + 逐条 `ALERT <文件>: missing=<字段>` + 报警 JSONL |
| C8 | 混扫隔离与生产零写入（R3） | PASS | E3：好+坏混扫 `scanned=3 issued=2 skipped=0 alerts=1`，好件 2 票、坏件 0 票且互不中断；E5：生产 `_queue/inbox`（0 文件）与 `orchestrator/v1/state/legacy/` 前后 md5 不变 |
| C9 | 测试与回归（A3） | PASS | E4：`pytest tests/test_legacy_auto_issue.py -q` 11 passed rc=0；`-k overdue` 1 passed rc=0；E5：生产空目录干跑 `SUMMARY scanned=0 …` rc=0 |
| C10 | 证据一致性与独立性 | PASS | E6：交付件 `## Evidence Matrix` 11 行（解释器 + E1–E9）列数 7、逐行 size/mtime/MD5 复算全 OK；解释器 3.14.10；三必答字面在位 |

## §三 反例门槛 R1–R3

| 编号 | 门槛 | 结果 | 证据 |
|---|---|---|---|
| R1 | 缺验收命令不建票 + 报警 | PASS | E3：`ALERT LEG-902-001.md: missing=验收命令`，inbox 空 |
| R2 | 缺必填字段 / 期限非法不建票 + 报警 | PASS | E3：缺承接角色 / 缺期限 / 4 条非法期限样本均 0 票 + `missing=<字段>` |
| R3 | 混扫隔离与生产零写入 | PASS | E3 混扫 + E5 生产前后快照不变 |

## §四 独立性声明

- 只读复核：未修改被复核源码、交付件、证据、worktree 内容（worktree 仅两文件 untracked，HEAD 未动）；未写生产库 `data/fusiontrader.db`（本单不涉库/SQL）；未动生产 `_queue/`、`orchestrator/v1/state/`。
- 所有独立复跑均在 `/tmp/qa389` 沙箱（`git archive 6d25d1de` 展开 + `--queue-root`/`--alerts-file` 指向 `/tmp`）进行，结案已清理（E7）。
- 未采信开发/PM 自述：C1–C10 每项均以本次独立命令输出为准；主仓与 worktree 文件 MD5 在复核后复算未变。

## §五 非阻塞观察

1. 缺字段报警中 `期限` 非法与 `期限` 缺失共用 `missing=期限`（同一标签），无法从 stdout 区分「缺失」与「格式非法」；报警 JSONL 同样只记字段名。判据未要求区分，**非阻塞**。
2. `--once` 为 argparse `required=True`，不带该参数直接退出（argparse rc=2），契约只要求 `--once` 入口，**非阻塞**。

## §六 三必答

- **数据口径声明**：本复核只读遗留登记 Markdown、待办盘文本与脚本源码；不读/不写生产库 `data/fusiontrader.db`，不跑 SQL、不做全表扫；所有写入仅限 `/tmp/qa389` 沙箱 `--queue-root`/`--alerts-file`。
- **指标来源声明**：本单不涉行情/因子指标与 IC/RankIC/收益计算；判据全部来自脚本 stdout、票文本、报警 JSONL 与 pytest 输出。
- **未成交·未执行记录声明**：本单不涉交易执行，无成交/委托记录；未执行任何 screen / 回测 / 入库任务。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | `.venv/bin/python -V` | Python 3.14.10 | 虚拟团队/流转/_queue/outbox/DS-QA-389.2/_evidence/DS-QA-389/E0_interpreter.txt | 1798801850 | 97 | 2584ad743abbf89ba7d0034854b17f0f |
| E1 | `stat -c '%s %Y' ...; md5sum ...` | 交付件/patch/10 证据件/主仓/worktree 逐件复算一致；patch 仅 2 新增 | 虚拟团队/流转/_queue/outbox/DS-QA-389.2/_evidence/DS-QA-389/E1_fingerprints.txt | 1798801850 | 2307 | fd44d039cacc408d18669326333e99a2 |
| E2 | `git archive 6d25d1de; git apply --check patch; git apply patch; md5sum` | apply_check_rc=0 apply_rc=0 打后 MD5 05e4c430…/000c259e… | 虚拟团队/流转/_queue/outbox/DS-QA-389.2/_evidence/DS-QA-389/E2_patch_apply.txt | 1798801852 | 249 | 9ab649239bd46c9c7e39c6029a022a7a |
| E3 | `.venv/bin/python /tmp/qa389/sand/run_checks.py` | A1 ISSUED/七要素；A2 SKIP_DUPLICATE；C5 4 非法期限 ALERT；C7 缺字段；C8 混扫 2 票+1 报警 | 虚拟团队/流转/_queue/outbox/DS-QA-389.2/_evidence/DS-QA-389/E3_behavior_checks.txt | 1798801854 | 3293 | 57cea0a7b3f6148a07e56f94249b9465 |
| E4 | `.venv/bin/python -m pytest tests/test_legacy_auto_issue.py -q`（worktree） | 11 passed rc=0；`-k overdue` 1 passed rc=0 | 虚拟团队/流转/_queue/outbox/DS-QA-389.2/_evidence/DS-QA-389/E4_pytest.txt | 1798801868 | 322 | 60446b04bc0223e066bb5787666c8f23 |
| E5 | `.venv/bin/python .worktrees/DS-DEV-746-R11b/scripts/legacy_auto_issue.py --once --queue-root /tmp/qa389/prod/q --alerts-file /tmp/qa389/prod/alerts.jsonl` | 默认目录干跑 scanned=0 rc=0；生产 inbox/legacy 前后 md5 不变 | 虚拟团队/流转/_queue/outbox/DS-QA-389.2/_evidence/DS-QA-389/E5_production_zero_write.txt | 1798801868 | 287 | b5fc2e558cd806c3ffadb70d6e776332 |
| E6 | `.venv/bin/python`（交付件 Evidence Matrix 逐行复算脚本） | 11 行全 OK；三必答 True；bad_rows:0 | 虚拟团队/流转/_queue/outbox/DS-QA-389.2/_evidence/DS-QA-389/E6_delivery_matrix.txt | 1798801868 | 887 | 5a1556057c9b9218ea335f989e90893a |
| E7 | `rm -rf /tmp/qa389; rm -rf .worktrees/DS-DEV-746-R11b/tests/__pycache__ ...; md5sum ...` | 沙箱已删；主仓/worktree 两文件 MD5 不变；生产 inbox 0 文件 | 虚拟团队/流转/_queue/outbox/DS-QA-389.2/_evidence/DS-QA-389/E7_cleanup.txt | 1798801887 | 522 | 282ec4de45bf3f0fda00326f7f9fba43 |
