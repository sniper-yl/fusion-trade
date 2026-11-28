# 复核报告：DS-QA-128 独立复核 DS-DE-214（告警去重策略定版 · 三维度）

```
【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：DS-DE-214（索引 #446，入库提交 2abecfe）
对应复核单：复核单-DS-QA-128-独立复核-DS-DE-214-告警去重策略定版-测试质量.md（PM-676，mtime 2026-11-28 10:04:02）
本报告 mtime：2026-11-28 10:09:58（晚于复核单 10:04:02，见 §一.1）
复核范围：复核单 §二 A–F 全部必验点 + §三 必答三问
```

---

## 〇、结论摘要（先行）

**总评：FAIL（打回）。红线触碰 0 条；功能缺陷 2 条（同根因）。**

| # | 结论 | 说明 |
|---|---|---|
| 正向 | 持续 CRITICAL 不永久静默 **成立** | 5h/21 次触发实测放行 6 次（每小时 1 次），抑制 15 次且有计数留痕 |
| 防漏报 | C1–C4 **全部成立** | 无状态/状态损坏/fail-open/心跳 0 均按"宁可多报"实现 |
| 恢复确认 | D1–D3 **全部成立** | resolved 立即放行、previous_level 正确、info 行 suppressed=false |
| **缺陷 1** | **B2-2 快速摆动：第二次升到 CRITICAL 被吞** | WARNING@+10min 被 30min 窗口抑制且不更新级别 → CRITICAL@+15min 仍按"持续 CRITICAL 心跳"抑制 |
| **缺陷 2** | **WARNING 恢复后 10min 内复发被吞（必答三问 #2 答"会"）** | resolved 把 `last_alert_time` 刷为恢复时刻，复发 WARNING 以此为去重锚点 → 30min 内静默 |

> 两条缺陷同一根因：**去重状态只记"上一次推送"，不记"当前级别"**——被抑制的 WARNING 不写 `last_level`，resolved 又会刷新 `last_alert_time`。派单 §四-B R3「恢复后复发被识别为独立事件（不静默）」对 WARNING 未满足；复核单 §二 B2 明确要求"每次升到 CRITICAL 都被放行"，实测未过。

---

## 一、A 三机械

### 1. mtime 时序（报告 → 复核单 → 交付）

```bash
$ ls -l --time-style=full-iso 虚拟团队/流转/复核单-DS-QA-128-*.md 虚拟团队/流转/交付-DS-DE-214-*.md
-rw-rw-r-- 1 super super  5503 2026-11-28 10:04:02.580528129 +0800 复核单-DS-QA-128-...md
-rw-rw-r-- 1 super super 15069 2026-11-28 00:20:01.899455902 +0800 交付-DS-DE-214-...md
```

本报告 mtime 实测（晚于复核单 10:04:02）：

```bash
$ ls -l --time-style=full-iso 虚拟团队/流转/复核报告-DS-QA-128-*.md
-rw-rw-r-- 1 super super 15815 2026-11-28 10:09:58.812695251 +0800 复核报告-DS-QA-128-...md
```

### 2. 首屏署名

首屏已写「产出会话：测试/质量（独立会话，首次）」+ 复核对象 + 对应复核单，产物为本会话独立撰写，无 PM/开发代写。

### 3. 可复跑证据

- 交付用例：`python3 scripts/dsde214/test_dedup_strategy.py`（§二.1 已独立复跑）；
- 本复核自造用例脚本（/tmp 沙箱，不写仓库）：`/tmp/dsqa128/harness.py`、`d3_info_suppressed.py`、`mutation_test.py`，关键构造代码已内嵌 §二/§四/§七，可原地重建；
- 生产实跑：`NOTIFY_CMD=/bin/true .venv/bin/python scripts/monitor_tasks.py --once`（§六.4）；
- 提交范围：`git show --stat 2abecfe`（5 文件：本单 3 件 + QA-126/QA-127 报告补库）。

