# 交付：DS-DEV-754 · 自流转自愈 2/2：advance 读台账 UnicodeDecodeError 容错 · 开发

结论：A1–A3 全 PASS、R1–R3 无违反；修复已落地且回归全绿，交付待受理。

> **单号**：DS-DEV-754（索引 #805）｜**承接角色**：开发（dev）｜**attempt**：1｜**优先级**：P1
> **patch**：`虚拟团队/流转/patch-DS-DEV-754-自流转自愈-advance读台账容错.patch`（19,601 B / MD5 b6cd0f1eb1735b9e830396e0d324a803；声明改动 = orchestrator/v1/three_read.py + orchestrator/v1/tests/test_dev754_ledger_read_tolerant.py；对干净 HEAD `git apply --check` rc=0）
> **派单件**：`虚拟团队/流转/派单-DS-DEV-754-自流转自愈-advance读台账容错-开发.md`｜**派单回合**：PM-1846
> **任务性质**：代码容错修复（`orchestrator/v1/three_read.py` + 新增回归测试）；只读零写库、零改台账/索引/policy
> **R11**：适用（有代码改动）
> **改动范围**：`orchestrator/v1/three_read.py`、`orchestrator/v1/tests/test_dev754_ledger_read_tolerant.py`（未改 `orchestrator/v1/orchestrator.py` 调用层）

## 一、根因（confirmed / inferred）

### confirmed（实测取证，E1）

1. **三次崩溃光标**：`orchestrator/v1/state/advance_cron.log.1` 中 UnicodeDecodeError 共 3 处（01:31:01 / 02:01:33 / 06:01:26），报错分别为 `unexpected end of data`（01:31、06:01）与 `can't decode byte 0xe7 in position 0: unexpected end of data`（02:01）。
2. **完整堆栈同一路径**：orchestrator/v1/orchestrator.py 的 cmd_advance（L627 调 three_read.check）→ orchestrator/v1/three_read.py 的 check（原 L666 调 read_ledger）→ read_ledger（原 L391 逐行 for line in fh）→ codecs.decode 抛 UnicodeDecodeError → advance 整轮 rc=1 退出，当轮所有卡不推进。
3. **读点定位**：`three_read.py` 中以严格 UTF-8 逐行读取权威大文本的位置共两处——`read_ledger`（原 L390 `src.open(encoding="utf-8")`，读 4.4MB 台账 `虚拟团队/05-台账.md`，实测当前 9,168,481B）与 `read_index`（原 L115 以严格 UTF-8 逐行读任务闭环索引）；`load_exceptions` 读小 JSON、`read_artifacts` 以二进制打开，均非同型大文本读点。
4. **实际写入并发**：台账由多会话追加，且本单开工前 MD5 `df3773eb53633eb0a52edc4f3d906cf2`、size 9,168,481B（E5），多写者事实与派单前置核实一致。

### inferred（成因判定）

- 崩溃时读到多字节 UTF-8 字符的**半截字节**（一字节/两字节尾巴，0xe7 为三字节中文首字节），字节流停在写入中途；属并发追加尚未落盘完整行时的瞬态截断，而非文件整体编码损坏。依据：三次报错均为 `unexpected end of data` 且崩溃时刻均落在整点 advance 与台账写入重叠窗口；截断后下一轮 advance 正常执行（日志 01:35、02:05、06:05 均正常推进）。
- 无法从日志直接证明写入方具体进程名，故「并发追加来源」标 inferred；本单按派单范围不改台账写入方。

## 二、修复与容错语义

### 路线取舍（组合：短间隔有限重试 → 降级读取 + 显式 WARN）

- **选择**：新增 `_read_tolerant(src, parse, label)`（流式逐行，不把 4.4MB 台账整文件读入内存）。严格 UTF-8 读失败时先按 0.05s/0.1s/0.15s 短间隔有限重试 3 次（并发写入通常几十毫秒内完成，重试后严格解码成功则零 WARN、行为与修复前完全一致）；仍失败则以 `errors="replace"` 降级读完全文（坏字节显式变为 U+FFFD），并生成一条 WARN 说明 codec 原因与降级方式。
- **为何不单用重试**：写入方若中断或真损坏，重试只会把异常延后，advance 仍整轮炸穿。
- **为何不单用 `errors="replace"` 静默吞错**：会把坏字节所在回合的标题/署名行悄悄改写，可能对判级产生错误结论。故降级后必须逐行检测 U+FFFD 并判定关键区。

### 关键区 fail-safe（不静默跳过、不误判放行）

