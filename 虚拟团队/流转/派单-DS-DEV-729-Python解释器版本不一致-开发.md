```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["scripts/queue_monitor.py", "scripts/dispatch_template.md", "虚拟团队/agents/", ".workbuddy/STARTUP_INSTRUCTIONS.md"]
  parallel_ok: false
```

# 派单：DS-DEV-729 · Python 解释器版本不一致根治（venv 锁定 + 唤醒 PATH 前置）· 开发

> **单号** DS-DEV-729｜**索引** #746｜**派单回合** PM-1720（2026-12-29）
> **承接角色**：开发（用户手动接单，新会话执行）｜**优先级** P1
> **来源**：用户 2026-12-29 手动派单指示（四点内容原文见 §一）
> **基线**：`master@971ce98e`（派单时 HEAD）｜**性质**：新派单
> **并行声明**：`parallel_ok: false`。本单与 DS-DEV-728（#745）**同文件** `scripts/dispatch_template.md`，须串行：728 未结案时，本单先做 `queue_monitor.py` 与启动词部分，模板 4 处**待 728 提交后 rebase 再改**，禁同会话混补丁。

## §零 前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 无同主题在办 | `grep -n "解释器\|python3" 虚拟团队/流转/00-任务闭环索引.md` | 无「Python 版本不一致」在办单 | PM 17:10 |
| 基线 HEAD | `git log --oneline -1` | `971ce98e` | PM 17:10 |
| 解释器不一致（根因） | `.venv/bin/python -V` / `python3 -V` | venv = **3.14.10**；系统 = **3.12.3** | PM 17:08 |
| 裸 `python3` 分布 | `grep -rn "python3 " scripts/dispatch_template.md 虚拟团队/agents/*.md .workbuddy/STARTUP_INSTRUCTIONS.md` | 模板 **4 处**（44/272/273/274 行）；启动词与 7 份 agents **0 处**（缺硬约束条文，须新增） | PM 17:09 |
| 唤醒 PATH 现状 | `sed -n '150,235p' scripts/queue_monitor.py` | `_oneshot_spawn` 的 `subprocess.Popen` **未传 env**，子进程继承值班员 PATH，`.venv/bin` 未必在前 | PM 17:09 |
| 磁盘/库 | `df -BG data` | 可用 184G；本单**零写库** | PM 17:08 |

## §一 任务目标（用户四点原文，逐条落地）

1. **派单模板与启动词写死 `.venv/bin/python`，禁裸 `python3`**
   - `scripts/dispatch_template.md` 现有 4 处裸 `python3`（第 44 行 G-4 dump/verify、第 272/273/274 行 conflict_check）改为 `.venv/bin/python`；
   - 新增统一硬约束条文（建议落 §五 执行约束或 §九 依据附近）：「**一切 Python 调用必须写 `.venv/bin/python`，禁裸 `python3` / 裸 `python`**；发现裸调用即返工」。
   - `虚拟团队/agents/*.md`（7 份）与 `.workbuddy/STARTUP_INSTRUCTIONS.md`：每份加同一句硬约束（位置：角色定义「硬规矩」段或启动词「开工自检」段），保证新会话第一屏就看到。
2. **`queue_monitor` 唤醒 PATH 前置 `.venv/bin`**
   - `_oneshot_spawn()`（及 `poll_role` 走 spawn 的路径）构造 `subprocess.Popen` 时显式传 `env`：`PATH = f"{repo_root}/.venv/bin:" + os.environ.get("PATH","")`，其余变量继承；
   - 目的：被唤醒会话内裸 `python3` 也落到 3.14.10，与 `.venv/bin/python` 同解；**不改系统 `/usr/bin/python3`**。
