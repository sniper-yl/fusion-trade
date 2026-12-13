# 交付：DS-DEV-318 · 自流转适配层 M5：zcode_cli 迁移 + zcode_app 适配器

- 单号：DS-DEV-318（派单：`虚拟团队/流转/派单-DS-DEV-318-自流转适配层M5-zcode适配器-开发.md`，执行范围 = 派单 §一、§五）
- 角色：开发工程师
- 日期：2026-12-14
- 工作区：独立 git worktree `/tmp/dsdev318-wt`，branch `dev/dsdev318`，基线 commit `c0b5b8d`
- PM 主仓落点（按 05 §一 非 PM worktree 交付交接硬规则同批导出）：
  - 交付件：`虚拟团队/流转/交付-DS-DEV-318-自流转适配层M5-zcode适配器-开发.md`（本文件）
  - patch：`虚拟团队/流转/DS-DEV-318.patch` · 48098 B · MD5 `49a9ea74a0721c8fa4c7d3769e62e716` · mtime 2026-12-14 01:41:23
  - 取证件目录：`data/dsdev318/`（`data/` 永不进 git，规则合规；清单见 Evidence Matrix）
- patch 基线事实：`git diff --stat` = **6 files changed, 951 insertions(+), 14 deletions(-)**（3 新增 + 3 修改，零删除既有行）。在基线 `c0b5b8d` 的干净归档上 `git apply --check` rc=0；三个被修改文件（loader.py / agents.yaml / test_adapters.py）在 PM HEAD `b9fb441` 与基线逐字节一致，patch 可直接套用。
- 台账：本会话按红线不写台账（回合落账归 PM）；未 commit / 未 push。

## 一、影响面声明回执（05 §十.1）

本单声明影响面 = 派单 §二 六个文件，实际改动逐文件一致，范围外零改动：

| # | 文件 | 性质 | 行数 | 源码 MD5（worktree 实测） |
|---|---|---|---|---|
| 1 | `orchestrator/v1/adapters/zcode_cli.py` | 新增 | 155 | `80573de1348e893ad6f71f8925296b26` |
| 2 | `orchestrator/v1/adapters/zcode_app.py` | 新增 | 298 | `dfaa04a583d0c0b1dd702a7c985e0b17` |
| 3 | `orchestrator/v1/adapters/loader.py` | 修改（+34/−8） | 255 | `1d2d57c4e9c66bb78c120778e7d3ab42` |
| 4 | `orchestrator/v1/config/agents.yaml` | 修改（+10/−8） | 49 | `2b81e27f54eb32dec5614f76d574d05f` |
| 5 | `orchestrator/v1/tests/test_zcode_adapters.py` | 新增 | 455 | `93e894db3d77b9e855a9c5c8de66c24d` |
| 6 | `orchestrator/v1/tests/test_adapters.py` | 修改（仅 `test_normal_chain` 两条断言） | — | `32ffc2e26e35f2fe9827196112a3a31f` |

**回执：实际改动与声明一致，范围外零改动。**

- 核心六文件（`state_map / v1bridge / three_read / heartbeat / sign_gate / safeio`）+ `orchestrator/proto/` 对基线 `git diff` 为空（`data/dsdev318/git-diff.log`，末节 `(end)` 前无输出）。
- `orchestrator.py` 零改动；`base.py / fs_queue.py / null.py / wakeup.py` 零改动。
- 未碰真实索引 / 流水 / 台账 / 纲领；未用 `git add .` / `-A`（worktree 内改动全程未 add，patch 由 `git diff` 导出；仅用 `git add -N <三个新文件>` 让 diff 收录新文件，随后 `git reset` 撤回）。
- 测试运行会在 `orchestrator/v1/state/violations.jsonl` 追加守卫留痕、并生成 `state/dispatch/` 夹具指针（既有套件的正常副产物）——交付前已 `git checkout --` 还原 + 删除，worktree 最终状态只剩上表六个文件。

