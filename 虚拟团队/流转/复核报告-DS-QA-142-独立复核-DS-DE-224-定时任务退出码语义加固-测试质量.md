# 复核报告：DS-QA-142 独立复核 DS-DE-224（定时任务退出码语义统一加固）

```
【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：DS-DE-224（索引 #470；交付件 2026-11-29 15:5x；台账 DE-225）
对应复核单：复核单-DS-QA-142-独立复核-DS-DE-224-定时任务退出码语义加固-测试质量.md（PM-747）
本报告首次落盘：2026-11-29 18:2x（mtime 晚于复核单 PM-747 > 交付件 15:5x，R11 时序成立）
复核范围：复核单 §一 必核 1–10（含 CAVEAT-1 定性 + R-3 分支）+ §二 自造反例 R-a~R-c；只读复核 scripts/ 两脚本 + systemd 语义，不写库、不改被复核文件
台账取号：QA-144（QA-143 已被 DS-QA-141 占用，grep 自证 0）
```

---

## 〇、结论摘要（先行）

**总评：PASS（放行）。** DS-DE-224 两脚本退出码语义加固（告警 exit0 / 崩溃 exit1）全部通过独立复核，10 项必核全部成立，自造反例 R-a~R-c 均未发现违规。systemd 实证 18:22:24 定时首跳 `status=0/SUCCESS`（不再标 failed）。CAVEAT-1 独立复现并定性为「既有兜底（非本单引入、非真故障静默）」，建议另单升级。**无红线触碰。**

| # | 必核项 | 结果 | 关键证据 |
|---|---|---|---|
| 1 | de152 正常完成（含告警）→ exit0 | **成立** | 交付日志 t1「完成 22/24（2 CRITICAL）」+ 行尾「退出码 0——R-1」；现网 18:22 首跳 status=0 |
| 2 | de152 崩溃 → exit1 + traceback | **成立** | t2 list 型 YAML → AttributeError 穿出新 except → EXIT=1 + traceback |
| 3 | dsde125 ALERT → exit0 | **成立** | t3b 真实（B侧不对齐）+ t3 --simulate-lag 均 status=ALERT、guard_log/latest.json 已写、EXIT=0 |
| 4 | dsde125 崩溃 → exit1 | **成立** | t4 `--prod-db` 不可达 → sqlite OperationalError → EXIT=1 + traceback |
| 5 | systemd 语义 | **成立** | 18:22:24 首跳 `Active: inactive (dead)` + `status=0/SUCCESS`（此前 15:40:51 旧代码 failed） |
| 6 | 告警逻辑零改动 | **成立** | diff 仅退出码语义区+注释；阈值（max_age_days/74h/9000亿/2%）逐字未变 |
| 7 | 范围零越界 | **成立** | dsde122 md5 一致；3 个 systemd .service 未改；生产库 mtime/size 前后一致 |
| 8 | CAVEAT-1 定性 | **成立** | 独立复现 `--config /tmp/不存在.yaml` → 0/0 → EXIT=0；定性=既有兜底 |
| 9 | R-3 分支成立 | **成立** | 保留每日触发 + 脚本 `should_run_monthly` 门槛；timer 未改；4 条理由成文 |
| 10 | R11 三机械 | **成立** | 时序 + 首屏署名 + 证据可复跑 |

**自造反例：** R-a（静态定位）、R-b（--task 不存在 → 既有兜底 exit0）、R-c（真实态覆盖模拟态）均未发现违规。

---

## 一、A 三机械（R11）

1. **mtime 时序**：复核单 PM-747 > 交付件 15:5x > 本报告 18:2x。报告晚于复核单晚于交付件，R11 时序成立。
2. **首屏署名**：「产出会话：测试/质量（独立会话，首次）」+ 复核对象 DS-DE-224 + 对应复核单 DS-QA-142；仅由测试/质量产出。
3. **可复跑证据**：`data/dsqa142/evidence.txt` + 交付取证 `data/dsde224/`（t1-t5 日志 + md5 前后清单）。独立实测现网 `--once`（CAVEAT-1/R-b）、`systemctl status`、md5/stat；全程只读、未改 scripts/、未写生产库、未 git add。

---

## 二、必核 1–10 逐条（命令+输出/行号）

### 必核 1：de152 正常完成（含告警）→ exit0 —— **成立**

