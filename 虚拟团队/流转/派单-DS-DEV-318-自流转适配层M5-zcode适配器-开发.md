# 派单：DS-DEV-318 · 自流转适配层 M5：zcode_cli 迁移 + zcode_app 适配器

> **单号**：DS-DEV-318
> **索引**：#646
> **台账回合**：PM-1359（派单）
> **派发角色**：PM　**承接角色**：开发
> **任务性质**：新派单（功能实现 + 迁移）　**立单时间**：2026-12-14
> **优先级**：P0
> **上游来源**：用户 2026-12-14「并行派317+318」

---

## §零 前置状态核实确认（派单前必填，不填不准派单）

- [x] 白名单检查通过：非白名单任务（`pre_dispatch_check.sh DS-DEV-318` rc=0）
- [x] 索引实行已读：#646 状态「暂缓」（PM-1350 暂缓登记；前置 DS-DEV-316 入库已完成 → 本单转正）
- [x] 台账最新回合已读：PM-1358；台账无 DS-DEV-318 执行回合
- [x] 交付件/报告 mtime 已读：本单尚无交付件
- [x] 三源一致性确认：☑ 一致（索引暂缓 / 台账仅暂缓登记 / 无交付件）
- [x] hm_map 专项核查：不涉及
- [x] 与 DS-DEV-317 文件无交集，可并行（317 动 `wakeup.py` + `orchestrator.py::cmd_board`；本单动 `adapters/zcode_*.py` + `loader.py` + `config/agents.yaml`）

> **派单人确认**：已完成上述核查，三源一致，同意派单。
> **派单人/时间**：PM · 2026-12-14 00:40

---

## §一 任务目标

把推送面剩下的两条通道落地（设计 §4.5/§4.9 M5）：

1. **`zcode_cli.py`（迁移）**：把 `orchestrator/proto/zcode_bridge.py` 的 CLI 投递逻辑迁成适配器，**必须去掉「bridge 自己写 DONE」这条路径**（设计 §4.1 不变量 3）；
2. **`zcode_app.py`（新建）**：ZCode app 会话通道，走 `zcode app-server`（ZCode Protocol，stdio JSON-RPC）向既有会话投递指针消息，`sessionNotFound` → 立即降级。

### 1.1 共同契约（DS-DEV-316 已定，必须遵守）

- 继承 `adapters/base.py::ExceptionSafeAdapter`，实现 `_deliver(role, task_id, pointer_path, stage) -> DeliveryResult` 与 `_probe(role) -> ProbeResult`；
- 投递内容**只有**：单号 + 任务单路径 + 当前阶段 + 一行指令（设计 §4.1 不变量 2）；不得注入提示词、范围、判据；
- 异常一律转 `DeliveryResult(ok=False, ...)`，不上抛（不变量 4）；
- 不得存在写 `DONE_*`、改卡片、改 hold 的代码路径（不变量 3）。

### 1.2 `zcode_cli` 规格

| 项 | 要求 |
|---|---|
| 可执行文件 | 解析顺序：`agents.yaml` 该条的 `binary` → 环境变量 `ZCODE_BIN` → `shutil.which("zcode")`；全部失败 → `ok=False, retryable=False`（永久不可用，直接降级） |
| 投递 | `<bin> --prompt <指针消息> --cwd <仓库根> [--resume <session>]`，超时取配置（缺省 300s） |
| 会话 | 由 loader 解析后的 session（yaml `${ENV}` → 运行时注册表 → 空）；空会话 → 新开会话语义（不加 `--resume`），并在 `detail` 注明 |
| sessionNotFound | stderr/stdout 命中 `proto.sessionNotFound` / `sessionNotFound` → `ok=False, retryable=False` |
| 非零退出 / 超时 | `ok=False, retryable=True`；超时必须 terminate 子进程，不得留僵尸 |
| probe | `zcode version` 或 `--version` 成功 → `alive`；二进制缺失 → `dead`；超时 → `unknown` |
| 禁止 | 不复制 proto 的 DONE 自写、usage 解析、归档逻辑；不 import proto 模块 |

### 1.3 `zcode_app` 规格

