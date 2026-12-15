# 复核报告｜DS-QA-305（独立复核 DS-DEV-330）

- 复核单号：DS-QA-305
- 被复核单号：DS-DEV-330（#655，全自动流转架构 P1~P3 收尾）
- 复核人角色：测试/质量（QA，独立 R11）
- 复核时间：2026-12-15 11:37:02 +0800
- 复核对象：`虚拟团队/流转/交付-DS-DEV-330-全自动流转架构-P1P3收尾-开发.md`（mtime 2026-12-15 10:38:46 +0800，size 6280）
- 关联派单：`虚拟团队/流转/派单-DS-DEV-330-全自动流转架构-P1P3收尾-开发.md`（mtime 2026-12-14 17:28:15 +0800）
- 关联复核单：`虚拟团队/流转/复核单-DS-QA-305-独立复核-DS-DEV-330-测试质量.md`（mtime 2026-12-15 10:45:47 +0800）
- 基线（独立 worktree）：`125f7e3`（`/tmp/opencode/dsqa305_wt`，`git worktree add --detach` + `git apply DS-DEV-330.patch`）
- patch：`虚拟团队/流转/DS-DEV-330.patch`（sha256 `cde58e42d612af248bab9386073d9c2622049af3113f22d720afe89f20579933`，31125 bytes）
- 结论：**FAIL（存在阻断项）**。P1-1/P2/P3 核心代码方向在位，但交付证据/封包存在多项与事实不符；patch 回归 4 个既有适配器测试（基线通过→打补丁后失败）；P1-2/P1-3 关键交付物未纳入 patch 导致基线 worktree 无法复现；E1 证据数值不可复现。

## 0. 复核纪律 / 独立性声明

- 未采信开发/PM 自述作为结论；结论仅基于本次独立命令输出与文件实查。
- 复核在独立 worktree `/tmp/opencode/dsqa305_wt`（基线 125f7e3）执行；补丁从主仓 `虚拟团队/流转/DS-DEV-330.patch` 施加。
- 未执行 git commit/push；未判 gate；未写结案评审；未推进索引状态。
- 开工前已按 §〇 启动模板读 AGENTS/术语表/状态流程/公共条款/红线/测试质量角色/派单/交付/复核单/台账末尾/索引#655；纲领 sha256 与 `纲领/VERSION.md` 指纹清单逐行比对一致（2026-12-12，v2026-12-12.1）。
- `python3 scripts/doc_maintenance_check.py`（只读）：WARN=索引根目录登记 2275/实际 2332（差 +57）；INFO=根目录积压 2332；OK=台账/快照/纲领版本。

## 1. 复核范围

按复核单逐项复跑/核查：E1-E8 + P1-1/P1-2/P1-3/P2/P3 + D-1/D-2。

## 2. 证据矩阵（独立复跑）