3. **证据矩阵加解释器版本行，粗评机检非 3.14.x 打回**
   - `scripts/dispatch_template.md` §五 证据矩阵（E 表）增一行 `解释器`：填 `$(.venv/bin/python -c 'import sys;print(sys.version.split()[0])')` 与命令原文，须为 `3.14.x`；
   - 同步给粗评提供机检手段：新增/复用检查脚本，读交付件证据矩阵的 `解释器` 行，**非 `3.14.x` 一律 FAIL（打回）**；本单须给出该机检脚本与 4 组用例（3.14.10 PASS / 3.12.3 FAIL / 缺行 FAIL / 格式非法 FAIL）。
4. **禁升系统 Python**
   - 派单约束与启动词条文均写明：**不得 `apt`/`apt-get` 安装或升级 `python3.x`、不得改 `/usr/bin/python3` 软链、不得 `update-alternatives` 切默认解释器**；版本不一致只能靠 venv 锁定 + PATH 前置解决。

## §二 基线指纹（施工前逐件核对，不一致即停报 PM）

| 文件 | size | MD5 |
|---|---|---|
| `scripts/queue_monitor.py` | 56915 | `0c19978a8b68a493622931f422b9968c` |
| `scripts/dispatch_template.md` | 16059 | `477907fa754ca3a9e7e6d3f07ae0abe1` |
| `.workbuddy/STARTUP_INSTRUCTIONS.md` | 4579 | `a9e3d48236329e2ace3dfec9db505f8f` |
| `虚拟团队/agents/pm.md` | 11792 | `ca659906596f32d5e559b3942198c74d` |
| `虚拟团队/agents/developer.md` | 6361 | `621978124afa8572e170aa0eeff8ba70` |
| `虚拟团队/agents/tester.md` | 7029 | `38659cef65003750cc717c506ccfebdc` |
| `虚拟团队/agents/data-engineer.md` | 6816 | `696a00216a747cef88d0d910c268039c` |
| `虚拟团队/agents/architect.md` | 6394 | `e92faea47b79b5a2e206552a8a1d50ae` |
| `虚拟团队/agents/gatekeeper.md` | 10787 | `9a8b854ac9c70bf1ff5c4b7236aad672` |
| `虚拟团队/agents/supervisor.md` | 10254 | `f48e61facf90066a818d189a1ca417b7` |

> `agents.yaml` 当前含 727 在办改动（5948 B / `8de721af…`），本单**不改该文件**；若误改即越界。

## §三 验收门槛

### §三-A 正向门槛（C1–C5）

1. **C1 裸 `python3` 清零**：`grep -rn "python3 " scripts/dispatch_template.md 虚拟团队/agents/*.md .workbuddy/STARTUP_INSTRUCTIONS.md` 仅剩「禁裸 `python3`」这类说明性行；给出改前/改后命中数与逐行 diff。
2. **C2 PATH 前置生效（可复现）**：提供 `scripts/` 下验证脚本或 `python -c` 片段，模拟 spawn 构造的 env，断言 `PATH.split(os.pathsep)[0] == str(repo_root/'.venv'/'bin')` 且 `shutil.which('python3', path=env['PATH'])` 指向 `.venv/bin/python3`；实跑输出贴证据。
3. **C3 机检非 3.14.x 打回**：机检脚本 4 组用例全过（`3.14.10` PASS、`3.12.3` FAIL、缺 `解释器` 行 FAIL、格式非法 FAIL），给出命令 + rc + 判定行；**且 3.12.3 用例必须 rc≠0**。
4. **C4 系统 Python 未被改动**：`/usr/bin/python3 -V` 仍 `3.12.3`；`dpkg -l | grep -c python3.14` 与开工前一致；`ls -l /usr/bin/python3` 软链未变；贴改前/改后对比。
5. **C5 回归**：`queue_monitor` 既有能力不回归（超时回收 / 收件体检 / 轮询投递），跑 `python -m pytest orchestrator/v1/tests -q`（或等价），失败集须与基线逐条相同；给出失败清单对比。

### §三-B 反例门槛（不得少于 3 条）

