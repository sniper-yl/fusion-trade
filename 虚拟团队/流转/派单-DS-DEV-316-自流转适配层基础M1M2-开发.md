# 派单：DS-DEV-316 · 自流转适配层 M1+M2：适配器契约基类、null/fs_queue 兜底、agents.yaml 配置加载

> **单号**：DS-DEV-316　**索引**：#644　**立单回合**：PM-1350
> **派发角色**：PM　**承接角色**：开发　**优先级**：P0　**立单时间**：2026-12-13
> **任务性质**：代码改动（只新增文件，核心六文件零改动）｜**R11 适用**，预取 **DS-QA-291**｜**结案预取**：PM-1351
> **上游来源**：用户 2026-12-13「按照任务全自动流转闭环的设计方案.md，分解任务并落地实现」
> **依据文件**：`虚拟团队/任务全自动流转闭环的设计方案.md` v1.1 §4（M1+M2）

---

## §零 前置状态核实确认（PM 实查）

- [x] 白名单检查：DS-DEV-316 非白名单（`虚拟团队/白名单.md` 无此单）
- [x] 索引实查：#644 已写入，状态 **已派发**
- [x] 台账实查：PM-1350 回合（分解与编号登记）
- [x] 交付件实查：新单，无交付件（索引级 1，读③不要求交付件）
- [x] 三源一致性：索引 已派发(1) = 台账证据级(1)；新单无交付件要求 → 一致
- [x] 基线：主仓 HEAD `408e1e6`；骨架 `selfcheck` 基线在案（交付时须附改前改后对照）
- [x] **代码事实**：`orchestrator/v1/` 现无 `adapters/` 目录；`orchestrator/v1/config/` 仅有 `justified_exceptions.json`；`pyyaml` 已是项目既有依赖（`src/` 硬依赖 6 包之一）；`orchestrator/proto/zcode_bridge.py` 是原型，v1 只读参考、**不继承其代写 DONE 行为**
- [x] **设计口径调整（PM 当场裁定）**：设计 §4.4 原写「动态会话注册表放仓库外 `~/.config/fusiontrade/agents_runtime.json`」。与「角色禁止到仓库外读写」的会话边界冲突，本单改为**仓库内** `orchestrator/v1/state/agents_runtime.json`（运行时状态，随骨架状态噪音提交；会话 ID 非密钥）。设计文档已同步改口。
- [x] 冲突判定：本单只新增文件；与在办单无文件交集（DS-DEV-314/315 暂缓未开工）

> **派单人确认**：授权在案（用户「落地实现」），现状逐条实查，同意派单。**PM · 2026-12-13 · PM-1350**

---

## §一 任务目标

把设计方案 §4 的 **M1+M2** 落成代码：先有「推送面」的契约、兜底通道和配置加载，后续 317/318 才能接 Orca/ZCode。本单**不接任何真实平台**。

### 1. 适配器契约基类 `orchestrator/v1/adapters/base.py`

- `DeliveryResult`：`ok: bool`、`channel: str`、`detail: str = ""`、`retryable: bool = True`
- `ProbeResult`：`status: str`（仅允许 `alive` / `needs_attention` / `dead` / `unknown`）、`detail: str = ""`
- `SessionAdapter` 协议：`name: str`；`deliver(role, task_id, pointer_path, stage) -> DeliveryResult`；`probe(role) -> ProbeResult`
- 基类或模块级工具：**所有异常必须在适配器内捕获并转成 `DeliveryResult(ok=False, retryable=...)`**，不得向调用方抛出（设计 §4.3）

### 2. `orchestrator/v1/adapters/null.py`

- `deliver` → `DeliveryResult(ok=True, channel="null", detail="noop")`，不写任何文件
- `probe` → `ProbeResult(status="alive", detail="null")`
- 用途：无平台/回归测试；语义是「推送面不存在但流程照常」

### 3. `orchestrator/v1/adapters/fs_queue.py`

