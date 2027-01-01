# 复核报告：DS-QA-388 · R11 独立复核 DS-DEV-746（#784）遗留单自动建单机制 · 测试质量

> **单号** DS-QA-388（#785，系统线）｜**被复核** DS-DEV-746（#784，attempt 1）｜**基线** `master@6d25d1de` + patch `patch-DS-DEV-746-legacy-auto-issue.patch`｜**复核 worktree** `.worktrees/DS-DEV-746-R11`
> **产出会话**：测试/质量（R11 独立复核，只读）｜**复核对象**：outbox `DS-DEV-746.1`（交付件/patch/DONE/7 证据件）+ worktree `.worktrees/DS-DEV-746-R11`｜**对应复核单**：DS-QA-388（派单 `派单-DS-QA-388-R11独立复核-DS-DEV-746-遗留单自动建单-测试质量.md`）
> **本回合**：首次独立复核｜claim attempt 1｜证据目录 `虚拟团队/流转/_queue/outbox/DS-QA-388.1/evidence/`

## §一 复核结论

**结论：FAIL**

> 结论摘要：机制骨架（A1 建票、A2 幂等、A3 生产空目录干跑、R1 缺验收命令、R3 混扫隔离、生产零写入、形式机检）经本会话独立复跑**通过**；但**阻塞判据 R2 不通过**——派单 §三-B 明确要求「期限非法非 `YYYY-MM-DD` → 不建票 + ALERT + 报警落盘」，而实现 `scripts/legacy_auto_issue.py` 对 `期限` 字段**无任何格式校验**（全文件仅 L31 常量与 L164 票体渲染两处出现），`期限：下周五` / `期限：2027/01/08` 均被正常 `ISSUED` 建票且 `alerts=0`（E3/E3b）。另 A1/A2 的 stdout 行格式与 §一 接口契约字面不符（见 §三 C3/C4 与 §六）。

| 维度 | 结论 | 依据 |
|---|---|---|
| A1 全字段样本 → 恰好 1 票 | 票面内容 PASS / stdout 字面 FAIL | C3（E2） |
| A2 幂等 | 幂等行为 PASS / stdout 字面 FAIL | C4（E2） |
| A3 生产空目录干跑 + 单测全过 + legacy_overdue 不回归 | PASS | C5/C7（E4） |
| R1 缺验收命令 | PASS | C6（E3） |
| **R2 缺必填字段 / 期限非法** | **FAIL（阻塞）** | C7（E3/E3b） |
| R3 混扫隔离 + 生产零写入 | PASS | C8（E5/E7） |
| 形式与证据 | PASS | C9（E6） |
| 独立性/报告 | PASS | C10 |

## §二 取件指纹（G-4，实算）

- 交付件 `f42e5a46b672670cbb425702b01c2e31`（7,271 B，mtime 1798793724）、patch `e850c34895c56731e59bf7673dde9f35`（15,555 B，1798793685）、7 证据件逐件复算与 `.accepted_manifest.json` 及交付件 Evidence Matrix 一致（E1/E6）。
- patch 仅触 `scripts/legacy_auto_issue.py` + `tests/test_legacy_auto_issue.py`（两新增）；worktree `git status --short` 仅两新增；worktree 两件 MD5 `6d524793d4bdf615c892b3eccdd606d0`（8,063 B）/ `9441593609559cdb94f10397a7c56258`（6,703 B）与主仓两件一致；worktree 反打 `apply --check -R` rc=0，基线 `6d25d1de` 干净树正打 `git apply --check` rc=0（E1）。

## §三 C1–C10 逐项复核

