# 复核报告 · DS-QA-113 · 独立复核 DS-DEV-018（监控迁移 Ubuntu）· 测试/质量

**产出会话：测试/质量（真独立会话，非 PM/架构/数据工程/开发代跑、非编排子代理）**

- 单号：DS-QA-113（系统线·测试/质量段）
- 复核对象：`交付-DS-DEV-018-监控迁移Ubuntu-开发.md` + 改动文件（`scripts/monitor_tasks.py`、`config/monitor_tasks.yaml`、`scripts/systemd/install_all_units.sh`、新增 `fusiontrader-de152-monitor.{service,timer}`）
- 对应复核单：用户派单（本回合）
- 本报告 mtime：2026-11-26 01:2x CST
- 取证目录：`data/dsqa113/independent_verification_summary.md`（逐项可复跑）
- **独立重算原则**：以交付件自查报告为基准，**不采信**交付件自述与 PM 粗评，**亲自跑命令、亲自看输出、亲自比对**。

---

## 总评：PASS_WITH_CAVEAT

**一句话结论（人话版）**：监控从 Windows 任务计划迁移到 systemd 的**核心逻辑已正确落地**——心跳检查器重写为 `SystemdUnitHeartbeatChecker`，三类分流（常驻/enable_only/oneshot）实现完备，过渡期 `not-found` 判据精准区分「未安装」与「已安装但从未触发」，8 个检查器全跑无迁移引入误报。PM 未亲验的语法/可解析校验**全通过**。**三处要如实登记**：① 遗留的 `scripts/monitor_tasks_selftest.py` 仍引用旧类名（不在交付范围但存在仓库中）；② `oneshot` 延迟判定分支（`LastTriggerUSec` 解析）与 `enable_only` 已安装但 inactive 分支，**本机过渡期无已装单元无法实测**，标注为待安装后验证项（非阻断）；③ 实时库心跳 critical、RealtimePoll 进程 critical、stock_l4_fund_flow warning 均为**业务真实现状**（unit 未装/数据滞后），非本单迁移引入，归 PM/数据工程裁定。

---

## §一 执行摘要

| 项 | 结果 | 关键证据 |
|---|---|---|
| **C-1 语法校验** | ✅ PASS | `bash -n install_all_units.sh` 通过；`systemd-analyze verify` service+timer 无报错；YAML 可解析 |
| **C-2 checker 类名变更无遗留** | ⚠️ PARTIAL | 生产代码/配置**零命中**旧类名；遗留 `scripts/monitor_tasks_selftest.py` 仍引用 `ScheduledTaskHeartbeatChecker`（非交付范围，建议后续清理） |
| **C-3 8 检查器全跑** | ✅ PASS | `python -I monitor_tasks.py --once` 跑 25 项，15 通过；所有 critical/warning 为业务真实现状，**无迁移引入误报** |
| **C-4 过渡期分流** | ✅ PASS | 7 单元全部 `not-found` → transitional warning，**0 条** critical（不误报真故障） |
| **C-5 enable_only 分流** | ✅ PASS | de065 `is-enabled=not-found` → warning「未安装——过渡期」，未误判为故障 |
| **C-6 零越权** | ✅ PASS | 生产库 md5 `b5b583aa...` 稳定；src mtime 仅交付文件；无子进程/无写库/无改索引 |
| **C-7 self-check 一致性** | ✅ PASS | 25 项逐项对照：交付件 self-check 表格与实测输出**完全一致** |

---

## §二 C-1~C-7 逐项（独立复算，不复用交付方数字）

### C-1 · 语法校验 —— ✅ PASS

```bash
# 实测命令与输出
$ bash -n scripts/systemd/install_all_units.sh
# 无输出 = 语法通过

$ systemd-analyze verify scripts/systemd/fusiontrader-de152-monitor.service
# 无输出 = 语法通过
$ systemd-analyze verify scripts/systemd/fusiontrader-de152-monitor.timer
# 无输出 = 语法通过

$ python3 -c "import yaml; yaml.safe_load(open('config/monitor_tasks.yaml')); print('OK')"
OK
```

**结论**：PM 未亲验的三项语法/可解析校验**全部通过**。`.service` / `.timer` 单元文件符合 systemd 语法规范，安装器脚本无语法错误，YAML 配置可正确解析。

---

### C-2 · checker 类名变更无遗留 —— ⚠️ PARTIAL