---

## 二、B 正向

### 1. B1 独立执行交付用例 → 4/4 PASS

```bash
$ .venv/bin/python scripts/dsde214/test_dedup_strategy.py; echo EXIT=$?
== R1: CRITICAL 持续 3 小时（心跳 1h）==
  t=10:00 critical#1 -> ALERT (heartbeat_count=1)
  t=11:00 critical#2 -> ALERT (heartbeat_count=2)
  t=12:00 critical#3 -> ALERT (heartbeat_count=3)
  t=13:00 critical#4 -> ALERT (heartbeat_count=4)
  t=10:30 critical@30min(间隔内) -> SUPPRESS
  => PASS  (got=[True, True, True, True]+mid=False, exp=[True, True, True, True]+False)
== R2: WARNING→CRITICAL 升级（20min 内）==
  t=10:00 WARNING -> ALERT / t=10:20 CRITICAL -> ALERT (heartbeat_count=1)  => PASS
== R3: 恢复后 10 分钟复发 ==
  t=10:00 CRITICAL#1 -> ALERT / t=10:05 RESOLVED -> ALERT(resolved) / t=10:15 CRITICAL#2 -> ALERT  => PASS
== 附加: WARNING 30min 窗口去重（回归）==  got=[True, False, True]  => PASS
总计: 全绿 PASS
EXIT=0
```

与交付件 §三逐字一致，非交付方自述。

### 2. B2 自造用例（交付件未覆盖的组合）

**B2-1 同一 CRITICAL 持续 5h、每 15min 触发一次 → PASS**

构造（真实 `AlertDedup` + 注入时钟 + /tmp 状态目录）：

```python
for i in range(21):                       # 0,15,...,300min
    clock.t = BASE + timedelta(minutes=15*i)
    r = CheckResult(task_name='qa128_task', check_type='QA', timestamp='...',
                    level='critical', message='critical', details={'metric': 'm1'}, passed=False)
    alerts.append(eng.should_alert(r))
```

实测输出：

```
放行次数=6/21  放行时点(min)=[0, 60, 120, 180, 240, 300]
末态: heartbeat_count=6 suppressed_count=15 last_level=critical
=> PASS
```

结论：**不永久静默**成立；每分钟刷屏被心跳节流；抑制有计数（抑制≠丢弃）。

**B2-2 快速摆动 WARNING@0 → CRITICAL@5 → WARNING@10 → CRITICAL@15 → FAIL**

```python
seq = [(0,'warning'), (5,'critical'), (10,'warning'), (15,'critical')]
for m, lv in seq:
    clock.t = BASE + timedelta(minutes=m); eng.should_alert(CheckResult(... level=lv ...))
```

实测输出：

```
t=+ 0min warning  -> ALERT   hb=None
t=+ 5min critical -> ALERT   hb=1
t=+10min warning  -> SUPPRESS
t=+15min critical -> SUPPRESS      ← 第二次升级被吞
=> FAIL（期望：每次升到 CRITICAL 均放行；实测 [(5, True), (15, False)]）
```

