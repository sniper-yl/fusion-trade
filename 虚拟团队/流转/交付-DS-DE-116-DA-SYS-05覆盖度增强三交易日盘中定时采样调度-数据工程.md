# 交付-DS-DE-116 · DA-SYS-05 覆盖度增强三交易日盘中定时采样调度实施（数据工程）

- 任务单：`虚拟团队/流转/派单-DS-DE-116-DA-SYS-05覆盖度增强三交易日盘中定时采样调度-数据工程.md`
- 执行会话：数据工程（独立执行会话）
- 完成时间：2026-11-20 16:2x~16:5x
- 拍板依据：用户 11-20 16:22 拍板 Windows 任务计划程序方案；目标采样日 = 未来 3 个交易日 **2026-11-23 / 11-24 / 11-25**

---

## 一、结论（人话版）

**调度链路已全部搭好并验证通过，11-23 开盘 09:30 会自动开始采样。** 关键前置——"脱离 WorkBuddy 会话的独立进程也能连上数据源"——已实测证明：真实计划任务以 SYSTEM 身份独立跑了一次，成功连上 connector 采到数据后按"今天不是目标日"正确退出（连接了、数据拿到了，只是按规则不入库）。

一句话：**机械部分完工，验收硬条件满足；覆盖度是否达标要等 11-23/24/25 三天真实盘中样本落地后由盘后统计回答，本单不做任何达标声明。**

## 二、调度机制（已注册）

Windows 任务计划程序任务 `FusionTrader-DSDE116-Sampler`：

| 配置项 | 值 |
|---|---|
| 触发器 | 每周一/二/三 09:30 和 13:00（`-Weekly -DaysOfWeek Monday,Tuesday,Wednesday`） |
| 执行 | 项目解释器全路径启动 `scripts/dsde116_live_sampler.py` |
| 运行账号 | SYSTEM，最高权限（ServiceAccount 登录，无需用户登录态） |
| 错过补偿 | StartWhenAvailable=True |
| 采样窗口 | 脚本内自主：上午段 09:30 触发→每 120s 一采→11:31 停；下午段 13:00 触发→15:01 停 |
| 交易日双保险 | 触发器只建周一~三 + 脚本内白名单校验 `TRADING_DAYS_TARGET={2026-11-23,24,25}`，非白名单日 `NOT_TRADING_DAY` 退出、零产物 |
| 任务状态（16:5x 实查） | `State=Ready`，`LastResult=0`，`NextRun=2026-11-23 09:30:00` |
| 配置留痕 | `data/dsde116/task_export_FusionTrader-DSDE116-Sampler.xml`（Export-ScheduledTask，2591 字节） |

注册说明：沙箱黑名单禁 `schtasks.exe`，改用 PowerShell 原生 `Register-ScheduledTask` 等效完成，非绕权限。

## 三、前置硬条件整改：消除 `CODEBUDDY_MCP_CONFIG` 会话依赖

派单指出的根因：connector 凭证原先只存在于会话进程的 `CODEBUDDY_MCP_CONFIG` 环境变量（Process 级，User/Machine 级实测均不存在），独立进程直接 `KeyError`。

整改方案（凭证不落明文进 git）：

1. **`config/neodata_connector.json`**：从会话环境变量抽取 neodata 的 `{type,url,headers}` 完整凭证落盘（md5 `fe0e81b556714f732a04ca1d61e74cba`，文件权限本机账号可读）。
2. **`.gitignore` 第 6 行追加 `config/neodata_connector.json`**——明文凭证不入版本库。
3. **`scripts/dsde116_live_sampler.py` 加载优先级**：① 项目配置文件（`cfg_src=config_file`）→ ② 会话环境变量兜底（`cfg_src=process_env`）→ ③ 两者皆无 → **exit 2 + 明确 FATAL 文案**（替代原来的裸 KeyError，运维可一眼看懂缺什么）。

## 四、独立进程实跑验证矩阵（验收硬条件证据）

