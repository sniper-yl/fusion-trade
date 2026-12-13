# 交付：DS-DEV-317 · 自流转适配层 M3：wakeup.py 唤醒器

- 单号：DS-DEV-317（派单：`虚拟团队/流转/派单-DS-DEV-317-自流转适配层M3唤醒器-开发.md`；执行范围 = 派单 §一、§五，PM-1351 范围裁定：只做设计 §4.6，不做 M4 orca 迁移、不读仓外脚本）
- 角色：开发
- 日期：2026-12-14
- 工作区：独立 git worktree `/tmp/dev317-worktree`，**detached HEAD @ 基线 commit `c0b5b8d`**（PM-1358 流转索引重跑）；本单未 commit / 未 push，交付以 patch 为准
- PM 主仓落点（按 05 §一非 PM worktree 交接硬规则同批导出）：
  - 交付件：`虚拟团队/流转/交付-DS-DEV-317-自流转适配层M3唤醒器-开发.md`（本文件）
  - patch：`虚拟团队/流转/DS-DEV-317.patch` · 37337 B · MD5 `cd2e67f3bdeeb66619da95958b8888ea` · 3 files / **+835 / -1**
  - 取证件目录：`data/dsdev317/`（data/ 永不进 git；逐文件清单见 `data/dsdev317/MANIFEST.txt`）
- 基线事实：`git apply --check` 在干净基线 worktree `/tmp/dev317-base`（`--detach @ c0b5b8d`）rc=0；`git apply --stat` = `orchestrator.py 11+/1-`、`test_wakeup.py +436`、`wakeup.py +389`，无第 4 个文件。

## 一、影响面声明回执（05 §十.1）

| # | 文件 | 性质 | 实际改动 | 行数 | MD5 |
|---|---|---|---|---|---|
| 1 | `orchestrator/v1/wakeup.py` | 新增 | 全部（本单主体） | 389 | `4a1b2337f1db7b7f071feda4cbd1d059` |
| 2 | `orchestrator/v1/tests/test_wakeup.py` | 新增 | 单测 + 假适配器夹具 | 436 | `ea238df7ed88fc15fd70002c0827f6b8` |
| 3 | `orchestrator/v1/orchestrator.py` | 修改 | **仅 `cmd_board`**：只读 `state/escalations.jsonl` 显示 `esc=N` | +10 / -1 | `0ae44d32876b238d26e7c89b76bc8016` |

**回执：实际改动与派单 §二 声明的 3 文件一致，范围外零改动。**
- 核心六文件（`orchestrator.py` 除外）+ `orchestrator/v1/adapters/` + `orchestrator/proto/` 对本单基线 `git diff` **为空**（0 字节 diff，见 `data/dsdev317/git_diff_core.txt`）。
- 未改 `config/agents.yaml`；未改 `虚拟团队/纲领/`、台账、真实索引/流水、策略线表；未写库；未 commit / 未 push；未 `git add .` / `-A`（worktree 内仅 `add -N` 生成 patch 后已 `reset`）。

## 二、【交付】三必答

1. **数据口径声明**：本单不触碰行情/因子/复权数据；`data/fusiontrader.db`、`data/store_str_minute_history.db`、`/home/super/tdx_data/new_tdx` 一律未读未写。全部运行写入面 = 测试临时沙箱目录（`tempfile.mkdtemp`，`safeio.V1_ROOT` 打补丁）与 `data/dsdev317/` 取证件。
2. **指标来源声明**：本单无指标计算。交付件中全部数字（行数 / 测试数 / MD5 / 退出码 / 时间戳）均来自本会话命令实测，原始输出落盘于 `data/dsdev317/`（`test_*_verbose.txt`、`explicit_suite_run*.txt`、`selfcheck.txt`、`board.txt` 等）。
3. **未成交记录声明**：不适用——本单非选择/交易链路，无成交、无候选池、无回测。

## 三、改了什么 / 怎么验收 / 自查结果

### 3.1 改了什么（设计 §4.6 六步）

