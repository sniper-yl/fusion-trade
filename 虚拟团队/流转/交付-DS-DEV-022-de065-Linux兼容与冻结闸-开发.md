# 交付：DS-DEV-022 · de065-bmonitor Linux 兼容 + 冻结闸（只探测不续跑）

> 单号：DS-DEV-022（索引 #441，台账回合 PM-621）　线别：系统线（协调线，PM 结案）
> 交付会话：开发　交付时间：2026-11-26 15:2x

## 【交付】

**任务对应**：DS-DEV-022 —— `scripts/de065_baostock_monitor.py` 去掉 Windows 专属进程控制（`CREATE_NEW_PROCESS_GROUP` / PowerShell），加 monitor-only 冻结闸（默认冻结、只探测不拉起 B 族）。

**线别**：系统线

**改了什么**（git 改动文件清单，未 `git add`）：

| 文件 | 类型 | 说明 |
|---|---|---|
| `scripts/de065_baostock_monitor.py` | M（+189/−114） | R-1 跨平台进程控制；R-2 冻结闸；单轮逻辑抽为 `run_round()`（行为不变，便于注入单测） |
| `tests/test_de065_freeze_guard.py` | 新增（未跟踪） | 12 个单测（冻结不拉起 / 解冻拉起 / POSIX 进程组 / 冻结判定优先级） |
| `data/de065/freeze_state.json` | 新增（data/ 不入 git） | `{"frozen": true, "reason": "DS-DE-090", "since": "2026-11-19"}` |

具体改动：

1. **R-1 跨平台进程控制**
   - `start_b_family()`：POSIX → `start_new_session=True`；Windows → 保留 `creationflags=CREATE_NEW_PROCESS_GROUP`（`os.name == "nt"` 分支）。
   - `kill_b_family(pid)`：POSIX → `os.killpg(os.getpgid(pid), signal.SIGTERM)`；Windows → 保留 PowerShell `Stop-Process`。
   - `b_process_running(pid)`：原实现只走 PowerShell（Linux 上恒返回 False，解冻后会误判“未运行”而重复拉起）。改为 POSIX `os.kill(pid, 0)`（`ProcessLookupError→False`、`PermissionError→True`），Windows 保留原分支。这是派单 §二 R-1「其它 Windows 假设一并排查」的 powershell 调用点，属必要修复。
2. **R-2 冻结闸**
   - 新增 `resolve_freeze()`：优先级 `env DE065_B_FAMILY_FROZEN` → `data/de065/freeze_state.json` → 默认 **true**；文件缺失/JSON 损坏一律 fail-closed 按冻结处理。
   - 冻结时 `run_round()` 在完成判定后直接返回：**不探测 B 族进程、不调用 starter/killer**；探测、`consec_*`、`last_done`、状态快照照常更新。
   - `monitor_state.json` 首轮即含 `frozen: true`、`mode: "monitor-only"`（附 `freeze_reason` / `freeze_source` 便于追溯）；未冻结时 `mode: "probe"`。
   - 启动日志只记一条冻结声明（后续不刷屏）：`B 族已冻结（DS-DE-090），monitor-only：只探测不续跑（来源=file）`；未冻结时记一条解冻来源告警。
   - 解冻只认显式配置；探测结果不参与解冻。
3. **无其它改动**：未改 unit、`monitor_tasks.yaml`、de152/de024/dsde155/dsde116 任何文件；未装包。

**怎么验收**：

```bash
# 1) systemd unit 校验
systemd-analyze verify scripts/systemd/fusiontrader-de065-bmonitor.service

# 2) 冻结态单轮实跑（exit 0，无 AttributeError；不产生 B 族子进程）
pgrep -af "[d]e024_family_b\.py"          # 期望空
.venv/bin/python -u scripts/de065_baostock_monitor.py --once; echo exit=$?
pgrep -af "[d]e024_family_b\.py"          # 期望仍空
cat data/de065/monitor_state.json         # 期望 frozen=true / mode=monitor-only

# 3) 单测
.venv/bin/python -m unittest tests.test_de065_freeze_guard -v
```

**自查结果**（全部实跑，输出见下）：

| # | 门槛 | 结果 |
|---|---|---|
| 1 | `systemd-analyze verify` | ✅ `verify_exit=0` |
| 2 | `--once` 在 Linux exit 0、无 AttributeError | ✅ `exit=0`，日志 `login success! / logout success!`（正是原崩溃分支，现正常走完） |
| 3 | 冻结时状态/日志显示 monitor-only、B 族子进程=0 | ✅ `frozen=true, mode=monitor-only`；前后 `pgrep -f de024_family_b.py` 均为空 |
| 4 | 单测 ≥3 全过、原功能不回归 | ✅ 12/12 OK；探测结果、`consec_ok=1`、`last_done=305840`、进度 88.19% 正常 |
| 5 | `git diff` 仅脚本 + 新增测试 | ✅ 见下（我名下仅这 2 个代码文件；工作树其余脏文件是并行会话的，未触碰） |
| 6 | 零写库、未启动 B 族、未改 de024 数据 | ✅ 未连任何 DB；B 族子进程 0；data/de024 未写 |

