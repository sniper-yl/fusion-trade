# 复核报告：DS-QA-399 · R11 独立复核 DS-DEV-754（自流转自愈 2/2：advance 读台账 UnicodeDecodeError 容错）· 测试质量

结论：PASS——C1–C8 判据全 PASS、R1–R3 无违反；QA 独立复跑（patch 干净基线 apply + 逐 hunk 比对、6+61 测试全绿、崩溃取证只读重放、台账零触碰窗口）全部成立，无新增 caveat。

- 单号：DS-QA-399（#806）｜被复核单：DS-DEV-754（#805，attempt 1）｜台账回合 PM-1847｜角色：测试质量（QA）｜R11 独立复核
- 复核对象：outbox `虚拟团队/流转/_queue/outbox/DS-DEV-754.1/`（交付 12,505 B / `b38e8e7a5a153b2be338954354e4028b`；patch 19,601 B / `b6cd0f1eb1735b9e830396e0d324a803`；DONE 在位；manifest 2/2）；粗评 `虚拟团队/流转/粗评-DS-DEV-754-自流转自愈-advance读台账容错-PM.md`（3,599 B / `76e560c955937fd080b0e53cacf02e5f`）
- 解释器：`.venv/bin/python -V` = Python 3.14.10（E0）
- 独立证据：`虚拟团队/流转/_evidence/DS-QA-399-R11/`（R1 口径：重跑产物只写独立目录，未覆写 outbox / `_evidence` 原件与粗评件字节）
- HEAD 基线：`3f348aec`（PM-1847 粗评 + 派 R11 回合）

## 一、逐判据判定（C1–C8）

| 判据 | 做法与实测 | 判定 |
|---|---|---|
| C1 产物与取件指纹 | E1：§一 6 件指纹逐件复算全部一致（outbox 交付/patch、DONE `3dc06751d29902d00455f63ab0a62425`、流转交付副本 12,805 B / `a25c57d26d3a6eb2e66d6131d27599b7`、流转 patch 副本同 MD5、粗评 3,599 B / `76e560c955937fd080b0e53cacf02e5f`）；`.accepted_manifest.json` 2/2 对齐；`_evidence/DS-DEV-754/` E1–E7 + e1_crash_stack.py / e5_ledger_md5.py / e7_patch_apply_check.py 全在位 | PASS |
| C2 patch 基线与范围 | E2：干净 HEAD（`git archive 3f348aec`）导出上 `git apply --check` rc=0、apply rc=0；patch 恰 2 文件 7 hunk；新增测试文件应用后与工作区逐字节一致（MD5 `89afad9803a233d71a16cf32675d7acb`）；three_read.py 6 个 hunk 逐 hunk 校验：patch 全部 +行都在工作区、全部 −行已不在工作区（唯一例外 `best = None` 为同文三现行的良性重复，HEAD/patched/工作区均 3 处，非漏改） | PASS |
| C3 根因取证 | E5：只读重放 dev 取证脚本，三处 UnicodeDecodeError 崩溃堆栈（2027-01-02 01:31:01 / 02:01:33 / 06:01:26）复现可查，均经 cmd_advance → three_read.check → read_ledger → `for line in fh` → codecs.decode；confirmed / inferred 分节诚实（并发写者中途截断标 inferred） | PASS |
| C4 容错语义与 fail-safe | 代码审读（E4）：`_DECODE_RETRIES=3`、间隔 0.05/0.10/0.15s（窗口上限 0.30s，caveat ③ 属实）→ 降级 errors='replace' + U+FFFD WARN；关键区判定 `_is_critical_corruption`（回合头 `##` / 签署行 `_SIGN_LINE_RE`）→ 该回合排除判级（rounds_bad）+ `decode_critical` → check() 加 reason fail-safe hold + WARN 明示；正常路径首次即严格 utf-8 读取、行为不变；read_index 同型覆盖 `row_corrupted` → hold | PASS |
| C5 测试与亲跑 | E3：QA 亲跑新增回归 `test_dev754_ledger_read_tolerant.py` 6 passed（四类样例）；既有 `test_three_read*` 61 passed, 4 subtests passed——与 PM 亲跑、交付 E3/E4 同数 | PASS |
| C6 只读零触碰与越界 | E3：QA 复核窗口内生产台账 `虚拟团队/05-台账.md` MD5 前后一致（`1a9fd032…`，zero-touch PASS）；测试全走 `ledger_override`/`index_override`/临时目录（代码审读确认）；E4：orchestrator.py 工作区 diff 为空；scripts/queue_monitor.py 有工作区 diff 但内容为批唤醒扩围（`_dev_batch_content`→`BATCH_ROLES`/`_batch_content`），与本单无关、判属他单在途 hunk（同 caveat ④ 口径）；patch 范围外零触碰 | PASS |
| C7 报告规范 | 交付件首行 `# 交付：`、行首 `结论：A1–A3 全 PASS…`、三必答三字段齐、矩阵 rows=7 fp=`a06bd9980b006e9a5a634109bfc8a233`（E1–E7 + 解释器行）；QA 亲跑 `evidence_gen --check` rc=0；交付结论与证据一致 | PASS |
| C8 caveat 核对 | 粗评 §四 5 条逐条核验：①保守语义在码（排除判级+hold+WARN）；②全量 pytest 收集失败复现（test_080_isolation_guard.py 收集期报 No module named safeio，QA 探针 safeio_importable=False，环境性既有问题）；③重试窗口 0.30s 上限属实；④工作区混他单 hunk 属实（E2 逐 hunk 比对隔离干净）；⑤证据留档在位 | PASS |