| 编号 | 复核结果 | 独立结论与证据 |
|---|---|---|
| C1 | PASS | 指纹逐件一致；仅两新增文件；基线正打/反打 rc=0；无禁改清单触碰（E1） |
| C2 | PASS（附注） | `--once` 必选（缺失 rc=2）；`--legacy-dir` 默认 `orchestrator/v1/state/legacy`、`--queue-root` 默认 `虚拟团队/流转/_queue`、`--alerts-file` 默认 `orchestrator/v1/state/legacy_alerts.jsonl`，与 §一 一致；`--once` 单次扫描后退出（E2/E4） |
| C3 | **FAIL（字面）** | 沙箱全字段样本扫描 rc=0，`inbox/` 恰好 1 个 `DS-DEV-999.1.md`，front-matter `tid/role: dev/stage/check/priority: P1/attempt: 1/created_at` 齐、正文六要素齐、标题含「遗留」——但 stdout 实际为 `ISSUED <票路径> legacy=DS-DEV-999`，**不含**契约要求的 `ISSUED <遗留单号> -> <票路径>`；派单 §三-C A1 验收命令 `grep "ISSUED DS-DEV-999"` 实测命中 **0**（E2） |
| C4 | **FAIL（字面）** | 重复扫描 rc=0、`SUMMARY scanned=1 issued=0 skipped=1 alerts=0`、inbox 仍 1、`_state/legacy_issued.jsonl` 可解析且含 `legacy_id`/`ticket`/`at`——但 stdout 为 `SKIP_DUPLICATE <登记路径> ticket=inbox/DS-DEV-999.1.md`，契约 §一 要求 `SKIP_DUPLICATE <遗留单号>`，A2 验收命令 `grep "SKIP_DUPLICATE DS-DEV-999"` 实测命中 **0**（E2） |
| C5 | PASS | 主仓默认 `orchestrator/v1/state/legacy/`（仅 `.gitkeep`）扫描 `SUMMARY scanned=0 issued=0 skipped=0 alerts=0` rc=0，零建票零报警；`pytest tests/test_legacy_auto_issue.py -q` 7 passed；`legacy_overdue` 相关既有测试 5 passed 不回归（E4/E3b） |
| C6 | PASS | 缺验收命令：`ALERT … missing=验收命令`、rc=0、inbox 0、报警 JSONL 落盘含 `验收命令`（E3） |
| C7 | **FAIL（阻塞）** | 缺 `承接角色` 分支 PASS（`ALERT missing=承接角色`、0 票、报警落盘）；**期限非法分支 FAIL**：`期限：下周五` 与 `期限：2027/01/08` 均 `ISSUED` 建票、`alerts=0`、无报警落盘（E3/E3b）。派单 §三-B R2 与 QA 派单 C7 均明列「或非法期限」，实现无日期格式校验、测试亦无该用例 |
| C8 | PASS | 混扫：好件 1 票、坏件 ALERT 0 票、`alerts=1`，互不影响；扫描前后生产 `_queue/inbox` 0 变化、无 `_state/legacy_issued.jsonl`、无 `legacy_alerts.jsonl`、`orchestrator/v1/state/legacy/` 仅 `.gitkeep`、生产库 size 9,380,708,352 / mtime 1798725917 不变；除两新增文件外工作区无本单改动（E5/E7） |
| C9 | PASS | 交付件 `## Evidence Matrix` 七列在位、`解释器` 行 3.14.10（`interpreter_version_check.py` PASS rc=0）、三必答三字段齐、`evidence_precheck.py` rc=0（放行）、`form_precheck.py` 5/5 PASS（副本上跑）、E0–E6 逐件 size/MD5 一致（E6） |
| C10 | PASS | 报告首屏含「产出会话：测试/质量」+ 复核对象 + 对应复核单；mtime 晚于派单（派单 1798794267）；结论 FAIL 可识别 |

## §四 阻塞项（返工要点）

1. **R2 期限格式校验缺失（阻塞）**：`scripts/legacy_auto_issue.py` 未对 `期限` 做 `YYYY-MM-DD` 校验，非法期限仍建票。实测：`期限：下周五` → `ISSUED …/inbox/DS-DEV-996.1.md`，`SUMMARY scanned=1 issued=1 skipped=0 alerts=0`，无报警文件（E3b）。派单 §三-B R2 原文含「或期限非法非 `YYYY-MM-DD`」；QA 派单 C7 亦写「（或非法期限）」。返工须：非法期限 → 不建票 + stdout `ALERT` + 报警落盘（`missing` 或专门原因可解析），并补单测。
2. **A1/A2 stdout 行格式与 §一 接口契约字面不符**：契约锁定 `ISSUED <遗留单号> -> <票路径>` 与 `SKIP_DUPLICATE <遗留单号>`；实现为 `ISSUED <票路径> legacy=<遗留单号>` / `SKIP_DUPLICATE <登记路径> ticket=<票路径>`，致 §三-C 验收命令 `grep "ISSUED DS-DEV-999"` / `grep "SKIP_DUPLICATE DS-DEV-999"` 命中 0（E2）。返工须按契约字面输出（或在 PM 同意下改契约）。

## §五 观察项（非阻塞，供返工一并处理）

1. `ALERT <file>` 实际输出为登记文件绝对路径，契约写 `<文件名>`（E3）——字面偏差，建议对齐。
2. 测试覆盖缺口：`tests/test_legacy_auto_issue.py` 7 例覆盖 A1/A2/A3/R1/R2(缺承接角色)/R3/不覆盖，**无**期限非法与标题不含「遗留单号」用例（`grep -c "期限.*非法"` = 0，E4）；`test_a2_missing_acceptance_command_alerts_without_ticket` 命名与内容（R1 场景）不一致。
3. `scripts/queue_monitor.py` 本单零改动，`legacy_overdue` 未回归（E3b 5 passed），与 §一 允许的最小 diff 策略一致。