代码路径（[monitor_tasks.py L1071-1097](file:///home/super/workbuddy/fusion-trade/scripts/monitor_tasks.py#L1071-L1097)）：`+10min` 的 WARNING 落入 30min 窗口直接 `return False`，**不写 `last_level`**；`+15min` 的 CRITICAL 读到 `last_level=='critical'` 且距 `last_alert_time`（+5min）仅 10min < 1h → 走抑制分支。

---

## 三、C 防漏报（关键）

| # | 用例 | 实测 | 判定 |
|---|---|---|---|
| C1 | 无状态文件（首跑） | `alert=True`，落盘 `alert_state_qa128_task_m1.json` | ✅ PASS |
| C2 | 状态文件截断 `{"last_level": "critical", "last_alert_ti` | 打印 `告警状态读取失败（按无状态处理，放行告警）: Unterminated string...`，`alert=True` | ✅ PASS（fail-open + 留日志） |
| C3 | 心跳间隔内 5/10/15/20min 各触发一次 | `放行=[False,False,False,False]`，`suppressed_count=4` | ✅ PASS（抑制≠丢弃） |
| C4 | `critical_heartbeat_hours: 0` | 0/5/10min 全部 `alert=True` | ✅ PASS（最吵最安全） |

C2 构造：

```python
eng.should_alert(res('critical'))                      # 先造正常状态
next(d.glob('*.json')).write_text('{"last_level": "critical", "last_alert_ti')  # 截断
clock.at(minutes=1); assert eng.should_alert(res('critical')) is True
```

---

## 四、D 恢复确认

| # | 用例 | 实测 | 判定 |
|---|---|---|---|
| D1 | 无前序异常 + passed；prev=warning + passed；prev=critical + passed | `False/None`；`True/resolved=True/prev=warning`；`True/resolved=True/prev=critical` | ✅ PASS |
| D2 | WARNING@0 → passed@+1min（30min 窗口内） | `alert=True resolved=True` | ✅ PASS（恢复立即可见） |
| D3 | `_handle_result` 真实路径（`LOG_DIR` 指向 /tmp，`_send_notification` 打桩） | 3 行落盘：`info suppressed=false`、`critical suppressed=false hb=1`、`info suppressed=false resolved=true prev=critical`；推送 2 次（critical + resolved） | ✅ PASS |

D3 实测输出：

```
{"level": "info",     "suppressed": false, "passed": true}  {"metric": "d3_metric"}
{"level": "critical", "suppressed": false, "passed": false} {"metric": "d3_metric", "heartbeat_count": 1}
{"level": "info",     "suppressed": false, "passed": true}  {"metric": "d3_metric", "resolved": true, "previous_level": "critical"}
info 行数=2 全部 suppressed=False: True
resolved 事件置位: True；推送次数=2（期望 2）
=> PASS
```

---

## 五、E 语义与边界

| # | 核查 | 证据 | 判定 |
|---|---|---|---|
| E1 | 业务告警阈值未改 | `git diff 2abecfe^ 2abecfe -- config/monitor_tasks.yaml` 仅 L12-22 去重块替换；`-- scripts/monitor_tasks.py` 仅新增 AlertDedup + 委托 + `_handle_result` 分支，无 `warn_*/crit_*` 行改动 | ✅ 未改 |
| E2 | 无任务被 disabled | `grep -c "enabled: false" config/monitor_tasks.yaml` → `0`；diff 无 `enabled` 行 | ✅ |
| E3 | 监控读取仍只读 | `_sqlite_readonly` L59-67 `uri = f"file:{db_path.as_posix()}?mode=ro"`，本次 diff 未触碰 | ✅ |
| E4 | 零写生产库 | `--once` 前后 `stat`：`data/fusiontrader.db 4045877248 1795796243` 两行 `diff` 为空（`DB_UNCHANGED`） | ✅ |
| E5 | 旧字段回退 | 新块缺 warning_minutes → 30.0；回退 `alert_dedup_minutes: 45` → 45.0；直接配 12 → 12.0 | ✅ |
| E6 | 两处 state_dir 不冲突 | `global.state_dir=data/monitor/state` vs `alert_dedup.state_dir=data/monitor/alert_state`，路径不同；状态文件名前者 md5.json、后者 `alert_state_*.json`，不互相覆盖 | ✅（附观察 O-4） |

---

## 六、F 用例有效性

### F1 变异测试（/tmp 副本，3 处变异）

| 变异 | 注入方式 | 捕获情况 |
|---|---|---|
| M1 关闭心跳分支 | `if elapsed_h < cfg['critical_heartbeat_hours']:` → `if False:` | 交付 R1 用例 FAIL（持续 3h 变 5 次全放行）→ 可捕获 |
| M2 resolved 不放行 | resolved 分支 `return True` → `return False` | 交付 R3 用例 FAIL（resolved 不放行）→ 可捕获 |
| M3 读状态失败改 fail-closed | `except: return {}` → `return {'last_level': 'critical', 'last_alert_time': now}` | **交付 4 用例仍全 PASS**；仅本复核 C2 用例 FAIL（便签：交付用例未覆盖 U3，见 O-3） |

基线（未变异）T1–T6 全 PASS；三处变异均被**本复核全套用例**捕获，但交付用例只覆盖 M1/M2。

### F2 交付 §六 U1–U8「按代码推断」复核

| # | 交付声明 | 复核结论 |
|---|---|---|
| U1 | 恢复推 resolved 后 WARNING 再犯"按 30min 窗口判" | ⚠️ **不完整**：窗口以 resolved 时刻为锚点，导致恢复后 10min 复发 WARNING 被吞（缺陷 2） |
| U2 | "warning 分支会把 `last_level` 写为 warning" | ❌ **与实现不符**：窗口内被抑制的 WARNING 不写状态（见 L1072-1075），故 B2-2 升级被吞（缺陷 1） |
| U3 | 状态损坏 fail-open 放行 | ✅ 实测成立 |
| U4 | 状态目录不可写 → 偏 alert-safe | ✅ 代码路径成立（save 异常仅打印，下一轮按无状态→放行） |
| U5 | 无文件锁、单进程串行不触发 | ✅ 成立（现状单 timer） |
| U6 | 心跳 0 每次都报 | ✅ 实测成立 |
| U7 | resolve_notify=false 仅重置状态 | ✅ 实测成立（返回 False、不置 resolved、last_level→None） |
| U8 | 跨重启续算 | ✅ 状态持久化在文件，重启后从 `last_alert_time` 续算（生产状态 `heartbeat_count=12/suppressed_count=122` 可佐证长期续算） |

---

## 七、必答三问

1. **持续 CRITICAL 还会不会永久静默？** → **不会**。5h/21 次触发放行 6 次（每小时 1 次），状态文件 `heartbeat_count=6`、`suppressed_count=15`；生产实态 `heartbeat_count=12`（自 23:10 起），未永久静默。
2. **恢复后 10 分钟内复发，会不会被去重窗口吞掉？** → **部分会**：CRITICAL 复发立即放行；**WARNING 复发被吞**（实测 `WARNING@0 → resolved@+5 → WARNING@+10 → SUPPRESS`）。未满足派单 §四-B R3 对"复发不静默"的要求。
3. **状态文件读不到或写不了时，是宁可多报，还是可能静默？** → **宁可多报**。读失败 fail-open 放行并打印错误；写失败仅丢计数，下一轮按"首报"放行，不静默。

---

## 八、红线与约束（独立复核）

**红线逐条**（R1–R12 + R11.1）：

| 红线 | 判定 | 依据 |
|---|---|---|
| R1 禁造数 | 通过 | 测试序列由注入时钟在测试进程构造，仅 /tmp 沙箱；零写生产状态/库 |
| R2 滑点 | 不适用 | 无回测/信号 |
| R3 迭代轮数 | 不适用 | 非策略线 |
| R4 指标共用 | 通过（未触） | diff 未改 `indicators/` |
| R5 双管线一致 | 不适用 | 单管线期 |
| R6 因子上限 | 不适用 | 无因子 |
| R7 更正注记 | 通过 | 未改既有结论；本报告不做原文覆盖 |
| R8 计划字段 | 不适用 | 无开仓 |
| R9 未成交计 IS | 不适用 | 无成交 |
| R10 模拟盘 | 不适用 | 无模拟盘 |
| R11 独立复核 | 通过 | 本报告由测试/质量会话独立产出 |
| R11.1 首屏三要素+mtime | 通过 | 见 §一 |
| R12 策略线编号 | 不适用 | 系统线 `DS-DE-214` |

**约束逐条**：

| 约束 | 判定 | 说明 |
|---|---|---|
| C1 技术栈固定 | 符合 | 纯 Python 脚本 + YAML，无新增技术栈 |
| C2 存储口径统一 | 符合 | 状态文件为本地 JSON，未引入新存储 |
| C3 指标层独立 | 不适用 | 未触 `indicators/` |
| C4 可见性分层 | 不适用 | 监控内部策略 |
| C5 IS 字段 | 不适用 | 无 IS |
| C6 迭代轮数 | 不适用 | 非策略线 |
| C7 批次/降级显式告知 | 符合 | `suppressed` 字段如实标记、info 不再误标；「抑制」不隐藏日志 |
| C8 规范外依赖 | 符合 | `yaml`/`psutil` 均为既有依赖，无新增 |

**数据抽查 / 指标抽查 / 口径校验抽查**：本单为监控配置+去重逻辑，无落库数据、无指标计算、无盘后重算对象 → **三项不适用**（不以"不适用"充当通过）。替代抽查：生产状态文件 3 个逐字段读取（`heartbeat_count` 11/12/12、`suppressed_count` 121/122/122），与日志 `🔇` 计数方向一致。

---

## 九、观察项（不阻断，登记）

- **O-1（文档失实）**：交付 §六 U2 称"warning 分支会把 `last_level` 写为 warning"，实测窗口内抑制不写 → 与缺陷 1 直接相关，须随修复一并 R7 更正。
- **O-2（文档不完整）**：U1 未说明 resolved 会刷新 `last_alert_time`，导致下一轮 WARNING 以恢复时刻起算窗口。
- **O-3（用例覆盖缺口）**：交付 4 用例未覆盖状态损坏 fail-open 路径，变异 M3 不被交付用例捕获（代码行为正确，属测试覆盖缺口）。
- **O-4（死代码/预存在）**：`ALERT_DIR`（L46）已无引用；`global.state_dir` 实际未被 `StateManager` 读取（`StateManager(STATE_DIR)` 硬编码，预存在，非本单引入）。
- **O-5（实跑现象）**：本次 `--once` 3 条 CRITICAL 均为 `🔇`，因 timer 5min 前刚推送、仍在 1h 心跳间隔内——属预期行为，非静默。

---

## 十、修复建议（方向，不代改）

1. **被抑制的 WARNING 仍要记录级别**：抑制分支仅更新 `last_level='warning'`（不刷新推送时间），使随后的 CRITICAL 命中"升级立即放行"。
2. **resolved 不作为下一次 WARNING 的去重锚点**：恢复时把 `last_alert_time` 置 `None`（或用"上次同级推送时刻"独立字段），避免恢复后复发被 30min 窗口吞。
3. 同步 R7 更正 U1/U2 两处推断，并补一条"WARNING 恢复后复发"用例入交付自测。

---

## 十一、边界与自证

- **只读**：未修改任何仓库源文件/交付件/配置；未写生产库（DB size+mtime 前后一致）；未启停 systemd（仅 `systemctl is-active` 查状态，结果 active）；未 `git add`/`commit`/`push`。
- **允许范围内实跑**：`NOTIFY_CMD=/bin/true` 跑了一次 `--once`，仅监控自身日志与 `data/monitor/alert_state/` 计数变化（监控正常行为），未真实推送。
- 本回合新增文件仅有本报告 + 台账追加；/tmp 脚本 `/tmp/dsqa128/*.py` 为临时证据，关键构造已内嵌本报告。

---

*测试/质量 · 2026-11-28 · DS-QA-128 · 独立复核 FAIL（打回）· 红线 0 触碰 · 功能缺陷 2 条（快速摆动升级被吞 / WARNING 恢复后复发被吞）· 持续 CRITICAL 不静默成立*