- **S1 hold 扫描**：只扫 `state/hold/*.md`（不递归 `_resolved/_archived/_orphaned`），解析首行 `# HOLD：<单号>（索引 #N）` 与 `｜类型：`。类型仅认 `await_done/await_sign/drift`；空文件/缺单号/缺类型/非法类型 → `skipped + invalid_hold:<原因>` 留痕后继续，不中断其他 hold。
- **S2 角色解析**：卡片按 `state_map.SKELETON_STATES` 链序定位 `tasks/<state>/<tid>.json`；`check/dev→dev`、`test→qa`、`pm-review/test-review→pm`。卡片缺失 → 按 hold 类型（await_done→dev、await_sign→pm）+ 索引状态词（已派发/执行中→dev、待复核→qa）兜底，并把「卡片缺失」写进该条记录 `warnings`。
- **S3 链式投递**：复用 DS-DEV-316 `adapters.loader.load_chain`；`deliver(role, task_id, pointer_path, stage)` 依次尝试，首个 `ok=True` 即停；`retryable=False` 直接换下一适配器；适配器抛出的任何异常由 `deliver_chain` 兜住（继续下一适配器），不上抛。
- **S4 成功记录 + 退避**：成功追加 `state/wakeup.jsonl`（`task_id/stage/role/channel/at/event=delivered`）。同 `(单号, 阶段)` 的窗口 = `repeat_sec × backoff^n`（n = 已成功投递次数，n≥1），窗口内写 `skipped/backoff` 不投递；跨窗口后重投且 n 递增。
- **S5 升级**：第 n 次成功使 `n ≥ max_wakes` 时写 `state/escalations.jsonl`（`task_id/stage/role/reason=max_wakes/wakes`）；投递成功后 `probe=needs_attention` → `reason=needs_attention`。同 `(单号,阶段,原因)` 幂等，不重复升级。`board` 对升级单显示 `esc=N`（N = 该单升级行数），未升级单不显示。
- **S6 drift 不推送**：drift hold 零投递、零升级，只写一条 `skipped/drift` 审计（可查「为什么没推」）。
- **参数来源**：`repeat_sec/backoff/max_wakes/upgrade_after_min/digest_sec` 一律经 `loader.load_wakeup()` 从 `config/agents.yaml` 读取，代码内无硬编码；yaml 缺失/坏值 → loader 缺省 + 告警，不崩。
- **时钟注入**：`--now <UTC ISO8601>`（也接受 `+00:00`）；非法值 rc=2；测试全程无 `sleep`，21 项用时 0.26s。
- **cmd_board**：只读 `state/escalations.jsonl` 计数，在状态列后追加 `esc=N`；文件缺失/坏行不影响 board（跳过）。

### 3.2 怎么验收（PM/复核按此复跑）

```bash
# 0) 干净基线 worktree
git worktree add --detach /tmp/check317 c0b5b8d && cd /tmp/check317
git apply --check 虚拟团队/流转/DS-DEV-317.patch && git apply 虚拟团队/流转/DS-DEV-317.patch

cd orchestrator/v1
# ① 本单 21 用例（预期 Ran 21 … OK）
python3 -m unittest -v tests.test_wakeup
# ② DS-DEV-316 适配器 41 项回归（预期 Ran 41 … OK）
python3 -m unittest -v tests.test_adapters
# ③ 显式套件（预期 Ran 206，1 项基线既有失败，见 L1）
python3 -m unittest tests.test_adapters tests.test_wakeup tests.test_writeback \
  tests.test_three_read_077 tests.test_three_read_078 tests.test_three_read_085_shorthand \
  tests.test_hold_refresh_081 tests.test_accept_routing_079 tests.test_min_loop_contract \
  tests.test_r11_exempt_channel_083 tests.test_validate_deliverable_head \
  tests.test_080_isolation_guard test_done_guard test_sign_gate test_state_map
# ④ CLI（预期 selfcheck=0、board=0）
python3 orchestrator.py selfcheck; echo rc=$?
python3 orchestrator.py board; echo rc=$?
# ⑤ 平台中性检索（预期 rc=1 零命中；仅 shebang 的 /usr/bin/env 被测试排除）
grep -niE "orca|zcode|trae|workbuddy|mira|dsh|/home/|/tmp/" wakeup.py
```

### 3.3 自查结果（本会话实测）

- 本单 21 用例 **OK（21/21）**；`test_adapters` **OK（41/41）**；`test_done_guard` **OK（12/12）**。
- 显式套件 **206 项，205 过 / 1 失败**：唯一失败 `test_state_map.TestSafeWriteGuard.test_authority_files_forbidden`，在**无 patch 的基线** `/tmp/dev317-base` 同命令同一条同败（基线 185 项同样 1 失败）→ **基线既有，非本单引入**（L1）。
- root discover 49 项 1 失败 = 同一条基线既有失败；无新增失败。
- `selfcheck` rc=0；`board` rc=0；核心六文件 + `adapters/` + `proto/` diff 0 字节；`wakeup.py` 平台专名/绝对路径 grep rc=1。
- `orchestrator.py` diff 仅 `cmd_board`：**+10 / -1**（派单上限 ≤10 行）。
- 沙箱实测：E1 四类 hold 角色 dev/pm/qa + drift 跳过；E2 A 一次、B 零次；E3 `retryable=False` 换 B、全失败落 `failed` 且 rc=0；E4 窗口内零投递、跨 1800s 重投；E5 第 3 次投递后 `max_wakes` 升级、`needs_attention` 升级、board 显示 `esc=1`；E6 drift 零投递零升级；R1 三类损坏 hold 跳过留痕；R4 同窗口 5 次仅 1 次投递；R5 yaml 缺失/损坏/env 未注入均落 `fs_queue`、rc=0。

