# 交付：DS-DEV-328 · safeio 白名单内容校验加固（DS-DEV-325 QA 挂账落地）

- 单号：DS-DEV-328　索引 #653　派单回合 PM-1370　交付回合：由 PM 登记
- 角色：开发工程师；优先级 P1；性质：新派单（写路径守卫加固 + §1.2 前置补丁补应用）
- 日期：2026-12-14
- 工作区：独立 git worktree `/tmp/dsdev328-wt`，branch `kevin/ds-dev-328`，基线 commit `8b63280`
- 交付落点（非 PM worktree 交接硬规则，05 §一）：
  - 交付件：本文件 `虚拟团队/流转/交付-DS-DEV-328-safeio白名单内容校验加固-开发.md`
  - patch：`虚拟团队/流转/DS-DEV-328.patch` · 20369 B · MD5 `0f9d57fe91dba8e3a05dabf5cab553b3` · mtime 1797229275（干净 `8b63280` 独立 worktree 复验 `git apply --check` rc=0 → apply rc=0 → `test_safeio_content_guard`+`test_state_map` **Ran 31 OK**）
  - 取证件：`data/dsdev328/`（data/ 永不进 git，清单见文末 Evidence Matrix）
- patch 范围：`git diff 8b63280 -- orchestrator/v1/safeio.py orchestrator/v1/test_state_map.py orchestrator/v1/tests/test_safeio_content_guard.py` → **3 files, 320 insertions(+), 27 deletions(-)**（safeio.py +136/−23 · test_state_map.py +26/−4 · 新增 tests/test_safeio_content_guard.py 158 行）
- 结论：**PASS_WITH_CAVEAT**（功能与验收全绿；CAVEAT=O4 writeback 绕行另单未在本单处置，派单本就不允许碰，见 §五）

## 一、§1.2 前置补丁补应用回执（实况，含必要适配披露）

1. 派单 §1.2 要求在核心改动前先原样补应用 `虚拟团队/流转/DS-DEV-325.patch` 的 test_state_map 段。本单在**独立对照 worktree** `/tmp/dsdev328-cmp2`（同样基线 `8b63280`）执行：`git apply --check` **rc=0** → `git apply` **rc=0**，**无冲突、补应用成功**（未触发"冲突即停手报 PM"分支）。
2. 补应用后对照 worktree 单独跑 `python3 -m unittest test_state_map` **Ran 17 OK**——证明 325 段本身与 `8b63280` 基线完全兼容；`s0_vs_final_test_state_map.diff` 即为「325 段原样应用版 vs 本单最终版」的差异证据。
3. **必要适配披露（唯一偏离，2 行）**：本单 §1.3 生效后，`guard_write` 对白名单目标**无 content 即 fail closed**；325 段中 `test_authority_files_forbidden`（`test_state_map.py:106`）与 `test_authority_whitelist_boundary`（`test_state_map.py:126`）的 `safeio.guard_write(f)` 无参调用会被新契约拒绝，属**硬冲突**。处置=最小必要适配：两处改为 `safeio.guard_write(f, content=f.read_text(encoding="utf-8"))`，断言语义不变（放行/拒绝结论均按原用例意图）。差异全部内容见 `s0_vs_final_test_state_map.diff`（仅 2 行 ±）。不声明"最终态=325 原样"，口径为：**§1.2 补应用成功 + §1.3 新契约下 2 行必要适配**。
4. **合并提示（供 PM/R11 裁决）**：`8b63280` 起算的 `DS-DEV-325.patch` 尚未进 master（`701b157` 的 test_state_map 仍为 16 用例基线失败态）；本单 patch 为**已吸收 325 段 + 2 行适配**的完整 diff（对 `8b63280`），PM 入库本 patch 即同时落地 325 测试段，**无需重复 apply 325.patch**（重复 apply 会冲突）。

## 二、核心改动（§1.3 落地范围，`safeio.py`，核心六文件唯一豁免份）

`guard_write(target, *, op="write", content=None, **kwargs)`：新增 **keyword-only 可选**参数 `content`；白名单目标（`00-任务闭环索引.md` / `01-任务变更流水.md`，`.md` 且文件名命中）写入前增加内容校验；其余目标行为逐字不变：

| 场景 | 判定 |
|---|---|
| 白名单 + `content is None` | **fail closed 拒绝**（派单 §1.3 第 3 点"不得静默放行"） |
| 白名单目标不存在 / 不可读 | **拒绝**（不新建；派单 §1.3 第 4 点） |
| 索引内容校验 | 行数必须一致；仅允许**一行**变更且变更必须落在**状态格**；新值必须 ∈ 受控六词（`_controlled_words()` 优先读 `state_map.CONTROLLED_WORDS`，导入失败回退硬编码六词）；幂等 no-op（与现文完全相同）放行 |
| 流水内容校验 | 新文本必须以现文为**严格前缀**（既有行零改动）；仅允许**恰好追加一行**；追加行必须**五列**；no-op 放行 |
| 非白名单目标（state/、sessions/、台账等） | 行为与加固前**逐字一致**（台账/越界仍按原规则拒绝，其余放行） |
| 违规留痕 | 一律写 `state/violations.jsonl`，记录含 `op` 与拒因字段 `guard`（`test_r6_*` 断言） |

