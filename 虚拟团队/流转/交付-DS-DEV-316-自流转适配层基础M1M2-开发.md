# 交付：DS-DEV-316 · 自流转适配层基础M1M2

- 单号：DS-DEV-316（派单：`虚拟团队/流转/派单-DS-DEV-316-自流转适配层基础M1M2-开发.md`，执行范围 = 派单 §一、§五）
- 角色：开发工程师（接替会话；原开发会话通道 proto.sessionNotFound）
- 日期：2026-12-13
- 工作区：独立 git worktree `/tmp/dsdev316-wt`，branch `dev/dsdev316`，基线 commit `408e1e6`（PM-1349），交付 commit `ef6e767460c0e80aec543bfc9588647f7d907521`
- PM 主仓落点（按 05 §一非 PM worktree 交接硬规则同批导出）：
  - 交付件：`虚拟团队/流转/交付-DS-DEV-316-自流转适配层基础M1M2-开发.md`（本文件）
  - patch：`虚拟团队/流转/DS-DEV-316.patch` · 56160 B · MD5 `8d6c561e7fa37beb5913e2d4ca67a24c` · mtime 2026-12-13 21:09:10
  - 取证件目录：`data/dsdev316/`（data/ 永不进 git，规则合规；清单见 Evidence Matrix）
- patch 基线事实：`git diff --stat 408e1e6..ef6e767` = **7 files changed, 1144 insertions(+), 0 deletions(-)**（全新增，零改写既有文件）
- 台账取号：水位 grep 自证 `## 回合 DEV-082` → 本单取 **DEV-083**；因本会话硬约束「不碰台账」，回合**未写入台账**，落账归 PM（见遗留事项 L3）。

## 一、影响面声明回执（05 §十.1）

本单声明影响面 = 以下 7 个新建文件（全部位于 `orchestrator/v1/` 下，无对既有文件的任何修改）：

| # | 文件 | 行数 | MD5 |
|---|---|---|---|
| 1 | `orchestrator/v1/adapters/__init__.py` | 7 | `96d396eac348ee42116f19d716c1e7e0` |
| 2 | `orchestrator/v1/adapters/base.py` | 107 | `e9b20e10f8e22c28bf819cad64266891` |
| 3 | `orchestrator/v1/adapters/null.py` | 24 | `376d6dfa4326f267858178f16697decd` |
| 4 | `orchestrator/v1/adapters/fs_queue.py` | 152 | `d14c99e4ef7723ec7763ef354866d7ff` |
| 5 | `orchestrator/v1/adapters/loader.py` | 229 | `7122a577ff67135c0933688f1e082e61` |
| 6 | `orchestrator/v1/config/agents.yaml` | 47 | `306a2c239e470af7203322fa1bd287a1` |
| 7 | `orchestrator/v1/tests/test_adapters.py` | 578 | `312d9997567b3802be6f560307e00904` |

**回执：实际改动与声明逐文件一致，范围外零改动。** 核心六文件（orchestrator/v1bridge/state_map/sign_gate/three_read/heartbeat.py）与 `orchestrator/proto/` 对本单基线的 diff 为空（E8，0 字节 = PASS，判读见 `data/dsdev316/E8_note.txt`）。未 commit / 未 push PM 主仓；未用 `git add .` / `-A`。

## 二、【交付】三必答

1. **数据口径声明**：本单不触碰行情/因子/复权数据，`fusiontrader.db`、`store_str_minute_history.db`、`new_tdx` 副本一律未读未写。唯一磁盘写入面 = 测试沙箱临时目录与 worktree 副本内 `state/`（取证后已复位），不涉及任何数据口径。
2. **指标来源声明**：本单无指标计算。文中全部数字（行数 / 测试数 49+84+41=174 / MD5 / 退出码）均来自本会话命令实测，取证日志落盘于 `data/dsdev316/`。
3. **未成交记录声明**：不适用——本单非选择/交易链路，无成交、无候选池、无回测。

## 三、改了什么 / 怎么验收 / 自查结果