| 项 | 要求 |
|---|---|
| 传输 | 启动 `zcode app-server` 子进程，stdio 上按 ZCode Protocol 通信（实现前先探明协议：`initialize` → 会话查询/发送类请求；把请求/响应结构写进交付件 §协议探明） |
| 可执行文件 | `agents.yaml` 的 `binary` → 环境变量 `ZCODE_APP_BIN` → `shutil.which("zcode")`；缺失 → `ok=False, retryable=False` |
| 会话 | session 来自 loader 解析结果；请求里的会话标识**只允许**用该值，不得在代码里写死 |
| 投递成功 | 服务端对「发送输入到既有会话」的请求返回成功 → `ok=True`，`detail` 记请求方法名与响应码 |
| sessionNotFound | 响应错误码/文案命中 `proto.sessionNotFound` → `ok=False, retryable=False`（设计 §4.7：换下一适配器，链尽落 fs_queue） |
| 权限待批 | 响应表明 `needs_attention` / approval → `_probe` 返回 `needs_attention`（供 wakeup 升级，DS-DEV-317 消费） |
| 失败 | 启动失败 / EOF / 超时 / 协议解析失败 → `ok=False, retryable=True`；子进程必须收尸 |
| 可离线测试 | 支持用环境变量把 app-server 命令替换为假服务脚本（测试注入点），测试不得依赖真实 ZCode 进程 |

### 1.4 loader 接线

- `adapters/loader.py::_make` 中把 `zcode_cli` / `zcode_app` 从 `UnimplementedAdapter` 占位改为真实类；`_make` 本体 ≤15 行；辅助函数单独计（`_adapter_class` 为例外，不并入本体行数），其余语义（yaml 解析、env 展开、注册表优先级、非法配置告警、fallback）**一字不改**；
- `config/agents.yaml`：`zcode_app` 条目补 `binary`（写成环境变量名，如 `"${ZCODE_BIN}"`，**不得写绝对路径**）；七角色链结构保持 `zcode_app → fs_queue`；
- 既有 316 用例中若有断言「zcode_app 是未实现占位」，允许**只改该断言**（在影响面声明中单列）。

### 1.5 非目标

- 不改 `wakeup.py`（属 DS-DEV-317）、不改 cron/systemd（M6）、不删 `orchestrator/proto/`（只读样例保留）；
- 不改核心六文件、`orchestrator.py`、纲领、台账、索引、流水、策略线表；
- 不做 Orca/Trae 适配器（`orca_cli` 另立单）。

---

## §二 影响面声明（开工前写进交付件开头，05 §十.1）

| # | 文件 | 性质 | 允许改动范围 |
|---|---|---|---|
| 1 | `orchestrator/v1/adapters/zcode_cli.py` | 新增 | 全部 |
| 2 | `orchestrator/v1/adapters/zcode_app.py` | 新增 | 全部（含最小协议客户端，内部类） |
| 3 | `orchestrator/v1/adapters/loader.py` | 修改 | 仅 `_make` 本体 ≤15 行；辅助函数单独计（`_adapter_class` 为例外，不并入本体行数） |
| 4 | `orchestrator/v1/config/agents.yaml` | 修改 | `zcode_app`/`zcode_cli` 条目补 `binary`（env 名），链结构不变 |
| 5 | `orchestrator/v1/tests/test_zcode_adapters.py` | 新增 | 单测 + 假 CLI / 假 app-server 夹具 |
| 6 | `orchestrator/v1/tests/test_adapters.py` | 修改（可选） | 仅「zcode_app 为未实现占位」断言改为真实类型断言 |

**禁止触碰**：`adapters/{base,fs_queue,null}.py`、`wakeup.py`、`orchestrator.py`、`v1bridge.py`、`state_map.py`、`three_read.py`、`sign_gate.py`、`heartbeat.py`、`safeio.py`、`orchestrator/proto/`、`虚拟团队/纲领/`、台账、真实索引/流水、策略线表。

---

## §三 验收门槛

### §三-A 正向门槛（必填）