## 二、R1–R3 反例核查

- R1：QA 全部重跑产物写 `虚拟团队/流转/_evidence/DS-QA-399-R11/`；outbox 原件、`_evidence/DS-DEV-754/`、粗评件字节未动（E1 复算 MD5 与派单 §一 一致）。
- R2：测试/复现全走 override/临时文件；E3 窗口内生产台账 MD5 零变化；未触碰队列/状态/data。
- R3：未 `git add`/`commit`；未改交付件/报告/派单件字节。

## 三、发现

无阻塞缺陷。两点登记（不阻断）：
1. 生产台账 MD5 在复核期间自然增长（并发追加，9,168,481 → 9,173,073 B），与 dev E5 的 `df3773eb…`、PM 亲跑值不同属正常并发追加；零触碰以 E3 窗口内前后一致为准。
2. scripts/queue_monitor.py 工作区含他单在途 hunk（批唤醒 dev/qa/de 扩围），结案 `git apply --cached` 时与本单 patch 的 2 文件无交集，不构成冲突。

## 四、三必答声明

- **数据口径声明**：纯只读复核；未写库、未写生产台账/索引/队列/状态；patch 验证在 /tmp 干净 HEAD 导出上进行（结案前已随临时目录清理）；独立证据仅新增于 `虚拟团队/流转/_evidence/DS-QA-399-R11/`。
- **指标来源声明**：全部指标来自 outbox `DS-DEV-754.1` 交付件与其 Evidence Matrix E1–E7、粗评件、以及本会话亲跑产物 E1–E5（命令与产物见下方矩阵）；未引用未复核二手数值。
- **未成交·未执行记录声明**：本复核为只读代码容错修复单复核，不涉及下单/成交/资金执行；无未成交或未执行记录需要声明。

## Evidence Matrix

<!-- evidence_gen:v1 rows=5 fp=76354c057fa9efaef8517644354b8095 -->

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | .venv/bin/python 虚拟团队/流转/_evidence/DS-QA-399-R11/e1_g4.py | [E1_g4] rc=0，0.1s，首行：OK outbox交付 size=12505 md5=b38e8e7a5a153b2be338954354e4028b | 虚拟团队/流转/_evidence/DS-QA-399-R11/E1_g4.txt | 1798884320 | 787 | 1e66cbc0d1b30ff3fb2d7f7f44899157 |
| E2 | .venv/bin/python 虚拟团队/流转/_evidence/DS-QA-399-R11/e2_patch.py | [E2_patch] rc=0，2.6s，首行：apply --check rc: 0 | 虚拟团队/流转/_evidence/DS-QA-399-R11/E2_patch.txt | 1798884323 | 573 | bf3e8d7c4c066ef06d0204843fe5d39c |
| E3 | bash 虚拟团队/流转/_evidence/DS-QA-399-R11/e3_tests.sh | [E3_tests] rc=0，6.4s，首行：ledger_before=1a9fd032c002767092b45c8afc6f20c4 | 虚拟团队/流转/_evidence/DS-QA-399-R11/E3_tests.txt | 1798884329 | 761 | bc89207588a285bffed2682ee3ff409e |
| E4 | .venv/bin/python 虚拟团队/流转/_evidence/DS-QA-399-R11/e4_scope.py | [E4_scope] rc=0，0.4s，首行：orchestrator.py_diff_files: '' | 虚拟团队/流转/_evidence/DS-QA-399-R11/E4_scope.txt | 1798884330 | 882 | 0a8f867e3278f880270f6a0fe0d59d4c |
| E5 | .venv/bin/python 虚拟团队/流转/_queue/outbox/DS-DEV-754.1/_evidence/DS-DEV-754/e1_crash_stack.py | [E5_crash] rc=0，0.1s，首行：=== 1) UnicodeDecodeError 命中（行号: 内容） === | 虚拟团队/流转/_evidence/DS-QA-399-R11/E5_crash_stack_replay.txt | 1798884330 | 3516 | 4574f340d44d4ebadd5f14cee4832f60 |
| 解释器 | .venv/bin/python -V | 3.14.10 | 虚拟团队/流转/_evidence/DS-QA-399-R11/E_interpreter.txt | 1798884222 | 42 | b5289f2a2e2fb45b89ffbd7079b0c91a |