### 3.1 改了什么（M1 适配器契约 + M2 配置与兜底）

- **base.py**：`DeliveryResult(ok,channel,detail,retryable)` / `ProbeResult(status∈{alive,needs_attention,dead,unknown})` 数据类；`SessionAdapter` Protocol（runtime_checkable，`deliver(role,task_id,pointer_path,stage)` / `probe(role)`）；`ExceptionSafeAdapter` 基类——公开 deliver/probe 捕获**一切异常**转结果对象，任何情况下不把异常抛给调用方；`UnimplementedAdapter` 占位（detail 恒为 `adapter not implemented (DS-DEV-318)`，retryable=True）。
- **null.py**：`NullAdapter`，deliver 恒 `(True,"null","noop")`、probe 恒 alive，零磁盘写入（M2 降级链占位用）。
- **fs_queue.py**：文件队列兜底通道。指针文件 `state/dispatch/<role>/<task_id>.md`，front-matter 五字段（task_id/role/stage/pointer_path/created_at），正文仅一行指针说明（不变量 2：只投指针不投正文）；`mkstemp + fsync + os.replace` 原子写；幂等：同 (task_id,stage,pointer_path) 内容一致 → `unchanged:` 不重写，stage 变化 → 同文件更新且保留原 created_at；写入一律过 `safeio.guard_write`（被拒 → retryable=False 且留痕 violations.jsonl）；路径守卫：role/task_id 仅 `[A-Za-z0-9_-]` + resolve 后必须落在 dispatch 目录内。
- **loader.py**：`load_chain(role)` 永不抛异常，返回 `(适配器链, 告警列表)`；优先级 = 运行时注册表 `state/agents_runtime.json` > yaml `${ENV}` 展开 > 跳过；链尾恒有 fallback（默认 fs_queue，类型去重）；yaml 缺失/坏 YAML/顶层非映射/二进制垃圾 → 告警 + 全角色落兜底链；密钥纪律（不变量 5）：session 只允许 `${ENV_NAME}`，40 位 hex、含 token/secret/key= 字面、任意普通字面量一律判非法跳过并告警；环境变量未定义 → 跳过该适配器，**绝不把 `${VAR}` 字面当会话标识**；`load_wakeup` 五参数（repeat_sec/backoff/max_wakes/upgrade_after_min/digest_sec）坏值回落默认。
- **config/agents.yaml**：7 角色（pm/dev/qa/ar/de/guardian/supervisor）各 `[zcode_app(${FT_*_SESSION}), fs_queue]`，`fallback: fs_queue`，wakeup 段五参数；头部注释写明注册表优先级与密钥禁入。zcode_app 类型本单未注册 → 加载为占位实例（真实实现归 DS-DEV-318）。
- **tests/test_adapters.py**：41 个用例覆盖 E2–E6、E10 与 R1–R8 全部反例（见 §四映射表）。

### 3.2 怎么验收（PM/复核按此复跑）

前置（05 §一.11 主仓复现法）：在 PM 主仓任一干净工作区 `git apply --check 虚拟团队/流转/DS-DEV-316.patch` 通过（本单全新增文件，无冲突面）后 `git apply`。复跑命令：

```bash
cd orchestrator/v1
# ① 本单新增 41 用例（预期 Ran 41 … OK）
python3 -m unittest -v tests.test_adapters
# ② 全量回归（预期 Ran 49，仅 1 个既有失败 = 基线同款，见 L1；预期 Ran 84 OK）
python3 -m unittest discover -s . -t . -p "test_*.py"
python3 -m unittest -v tests.test_min_loop_contract tests.test_accept_routing_079 \
  tests.test_hold_refresh_081 tests.test_r11_exempt_channel_083 tests.test_three_read_077 \
  tests.test_three_read_078 tests.test_three_read_085_shorthand \
  tests.test_validate_deliverable_head tests.test_080_isolation_guard
# ③ 平台中性机械检索（预期无命中，grep rc=1）
grep -inE "orca|zcode|trae|workbuddy|mira|dsh|/home/|~" adapters/*.py
# ④ 零平台回归 CLI（预期 selfcheck=0 board=0 advance=既有数据码 sign-missing=2，与改前一致）
python3 orchestrator.py selfcheck; echo rc=$?
python3 orchestrator.py board; echo rc=$?
```

