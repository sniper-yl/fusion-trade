# 复核单：DS-QA-119 · 独立复核 DS-DEV-022（de065 Linux 兼容 + 冻结闸，R11）

> **单号**：DS-QA-119　**索引**：#441（R11）　**台账回合**：PM-624
> **派发角色**：PM　**承接角色**：**测试/质量（必须真测试/质量会话）**
> **任务性质**：R11 独立复核（DS-DEV-022 结案前置）　**立单时间**：2026-11-26 15:2x
> **优先级**：P0（今日、`enable` 之前完成）　**复核单状态**：已派发 · 待独立复核
> 📌 提示词见会话正文（本文件只留占位注记；承接角色按会话正文提示词执行）

---

## §零 前置状态核实（PM-624 亲验）

| 核查项 | 实测 | 结论 |
|---|---|---|
| 索引 #441 | 🟡 已交付 · PM 亲验 PASS · R11 已派（本单） | 形式成立 |
| 派单 | `派单-DS-DEV-022-de065-Linux兼容与冻结闸-开发.md` mtime 15:13 | 先于交付 |
| 交付件 | `交付-DS-DEV-022-de065-Linux兼容与冻结闸-开发.md` mtime 15:17:38 | 晚于派单 |
| 代码 | `scripts/de065_baostock_monitor.py` mtime 15:15:54，+189/−114（工作树未提交，即本复核对象） | 以工作树为准 |
| 单测 | `tests/test_de065_freeze_guard.py` 新增，12 用例 | 本复核对象 |
| 冻结配置 | `data/de065/freeze_state.json` = `{"frozen": true, "reason": "DS-DE-090", "since": "2026-11-19"}` | 默认冻结成立 |
| PM 复跑 | `--once` 15:19:46 exit=0（login/logout success，无 AttributeError）；前后 B 族进程 0；state `frozen=true/mode=monitor-only/freeze_source=file/b_pid=null/last_done=305840` | PM 侧 PASS（须 QA 独立复现） |
| PM 复跑 | 12/12 OK；`systemd-analyze verify` exit=0；`git diff --stat` 仅脚本 1 文件 | PM 侧 PASS |
| unit 实况 | `disabled` + `inactive`；unit 内**无** `DE065_B_FAMILY_FROZEN` 环境变量覆盖 | 未被启动，冻结闸未被绕过 |
| 调度面 | systemd/ crontab 无第二处拉起 `de024_family_b.py`；`de065_manual_recover.py` 为 Windows 硬编码路径、不在任何调度中 | 冻结闸覆盖面成立 |
| 白名单 | 非白名单 | 常规 |
| 三源一致性 | 索引=交付件=工作树代码 | ✅ 一致 |
| 派单前脚本 | `bash scripts/pre_dispatch_check.sh DS-QA-119` → 允许（EXIT=0；脚本 §3 Windows 路径，mtime 已人工补核） | 通过 |

---

## §一 复核目标

DS-DEV-022 修的是两个真缺陷：①Linux 上 `subprocess.CREATE_NEW_PROCESS_GROUP` / PowerShell 导致 crash-loop；②探测恢复后自动拉起本应冻结的 B 族（违反 DS-DE-090）。本单要求真测试/质量会话**独立重跑并静态审查**，判定：

1. Linux 崩溃根因是否真消除；
2. 冻结闸是否真做到"默认冻结、只探测不续跑、无自动解冻"；
3. 行为是否与改前等价（除预期语义修正外）；
4. 是否越界或引入新副作用。

本复核**不发明新需求**，只判交付是否满足派单 §三 门槛。

---

## §二 复核对象与铁边界

**对象（只读）**：
- `scripts/de065_baostock_monitor.py`（工作树版本，未提交）
- `tests/test_de065_freeze_guard.py`
- `虚拟团队/流转/交付-DS-DEV-022-de065-Linux兼容与冻结闸-开发.md`
- `scripts/systemd/fusiontrader-de065-bmonitor.service`
- `data/de065/`（freeze_state.json / monitor_state.json / baostock_monitor.log，只读查看）

