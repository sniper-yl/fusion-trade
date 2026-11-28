# 复核报告：DS-QA-129 独立复核 DS-DE-214 返工 R1（告警去重策略定版）

```
【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：DS-DE-214 返工 R1（索引 #446，入库提交 9ee5944）
对应复核单：复核单-DS-QA-129-独立复核-DS-DE-214返工1-告警去重策略定版-测试质量.md（PM-680，mtime 2026-11-28 12:18:15）
本报告 mtime：首次落盘 2026-11-28 12:42:54（后续校订会顺延，均晚于复核单 12:18:15）
复核范围：复核单 §二 A–E 全部必验点 + §三 必答三问 + §四 过程合规
```

---

## 〇、结论摘要（先行）

**总评：PASS_WITH_CAVEAT（放行，附 1 条须更正的声明失实 + 1 条过程缺陷）。红线触碰 0 条，功能缺陷 0 条，回归 0 条。**

| 项 | 结果 | 关键证据 |
|---|---|---|
| QA-128 缺陷 1（快速摆动升级被吞） | **已修复** | 自造例 `[T,T,F,F,T]`，t=30 升级放行；交付 R4 `[T,T,F,T]` |
| QA-128 缺陷 2（WARNING 恢复后复发被吞） | **已修复** | 自造例 `WARN@0→resolved@5→WARN@5→CRIT@6` 全放行；交付 R5 `[T,T,T]` |
| B1 交付用例 | **7/7 PASS**（独立复跑） | 与交付件 §2/§8.4 一致 |
| B2 自造 3 例 | **3/3 PASS** | 见 §二.2 |
| C1–C6 语义不回归 | **6/6 PASS** | 心跳/WARNING 窗口/info/关闭恢复/损坏/心跳 0 全保持 |
| D1/D2 变异 | **均被交付用例捕获** | 删 `last_level` → R4 FAIL；改回 `now` → R5 FAIL |
| E1/E2/E4 范围 | 通过 | yaml diff 为空、`enabled: false` 计数 0、本返工仅 2 代码文件 + 原交付 R7 注记 |
| **E3 `--once` exit 码** | **交付件声明失实** | 实测 `EXIT=1`（21/24，3 条既有 CRITICAL），交付件写 `EXIT=0` → **CAVEAT-1** |
| **G-1 过程缺陷** | **登记** | 返工内容 10:25 先于返工单落盘（12:18），时序倒挂约 8h；不倒填、不据此否定内容 |

---

## 一、A 三机械

### 1. mtime 时序

```bash
$ ls -l --time-style=full-iso 虚拟团队/流转/返工单-DS-DE-214-*.md \
    虚拟团队/流转/交付-DS-DE-214-返工1-*.md 虚拟团队/流转/复核单-DS-QA-129-*.md
-rw-rw-r-- 1 super super  2834 2026-11-28 12:18:17 返工单-DS-DE-214-续令①-...md
-rw-rw-r-- 1 super super  4605 2026-11-28 12:18:15 复核单-DS-QA-129-...md
-rw-rw-r-- 1 super super 12281 2026-11-28 12:17:57 交付-DS-DE-214-返工1-...md
```

首次落盘 mtime 实测（**晚于复核单 12:18:15**；后续校订仅顺延）：

```bash
$ ls -l --time-style=full-iso 虚拟团队/流转/复核报告-DS-QA-129-*.md
-rw-rw-r-- 1 super super 2026-11-28 12:42:54 复核报告-DS-QA-129-...md
```

### 2. 首屏署名

首屏已写「产出会话：测试/质量（独立会话，首次）」+ 复核对象 + 对应复核单；本报告为本会话独立撰写，无 PM/数据工程代写。

### 3. 可复跑证据

- 交付用例：`.venv/bin/python scripts/dsde214/test_dedup_strategy.py`（§二.1）；
- 自造用例：`/tmp/dsqa129/harness.py`（构造代码内嵌 §二.2/§三）；
- 变异测试：`/tmp/dsqa129/mutation_test.py`（锚点与结果见 §四）；
- 代码差异：`git diff 2abecfe..HEAD -- scripts/monitor_tasks.py`（仅 2 处，见 §五.1）。