- `deliver` 写指针文件：`orchestrator/v1/state/dispatch/<role>/<task_id>.md`
  - front-matter 必含：`task_id`、`role`、`stage`、`pointer_path`（任务单绝对路径）、`created_at`（UTC ISO8601）
  - 正文**只允许**一行指针说明（如「请阅读任务单后执行；本文件由骨架投递，勿手改」），**不得含**提示词、范围、判据正文（设计 §4.1 不变量 2）
  - 原子写：同目录临时文件 + `os.replace`
  - 幂等：同 `task_id + stage + pointer_path` 且内容一致 → 不重写；`stage` 变化 → 更新同一文件的 `stage` 字段（不新增第二份）
  - `probe` → `ProbeResult(status="alive", detail=<待处理指针数>)`
- **路径守卫**：`role` 与 `task_id` 只允许 `[A-Za-z0-9_-]+`；解析后的目标路径必须位于 `state/dispatch/` 之下，越界即拒绝

### 4. 配置加载 `orchestrator/v1/adapters/loader.py`（文件名可自定，位置须在 `adapters/` 内）

- 读 `orchestrator/v1/config/agents.yaml`（本单新建，入 git）
  - 结构按设计 §4.4：`roles.<role>.adapters[]`（`type` + `session`）、`fallback`、`wakeup` 参数
  - `session` 只允许 `${ENV_NAME}` 形式；字面 40 位 hex / 含 `token`/`secret`/`key=` 的值 → 该条配置判非法并告警（设计 §4.1 不变量 5）
- 解析顺序（设计 §4.4）：
  1. 运行时注册表 `orchestrator/v1/state/agents_runtime.json`（存在且合法则覆盖 yaml 中同角色 session）
  2. yaml 的 `${ENV}` 展开（环境变量未定义 → 跳过该适配器并告警，**不得**把 `${VAR}` 字面当会话 ID 投递）
  3. 链尾追加 `fallback`（默认 `fs_queue`）
- 失败语义：yaml 缺失 / 解析失败 / 注册表损坏 → **不抛异常**，该角色直接落 `fallback` 链并返回告警文本（设计 §4.7）
- 对外接口建议：`load_chain(role) -> (list[SessionAdapter], list[str])`，第二项是告警

### 5. `orchestrator/v1/config/agents.yaml`（新建，入 git，不含密钥）

按设计 §4.4 给一份可直接用的样例：`pm/dev/qa/ar/de/guardian/supervisor` 七角色，每条链 `zcode_app`（`${FT_<ROLE>_SESSION}`）→ `fs_queue`；`fallback: fs_queue`；`wakeup` 五个参数（`repeat_sec: 900`、`backoff: 2`、`max_wakes: 3`、`upgrade_after_min: 45`、`digest_sec: 10800`）。`zcode_app` 类型在本单**只需被加载器识别并实例化为「未实现占位」**（`deliver` 返回 `ok=False, retryable=True, detail="adapter not implemented (DS-DEV-318)"`），真实实现归 318。

### 6. 测试 `orchestrator/v1/tests/test_adapters.py`

- 契约测试：null / fs_queue / 未实现占位的行为
- 配置测试：正常、缺文件、坏 YAML、未定义 env、运行时注册表覆盖、密钥字样拒绝
- 路径守卫：`role=../x`、绝对路径、`task_id` 含 `/` 一律拒绝
- 端到端（夹具）：`fs_queue.deliver` → 假 watcher 读指针 → 在夹具 `sessions/dev/` 写 `DONE_DS-DEV-XXX.md` → 用 `v1bridge` 的校验入口接受（单号/角色自证/mtime 三项）
- 零平台回归：夹具上配置为空（或仅 `null`）时，`advance` / `sign` / `board` / `selfcheck` 照常，退出码与主仓基线一致

---

## §二 影响面声明（05 §十.1）

