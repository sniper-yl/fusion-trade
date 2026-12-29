# 交付：DS-DEV-729 · Python 解释器版本不一致根治（venv 锁定 + 唤醒 PATH 前置）· 开发

> **单号** DS-DEV-729（#746，系统线）｜**承接角色**：开发｜**attempt**：1｜**票**：`_queue/outbox/DS-DEV-729.1/`
> **派单**：`虚拟团队/流转/派单-DS-DEV-729-Python解释器版本不一致-开发.md`
> **基线**：派单时 `master@971ce98e`；施工时 HEAD `aacd4c74`（较基线多 3 个 SL 提交，均不涉及本单 11 件文件）；派单 §二 10 件基线指纹开工前逐件匹配
> **patch**：`patch-DS-DEV-729-interpreter-venv-lock-path.patch`（38,488 B / `7b61156c0c3dbfb175b694763ff0938d`）
> **性质**：工具/模板/启动词改造单，零写库、不改 `data/`、不改系统 Python；**R11 适用**，待 PM 受理后派独立复核

## 三必答声明

- **数据口径声明**：零写库，未碰 `data/` 任何库文件或目录；未改动 `adj_factor` / `level_tag` 等任何复权口径。
- **指标来源声明**：不涉及指标计算，未改动任何指标/因子代码。
- **未成交·未执行记录声明**：不涉及回测、信号、下单或实盘动作。

## 一、交付物清单

| # | 交付物（相对仓库根） | 性质 | size(B) | MD5 |
|---|---|---|---|---|
| 1 | `scripts/queue_monitor.py` | 修改（`_spawn_env` + `_oneshot_spawn` 传 env） | 57459 | `27014482726f0f2e84017e1599563994` |
| 2 | `scripts/dispatch_template.md` | 修改（裸调用改 `.venv/bin/python` + §五硬约束 + 证据矩阵 `解释器` 行规范） | 17149 | `ca6e77b00bac08534189a4880a04ac9c` |
| 3 | `.workbuddy/STARTUP_INSTRUCTIONS.md` | 修改（新增 §9 Python 解释器硬约束 + 违规自查项） | 5212 | `c0d1ce627d02cd6754477750cdd87cd6` |
| 4 | `scripts/interpreter_version_check.py` | 新增（证据矩阵 `解释器` 行机检 + PATH 前置验证 + 硬约束审计） | 15517 | `a3e63a30eeccee40b9f0a1b45bee9d70` |
| 5 | `虚拟团队/agents/pm.md` | 修改（新增 `## 硬规矩` 硬约束条文 + 2 处裸 `python` 命令改 venv） | 12218 | `0f4c60100a5471624713e9c959707ffd` |
| 6 | `虚拟团队/agents/developer.md` | 修改（硬规矩段加硬约束条文） | 6753 | `19982e59b5b9ec020674e174eec42b63` |
| 7 | `虚拟团队/agents/tester.md` | 修改（硬规矩段加硬约束条文） | 7421 | `1a88110b0a4d1bb07fed0691b502eacd` |
| 8 | `虚拟团队/agents/data-engineer.md` | 修改（硬规矩段加硬约束条文） | 7208 | `61d54e0358687ca57f3a963b9726dc01` |
| 9 | `虚拟团队/agents/architect.md` | 修改（硬规矩段加硬约束条文） | 6786 | `748f1338db634460eedc5b680a9df361` |
| 10 | `虚拟团队/agents/gatekeeper.md` | 修改（硬规矩段加硬约束条文 + 2 处裸 `python` 命令改 venv） | 11199 | `c28eccd6b7be6b9b99e1f7b005a93ad1` |
| 11 | `虚拟团队/agents/supervisor.md` | 修改（硬规矩段加硬约束条文） | 10646 | `2bb485d4984dc39de4ff577f3b398e3d` |
| — | `patch-DS-DEV-729-interpreter-venv-lock-path.patch` | 新增（11 件 unified diff，含新文件） | 38488 | `7b61156c0c3dbfb175b694763ff0938d` |
| — | `evidence/` 7 份（C1–C5 + counterexamples + sync_agents） | 新增 | 见证据矩阵 | 见证据矩阵 |

## 二、实现说明

### 2.1 `scripts/queue_monitor.py`（唤醒 PATH 前置）