| # | 验收项 | 判据（须给命令 + 输出） |
|---|---|---|
| E1 | `zcode_cli` 投递成功 | 假 CLI 脚本（记录 argv 到文件）→ `ok=True, channel="zcode_cli"`；argv 含单号、任务单路径、阶段；**不含**判据/提示词正文 |
| E2 | `zcode_cli` 不代写 DONE | 跑完后 `sessions/*/DONE_*` 零新增；`grep -n "DONE_" zcode_cli.py` 零命中写入路径；`test_done_guard` 复跑通过 |
| E3 | `zcode_cli` sessionNotFound 降级 | 假 CLI 输出 `proto.sessionNotFound` → `ok=False, retryable=False`；链上下一适配器被调用 |
| E4 | `zcode_cli` 永久不可用 | 二进制不存在 / 非零退出 / 超时三种 → 分别断言 `retryable` 语义正确、无僵尸进程、无异常上抛 |
| E5 | `zcode_app` 协议投递成功 | 假 app-server（stdlib 脚本，按探明协议应答）→ `ok=True`；交付件附「请求/响应序列」原文 |
| E6 | `zcode_app` 降级与升级信号 | 假服务返回 sessionNotFound → `retryable=False`；返回待批 → `probe().status=="needs_attention"`；崩溃/EOF → `ok=False, retryable=True` |
| E7 | loader 接线 | `load_chain("dev")` 实例化出真实 `zcode_app`（不再是 `unimplemented:*`）；yaml 缺 `binary` → 落 `fs_queue`；非法配置仍告警 |
| E8 | 回归 | DS-DEV-316 的 41 项 adapters 用例 + 显式套件全绿；核心六文件 + `proto/` `git diff` 为空；`orchestrator.py` 零改动；平台专名仅允许出现在 `adapters/zcode_*.py`，且**绝对路径 grep 零命中** |

### §三-B 反例门槛（必填，≥3 条）

| # | 反例输入（怎么造） | 期望行为 |
|---|---|---|
| R1 | 假 CLI 非零退出 | `ok=False, retryable=True`；不抛异常；不留僵尸 |
| R2 | 假 app-server 启动即崩 / 半截 JSON / EOF | `ok=False, retryable=True`；不抛异常；子进程收尸 |
| R3 | 适配器尝试写 `DONE_*` 或改卡片（代码审查 + 测试断言） | 无此代码路径；`safeio` 守卫拒绝留痕 |
| R4 | 超时（假 CLI sleep 超过 timeout） | 按时终止、`ok=False`、`*.tmp`/子进程无残留 |
| R5 | `agents.yaml` 损坏 / session 变量未注入 | 加载器降级 `fs_queue` + 告警；适配器实例化不崩 |

**判定**：E1–E8 + R1–R5 全过才算交付；真实平台 E2E 若环境不可用，可在交付件标 `PASS_WITH_CAVEAT` 并附离线证据（须 PM 复核后决定是否降档）。

---

## §四 结论分档

- **PASS**：E1–E8 + R1–R5 全过，附真实命令与输出（含假夹具的请求/响应原文）；
- **PASS_WITH_CAVEAT**：功能全过但真实平台 E2E 未取证（须逐条登记，不得写纯 PASS）；
- **FAIL**：任一门槛未过。

---

## §五 执行约束

1. **独立 worktree**：基线 `HEAD = c0b5b8d`；交付 patch 仅含本单改动。
2. **平台差异只许在 `adapters/zcode_*.py` 与 `config/agents.yaml`**：代码内不出现平台专名以外的耦合，不出现绝对路径，密钥只允许环境变量名。
3. **协议探明必须留证**：`zcode_app` 使用的请求/响应结构，交付件 §协议探明 里给出实际抓到的样例（可脱敏），不得凭记忆写协议。
4. **子进程管理**：所有 `subprocess` 必须 `timeout` + `terminate/kill` + `wait`，测试断言无残留进程。
5. **不采信自述**：交付件须附真实命令与输出，并写清「覆盖了什么、没覆盖什么」。

---

## §六 交付物与取证

1. `虚拟团队/流转/交付-DS-DEV-318-自流转适配层M5-zcode适配器-开发.md`（首行 `# 交付：DS-DEV-318`，含影响面回执 + 三必答 + `## Evidence Matrix` 七列表头 + 协议探明节）；
2. `虚拟团队/流转/DS-DEV-318.patch`（写明基线 commit / branch / worktree）；
3. 取证件目录 `data/dsdev318/`（假 CLI / 假 app-server 脚本、argv 与请求响应原文、测试输出、MD5；`data/` 不进 git）；
4. 交付前逐文件 `wc -c data/dsdev318/*` 自检，0 字节 = 未取证。

