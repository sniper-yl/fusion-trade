# 交付-DS-DEV-018-开发.md

> 监控迁移 Ubuntu：monitor_tasks.py 心跳 PowerShell→systemd + 配置路径/unit 名 + 新增 de152 单元

---

【交付】
任务对应：DS-DEV-018（监控迁移 Ubuntu；原派单文案误编码 DS-DE-152，PM 已纠正为 DS-DEV-018）
线别：系统线
改了什么：
- `scripts/monitor_tasks.py`：`ScheduledTaskHeartbeatChecker`（PowerShell `Get-ScheduledTaskInfo`）→ 重写为 `SystemdUnitHeartbeatChecker`（systemd），CHECKERS 注册表类型名 `scheduled_task_heartbeat`→`systemd_unit_heartbeat`；模块 docstring R-1 段同步更新
- `config/monitor_tasks.yaml`：心跳任务改名 + 任务清单 Windows 任务名→systemd unit 名（7 个，按 kind 分流）；磁盘 paths `D:/.../data`/`C:/` → `data`/`/`；db_paths `D:/.../fusiontrader.db` → `data/fusiontrader.db`
- `scripts/systemd/install_all_units.sh`：新增 MONITOR_SERVICE/MONITOR_TIMER 数组并入 ALL_UNITS；安装段对 monitor timer `enable --now`；uninstall 段停 monitor；文件头注释更新
- **新增** `scripts/systemd/fusiontrader-de152-monitor.service`（oneshot，跑 `monitor_tasks.py --once`）
- **新增** `scripts/systemd/fusiontrader-de152-monitor.timer`（`OnUnitActiveSec=5min` + `Persistent=false`）
怎么验收：
1. `bash -n scripts/systemd/install_all_units.sh` → 语法通过
2. `systemd-analyze verify scripts/systemd/fusiontrader-de152-monitor.{service,timer}` → 无报错
3. `python -I scripts/monitor_tasks.py --once` → 8 个检查器全跑，逐项状态见下
4. 过渡期分流：单独跑心跳 `--task systemd_unit_heartbeat` → 7 条「未安装——过渡期」warning，**0 条**「从未触发/真故障」critical（不误报）
自查结果：见文末「self-check 报告」
数据口径声明：本轮**未动**任何数据清洗/填充逻辑。改动纯运维层（心跳探测手段 Windows→systemd + 配置路径）。所有库访问仍 `file:...?mode=ro` 只读（`_sqlite_readonly` 未改）。**未触碰 `data/fusiontrader.db`**（DS-DE-199 口径污染待裁定，与本单无关，硬边界遵守）。
指标来源声明：本轮**未动** `indicators/` 统一指标层，未改任何指标计算口径。L2 业务指标检查器、数据新鲜度检查器逻辑一字未改，仅心跳检查器换了探测后端。盘后/实时无双边同步问题（心跳是运维探测，非交易指标）。
未成交/未执行记录：本轮为运维监控迁移，不涉及回测或交易信号，无未成交/未执行项（不适用）。
遗留/风险：
1. **RealtimePoll 进程 critical 属业务真实现状**：7 个业务 unit 尚未安装（本机未跑 `sudo ./install_all_units.sh`），故 realtime-poll 常驻进程确实未启、实时库当日 trade_date 为昨日——这是**真信号非误报**，待安装单元后自然消解。本单只负责监控代码迁移，不负责安装/启动业务单元（安装需 root，属部署动作）。
2. `l4_fund_flow_eastmoney` 滞后 3 工作日 warning、实时库 trade_date critical 为既有业务数据现状，非本单引入，留 PM/数据工程裁定。
3. timer `LastTriggerUSec` 解析按 systemd 人类可读串（`--value` 默认格式）取日期时间当本地 naive 处理；已实测 not-found 路径，**已安装单元的真实触发判定待单元安装后由测试/质量复核**（本机现无已装单元可验证该分支）。