### 3.3 自查结果（本会话实测）

- 本单 41 用例：**OK（41/41）**。
- 全量三组：root discover 49（1 失败为**基线既有**，同名同因，非本单引入，见 L1）；tests/ 目录 84 OK；test_adapters 41 OK。改前基线对照 = 完全一致（A1–A4 两份日志逐字节同结果码）。
- E9 CLI 退出码改前后副本对照全等：selfcheck 0/0、board 0/0、advance 3/3（副本内既有 HOLD 数据形态所致，两副本相同）、sign-missing 2/2。
- E8 核心六文件 + proto diff 0 行；E7 适配器四文件平台专名/绝对路径零命中。
- 硬约束自查：未 commit/push PM 主仓 ✓；未 `git add .`/`-A`（worktree 内逐文件点名 add）✓；未碰真实卡片/tasks//state//hold/、纲领、索引、台账、流水（全部操作在 worktree 副本，用后 `git checkout --` 复位）✓；未读仓库外文件 ✓；仅标准库 + 既有 pyyaml，无 subprocess 调用 ✓；无写回执（DONE）代码路径 ✓。

## Evidence Matrix

取证脚本：`data/dsdev316/run_evidence_316.sh`（4386 B · MD5 `9a8a9b9c43575432541c9fb3613ec19e`）。下表 size 单位字节，路径均相对仓库根 `data/dsdev316/`（除注①外，mtime 列均为 `stat` 实测值，2026-12-13 20:57–21:09）。

| E 项 | 判据 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|---|
| E1 | 影响面=声明7文件 | `git status --porcelain` + `git diff --stat` | 7 文件全新增 +1144/-0 | `E1_worktree_status.txt` / `E1_diff_stat.txt` | 2026-12-13 20:58:15 / 2026-12-13 21:09:03 | 4497 / 433 | `c6bce81d2fb8d0904a485019700e0bb8` / `0415dc12c920ee1d0b50f4211d698426` |
| E2 | null 通道零副作用 | `TestContract.test_null_semantics_and_no_write / test_null_probe_alive` | OK | `A5_patched_test_adapters.log` | 2026-12-13 20:57:39 | 6901 | `16f35e3a51f9d16e397f6f9c25feea55` |
| E3 | fs_queue 落盘五字段指针（原子、无残留 tmp） | `TestFsQueue.test_pointer_written / test_atomic_no_tmp_leftover` | OK | 同 A5 | 2026-12-13 20:57:39 | 6901 | 同上 |
| E4 | 幂等：重复投递不重写 / stage 更新保 created_at | `TestFsQueue.test_idempotent_same_triple / test_stage_update_same_file` | OK | 同 A5 | 2026-12-13 20:57:39 | 6901 | 同上 |
| E5 | yaml 缺失/坏文件/二进制 → 落兜底链不抛 | `TestLoader.test_missing_yaml / test_broken_yaml / test_load_chain_never_raises` | OK | 同 A5 | 2026-12-13 20:57:39 | 6901 | 同上 |
| E6 | 注册表 > env > 跳过；注册表损坏回落 yaml | `TestLoader.test_runtime_registry_beats_yaml / test_registry_override_value_used / test_registry_corrupt_falls_back_yaml / test_registry_missing_all_fallback` | OK | 同 A5 | 2026-12-13 20:57:39 | 6901 | 同上 |
| E7 | 平台专名/绝对路径零命中 | `grep -inE "orca|zcode|trae|workbuddy|mira|dsh|/home/|~" adapters/*.py` | rc=1 无命中（agents.yaml 的 `zcode_app` 为配置类型名，§一.5 要求，不属代码） | `E7_platform_grep.txt` | 2026-12-13 20:58:15 | 452 | `49b604ecb24cabfe4b945918ea5c56a3` |
| E8 | 核心六文件+proto 零改动 | `git diff --name-only 408e1e6 -- <六文件> orchestrator/proto/` | 0 行（0 字节=PASS，见注②） | `E8_core_zero_change.diff` / `E8_note.txt` | 2026-12-13 20:58:15 / 2026-12-13 21:09:41 | 0 / 206 | — / `ba3a0943f04e5c4e76ba841e96f94669` |
| E9 | 零平台 CLI 改前后退出码一致 | base vs wt 各跑 selfcheck/board/advance/sign | 0/0, 0/0, 3/3, 2/2 全等 | `E9_exit_code_compare.log` | 2026-12-13 20:58:15 | 154 | `7bbcacb61f5a9967ac9bdc761588aaac` |
| E10 | 端到端：投递→回执→collect | `TestEndToEnd.test_e10_full_loop_accept`（沙箱：fs_queue 投递→模拟执行角色写 sessions/dev 回执→`v1bridge.collect` = accepted + done_inbox 落盘）；`test_e10_wrong_role_dir_rejected`（错角色目录→rejected）、`test_e10_missing_pending_epoch_rejected`（缺 PENDING epoch→rejected） | OK | 同 A5 | 2026-12-13 20:57:39 | 6901 | 同上 |
| E11 | 全量单测改前后对照 | root discover + tests/ + test_adapters 双副本四跑 | 基线 49(1既有失败)+84OK / 改后 49(同1)+84OK+41OK | `A1–A5` 五日志 | 2026-12-13 20:57:36 / 2026-12-13 20:57:37 / 2026-12-13 20:57:38 / 2026-12-13 20:57:38 / 2026-12-13 20:57:39 | 5543/13899/5541/13899/6901 | `3ce0b93d…` / `e9bdd52e…` / `fdc78d84…` / `6c3007d5…` / `16f35e3a…`（全称见注③） |

