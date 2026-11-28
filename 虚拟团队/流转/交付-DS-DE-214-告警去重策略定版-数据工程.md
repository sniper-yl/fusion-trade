# 交付 · DS-DE-214 · 告警去重策略定版（三维度）

> **交付完成时间戳：2026-11-27 23:59（+0800）**
> 任务对应：DS-DE-214（索引 #446）　台账回合：**DE-199**（派单 PM-663）
> 线别：**系统线**　优先级：P1　承接：数据工程

---

## 【交付】

**任务对应**：DS-DE-214「告警去重策略定版」。

**结论先行：所选方案 = A（分级别）+ B（持续态心跳）融合，外加恢复确认第三维度。纯 A 或纯 B 都不满足 §四-A 三维度要求，故必须融合。**

**改了什么**（3 个落点，均在派单 §五 授权内）：

| # | 落点 | 内容 | 入 git |
|---|---|---|---|
| 1 | `config/monitor_tasks.yaml` L12-22 | 旧 `alert_dedup_minutes: 30` 替换为 `alert_dedup:` 三维度配置块 | ✅ 待 PM 提交 |
| 2 | `scripts/monitor_tasks.py` | 新增 `AlertDedup` 类（L981-1099）；`MonitorRunner` 5 个内联去重方法删除、委托给它；`_handle_result` 增 resolved/info 分支（L1162-1178） | ✅ 待 PM 提交 |
| 3 | `scripts/dsde214/test_dedup_strategy.py` | R1/R2/R3 + WARNING 窗口回归 4 用例，直接 import 生产 `AlertDedup` | ✅ 待 PM 提交 |
| 4 | `data/dsde214/` | 自测输出、`--once` 冒烟、状态文件快照、CRITICAL 日志尾（**证据不入 git**） | ❌ `data/` 永不入 git |

**未改**（边界自证）：所有业务告警阈值（warn/crit 数值）、任何任务的 enabled 开关、`indicators/`、业务代码、生产库（零写入）、systemd 单元。未 sudo、未装包、未 `git add`。

---

## 一、为什么是「A+B 融合」，不是单选 A 或 B

派单 §三 要求选 A 或 B。但 §四-A 又要求「分级别、持续态、恢复确认」**三个维度全部落定**——单选 A 缺持续态心跳（A 是"每次都报"），单选 B 缺分级别语义。**只有 A+B 并集能同时过正向门槛**，理由如下：

| 维度 | 来源 | 实现 | 解决的风险 |
|---|---|---|---|
| **一 分级别** | 方案 A | WARNING：30 分钟窗口去重（保留原语义）；CRITICAL：无去重窗口 | WARNING 突发不刷屏，CRITICAL 不按 warning 节奏被吞 |
| **二 持续态心跳** | 方案 B | 同一 CRITICAL 持续期间每 `critical_heartbeat_hours`（1h）发一次心跳告警，**永不永久静默**；心跳间隔内仅抑制本轮推送，`heartbeat_count`/`suppressed_count` 持续累计留痕 | §二 风险 1「持续 CRITICAL 永久静默」（最危险项） |
| **三 恢复确认** | 派单 A 含此项 | 上一级别 warning/critical 且本轮 passed → 放行 **resolved 事件**（不走去重窗口），置 `details['resolved']=True`、`details['previous_level']` | §二 风险 3「恢复后复发被吞」（复发前必须先看见恢复） |

**为什么不选纯 C（仅升级链）**：C 只解决 §二 风险 2（升级吞没），对风险 1（永久静默）和风险 3（恢复复发）零覆盖，派单 §三 也要求论证才可用——融合方案已天然覆盖 C 的诉求（维度一保证 CRITICAL 升级立即放行），无需单列。

**心跳 vs 每次都报（A 的原始形态）的取舍**：纯 A「CRITICAL 每次都报」最吵——生产 timer 每 5 分钟一跑，一条持续 CRITICAL 一天 288 条推送。心跳 1h 后：一天 24 条，且**每条都带 `heartbeat_count`（第几次心跳）与 `suppressed_count`（期间被抑制几次）**，值班能看到「故障仍在持续」而非只看到首报。这满足 §四-B R1「不得永久静默」，又不至于让告警通道失去信噪比。

---

## 二、迁移说明（老去重字段 → 新策略）

**旧**：

```yaml
global:
  alert_dedup_minutes: 30    # 所有级别一刀切 30 分钟窗口
```

**新**：

```yaml
global:
  alert_dedup:                          # 分级别 + 持续态 + 恢复确认
    warning_minutes: 30                 # 维度一：WARNING 窗口（=旧值，语义不变）
    critical_heartbeat_hours: 1         # 维度二：CRITICAL 心跳间隔；0=关闭心跳（每次都报）
    resolve_notify: true                # 维度三：恢复事件开关
    state_dir: "data/monitor/alert_state"  # 状态文件目录（新增，持久化计数）
```