---

## self-check 报告

### 一、边界遵守
| 硬边界 | 遵守 |
|---|---|
| 只改 3 文件 + 新增 de152 单元 | ✅ `git status` 确认仅 `monitor_tasks.py`/`monitor_tasks.yaml`/`install_all_units.sh` 三改 + de152 两新增；未动工作区里他人的 05-台账/00-索引/DS-DE-199 |
| 不碰 data/fusiontrader.db | ✅ 全程只读探测（`mode=ro`），无任何写；未跑会写库的脚本 |
| 不判 gate | ✅ 未产出任何 gate 单 |
| 不触 OOS | ✅ 未涉及策略线/OOS |
| 不起子代理 | ✅ 全程单会话，未调用 Agent |
| 不写 `复核报告-*`（R11） | ✅ 本 self-check 写进交付件，非独立复核；独立复核留测试/质量 |

### 二、代码改动核验
- ✅ `powershell`/`Get-ScheduledTask` 可执行引用已清零（唯一 grep 命中是类 docstring 的迁移说明文字，非代码）
- ✅ 心跳 unit 名全部来自安装器映射：realtime-poll / de065-bmonitor / dsde116-sampler / dsde118-disclosure / dsde119-spotcheck / dsde122-monthly / dsde125-guard（7 个，与 install_all_units.sh 的 SERVICES+ONESHOOT 一致）
- ✅ 三类分流实现：`service_resident`(ActiveState/SubState)、`enable_only`(de065 只看 is-enabled，inactive 不算故障)、`oneshot`(按 timer LastTriggerUSec 判延迟)
- ✅ 过渡期判据 = `systemctl is-enabled` 输出 `not-found`（第 215 行 `state != 'not-found'`），非硬编码 unit 名，能正确区分「未安装」与「已安装」

### 三、`--once` 实测逐项状态（8 检查器 / 25 项 / 15 通过）
| 检查器 | 逐项结果 |
|---|---|
| systemd_unit_heartbeat | 7 unit 全部 warning「未安装——过渡期，非故障」（过渡期符合预期，无误报 critical）|
| process_alive_check | RealtimePoll **critical 未找到**（真实现状：unit 未装故未启）；DSDE116-Sampler info 非必需 |
| disk_space_check | `data` 413.1GB info / `/` 413.1GB info |
| database_size_check | fusiontrader.db 3856.4MB，增长率 0.0MB/h info |
| log_error_rate_check | 300s 窗口 0 条错误 info |
| data_freshness_check | 实时库 trade_date **critical**（昨日，真实现状）；disclosure 55.8h info；stock_daily 滞后1 info；l4_fund_flow 滞后3 warning |
| l2_business_metrics | DSDE116 零样本/覆盖率/S5、DSDE118 写入行数/S5、RT 覆盖率/降级率全 info |
| memory_usage_check | 两进程未运行 info |

退出码=1（有告警项，符合预期）。**无一处因迁移引入的误报**；所有 warning/critical 均为业务真实现状（unit 未装 / 数据滞后），归 PM/数据工程裁定，与本单心跳逻辑无关。

### 四、语法/可解析校验
- ✅ `bash -n install_all_units.sh` 通过
- ✅ `systemd-analyze verify` de152 service+timer 通过
- ✅ YAML 可解析，8 个检查器类型齐全
- ✅ CHECKERS 注册表已指向 `SystemdUnitHeartbeatChecker`

### 五、待复核提示（交测试/质量）
本机处于过渡期（7 业务 unit 未装），心跳的「已安装 + 从未触发 = 真故障」分支与「oneshot 延迟判定」分支**本机无法实测**（无已装单元）。待 `sudo ./install_all_units.sh` 安装后，需测试/质量在真实已装环境复跑心跳，验证这两分支的正确性。本单已交付的是：not-found 过渡期分流正确、全量 8 项可跑、无迁移引入误报。