## 二、【交付】三必答

1. **数据口径声明**：本单不触碰行情 / 因子 / 复权数据；`data/fusiontrader.db`、`data/store_str_minute_history.db`、`~/tdx_data/new_tdx` 一律未读未写。唯一磁盘写入面 = 测试沙箱临时目录（`tempfile`）+ `data/dsdev318/` 取证件。真实平台侧只做了**只读探测**（`session/list` 查询 + `zcode version`），未向任何真实会话投递消息（见 L3）。
2. **指标来源声明**：本单无指标计算。文中全部数字（新用例 25 / adapters 回归 41 / 两套合并 66 / 顶层 discover 49 / patch 48098 B / 各 MD5 / 退出码）均来自本会话命令实测，日志落盘 `data/dsdev318/`。
3. **未成交记录声明**：不适用——本单非选择 / 交易链路，无成交、无候选池、无回测。

## 三、实现要点（逐条对应派单 §1 硬约束）

### 3.1 `zcode_cli.py`：迁移 + 删除 bridge 自写 DONE 路径

- 只迁 `orchestrator/proto/zcode_bridge.py` 的 `call_zcode` 中「跑一轮 CLI 把指针消息送进会话」一段；usage 解析 / 归档 / PENDING 扫描属数据面与编排面职责，**不迁入**（适配器只做推送）。
- **自写回执路径已删除**（不变量 3）：`grep -n "DONE_" adapters/zcode_cli.py` 零命中；`safeio.guard_write` 仍机械拒绝该文件名（`test_done_guard` 复跑通过，见 E2）。
- 投递内容只有四项（不变量 2）：单号 / 任务单路径 / 当前阶段 / 一行指令；不含判据、提示词正文、阈值。
- argv 形如：`<bin> --prompt "<指针消息>" --cwd <仓库根> [--resume <session>]`；session 为空 = 新开会话（不加 `--resume`，detail 注明）。
- 二进制解析顺序（派单 §1.2）：① yaml 该条 `binary`（`${ENV}` 展开）→ ② 环境变量 `ZCODE_BIN` → ③ `shutil.which("zcode")`；全失败 → `ok=False, retryable=False`（永久不可用，链式降级）。
- 降级语义：输出含 `session not found` / `sessionNotFound` → `retryable=False`；`TimeoutExpired` → 已 kill + `retryable=True`；`OSError` → `retryable=False`；非零退出 → `retryable=True`。一切异常由基类转结果对象，不上抛。

### 3.2 `zcode_app.py`：按实测协议实现（约束 ③）

- 传输：`zcode app-server` 子进程，stdio 换行分隔 JSON；**不带 `jsonrpc` 键**（实测被拒，见 §四 A）。
- 投递序列（实测）：`session/resume {sessionId}` → `session/send {sessionId, content}`；`content` 为同一指针消息（与 cli 共用 `pointer_message`，避免两套文案）。
- 服务端反向请求必须应答：`session/requestRuntimePreferences`（须回 `{"nativeSearchEnhancementsEnabled": false}`，回 `{}` 会 `ensureReady operationFailed`）、`session/readReplyLanguage`、`interaction/requestOfficialMcpAuthHeaders`。方法名命中 `permission/approval/approve/needs_attention` → 记 `needs_attention` 并尽力应答，detail 追加 `needs_attention: <method>`（供 DS-DEV-317 升级消费）。
- 降级语义：`sessionNotFound`（`-32004`）→ `retryable=False`；启动失败 / EOF / 半截 JSON / 超时 → `ok=False, retryable=True`；子进程 `terminate → wait(5) → kill → wait(5)` + 关闭管道，测试断言无残留。
- `_probe`：`session/list`（超时 `min(timeout, 60s)`）→ 条目缺失 = `dead`；状态命中待批集合或 `pendingPermissions` 非空 = `needs_attention`；`idle/running/starting/ready` = `alive`；其余 = `unknown`。