- 新增 `_spawn_env(repo_root)`：复制 `os.environ` 全部变量，仅改写 `PATH = f"{repo_root}/.venv/bin{os.pathsep}{原 PATH}"`（**前置、不覆盖**，`git`/`zcode` 等仍走原 PATH）。
- `_oneshot_spawn()` 的 `subprocess.Popen(..., env=_spawn_env(repo_root), close_fds=True)`；`poll_role()` 主通道 `zcode_oneshot` 经 `_oneshot_spawn` 生效，兜底 `zcode_app` 适配器不在本单改动范围（`workspace_paths` 仅 `scripts/queue_monitor.py`）。文件内仅此 1 处 `Popen`。
- 目的：被唤醒会话内裸 `python3` 也落到 `.venv/bin/python3`（3.14.10），与 `.venv/bin/python` 同解；**未改系统 `/usr/bin/python3`**。

### 2.2 `scripts/dispatch_template.md`

- 派单 §一.1 指出的 4 处裸 `python3 ` 全部改 `.venv/bin/python`：第 44 行 G-4 dump/verify（2 个）、第 272/273/274 行 `conflict_check.py` 三命令。
- 另把模板中 2 处裸 `python ` 命令一并锁到 `.venv/bin/python`：第 70 行 `backup_scope_check.py`（DS-DEV-728 新增行）、第 225 行 `queue_ticket.py issue`；改后本文件裸 `python3 `/`python ` 调用行 0。
- §五 执行约束新增两条硬条文：
  1. **Python 解释器硬约束**：一切 Python 调用必须写 `.venv/bin/python`，禁裸 `python3` / 裸 `python`（发现即返工）；禁升系统 Python（不得 `apt`/`apt-get` 装/升 `python3.x`、不得改 `/usr/bin/python3` 软链、不得 `update-alternatives` 切默认解释器）。
  2. **证据矩阵 `解释器` 行**：交付件 `## Evidence Matrix`（E 表）须含七列一行 `解释器`，命令填 `.venv/bin/python -c 'import sys;print(sys.version.split()[0])'` 原文，输出摘要须写 `3.14.x` 实值；粗评机检命令 `.venv/bin/python scripts/interpreter_version_check.py <交付件路径>`，非 `3.14.x` / 缺行 / 格式非法一律 FAIL（打回）。
- 说明：模板原文只有 §五 执行约束、无独立 E 表骨架，故 `解释器` 行规范以条文 + 七列行示例落在 §五（对应派单 §一.3）。

### 2.3 7 份 `虚拟团队/agents/*.md` + `.workbuddy/STARTUP_INSTRUCTIONS.md`

- 7 份角色定义均加入同一句硬约束（含禁升系统 Python 四禁）；`pm.md` 原无 `## 硬规矩` 段，新增该段置于 `## 派单规则` 前；其余 6 份置于 `## 硬规矩` 段首。`pm.md`/`gatekeeper.md` 中 4 处 `python scripts/...` 命令同步改 `.venv/bin/python`。
- `.workbuddy/STARTUP_INSTRUCTIONS.md` 新增「### 9. Python 解释器硬约束（DS-DEV-729 起）」并在违规自查增一条勾选项。

### 2.4 `scripts/interpreter_version_check.py`（新增机检）

- 默认：`.venv/bin/python scripts/interpreter_version_check.py <交付件.md>` 读 `## Evidence Matrix` 表，取首列 `解释器` 的行，校验七列格式、命令锁定 `.venv/bin/python`、输出摘要含完整版本号且为 `3.14.x`；PASS rc=0，FAIL rc=2。
- `--selftest`：以真实子进程跑 4 组必测（3.14.10 PASS / 3.12.3 FAIL / 缺行 FAIL / 格式非法 FAIL）+ 反例 3（无版本号 FAIL）。
- `--verify-spawn-env`：导入 `queue_monitor._spawn_env` 验证 PATH 首段/继承/`which python3` → `.venv/bin/python3`/`which git` 仍可用，并验证覆写 PATH 反例会丢 `git`。
- `--audit-constraints`：审计 9 份文件硬约束与禁升系统 Python 条文在位、裸调用行 0；`--selftest-constraints`：反例 1 夹具（只改模板不改启动词/agents）判 FAIL。

### 2.5 角色定义同步（AGENTS.md §二.8）

- 已跑 `./scripts/sync_agents.sh`：本机无 `~/.zcode/agents` 目录（当前平台无该副本目录），返回 rc=1；已用 `ZCODE_AGENTS_DIR=/tmp/opencode/zcode_agents_test` 验证脚本同步 + `--check` 7 份完全一致 rc=0（证据 `evidence/sync_agents.txt`）。未在仓库外创建平台目录。

## 三、验收门槛实测（C1–C5）

### C1 裸 `python3` 清零 — 通过