- `advance` / `write-back` 生产链路不受影响：`orchestrator.py:955`、`sign_gate.py:306`、`state_io.py:31`、`safeio.py:211`（`v1_write`）、`drill/m6_e2e_drill.py:577` 的目标均在 `state/` 下（非白名单，无 content 调用保持原行为）；`adapters/fs_queue.py:119`（`dispatch_pointer`）写 `state/inbox/`，同理不变。
- 未引入任何新依赖；无平台专名、无仓库外绝对路径（grep 零命中，见 `core_and_platform.txt`）。

## 三、新增测试（`orchestrator/v1/tests/test_safeio_content_guard.py`，158 行 / 14 用例）

E1 合法索引状态迁移放行 · E2 无 content fail closed · E3 合法流水追加放行 · E4 幂等 no-op 放行 · E5 真实权威文件 no-op 放行且零改动 · R1 索引其他字节变化拒绝 · R2 非受控词拒绝 · R2b 流水四列/六列行拒绝 · R2c 状态格不变仅备注变化拒绝 · R3 索引行数变化拒绝 · R4 流水多行追加拒绝 · R5 流水既有行改动拒绝 · R6 台账仍拒且留痕含 op/拒因 · R7 越界 symlink 指向权威文件仍拒。

全部用例在 `setUp` 中以 `tempfile` 沙箱 + `mock.patch.object(safeio, "V1_ROOT", tmp)` 隔离，**违规留痕落沙箱、绝不写真实/工作区 `state/violations.jsonl`**（E1 取证件内附运行前后 sha256 对照）。

## 四、验收结果（四模式/gate 全录，本单为纯守卫+测试单，适用门槛如下）

| # | 项 | 结果 |
|---|---|---|
| E1 | 白名单内容校验生效（放行侧） | `tests.test_safeio_content_guard` **Ran 14 OK**；真实索引/流水只读 no-op 通过（`test_e5_*`） |
| E2 | fail closed + 留痕 | 探针直调无 content → 拒（`e2_fail_closed.txt`，Ran 2 OK：`test_e2_*`+`test_r1_*`）；留痕含 `op`/`guard` 断言由 `test_r6_*` 覆盖（在 E1 的 14 用例内） |
| E3 | 单行/单格行数约束 | R1/R2/R2b/R2c/R3/R4/R5 共 7 用例 OK；见 `e3_line_constraint.txt` |
| E4 | 幂等放行 | `test_e4_idempotent_noop_allowed` OK；见 `e4_idempotent.txt` |
| E5 | 全量套件不回退 | v1 根 discover **Ran 50 OK**；tests/ 目录 **Ran 196 OK**（含本单新增 14）；`orchestrator.py selfcheck` rc=0、`board` rc=0 |
| R-边界 | §1.2 补丁不回退 | `test_state_map` **Ran 17 OK**（补应用 + 2 行适配后） |
| R1 | 核心五文件+writeback.py 零改动 | `git diff --name-only 8b63280` 仅列 `safeio.py`/`test_state_map.py`（新增测试文件为 untracked 属本单交付件）；`state_map.py`/`v1bridge.py`/`three_read.py`/`heartbeat.py`/`sign_gate.py`/`writeback.py`/`proto/`/`drill/` diff 全空 |
| R2 | 台账/索引/流水/派单零改动 | 开发侧未动 PM 主仓这四类文件；主仓 `state/violations.jsonl` sha256 保持 `be31ee82…6d9e`（本单全程未变） |
| R6 | 平台中立 | grep `orca\|zcode\|trae\|workbuddy\|mira\|dsh\|/home/` 三文件零命中 |

## 五、CAVEAT 与挂账登记

1. **O4（派单点名，本单禁碰，如实登记）**：`writeback.py:53 _guard` → `writeback.py:64 _atomic_write` 直接 `os.replace` 写 state 文件、**不经过** `guard_write`，本单内容校验对其不生效。属 **O4 另单**范围；本单对 `writeback.py` 零改动（见 §四 R1）。
2. **存量测试污染注记（非本单范围）**：全量套件中 `test_done_guard.py` 等**存量未隔离用例**会向工作区 `state/violations.jsonl` 追加违规行（本单取证时实测 `be31ee82…` → 根套件后 `65b54277…` → tests/ 套件后 `986fe13b…`），运行后已 `git checkout` 还原至基线；该隔离修复属同批派单 **DS-DEV-327**（另一 worktree 独立交付），本单 patch 亦**不含任何 state/ 文件**。
3. **§1.2 适配披露**：见 §一第 3 点（2 行 content 参数适配，语义不变）——请 R11 复核者按此口径核对，勿按"原样"字眼预期零偏离。

## Evidence Matrix

