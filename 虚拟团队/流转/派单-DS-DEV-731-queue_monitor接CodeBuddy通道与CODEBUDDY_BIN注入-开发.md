```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["scripts/queue_monitor.py", "orchestrator/v1/tests/test_codebuddy_poll_channel.py", "虚拟团队/流转/建议-wakeup_env注入CODEBUDDY_BIN-PM落笔.md"]
  parallel_ok: false
```

# 派单：DS-DEV-731 · queue_monitor 接 CodeBuddy 通道 + CODEBUDDY_BIN 注入（用户裁定 727 方案 A）· 开发

> **单号** DS-DEV-731｜**索引** #749｜**派单回合** PM-1729（2026-12-29）
> **派发角色** PM｜**承接角色** 开发｜**优先级** P1｜**R11 适用**
> **施工基线** `master@0f68ade6`（派单时 HEAD）｜**施工 worktree** `/home/super/workbuddy/fusion-trade/.worktrees/DS-DEV-731`
> **来源**：用户 2026-12-29 裁定「727 选 A 扩围接线：queue_monitor 接 CodeBuddy 通道 + CODEBUDDY_BIN 注入，使 qa 链真实消费 codebuddy_oneshot；判据须含真实 qa 票唤醒实测：侧边栏可见、积分零消耗、失败回退 zcode」
> **口径决定（PM）**：另立本单承担扩围接线与真实 qa 票唤醒实测；DS-DEV-727（#744）保持「暂缓」，待本单结案后由 PM 复算实测证据并复启 727 补验 C1/C2/C3/C5 与连续 3 张 qa 单观察期，不修改 727 已 FAIL 的授权面。

## §零 前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 白名单检查 | `grep DS-DEV-731 虚拟团队/白名单.md` | 否 | PM 2026-12-29 |
| 读索引实行 | `grep -n "DS-DEV-731" 00-任务闭环索引.md` | 不存在（新立 #749） | PM 2026-12-29 |
| 读台账最新回合 | `tail 虚拟团队/05-台账.md` | PM-1728（726 结案后推进） | PM 2026-12-29 |
| 读交付件 mtime | 新单无交付件 | 不适用 | PM 2026-12-29 |
| 三源一致性 | 索引/台账/交付件 | 一致（新单） | PM 2026-12-29 |
| G-4 取件指纹 | `.venv/bin/python scripts/fingerprint_check.py verify-dispatch --tid DS-DEV-731` | 基线 4/4 PASS | PM 2026-12-29 |

## §一 阻塞根因（727 交付件 E6 + PM 独立核实）

1. `scripts/queue_monitor.py:236` `POLL_CHANNELS = ("zcode_oneshot", "zcode_app")`；`poll_role()` 只调 `_oneshot_spawn()`（硬编码 `ZCODE_BIN`）→ `_poll_via_app()`，**不消费 `agents.yaml` qa 链**，从不调用 `codebuddy_oneshot`。
2. `~/.orca/wb-sign-notify/wakeup_env.sh` 只导出 `ZCODE_BIN`/`ZCODE_APP_BIN`/`ORCA_BIN`，无 `CODEBUDDY_BIN`；非交互 cron PATH 下 `command -v codebuddy` 为 NOT_FOUND。真实二进制位于 `/home/super/.nvm/versions/node/v22.23.5/bin/codebuddy`。
3. `orchestrator/v1/adapters/codebuddy_oneshot.py`（18,734 B/`b6abbb55…`）与 `agents.yaml` qa 链首（5,948 B/`8de721af…`）已在 727 第 3 次交付中落盘并通过单测，**本单不改二者语义**。
4. 729 已在 `queue_monitor._spawn_env` 加 PATH 前置 `.venv/bin`（工作区未提交），本单须在此基线上增量接线，**不得回退 729 改动**；与 729 同改 `queue_monitor.py`，故 `parallel_ok: false`，入库顺序 729 先、本单后。

## §二 施工内容与边界