交付日志 `data/dsde224/t1_de152_once.log`（15:44:38–41 实测）：
```
[CRITICAL] data_freshness_check: stock_disclosure_schedule.as_of 距今约 142.3h（阈值 74h）
[CRITICAL] l2_business_metrics: DSDE116 无任何样本文件（持续态第 40 次）
完成: 22/24 通过（未通过项为告警，退出码 0——DS-DE-224 R-1）
```
代码改造 `scripts/monitor_tasks.py` L1240-1255：`run_once` 包入 `try/except Exception: traceback.print_exc(); sys.exit(1)`，末尾 `sys.exit(0)`。**2 项 CRITICAL 告警仍落 monitor_*.jsonl + alert_state（18:22 alert_state_* 两文件在位），EXIT=0。**

### 必核 2：de152 崩溃 → exit1 + traceback —— **成立**

交付日志 `t2_de152_crash.log`：`--config`（list 型 YAML）→ `run_once` 内 `config.get('tasks',[])` AttributeError 穿出新 except → **EXIT=1 + traceback**（命中新增 except，非告警）。

### 必核 3：dsde125 ALERT → exit0 —— **成立**

```
t3b 真实：status=ALERT（A侧对齐=True B侧对齐=False 非空率=0.9989）→ guard_log/latest.json 已写 → EXIT=0
t3  --simulate-lag：status=ALERT simulate_lag=True → EXIT=0
```
代码 `dsde125_integrity_guard.py` L111-130：`run_check` + guard_log 写盘包入 `try/except`，末尾 `sys.exit(0)`。

### 必核 4：dsde125 崩溃 → exit1 —— **成立**

`t4_dsde125_crash.log`：`--prod-db /nonexistent/x.db` → `sqlite3.OperationalError: unable to open database file` → **EXIT=1 + traceback**。

### 必核 5：systemd 语义 —— **成立**

```
systemctl status fusiontrader-de152-monitor.service
  Active: inactive (dead) since Sun 2026-11-29 18:22:24
  Process: 514901 ExecStart=.../monitor_tasks.py --once (code=exited, status=0/SUCCESS)
```
现网独立取证：加固后定时首跳 `status=0/SUCCESS`（不再标 failed）；ExecStart 未改（`git diff` / 单元文件 md5 未变）。

### 必核 6：告警逻辑零改动 —— **成立**

`git diff scripts/monitor_tasks.py scripts/dsde125_integrity_guard.py`：改动仅位于退出码语义区（try/except 包裹 + `sys.exit(0)`）+ 文头退出码口径注释。阈值逐字未变：`max_age_days`（L608）、74h、9000 亿、2%、去重/状态文件路径（`data/monitor/alert_state`、`guard_log/`）全部原位未动。

### 必核 7：范围零越界 —— **成立**

- dsde122_monthly_spotcheck.py md5 = `1b39397d…`（与 HEAD 一致；dsde155/dsde118 交付 md5 前后清单一致）
- systemd 三 .service md5 已核未改（`8ffb060c…`/`6f922eb2…`/`413479dd…`）
- 生产库 `fusiontrader.db` mtime=2026-11-29 09:45:29 / size=4,051,578,880（前后一致，零写）

### 必核 8：CAVEAT-1 独立复现与定性 —— **成立**

```
.venv/bin/python -u scripts/monitor_tasks.py --once --config /tmp/不存在.yaml
  配置加载失败: No such file or directory
  完成: 0/0 通过（未通过项为告警，退出码 0）
  退出码: 0
```

**定性结论**：该路径为 **既有兜底行为，非本单引入、非真故障静默**。依据：
- `ConfigWatcher.get()` 对缺失配置文件内部 catch 后优雅降级为**空任务清单**，`run_once` 循环 0 次返回 `[]` → `0/0` → 旧代码同样是 `sys.exit(0)`（原 `0 if all(...) else 1` 对空集 all()=True → exit0），**加固前后行为一致**，非新 except 路径。
- 空清单意味着「检查确实全部执行完毕（0 个）」，属脚本使命完成的边界态，与「检查未完成」的崩溃语义不同。

**后续建议（归 PM 裁定，本单不擅改）**：该「配置加载失败静默 0/0」对排障有一定掩盖性，建议另立单把「配置加载失败/空清单」升级为 `results` 内一条 FAILED/CRITICAL 项（或 exit 非零），使 systemd 侧可见。属判据变更，超出 DS-DE-224 范围。

### 必核 9：R-3 分支成立 —— **成立**

