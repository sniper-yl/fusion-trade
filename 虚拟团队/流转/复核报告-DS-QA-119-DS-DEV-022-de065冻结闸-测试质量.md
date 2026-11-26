# 复核报告：DS-QA-119 · 独立复核 DS-DEV-022（de065 Linux 兼容 + 冻结闸，R11）

产出会话：测试/质量（独立会话，首次）
复核对象：DS-DEV-022 ｜ 对应复核单：`派单-DS-QA-119-独立复核-DS-DEV-022-de065冻结闸-测试质量.md`（mtime 2026-11-26 15:22:08）｜ 本报告 mtime：2026-11-26 15:59:12（晚于复核单 15:22:08，R11 机械校验通过）
复核时间：2026-11-26 15:46–15:58　复核方式：只读审查 + 冻结态 `--once` 实跑 + 单测重跑 + 临时目录独立 oracle + 进程组安全实验；未解冻真实配置、未启停 unit、未启动 B 族、未写生产库

> ⚠️ **同名报告处置注记**：本文件存在一份由**另一并行会话**于 15:52:37 写入的同名前版（非本会话产出）。按本角色启动词「同名报告覆盖式重写并在首屏注明」的规则，本会话已覆盖式重写本文件，前版完整副本留存于 `data/dsqa119/_foreign_preexisting/COPY_of_foreign_复核报告-DS-QA-119_15-52-37.md`。并行会话同期落入 `data/dsqa119/` 的 7 个证据文件（q1/q2/q3/q5/q6 前缀，mtime 15:39–15:46）已全部隔离至同目录，**本报告所有数字与结论均由本会话独立实跑得出，未采信任何隔离区内容**。事实经过详见 §六。

> 独立性声明：所有数字（用例数、exit code、进程数、state 字段、日志条数、oracle 矩阵、指纹对照）均为本会话独立实跑/复算得出，未引用交付件自述或 PM 亲验数值充作结论。

---

## 〇、结论

**PASS_WITH_CAVEAT**（Q-1~Q-8 全过，无打回项；Q-8 三遗留逐条裁决为可接受/有条件接受，Q-5 两个点名项判可接受——符合派单 §五 PASS_WITH_CAVEAT 的允许范围）

- 功能缺陷：**无**
- 红线触碰：**无**
- 打回项：**无**
- 非阻塞建议：3 条（见 §五）

PM 可采信并推进 DS-DEV-022 转终态；随后由用户执行 `sudo systemctl enable fusiontrader-de065-bmonitor.service`（**不 start**）。

---

## 一、功能与测试

| 项 | 本会话实测 | 结果 |
|---|---|---|
| 用例通过率 | 12/12 = **100%**（`qa119_q1_unittest.txt`） | ✅ |
| 全量测试 | 已跑：`.venv/bin/python -m unittest tests.test_de065_freeze_guard -v` → `Ran 12 tests in 0.010s / OK`，EXIT=0 | ✅ |
| 冻结态 `--once` 实跑 | exit=0；输出仅 5 行（启动声明/冻结声明/进度/login success/logout success），**无 AttributeError**（原崩点 PowerShell/CREATE_NEW_PROCESS_GROUP 路径已消除） | ✅ |
| B 族进程 | `pgrep -af "[d]e024_family_b\.py"` 跑前 `NO_B_FAMILY_PROC`、跑后 `NO_B_FAMILY_PROC_AFTER` | ✅ |
| monitor_state.json | `frozen=true / mode=monitor-only / freeze_source=file / freeze_reason=DS-DE-090 / b_pid=null / b_restarts=0 / last_done=305840 / completed=false` | ✅ |
| 日志刷屏 | 本轮日志增量（字节数 50503→50806）**恰好 1 条冻结声明**，无逐轮刷屏 | ✅ |
| 零写库 | `fusiontrader.db`（mtime 15:12:56）、`store_sys_margin.db`（11-15）、`freeze_state.json`（15:15:57）、`data/de024/progress_b.json`（11-19）、`data/de024/b_task.log`（11-19）跑前后 mtime+size 逐一比对**不变**（`qa119_q6_fingerprint_before/after.txt`，唯一差异为本单允许的监控日志自身增长） | ✅ |

**功能缺陷**：无。
**红线触碰**：无（逐条见 §四）。