- 改前 `grep -rn "python3 " scripts/dispatch_template.md 虚拟团队/agents/*.md .workbuddy/STARTUP_INSTRUCTIONS.md` 命中 **4**（模板 44/272/273/274）；改后命中 **0**（rc=1）。
- 裸 `python ` 调用改前模板 2 处 + agents 4 处，改后命中 **0**。
- `--audit-constraints` 9 份逐件 PASS（硬约束/禁升系统 Python 条文在位、裸调用行 0）。
- 命令与逐行 diff 见 `evidence/C1_bare_python3_zero.txt`。

### C2 PATH 前置生效（可复现）— 通过

- `.venv/bin/python scripts/interpreter_version_check.py --verify-spawn-env` rc=0：
  - `PATH[0] = /home/super/workbuddy/fusion-trade/.venv/bin`（与 `repo_root/.venv/bin` 一致）；
  - `PATH suffix match = True`（其余变量继承）；
  - `shutil.which('python3', path=env['PATH']) = /home/super/workbuddy/fusion-trade/.venv/bin/python3`，`python3 -V = Python 3.14.10`；
  - `shutil.which('git', path=env['PATH']) = /usr/bin/git`（未因前置丢失）；
  - 反例：覆写 `PATH=venv_bin` 时 `shutil.which('git') = None`，可检出。
- 输出见 `evidence/C2_spawn_env_path.txt`。

### C3 机检非 3.14.x 打回（4 组用例）— 通过

- `.venv/bin/python scripts/interpreter_version_check.py --selftest` rc=0（4 组必测 + 反例 3 共 5 例全符合预期）：
  - `3.14.10_PASS` rc=0 → `VERDICT: PASS - 解释器行版本 3.14.10（3.14.x）`
  - `3.12.3_FAIL` rc=2 → `VERDICT: FAIL - 解释器版本非 3.14.x：3.12.3（实值须为 3.14.x）`
  - `missing_row_FAIL` rc=2 → `VERDICT: FAIL - 缺 解释器 行（证据矩阵须含一行首列 解释器）`
  - `malformed_FAIL` rc=2 → `VERDICT: FAIL - 解释器 行格式非法：列数 3 ≠ 7（须七列 E 表格式）`
- 逐例 rc 与判定行见 `evidence/C3_interpreter_check_4cases.txt`；`3.12.3` 用例 rc=2 ≠ 0。

### C4 系统 Python 未被改动 — 通过

- 改前/改后一致：`/usr/bin/python3 -V` = `Python 3.12.3`；`readlink -f /usr/bin/python3` = `/usr/bin/python3.12`；`ls -l /usr/bin/python3 -> python3.12`（2025-11-12 原样）；`dpkg -l | grep -c python3.14` = `0`；`/etc/alternatives/python3` 不存在；`dpkg -l | grep -c python3` = `101` 前后一致。
- 本会话未执行 `apt` / `apt-get` / `update-alternatives`，未改 `/usr/bin/python3` 软链。
- 改前/改后对比见 `evidence/C4_system_python_unchanged.txt`。

### C5 回归（`queue_monitor` 既有能力不回归）— 通过

- 命令：`PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests -q`（等价于 `cd orchestrator/v1 && ../.venv/bin/python -m pytest tests -q`）。
- 基线（施工前）：`3 failed, 720 passed, 97 subtests passed`，失败集 3 条；施工后：`3 failed, 720 passed, 97 subtests passed`，失败集 3 条，逐条相同（`diff` rc=0）。
- 3 条失败为工作区并行在办改动所致（`codebuddy_oneshot.py` 平台专名 guard + `agents.yaml` qa 链头），施工前后同因同集；本单零新增失败。
- 失败清单与对比见 `evidence/C5_pytest_regression.txt`。

## 四、反例门槛（R1–R4）

| # | 反例输入 | 实测结果 |
|---|---|---|
| R1 | 只改 `dispatch_template.md`，7 份 agents/启动词不加条文 | `--selftest-constraints`：`only_template_updated verdict=FAIL (expect FAIL)`；9 件齐备时 `VERDICT: PASS` |
| R2 | 覆写 `PATH=venv_bin` 而非前置 | `shutil.which('git', path=venv_bin) = None` → 可检出失败；实装前置保留 `/usr/bin/git` |
| R3 | `解释器` 行只写 `python --version`、无 `3.14.x` 版本号 | 机检 `rc=2`：`VERDICT: FAIL - 解释器 行命令未锁定 venv ...` |
| R4 | 用 `apt install python3.14` / 改 `/usr/bin/python3` 软链交差 | 系统 Python 实测未变（3.12.3 / 链接 python3.12 / dpkg py3.14=0）；9 份文件禁升条文在位（`--audit-constraints` PASS）；违 §一.4 直接打回 |