### 3.3 `loader.py`：接线且不写平台专名

- `_make` 保持 ≤15 行：`_adapter_class(type)` 静态表优先，否则按**同名模块动态导入**（类型名限 `[a-z][a-z0-9_]*`），模块导出 `ADAPTER_CLASS`。因此 loader 内**零平台专名**（E8 静态 grep 只命中 `zcode_*.py`）。
- `binary` 透传：仅当目标类 `__init__` 显式声明 `binary` 形参时才传入（`inspect.signature`），null/fs_queue 不受影响。
- 兜底链不变：`fallback` 缺省 `fs_queue`，任何配置失败仍落 `fs_queue` + 告警，加载器永不抛异常。

### 3.4 `config/agents.yaml`

- 7 个角色统一：`- {type: zcode_app, binary: "${ZCODE_BIN}", session: "${FT_<ROLE>_SESSION}"}`，链序 `zcode_app → fs_queue`。
- 无绝对路径、无密钥字面量；注释补两条：同名模块解析规则、binary 只从 yaml/env/which 取值。

## 四、协议探明（`zcode app-server` 实测原文，脱敏）

探针脚本 `data/dsdev318/protocol-probe.log`（5237 B）；真实二进制版本 `zcode 4.2.0`。

**A. 协议不是 JSON-RPC 2.0**（带 `jsonrpc` 键被拒）：

```
C->S {"jsonrpc":"2.0","id":1,"method":"initialize"}
S->C {"error":{"code":-32600,"data":{"issues":[{"code":"unrecognized_keys","keys":["jsonrpc"],"message":"Unrecognized key: \"jsonrpc\""}]}}}
```

**B. 无握手步骤**（`initialize` 不存在）：

```
C->S {"id":2,"method":"initialize"}
S->C {"error":{"code":-32601,"message":"Method not found: initialize"},"id":2}
```

**C. `session/list`**：

```
C->S {"id":3,"method":"session/list","params":{}}
S->C {"id":3,"result":{"sessions":[
  {"sessionId":"sess_051febda-…","status":"idle","mode":"build","sessionKind":"interactive",
   "title":"项目经理","workspace":{"workspacePath":"/home/super/workbuddy/fusion-trade"}},
  {"sessionId":"sess_6331715b-…","status":"idle", …}
]}}
```

**D. `session/resume` 不存在会话 → `-32004`**：

```
C->S {"id":4,"method":"session/resume","params":{"sessionId":"sess_00000000-0000-0000-0000-000000000000"}}
S->C {"error":{"code":-32004,"message":"Session not found: sess_00000000-0000-0000-0000-000000000000"},"id":4}
```

**E. 未 resume 直接 send → 运行时未就绪**：

```
C->S {"id":5,"method":"session/send","params":{"sessionId":"sess_…","content":"…"}}
S->C {"error":{"code":-32004,"data":{"code":"runtimeNotReady"},"message":"Session runtime is not ready"},"id":5}
```

**F. `session/create` 期间服务端反向请求**（客户端必须应答，否则 `ensureReady operationFailed`）：

```
S->C {"id":"server-1","method":"session/requestRuntimePreferences",
      "params":{"sessionId":"sess_6331715b-…","scope":"runtime-materialization"}}
C->S {"id":"server-1","result":{"nativeSearchEnhancementsEnabled":false}}
S->C {"id":"server-2","method":"interaction/requestOfficialMcpAuthHeaders",
      "params":{"mcpKey":"image_search","pluginId":"image-search@zcode-plugins-official","requestId":"official-mcp-auth:1"}}
C->S {"id":"server-2","result":{}}
S->C {"id":6,"result":{"protocol":{"name":"ZCode Protocol","version":1},"session":{…},"projection":{"status":"idle","pendingPermissions":[]}}}
```

**G. `session/resume` 后 `session/send` → 受理回执（回合异步执行）**：