| 编号 | 判据 | 独立命令 | 实际结果 | 判定 |
|---|---|---|---|---|
| E1 | 全量测试套件 `python -m pytest tests/ -q` | `/home/super/workbuddy/fusion-trade/.venv/bin/python -m pytest tests/ -q`（wt，125f7e3+patch） | **50 failed, 528 passed, 1 skipped, 25 warnings, 18 errors, 597 collected, 62.31s**；与基线 125f7e3 裸跑结果同量级（50 failed, 528 passed, 1 skipped, 18 errors, 63.78s）。交付声称“198 tests, 4 failures, 194 pass”与实跑不符；交付 `data/dsdev330/E5_full_suite.txt` 仅 65 行/13092B 尾部片段，也无“198 tests”总计行。 | **FAIL（证据不实/不可复现）** |
| E2 | Loader 自检 LOADER_SELFCHECK_OK | `.venv/bin/python -c "import importlib; m=importlib.import_module('orchestrator.v1.adapters.orca_cli'); print('LOADER_SELFCHECK_OK', bool(m))"` | `LOADER_SELFCHECK_OK True` | PASS |
| E3 | orca_cli 假 CLI 矩阵 13/13 | 独立 python 脚本（fake orca-ide + OrcaCliAdapter.deliver/probe）13 case | **12/13 PASS，1 FAIL（期望口径）**：`deliver_binary_missing` 实际返回 `ok=False retryable=False detail="启动失败：FileNotFoundError..."`（符合“永久不可用→不可重试”语义），我的用例误期望 detail 含“二进制不可用”；其余 12 项均符合：无 session→retryable False、ok/accepted JSON→ok、session missing→retryable False、rc!=0→retryable True、rc=0 无 marker→retryable True、badjson rc0→retryable True、timeout→retryable True、probe binary missing→dead、probe no session→unknown、probe alive→alive、probe stale→needs_attention。 | **PASS（语义）/ 证据不足（交付未附矩阵脚本）** |
| E4 | wakeup.py --once EXIT=0 | `python3 orchestrator/v1/wakeup.py --once --config orchestrator/v1/config/agents.yaml --runtime orchestrator/v1/state` | `EXIT=0`（无输出） | PASS |
| E5 | done_inbox sha256 29/29 | 对 `data/dsdev330/done_inbox_manifest.sha256`（29 条）逐条校验 `data/dsdev330/done_inbox_snapshot/` 实际文件 sha256 | `RESULT 29/29 ok bad=0 miss=0`（含 `SL-DE-900__test.json`） | PASS（计数/哈希）但见 D-2 |
| E6 | patch clean apply 到基线 125f7e3 | `git apply --check DS-DEV-330.patch`（于 125f7e3 wt） | `APPLY_CHECK_OK`；apply 后 `git status --short`=32 行变更（2M+1A+29D） | PASS |
| E7 | agents.yaml orca_cli 注册 3 条 | `grep -n "orca_cli" orchestrator/v1/config/agents.yaml` | 命中 3 行：L16 pm / L21 dev / L26 test，均为 `type: orca_cli` | PASS |
| E8 | zcode_bridge DEPRECATED 4 处 | `grep -n "DEPRECATED" orchestrator/proto/zcode_bridge.py` | 4 处：L4/L147/L153/L193 | PASS |

## 3. P1/P2/P3 逐项核查

| 项 | 期望 | 实际核查 | 判定 |
|---|---|---|---|
| P1-1 orca_cli adapter | 新建 `orchestrator/v1/adapters/orca_cli.py`；agents.yaml 注册 orca_cli；probe 三态；FileNotFoundError→retryable=False | 文件存在（patch 新增）。`_deliver`：无 base command→retryable False“二进制不可用”；无 session→retryable False；session missing→retryable False；OSError/FileNotFoundError 被捕获返回 `ok=False retryable=False detail="启动失败：..."`；rc!=0/timeout/badjson/no-marker→retryable True。`_probe`：返回 `dead/unknown/alive/needs_attention`（4 状态，属于 base `PROBE_STATUSES={'alive','needs_attention','dead','unknown'}` 超集，覆盖派单所述 alive/dead/unknown）；binary missing/异常/rc!=0/badjson/无 place→dead；无 session/timeout/no updatedAt→unknown；stale>STALE_S→needs_attention；新鲜→alive。loader 自检 OK。 | **PASS（实现）**；D-1 见下 |
| P1-1 回归影响 | 不破坏既有测试 | 基线 125f7e3：`orchestrator/v1/tests` **207 passed, 6 subtests**。打补丁后：**4 failed, 203 passed, 6 subtests**。失败均为本次变更引起（`test_real_config_file_loads` 期望 pm 仅 fs_queue 但实际含 orca_cli；`test_e7_real_config_file` 同类；`test_e8_platform_names_only_in_zcode_modules` 反向断言 `orca_cli` 不应出现在 agents.yaml；`test_unknown_type_still_placeholder` 期望未知 type 回落 unimplemented 但 loader 已注册 orca_cli）。非环境问题。 | **FAIL（回归）** |
| P1-2 hold_wakeup↔wakeup 等价性 | 等价表 + 删除手册在位；本单不执行删除 | 主仓存在未跟踪文件：`虚拟团队/流转/P1-2-hold_wakeup↔wakeup-equivalence.md`（4975B，2026-12-15 10:26）、`虚拟团队/流转/P1-2-hold_wakeup-deletion-manual.md`（2456B，10:31）。但**两文件均不在 DS-DEV-330.patch 中**，apply 到基线 worktree 后不存在；也未被 git 跟踪。外部 `~/.orca/wb-sign-notify/hold_wakeup.py` 仍存在（12986B）；crontab 仍同时保留 `advance_cron.sh` 与 `hold_wakeup.py` 两条（L4/L9）。手册声明“本单不执行删除”与现状一致。 | **FAIL（封包缺失）/ PASS（不执行删除约束）** |
| P1-3 advance_cron.sh 改调 wakeup.py --once | `scripts/advance_cron.sh` 调 wakeup.py --once；rc=0/3 跑 / rc=2 不跑（按复核单字面） | 主仓存在未跟踪 `scripts/advance_cron.sh`（2043B，+x，10:28）；内容为 cron 包装器，调用 `python3 "$WAKEUP_SCRIPT" --once --config ... --runtime ...`，默认指向仓库内 `orchestrator/v1/wakeup.py`。但**该文件不在 DS-DEV-330.patch 中**，apply 后基线 worktree 无此文件。脚本未实现“rc=0/3 跑 / rc=2 不跑”分支逻辑（仅 `set -euo pipefail` + 单次调用），复核单该条表述与脚本/派单均不匹配（派单 P1-3 未要求 rc 分支）。crontab 已有 `advance_cron.sh` 条目。 | **FAIL（封包缺失）/ 部分（内容方向对）** |
| P2 zcode_bridge DEPRECATED + collect_done/DONE_* 写盘移除 | DEPRECATED 标记；collect_done 不再被调用；不代写 DONE_* | DEPRECATED 4 处存在；`run_once()` 不调用 `collect_done()`（仅注释说明）。但 `collect_done()` 函数仍存在（L152，标记 DEPRECATED）；`deliver()` 仍在 prompt 中指示“完成后把结果写回 ... DONE_{task_id}.md”（L136）——这是对执行角色的指令，不是 bridge 写盘，语义上可接受但与“DONE 路径清理”表述易混淆。bridge 内无实际 DONE 文件写盘代码（写的是 `last_result_*.json`）。 | **PASS（核心语义）/ CAVEAT（死代码残留）** |
| P3 done_inbox 清理核实 | 清理 done_inbox 历史 .json，证据可核实 | 基线 125f7e3 `git ls-tree` 显示 done_inbox 共 29 个 json（含 SL-DE-900）。patch 删除 29 个（`git status --short` 29D）；主仓 done_inbox 目录当前不存在。`data/dsdev330/done_inbox_manifest.sha256` + `done_inbox_snapshot/`（29 文件）在主仓存在、哈希 29/29 匹配；但**该证据目录不在 patch 且未跟踪**。 | **PASS（清理事实）/ FAIL（证据未入封包）** |