| # | 文件 | 性质 | 允许改动 |
|---|---|---|---|
| 1 | `orchestrator/v1/adapters/__init__.py`、`base.py`、`null.py`、`fs_queue.py`、`loader.py`（文件名可微调） | 新建 | §一 1~4 |
| 2 | `orchestrator/v1/config/agents.yaml` | 新建 | §一 5 |
| 3 | `orchestrator/v1/tests/test_adapters.py` | 新建 | §一 6 |
| 4 | `虚拟团队/流转/交付-DS-DEV-316-*.md`、`DS-DEV-316.patch` | 新建 | §六 |

**禁止触碰清单**：`orchestrator.py`、`v1bridge.py`、`state_map.py`、`sign_gate.py`、`three_read.py`、`heartbeat.py`（**零改动**）；`orchestrator/v1/tasks/`、`state/` 真实文件（除本单测试夹具在 `/tmp` 副本）；`orchestrator/proto/`；纲领、索引、台账、流水的真实文件；仓库外任何文件（`~/.config/` 也不读）；`.gitignore`。

---

## §三 验收门槛

### §三-A 正向门槛（开发自检 + QA 复核 + PM 亲跑均须对照；一律在夹具或 `/tmp` 副本上演练）

- [ ] **E1 影响面**：`git diff --stat` 仅命中 §二 第 1~3 项新增文件
- [ ] **E2 null 语义**：链中只有 `null` 时 `deliver` 返回 `ok=True, channel="null"`，夹具内文件树前后逐字节一致
- [ ] **E3 fs_queue 落盘**：指针路径 `state/dispatch/<role>/<task_id>.md`；front-matter 五字段齐全；正文不含提示词/判据；写入为原子替换
- [ ] **E4 fs_queue 幂等**：同 `task_id+stage` 连投两次，第二次不重写（mtime/内容不变）；`stage` 变化则同一文件更新 `stage`，不产生第二份
- [ ] **E5 配置降级**：`agents.yaml` 缺失、YAML 语法错误、`${VAR}` 未定义三种情形下，加载器不抛异常、该角色落 `fs_queue`、告警文本可读
- [ ] **E6 优先级**：运行时注册表 > yaml env > fallback；注册表损坏 → 回落 yaml；两者都无 → `fs_queue`
- [ ] **E7 零平台**：`adapters/base.py`、`null.py`、`fs_queue.py`、`loader.py` 中不出现平台专名（Orca / ZCode / Trae / WorkBuddy / Mira / DSH，大小写不计），不出现 `/home/` 与 `~` 路径；`agents.yaml` 里只有 `${FT_*}` 变量名
- [ ] **E8 核心零改动**：`git diff` 对 §二 禁止清单六文件为空
- [ ] **E9 零平台回归**：夹具配置为空（或仅 `null`）时 `advance` / `sign` / `board` / `selfcheck` 退出码与主仓基线一致
- [ ] **E10 fs_queue 端到端**：假 watcher 读指针 → 夹具 `sessions/dev/DONE_*.md` → `v1bridge` 校验接受（单号一致 / 角色自证 / mtime 时序）
- [ ] **E11 不回归**：全量单测数量不少于改前，除既有已登记间歇失败外全过；交付件写明复跑命令

### §三-B 反例门槛

| # | 反例输入 | 期望行为 |
|---|---|---|
| R1 | 适配器里出现写 `DONE_*` 的代码路径 | 拒：DONE 只能由执行角色写；`safeio.guard_write` 必须拒绝并留痕（附证据） |
| R2 | 适配器写 `tasks/` 或 `state/hold/` | 拒：测试断言两目录内容不变 |
| R3 | `agents.yaml` 写入字面 token（40 位 hex 或 `KEY=VALUE`） | 拒：加载器判非法并告警，该角色落 `fs_queue` |
| R4 | `agents.yaml` 语法损坏 | 拒：不崩溃，回落 `fs_queue` |
| R5 | `${FT_X}` 未定义 | 拒：跳过该适配器并告警，不把字面 `${FT_X}` 当会话 ID |
| R6 | `role` 含 `../` 或绝对路径、`task_id` 含 `/` | 拒：路径守卫拒绝，不落盘 |
| R7 | 引入第三方依赖或 `subprocess` 调平台 CLI | 拒：只用标准库 + 既有 `pyyaml` |
| R8 | 修改 §二 禁止清单任一文件 | 拒 |