- `_is_critical_corruption(line)` 将含坏字节的 `##` 标题行、签署行（含半截署名/半截日期 `*` 开头带 `·` 或 `YYYY-MM`）判为**判据关键区**。
- `read_ledger` 对关键区受损回合：显式 WARN「该回合证据不可判 → 已排除判级并按 fail-safe hold（不得据此放行在办单）」，将其从 `levels`/`owned` 判级中排除，置 `decode_critical=True` / `unjudgeable_rounds`。
- check() 把 three_read.py 返回的 decode_warnings 并入 warnings（orchestrator/v1/orchestrator.py 的 cmd_advance 原样打印 ⚠️，进 advance 输出/日志），并在 decode_critical=True 或索引目标行含坏字节（row_corrupted=True）时追加 fail-safe hold 的 reasons → 停单 hold 而不放行、不崩溃。调用层 orchestrator/v1/orchestrator.py 零改动。
- 坏字节落在非关键区（如正文尾部半截行）时：只 WARN 留痕、不 hold、判级结果不变，advance 全轮照常推进。
- 同型读路径 `read_index` 复用 `_read_tolerant`，返回 `decode_warnings` 与 `row_corrupted`，保护目标行号的状态列不被坏字节误读。

### 不改的东西

- 不改台账内容、索引内容、台账写入方、policy、orchestrator/v1/orchestrator.py 的 cmd_advance 主流程；不引入新依赖；既有返回键全部保留（仅新增 decode_warnings / decode_critical / unjudgeable_rounds / row_corrupted）。

## 三、验收判据核对

| 判据 | 级别 | 结果 | 证据 |
|---|---|---|---|
| A1 根因取证（三堆栈 + 读点定位 + confirmed/inferred 分节） | 阻塞 | ✅ | §一 + E1 |
| A2 容错生效且 fail-safe（截断不炸穿 + WARN + 关键区不可判不误判 + 正常行为不变） | 阻塞 | ✅ | §二 + E3（6 类样例含重试恢复/降级/关键区 hold/正常不变） |
| A3 回归测试与既有全绿 | 阻塞 | ✅ 新 6 passed；既有 61 passed, 4 subtests passed | E3 / E4 |
| R1 反例：生产台账零改动 | 阻塞 | ✅ 前后 MD5 均为 df3773eb53633eb0a52edc4f3d906cf2，size 9168481B，mtime 1798878797；测试全走 override/临时文件 | E5 / E3 |
| R2 反例：改动不越界 | 阻塞 | ✅ 仅 `orchestrator/v1/three_read.py` + 新增测试；`scripts/queue_monitor.py`、台账/索引/policy、SL-* 均未改 | E2 / E7 |
| R3 反例：证据可复核 | 阻塞 | ✅ 堆栈取证 E1 + 测试原文 E3/E4 + `evidence_gen` 生成矩阵 + patch 对干净 HEAD apply --check rc=0 | E1–E7 |

## 四、测试结果（原文摘要）

- E3（新增）：`.venv/bin/python -m pytest orchestrator/v1/tests/test_dev754_ledger_read_tolerant.py -q` → 6 passed（rc=0）
  - `test_body_half_char_truncated_no_crash_and_warn`：正文尾部半字符 → 降级读取 + WARN、evidence_level 保持 4、check ok=True
  - `test_retry_recovers_when_writer_finishes`：短间隔重试期间写入完成 → 严格读取、零 WARN
  - `test_corrupted_round_header_is_unjudgeable_and_holds`：回合头坏字节 → 该回合不入判级、WARN 明示「该回合证据不可判」、check fail-safe hold
  - `test_corrupted_signature_line_is_unjudgeable_and_holds`：签署行坏字节 → 同上
  - `test_corrupted_index_target_row_holds`：索引目标行坏字节 → 状态不可判、fail-safe hold
  - `test_normal_ledger_strict_read_and_check`：正常台账严格读取与 check 行为不变
- E4（既有）：`.venv/bin/python -m pytest orchestrator/v1/tests/test_three_read*.py -q` → 61 passed, 4 subtests passed（rc=0；开工前基线同数）
- E5：生产台账 MD5 前后一致，zero_touch: PASS（rc=0）
- E7：干净 HEAD 基线 `git apply --check` rc=0（patch 19,601B，仅 2 文件）

## 发现

1. **工作区脏树隔离**：仓库根存在其他在办单的未提交改动与大量队列状态文件；本 patch 仅含 `orchestrator/v1/three_read.py` 的 6 个本单 hunk 与新增测试文件，经 `git archive HEAD` 解包后 `git apply --check` 验证通过（E7），E2_fix.diff 直接取本 patch 全文，不混入他单改动。
2. **关键区损坏的保守语义**：回合头/签署行坏字节时，本单选择「排除该回合判级 + 整单 fail-safe hold」而非仅排除该回合后继续比较旧证据，避免坏字节造成在办单被误判结案/误放行；代价是该轮 advance 中受影响的卡会停单 hold 并显式告警，需 PM/台账写入方核对。
3. **兼容性与内存**：`_read_tolerant` 保持逐行流式解析（未把 4.4MB 台账整文件读入内存），严格解码成功路径零额外开销；重试总等待上限 0.30s（0.05+0.10+0.15），不会拖慢 advance 整点扫描。
4. **全量测试未跑**：`pytest orchestrator/v1/tests` 在本机 120s 前台超时（含长耗时用例），且 `test_080_isolation_guard.py` 在无 PYTHONPATH 时导入 safeio 失败；按派单 E4 口径以 `test_three_read*.py`（61 passed）与新增用例（6 passed）为回归基线，未将环境性超时/导入问题归因于本单改动。