1. **只改模板不改启动词**：仅改 `dispatch_template.md` 而 7 份 agents/启动词未加条文 → 判 FAIL（新会话第一屏仍看不到约束）。
2. **PATH 覆盖而非前置**：`os.environ["PATH"] = venv_bin` 导致 `git`/`zcode` 找不到 → 判 FAIL，须验证 `shutil.which('git', path=env['PATH'])` 仍可用。
3. **证据矩阵只写命令不写版本号**：`解释器` 行填 `python --version` 而无 `3.14.x` → 机检 FAIL。
4. **用升级系统 Python 交差**：`apt install python3.14` 或改 `/usr/bin/python3` 软链 → 直接打回（违 §一.4 红线）。

## §四 三个必答声明

1. **数据口径声明**：零写库，不碰 `data/` 任何库文件。
2. **指标来源声明**：不涉及指标计算。
3. **未成交/未执行记录声明**：不涉及回测或信号。

## §五 执行约束

- 在 PM 主仓工作区作业，先核 §二 十件指纹；不一致停报 PM。
- **禁改** `orchestrator/v1/config/agents.yaml`（727 在办）、`scripts/db_snapshot.py` / `scripts/backup_scope_check.py`（728 在办）。
- `dispatch_template.md` 与 728 同文件：728 未提交时**只改 §一.3 之外的非重叠行**（第 44/272-274 行）风险自担；建议先做 `queue_monitor.py` + 启动词，模板留最后并 rebase。
- 不自行提交业务代码；不派 QA、不判 gate、不自审。
- **禁升系统 Python**（见 §一.4）。

## §六 交付物

| 件 | 内容 |
|---|---|
| 代码 | `scripts/queue_monitor.py`（spawn env PATH 前置） |
| 模板 | `scripts/dispatch_template.md`（4 处 `.venv/bin/python` + 硬约束条文 + 证据矩阵 `解释器` 行） |
| 启动词 | 7 份 `虚拟团队/agents/*.md` + `.workbuddy/STARTUP_INSTRUCTIONS.md` 各加硬约束条文 |
| 机检脚本 | 解释器版本机检（4 组用例，非 3.14.x rc≠0） |
| 证据 | C1–C5 命令与实测输出、反例 4 条输出、`解释器` 行 `3.14.10` |
| 回执 | `DONE_DS-DEV-729.md`，front-matter `task_id: DS-DEV-729` / `role: dev` / `stage: check` |

**PM 主仓落点**：`虚拟团队/流转/`。交付件、patch、证据同批导出；未导出 = 未交付。MD5 实算。

## §七 零越权边界

- 不派 QA、不判 gate、不签放行、不执行结案评审。
- 不改 `scripts/fingerprint_check.py` / `conflict_check.py` 的判定语义。
- 不自行 `git add` / `commit` 业务代码。

## §八 后续流程

开发交付 → PM 受理 → PM 粗评（机检 `解释器` 行，非 3.14.x 打回）→ R11 独立复核（测试/质量）→ 结案评审 → PM 逐文件点名提交。

## §九 依据

- 用户 2026-12-29 手动派单指示（四点原文）
- `虚拟团队/纲领/03-开发规范.md` §六
- `虚拟团队/纲领/04-红线与约束.md` R1–R12
- `AGENTS.md` §二 硬规矩（禁 `git add .`、`data/` 不进 git）

## §十 Git 结案提交锁定

归属线：系统线（结案人=PM）。开发只交付，不自行提交；PM 按双线结案流程逐文件点名提交。

## §十一 冲突块

头部 YAML 已填：`parallel_ok: false`，与 728 同文件 `scripts/dispatch_template.md`，串行执行。

## §十二 手动派单

本单由用户手动接单（新会话执行），票 `claimant` 已登记为 `hand@pm`，自动通道不再重复认领。交付后粗评由 PM 做，R11 由测试/质量独立复核，**用户不自验收自己开的会话**。