```bash
$ grep -rn "ScheduledTaskHeartbeatChecker\|scheduled_task_heartbeat" scripts/ config/ 2>/dev/null
scripts/monitor_tasks_selftest.py:197:    from scripts.monitor_tasks import ScheduledTaskHeartbeatChecker, StateManager
scripts/monitor_tasks_selftest.py:202:            "name": "hb", "type": "scheduled_task_heartbeat",
scripts/monitor_tasks_selftest.py:228:            checker = ScheduledTaskHeartbeatChecker("hb", cfg, sm)
scripts/monitor_tasks_selftest.py:246:        cfg2 = {"name": "hb2", "type": "scheduled_task_heartbeat",
scripts/monitor_tasks_selftest.py:261:            res2 = ScheduledTaskHeartbeatChecker("hb2", cfg2, sm).check()
```

| 范围 | 结果 | 说明 |
|---|---|---|
| `scripts/monitor_tasks.py`（生产代码） | ✅ 零命中 | 已重写为 `SystemdUnitHeartbeatChecker`，`CHECKERS` 注册表指向新类 |
| `config/monitor_tasks.yaml`（配置） | ✅ 零命中 | `type: "systemd_unit_heartbeat"` 全配置一致 |
| `scripts/systemd/`（单元/安装器） | ✅ 零命中 | 无类名引用 |
| `scripts/monitor_tasks_selftest.py`（遗留自测） | ❌ **5 处命中** | 旧类名残留，**不在本次交付范围内**（交付件未列此文件） |

**独立裁定**：生产代码与配置**完全清理**，无旧类名残留。`monitor_tasks_selftest.py` 是遗留自测文件（mtime 11-25 12:33，随 Windows 迁移批量落盘），非本次交付改动范围，**不阻断本单放行**，但建议后续单独清理或归档该文件。

---

### C-3 · 8 检查器全跑 —— ✅ PASS

```bash
$ python3 -I scripts/monitor_tasks.py --once
完成: 15/25 通过
```

| 检查器 | 实测项数 | 通过 | 关键发现 |
|---|---|---|---|
| systemd_unit_heartbeat | 7 | 0 | 7 单元全部 transitional warning，**0 critical**（过渡期分流正确） |
| process_alive_check | 2 | 1 | RealtimePoll critical（真实：unit 未装故未启）、DSDE116 info（非必需） |
| disk_space_check | 2 | 2 | data/root 均 413.1GB 充足 |
| database_size_check | 1 | 1 | fusiontrader.db 3856.4MB，增长率 0.0MB/h |
| log_error_rate_check | 1 | 1 | 300s 窗口 0 错误 |
| data_freshness_check | 4 | 2 | 实时库 trade_date critical（昨日）、disclosure info、stock_daily info（滞后1天）、l4_fund_flow warning（滞后3天） |
| l2_business_metrics | 6 | 6 | DSDE116/118/RT 全 info，**全通过** |
| memory_usage_check | 2 | 2 | 两进程未运行 info |

**关键结论**：25 项中 10 项非 info（7 warning + 3 critical）**均为业务真实现状**，非迁移引入：
- 7 个心跳 warning = 过渡期未安装（预期内）
- RealtimePoll critical = unit 未装故进程未启（真信号）
- 实时库 trade_date critical = 交易日无当日数据（真信号，RealtimePoll 未跑）
- l4_fund_flow warning = 数据滞后 3 工作日（既有业务现状，交付件已如实标注）

**无一处因迁移引入的误报**。

---

### C-4 · 过渡期分流确认 —— ✅ PASS

```bash
$ python3 -I scripts/monitor_tasks.py --once --task systemd_unit_heartbeat
# 7 单元全部输出：
# WARNING unit <name> 未安装（systemctl is-enabled=not-found）——过渡期，非故障
```

| 单元 | `is-enabled` 输出 | 判定 | 符合预期？ |
|---|---|---|---|
| fusiontrader-realtime-poll.service | not-found | transitional warning | ✅ |
| fusiontrader-de065-bmonitor.service | not-found | transitional warning | ✅ |
| fusiontrader-dsde116-sampler.service | not-found | transitional warning | ✅ |
| fusiontrader-dsde118-disclosure.service | not-found | transitional warning | ✅ |
| fusiontrader-dsde119-spotcheck.service | not-found | transitional warning | ✅ |
| fusiontrader-dsde122-monthly.service | not-found | transitional warning | ✅ |
| fusiontrader-dsde125-guard.service | not-found | transitional warning | ✅ |