---

## 二、B 正向

### 1. B1 独立执行交付用例 → 7/7 PASS（EXIT=0）

```bash
$ .venv/bin/python scripts/dsde214/test_dedup_strategy.py; echo EXIT=$?
  test_r1_critical_persistent_3h: PASS      test_r2_warning_then_critical: PASS
  test_r3_resolve_then_recur: PASS          test_extra_warning_window: PASS
  test_r4_fast_oscillation: PASS            test_r5_warning_resolve_recur: PASS
  test_r6_state_corruption_fail_open: PASS
总计: 全绿 PASS   EXIT=0
```

### 2. B2 自造 ≥3 例（注入时钟 + /tmp 状态目录，全部直接调用生产 `AlertDedup`）

**B2-1 `warning@0 → critical@5 → warning@10 → warning@20 → critical@30` → PASS**

```python
seq = [(0,'warning'), (5,'critical'), (10,'warning'), (20,'warning'), (30,'critical')]
for m, lv in seq:
    clock.t = BASE + timedelta(minutes=m)
    out.append(eng.should_alert(CheckResult(task_name='qa129_task', check_type='QA',
        timestamp='...', level=lv, message=lv, details={'metric':'m1'}, passed=False)))
```

```
  t=+ 0min warning  -> ALERT
  t=+ 5min critical -> ALERT
  t=+10min warning  -> SUPPRESS
  t=+20min warning  -> SUPPRESS
  t=+30min critical -> ALERT        ← 两次抑制后升级仍放行
  suppressed_count=2
  => PASS
```

**B2-2 `warning@0 → resolved@5 → warning@5(同分钟) → critical@6` → PASS**

```
  t=+0min warning -> True
  t=+5min resolved -> True (resolved=True)
  t=+5min warning(复发) -> True     ← 同分钟复发不被吞
  t=+6min critical -> True
  last_resolved_time=2026-11-28T09:05:00
  => PASS
```

**B2-3 `critical@0 → critical@30 → critical@70 → critical@130`（心跳 1h）→ PASS**

```
  t=+  0min critical -> ALERT
  t=+ 30min critical -> SUPPRESS
  t=+ 70min critical -> ALERT
  t=+130min critical -> ALERT
  suppressed_count=1 heartbeat_count=3
  => PASS（放行点 0/70/130，符合期望）
```

---

## 三、C 语义不回归（6/6）

| # | 用例 | 实测 | 判定 |
|---|---|---|---|
| C1 | 持续 CRITICAL 3h（+30min 插一次） | `[True,True,True,True]`、mid=False | ✅ 心跳语义保持 |
| C2 | WARNING 窗口内重复（0/10/20/35min） | `[True,False,False,True]`，`suppressed_count=2`，`last_alert_time=09:35`（抑制不刷新推送时刻） | ✅ 窗口语义保持、抑制≠丢弃 |
| C3 | info 行 suppressed、是否推送（`_handle_result` 真实路径，LOG_DIR→/tmp） | info 2 行 `suppressed=[False,False]`；推送 2 次（critical + resolved） | ✅ info 不告警、不误标 |
| C4 | `resolve_notify=false` | 返回 False、无 `resolved`、`last_level/last_alert_time` 清空 | ✅ |
| C5 | 状态文件截断 | 打印 `告警状态读取失败（按无状态处理，放行告警）`，放行 | ✅ fail-open |
| C6 | `critical_heartbeat_hours=0` | 0/5/10min 全放行 | ✅ |

---

## 四、D 用例有效性（变异）

基线：交付 7 用例全 PASS。变异在 `/tmp` 副本注入，**只替换 import 行使交付用例指向变异模块**：

| 变异 | 锚点 → 注入 | 结果 |
|---|---|---|
| D1 删抑制分支 `last_level` | 删除 `state['last_level']='warning'`（保留 `suppressed_count+1`） | `test_r4_fast_oscillation: FAIL`，其余 6 例 PASS，rc=1 → **可捕获** |
| D2 resolved 改回 now | `state['last_alert_time']=None` → `now.isoformat(...)` | `test_r5_warning_resolve_recur: FAIL`，其余 6 例 PASS，rc=1 → **可捕获** |