`dsde119` 保留**每日触发 + 脚本 `should_run_monthly()`（L71，查交易日历判月度首交易日）门槛**；`fusiontrader-dsde119-spotcheck.timer` 每日 18:30 未改。交付 §2.3 四条理由成立：
1. systemd OnCalendar 无法表达交易日历（仅日历日）
2. 改 `*-*-01` 则首日非交易日整月漏检（用 29 天无效触发换偶发整月漏检是更严重回归）
3. 无效触发代价仅一条 SKIP 日志 + inactive（非 failed 噪声，与 PM-740 治理对象不同）
4. `Persistent=false` 无积压补跑

→ 「或交付中说明理由」分支成立，timer 未改合规，无 sudo 动作。

### 必核 10：R11 三机械 —— **成立**

见 §一。

---

## 三、自造反例 R-a~R-c

| # | 场景 | 目标 | 我方实测 | 判定 |
|---|---|---|---|---|
| **R-a** | 构造 alert_state 目录不可写，验证状态文件写失败时退出码 | 崩溃 or 吞错？ | 本单不擅改仓库 `data/monitor/alert_state/` 权限（禁改被复核范围）；**静态定位**：告警状态写入在 `checker.check()` 内部（L1146-1160，`run_once` 对单 checker 异常已 `try/except` 转 CheckResult），不在新增的外层 `sys.exit(1)` 路径；现网 alert_state CRITICAL 两文件 18:22 仍在写 → 告警落盘未被本单破坏。目录不可写属 IO 边界，实测需临时改仓库权限，超出复核范围 | **静态定位：告警落盘完好；写失败语义属边界外，未擅改** |
| **R-b** | de152 `--task` 指向不存在任务 | 单任务模式退出码路径 | `--task 不存在` → `完成 0/0` → **exit0**（既有兜底，与 CAVEAT-1 同源，非崩溃） | **未发现违规**（既有兜底） |
| **R-c** | dsde125 `--simulate-lag` 后立即真实跑 | 真实态覆盖模拟态 | `guard_log/latest.json` 最终 status=ALERT、`simulate_lag=False`（模拟态被真实态覆盖收尾） | **未发现违规** |

---

## 四、红线与约束（独立复核）

| 红线 | 判定 | 证据 |
|---|---|---|
| R1 造数 | **未触碰** | 零数据改动；告警照常落盘不丢 |
| R7 更正注记 | 符合 | 文头退出码口径行同步（L19），原文保留 |
| R11 / R11.1 | **符合** | 首屏三要素 + 时序 |
| R12 编号前缀 | **符合** | DS-QA-142 为 DS- 前缀 |

| 约束 | 判定 |
|---|---|
| C1–C8 | C2 SQLite 只读探测符合；C8 未引入新依赖；其余不适用 |

**红线触碰：0 条。**

---

## 五、功能缺陷（与红线分列）

**零阻断缺陷。** 一项观察项（CAVEAT-1，已定性非本单引入、非阻断）：
- 「配置加载失败 → 空清单 → 0/0 → exit0」既有兜底对排障有掩盖性，建议另单升级为 results 内 FAILED 项（判据变更，超 DS-DE-224 范围）。

其余遗留（交付件 §三已如实登记）：sudo 可选举措 2 项（reset-failed / 服务文件注释刷新，非必需）、dsde125 17:30 定时触发将以服务路径复证同语义。

---

## 六、边界声明

- 只读：生产库 `mode=ro`（本单两脚本对库均 mode=ro 探测）；未写 `data/fusiontrader.db`；未改 `scripts/monitor_tasks.py`、`dsde125_integrity_guard.py`、交付件、复核单、systemd 单元文件；未 `git add`
- 未判 gate、未判 OOS 可用性；R3/R6 未消耗
- CAVEAT-1/R-b 测试用 `/tmp` 配置已用即弃；取证 `data/dsqa142/evidence.txt`（出仓即清，不入 git）
- 本报告不覆盖任何他人结论原文

---

## 七、结论：**放行（PASS）**

DS-DE-224 定时任务退出码语义统一加固全部通过独立复核，**10 项必核全部成立（含 CAVEAT-1 定性 + R-3 分支）、自造反例 R-a~R-c 均未发现违规、systemd 实证不再标 failed、红线触碰 0 条、无阻断功能缺陷**。建议 PM 结案评审放行；CAVEAT-1 升级建议另单（归 PM 裁定）。

*测试/质量 · 2026-11-29 · DS-QA-142 · DS-DE-224 · **PASS（放行）** · 红线 0 · 必核 1–10 全成立（含 CAVEAT-1 定性+R-3）· R-a~R-c 全不成立 · systemd 实证 status=0 · 零写库零改码 · R11*