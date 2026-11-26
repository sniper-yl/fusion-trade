# 派单：DS-DEV-022 · de065-bmonitor Linux 兼容 + 冻结闸（只探测不续跑）

> **单号**：DS-DEV-022　**索引**：#441　**台账回合**：PM-621
> **派发角色**：PM　**承接角色**：开发
> **任务性质**：缺陷修复（Linux 端口 + 冻结语义对齐；协调线 PM 结案）　**立单时间**：2026-11-26 15:2x
> **优先级**：P1（当前 unit 正 crash-loop：NRestarts=20，每约 7 分钟 login 一次 baostock）
> 📌 提示词见会话正文（本文件只留占位注记；承接角色按会话正文提示词执行）

---

## §零 前置状态核实（PM-621 亲验）

| 核查项 | 实测 | 结论 |
|---|---|---|
| unit 状态 | `enabled` + `active`，`NRestarts=20` | 正在 crash-loop |
| 崩溃点 | `data/systemd/de065-bmonitor.log`：`AttributeError: module 'subprocess' has no attribute 'CREATE_NEW_PROCESS_GROUP'`（脚本 L141） | Windows 专属 API 在 Linux 失效 |
| 触发条件 | 日志显示 `login success! / logout success!` 后才崩——即探测到 baostock 可达、进入「恢复→拉起 B 族」分支时崩 | 不是探测失败，是**动作分支**在 Linux 不可用 |
| 冻结决策 | DS-DE-090：B 族冻结在 done=305,840/346,800（88.19%），不续跑、无写盘；AR-041 附注亦要求范围收窄后重评守护 | **自动续跑本身已不该发生** |
| 另一处 Windows 依赖 | `kill_b_family()` 调 `powershell Stop-Process` | Linux 同样不可用 |
| 白名单 | 非白名单 | 常规 |
| 三源一致性 | 索引/台账/日志/unit 实况 | ✅ 一致 |
| 派单前脚本 | `bash scripts/pre_dispatch_check.sh DS-DEV-022` → 允许（EXIT=0） | 通过 |

---

## §一 任务目标

把 `scripts/de065_baostock_monitor.py` 修成**在 Linux 可正常运行、且尊重 DS-DE-090 冻结决策**：继续做 baostock 可达性探测与状态留痕，但**永不自动拉起 B 族**（除非显式解冻）。

> 说明：当前用 `systemctl disable` 只是止血；本单是让该 unit 具备"可正常启用"的代码条件，修完再由用户 `enable`（不 start，保持 enable-only 设计）。

---

## §二 动作

### R-1 跨平台进程控制

- `start_b_family()`：`creationflags=subprocess.CREATE_NEW_PROCESS_GROUP` 改为跨平台——
  - POSIX：`start_new_session=True`；
  - Windows：保留原 `creationflags`（`os.name == 'nt'` 分支）。
- `kill_b_family(pid)`：
  - POSIX：`os.killpg(os.getpgid(pid), signal.SIGTERM)`（配 `start_new_session`）；
  - Windows：保留原 PowerShell 分支。
- 其它 Windows 假设一并排查（路径分隔符、powershell 调用点），只改必要的。

### R-2 冻结闸（核心）

- 新增冻结判定，优先级：环境变量 `DE065_B_FAMILY_FROZEN=1/0` → 配置文件 `data/de065/freeze_state.json`（`{"frozen": true, "reason": "DS-DE-090", "since": "2026-11-19"}`）→ 默认 **true**。
- 冻结时：
  - **不得**调用 `start_b_family()` / `kill_b_family()`；
  - `monitor_state.json` 增加 `frozen: true`、`mode: "monitor-only"`；
  - 日志在启动时记一条 `B 族已冻结（DS-DE-090），monitor-only：只探测不续跑`，后续不刷屏；
  - 探测、状态、进度读取（`done`）照常，供 de152/人工观察。
- 解冻只能通过显式配置（env=0 或 JSON frozen=false），并在日志留痕；不得由探测结果自动解冻。

### R-3 自测/单测