**兼容性**（[monitor_tasks.py L990-1002](file:///home/super/workbuddy/fusion-trade/scripts/monitor_tasks.py#L990-L1002)）：

- 代码在 `config()` 里做了**旧字段回退**：新配置缺 `alert_dedup.warning_minutes` 时自动读旧 `global.alert_dedup_minutes`，再缺则默认 30 → **回滚 yaml 不会让去重失效**，只退回旧行为。
- 旧 `alert_dedup_minutes` 字段本身已从 yaml **删除**（配置已迁移到新块），但代码认它，防止别处残引用导致 KeyError。
- **状态格式不兼容旧版**：旧版无状态文件；新版首跑读不到状态 → 按「无历史」处理（首次告警必放行）。`alert_state/` 目录是新增产物，**不入 git**（位于 `data/` 下）。

---

## 三、反例门槛（§四-B R1/R2/R3，构造 + 输出）

**测试脚本**：[scripts/dsde214/test_dedup_strategy.py](file:///home/super/workbuddy/fusion-trade/scripts/dsde214/test_dedup_strategy.py)
**测的是生产本体**：`from scripts.monitor_tasks import AlertDedup, CheckResult`（非复制品、非 mock 逻辑）。
**时钟**：注入 `now_fn`（`StaticClock`），**不 mock datetime 模块**（此前 mock datetime 导致 `total_seconds()` 比较恒 False 的教训已规避）。
**沙箱**：每用例独立 `tempfile` 状态目录，结束自动清理，不碰生产 `alert_state/`。

**复跑**：

```bash
cd /home/super/workbuddy/fusion-trade
python3 scripts/dsde214/test_dedup_strategy.py    # 期望：总计 全绿 PASS（4/4）
```

**实测输出**（全文见 `data/dsde214/01_test_dedup_strategy.txt`）：

| # | 构造（注入时钟推进） | 期望 | 实测输出 | 判定 |
|---|---|---|---|---|
| **R1** | 同一 CRITICAL 持续 3h：t=0/1h/2h/3h 各触发一次 + t=30min 插一次（心跳间隔内） | 4 次放行（心跳），30min 那次被抑制（证明非无脑放行） | `t=10:00→ALERT(hb=1)`、`t=11:00→ALERT(hb=2)`、`t=12:00→ALERT(hb=3)`、`t=13:00→ALERT(hb=4)`、`t=10:30→SUPPRESS`；`got=[T,T,T,T]+False` | ✅ PASS |
| **R2** | WARNING@10:00 → 20 分钟后升 CRITICAL@10:20 | 两条都放行，升级不被 30min 窗口吞 | `WARNING→ALERT`、`CRITICAL@10:20→ALERT(hb=1)`；`got=[T,T]` | ✅ PASS |
| **R3** | CRITICAL@10:00 → 恢复 resolved@10:05 → 复发 CRITICAL@10:15 | 复发识别为独立事件放行，且 resolved 事件本身放行 | `ALERT(hb=1)` → `ALERT(resolved=True, prev=critical)` → `ALERT(hb=1)`；`got=[T,T,T]` | ✅ PASS |
| 附加 | WARNING 窗口回归：0min 放 / 20min 吞 / 35min 放 | 吞中间那个 | `got=[T,F,T]` | ✅ PASS |

```
总计: 全绿 PASS   （test_r1_critical_persistent_3h / test_r2_warning_then_critical /
                    test_r3_resolve_then_recur / test_extra_warning_window）
```

### R1 的判定为什么算过

「不得永久静默」的字面要求是 3 小时持续期内**至少要有告警发出**。实测 4 条心跳（每小时整点）全部放行，同时 30 分钟插桩被抑制——证明**心跳节流真实存在**（若实现漏了节流，插桩会也 ALERT，那「不静默」就是靠无脑放行刷出来的假象）。放行的每条带 `heartbeat_count=1..4`，抑制的每次 `suppressed_count+1`，两条计数都写进状态文件留痕。

---

## 四、生产端到端验证（不只离线自测）

timer `fusiontrader-de152-monitor.service` 每 5 分钟实跑新代码，两轮证据：

**1. `--once` 冒烟**（`data/dsde214/02_once_smoke.txt`，exit=1）：

- 21/24 通过；3 条失败 = **既有的 3 条 CRITICAL**（`stock_disclosure_schedule` 陈旧 102h、`stock_l4_fund_flow_eastmoney` 滞后 4 工作日、`DSDE116 无样本`），**非本次改动引入**（`--once` 用 `exit 0 if all(r.passed) else 1`，本来就会因既有故障退 1）。
- 3 条 CRITICAL 输出形态符合新策略：首报 🔴 放行、心跳间隔内 🔇 `[去重]` 抑制、1 小时后再次 🔴 心跳——**持续期不再永久静默**。

**2. 状态文件持续累计**（`data/dsde214/03_alert_state_snapshot.json`，23:57:58 快照）：

```json
{"last_level": "critical", "last_alert_time": "2026-11-27T23:10:45", "heartbeat_count": 2, "suppressed_count": 10}   // stock_disclosure_schedule
{"last_level": "critical", "last_alert_time": "2026-11-27T23:33:42", "heartbeat_count": 1, "suppressed_count": 9}    // DSDE116
```

`heartbeat_count`（放行的心跳次数）与 `suppressed_count`（期间被抑制轮数）都在涨 → **「抑制」不是丢弃，有据可查**，值班可区分「静默故障」和「已知持续故障的正常心跳间隔」。

**3. info 行不再误标 suppressed**（`_handle_result` 分支修复后复验）：

- 修复前（23:26 前日志）：`"level": "info", ..., "suppressed": true`——语义错误，info 根本不走去重，标 suppressed 是误导。
- 修复后（23:57 复跑）：全部 info 行 `"suppressed": false`，当日志志中 `info + suppressed:true` 的 42 条**全部为修复前时间戳**，修复后 0 条。
- 实现方式：info 分支**只调用 `should_alert` 用于探测恢复事件（resolved），但不给 result 赋 `suppressed`**；info 自身永不放行（`should_alert` 对 info 直接 return False）。

**4. resolved 分支实测**（mock `_send_notification` 抓输出）：

```
✅ [RESOLVED] l2_business_metrics: DSDE116 样本已恢复（12 个文件）（此前 CRITICAL）
（并触发一次推送调用）
```

---

## 五、怎么验收（复制即可复跑）

```bash
cd /home/super/workbuddy/fusion-trade

# 1) 反例自测 —— 期望「总计: 全绿 PASS」（4/4）
python3 scripts/dsde214/test_dedup_strategy.py

# 2) 生产单跑 —— 期望有 🔴 心跳放行 + 🔇 间隔内抑制 + info 行 suppressed:false
.venv/bin/python scripts/monitor_tasks.py --once | tee /tmp/dsde214_recheck.txt

# 3) 状态文件留痕 —— 期望 heartbeat_count / suppressed_count 同时存在
for f in data/monitor/alert_state/*.json; do echo "== $f"; cat "$f"; echo; done

# 4) 语法/导入自检（系统 python 无 psutil，用 venv）
.venv/bin/python -m py_compile scripts/monitor_tasks.py
```

---

## 六、未覆盖场景清单（§四-B 显式要求）

以下场景**本单未构造用例**，按当前实现的行为如实声明，不假装已验：

| # | 场景 | 当前行为（按代码推断，未实测） | 风险/备注 |
|---|---|---|---|
| U1 | **WARNING→恢复→WARNING** 的恢复事件 | 恢复时推 resolved（`previous_level=warning`），随后 WARNING 再犯按 30min 窗口判 | 未构造；逻辑与 R3 同路径，仅 previous_level 不同 |
| U2 | **心跳间隔内级别再降级/变化**（critical→warning→critical 快速摆动） | warning 分支会把 `last_level` 写为 warning、刷新 `last_alert_time` → 随后 critical 因 `last_level!='critical'` 立即首报 | 未构造；行为上「升级必报」成立，但 `heartbeat_count` 会重置为 0 再起步 |
| U3 | **状态文件损坏/截断** | `load()` try/except → 按无状态处理，**放行告警**（fail-open，宁多报不漏报） | 未构造故障注入；已打印告警状态读取失败 |
| U4 | **状态目录不可写**（权限/磁盘满） | `save()` try/except → 打印错误，判定已完成（本放行的仍放行，本抑制的仍抑制），只是不留痕 | 无持久化时每次「首报」判定，偏 alert-safe 方向 |
| U5 | **同一 task 多 metric 并发** | 状态文件按 `task+metric` 分文件（md5 截断 80 字符），互不干扰 | 并发写同一 metric 无文件锁；单 timer 单进程串行执行，现实路径不触发 |
| U6 | **`critical_heartbeat_hours: 0`（关闭心跳）** | elapsed < 0 恒 False → 每次都放行（最吵但最安全） | 未实测，纯数值分支 |
| U7 | **`resolve_notify: false`** | resolved 分支不放行，仅重置状态 | 未实测；当前生产配置为 true |
| U8 | **跨重启/跨天的长持续**（>24h CRITICAL） | 状态持久化在文件，重启后从文件读 `last_alert_time` 续算 | 生产已有 68.5h 连报案例的抑制日志（`04_critical_log_tail.txt`），但未构造 24h 级单测 |

---

## 七、数据口径声明（R1）

- **零造数**：R1/R2/R3 的告警序列由 `StaticClock` 注入时钟在测试进程内构造，**不写生产 `alert_state/`、不写监控日志**；沙箱用 `tempfile` 独立目录，结束即删。
- **零关告警**：无任何任务被 disabled、无阈值被放宽；「抑制」只作用于**重复推送**，日志每轮全量落盘（`data/monitor/logs/monitor_*.jsonl`），`suppressed` 字段如实标记。
- **零写生产库**：本单不触数据库；监控读取路径保持 `file:...?mode=ro`（yaml 头部硬边界未动）。

## 八、指标来源声明（R4）

不涉及 `indicators/`，未改任何指标计算与阈值数值。

## 九、未成交/未执行记录

无回测/信号。**应执行未执行**：无。

---

## 十、遗留与风险

1. **心跳间隔是按「上次告警时间」而非「故障开始时间」算**：若 CRITICAL 每次都间隔内被抑制，`last_alert_time` 不更新，心跳稳定每 1h 一次——符合预期；但若外部有人手工清状态文件，心跳计数会重置（从 1 重新数），计数语义是「连续第几次心跳」非「全局第几次」。
2. **R2 观察项**：WARNING 放行后 20min 升 CRITICAL，CRITICAL 放行时会把同一状态文件的 `last_alert_time` 刷为当前时刻、`last_level` 改 `critical` → 若此后 WARNING 再犯，30min 窗口从 CRITICAL 时刻起算。行为符合「升级优先」预期，但这是**共用状态文件**的副作用，未单独设计，QA 可关注。
3. **U5 文件锁缺失**：当前单进程 timer 串行跑，不构成现实风险；若未来并行化多个 monitor 进程，需补文件锁。
4. **未覆盖 8 场景**（§六 U1-U8）均为推断行为，未构造实测——**这是诚实的边界声明，不是遗漏的交付项**；若 QA（DS-QA-128）要求补测，按单追加。

---

## 附：验收门槛自核

**§四-A 正向门槛**

- [x] 去重策略配置落定（分级别 `warning_minutes` / 持续态 `critical_heartbeat_hours` / 恢复确认 `resolve_notify` 三维度齐全，yaml L12-22）
- [x] 与 `monitor_tasks.py` 实际逻辑一致（`AlertDedup.should_alert` L1037-1099 实现三维度，`MonitorRunner` 委托调用）
- [x] 老去重字段迁移说明（见 §二：`alert_dedup_minutes` → `alert_dedup.warning_minutes`，含代码回退兼容）

**§四-B 反例门槛**：R1/R2/R3 构造+输出齐全（§三表格 + `data/dsde214/01`），未覆盖场景清单已附（§六，8 条）。

**§六 禁止事项**：未改阈值 ✅ / 未关告警 ✅ / 未写生产库 ✅ / 未 `git add` ✅（待 PM 验收入库）。

——数据工程 · 2026-11-27 23:59 · DS-DE-214

---

## 更正注记（DS-DE-214 返工 R1，2026-11-28 10:2x，R7 仅追加不改原文）

> 依据 `复核报告-DS-QA-128`（FAIL，缺陷 2 条）与观察项 O-1/O-2。以下更正**覆盖原 §六 的对应推断**，原文保留备查。

- **更正 U2（原文："warning 分支会把 `last_level` 写为 warning"）**：原文与当时实现不符——窗口内被抑制的 WARNING 直接 `return False`，**不写状态**。已随返工修复：抑制分支现写入 `last_level='warning'` 与 `suppressed_count+1`（不刷新 `last_alert_time`），使随后的 CRITICAL 升级能立即放行。对应缺陷 1。
- **更正 U1（原文：恢复推 resolved 后 WARNING 再犯"按 30min 窗口判"）**：原文未说明 `resolved` 会把 `last_alert_time` 刷为恢复时刻，导致恢复后复发的 WARNING 被 30min 窗口吞。已随返工修复：`resolved` 时 `last_alert_time=None`，并新增 `last_resolved_time` 留痕。对应缺陷 2。
- 原 §三 四条用例仍有效；返工新增 R4/R5/R6 三条用例覆盖上述缺陷与状态损坏 fail-open（O-3），见 `交付-DS-DE-214-返工1-...md`。

——数据工程 · 2026-11-28 10:2x · DS-DE-214 返工 R1 更正注记
