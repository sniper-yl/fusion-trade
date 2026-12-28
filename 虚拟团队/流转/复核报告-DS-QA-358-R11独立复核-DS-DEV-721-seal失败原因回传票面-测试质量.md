# 复核报告：DS-QA-358

产出会话：测试/质量（独立会话，第 2 次）
复核对象：DS-DEV-721（#726）attempt 3 ｜ 对应复核单：派单-DS-QA-358-独立复核-DS-DEV-721-seal失败原因回传票面-测试质量.md

> 单号 DS-QA-358｜索引 #731｜R2 重派 PM-1695（2026-12-28 23:58）
> 被复核 DS-DEV-721 attempt 3｜施工基线 `b4d3848`；clean 树 `b03b2c1`（派单 R2 口径）
> 结论：**PASS**（R2 四项重点复核全部满足；C1–C11 复核通过，纯只读，不采信交付件自述与 PM 粗评）

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | stat + md5sum 证据 E1 | 三次失败回传票面机出证据，与 R2 指纹一致 | 虚拟团队/流转/_queue/outbox/DS-DEV-721.3/证据-E1-三次失败回传票面.txt | 1798435747 | 1110 | ae69ae32308270ec77c899b3e1a0a91c |
| E2 | stat + md5sum 证据 E2 | 沙箱单测与回归机出证据，与 R2 指纹一致 | 虚拟团队/流转/_queue/outbox/DS-DEV-721.3/证据-E2-沙箱单测与回归.txt | 1798436064 | 714 | e006acb102e160469b04b28ef7fade18 |
| E3 | stat + md5sum 证据 E3 | patch clean HEAD 校验机出证据，与 R2 指纹一致 | 虚拟团队/流转/_queue/outbox/DS-DEV-721.3/证据-E3-patch-clean-HEAD校验.txt | 1798436008 | 729 | b0668a43570bb46c09279dda5c99f270 |
| E4 | stat + md5sum 证据 E4 | 双树六件套 33P/3S → 38P/3S，FAILED/ERROR 差集空，与 R2 指纹一致 | 虚拟团队/流转/_queue/outbox/DS-DEV-721.3/证据-E4-双树六件套回归.txt | 1798473439 | 1690 | c93ee4eced486148db556c243279c114 |
| E5 | stat + md5sum 证据 E5 | 交付前体检机出证据，与 R2 指纹一致 | 虚拟团队/流转/_queue/outbox/DS-DEV-721.3/证据-E5-交付前体检.txt | 1798436125 | 1169 | 6c7bde4f3a452bfb88ed5db9ee9cf8d6 |
| E6 | stat + md5sum 证据 E6 | 正式矩阵机检日志，与 R2 指纹一致 | 虚拟团队/流转/_queue/outbox/DS-DEV-721.3/证据-E6-正式矩阵机检.log | 1798473475 | 544 | b1a3e7c031e52c6a15fa8e2015dfbdf7 |
| E7 | QA 独立复跑（clean 树 apply + pytest 双树） | CHECK_RC=0、APPLY_RC=0；新测 5 passed；clean 六件套 38 passed, 3 skipped；主仓六件套 41 passed | /tmp/qa358/repro.txt | 1798477731 | 613 | ebaf6a440b0357200000386334beceda |
| E8 | QA 独立机检 `_check_matrix` + `validate_evidence_matrix` | `_check_matrix: (True, '七列 + E1–E5 在位 + 值校验通过')`；`validate_evidence_matrix: (True, [])` | /tmp/qa358/matrix.txt | 1798477753 | 104 | de9d8768437d0b363760df75e4f771c0 |

## 口径声明（三必答三字段）

1. **数据口径声明**：零写库、零读行情与分钟线、零复权口径变更；纯只读复核，仅 clean 树单测与矩阵机检，未触碰数据底座。
2. **指标来源声明**：C5–C7 计数与节点名来自 QA 独立实跑 pytest（E7）；矩阵两项布尔结果来自 `queue_ticket._check_matrix` 与 `orchestrator.validate_evidence_matrix` 实调（E8）；指纹由 stat + md5sum 实算。
3. **未成交·未执行记录声明**：本单不执行交易、不写行情/分钟线库，无成交与未成交记录产出。

## §一 取件自检（R2 指纹复算，逐项一致）

