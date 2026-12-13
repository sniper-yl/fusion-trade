# 交付：DS-DEV-320 · 骨架 sign close 写回索引状态与流水

- 单号：DS-DEV-320（派单：`虚拟团队/流转/派单-DS-DEV-320-骨架sign-close写回索引状态与流水-开发.md`，执行范围 = 派单 §一、§二、§五、§七）
- 角色：开发工程师
- 日期：2026-12-14
- 工作区：独立 git worktree `/tmp/dsdev320-wt`，branch `dev/dsdev320`，基线 commit `7947cea`（PM-1355 DS-DEV-316 结案）
- PM 主仓落点（按 05 §一非 PM worktree 交接硬规则同批导出）：
  - 交付件：`虚拟团队/流转/交付-DS-DEV-320-骨架sign-close写回索引状态与流水-开发.md`（本文件）
  - patch：`虚拟团队/流转/DS-DEV-320.patch` · 27274 B · MD5 `8ebe74bf1ef39dc0255150c2a5159970` · mtime 2026-12-14 00:03:46
  - 取证件目录：`data/dsdev320/`（data/ 永不进 git，规则合规；清单见 Evidence Matrix）
- patch 基线事实：`git diff --stat 7947cea` = **3 files changed, 512 insertions(+)**（2 新增 + 1 修改，零删除、零改写既有行）
- 台账取号：水位 grep 自证 `## 回合 DEV-082`（DEV 段在盘最高号）→ 本单取 **DEV-084**；因本会话硬约束「不碰台账」，回合**未写入台账**，落账归 PM（并请 PM 协调 DS-DEV-316 未落账的 DEV-083，见遗留事项 L2）。

## 一、影响面声明回执（05 §十.1）

本单声明影响面 = 派单 §二 三文件，实际改动逐文件一致，范围外零改动：

| # | 文件 | 性质 | 行数 | MD5 |
|---|---|---|---|---|
| 1 | `orchestrator/v1/writeback.py` | 新增 | 162 | 见 patch（新增文件，交付件不重复列源码 MD5，以 patch 为准） |
| 2 | `orchestrator/v1/orchestrator.py` | 修改 | +20（仅 close 成功分支接线 + `--round` 参数） | 同上 |
| 3 | `orchestrator/v1/tests/test_writeback.py` | 新增 | 330 | 同上 |

**回执：实际改动与声明一致，范围外零改动。** 核心六文件（state_map/v1bridge/three_read/heartbeat/sign_gate/safeio）与 `orchestrator/proto/` 对基线 diff 为空（E7）；`sign` 五步顺序、`--back-to` 回边、闸门三拒、证据矩阵闸门判据均未改动。未 commit / 未 push PM 主仓；未用 `git add .` / `-A`（worktree 内改动未 add，patch 由 `git diff` 导出）。

## 二、【交付】三必答

1. **数据口径声明**：本单不触碰行情/因子/复权数据，`fusiontrader.db`、`store_str_minute_history.db`、`new_tdx` 副本一律未读未写。唯一磁盘写入面 = 测试沙箱临时目录（tempfile）与取证实测夹具，真实索引/流水/台账仅以 md5 前后对照方式只读验证。
2. **指标来源声明**：本单无指标计算。文中全部数字（用例数 11 / 显式套件 136 / root discover 49 / MD5 / 退出码）均来自本会话命令实测，取证日志落盘于 `data/dsdev320/`。
3. **未成交记录声明**：不适用——本单非选择/交易链路，无成交、无候选池、无回测。

## 三、改了什么 / 怎么验收 / 自查结果

### 3.1 改了什么

- **`writeback.py`（新增）**：`writeback_close(tid, index_row, index_path, flow_path, round_label, who)` ——
  - 索引：按行定位目标行（编号 + 单号双匹配 + 系统线/策略线区块判定），`_splice_status` 只替换该行第 3 格（状态格）为 `**结案**`，其余字节不动；
  - 流水：尾部追加一行五列（日期 / 单号 / 状态变化 / 依据回合 / 备注），依据回合默认 `sign-close/<who>@<ISO8601>`，可由 `sign --round` 覆盖；
  - 原子写：`_atomic_write` = `tempfile.mkstemp` + `fsync` + `os.replace`，中途失败目标保持原样、临时文件清理并重抛；
  - 幂等：状态格已是结案 → 索引零写入；流水尾部已记该单结案 → 不重复追加；
  - 拒绝：SL-* 单号入口拒绝；行落在策略线区块拒绝；DONE_* / 台账名写目标拒绝 + `state/violations.jsonl` 留痕（拒而不静默）；
  - 台账：本模块不构造台账路径常量，任何误指由守卫拒绝（§五.4）。