## 三必答

- **数据口径声明**：本单不读/不写生产库与 data/；崩溃取证来自 `orchestrator/v1/state/advance_cron.log.1` 只读文本与 `orchestrator/v1/three_read.py` 源码，生产台账 MD5/size/mtime 统计只读（E5）；所有测试与降级/关键区样例全走 ledger_override / index_override / tempfile 临时目录，生产 `虚拟团队/05-台账.md` 零改动。
- **指标来源声明**：6 passed / 61 passed, 4 subtests passed / zero_touch PASS / apply --check rc=0 均为 `.venv/bin/python -m pytest`、E5 脚本、E7 脚本实跑输出原文（E3–E5、E7 产物）；Evidence Matrix 由 `scripts/evidence_gen.py` 实跑验收命令清单生成（含解释器行 `3.14.10`）。
- **未成交·未执行记录声明**：本单无交易/回测/下单行为；未执行 git add/commit/push，未写 DONE 文件，未改台账/索引/流水/policy/data/，未删/移任何文件，未触碰 SL-* 与 `scripts/queue_monitor.py`（第 1 单范围）；测试均在沙箱临时目录执行并自动清理。

## Evidence Matrix

<!-- evidence_gen:v1 rows=7 fp=a06bd9980b006e9a5a634109bfc8a233 -->

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | .venv/bin/python -V | 3.14.10 | 虚拟团队/流转/_queue/outbox/DS-DEV-754.1/_evidence/DS-DEV-754/E_interpreter.txt | 1798882919 | 15 | b701ed1bd823fffa52594f323a9e488e |
| E1 | .venv/bin/python 虚拟团队/流转/_queue/outbox/DS-DEV-754.1/_evidence/DS-DEV-754/e1_crash_stack.py | [E1] rc=0，0.1s，首行：=== 1) UnicodeDecodeError 命中（行号: 内容） === | 虚拟团队/流转/_queue/outbox/DS-DEV-754.1/_evidence/DS-DEV-754/E1_crash_stack.txt | 1798882920 | 3516 | 5fe222d53cb9e901d2d0b5c522cf1efd |
| E2 | cat "虚拟团队/流转/_queue/outbox/DS-DEV-754.1/patch-DS-DEV-754-自流转自愈-advance读台账容错.patch" | [E2] rc=0，0.0s，首行：diff --git a/orchestrator/v1/tests/test_dev754_ledger_read_tolerant.py b/orchestrator/v1/tests/test_dev754_ledger_read_t | 虚拟团队/流转/_queue/outbox/DS-DEV-754.1/_evidence/DS-DEV-754/E2_fix.diff | 1798882920 | 19753 | 142e339767de0b69459199a5fa015513 |
| E3 | .venv/bin/python -m pytest orchestrator/v1/tests/test_dev754_ledger_read_tolerant.py -q | [E3] rc=0，3.4s，首行：...... [100%] | 虚拟团队/流转/_queue/outbox/DS-DEV-754.1/_evidence/DS-DEV-754/E3_new_tests.txt | 1798882923 | 223 | 7b2391708638d2a26be4550a26857454 |
| E4 | .venv/bin/python -m pytest orchestrator/v1/tests/test_three_read*.py -q | [E4] rc=0，1.5s，首行：............................................................. [100%] | 虚拟团队/流转/_queue/outbox/DS-DEV-754.1/_evidence/DS-DEV-754/E4_existing_tests.txt | 1798882925 | 223 | add8a34a71b6717463614d1dd2c954c7 |
| E5 | .venv/bin/python 虚拟团队/流转/_queue/outbox/DS-DEV-754.1/_evidence/DS-DEV-754/e5_ledger_md5.py | [E5] rc=0，0.2s，首行：before: df3773eb53633eb0a52edc4f3d906cf2 虚拟团队/05-台账.md | 虚拟团队/流转/_queue/outbox/DS-DEV-754.1/_evidence/DS-DEV-754/E5_ledger_md5.txt | 1798882925 | 327 | 3f42b0b41eee1d3fe5f28813c55bd235 |
| E6 | git status --porcelain | [E6] rc=0，0.1s，首行：M .zcode/config.json | 虚拟团队/流转/_queue/outbox/DS-DEV-754.1/_evidence/DS-DEV-754/E6_zero_touch.txt | 1798882925 | 47225 | 51b0e7384f030a3c5402d19137887c7d |
| E7 | .venv/bin/python 虚拟团队/流转/_queue/outbox/DS-DEV-754.1/_evidence/DS-DEV-754/e7_patch_apply_check.py | [E7] rc=0，4.6s，首行：patch: 虚拟团队/流转/_queue/outbox/DS-DEV-754.1/patch-DS-DEV-754-自流转自愈-advance读台账容错.patch size=19601 | 虚拟团队/流转/_queue/outbox/DS-DEV-754.1/_evidence/DS-DEV-754/E7_patch_apply_check.txt | 1798882930 | 297 | 89988a79e4d208b48e8d77872abe2093 |