1. 交付件 `_queue/outbox/DS-DEV-721.3/交付-DS-DEV-721-seal失败原因回传票面-开发.md`：3430 B / `f267b0d183865688a490b1a97dc14f9c` —— 一致；
2. patch `patch-DS-DEV-721-seal失败原因回传票面-开发.patch`：8803 B / `b9d06718509bbe536d5534780c1eef8e` —— 一致；`git apply --numstat` = `210 0 orchestrator/v1/tests/test_dev721_seal_fail_note.py`（仅 1 文件新测，无生产改动、无 `queue_monitor.py`/`data/`/台账）；
3. 回执 `DONE_DS-DEV-721.md`：251 B / `2a23d3e95dd3677c5f37b4464aa2736a`，stage=dev / attempt=3 —— 一致；
4. 证据 6 件 E1–E6 MD5 全部与 R2 一致（见 Evidence Matrix）；
5. `.accepted_manifest.json` 在位，queue accepted。

## §二 R2 四项重点复核

1. **首屏产出会话声明**：交付件首屏含 `## 口径声明（三必答三字段）`（数据口径 / 指标来源 / 未成交·未执行），无缺项；本报告首屏亦已写「产出会话：测试/质量」+ 复核对象 + 复核单文件名。
2. **E4 双树六件套差分**：独立复跑——clean 树基线（5 文件，HEAD `b03b2c1` 不含新测）`33 passed, 3 skipped`；clean 树 + patch（6 文件）`38 passed, 3 skipped`；主仓 6 文件 `41 passed`（3 个 skipped 因主仓 `_queue` 在位转 passed）。双树均 0 FAILED / 0 ERROR，与 E4 证据一致。
3. **E6 `validate_evidence_matrix=(True,[])`**：独立调用 `orchestrator.validate_evidence_matrix(path)` → `(True, [])`；`queue_ticket._check_matrix(text)` → `(True, '七列 + E1–E5 在位 + 值校验通过')`，与 E6 日志一致。
4. **C9 全组双树**：六件套（716/718/719/720/721/pm1656_status_board）clean 树与主仓两口径均报数，无新增 FAILED。

## §三 逐判据结论

| 判据 | 要求 | 复核结果 | 判定 |
|---|---|---|---|
| C1 | 四件齐 + 指纹复算一致 | 交付/patch/DONE/E1–E6 齐，指纹逐项一致 | PASS |
| C2 | patch 解出物 | 仅 1 文件新测 210+/0−；无第三文件、无禁改路径 | PASS |
| C3 | clean 树独立 apply | `git apply --check` rc=0 → `git apply` rc=0；新测 5 passed / 0 FAILED | PASS |
| C4 | 718 三 patch 顺序共存 | 生产增量已随 `fe7ccbb` 入库；本 patch 仅新增测试文件，与 HEAD 零冲突（apply rc=0） | PASS |
| C5 | T21-1 失败回传 | `test_t21_1_and_t21_4_three_fails_then_pass` / `test_t21_1_truncates_long_note` passed：计数 1/2/3、`; ` 连接、≤200、stderr「已回传票面」 | PASS |
| C6 | T21-2 成功归零 | `test_t21_2_no_prior_fail_leaves_ticket_untouched` passed：通过后归零，无历史痕不写字段 | PASS |
| C7 | T21-3 best-effort | `test_t21_3_missing_ticket_best_effort` / `test_t21_3_unwritable_ticket_best_effort` passed：票缺失/不可写不阻断 seal rc=1 | PASS |
| C8 | 零写库与零越界 | 全流程只读；未写 `data/`、未改码、未 commit；patch 无禁改路径命中 | PASS |
| C9 | 回归 | clean 38P/3S、主仓 41P，0 新增 FAILED | PASS |
| C10 | 报告格式 | 首行 `# 复核报告：DS-QA-358`；Evidence Matrix 七列实值；结论 PASS | PASS |
| C11 | 独立性 | 全部由 QA 自行复跑复算（E7/E8），不采信交付件自述与 PM 粗评 | PASS |

## §四 备注

- 复核期间主仓 HEAD 由 `b03b2c1` 前进至 `91dd21d`（并行 PM 会话提交），不影响本单：patch 在 clean 树 `b03b2c1` 独立 apply rc=0、测试通过。
- 主仓工作区 `scripts/queue_ticket.py` 有未提交改动（+212/−33），属他单在途，非本单复核范围，未触碰。
- 临时产物仅存 `/tmp/qa358/`；纯只读，不写库、不改码、不 commit。

*QA · 2026-12-29 · DS-QA-358 第 2 次*