## §六 独立性与复核口径

- 本会话只读复核：未改 worktree 代码/交付件/证据，未写生产库、未写生产 `_queue/` 与 `state/`；所有沙箱扫描在 `/tmp` 临时目录完成并已清理；复核前后生产目录与库 size/mtime 一致（E5）。
- 所有判定基于本会话实跑输出（E1–E7），不采信开发/PM 自述。

## 数据口径声明

本报告所有数字（7,271 B / 15,555 B / 8,063 B / 6,703 B / MD5 / 生产库 size 9,380,708,352、mtime 1798725917 / 行号）均为本会话 `md5sum`、`stat`、`nl -ba` 与只读 SQLite 实测。

## 指标来源声明

判据与期望值取自 `派单-DS-DEV-746-遗留单自动建单-开发.md` §一/§三 与 `派单-DS-QA-388-R11独立复核-DS-DEV-746-遗留单自动建单-测试质量.md` C1–C10；未使用外部行情源或估算值。

## 未成交·未执行记录声明

本复核为只读独立复核：无写库、无改码、无改交付件/证据、无 commit/push、未执行任何交易；沙箱扫描产物全部位于 `/tmp` 并已清理。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | `.venv/bin/python -V` | 3.14.10 | evidence/00_interpreter.txt | 1798795220 | 95 | ac358b615f0336c1e720880d2b177d66 |
| E1 | `md5sum/stat/git status/apply --check` | 指纹逐件一致，两新增，正反打 rc=0 | evidence/E1_fingerprints_and_scope.txt | 1798795220 | 1401 | 4cb130fe9ccea2b6408f419b587ba4f0 |
| E2 | `.venv/bin/python scripts/legacy_auto_issue.py --once ...` | A1 1 票 + SUMMARY；重复扫描 SKIP_DUPLICATE；`grep ISSUED DS-DEV-999`=0 | evidence/E2_contract_a1_a2.txt | 1798795478 | 1556 | 82ed91646609aaa851fac6702c05a842 |
| E3 | `.venv/bin/python .worktrees/DS-DEV-746-R11/scripts/legacy_auto_issue.py --once --legacy-dir /tmp/qa388_r_*/bad_l --queue-root /tmp/qa388_r_*/bad_q --alerts-file /tmp/qa388_r_*/a1.jsonl` | R1 ALERT missing=验收命令 0 票；R2 缺承接角色 PASS；期限非法 ISSUED（FAIL） | evidence/E3_counterexamples.txt | 1798795334 | 1539 | 4b672a6e84b71627f7fddc94297ed721 |
| E3b | `... --once`（单文件隔离 R2）+ pytest -k legacy | 缺承接角色 0 票报警；期限非法 ISSUED 1 票；legacy_overdue 5 passed | evidence/E3b_r2_isolated.txt | 1798795348 | 730 | 8f85d41c0e2dd46f8557fbdf5a19e402 |
| E4 | `pytest tests/test_legacy_auto_issue.py -q` + 干跑 | 7 passed；默认目录扫描 scanned=0 rc=0；测试无期限非法用例 | evidence/E4_tests_and_dryrun.txt | 1798795399 | 822 | 7244d6934cc88776b0a60cf921484e8c |
| E5 | `ls -la 虚拟团队/流转/_queue/inbox/; stat -c '%s %Y' data/fusiontrader.db; ls orchestrator/v1/state/legacy/` | inbox 0 变化，无 legacy 状态/报警文件，库 size/mtime 不变，rc=0 | evidence/E5_prod_zero_write.txt | 1798795671 | 720 | ecfa75fc552224deeed09f5760cc6651 |
| E6 | `.venv/bin/python scripts/evidence_precheck.py --delivery <交付件> --outbox-dir <outbox> && .venv/bin/python scripts/form_precheck.py --delivery /tmp/qa388_formcopy2.md --patch <patch>` | precheck rc=0 放行；解释器 PASS；form 5/5；7 证据件一致 | evidence/E6_form_and_evidence.txt | 1798795410 | 1446 | 416860c1923296aeee137e5bd2759298 |
| E7 | `.venv/bin/python .worktrees/DS-DEV-746-R11/scripts/legacy_auto_issue.py --once --legacy-dir /tmp/qa388_r3_*/l --queue-root /tmp/qa388_r3_*/q --alerts-file /tmp/qa388_r3_*/a.jsonl` | 好件 1 票/坏件 ALERT；开发→dev 测试质量→qa 数据工程→de 架构→ar | evidence/E7_r3_and_rolemap.txt | 1798795446 | 565 | 12574730732f0ef94abbc74a25c341e9 |