完整输出见 `evidence/counterexamples.txt`。

## 五、覆盖范围声明

**已覆盖**：
- C1–C5 全部实测通过；反例 R1–R4 均有拒绝/告警实测输出。
- patch 对 `git archive HEAD` 执行 `git apply --check` rc=0，应用后 11 件产物与工作区逐件 `cmp` 一致。
- 未使用 `git add .` / `git add -A` / 裸 commit（仅 `git add -N` 新脚本生成 patch 后 `git reset` 单路径；未改暂存区其他内容）、未写库、未碰 `data/`、未改 `agents.yaml`/`db_snapshot.py`/`backup_scope_check.py`、未改 `fingerprint_check.py`/`conflict_check.py` 判定语义。
- **patch 基线说明（如实披露）**：工作区 HEAD `aacd4c74` 尚未包含同文件既有未提交改动；patch 以 clean HEAD 为基线生成（按 seal 机检口径），因此 `dispatch_template.md` 段包含 DS-DEV-728 已交付未提交的 §二-B 块（17 行），`.workbuddy/STARTUP_INSTRUCTIONS.md` 段包含既有远端口径未提交改动（约 6 行）；两者均非本单内容，本单实际新增改动见 C1 逐行 diff。
- `sync_agents.sh` 因本机无 `~/.zcode/agents` 实际目标返回 rc=1，已用临时目录验证 7 份同步/`--check` PASS（未在仓库外建目录）。

**未覆盖 / 风险（如实报）**：
- 未用真实 `zcode` 二进制实跑一次 oneshot 唤醒（本机无 `ZCODE_BIN` 灰度条件）；PATH 生效以 `_spawn_env` 实调用 + `shutil.which`/`python3 -V` 断言验证，队列回归以全量 pytest 覆盖。
- `poll_role` 的兜底通道 `zcode_app` 适配器自身 `Popen` 未改（不在本单 `workspace_paths` 范围）；主通道 `zcode_oneshot` 已覆盖。
- 3 条既有 pytest 失败属并行在办改动，待对应单结案后消失，与本单无关。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `grep -rn "python3 " scripts/dispatch_template.md 虚拟团队/agents/*.md .workbuddy/STARTUP_INSTRUCTIONS.md` 等 | 改前 4 处 → 改后 0 处；裸 python 调用 0；9 份硬约束审计 PASS；逐行 diff 全 | `虚拟团队/流转/_queue/outbox/DS-DEV-729.1/evidence/C1_bare_python3_zero.txt` | 1798536399 | 22001 | 7877d996fd5777b8abf888417b69a60a |
| E2 | `.venv/bin/python scripts/interpreter_version_check.py --verify-spawn-env` | PATH[0]=.venv/bin；which python3 指向 venv 且 3.14.10；which git=/usr/bin/git；覆写 PATH 反例 git=None；rc=0 | `虚拟团队/流转/_queue/outbox/DS-DEV-729.1/evidence/C2_spawn_env_path.txt` | 1798536399 | 645 | 57aa01f82b1e9046797f303023863c95 |
| E3 | `.venv/bin/python scripts/interpreter_version_check.py --selftest` | 4 组必测 PASS/FAIL 预期全中：3.14.10 rc=0，3.12.3 rc=2，缺行 rc=2，格式非法 rc=2；反例 3 rc=2；总 rc=0 | `虚拟团队/流转/_queue/outbox/DS-DEV-729.1/evidence/C3_interpreter_check_4cases.txt` | 1798536400 | 909 | af125747ee20593c48326735839d6533 |
| E4 | `python3 -V`、`readlink -f /usr/bin/python3`、`dpkg -l | grep -c python3.14` 等改前改后对比 | 改前改后均 Python 3.12.3 / /usr/bin/python3.12 / dpkg py3.14=0；未执行 apt 或 update-alternatives | `虚拟团队/流转/_queue/outbox/DS-DEV-729.1/evidence/C4_system_python_unchanged.txt` | 1798536401 | 1163 | fc64dce4324df67e819d071dbea97a78 |
| E5 | `PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests -q` | 基线 3 failed 720 passed 97 subtests；施工后同；失败集 diff rc=0 逐条相同 | `虚拟团队/流转/_queue/outbox/DS-DEV-729.1/evidence/C5_pytest_regression.txt` | 1798536401 | 2207 | 5ecada763235249584b5821676bb6b6b |
| 解释器 | `.venv/bin/python -c 'import sys;print(sys.version.split()[0])'` | 3.14.10 | — | — | — | — |