- `--once` 在 Linux 实跑：进程正常退出（exit 0），无 AttributeError，冻结时**不创建** B 族子进程。
- 单测（建议 `tests/test_de065_freeze_guard.py`）：
  1. frozen=true + probe 成功 + 连续达标 → `start_b_family` 未被调用；
  2. frozen=false（mock）→ 调用一次且参数为 POSIX 形态；
  3. `kill_b_family` 在 POSIX 分支走 `killpg`（mock 断言）。
- 不依赖真实 baostock 网络（mock `probe_once`）。

### R-4 恢复顺序（交付件写明，交 PM/用户执行）

1. 本单交付并复核后：`sudo systemctl enable fusiontrader-de065-bmonitor.service`（**不 start**，保持 enable-only）；
2. `systemctl is-enabled` = enabled → de152 的 enable_only 判据回 info；
3. 若需运行探测：`sudo systemctl start` 手动起一次即可（monitor-only，安全）。
- **不修改 de152 判据、不为停用窗口弱化告警**；停用期间的 `is-enabled=disabled` WARNING 属预期，恢复 enable 即消失。

---

## §三 验收门槛

- [ ] `systemd-analyze verify` 通过（unit 未改也可跑）
- [ ] `.venv/bin/python -u scripts/de065_baostock_monitor.py --once` 在 Linux exit 0，无 AttributeError
- [ ] 冻结时日志/状态显示 `monitor-only`，B 族子进程数=0（`pgrep -f de024_family_b.py` 空）
- [ ] 单测 ≥3 用例全过；原功能（探测/状态/进度读取）不回归
- [ ] `git diff` 仅 `scripts/de065_baostock_monitor.py` + 新增测试，无其他文件
- [ ] 零写库、未启动 B 族、未改 de024/B 族数据

---

## §四 禁止事项

- ❌ 不得解冻 B 族、不得跑 `de024_family_b.py`、不得写 `data/de024/`
- ❌ 不改 `monitor_tasks.py` / `config/monitor_tasks.yaml` / de152 判据（恢复 enable 即可）
- ❌ 不改 de152、dsde155、rt-poll、dsde116 任何文件
- ❌ 不装包、不常驻、不起子代理、不判 gate/OOS、不 `git add`

---

## §五 交付物

| # | 落点 | 内容 |
|---|---|---|
| 1 | `scripts/de065_baostock_monitor.py` | R-1/R-2 改造（最小 diff） |
| 2 | `tests/test_de065_freeze_guard.py`（或项目既有测试目录） | 3 用例 |
| 3 | `data/de065/freeze_state.json` | 冻结状态文件（如采用文件方式） |
| 4 | `虚拟团队/流转/交付-DS-DEV-022-de065-Linux兼容与冻结闸-开发.md` | 交付报告（含 --once 输出、单测、diff、恢复顺序） |

---

## §六 业界参考 + 本项目处置

| 项 | 业界做法 | 处置 |
|---|---|---|
| 跨平台子进程组 | POSIX `setsid/start_new_session` + 进程组信号；Windows `CREATE_NEW_PROCESS_GROUP` | **【照搬】** 分支实现 |
| 守护进程"只监控不动作" | 监控与执行解耦（monitor-only / dry-run 模式） | **【适配】** 用冻结配置闸实现，默认冻结，显式解冻 |

---

## §七 后续流程

1. 开发交付 → PM 亲验（跑 `--once`、查子进程=0、看 diff、单测）→ **必派 R11**（新号 DS-QA-119）。
2. R11 PASS 后：用户在终端 `enable`（不 start）→ de152 复跑确认 de065 回 info。
3. 本单不恢复 B 族；B 族是否续跑另由用户/PM 决策。

---

## §八 Git 结案提交锁定（四字段）

| 字段 | 值 |
|---|---|
| 归属线 | 协调线（系统线），PM 结案并提交 |
| 任务编号 | DS-DEV-022（索引 #441；DEV 段 021→022 已核号） |
| 结案判据 | §三验收门槛全过 + R11 复核 PASS + PM 亲验 |
| 交付物边界 | 仅 §五 文件 + 测试；不改监控配置/其他 unit/数据 |

---

*PM 派单 · 2026-11-26 PM-621 · DS-DEV-022*