### ① 接线（in scope）
- `scripts/queue_monitor.py`：
  - `_spawn_env(repo_root)` 注入 `CODEBUDDY_BIN`：解析顺序 `os.environ["CODEBUDDY_BIN"]` → `/home/super/.nvm/versions/node/v22.23.5/bin/codebuddy` → `shutil.which("codebuddy")`；保留 PATH 前置 `.venv/bin`（729）与全部既有环境变量。
  - `poll_role()` 对 qa 角色按 `agents.yaml` 链首消费 `codebuddy_oneshot`（可经 `adapters.loader.load_chain("qa")` 或等效受控接线）；**非 qa 角色行为完全不变**（仍 `zcode_oneshot` → `zcode_app`）。
  - **失败回退 zcode**：`codebuddy_oneshot` 不可用（二进制缺失/spawn 失败/无会话）时自动降级到 `zcode_oneshot` → `zcode_app`，`attempts` 留全链痕迹，`channel=` 日志可辨识，票留 inbox 不丢、不误报成功。
  - `POLL_CHANNELS` 声明同步反映 qa 灰度通道（不得破坏既有只读调用方）。
- `orchestrator/v1/tests/test_codebuddy_poll_channel.py`（新增）：覆盖 C1/C2/C4 与反例 R1–R5。
- `虚拟团队/流转/建议-wakeup_env注入CODEBUDDY_BIN-PM落笔.md`（新增）：给出 `~/.orca/wb-sign-notify/wakeup_env.sh` 建议追加行与 cron 生效步骤。**开发不得改仓库外文件**（AGENTS.md「禁止到仓库外读写」），由 PM 提请用户落笔；`_spawn_env` 注入须保证不改仓库外文件也能真实唤醒。

### ② 真实 qa 票唤醒实测（核心判据，禁止伪造/模拟替代）
使用**真实 qa 票**（优先 `DS-QA-365.1` 或经 PM 指定的真实 qa 票；不得挪用他单或造测试票）跑一次完整 `queue_monitor` 唤醒，取证须同时满足：
- `orchestrator/v1/state/queue_monitor.log` 出现真实 `channel=codebuddy_oneshot` 记录（含时间戳、role=qa、票号）；
- `orchestrator/v1/state/codebuddy_oneshot/` 或等价可观测会话落点出现该次真实会话记录（**侧边栏可见**，附会话 ID、起止时间、可读日志/截图路径）；
- **积分零消耗**：该次真实 qa 会话的 magpie usage / `~/.codebuddy/projects/<session>.jsonl` 计费字段 `cost=0`（或等价零消耗证据），不得用历史只读探针代替；
- **失败回退 zcode**：另造一次二进制不可达场景（如临时 `CODEBUDDY_BIN=/nonexistent/codebuddy`），实测自动回退 `zcode_oneshot`/`zcode_app`，日志与 `attempts` 留痕，票仍在 inbox。
- 若真实侧边栏/usage 证据客观不可得，**必须停手报 PM，不得写 PASS 或用 mock 顶替**（同 727 阻塞诚实原则）。

## §二-B 备份范围
**不适用**（零写库、零快照）。

## §三 验收门槛

### §三-A 正向门槛（C1–C5）
- **C1 通道接线**：qa 真实消费 `codebuddy_oneshot`（`codebuddy_oneshot.py` 未被改语义）；非 qa 角色链路逐条不变（pytest 对照 + 实跑日志）。
- **C2 CODEBUDDY_BIN 注入**：`_spawn_env` 在 cron 无该变量的 PATH 下仍解析到真实二进制；建议文本已交 PM 落笔。
- **C3 真实 qa 票唤醒实测**：侧边栏可见 + `channel=codebuddy_oneshot` 日志 + 积分零消耗证据三者齐备；失败回退 zcode 实测通过。
- **C4 无回归**：729 PATH 前置 `.venv/bin` 保留、726 conflict/G-4 段未回退；解释器 `.venv/bin/python` = 3.14.10；交付件 `## Evidence Matrix` 七列含 `解释器` 行。
- **C5 全量回归与零越权**：全量回归失败集与基线逐条相同；零写库、零改 `data/`、零改纲领正文、零改仓库外文件、零改 `adapters/codebuddy_oneshot.py` 与 `agents.yaml`。