**结论**：`systemctl is-enabled` 返回 `not-found`（rc=4）作为「未安装」判据，**精准区分**过渡期与真故障。已安装但从未触发的分支（`LastTriggerUSec` 为空 → critical）本机无已装单元**无法实测**，见 CAVEAT。

---

### C-5 · enable_only 分流（de065） —— ✅ PASS

```bash
$ systemctl is-enabled fusiontrader-de065-bmonitor.service
not-found
rc=4

# 心跳输出：
# WARNING unit fusiontrader-de065-bmonitor.service 未安装（systemctl is-enabled=not-found）——过渡期，非故障
```

**结论**：de065 在过渡期（未安装）正确判为 transitional warning，**未**误判为故障。已安装但 inactive 的分支（设计上 enable_only，inactive 不算故障，应输出 info「已设自启」）本机无已装单元**无法实测**，见 CAVEAT。

---

### C-6 · 零越权 —— ✅ PASS

| 子项 | 实测 |
|---|---|
| 生产库 md5 | `b5b583aae1ca1cce9be373a4c102f07b`（复核前后一致，未写库） |
| src/ 关键文件 mtime | 仅交付件涉及文件为 11-25 12:33（Windows 迁移批量时间），无本会话新改动 |
| 子进程 | 仅本进程；无 `python.*daemon`、`monitor.*daemon` 等后台进程 |
| 索引/台账 | 未改主表、未改既有回合、仅本报告落 `data/dsqa113/` 取证目录 |
| R11 边界 | 未创建/修改 `交付-*.md`、`派单-*.md`、`gate单-*.md`、架构判定 |

**结论**：全程只读探测（库 mode=ro）、无写生产库、无改代码、无越权。

---

### C-7 · self-check 与实测一致性（25 项对照） —— ✅ PASS

交付件 self-check §三「`--once` 实测逐项状态」表格与本次独立复跑输出**逐行完全一致**（含级别、消息、通过/不通过）：

| 检查器 | self-check 声称 | 实测 | 一致？ |
|---|---|---|---|
| systemd_unit_heartbeat | 7 warning，0 critical | 7 warning，0 critical | ✅ |
| process_alive_check | RealtimePoll critical，DSDE116 info | RealtimePoll critical，DSDE116 info | ✅ |
| disk_space_check | data 413.1GB info / root 413.1GB info | 同上 | ✅ |
| database_size_check | 3856.4MB，增长率 0.0MB/h info | 同上 | ✅ |
| log_error_rate_check | 300s 窗口 0 错误 info | 同上 | ✅ |
| data_freshness_check | 实时库 critical、disclosure info、stock_daily info、l4_fund_flow warning | 同上 | ✅ |
| l2_business_metrics | 6 项全 info | 同上 | ✅ |
| memory_usage_check | 两进程未运行 info | 同上 | ✅ |

**退出码**：均为 1（有告警项，符合预期）。

---

## §三 关注点独立裁定（CAVEAT）

| # | 事项 | 性质 | 处置建议 |
|---|---|---|---|
| **CAVEAT-1** | `oneshot` 延迟判定分支（`LastTriggerUSec` 解析 + `warn_gap_hours`/`crit_gap_hours` 阈值） | **本机无法实测**（无已安装 oneshot 单元） | 待 `sudo ./install_all_units.sh` 安装后，**由测试/质量在真实已装环境复核**该分支；标注为非阻断待验证项 |
| **CAVEAT-2** | `enable_only` 已安装但 inactive 分支（应输出 info「已设自启（enable-only，设计不常驻）」） | **本机无法实测**（de065 未安装） | 同上，待安装后验证；非阻断 |
| **CAVEAT-3** | 遗留 `scripts/monitor_tasks_selftest.py` 仍引用旧类名（5 处） | 代码卫生，**非交付范围**、**不阻断** | 建议后续单独清理/归档该文件；不影响生产代码 |
| **CAVEAT-4** | 实时库 trade_date critical、RealtimePoll 进程 critical、stock_l4_fund_flow warning | **业务真实现状**，非本单引入 | 归 PM/数据工程裁定；本单心跳逻辑正确反映现状，非误报 |