---

## §七 零越权边界

- 不碰 `虚拟团队/纲领/`、台账、真实索引/流水、策略线表、`orchestrator/proto/`；
- 不改核心六文件、`orchestrator.py`、`wakeup.py`；
- 不 commit / 不 push / 不 `git add .` / 不 `git add -A`；
- 不写 `复核报告-*`；不修改本派单文件。

---

## §八 后续流程

`交付 → 受理检查 → 粗评（PM 亲跑）→ R11 独立复核（预取 DS-QA-297）→ 结案评审（预取 PM-1361）→ 入库`。

---

## §九 依据

1. `虚拟团队/任务全自动流转闭环的设计方案.md` v1.1 §4.5（能力矩阵）、§4.7（降级语义）、§4.8（文件映射：proto → zcode_cli，删代写 DONE）、§4.9 M5；
2. `纲领/03-开发规范.md` §八 约束 1（平台无关）、`纲领/04-红线与约束.md` R11；
3. 代码事实：`orchestrator/proto/zcode_bridge.py`（233 行，含 `call_zcode` / `collect_done` / **bridge 自写 DONE** 两处，L157–171）；`adapters/loader.py::_make`（当前对 `zcode_*` 返回 `UnimplementedAdapter`）；`config/agents.yaml` 七角色链；
4. 平台事实（2026-12-14 实测）：`zcode --help` 提供 `app-server`（ZCode Protocol stdio）与 `-p/--prompt` 单轮模式；二进制位于平台安装目录，**不得写进代码**。

---

## §十 Git 结案提交锁定（派单时预填，结案人不再改）

### ① 归属线
| 项 | 内容 |
|---|---|
| 线别 | ☑ 协调线（结案人 = PM） |
| 判定依据 | `DS-DEV-*` 系统线代码单 |

### ② 预取编号
| 项 | 内容 |
|---|---|
| 本线当前最大号 | PM-1359（本单派单回合） |
| 预取结案编号 | **PM-1361**（原预取 PM-1353 已过期，按只增不复用重算） |
| 锁定时点 | 2026-12-14 |

### ③ 结案判据
- [ ] E1–E8 全过（含请求/响应原文与降级证据）
- [ ] R1–R5 全过
- [ ] R11 DS-QA-297 独立复核 PASS
- [ ] 核心六文件 + `proto/` + `orchestrator.py` 零改动；`loader.py` 仅 `_make` 本体 ≤15 行；辅助函数单独计（`_adapter_class` 为例外，不并入本体行数）
- [ ] 交付件 + patch + 取证件同批导出 `虚拟团队/流转/`

### ④ 交付物文件边界（结案 commit 只 add 下列文件，禁 `add .` / `add -A`）
| # | 文件/路径 | 性质 |
|---|---|---|
| 1 | `orchestrator/v1/adapters/zcode_cli.py` | 新增 |
| 2 | `orchestrator/v1/adapters/zcode_app.py` | 新增 |
| 3 | `orchestrator/v1/adapters/loader.py` | 修改 |
| 4 | `orchestrator/v1/config/agents.yaml` | 修改 |
| 5 | `orchestrator/v1/tests/test_zcode_adapters.py` | 新增 |
| 6 | `orchestrator/v1/tests/test_adapters.py` | 修改（仅占位断言） |
| 7 | `虚拟团队/流转/派单-DS-DEV-318-自流转适配层M5-zcode适配器-开发.md` | 新增 |
| 8 | `虚拟团队/流转/交付-DS-DEV-318-自流转适配层M5-zcode适配器-开发.md` | 新增 |
| 9 | `虚拟团队/流转/DS-DEV-318.patch` | 新增 |
| 10 | `虚拟团队/流转/复核报告-DS-QA-297-独立复核-DS-DEV-318-测试质量.md` | 新增 |
| 11 | `虚拟团队/05-台账.md` / `流转/00-任务闭环索引.md` / `流转/01-任务变更流水.md` | 修改（PM 回合） |
| 12 | 骨架状态文件（`tasks/*DS-DEV-318*`、`sessions/*/PENDING_DS-DEV-318.md` 等） | 新增/移动 |

---

> **提示词见会话正文**（按 `纲领/05` §一，任务单文件不重复提示词正文）。