### §三-B 反例门槛（必填，不得少于 3 条）

| # | 反例输入 | 期望行为 |
|---|---|---|
| R1 | `CODEBUDDY_BIN` 未设且 PATH 无 `codebuddy` | 不崩溃；`_spawn_env` 兜底命中已知真实二进制；若仍不可用则回退 zcode，不误报成功 |
| R2 | `CODEBUDDY_BIN=/nonexistent/codebuddy` | `codebuddy_oneshot` 失败 → 自动回退 `zcode_oneshot`/`zcode_app`，`attempts` 留痕，票不丢 |
| R3 | 非 qa 角色（dev / de / ar）有 inbox 票 | 绝不投 `codebuddy_oneshot`；仍走 `zcode_oneshot` → `zcode_app` |
| R4 | 真实 qa 唤醒后无 `state/codebuddy_oneshot/` 或侧边栏不可见 | 不得判 C3 PASS，须停手报 PM |
| R5 | 真实 qa 会话 usage `cost>0` | 不得判 C3 PASS，须停手报 PM |

**判定**：五条全过才算交付；任一未验 = 交付不完整。

## §四 结论分档
PASS / PASS_WITH_CAVEAT / FAIL；R11 独立复核后由 PM 结案评审。

## §五 执行约束
- 🐍 **Python 硬约束**：一切 Python 调用写 `.venv/bin/python`，禁裸 `python3`/`python`；禁升系统 Python（`/usr/bin/python3` 仍 3.12.3）。
- 📊 **Evidence Matrix `解释器` 行**：七列，命令 `.venv/bin/python -c 'import sys;print(sys.version.split()[0])'`，摘要 `3.14.10`；机检 `.venv/bin/python scripts/interpreter_version_check.py <交付件>`。
- 🚫 禁 `git add .`/`-A`/裸 commit；交付件 + patch + 证据同批导出到 `虚拟团队/流转/` 根。
- 🚫 禁改仓库外文件（含 `~/.orca/.../wakeup_env.sh`）；禁改 `codebuddy_oneshot.py` 与 `agents.yaml`；禁伪造日志/usage/侧边栏证据。
- 📏 与 729 同改 `queue_monitor.py`：729 先结案入库，本单后；施工可基于当前工作区增量开发，但提交不得夹带 729 未结案文件。

## §六 交付物与取证
1. `scripts/queue_monitor.py`（修改）
2. `orchestrator/v1/tests/test_codebuddy_poll_channel.py`（新增）
3. `虚拟团队/流转/建议-wakeup_env注入CODEBUDDY_BIN-PM落笔.md`（新增）
4. 交付件 `虚拟团队/流转/交付-DS-DEV-731-queue_monitor接CodeBuddy通道与CODEBUDDY_BIN注入-开发.md` + patch + 真实唤醒证据（日志/会话/usage/回退对比）+ DONE 回执。

## §七 零越权边界
不改仓库外文件、不改 adapters 语义、不改 agents.yaml、不写库、不碰 data/、不代 PM 结案评审、不代 R11。

## §八 后续流程
受理检查 → PM 粗评 → R11 独立复核（测试质量，报告精确标题 `## Evidence Matrix`）→ 结案评审 → 结案/闭环 → git 逐文件点名提交。本单结案后复启 727 补验观察期。

## §九 依据
- 用户 2026-12-29 裁定（727 选 A 扩围接线）
- 727 交付件 `虚拟团队/流转/交付-DS-DEV-727-CodeBuddy唤醒通道qa灰度-开发.md` §二.4 / E6
- PM 粗评 `虚拟团队/流转/粗评-DS-DEV-727-CodeBuddy唤醒通道qa灰度-PM自查.md`
- 业界参考：【适配】灰度通道按角色白名单 + 优雅降级（feature flag / fallback chain），失败回退主通道且不丢票，与现有 `poll_role` 链式降级同构；【原创】以 `agents.yaml` 链首驱动 oneshot 投递的接线方式。