- **`orchestrator.py`（修改，仅 close 成功分支）**：`move_task(done)` + `resolve_hold` 之后调用 `writeback.writeback_close`，写目标与三读同源（`index_override`/`flow_override` 优先，夹具单绝不误写真实文件）；失败 catch（`WriteBackError`/`SafeWriteError`/`OSError`）→ `write_hold` 留痕 + `log_event` + **返回 1**（不得「卡片 done 而索引未写」且静默 0）。另加 `--round` 可选参数（缺省不强制）。五步顺序/回边/闸门判据零改动。
- **`test_writeback.py`（新增，11 用例）**：E1–E6 正向（夹具 tempfile，索引/流水样例与真实同构）+ R1/R3/R5 反例 + 2 个 `cmd_sign` close 端到端（全沙箱重定向 V1_ROOT/TASKS/HOLD/SESSIONS/v1_write，真实 tasks/hold/state 零接触）。

### 3.2 怎么验收（PM/复核按此复跑）

前置：在 PM 主仓任一干净工作区 `git apply --check 虚拟团队/流转/DS-DEV-320.patch` 通过后 `git apply`。复跑命令：

```bash
cd orchestrator/v1
python3 -m unittest -v tests.test_writeback          # 预期 Ran 11 … OK
python3 -m unittest tests.test_min_loop_contract tests.test_accept_routing_079 \
  tests.test_hold_refresh_081 tests.test_r11_exempt_channel_083 tests.test_three_read_077 \
  tests.test_three_read_078 tests.test_three_read_085_shorthand \
  tests.test_validate_deliverable_head tests.test_080_isolation_guard tests.test_adapters \
  tests.test_writeback                                # 预期 Ran 136 … OK
python3 -m unittest discover -s . -t . -p "test_*.py" # 预期 Ran 49，1 失败=基线既有（L1）
python3 orchestrator.py selfcheck; echo rc=$?          # 预期 rc=0
python3 orchestrator.py board; echo rc=$?              # 预期 rc=0
grep -inE "orca|zcode|trae|workbuddy|mira|dsh|/home/" writeback.py orchestrator.py tests/test_writeback.py
                                                       # 预期 rc=1 零命中
```

### 3.3 自查结果（本会话实测）

- 新套件 11/11 OK；显式套件 136 OK（含既有 125 + 新 11）；root discover 49 仅 1 失败 = 基线既有（`test_state_map.TestSafeWriteGuard.test_authority_files_forbidden`，基线 408e1e6 worktree 同败复证，L1 非本单引入）。
- E1 改动行 = 仅目标行（夹具行号 7），他行逐字节一致；E2 流水恰好 +1 行五列；E3 二次写回 md5 双不变；E4 无 tmp 残留；E5 真实台账 md5 前后一致；E6 SL 入口 + 策略区块双拒绝、零改动。
- R1 行缺失 → `WriteBackError` + 双文件 md5 不变；R3 流水误指台账 → 守卫拒绝 + violations 留痕 + 台账 md5 不变；R5 `os.replace` 抛错 → 目标原样、tmp 清理、异常上抛。
- 端到端：`cmd_sign close` 夹具单 rc=0 → 卡片 done + 索引状态格 `**结案**` + 流水追加（依据回合 `PM-1357` 经 `--round` 覆盖生效）；写回失败场景 rc=1 + hold 留痕（类型 `writeback_failed`）+ 流水零改动。
- 硬约束自查：未 commit/push PM 主仓 ✓；未 `git add .`/`-A` ✓；未碰真实索引/流水/台账（全夹具 + md5 只读对照）✓；核心六文件 + proto diff 空 ✓；平台专名/绝对路径 grep 零命中 ✓；无 subprocess ✓；未写复核报告 ✓；未改派单文件 ✓。

## Evidence Matrix

取证脚本：`data/dsdev320/run_evidence_320.py`（8284 B · MD5 `d2af834a72d8f204f45770b634347cdd`）。下表 size 单位字节，路径均相对仓库根（`data/dsdev320/` 与 `虚拟团队/流转/`），mtime 均为 `stat` 实测值（2026-12-14 00:03）。