## 4. D-1 / D-2 独立查证

### D-1（PM 标记：probe 三态 success/retryable/non-retryable，交付未明示）

- 派单原文（`派单-DS-DEV-330...md:59`）写的是 `_probe` 三态（alive/dead/unknown），与 PM 偏差描述不一致。
- 代码实际实现（`orca_cli.py`）：
  - deliver：返回 `DeliveryResult(ok, retryable, detail)`。`retryable=False` 出现在：二进制不可用、无 session_id、会话不存在（session missing）、以及 base 异常兜底/类型非法时（按 ExceptionSafeAdapter）。`retryable=True` 出现在：超时、rc!=0、rc=0 但无 ok/accepted 标记/badjson。FileNotFoundError 被捕获后返回 `retryable=False`（实测：`ok=False retryable=False detail='启动失败：FileNotFoundError: ...'`）。
  - probe：返回 `ProbeResult(status)`，状态取值实际为 `alive/needs_attention/dead/unknown` 四态（与 `base.PROBE_STATUSES` 一致），不是 success/retryable/non-retryable。dead 覆盖二进制不可用/异常/rc!=0/json解析失败/无 place/session missing 文本；unknown 覆盖无 session/超时/无 updatedAt；needs_attention=stale；alive=新鲜。
- 结论：**PM 的 D-1 描述本身与派单/实现口径不一致**；实现侧 probe 四态可覆盖派单“三态 alive/dead/unknown”并多出 needs_attention（更细，非缺失）。交付件未明示 probe 状态枚举属文档缺陷，但非功能缺陷。

### D-2（PM 标记：派单说 31 个 done_inbox，交付清 29 个，SL-DE-900 解释 1 个，剩 1 个差异）