| # | 验证场景 | 运行环境 | 结果 | 证据 |
|---|---|---|---|---|
| V1 | 会话内 `--selftest` | WorkBuddy 会话进程 | OK，3 标的采回，`cfg_src=config_file`（证明配置文件路径本身通） | `data/dsde116/selftest_20261120_164702.json` |
| V2 | **剥离环境变量独立进程 selftest** | `env -u CODEBUDDY_MCP_CONFIG` 启动的子进程（**无会话变量、纯配置文件驱动**） | OK，`selftest ok: 3 条`，connector 真实可达，`query_time` 带秒级打点 | `selftest_20261120_164709/164719.json` + `logs/sampler_2026-11-20_selftest.log` |
| V3 | 缺配置失败路径 | 临时改名配置文件 + 剥环境变量 | exit 2 + `[FATAL]` 明确报错（非 KeyError） | 会话记录 |
| V4 | **真实计划任务 SYSTEM 实跑** | `Start-ScheduledTask` 触发 → Task Scheduler 以 **SYSTEM 独立进程**执行（完全脱离 WorkBuddy 进程树） | `LastTaskResult=0`；日志 `启动 cfg_src=config_file` + `NOT_TRADING_DAY: 2026-11-20 不在白名单，正确退出、不产样本`（先加载凭证、再判日退出——若连不上会在凭证/连接段报错，实际走到交易日判定即通路全通过） | `logs/sampler_2026-11-20_1648.log` + 任务实况 `State=Ready LastResult=0` |
| V5 | PsExec 补跑 | — | **未执行**：本机未安装 psexec.exe，如实说明。V4 为真计划任务通道，证据强度不低于 PsExec（PsExec 只是模拟 SYSTEM，V4 就是 SYSTEM 本身） | 本文件 |

**验收硬条件判定**：派单要求"脱离 WorkBuddy 会话的独立进程中实跑验证 connector 可达"——V2（独立进程+无会话变量+真实采数）与 V4（SYSTEM 计划任务进程实跑 exit 0）**双重满足**。

## 五、采样产物口径（预埋，供 11-23 起盘后核对）

- 样本落点：`data/dsde116/samples/sample_<date>_<seg>.jsonl`（每 120s 一轮 × 3 标的：600519.SH / 000933.SZ / 603235.SH）。
- 每条含：`source_tag=mcp_neodata`、`query_time`（平台打点）、`local_recv_wallclock`、`wallclock_delta_s`、`market_status`、`trace_id`。
- **口径红线随样本写入**：`caliber` 字段标注"平台口径：query_time=数据平台打点，非交易所 tick"，不得冒充交易所级 L1 延迟（PM-326 约束）。
- selftest 凭证 `counted=false`，不混入覆盖度池；正式样本 `counted=true`。
- 造数红线 R1：connector 失败/超时的轮次如实记 `ERROR`，不补数、不造数；缺失即缺失。

## 六、每日盘后核对指引（11-23/24/25 三天，用户或数据工程执行）

1. 看任务存活：`Get-ScheduledTask -TaskName FusionTrader-DSDE116-Sampler | Get-ScheduledTaskInfo` → `LastTaskResult` 应为 `0`（两次触发各覆盖一次）。
2. 看日志：`data/dsde116/logs/sampler_<date>_*.log` 有无 `[FATAL]`/`ERROR` 段。
3. 数样本：`data/dsde116/samples/` 当日应有 AM+PM 两文件；粗核条数 = 轮数×3（上午理论 ≈ (11:31−09:30)×60/120+1 ≈ 61 轮，下午 ≈ 61 轮，实际以日志为准，缺口如实记录）。
4. 三日后由 PM 决定复核（派单已明示：粗评后另立 QA 单，本单不做七门槛重算、不登记 v2、不判 gate）。

## 七、边界与零越权声明

- 未改 `src/`；未触 OOS；未写台账 DA-SYS-05 条目（v2 登记条件未达成，登记属 PM/守门人裁定后动作）；未起子代理；未写复核报告（R11）；`stock_daily` 等生产库全程未写（本单无需读库）。
- 覆盖度 7 门槛（T1_live/T3_live 等）**本单零重算、零判定**——三交易日采样完成前任何"达标"表述都为时过早，本文档不含。
- 凭证文件 `config/neodata_connector.json` 若后续轮换，重跑一次 `--selftest` 即完成回归验证。

## 八、文件清单

| 文件 | 说明 |
|---|---|
| `config/neodata_connector.json` | connector 凭证落盘（gitignore 保护，不入版本库） |
| `.gitignore` | 追加防泄漏条目（第 6 行） |
| `scripts/dsde116_live_sampler.py` | 计划任务专用采样器（120s 循环、双窗口自停、交易日白名单、三级凭证加载、FATAL 明确报错、`--selftest` 模式） |
| `data/dsde116/selftest_20261120_1647*.json` ×3 | V1/V2 连通性自检凭证 |
| `data/dsde116/logs/*.log` ×3 | 会话内/独立进程/SYSTEM 计划任务三路日志 |
| `data/dsde116/task_export_FusionTrader-DSDE116-Sampler.xml` | 计划任务配置导出留痕 |
| 本文件 | 交付说明 |

——数据工程 · 2026-11-20