## §十 Git 结案提交锁定

### ① 归属线
| 项 | 内容 |
|---|---|
| 线别 | 协调线（结案人=PM，DS-DEV-731） |
| 判定依据 | DS- 系统线，改 `scripts/` + `orchestrator/v1/tests/` + 流转建议文本 |

### ② 预取编号
| 项 | 内容 |
|---|---|
| 本线当前最大号 | PM-1728 |
| 预取结案编号 | PM-1729（结案时按实际最大号 +1 重算并说明漂移） |
| 锁定时点 | 2026-12-29 |

### ③ 结案判据
- [ ] 判据 1：C1 qa 消费 codebuddy_oneshot + 非 qa 不变
- [ ] 判据 2：C2 CODEBUDDY_BIN 注入 + 建议文本交付
- [ ] 判据 3：C3 真实 qa 票唤醒实测（侧边栏可见 + 积分零消耗 + 失败回退 zcode）
- [ ] 判据 4：C4 729/726 无回归 + 解释器行
- [ ] 判据 5：C5 全量回归同基线 + 零越权
- [ ] 独立复核：R11 适用，测试质量出 `## Evidence Matrix` 报告
- **结案判定**：☐ 全部通过 → 结案放行　☐ 未通过 → 退回/返工

### ④ 交付物文件边界（结案 commit 只 add 这些）
| # | 文件/路径 | 性质 | 归属确认 |
|---|---|---|---|
| 1 | `scripts/queue_monitor.py` | 修改 | ☐ 属本单 |
| 2 | `orchestrator/v1/tests/test_codebuddy_poll_channel.py` | 新增 | ☐ 属本单 |
| 3 | `虚拟团队/流转/建议-wakeup_env注入CODEBUDDY_BIN-PM落笔.md` | 新增 | ☐ 属本单 |
| 4 | `虚拟团队/流转/交付-DS-DEV-731-*.md` 与 `patch-DS-DEV-731-*.patch` | 新增 | ☐ 属本单 |
> **边界声明**：仅覆盖上表文件（729 未结案改动不并入本单 commit）。

## §十一 派单三步
1. 派单件已落盘；`pre_dispatch_check.sh DS-DEV-731` rc=0
2. 索引 #749 状态「已派发」
3. `orchestrator.py create --index-row 749 --task-id DS-DEV-731 --role DEV --title "queue_monitor 接 CodeBuddy 通道 + CODEBUDDY_BIN 注入"`

## §十二 发票三步
`.venv/bin/python scripts/queue_ticket.py issue --tid DS-DEV-731 --stage check --priority P1 --pointer 虚拟团队/流转/派单-DS-DEV-731-queue_monitor接CodeBuddy通道与CODEBUDDY_BIN注入-开发.md --title "queue_monitor 接 CodeBuddy 通道 + CODEBUDDY_BIN 注入"`

## §十三 冲突标注
见文首 `conflict:` 块：`parallel_ok: false`——与 729 同改 `scripts/queue_monitor.py`，入库顺序 729 先、本单后；与 727 暂缓件串行（本单落地后复启 727）。

## §十四 基线指纹（G-4）

| 文件 | size(B) | MD5 |
|---|---|---|
| `scripts/queue_monitor.py` | 57459 | `27014482726f0f2e84017e1599563994` |
| `orchestrator/v1/adapters/loader.py` | 16940 | `ad9fa8ed259be755d32bb0c9d97b1218` |
| `orchestrator/v1/adapters/codebuddy_oneshot.py` | 18734 | `b6abbb559275e5f53fe348f2bf95ac02` |
| `orchestrator/v1/config/agents.yaml` | 5948 | `8de721afc7b81c0f672368abf164607f` |

*PM 派单 · 2026-12-29 · DS-DEV-731 · 索引 #749*