实测证据：

```
$ systemd-analyze verify scripts/systemd/fusiontrader-de065-bmonitor.service
verify_exit=0

$ pgrep -af "[d]e024_family_b\.py" || echo no_b_family_proc
no_b_family_proc

$ .venv/bin/python -u scripts/de065_baostock_monitor.py --once; echo exit=$?
[2026-11-26T15:17:06+08:00] DS-DE-065 监控启动：interval=360s fail_mark=3 recover_need=2 total_jobs=346800
[2026-11-26T15:17:06+08:00] B 族已冻结（DS-DE-090），monitor-only：只探测不续跑（来源=file）
[2026-11-26T15:17:07+08:00] 启动时 B 族进度：done=305840/346800 (88.19%)
login success!
logout success!
exit=0
$ pgrep -af "[d]e024_family_b\.py" || echo no_b_family_proc_after
no_b_family_proc_after

$ cat data/de065/monitor_state.json
{ "mode": "monitor-only", "frozen": true, "freeze_reason": "DS-DE-090", "freeze_source": "file",
  "consec_ok": 1, "b_pid": null, "b_restarts": 0,
  "last_probe_detail": "ok pubDate=2025-03-29", "last_done": 305840, ... }

$ .venv/bin/python -m unittest tests.test_de065_freeze_guard -v
test_frozen_never_starts_b_family ... ok
test_frozen_still_records_failures ... ok
test_b_process_running_posix ... ok
test_kill_b_family_uses_killpg ... ok
test_linux_has_no_create_new_process_group ... ok
test_start_b_family_uses_new_session ... ok
test_default_frozen_when_nothing ... ok
test_env_overrides_file ... ok
test_file_unfrozen ... ok
test_malformed_file_fails_closed ... ok
test_unfrozen_probe_fail_never_starts ... ok
test_unfrozen_starts_once_after_recover ... ok
Ran 12 tests in 0.010s
OK
```

**数据口径声明**：本轮**未动**任何数据清洗/填充/入库逻辑，未连接生产库。`--once` 仅写该监控自身留痕（`data/de065/monitor_state.json` 快照、`baostock_monitor.log` 追加），不写 `fusiontrader.db` / `store_sys_margin.db` / `data/de024/`。

**指标来源声明**：本轮**未动**任何指标计算（MA20/ATR%/量比/涨幅等），不涉及 `src/indicators/`，无双管线同步问题。

**未成交/未执行记录**：本单为监控脚本缺陷修复，不涉及信号/回测/下单，本项不适用；亦未启动任何 B 族抓取任务。

**遗留/风险**：

1. **冻结判定只在进程启动时解析一次**（env 无法热改；改 `freeze_state.json` 后需重启 unit 生效）。派单未要求热加载，如需热加载请另立单。
2. `b_process_running()` POSIX 用 `os.kill(pid, 0)` 仅判 pid 存活，理论存在 pid 复用误判（原 Windows 实现同样只看 pid）。冻结态不调用；如解冻后启停频繁再考虑核对 cmdline。
3. `scripts/de065_manual_recover.py`（Windows 硬编码路径的手动工具）**未改**、也不受冻结闸约束——它是用户显式手动触发路径，不在本单边界。若 PM 认为也需加冻结闸，请另立单。
4. 单测用 stdlib `unittest` 编写：本机 `.venv` 无 pytest，派单禁止装包；pytest 可直接收集 `unittest.TestCase`，后续 QA 用 pytest 跑同样可执行。
5. 工作树中 `scripts/dsde206_*.py` 等脏文件为并行会话产物，非本单改动；我未 `git add`、未提交。

## 恢复顺序（交 PM/用户执行，本单不执行）

1. 本单交付 + R11 复核 PASS 后：`sudo systemctl enable fusiontrader-de065-bmonitor.service`（**不 start**，保持 enable-only）；
2. `systemctl is-enabled` = `enabled` → de152 的 `enable_only` 判据回 info；
3. 如需运行探测：`sudo systemctl start` 手动起一次（monitor-only，冻结态安全，只探测不拉起 B 族）。
4. **不解冻 B 族、不启动 de024**；B 族是否续跑另由用户/PM 决策（解冻方式：env `DE065_B_FAMILY_FROZEN=0`，或改 `data/de065/freeze_state.json` 的 `frozen=false` 后重启 unit，日志会留痕）。