## Evidence Matrix

取证脚本：`data/dsdev317/run_evidence_317.py`（9623 B · MD5 `05cf77be14da842fed14b34159c03f6d`）。下表 size 单位字节，路径相对仓库根；mtime 为本会话实测（2026-12-14 00:55–00:57），逐文件清单见 `data/dsdev317/MANIFEST.txt`。

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `run_evidence_317.py` 场景 1 | hold 扫描+角色解析：A 调用 3 次（dev@check / pm@pm-review / qa@test），B 零调用，drift 与空 hold 各 1 条 skipped；4 类 hold + 损坏均正确 | `e1_calls.json` / `e1_wakeup_after.jsonl` / `fixtures_hold/` | 2026-12-14 00:55:58 | 519 / 734 / 371 | `8d8736bb…` / `de1e87ba…` |
| E2 | `tests.test_wakeup.TestE2Delivery`；场景 1 | 首适配器 ok 即停：A 1 次、B 0 次；wakeup.jsonl 字段（task_id/stage/role/channel/at）齐全，指针为仓库相对路径 | `e1_calls.json` / `test_wakeup_verbose.txt` | 2026-12-14 00:55:58 / 00:56:14 | 519 / 2575 | `8d8736bb…` / `38091c2f…` |
| E3 | `TestE3ChainDegrade`；场景 2 | 链式降级：`retryable=False` 换 B；A+B 全失败 → 1 条 `failed`（attempts 2）、无异常、rc=0 | `e3_failed_wakeup.jsonl` / `e3_rc.json` | 2026-12-14 00:55:58 | 308 / 14 | `cc566903…` / `9d07e313…` |
| E4 | `TestE4Backoff`；场景 3 | 退避窗口（注入时钟）：t0 投递 1 次；+1s/+900s 均 `skipped/backoff`；+1801s 再投递 | `e4_wakeup_t1.jsonl` / `e4_wakeup_t3.jsonl` | 2026-12-14 00:55:58 | 163 / 419 | `ae5be002…` / `2d7527c2…` |
| E5 | `TestE5EscalationAndBoard`；场景 3/4 | 升级 + board：第 3 次投递后 `max_wakes` 升级 1 行、`needs_attention` 1 行；board 输出 `esc=1`，未升级单无 `esc=` | `e5_escalations_after.jsonl` / `e5_needs_attention_escalations.jsonl` / `e5_board.txt` | 2026-12-14 00:55:58 | 122 / 133 / 129 | `53e89f09…` / `ecaf550d…` / `ac33eb33…` |
| E6 | `TestE6Drift`；场景 5 | drift 零推送零升级：A 调用 0 次；escalations 不存在；wakeup.jsonl 仅 1 条 `skipped/drift` | `e6_wakeup.jsonl` / `e6_summary.json` | 2026-12-14 00:55:58 | 124 / 51 | `c4403126…` / `c0facbaee…` |
| E7 | `test_adapters` / 显式套件 ×3 / `git diff` / `grep` | 回归+零越权+零平台：41/41 OK；显式 206 项 1 基线失败（L1）；核心 diff 0 字节；平台 grep rc=1 | `test_adapters_verbose.txt` / `explicit_suite_run1..3.txt` / `git_diff_core.txt` / `grep_platform.txt` | 2026-12-14 00:56:14–00:57:11 | 6901 / 1128×3 / 83 / 49 | `6a032aca…` / `583e2a26…` / `1ef42e0b…` |
| R1 | `TestR1InvalidHolds`；场景 6 | 损坏 hold 跳过：有效单 1 次投递；3 类损坏各 1 条 `invalid_hold:*`；rc=0 | `r1_wakeup.jsonl` / `r1_calls.json` | 2026-12-14 00:55:58 | 509 / 185 | `ababbc5d…` / `da3a0483…` |
| R2 | `TestR2AllFail`；场景 2 | 链全失败无异常上抛：抛异常适配器被兜住；failed 记录 attempts=2；rc=0 | `e3_failed_wakeup.jsonl` | 2026-12-14 00:55:58 | 308 | `cc566903…` |
| R3 | `TestR3NoForbiddenWritePath` + `test_done_guard` + 场景前后快照 | 无禁写路径：唯一写入口 `_append_jsonl`（wakeup/escalations）；tasks//hold//DONE 无写代码路径；DONE 代写被 safeio 拒（12/12 OK） | `test_done_guard_verbose.txt` / `test_wakeup_verbose.txt` | 2026-12-14 00:56:30 / 00:56:14 | 1297 / 2575 | `80d48f06…` / `38091c2f…` |
| R4 | `TestR4IdempotentWindow` | 同窗口重复 5 次只投 1 次：delivered=1、escalations=0（幂等） | `test_wakeup_verbose.txt` | 2026-12-14 00:56:14 | 2575 | `38091c2f…` |
| R5 | `TestR5ConfigDegrade`；场景 7 | yaml 缺失/损坏/env 未注入：三情形均落 `fs_queue`，指针文件落盘，rc=0 | `r5_wakeup.jsonl` / `r5_pointer.md` / `r5_summary.json` | 2026-12-14 00:55:58 | 341 / 210 / 40 | `6d9f951c…` / `4afff69f…` / `c181c820…` |