```
C->S {"id":7,"method":"session/send","params":{"sessionId":"sess_6331715b-…","content":"只回复OK"}}
S->C {"method":"state.updated","params":{"patch":{"status":"running"},"reason":"prompt_started"}}
S->C {"id":7,"result":{"accepted":true,"sessionId":"sess_6331715b-…","stateRevision":1}}
S->C {"kind":"turn-started", …} → {"kind":"turn-completed", …}
```

**结论**：帧 = 换行分隔 JSON；请求 `{id,method,params}`，响应 `{id,result}` / `{id,error:{code,message}}`，通知 `{method,params}`，服务端反向请求 `{id:"server-N",…}` 需应答。**无 `jsonrpc` 键、无握手**。

**协议未覆盖（如实登记）**：真实运行中**未观察到**权限/审批类反向请求（本次探明回合是纯文本问答）。适配器的审批信号因此按「方法名关键词 + `session/list` 状态集合 + `pendingPermissions` 非空」实现，假服务已按 `interaction/requestPermission` 验证（`fake-app-protocol-approval.jsonl`）；真实方法名标 **未查证·待核**（L2）。

**真实平台探测**（`real-platform-probe.log`）：`zcode_app.probe(真实会话)` → `alive(idle)`；`zcode_cli.probe` → `alive(4.2.0)`；伪造会话号 → `dead(会话不在 session/list)`。

## Evidence Matrix

取证件全部落 `data/dsdev318/`（相对 worktree 根），mtime / size / MD5 均为 `stat` / `md5sum` 实测（2026-12-14）。