| E 项 | 判据 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|---|
| E1 | close 后索引状态格写回（该行其余列 + 其他行逐字节不变） | `writeback.writeback_close` 夹具 + before/after 行级 diff | 改动行=[7]（仅目标行）；他行逐字节一致=True | `E1_index_writeback.log` | 2026-12-14 00:03:19 | 265 | `019b4ef8bccc1553598cfa5931e75703` |
| E2 | close 后流水恰好多 1 行、五列齐全 | 同上 + 流水行计数 | 数据行数=3（表头+历史+新）；五列=5 | `E2_flow_append.log` | 2026-12-14 00:03:19 | 203 | `1b95bd9aee893d62b5b265693b622c59` |
| E3 | 幂等：重复写回零改动 | 二次 `writeback_close` + md5 对照 | index_changed=False；flow_appended=False；双 md5 不变=True | `E3_idempotent.log` | 2026-12-14 00:03:19 | 93 | `0780003541301d0529dbca3a884f05fb` |
| E4 | 原子写（tmp + os.replace；无残留） | 写回后 glob `*.tmp` | tmp 残留=[]（期望=[]） | `E4_atomic.log` | 2026-12-14 00:03:19 | 29 | `6e449322e7c949c23afc96da666a4453` |
| E5 | 台账零写入 | 真实台账 md5 前后对照 + 源码路径构造扫描 | 台账 md5 前后一致=True；无台账路径构造 | `E5_ledger_untouched.log` | 2026-12-14 00:03:19 | 31 | `fbe9e0dfd7c4fd6d0e64ae39d873f40a` |
| E6 | SL 行拒绝（入口 + 策略区块），策略表零改动 | `writeback_close("SL-DEV-001", 5001)` + 错配区块夹具 | SL 行拒绝；索引/流水 md5 不变=True | `E6_sl_rejected.log` | 2026-12-14 00:03:19 | 142 | `8c3a7c65b1c4d39416428a4c2aaa3be3` |
| E7 | 回归：套件全绿 + CLI + 核心零改动 + 平台无关 | unittest 三跑 + selfcheck/board + git diff 核心六文件 + proto + grep | 新 11 OK / 显式 136 OK / root 49（1 基线既有失败=L1）；selfcheck=0 board=0；核心+proto diff 空；grep rc=1 | `E7_regression.log` | 2026-12-14 00:03:34 | 1654 | `12b26379fa18dcb705378d8fe0479473` |

R 条款反例覆盖（取证文件均落盘 `data/dsdev320/`）：

| 条款 | 反例 | 期望行为 | 取证 | 结果 |
|---|---|---|---|---|
| R1 | 索引中找不到该单行（编号错） | 非零报错（`WriteBackError`）+ 索引/流水零改动 | `R1_row_not_found.log` | 报错「索引 #1000 找不到 DS-DEV-321 行」；双 md5 不变=True |
| R2 | 重复写回同一单（已结案） | 幂等不重复追加（并入 E3） | `E3_idempotent.log` | 双 md5 不变=True |
| R3 | 写目标误指台账 | 守卫拒绝 + violations 留痕 + 台账零改动 | `R3_ledger_target_rejected.log` | 拒绝「⛔ 台账禁写」；留痕末行含 guard 原因；台账 md5 不变=True |
| R4 | 写目标为策略线行（SL-*） | 拒绝 + 留痕（并入 E6） | `E6_sl_rejected.log` | 双拒绝路径均生效、零改动 |
| R5 | 模拟 `os.replace` 抛错 | 目标原样、tmp 清理、异常上抛 | `R5_replace_fails.log` | 异常「disk on fire」上抛；双 md5 不变=True；tmp 残留=[] |

## 四、遗留事项与风险（如实登记）

- **L1 基线既有失败（非本单引入）**：`test_state_map.TestSafeWriteGuard.test_authority_files_forbidden` 在基线 `408e1e6` worktree 复证同败（DS-DEV-312 白名单扩展后口径脱节），与 DS-DEV-316 交付件 L1 同一事项。测试文件不在本单白名单内，未修；建议 PM 另派小单对齐。
- **L2 台账取号协调**：本单取 DEV-084（DEV 段在盘最高号 DEV-082，DEV-083 系 DS-DEV-316 未落账取号）。请 PM 落账时一并协调 316 的 DEV-083 占用，避免双单撞号。
- **L3 写回顺序语义**：写回发生在 `move_task(done)` 之后（卡片 done 先行）。写回失败时卡片已 done、索引未写，由 rc=1 + hold 显式暴露（§五.5 要求），`advance` 漂移检测兜底；若 PM 认为应改为「索引先写、卡片后 done」，属行为变更需另立单，本单未动。
- **L4 流水文件缺失跳过**：`flow_path` 不存在（样例夹具无流水文件）时跳过追加不报错——生产路径流水恒在，行为无影响；夹具兼容所需（如实登记）。

## 五、实况 3 行

1. 取证件全量落 `data/dsdev320/`（10 件 + 脚本），patch 与交付件已同批导出 `虚拟团队/流转/`，导出后 MD5 复验一致——按 05 §一，本单自此视为已交付 PM。
2. 11 项新用例全绿、既有 136 项显式套件全绿、核心六文件 + proto 零改动、真实索引/流水/台账零接触：本单对现网骨架是可摘除增量（删 3 文件即回基线）。
3. 唯一红灯是基线自带的那个旧用例（L1），本单没让它更坏，也没越白名单去修。

—— 开发工程师 · DS-DEV-320 · 2026-12-14