| E 项 | 判据 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|---|
| E1 | 白名单校验生效（放行侧）+ 沙箱留痕不污染 | `python3 -m unittest tests.test_safeio_content_guard -v`（于 `/tmp/dsdev328-wt/orchestrator/v1`，附运行前后 violations sha256） | Ran 14 OK；new_tests_unchanged=yes（before=after=be31ee82…） | data/dsdev328/e1_valid_guard.txt | 1797229275 | 2336 | 869b586fe2334f3f37092522856b6b58 |
| E2 | 无 content fail closed | 沙箱探针直调 `guard_write(白名单)` 不带 content + `python3 -m unittest …test_e2_missing_content_fails_closed …test_r1_missing_target_rejects` | rejected as expected（"白名单目标未提供内容参数（fail closed，DS-DEV-328）"）；Ran 2 OK | data/dsdev328/e2_fail_closed.txt | 1797228891 | 552 | 8a4020f30bd6bebaa503f9454571962c |
| E3 | 单行/单格/五列/前缀约束拒绝侧+放行侧 | `python3 -m unittest …test_r2_index… test_r2b… test_r2c… test_r3… test_r4… test_r5… test_e3_flow…`（7 用例） | Ran 7 OK | data/dsdev328/e3_line_constraint.txt | 1797229084 | 1170 | 976afa813a53b7e99713cf2b58b5655c |
| E4 | 幂等 no-op 放行 + 真实权威文件零改动 | `python3 -m unittest …test_e4_idempotent_noop_allowed …test_e5_real_authority_files_untouched_and_pass_noop` | Ran 2 OK | data/dsdev328/e4_idempotent.txt | 1797228678 | 423 | bfa0cad431944e51273bd0cd4e5802d6 |
| E5 | 全量套件不回退 + selfcheck/board | v1 根 `python3 -m unittest discover -p 'test_*.py'`；`discover -s tests`；`orchestrator.py selfcheck`；`board`（附 violations 前后 sha256 与还原记录） | 根 Ran 50 OK；tests/ Ran 196 OK；violations 已还原 be31ee82…（match=yes） | data/dsdev328/e5_full_tests.txt | 1797229121 | 6608 | 439af0dd4524cf2affbe58181e5d34d6 |
| E5a | selfcheck 原样 | `python3 orchestrator.py selfcheck` | rc=0，全项 ✅ | data/dsdev328/e5_selfcheck.txt | 1797228680 | 149 | b5bf612f5440f0809fb092c3e5e81afb |
| E5b | board 原样 | `python3 orchestrator.py board` | rc=0，看板全量输出 | data/dsdev328/e5_board.txt | 1797228680 | 8937 | 4342e03f1cadfd0a669b242198dde011 |
| R-边界 | §1.2 补应用后不回退 | `python3 -m unittest test_state_map -v` | Ran 17 OK | data/dsdev328/e5_boundary.txt | 1797228891 | 1936 | 435834fd4a410cb89a25514171085449 |
| S0 | §1.2 实况=补应用成功+2 行必要适配 | diff「325 段原样应用版 vs 本单最终版」（对照 worktree `/tmp/dsdev328-cmp2`） | 仅 2 行 content 参数适配，无其他偏离 | data/dsdev328/s0_vs_final_test_state_map.diff | 1797228651 | 1263 | 670f1ddc9e4acb025c168b7569f9da3c |
| S1 | 核心边界+平台中立+violations 还原 | `git diff --name-only 8b63280` 及禁改清单逐项 diff、平台串 grep、工作区 violations sha256 | 禁改文件 diff 全空；grep 零命中；be31ee82… 原样 | data/dsdev328/core_and_platform.txt | 1797228680 | 315 | 84fbd69ed13545572ea0b5847f4182c2 |
| S2 | patch 体量与构成 | `git apply --stat 虚拟团队/流转/DS-DEV-328.patch` + md5/stat | 3 files 320+/27−；20369 B；MD5 0f9d57fe91dba8e3a05dabf5cab553b3 | data/dsdev328/patch_diff_stat.txt | 1797229275 | 515 | 6de60e3c93c4f9e758e8dbb49a8f5cde |

## 六、纪律回执（开发侧）

- 未 commit / 未 push / 未改索引·台账·流水·派单文件（归 PM）；未写复核报告；本单证据齐备即转「待复核」，等 R11（DS-QA-303）独立复核与 PM 收口（PM-1373 预取）。
- 三个 worktree 独立：`/tmp/dsdev326-wt` / `/tmp/dsdev327-wt` / `/tmp/dsdev328-wt`，patch 各自单独导出、未合并（`DS-DEV-326.patch` 5854 B / `DS-DEV-327.patch` 3204 B / `DS-DEV-328.patch` 20369 B）。
- 三行实况（本单）：
  1. 交付件：本文件（mtime/size/MD5 随 patch 同批导出，见交付回合三行回报）；
  2. patch：`虚拟团队/流转/DS-DEV-328.patch` 20369 B · MD5 `0f9d57fe91dba8e3a05dabf5cab553b3` · 3 files +320/−27；
  3. 验收：新测试 14 OK、test_state_map 17 OK、根套件 50 OK、tests/ 套件 196 OK、selfcheck/board rc=0、禁改清单零 diff、平台 grep 零命中、真实 violations `be31ee82…` 未变。