| E 项 | 判据 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|---|
| E1 | cli 投递成功且 argv 只含四项 | `python3 -m unittest tests.test_zcode_adapters` + 假 CLI 记录 argv | 25 tests OK；argv=`["--prompt","【骨架投递】单号：DS-DEV-318｜阶段：dev…","--cwd",…,"--resume","sess_demo"]`；无判据正文 | `test_zcode_adapters.log`；`fake-cli-argv-ok.jsonl`；`fixtures-run.log` | 2026-12-14 01:03:34 / 01:03:21 / 01:03:22 | 3053 / 270 / 2510 | `752b2595db7bae8bfb672fcab18c551d` / `11d1437d18c8c88405b5bc20d8516da5` / `9540c36fb608ac74750ba97fd34039e9` |
| E2 | 不代写 DONE；守卫仍拒 | `test_e2_no_done_write_path` + `python3 -m unittest test_done_guard` + grep | 用例断言 `sessions/*/DONE_*` 零新增；`grep DONE_ zcode_cli.py` 零命中；done_guard 套件 OK | `test_done_guard.log`；`static-grep.log` | 01:03:41 / 01:03:49 | 1213 / 2696 | `34713fe610f3abb35624f4ad4a0fa7d0` / `a3b9a4e69e4108f8627c1e3cc675befe` |
| E3 | sessionNotFound → 永久失败并降级 | `test_e3_session_not_found_permanent` + `test_e3_chain_degrades_to_fs_queue` + 假 CLI notfound 模式 | `ok=False retryable=False`；链上第二环 fs_queue 被调用并落指针 | `fixtures-run.log`；`fake-cli-argv-notfound.jsonl` | 01:03:22 / 01:03:21 | 2510 / 270 | `9540c36fb608ac74750ba97fd34039e9` / `11d1437d18c8c88405b5bc20d8516da5` |
| E4 | 二进制缺失 / 非零 / 超时三态 | `test_e4_binary_missing_permanent`、`test_e4_nonzero_retryable`、`test_r4_timeout_terminates_child` | 缺失→`retryable=False`；非零→`retryable=True`；超时→按时终止、无残留、无异常上抛 | `test_zcode_adapters.log` | 01:03:34 | 3053 | `752b2595db7bae8bfb672fcab18c551d` |
| E5 | app 协议投递成功（请求/响应原文） | `test_e5_deliver_accepted` + 假 app-server | `ok=True detail=session/send accepted（stateRevision=1）`；序列 resume→反向应答→send；无 `jsonrpc` | `fake-app-protocol-ok.jsonl`；`fixtures-run.log` | 01:03:21 / 01:03:22 | 544 / 2510 | `5c06f7f351db9b2fadebffab0f5aa65b` / `9540c36fb608ac74750ba97fd34039e9` |
| E6 | 降级 + 升级信号 | `test_e6_session_not_found_permanent`、`test_e6_approval_signal`、`test_e6_crash_and_eof_retryable`、`test_probe_alive_and_dead` | notfound→`retryable=False`；待批→`needs_attention: interaction/requestPermission`；崩溃/EOF→`ok=False retryable=True`；probe 真/假会话 = alive/dead | `fake-app-protocol-approval.jsonl`；`fake-app-protocol-notfound.jsonl`；`test_zcode_adapters.log` | 01:03:22 / 01:03:22 / 01:03:34 | 598 / 166 / 3053 | `6bf32cc97ecef5a01d25b97d521a030f` / `640f1ce19cf4d4dec08f927e1060ce56` / `752b2595db7bae8bfb672fcab18c551d` |
| E7 | loader 接线（真实类、binary 透传、缺 binary 降级） | `test_e7_real_class_and_binary`、`test_e7_real_config_file`、`test_e7_missing_binary_falls_to_fs_queue` + `tests.test_adapters` 41 项 | `load_chain("dev")[0].name=="zcode_app"` 非占位；真实 yaml 7 角色全实例化；缺 binary 落 fs_queue | `test_adapters.log`；`tests_pkg_discover.log` | 01:03:34 / 01:39:55 | 6918 / 165 | `c00a8d8349d9c69bc5c3fda99b3652f4` / `c13af77e04052e3f3f20b7e11682e47c` |
| E8 | 回归 + 核心零改动 + 平台名/绝对路径零命中 | `discover` 顶层 49；`unittest tests.test_adapters tests.test_zcode_adapters` 66；`git diff` 核心六文件+proto；grep | 66 OK；顶层 49 仅 1 失败 = **基线既有**（`baseline-state_map.log` 复证）；核心+proto diff 空；平台名仅 `zcode_*.py`；`/home/` 与 `DONE_` 零命中 | `tests_pkg_discover.log`；`tests_discover.log`；`baseline-state_map.log`；`git-diff.log`；`static-grep.log` | 01:39:55 / 01:38:06 / 01:38:05 / 01:40:01 / 01:03:49 | 165 / 638 / 607 / 1145 / 2696 | `c13af77e04052e3f3f20b7e11682e47c` / `7bf45534e8e25b85597794384959cca1` / `aabb102152686ec9a26fa972340645cb` / `c5e477cf08f665d221f26637100165b2` / `a3b9a4e69e4108f8627c1e3cc675befe` |

反例覆盖（R1–R5，均落 `test_zcode_adapters.log`，除非另注）：

| 条款 | 反例 | 期望行为 | 实测结果 |
|---|---|---|---|
| R1 | 假 CLI 非零退出 | `ok=False retryable=True`、不抛异常、无僵尸 | `test_e4_nonzero_retryable` OK |
| R2 | 假 app-server 启动即崩 / 半截 JSON / EOF / send 时崩 | `ok=False retryable=True`、不抛异常、子进程收尸 | `test_e6_crash_and_eof_retryable`、`test_r2_timeout_terminates_child` OK |
| R3 | 适配器写 `DONE_*` 或改卡片 | 无此代码路径；守卫拒绝留痕 | `test_e2_no_done_write_path` + `test_done_guard.log` OK；grep 零命中 |
| R4 | 假 CLI sleep 超过 timeout | 按时终止、`ok=False`、`*.tmp`/子进程无残留 | `test_r4_timeout_terminates_child` OK |
| R5 | yaml 损坏 / session 变量未注入 | 降级 fs_queue + 告警；实例化不崩 | `test_r5_broken_yaml_still_fallback`、`test_r5_session_env_missing_skips_adapter`、`test_missing_yaml`、`test_broken_yaml` OK |