R 条款反例覆盖（均落盘于 A5 日志的 41 用例内）：

| 条款 | 反例 | 用例 | 结果 |
|---|---|---|---|
| R1 无写回执路径 | 目标名 DONE_* → guard_write 拒绝 + violations.jsonl 留痕；适配器源码静态 grep 无 `done_` 写路径 | `TestWriteGuard.test_done_name_blocked_and_logged / test_no_done_code_path_in_adapters` | OK |
| R2 不碰 tasks//hold/ | 投递全程后两目录字节级不变（哈希对照） | `TestWriteGuard.test_tasks_and_hold_untouched` | OK |
| R3 密钥不入仓库 | 40-hex / token= / secret= / key= / 普通字面 session 全判非法跳过 | `TestLoader.test_secret_literal_hex_rejected / test_secret_keyvalue_rejected / test_plain_literal_rejected` | OK |
| R4 坏配置不抛 | 缺文件/坏 YAML/顶层非映射/二进制垃圾 load_chain 均返回兜底链 | `TestLoader.test_missing_yaml / test_broken_yaml / test_load_chain_never_raises / test_chain_always_ends_fallback` | OK |
| R5 env 未定义 | `${FT_X}` 未展开 → 跳过该条，链尾 fs_queue 仍在，告警不含字面误用 | `TestLoader.test_env_undefined` | OK |
| R6 路径穿越 | role=`../evil`、task_id=`a/b` 等 → retryable=False 拒写、无盘上副作用 | `TestFsQueue.test_path_guard_rejects / test_root_escape_still_contained` | OK |
| R7 无平台名/绝对路径/subprocess | E7 grep + 源码静态扫描 | `TestWriteGuard.test_no_platform_names_no_abs_paths` | OK |
| R8 核心零改动 | E8 git diff 空 + 六文件源文本不含 `adapters` import | `TestZeroPlatformRegression`（4 例：test_core_does_not_import_adapters / test_core_files_untouched_by_this_task / test_board_selfcheck_advance_sign_codes / test_advance_only_missing_card_zero） | OK |