**D3**：交付用例 [L40](file:///home/super/workbuddy/fusion-trade/scripts/dsde214/test_dedup_strategy.py#L40) 为 `from scripts.monitor_tasks import AlertDedup, CheckResult`，直接调用生产实现，非复制品；时钟 `StaticClock` 注入、状态目录 `tempfile` 沙箱，未 mock datetime 模块。

---

## 五、E 边界与范围

### 1. E1/E2 配置与阈值零改动

```bash
$ git diff 2abecfe..HEAD -- config/monitor_tasks.yaml | wc -l
0
$ grep -c 'enabled: false' config/monitor_tasks.yaml
0
$ git diff 2abecfe..HEAD -- scripts/monitor_tasks.py   # 仅 2 处
-                state['last_alert_time'] = now.isoformat(timespec='seconds')     # resolved
+                state['last_alert_time'] = None
+                state['last_resolved_time'] = now.isoformat(timespec='seconds')
...
-                return False  # 去重窗口内...
+                state['last_level'] = 'warning'
+                state['suppressed_count'] = int(state.get('suppressed_count', 0)) + 1
+                self.save(result.task_name, metric, state)
+                return False
```

`warn_*`/`crit_*` 阈值、任务 enable 状态均未触及。

### 2. E3 只读与 `--once` 退出码（**声明失实，CAVEAT-1**）

```bash
$ NOTIFY_CMD=/bin/true .venv/bin/python scripts/monitor_tasks.py --once; echo EXIT=$?
...
完成: 21/24 通过
EXIT=1
DB_BEFORE: data/fusiontrader.db 4045877248 1795796243
DB_AFTER : data/fusiontrader.db 4045877248 1795796243  → diff 为空（零写库成立）
```

- **零写库成立**（size+mtime 前后一致）；
- 但**交付件 §四/§八 写「EXIT=0」与实测不符**：`main()` [L1245](file:///home/super/workbuddy/fusion-trade/scripts/monitor_tasks.py#L1245) 为 `sys.exit(0 if all(r.passed) else 1)`，21/24 通过必然退出 1。原因是 3 条既有 CRITICAL（`stock_disclosure_schedule` 陈旧、`stock_l4_fund_flow_eastmoney` 滞后、`DSDE116` 无样本）未解除，**与本返工无关**，但"exit 0"的书面声明不成立。

### 3. E4 改动范围

`git show --stat 9ee5944` = 14 文件：本返工相关 3 处（`monitor_tasks.py` +12/−3、`test_dedup_strategy.py` +92/−1、原交付件末尾 +12 行 R7 注记），其余为 DE-215/DE-217 交付、QA-128 报告补库、台账/索引 —— commit message 已逐项声明，属 PM 多单合并入库，**本返工无未声明改动**（登记 O-1）。

---

## 六、必答三问

1. **快速摆动第二次升 CRITICAL 还会不会被吞？** → **不会**。`[T,T,F,F,T]`，抑制后升级仍放行；交付 R4 亦过。
2. **WARNING 恢复后 10min 内复发还会不会被吞？** → **不会**。resolved 置 `last_alert_time=None`，同分钟复发也放行；交付 R5 亦过。
3. **有没有把「持续 CRITICAL 心跳」「WARNING 窗口」改坏？** → **没有**。C1/C2 实测保持；30min 窗口内重复仍抑制且 `suppressed_count` 累计；心跳 1h 仍每 1h 放行。

---

## 七、过程合规

### G-1 返工单事后补签、时序倒挂（过程缺陷，独立登记，不计功能缺陷）

| 事件 | 时间 | 证据 |
|---|---|---|
| 返工交付内容落盘 | **2026-11-28 10:25**（DE-203） | 交付件头注 + 台账 DE-203 |
| 返工单签发声明 / 文件 mtime | 12:11 / **12:18:17** | `ls -l` 实测 |
| 复核单 mtime | 12:18:15 | `ls -l` 实测 |

即：**返工在正式返工单落盘前约 8 小时已执行**（"无正式派单先行返工"）。按复核单 §四与本单头注：**本复核不据此判定交付无效、不在时序上倒填**；仅登记 G-1，由 PM 决定流程处置。附带事实：返工单文件 mtime（12:18:17）晚于复核单（12:18:15）。

---

## 八、红线与约束（独立复核）

| 红线 | 判定 | 依据 |
|---|---|---|
| R1 禁造数 | 通过 | 用例序列由注入时钟在测试进程构造，/tmp 沙箱，零写生产状态/库 |
| R2 滑点 | 不适用 | 无回测/信号 |
| R3 迭代轮数 | 不适用 | 非策略线 |
| R4 指标共用 | 通过（未触） | diff 未改 `indicators/` |
| R5 双管线 | 不适用 | 单管线期 |
| R6 因子上限 | 不适用 | 无因子 |
| R7 更正注记 | 通过 | 原交付件末尾 R7 只增不改（+12 行，已入库 9ee5944），U1/U2 更正到位 |
| R8/R9/R10 | 不适用 | 无开仓/成交/模拟盘 |
| R11 独立复核 | 通过 | 本报告由测试/质量会话独立产出 |
| R11.1 首屏三要素+mtime | 通过 | 见 §一 |
| R12 编号前缀 | 不适用 | 系统线 `DS-DE-214` |

| 约束 | 判定 | 说明 |
|---|---|---|
| C1 技术栈 | 符合 | 纯 Python + YAML，无新增技术栈 |
| C2 存储口径 | 符合 | 状态文件为本地 JSON |
| C3 指标层 | 不适用 | 未触 `indicators/` |
| C4 可见性 | 不适用 | 监控内部策略 |
| C5/C6 | 不适用 | 无 IS / 非策略线 |
| C7 降级显式告知 | 符合 | `suppressed` 如实标记，抑制不隐藏日志 |
| C8 依赖 | 符合 | 无新增依赖 |

**数据抽查 / 指标抽查 / 口径校验抽查**：本单为监控配置+去重逻辑，无落库数据、无指标重算对象 → **三项不适用**（不以"不适用"充当通过）。替代抽查：生产 `data/monitor/alert_state/` 3 个状态文件逐字段读取，`heartbeat_count`/`suppressed_count` 与日志 `🔇` 方向一致。

---

## 九、观察项（不阻断）

- **O-1 多单合并入库**：9ee5944 含 14 文件，本返工 3 处外均为他单交付/报告补库，commit message 已声明；建议后续按单分提交（仅建议，不判夹带）。
- **O-2 R7 注记时间精度**：注记落款写「10:2x」，未精确到分钟（交付件主时间 10:25 精确，符合要求）。
- **O-3 修复的已知副作用**：快速摆动场景下，同一小时内可能出现第二次 CRITICAL 推送（"宁可多报"）；交付件 §六.2 已声明，可接受。
- **O-4 并发无文件锁**（U5，预存在，超本单范围）。
- **O-5 `--once` 的 3 条 `🔇 CRITICAL`**：均因 timer 5min 前刚推送、仍在 1h 心跳间隔内，属预期，非静默。

---

## 十、边界自证

- 未修改任何仓库源文件/交付件/配置；未写生产库（DB size+mtime 前后一致）；未启停 systemd（仅 `systemctl is-active` 查状态）；未 `git add`/`commit`/`push`；未改 QA-128 复核报告。
- 允许范围内实跑一次 `--once`（`NOTIFY_CMD=/bin/true`，不真实推送），仅监控自身日志与 `data/monitor/alert_state/` 计数变化。
- 新增文件仅本报告 + 台账追加；`/tmp/dsqa129/*` 为临时证据，关键构造已内嵌。

**结论：PASS_WITH_CAVEAT** —— 两条缺陷真实修复且无回归，变异可捕获；须由数据工程对「`--once` EXIT=0」声明追加 R7 更正（CAVEAT-1），G-1 过程缺陷由 PM 处置。

---

*测试/质量 · 2026-11-28 · DS-QA-129 · 独立复核 PASS_WITH_CAVEAT · 红线 0 · 功能缺陷 0 · CAVEAT 1（exit 码声明失实）· 过程缺陷 G-1（返工单事后补签）*