## 六、覆盖了什么 / 没覆盖什么

**已覆盖**

- `zcode_cli`：argv 形态、四项指针内容、`--resume`/新开会话、sessionNotFound、缺二进制、非零退出、超时收尸、`version` 探测。
- `zcode_app`：真实协议帧（resume→反向应答→send）、受理回执、sessionNotFound、审批信号、崩溃/EOF、超时、`session/list` 探测真/假会话、子进程收尸。
- loader：真实类实例化、binary 透传、缺 binary 落 fs_queue、坏 yaml、环境变量未注入、未知类型占位、平台名与绝对路径静态检查。
- 真实平台：`zcode app-server` 协议探明（含 create/resume/send 全序列）+ 适配器 `probe` 对真实会话/真实二进制各一次。

**未覆盖（如实登记）**

1. **未向真实会话投递指针消息**：真实会话是活体 agent，投递即触发它读派单并开工，副作用不可控；因此真实侧只做只读探测。属 PASS_WITH_CAVEAT 主因（L3）。
2. **真实权限/审批反向请求未观察到**：审批分支仅由假服务按方法名 `interaction/requestPermission` 验证；真实方法名与参数结构标 **未查证·待核**（L2）。
3. 真实 CLI `--resume` 全链路（含回合执行）未跑，只验证了 `version` 探测与 argv 构造。

## 七、遗留事项与风险

- **L1 基线既有失败（非本单引入）**：顶层 `python3 -m unittest discover -s . -p "test_*.py"`（49 项）中 `test_state_map.TestSafeWriteGuard.test_authority_files_forbidden` 失败；在基线 `c0b5b8d` 干净 worktree 单跑同败（`baseline-state_map.log`），与 DS-DEV-316/320 交付件 L1 同一事项（DS-DEV-312 白名单扩展后旧断言脱节）。测试文件不在本单白名单，未修。
- **L2 审批方法名待核**：真实 `interaction/requestPermission` 类请求未在探明回合出现，适配器按关键词 + 状态集合兜底。建议后续真实触发一次审批场景补证。
- **L3 真实投递 E2E 缺证**：见 §六-1；本单结论因此为 PASS_WITH_CAVEAT，是否降档由 PM 复核裁定。
- **L4 既有套件会写真实 v1 state**：跑测试会向 `orchestrator/v1/state/violations.jsonl` 追加守卫留痕、并生成 `state/dispatch/` 夹具指针（既有 `test_done_guard` / writeback 套件行为）。本单已清理，未纳入 patch；建议后续小单做测试沙箱隔离（`safeio.V1_ROOT` 已可由测试 patch，但既有套件未统一使用）。

## 八、结论

**PASS_WITH_CAVEAT**：E1–E8 + R1–R5 离线证据全过（66 项适配器用例 OK；核心六文件 + proto 零改动；平台名/绝对路径/DONE 写路径静态零命中；真实协议探明留原文）。唯一缺证项 = 真实会话投递 E2E（L3）与真实审批请求（L2），按派单 §四 登记，不写纯 PASS。

## 九、实况 3 行

1. 六个文件、951 行新增、14 行改写，patch 在基线 `c0b5b8d` 上 `git apply --check` rc=0，已同批导出 PM 主仓（patch MD5 `49a9ea74a0721c8fa4c7d3769e62e716`）。
2. 协议是**自己抓出来的**：无 `jsonrpc`、无握手、`resume→send`、反向请求须应答（含 `nativeSearchEnhancementsEnabled` 这一坑），全部原文落 `data/dsdev318/protocol-probe.log`。
3. 唯一红灯是基线自带的 `test_state_map` 旧断言，本单没让它更坏，也没越白名单去修。

—— 开发工程师 · DS-DEV-318 · 2026-12-14