注①：`虚拟团队/流转/DS-DEV-316.patch` 56160 B · MD5 `8d6c561e7fa37beb5913e2d4ca67a24c`（`git format-patch` 单文件，含基线/branch/worktree 头注与本交付件导出记录）。
注②：0 字节 diff 即「核心零改动」的 PASS 取证本身，非取证失败。
注③：A1=`3ce0b93d7a557ef123ff609dd84cd1fb`、A2=`e9bdd52e73159979324fc9153e4c5cee`、A3=`fdc78d84b3fce8ec3d467fa464842cdd`、A4=`6c3007d5c79d1878b1bdeb2f7a6004c0`、A5=`16f35e3a51f9d16e397f6f9c25feea55`。

## 五、遗留事项与风险（如实登记）

- **L1 基线既有失败（非本单引入）**：`test_state_map.TestSafeWriteGuard.test_authority_files_forbidden` 在基线 `408e1e6` 与改后 worktree 中同名同因各失败 1 次（A1/A3 完全一致）——该用例与 DS-DEV-312 白名单扩展后口径脱节。测试文件不在本单白名单内，未修；建议 PM 另派小单对齐。
- **L2 占位 detail 统一串**：`UnimplementedAdapter` 对所有未注册类型的 detail 恒含 `(DS-DEV-318)`（§一.5 字面要求）。若 yaml 先出现 DS-DEV-317 的 orca_cli 类类型，占位文案会误指 318——317/318 注册真实类型后此路径即退役，风险仅限过渡期文案。
- **L3 台账未落账**：DEV-083 已取号（水位 DEV-082 grep 自证），因本会话硬约束不写台账/索引，回合与状态列推进（已派发→待复核）请 PM 受理后落账。
- **L4 E9 advance rc=3**：副本内既有 HOLD 数据形态所致（基线副本同值），非本单行为；空夹具下的 0/0/0/2 语义由单测 `TestZeroPlatformRegression.test_board_selfcheck_advance_sign_codes / test_advance_only_missing_card_zero` 覆盖。
- **L5 运行时注册表位置**：按 PM-1350 裁决读仓库内 `state/agents_runtime.json`（设计 §4.4 原文的仓外位置已被派单 §〇改判，本单从新口径）。

## 六、实况 3 行

1. 取证件全量落 `data/dsdev316/`（12 件 + 脚本），patch 与交付件已同批导出 `虚拟团队/流转/`，导出后 MD5 复验一致——按 05 §一，本单自此视为已交付 PM。
2. 41 项新用例全绿、改前改后全量对照逐位一致、核心六文件 diff 为空：本单对现网骨架是可摘除增量（删 7 文件即回基线）。
3. 唯一红灯是基线自带的那个旧用例（L1），本单没让它更坏，也没越白名单去修。

—— 开发工程师 · DS-DEV-316 · 2026-12-13

**R7 返工注记（2026-12-13）**：返工原因——结案闸门 `validate_evidence_matrix` 硬校验要求二级标题精确为 `## Evidence Matrix`、表头含 `E 项/命令/输出摘要/产物路径/mtime/size/MD5` 七列，原交付件标题为 `## 四、Evidence Matrix`、表头为 `项/判据/命令/方式/结果摘要/产物/size/MD5`，不合规。返工范围——仅 §四 Evidence Matrix 段格式：标题改名、表头改为七列必需列、列名 `命令/方式`→`命令`、`结果摘要`→`输出摘要`、`产物`→`产物路径`、新增 `mtime` 列（`stat` 实测可读值）、首列保持 `E1`…`E11`；代码与取证未变：patch MD5 仍为 `8d6c561e7fa37beb5913e2d4ca67a24c`，`data/dsdev316/` 取证件内容与 MD5 未动，交付件正文其余段落未改。自检：`orchestrator.v1.orchestrator.validate_evidence_matrix` → `(True, [])`。