> 注①：`fixtures_hold/05-corrupt-empty.md` 为**故意 0 字节**的损坏夹具（验证跳过留痕），非取证缺失；同目录 `README.md` 已说明。
> 注②：`git_diff_core.txt` / `grep_platform.txt` 为「零命中」的 PASS 取证本身，已写入说明文字避免 0 字节误判。

## 四、结论与遗留事项（如实登记）

- **功能面**：E1–E6 + R1–R5 全过（21 项单测 + 沙箱场景取证）。
- **回归面**：E7 中 `test_adapters` 41/41、`test_done_guard` 12/12、显式套件 205/206；唯一失败为基线既有（L1），非本单引入。
- **自评**：**PASS_WITH_CAVEAT**（非纯 PASS，因 E7 字面「显式套件全绿」未达成，差额为基线既有失败；功能门槛全部通过）。最终定级归 PM 受理/粗评与 R11 DS-QA-296。

- **L1 基线既有失败（非本单引入）**：`test_state_map.TestSafeWriteGuard.test_authority_files_forbidden` 在基线 `c0b5b8d` 与 patch 后同名同因失败（基线 185 项同 1 失败；patch 后 206 项同 1 失败）。该用例与 DS-DEV-312 白名单扩展后口径脱节，测试文件不在本单范围，未修；建议 PM 另派小单对齐。
- **L2 `upgrade_after_min` / `digest_sec` 已加载未消费**：派单 §一 S5 的升级原因仅 `max_wakes|needs_attention`，`upgrade_after_min`（45 分钟无进展升级）与 `digest_sec`（3 小时汇总）属设计 §4.6 第 5 步的汇总上报，按 PM-1351「只做 §4.6 唤醒器、M4/M6 另单」未实现消费路径；两参数仍经 `load_wakeup()` 读取并随记录留痕，待 M6 digest 单接入。
- **L3 配置告警重复**：yaml 缺失时 `load_wakeup` 与 `load_chain` 各告警一次，同一 delivered 记录 `warnings` 出现两条同文（仅文案重复，不影响行为）；可在后续小单去重。
- **L4 卡片缺失 + 索引不可读时 stage=`unknown`**：仍会投递指针（单号/路径/阶段三要素），阶段值退化为 `unknown`；属兜底可接受行为。
- **L5 未 commit / 未 push**：按派单 §七，入库由 PM 结案批次执行；本单只交 patch + 交付件 + 取证件。

## R7 返工注记（预留）

（无。本单首交，未发生返工；如需追加，仅在本节末尾追加，不覆盖正文。）

## 六、实况 3 行

- 新增 `orchestrator/v1/wakeup.py`（389 行）：hold 扫描 → 角色解析 → 链式投递 → `repeat_sec×backoff^n` 退避 → `escalations.jsonl` 升级 → drift 零推送审计。
- `orchestrator.py::cmd_board` 仅只读加 `esc=N`（+10/-1）；核心六文件 + `adapters/` + `proto/` 零改动。
- 21 项单测 + 41 项适配器回归全绿；显式套件 205/206（1 项基线既有失败，L1）；`selfcheck`/`board` rc=0。