---

## 二、Q-1 ~ Q-8 逐项判定

### Q-1 单测独立重跑 —— ✅ PASS（附 2 条 caveat）
- 实跑 12/12 OK、exit=0（`qa119_q1_unittest.txt`）。
- 覆盖面逐条核实（对照派单清单）：
  - 冻结不调用 starter/killer/**进程探测**：`test_frozen_never_starts_b_family` 用**抛异常探针**验证 5 轮（远超 RECOVER_NEED）零调用，并断言 `consec_ok=5`、`last_done` 照常更新——断言实、不空转；
  - 解冻达标只拉起一次：`test_unfrozen_starts_once_after_recover` 先验证阈值前不拉起、再断言 `len(starter.calls)==1`；
  - `start_new_session`：`test_start_b_family_uses_new_session` 捕获 Popen kwargs，断言 `start_new_session is True` 且 `assertNotIn("creationflags")`；
  - `killpg(getpgid(pid), SIGTERM)`：`test_kill_b_family_uses_killpg` 断言 `pgid=9123`、`sig=SIGTERM`；
  - env→file→默认 true + 缺文件/坏 JSON fail-closed：4 个 TestResolveFreeze 用例齐。
- **Caveat-1（断言空转识别）**：`test_linux_has_no_create_new_process_group` 在 Linux 上**恒真**（POSIX `subprocess` 模块本就无 `CREATE_NEW_PROCESS_GROUP` 属性，无论脚本写什么都不影响结果），属空转断言；但其保护目标（Linux 不用 creationflags）已被 `test_start_b_family_uses_new_session` 的 `assertNotIn("creationflags")` 实质覆盖，风险不成立。建议改造，不阻塞。
- **Caveat-2**：`b_process_running` 的 `PermissionError→True` 分支无单测（语义为"他人进程按存活处理"，保守方向，静态可读）。
- 另：stall-kill 路径无单测——归 Q-5 点名项②处理。

### Q-2 冻结态实跑 —— ✅ PASS
全部数字为本会话实测（§一表格），非交付件引用。复跑命令与证据：
```
pgrep -af "[d]e024_family_b\.py"    → NO_B_FAMILY_PROC          （q2_pgrep_before.txt）
.venv/bin/python -u scripts/de065_baostock_monitor.py --once   → exit=0（q2_exit.txt / q2_once_stdout.txt）
pgrep -af "[d]e024_family_b\.py"    → NO_B_FAMILY_PROC_AFTER    （q2_pgrep_after.txt）
cat data/de065/monitor_state.json   → q2_state_after.json
tail -c +50504 .../baostock_monitor.log → 冻结声明恰 1 条（q2_log_delta.txt）
```
冻结判定来源实测：真实 `freeze_state.json` = `{"frozen": true, "reason": "DS-DE-090", "since": "2026-11-19"}`（`q2_freeze_state.txt`），state 中 `freeze_source=file` 与之一致。

### Q-3 冻结判定独立复算 —— ✅ PASS
- 独立 oracle（本会话自写 `qa119_q3_freeze_oracle.py`，21+1 场景，每例子进程注入 env + 临时 FREEZE 路径，独立手写期望值）：**22/22 PASS、exit=0**（`qa119_q3_freeze_oracle.json` / `qa119_q3_run.log`）。覆盖：
  - 缺文件 / 坏 JSON / 空文件 → `(True, default)`；
  - `frozen` 非 bool 六种类型攻击（`"true"`/`"false"`/`1`/`0`/`null`/缺键）→ 全部 fail-closed 回 default 冻结；
  - 文件合法 true/false 各自生效（source=file）；
  - env 合法值（0/1/true/false/yes/off）覆盖 file（source=env）；
  - env 非法值（`2`/`junk`/`abc`/空串）回落 file，file 再缺省回 default；
  - `env=0` + 缺文件 → 解冻（`(False, env)`），即解冻唯一合法通道验证成立。
- **全仓搜索无自动解冻路径**：`freeze_state` / `DE065_B_FAMILY_FROZEN` 全仓唯一业务引用为监控脚本自身，且对 FREEZE 文件**只有读**（`open(FREEZE, encoding="utf-8")`，scripts/de065_baostock_monitor.py:106），无任何写模式；探测结果不参与冻结判定（resolve_freeze 不接受探测入参）。**判：无自动解冻**。
- **unit 无 env 覆盖**：`fusiontrader-de065-bmonitor.service` 仅 `Environment=PYTHONUNBUFFERED=1`；`scripts/systemd/` 全目录 grep 无 `DE065_B_FAMILY_FROZEN`（`qa119_q3_autounfreeze_scan.txt`）。

### Q-4 进程控制静态审查 —— ✅ PASS（附实测）
- **实测实验**（`qa119_q4_pgid_experiment.py`，用 `/bin/sleep` 替代 B_SCRIPT，不触碰真实 B 族）：`start_new_session=True` 下子进程 `pgid==pid`（新会话首进程）、监控父进程 `pgid` 与子不同组、`killpg(子 pgid, SIGTERM)` 后子进程 returncode=-15 被杀、**父监控存活**——ALL PASS。证明 killpg 不会误杀监控自身。
- **配对审查**：`start_b_family()` POSIX 分支 `start_new_session=True`（scripts/de065_baostock_monitor.py:187）与 `kill_b_family()` POSIX 分支 `os.killpg(os.getpgid(pid), signal.SIGTERM)`（:203）配对正确；starter 建立的会话组正是 killer 的目标组。pid 已死时 `os.getpgid` 抛 ProcessLookupError，被 `except Exception: pass` 吞掉，不崩。
- **Windows 分支原样保留**：`creationflags=subprocess.CREATE_NEW_PROCESS_GROUP` 仅在 `os.name=="nt"` 分支解析（:184-185）；PowerShell 检活/Stop-Process 原样保留（:160-167、:197-201）。Linux 上永不解析 → AttributeError 根因消除（Q-2 实跑亦证）。
- **`b_process_running`**：`os.kill(pid, 0)` 语义为权限探测零信号；`if not pid` 挡住 pid=0（否则 killpg 语义误伤全组）；`ProcessLookupError→False`、`PermissionError→True`（他人进程按存活，防重复拉起，保守方向）。pid 复用理论风险 → Q-8② 裁决。
- 未真跑解冻分支（铁边界遵守）。

### Q-5 行为等价性 —— ✅ PASS（两个点名项均判可接受）
对照物：`git show HEAD:scripts/de065_baostock_monitor.py`（295 行，存 `qa119_q5_head_original.py`）vs 工作树（370 行）；diff `+189/−114`（`qa119_q5_diff_stat.txt`，与派单 §零 一致）。
逐段对照结果：`probe_once`/consec 计数/异常标记/恢复判定/`read_b_done`/完成判定与 notice 内容/B 族启动/停滞 kill/自退检测/`last_done_prev`+save 时序——**逻辑逐行等价**，仅依赖注入（probe/running_probe/starter/killer 形参化）。state 初始 dict 新增 `frozen/freeze_reason/freeze_source` 与 `mode` 分流，属 R-2 预期新增。

**点名项①（完成确认位移）——确认存在，判可接受**：
- 原版：完成轮写 notice 后 `save_state(st); time.sleep(INTERVAL); continue`（HEAD :250-251），`continue` 跳过循环底 `if args.once: break`（:289）→ **原版 `--once` 在完成轮会睡 6 分钟再跑第二轮**，进 completed 分支打「🏁 100% 完成确认」后 break；
- 新版：完成轮 `return False`（:274），main 的 `if args.once: break`（:364-365）立即生效 → **`--once` 在完成轮即退出，完成确认轮缺失**；且 `st` 不跨进程持久（main 每次重建 `completed=False`，原版亦然），第二次 `--once` 只会重写 notice，**`--once` 模式永远打不出确认行**；
- 判定：①守护模式（unit ExecStart 无 `--once`，生产形态）行为**不变**：下一轮 run_round 返回 True 正常退出；②完成通知文件（DS-DE-046 交接物）在完成首轮即写出，语义完整；③当前冻结部署下完成路径不可达（`last_done=305840` ≪ 346800）。**可接受**，无需返修；若未来需 `--once` 验证 100% 场景，以守护模式跑一轮即可。

**点名项②（stall-kill 无单测）——确认存在，判有条件接受**：
- 12 个单测无一覆盖 stall-kill 分支（新版 :293-308，与 HEAD :264-279 逐行等价：`stall_rounds>=2 且 consec_fail>=3 → killer(b_pid)`）；
- 冻结期该分支不可达（frozen 提前 return，不探进程不 kill）；
- 条件：**解冻恢复 B 族运行前补一条 stall-kill 单测**（mock running_probe=True + done 零增长 + consec_fail 达标，断言 killer 恰调用一次）。不阻塞本单。

### Q-6 边界与零副作用 —— ✅ PASS
- `git diff --stat HEAD`：已跟踪改动仅 `scripts/de065_baostock_monitor.py`（+189/−114）+ 交付件 md（+4）。工作树其余 M/?? 文件（`00-任务闭环索引.md`、`交付-DS-DE-209*.md`、`scripts/dsde211/`、sina unit/timer、`zcode_session_cleanup.sh`、QA-118/QA-119 报告）为**并行会话产物**，非本单改动面（会话开始快照中 DE-209 交付件已存在，索引改动属 PM 主表权限，未触碰）。
- `tests/test_de065_freeze_guard.py` 新增，单测文件即本复核对象。
- unit / `monitor_tasks.py` / `config/monitor_tasks.yaml` / `de024_family_b.py` / `de065_manual_recover.py`：均为已跟踪文件且**不在 diff 中** → 未改。de152 判据未改（见 Q-7）。
- 脚本无 sqlite 引用（grep 仅命中注释红线声明）；文件写点仅 LOG(a)/STATE(w)/NOTICE(w) 三处，全在 `data/de065/`；`B_TASKLOG` append 仅存在于 `start_b_family()` 内，冻结态不可达。
- 指纹对照：两库 + freeze_state + `data/de024/` 两文件跑前后 mtime+size **零变化**（见 §一）。
- 调度面：`crontab -l` = no crontab for kelvin；`scripts/systemd/` 全目录仅 de065-bmonitor unit 引用监控脚本，**无任何 unit/timer 直拉 `de024_family_b.py`**；`config/monitor_tasks.yaml` 对 de065 仅作 `enable_only` 心跳监测（只读 systemd 查询，不拉起）。
- `de065_manual_recover.py`：PYEXE 硬编码 `C:\Users\Administrator\...python.exe`（:6），Linux 上 subprocess 必抛 FileNotFoundError → **在 Linux 不可执行、不在任何调度中**；且它只启动受冻结闸保护的监控脚本、**从不直接拉起 B 族**（详见 Q-8③）。

### Q-7 恢复顺序与 de152 —— ✅ PASS
- 判据原文（`scripts/monitor_tasks.py:286-292`，`SystemdUnitHeartbeatChecker` enable_only 分支）：`is-enabled=enabled` → `info "已设自启（enable-only，设计不常驻）"`；否则 `warning "未设自启"`。与交付 §恢复顺序（enable 不 start → is-enabled=enabled → de152 回 info）**逐字吻合**。
- unit 实况（只读查询）：`is-enabled=disabled`、`is-active=inactive` —— enable 前预期状态，此时 de152 对该单报 warning「未设自启」属**设计内信号**，非故障；enable 后转 info。**未弱化任何告警**。
- 交付件未建议改 de152 判据；`monitor_tasks.py`/`config/monitor_tasks.yaml` 不在 diff 中，客观证实未改。

### Q-8 三遗留裁决 —— 逐条裁决（无含糊）

| # | 遗留 | 裁决 | 理由与残留风险 |
|---|---|---|---|
| ① | 冻结判定仅进程启动时解析一次（env 无法热改；改 freeze_state.json 后需重启 unit 生效） | **接受** | monitor 为常驻守护，resolve_freeze 仅在 main() 调用一次（:326）；unit 为 enable-only 极少重启；启动日志声明冻结来源、state 持久化 `freeze_source` 可追溯，配置漂移可发现。残留风险：运维改文件后误以为立即生效——交付件已写明需重启，风险低。派单未要求热加载，不发明新需求。 |
| ② | `os.kill(pid,0)` pid 复用理论误判 | **有条件接受** | 冻结态不调用该函数（提前 return），当前部署无暴露面。解冻后的风险方向有二：a) 复用 pid 被判"存活"→ 抑制重启（保守，无重复拉起）；b) 更尖锐者：stall-kill 对复用 pid `killpg` 可能误杀同 uid 无关进程组（概率 = B 族死亡 + pid 恰被复用 + 停滞条件同时成立，低但非零）。**条件：解冻恢复运行前，kill 前核对 `/proc/<pid>/cmdline` 含 `de024_family_b.py`**（原 Windows 实现同类缺陷，非本次引入；列入非阻塞建议 2，PM 决定是否另立单）。 |
| ③ | `de065_manual_recover.py` 不受冻结闸约束 | **接受（附事实更正：实际风险低于交付自述）** | 本会话独立核实：manual_recover 从不直接启动 `de024_family_b.py`，其唯一执行对象是**受冻结闸保护的监控脚本**（:8、:23、:39 均指向 de065_baostock_monitor.py）；PYEXE 硬编码 Windows 路径 → Linux 上不可执行、不在任何调度。因此**经它的 B 族启动路径实际必过冻结闸**，交付件"不受冻结闸约束"的表述偏保守。残留风险：仅 Windows 环境手动触发的理论面，且仍过闸。不另立单亦可，PM 可选择在交付件补一句事实更正（R7 追加，非打回项）。 |

---

## 三、抽查声明（数据/指标/口径）

本单复核对象为**监控守护脚本缺陷修复**，不涉数据清洗/填充/入库、不涉指标计算（代码审查证实：无 `src/indicators/` 引用、无 sqlite 连接、零写库实测）——三项抽查（≥20 条数据 / ≥5 个指标 / ≥3 条落库口径）**不适用**，以 Q-2/Q-6 的零写库指纹对照替代。此为范围判定，非免检。

---

## 四、红线与约束独立复核（R1–R12 + R11.1，共 13 条；C1–C8）

**红线**（以 `01-红线与约束.md` 为唯一源）：

| 红线 | 判定 | 依据 |
|---|---|---|
| R1 数据不得造数 | ✅ 通过 | 不涉数据生产；监控只读 `progress_b.json`；零写库指纹实测 |
| R2 滑点显式建模 | ➖ 不适用 | 无回测 |
| R3 策略线不跳步 | ➖ 不适用 | 系统线单 |
| R4 指标不得双写 | ✅ 通过 | 无指标计算；无 `indicators/` 引用，无双管线问题 |
| R5 口径对齐校验 | ➖ 不适用 | 无落库 |
| R6 预注册/试验次数 | ➖ 不适用 | 非因子/参数验证 |
| R7 未提交=未交付 | ✅ 通过（方向） | 代码+测试在工作树、未 `git add`，本复核以工作树为对象（派单 §二 明示）；无自述充数，全部实测 |
| R8 计划字段开仓前写入 | ➖ 不适用 | 无交易 |
| R9 IS 分解含未成交 | ➖ 不适用 | 无 IS |
| R10 模拟盘正式模块 | ➖ 不适用 | 无模拟盘 |
| R11 复核纪律 | ✅ 通过 | 本报告测试/质量会话独立产出；mtime 晚于复核单 15:22:08；证据可复跑；并行同名报告异常已记录处置（§六） |
| R11.1 索引同步 | ✅ 不涉违反 | 索引主表归 PM；本人仅文末追加变更记录，不触主表 |
| R12 策略线禁 DS 前缀 | ✅ 通过 | 本单为系统线（协调线），`DS-QA-119`/`DS-DEV-022` 用 DS 前缀**正确**；无策略线混用 |

**约束 C1–C8**：

| 约束 | 判定 | 依据 |
|---|---|---|
| C1 技术栈固定 | ✅ 符合 | 纯 Python stdlib（unittest/subprocess/signal），无新组件 |
| C2 存储口径统一 | ✅ 符合 | 未引入新存储；SQLite 未触碰（指纹实测） |
| C3 指标层独立 | ➖ 不适用 | 不涉指标 |
| C4 可见性分层 | ✅ 符合 | 后台监控工具，结论不阻断前台；不涉自动下单 |
| C5 IS 早于实盘 | ➖ 不适用 | |
| C6 迭代上限 | ➖ 不适用 | |
| C7 批次与口径标签 | ✅ 符合 | 日志显式声明冻结状态与来源（file/env/default），解冻路径有显式告警，无静默失效 |
| C8 规范外依赖 | ✅ 符合 | 未装包；单测用 stdlib unittest（.venv 无 pytest，pytest 亦可收集，交付遗留 4 属事实） |

**一票否决项核对**：R1 ✅ / R4 ✅ —— 无触碰。

---

## 五、打回项与非阻塞建议

**打回项**：无。

**非阻塞建议**（PM 决定是否另立单/并入后续提交）：
1. 解冻恢复 B 族运行前补 stall-kill 单测（Q-5② 条件）。
2. 解冻运行期间 `kill_b_family` 前核对 `/proc/<pid>/cmdline` 防 pid 复用误杀（Q-8② 条件）。
3. `test_linux_has_no_create_new_process_group` 在 Linux 恒真（空转断言），建议改为源码级断言或并入 `test_start_b_family_uses_new_session`（Q-1 Caveat-1）。

---

## 六、过程异常记录（独立性审计用）

1. **并行会话污染证据目录**：本会话 15:46 建立证据目录时，发现 `data/dsqa119/` 内已有 7 个非本会话产出的文件（q1/q2/q3/q5/q6 前缀，mtime 15:39–15:46，内容为单测输出/state 快照/冻结矩阵/diff patch/库指纹——与本单任务同构），且**隔离期间仍持续新增**（15:46 出现 q5/q6 两个新文件）。已全部隔离至 `data/dsqa119/_foreign_preexisting/`（含 QUARANTINE_NOTE.txt），**未采信、未引用**。
2. **同名复核报告**：`流转/复核报告-DS-QA-119-DS-DEV-022-de065冻结闸-测试质量.md` 由并行会话于 15:52:37 写入（会话开始时不存在）。按启动词同名报告处置规则：副本留隔离区，本文件覆盖式重写为本会话报告。**建议 PM 核实并行会话状态，避免同一单双写**（本单承接角色以用户会话正文提示词指定的本会话为准）。
3. 本会话全程遵守铁边界：未解冻真实配置、未启停 unit、未启动 B 族、未写生产库、未改代码/测试/unit/交付件/索引主表；索引仅文末追加变更记录。

---

## 七、证据清单（`data/dsqa119/main_session/`，均可复跑）

| 文件 | 内容 |
|---|---|
| `qa119_q1_unittest.txt` | 单测重跑全输出（12/12 OK，EXIT=0） |
| `qa119_q2_pgrep_before/after.txt` | B 族进程前后均无 |
| `qa119_q2_freeze_state.txt` | 真实冻结配置（frozen=true/DS-DE-090） |
| `qa119_q2_state_before/after.json` | `--once` 跑前/跑后 monitor_state 快照 |
| `qa119_q2_once_stdout.txt` / `qa119_q2_exit.txt` | 实跑输出与 exit=0 |
| `qa119_q2_logsize_before/after.txt` / `qa119_q2_log_delta.txt` | 日志增量恰 1 条冻结声明 |
| `qa119_q3_freeze_oracle.py` / `.json` / `qa119_q3_run.log` | 22 场景独立冻结判定矩阵 22/22 PASS |
| `qa119_q3_autounfreeze_scan.txt` | 全仓冻结状态引用扫描（只读）+ unit 无 env 注入 |
| `qa119_q4_pgid_experiment.py` / `qa119_q4_pgid_run.log` | 进程组安全实验 ALL PASS |
| `qa119_q5_head_original.py` / `qa119_q5_diff.patch` / `qa119_q5_diff_stat.txt` | HEAD 原版 + diff（+189/−114） |
| `qa119_q6_fingerprint_before/after.txt` | 零写库指纹对照（唯一差异=监控日志自身增长） |
| `qa119_q6_boundary_scan.txt` | 改动面/写点/DB 引用扫描 |
| `qa119_q7_de152_and_unit_state.txt` | de152 判据原文 + unit disabled/inactive 实况 |
| `_foreign_preexisting/`（隔离区） | 并行会话产物 9 项 + 隔离说明，未采信 |

复跑入口（三条主命令）：
```bash
.venv/bin/python -m unittest tests.test_de065_freeze_guard -v
.venv/bin/python data/dsqa119/main_session/qa119_q3_freeze_oracle.py
.venv/bin/python data/dsqa119/main_session/qa119_q4_pgid_experiment.py
```

---

*产出会话：测试/质量（独立会话）· DS-QA-119 · 2026-11-26*