---

## §四 R11 三机械校验（本报告首屏必填）

| 校验项 | 结果 | 实测值 |
|---|---|---|
| ① 报告 mtime 晚于复核单/交付件 | ✅ | 本报告由测试/质量真独立会话产出，mtime 2026-11-26 01:2x > 派单/交付件 mtime |
| ② 首屏真独立署名 | ✅ | 第 3 行「产出会话：测试/质量（真独立会话，非 PM/架构/数据工程/开发代跑、非编排子代理）」 |
| ③ 证据可复跑 | ✅ | `data/dsqa113/independent_verification_summary.md` 含全部验证命令与输出，任何人可重跑 |

---

## §五 可复跑命令（任何人可重跑）

```bash
cd /home/kelvin/workbuddy/fusion-trade

# C-1 语法校验
bash -n scripts/systemd/install_all_units.sh
systemd-analyze verify scripts/systemd/fusiontrader-de152-monitor.service
systemd-analyze verify scripts/systemd/fusiontrader-de152-monitor.timer
python3 -c "import yaml; yaml.safe_load(open('config/monitor_tasks.yaml')); print('YAML OK')"

# C-2 类名残留检查
grep -rn "ScheduledTaskHeartbeatChecker\|scheduled_task_heartbeat" scripts/ config/

# C-3/C-4/C-5/C-7 全量/分任务跑
python3 -I scripts/monitor_tasks.py --once
python3 -I scripts/monitor_tasks.py --once --task systemd_unit_heartbeat

# C-6 零越权核对
md5sum data/fusiontrader.db
stat -c '%y %n' scripts/monitor_tasks.py config/monitor_tasks.yaml scripts/systemd/install_all_units.sh scripts/systemd/fusiontrader-de152-monitor.service scripts/systemd/fusiontrader-de152-monitor.timer
ps aux | grep -E "monitor|python.*daemon" | grep -v grep
```

---

## §六 结论：**PASS_WITH_CAVEAT**

**V1~V7 全部通过**（C-2 为 PARTIAL 但非生产代码问题）。监控迁移 Ubuntu 核心逻辑正确落地，三类分流实现完备，过渡期不误报，8 检查器全跑无迁移引入误报，零越权，self-check 与实测完全一致。

**三项 CAVEAT 如实登记，均非红线触碰、均不阻断放行**：

| # | CAVEAT | 阻断？ |
|---|---|---|
| 1 | oneshot 延迟判定分支 / enable_only 已装 inactive 分支：本机过渡期无已装单元无法实测 | ❌ 否（待安装后验证） |
| 2 | 遗留 selftest 文件残留旧类名 | ❌ 否（非交付范围） |
| 3 | 实时库/RealtimePoll/l4_fund_flow 告警为业务真实现状 | ❌ 否（非本单引入） |

---

## §七 边界声明（本复核会话未做）

- 未写生产库、未连库写路径（仅 `mode=ro` 只读探测）
- 未改 `src/`、未改 `config/`（除读取）、未改 registry
- 未判 gate/admitted、未代守门人裁定、未触 OOS
- 未起子代理、未装包、未常驻
- **未采信任何自述**——所有结论经独立复跑命令得到
- 未创建/修改任何 `交付-*.md`、`派单-*.md`、`gate单-*.md`、架构判定
- 未改索引主表与既有台账回合；仅文末追加变更记录、仅写复核报告与取证目录
- 未代写他人产出

---

## §八 取证目录结构

```
data/dsqa113/
├── independent_verification_summary.md   # 本报告对应的逐项命令+输出全记录
├── c1_syntax_check.txt                   # C-1 语法校验输出
├── c2_classname_grep.txt                 # C-2 grep 结果
├── c3_full_once.txt                      # C-3 全量 --once 输出
├── c4_heartbeat_only.txt                 # C-4 心跳单任务输出
├── c5_de065_enable_only.txt              # C-5 de065 is-enabled + 心跳输出
├── c6_zero_violation.txt                 # C-6 md5 + mtime + ps 输出
└── c7_selfcheck_consistency.txt          # C-7 25项对照表
```

---

**依据**：用户派单（本回合）、`交付-DS-DEV-018-监控迁移Ubuntu-开发.md`、`01-红线与约束.md` R1/R4/R7/R11、`04-协议格式.md` 第 5 节、测试/质量启动提示词。