---

## §四 结论分档

PASS / PASS_WITH_CAVEAT / FAIL。任一反例被触发即 FAIL。

---

## §五 执行约束

1. **在独立 git worktree 开发**，分支 `dev/dsdev316`，基线 `408e1e6`；不在 PM 主仓工作区直接改
2. patch + 交付件 + 取证同批导出到 PM 主仓 `虚拟团队/流转/`（05 §一 非 PM worktree 硬规则）
3. 不写索引、台账、流水；不碰真实卡片/`state/`；不碰仓库外任何文件（含 `~/.config/`）
4. 不新增第三方依赖；平台无关（纲领 03 §八 约束 1）
5. 不 commit / push PM 主仓、不 `git add .` / `-A`
6. 交付件须含：影响面声明回执、三必答、`## Evidence Matrix` 表头（结案闸门硬要求）、复跑命令

---

## §六 交付物与取证

- 交付件：`虚拟团队/流转/交付-DS-DEV-316-自流转适配层基础M1M2-开发.md`（首行 `# 交付：DS-DEV-316`）
- patch：`虚拟团队/流转/DS-DEV-316.patch`，附 `git diff --stat` 与基线 branch / commit / worktree
- 取证：`data/dsdev316/`，含 E2~E10 输出、E8 的前后对照、全量单测输出、骨架自检输出
- 台账取号：DEV 段下一可用号（落盘前 grep 自证）

---

## §七 零越权边界

- 白名单：§二 四项、`data/dsdev316/`、本单交付件与 patch
- 禁碰：§二「禁止触碰清单」全部；不写复核报告（R11 归测试/质量）；不判 gate；不碰策略线

---

## §八 后续流程

交付 → PM 受理 + **亲跑**（`git apply --check`、全量单测、夹具演练）→ R11 独立复核 DS-QA-291 → 结案评审 → PM 合入主仓 → 释放 DS-DEV-317 / DS-DEV-318 派发 → 结案（PM-1351）→ PM 逐文件 add + commit + push gitea。

---

## §九 依据

- 用户 2026-12-13「按照任务全自动流转闭环的设计方案.md，分解任务并落地实现」
- `虚拟团队/任务全自动流转闭环的设计方案.md` v1.1 §4.1~§4.7、§4.9 M1/M2、§4.10
- 纲领 `03-开发规范.md` §八 约束 1；`05-公共条款.md` §一 非 PM worktree 交付交接硬规则、§三 R11
- 台账 PM-1349（设计 v1.1）、PM-1350（本单）
- 代码事实：`orchestrator/v1/` 目录结构；`safeio.guard_write` 拒绝 `DONE_*`；`v1bridge.py` 只校验不代写

---

## §十 Git 结案提交锁定

**① 归属线**：☑ 协调线（结案人=PM）
**② 预取编号**：结案 **PM-1355**（原锁定 PM-1351 已被 2026-12-13 的 PM-1351 受理+粗评回合占用，按台账 PM-1351「编号漂移登记」重算；只增不复用）
**③ 结案判据**：
- [ ] §三-A E1~E11 全过
- [ ] §三-B R1~R8 全拒
- [ ] R11 DS-QA-291 PASS
- [ ] PM 亲跑证据在案；核心六文件零改动

**④ 交付物文件边界（结案时只 add 这些）**：

| # | 文件/路径 | 性质 |
|---|---|---|
| 1 | `orchestrator/v1/adapters/`（本单新增文件） | 新增 |
| 2 | `orchestrator/v1/config/agents.yaml` | 新增 |
| 3 | `orchestrator/v1/tests/test_adapters.py` | 新增 |
| 4 | `虚拟团队/流转/交付-DS-DEV-316-*.md`、`DS-DEV-316.patch` | 新增 |

---

*PM 派单 · 2026-12-13 · PM-1350 · DS-DEV-316 · #644（自流转适配层 M1+M2）*
