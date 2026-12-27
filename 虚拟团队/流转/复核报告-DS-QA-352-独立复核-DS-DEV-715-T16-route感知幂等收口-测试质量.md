# 复核报告：DS-QA-352

产出会话：测试/质量（独立会话，第 1 次）
复核对象：DS-DEV-715（#718）｜对应复核单：`虚拟团队/流转/派单-DS-QA-352-独立复核-DS-DEV-715-T16-route感知幂等收口-测试质量.md`（PM-1651）｜基线 `ad1e2c2`｜本报告 mtime：2026-12-27 12:xx

> 性质：R11 独立复核（纯只读：不写运行库与分钟线库，不改码，不 commit；沙箱全在 `/tmp`）。C1–C9 均由本会话独立重跑/另写探针得出，未采信交付件、PM 粗评或开发沙箱自述。

## 三必答声明

- **数据口径声明**：全部字段直读派单/交付件/patch/台账回合/DONE 卡原文，并与两棵干净树（`git archive ad1e2c2`）独立重跑输出；E1–E5 的 size/MD5 逐项复算，与交付件矩阵比对；状态只按受控六词识别，不据转述推断。
- **指标来源声明**：C1/C2/C9 用 `md5sum`/`stat`/`git apply --numstat`/`grep` 实测；C3 用基线树 `git apply --check`/`apply` + `diff -q` 复现 patched 文件与 HEAD 版本；C4/C5 用 pytest 独立复跑；C6 用两棵干净树各跑 `env -u FT_ZCODE_MODE <venv>/python -m pytest orchestrator/v1 -q`，对 `^FAILED`/`^ERROR` 排序后 diff；矩阵门用 `python -m unittest discover -s orchestrator/v1/tests -p test_dev715_matrix_gate.py`；未出现无来源数字。
- **未成交·未执行记录声明**：本次独立复核未触发任何实盘交易、未写运行库与分钟线库、未起真会话、未执行策略线任何单；仅输出本报告与 `DONE_DS-QA-352.md` 到 `虚拟团队/流转/_queue/outbox/DS-QA-352.1/`。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `md5sum _evidence/DS-DEV-715/T16-1.md` | MD5=0e3f3c22f4564ffc795c06468162e102；size=1928 B | `_evidence/DS-DEV-715/T16-1.md` | 2026-12-27T00:41:56 | 1928 | 0e3f3c22f4564ffc795c06468162e102 |
| E2 | `md5sum _evidence/DS-DEV-715/T16-2.md` | MD5=49f92bb0f8b6ee2982150d89845a67b1；size=1187 B | `_evidence/DS-DEV-715/T16-2.md` | 2026-12-27T00:42:20 | 1187 | 49f92bb0f8b6ee2982150d89845a67b1 |
| E3 | `md5sum _evidence/DS-DEV-715/T16-3.md` | MD5=f5b40e46d0ef968901c35d53e69519fc；size=493 B | `_evidence/DS-DEV-715/T16-3.md` | 2026-12-27T00:42:26 | 493 | f5b40e46d0ef968901c35d53e69519fc |
| E4 | `md5sum _evidence/DS-DEV-715/T16-4.md` | MD5=83af64a8ad8648dd3309182f3f627a2e；size=528 B | `_evidence/DS-DEV-715/T16-4.md` | 2026-12-27T00:43:16 | 528 | 83af64a8ad8648dd3309182f3f627a2e |
| E5 | `md5sum _evidence/DS-DEV-715/T16-5.md` | MD5=916e217f05f725b9684de99024472c79；size=354 B | `_evidence/DS-DEV-715/T16-5.md` | 2026-12-27T00:41:59 | 354 | 916e217f05f725b9684de99024472c79 |

## 结论

PASS_WITH_CAVEAT

- C-1：交付件 mtime 00:43:20 > accepted 00:42:04（受理后编辑；现件与 patch/证据一致；MD5 6334936330e4a910c38c6ac0be3d1149 / 4c2f3c1fcbb8d14b8675b8f3a63bf569 与交付+patch 复算一致）— **不阻断结案**
- C-2：矩阵闸门已加固（`_check_matrix` 逐 occurrence 探测合规七列表头；矩阵门 4/4；check_delivery 8/8 OK）— **不阻断结案**
- C-3：矩阵单元格值机检仍缺（check_delivery 仅验证结构：七列表头 + E1–E5 行存在；cell 的 size/MD5 实值不在机检范围内）— **不阻断结案**

## 一、C1–C9 独立复核

| # | 判据 | 独立方法 | 结果 |
|---|---|---|---|
| C1 | 交付件齐全 | 交付 6927 B / MD5 6334936330e4a910c38c6ac0be3d1149；patch 8071 B / MD5 4c2f3c1fcbb8d14b8675b8f3a63bf569；DONE 255 B；证据 5 件 E1–E5 MD5 一致 | PASS |
| C2 | patch 仅 T16 增量 | `git apply --numstat` → queue_monitor.py +19 −2；test 文件 +129 −0；无 D-1~D-5 hunk；新增行 forbidden token 0 | PASS |
| C3 | clean HEAD apply | 基线 ad1e2c2 两棵树；B 上 `git apply --check` rc=0 → apply；patched 文件与 HEAD 版本 diff 一致 | PASS |
| C4 | T16 幂等真跑 | pytest test_dev715_t16_route_idempotency.py -q | PASS（6 passed） |
| C5 | 既有 route 回归 | pytest test_dev360_fixes.py -q | PASS（30 passed） |
| C6 | 双树全量回归 | A 621 passed + 91 subtests；B 627 passed + 91 subtests；^FAILED diff 空；矩阵门 4/4 | PASS |
| C7 | 零越权/零写库 | patch 仅 2 文件；沙箱 /tmp；运行库无改动 | PASS |
| C8 | check_delivery 8/8 | 机械体检逐项 | PASS（8/8 OK） |
| C9 | CAVEAT 核对 | 交付件 mtime 00:43:20 > accepted 00:42:04；矩阵闸门已加固；矩阵单元格值机检仍缺 | 见结论 |