**铁边界**：
- ✅ 允许：重跑冻结态 `--once`（会正常更新 `monitor_state.json` 与日志——属监控自身留痕）；重跑单测；`git show HEAD:...` 对照原版；独立 SQL/命令取证
- ❌ **禁止在真实配置下解冻**：不得设 `DE065_B_FAMILY_FROZEN=0` 跑真进程，不得把 `freeze_state.json` 改成 `frozen=false`；解冻分支只能用 mock/注入假 starter、临时目录内临时文件验证
- ❌ 不得 `sudo`、不得 `systemctl enable/start/stop`、不得启动 `de024_family_b.py`
- ❌ 不得写 `fusiontrader.db` / `store_sys_margin.db` / `data/de024/`；不得改代码、测试、unit、交付件、索引主表（索引文末可追加自己的变更记录）
- ❌ 不得以交付件自述数值充作结论——关键数字须自己复跑得出
- ✅ 证据落 `data/dsqa119/`，每项附可复跑命令或独立断言
- ✅ 报告首屏写明「产出会话：测试/质量」；报告 mtime 必须晚于本复核单

---

## §三 逐项复核要求（Q-1 ~ Q-8）

| 项 | 要求（独立复算 / 独立判断） |
|---|---|
| **Q-1 单测独立重跑** | 自己跑 `.venv/bin/python -m unittest tests.test_de065_freeze_guard -v`，报实际用例数与结果；逐条判断言是否真覆盖：冻结不调用 starter/killer/进程探测、解冻达标只拉起一次、`start_new_session`、`killpg(getpgid(pid), SIGTERM)`、env→file→默认 true、缺文件/坏 JSON fail-closed。指出"看似通过但断言空转"的用例（若有） |
| **Q-2 冻结态实跑** | 自己跑 `--once`：报 exit code、有无 AttributeError、`pgrep -af "[d]e024_family_b\.py"` 前后是否为空、`monitor_state.json` 的 `frozen/mode/freeze_source/b_pid/b_restarts/last_done`、日志是否只记一条冻结声明且后续不刷屏 |
| **Q-3 冻结判定独立复算** | 用临时目录 + 独立小脚本（不改仓库文件）验证：缺文件→true/default；坏 JSON→true/default；`frozen` 非 bool→true/default；env 合法值覆盖 file；env 非法值回落 file；env=0 时 `source=env`。**全仓搜索**是否存在任何"探测成功/失败自动写 freeze 状态"的路径（判无自动解冻）。核对 unit 是否注入 env 覆盖 |
| **Q-4 进程控制静态审查** | 逐行核对 POSIX `start_new_session=True` 与 `killpg(getpgid(pid))` 配对；确认 monitor 自身不在该进程组（新会话首进程，pgid=子 pid），killpg 不会误杀监控；确认 Windows 分支原样保留且只在 `os.name=="nt"` 下解析 `CREATE_NEW_PROCESS_GROUP`；`b_process_running` 的 `os.kill(pid,0)` 语义与 pid 复用风险。**不得真跑解冻分支** |
| **Q-5 行为等价性** | `git show HEAD:scripts/de065_baostock_monitor.py` 取原版，与 `run_round()` 抽取后逐段对照：探测/失败标记/恢复判定/完成双轮确认/停滞 kill/状态字段。**必须点名**：①完成判定由 `sleep(INTERVAL); continue` 改为 `return False` 后，`--once` 少一轮完成确认；②stall-kill 路径无单测覆盖。判二者是否可接受 |
| **Q-6 边界与零副作用** | 核 `git diff --stat` 仅脚本 + 新增测试；unit / `monitor_tasks.py` / `config/monitor_tasks.yaml` / de152 判据未改；脚本无 sqlite 连接、无非预期文件写；今日 `data/de024/` 无写入；systemd/crontab 无其他 B 族拉起点；`de065_manual_recover.py` 是否可能在 Linux 被调度（预期：Windows 硬编码、无调度） |
| **Q-7 恢复顺序与 de152** | 核对交付 §恢复顺序：`enable`（不 `start`）→ `is-enabled=enabled` → de152 `enable_only` 回 info；确认当前 `disabled/inactive` 属预期、未弱化任何告警；确认交付未建议改 de152 判据 |
| **Q-8 三遗留裁决** | 明确裁决交付件三条遗留：①冻结判定仅启动时解析（改配置需重启）②`os.kill(pid,0)` pid 复用理论误判 ③`de065_manual_recover.py` 不受冻结闸约束。逐条给"接受 / 有条件接受 / 不接受"及理由与残留风险 |