- 基线 125f7e3 实际 `git ls-tree`：done_inbox 共 **29 个** json，**包含** `SL-DE-900__test.json`。
- patch 删除：**29 个**（与基线一致）。
- manifest：**29 条**，且包含 `SL-DE-900__test.json`，29/29 哈希匹配。
- 交付件写“29/29 验证通过”“SL-DE-900 已按 PM-1058 清理，不在删除清单中”——前半对，后半与 manifest/patch/基线事实矛盾（SL-DE-900 明确在删除清单与 manifest 中）。
- 派单写“已核实 31 单全结案、快照在 ...”——与基线 29 不符；多出的 2 个无证据。
- 结论：**实际清理 29=基线全集（含 SL-DE-900）**；差异根因是派单“31”计数错误 + 交付“SL-DE-900 不在删除清单”备注错误；不存在遗漏删除，也不存在“剩 1 个未解释”——而是计数与备注两处口径错误。

## 5. 红线/约束核查（本单相关）

| 项 | 结果 | 说明 |
|---|---|---|
| R1-R10（数据/回测/策略口径） | N/A | 本单不触及数据写入/回测/策略链 |
| R11（独立复核） | PASS（流程） | 本报告由测试/质量独立产出；未采信开发/PM 自述 |
| R11.1（首屏三要素） | PASS | 首屏含复核单号/被复核单号/复核人角色 |
| R12（交付真值） | **FAIL** | E1 数值（198/4/194）不可复现；D-2 备注与事实矛盾；P1-2/P1-3/data 证据未纳入 patch 但交付件宣称交付 |
| C1-C8 | N/A | 未触及对应受限操作 |
| D-8（mtime） | PASS | 复核报告落盘时间晚于交付件 mtime（10:38:46 +0800） |

## 6. 阻断项 / 非阻断项

### 阻断项（FAIL）

1. **B1 回归**：patch 引入 4 个 `orchestrator/v1/tests` 失败（基线 207 passed+6 subtests → 打补丁后 203 passed+4 failed+6 subtests）。失败根因是测试仍断言“orca_cli 未注册/不应出现在 agents.yaml”，与本单改动直接冲突。必须同步更新测试预期或调整实现/注册策略，并给出回归说明。
2. **B2 交付封包不完整**：`scripts/advance_cron.sh`、`虚拟团队/流转/P1-2-hold_wakeup↔wakeup-equivalence.md`、`虚拟团队/流转/P1-2-hold_wakeup-deletion-manual.md`、`data/dsdev330/`（manifest+snapshot+E5_full_suite）均未进入 DS-DEV-330.patch，也未跟踪入库。基线 worktree 仅 apply patch 无法复现 P1-2/P1-3/P3 证据。
3. **B3 证据失真**：E1 声称 “198 tests, 4 failures, 194 pass”；实跑 `tests/` 为 597 collected / 50 failed / 528 passed / 18 errors（基线同）。交付 `E5_full_suite.txt` 仅尾部 65 行且无总计行，不能支持该结论。

### 非阻断项（CAVEAT）

1. **C1 D-2 口径错误**：派单“31”与交付“SL-DE-900 不在删除清单”均与事实不符；实际 29 且含 SL-DE-900。需更正文案。
2. **C2 D-1 口径混乱**：PM 写“success/retryable/non-retryable”与派单“alive/dead/unknown”不一致；实现为 4 状态（alive/needs_attention/dead/unknown），属于超集。建议统一口径。
3. **C3 死代码**：`collect_done()` 仍保留且 prompt 仍要求角色写 DONE_*.md；虽不再由 bridge 调用/写盘，但易误导后续维护。
4. **C4 外部 hold_wakeup 未下线**：`~/.orca/wb-sign-notify/hold_wakeup.py` 与 crontab 仍在（手册已说明不本单执行）；需按手册由 PM 后续处理并留痕。

## 7. 复核结论

- **复核结论：FAIL（R11 不通过）**
- 可放行前置条件：修复 B1（测试回归）并更新 E1 真实证据；补齐 B2（patch/入库封包包含 P1-2/P1-3/证据目录或明确剔除并更正交付件）；更正 B3/D-2/C1 文案。

## 8. 交付与留痕

- 本报告：`虚拟团队/流转/复核报告-DS-QA-305-独立复核-DS-DEV-330-测试质量.md`
- 台账：本回合追加 QA-305 复核记录（自取回合号规则按复核单执行；不推进状态）。
- 等待：用户点名后回报；不判 gate、不结案、不改索引状态。