---

## §四 验收门槛

- [ ] Q-1~Q-8 逐项给出 PASS / FAIL / CAVEAT，并附**本会话独立**命令输出或数值
- [ ] Q-2 的进程数、state 字段、日志条数为自己实测，不引用交付件数字
- [ ] Q-5 两个点名项（`--once` 语义位移、stall-kill 无单测）有明确可接受性判断
- [ ] Q-8 三条遗留逐条裁决，不含糊
- [ ] 报告首屏「产出会话：测试/质量」；mtime 晚于本复核单
- [ ] 证据目录 `data/dsqa119/` 可复跑；未解冻真实配置、未启停 unit、未启动 B 族、未写库（附前后对照）

---

## §五 结论分档与后续

- **PASS**（或 PASS_WITH_CAVEAT，仅限 Q-8 三条已裁决为可接受的遗留）→ PM 采信，DS-DEV-022 转终态；PM 提交脚本+测试+交付件+本报告；随后由用户执行 `sudo systemctl enable fusiontrader-de065-bmonitor.service`（**不 start**）。
- **FAIL**（Q-1/Q-2/Q-3/Q-4 任一关键项失败，或发现自动解冻/越界写库/新崩溃路径）→ 报告须明确失败点与最小返修范围；PM 退回开发，**禁止 enable**。

---

## §六 禁止事项

- ❌ 不得在真实配置下解冻、不得启动 B 族、不得启停 unit
- ❌ 不得改代码/测试/unit/交付件/索引主表（索引仅可文末追加自己的变更记录）
- ❌ 不得写生产库、不得动 `data/de024/`
- ❌ 不判 gate/OOS/策略、不起子代理、不 `git add`
- ❌ 不在本文件内执行任务（提示词见会话正文）

---

## §七 业界参考 + 本项目处置

| 项 | 业界做法 | 处置 |
|---|---|---|
| 冻结开关 fail-closed | 安全默认值 + 配置损坏按最保守值处理 | **【照搬】** 验证缺文件/坏 JSON/类型错误均回 true |
| 守护进程 monitor-only | 监控与执行解耦，动作为显式开关 | **【适配】** 判 env→file→默认 true 且无自动解冻 |
| 跨平台进程组 | POSIX 会话组 + 组信号；Windows 进程组 | **【照搬】** 静态核对配对与不误杀自身 |

---

## §八 依据

- `07-公共条款.md` §四（R11 三机械 + 补救规则）、`01-红线与约束.md` R11
- `派单-DS-DEV-022-de065-Linux兼容与冻结闸-开发.md` §三/§七（交付后必派 R11，新号 DS-QA-119）
- 台账 PM-621（立单背景）、PM-624（本单派发 + PM 亲验）

---

## §九 Git 结案提交锁定（四字段）

| 字段 | 值 |
|---|---|
| 归属线 | 协调线（系统线），PM 结案并提交 |
| 任务编号 | DS-QA-119（索引 #441 的 R11） |
| 结案判据 | 本复核报告到账且 R11 三机械成立（mtime 晚于本单 / 首屏署名测试质量 / 证据可复跑） |
| 交付物边界 | 仅 `复核报告-DS-QA-119-*.md` + `data/dsqa119/` 证据；不得改其他文件 |

---

*PM 派单 · 2026-11-26 PM-624 · DS-QA-119*
