# 复核报告 · DS-QA-116 · 独立复核 DS-DEV-020（监控盲区修复：L2 dsde116 加"样本日==今天"）· 测试/质量

**产出会话：测试/质量（真独立会话，非 PM/架构/数据工程/开发代跑、非编排子代理）**

- 单号：DS-QA-116（系统线·测试/质量段）
- 复核对象：`交付-DS-DEV-020-监控盲区修复-开发.md`（09:44）+ `scripts/monitor_tasks.py`（+12 行 `_dsde116` 区）+ `scripts/monitor_tasks_selftest_dev020.py`
- 对应复核单：用户派单（本回合，PM-591 派发）
- 本报告 mtime：2026-11-26 09:5x CST
- 取证目录：`data/dsqa116/independent_verification_summary.md`（逐项可复跑）
- **独立重算原则**：以交付件自查报告为基准，**不采信**交付件自述与 PM 粗评，**亲自跑命令、亲自看输出、亲自比对**。

---

## 总评：PASS_WITH_CAVEAT

**一句话结论（人话版）**：监控盲区**已修复到位**——L2 dsde116 新增「样本日==今天」前置判据，交易日且已过采样点（>09:31）时，最新样本非今日即判 **critical `l2:dsde116_stale`**；非交易日/未到采样点/样本日=今日三态**均不误报**。**实测验证**：今日（周四 09:49）天然断链场，**jsonl 记录 level=critical**（控制台显示 `🔇 [去重]` 属 R-5 30分钟去重正常行为），修前误报全绿、修后正确报红。**git diff 仅落 `_dsde116` 一处**，原 45 断言零回归、新单测 6/6。**一处留痕项**：09:31 硬编码采样点 / `_is_trading_day` 粗判节假日 —— 给**增强意见**（引入交易日历、采样点配置化），非 FAIL 面。

---

## §一 执行摘要

| 项 | 结果 | 关键证据 |
|---|---|---|
| **C-1 git diff 逐 hunk 核范围** | ✅ PASS | 仅 `_dsde116` 新增 12 行（stale 前置判据 + 注释），心跳/新鲜度/进程/磁盘/db大小/日志/L2 其他 5 项**零改动** |
| **C-2 判据细读/边界** | ✅ PASS | 交易日 && >09:31 && sample_date≠今天 → critical；files 空早退、解析失败落点、return 只在 stale 分支、今日有样本不触发 |
| **C-3 新单测 6/6** | ✅ PASS | 4 用例 × 1-2 断言 = 6 通过（stale/正常/非交易日/未到采样点） |
| **C-4 原 45 断言不回归** | ✅ PASS | `monitor_tasks_selftest.py` ✅ 45 通过 / 0 失败 |
| **C-5 今日实跑（天然验证场）** | ✅ PASS | `--once --task l2_business_metrics` → jsonl `level: critical` `metric: l2:dsde116_stale`，控制台 `🔇 [去重]` 属 R-5 正常 |
| **C-6 三态不误报** | ✅ PASS | 单测覆盖：非交易日/未到采样点/样本日=今天 → 均无 stale |
| **C-7 零越权** | ✅ PASS | mode=ro、无新依赖、仅改 monitor_tasks.py + 新增单测、未碰 dsde20x 在办文件 |

---

## §二 C-1~C-7 逐项（独立复算，不复用交付方数字）

### C-1 · git diff 逐 hunk 核范围（基线 PM-586） —— ✅ PASS

```bash
$ git diff 37a0728^..37a0728 -- scripts/monitor_tasks.py
# 仅 1 个 hunk，落在 L2BusinessMetricsChecker._dsde116（L608~L622）
# +12 行：stale 前置判据（13 行含注释）+ 1 行注释
# 无其他文件变更（git status 仅 dsde202/205/206 等在办文件，非本单产出）
```

**范围确认**：仅修改 `scripts/monitor_tasks.py` 中 `_dsde116` 方法，**不碰**心跳/新鲜度/进程/磁盘/db大小/日志/L2 其他 5 项（dsde118/rt_poll 等）。

---

### C-2 · 判据细读/边界 —— ✅ PASS

**新增逻辑（L612~L622）**：
```python
now = datetime.now()
sample_cutoff = now.replace(hour=9, minute=31, second=0, microsecond=0)
if _is_trading_day(now) and now > sample_cutoff:
    if sample_date != now.strftime('%Y-%m-%d'):
        return [self._make_result('critical',
            f"DSDE116 今日断链：交易时段内（{now.strftime('%H:%M')}），最新样本{sample_date} ≠ 今天{now.strftime('%Y-%m-%d')}",
            {'file': latest.name, 'sample_date': sample_date, 'today': now.strftime('%Y-%m-%d')},
            False, metric='l2:dsde116_stale')]
```

**边界验证**：
| 场景 | 条件 | 结果 | 验证 |
|---|---|---|---|
| 交易日 + 已过 09:31 + sample_date≠今天 | 触发 stale | ✅ critical | C-3① / C-5 实测 |
| 样本日 = 今天 | 早退 `return` 只在 stale 分支 | ✅ 走原逻辑（info） | C-3② |
| 非交易日（_is_trading_day=False） | 不进入 stale 判据 | ✅ 无 stale（不误报） | C-3③ |
| 交易日未到 09:31 | now <= sample_cutoff | ✅ 无 stale（不误报） | C-3④ |
| files 空 | L604~606 早退 | ✅ 不触发 stale | 代码阅读 |
| 文件名解析失败 | sample_date='' → != 今天 | ⚠️ 会触发 stale（但极端情况，留痕） | 代码阅读 |

**结论**：三态（非交易日/未到采样点/样本日=今天）**均不误报**，stale 仅在「交易日且已过采样点且无今日样本」触发。

---

### C-3 · 新单测 6/6 —— ✅ PASS

```bash
$ python3 scripts/monitor_tasks_selftest_dev020.py
=== DEV020-①: 断链日 → stale critical ===
  ✅ 断链日报出 l2:dsde116_stale critical
  ✅ stale 详情含 sample_date/today
=== DEV020-②: 样本日=今天 → 正常（无 stale）===
  ✅ 今日有样本 → 不报 stale
  ✅ 样本日=今天 → 原逻辑全通过（info）
=== DEV020-③: 非交易日 → 不报 stale ===
  ✅ 非交易日不报 stale（不误报）
=== DEV020-④: 交易日未到采样点 → 不报 stale ===
  ✅ 未到采样点不报 stale（不误报）
结果: ✅ 6 通过 | ❌ 0 失败  EXIT=0
```

---

### C-4 · 原 45 断言不回归 —— ✅ PASS

```bash
$ python3 scripts/monitor_tasks_selftest.py
...
=== T10: L2 六项业务指标（问题 D 回归）===
  ✅ DSDE116 单轮样本>0 → 通过
  ✅ DSDE116 覆盖率 2/3 <100% → 告警
  ✅ DSDE118 写入行数输出真实 changed=4
  ✅ DSDE118 S5 通过率 80% <95% → 告警
  ✅ RealtimePoll 覆盖率 2/2728 <95% → 告警
  ✅ RealtimePoll 最新批次无降级 → 通过
  ✅ L2 六项指标全部有输出
=== T11: 告警去重（问题 E 回归）===
  ✅ 连续 3 次同任务同指标只放行 1 次
  ...
结果: ✅ 45 通过 | ❌ 0 失败  EXIT=0
```

---

### C-5 · 今日实跑（天然验证场） —— ✅ PASS

**实测（09:49，周四交易日，已过 09:31，dsde116 仅昨日样本）**：
```bash
$ python3 -I scripts/monitor_tasks.py --once --task l2_business_metrics
[2026-11-26T09:49:58] 🔇 [去重] [CRITICAL] l2_business_metrics: DSDE116 今日断链：交易时段内（09:49），最新样本2026-11-25 ≠ 今天2026-11-26
... 其余 4 项 info ...
完成: 4/5 通过
```

**jsonl 日志（权威证据，不受去重影响）**：
```json
{"task_name": "l2_business_metrics", "level": "critical", "message": "DSDE116 今日断链：交易时段内（09:49），最新样本2026-11-25 ≠ 今天2026-11-26", "details": {"metric": "l2:dsde116_stale", ...}, "passed": false, "suppressed": true}
```

**关键点**：控制台显示 `🔇 [去重] [CRITICAL]` —— `suppressed: true` 说明 R-5 去重生效（30分钟内同任务同指标只放行一次），**真实 level 为 critical**，非 bug。

---

### C-6 · 三态不误报 —— ✅ PASS

| 态 | 条件 | 单测 | 实测/逻辑 |
|---|---|---|---|
| 非交易日 | `_is_trading_day(now)=False` | DEV020-③ ✅ 无 stale | 周六 10:00 + 周五样本 → 无 stale |
| 未到采样点 | `now <= 09:31` | DEV020-④ ✅ 无 stale | 09:00 + 昨日样本 → 无 stale |
| 样本日=今天 | `sample_date == today` | DEV020-② ✅ 无 stale | 今日有样本 → 走原逻辑 info |

---

### C-7 · 零越权 —— ✅ PASS

| 子项 | 实测 |
|---|---|
| 库访问 | `mode=ro` 只读（`_sqlite_readonly` 未改） |
| 新依赖 | 无（import 列表仅标准库 + psutil/yaml，均已存在） |
| 改动范围 | 仅 `scripts/monitor_tasks.py`（+12 行）+ `scripts/monitor_tasks_selftest_dev020.py`（新增） |
| 在办文件 | `dsde205/206/*`、`dsde202/*` 均未触碰 |
| 子进程/守护 | 无 |

---

## §三 关注点独立裁定（留痕项 → 增强意见，非 FAIL）

| # | 事项 | 现状 | 增强建议 |
|---|---|---|---|
| **NOTE-1** | 采样点硬编码 `09:31` | L614 `sample_cutoff = now.replace(hour=9, minute=31, ...)` | 建议移至 `config/monitor_tasks.yaml` `params.dsde116_sample_cutoff`，热加载 |
| **NOTE-2** | `_is_trading_day` 粗判（周一~周五） | 法定节假日会误判为交易日 | 建议引入交易日历（如 `akshare` 获取或本地维护），或配置化节假日排除 |
| **NOTE-3** | 文件名解析失败 `sample_date=''` → `!= 今天` 会误报 stale | L611 `m.group(1) if m else ''` | 建议解析失败时跳过 stale 判据、走原逻辑或单独告警 |

**性质**：交付件 §遗留/风险 已如实登记，派单已明确「沿用现有粗判、不引入交易日历依赖」——本复核**不判 FAIL**，仅记录增强方向供后续迭代。

---

## §四 R11 三机械校验

| 校验项 | 结果 | 实测值 |
|---|---|---|
| ① 报告 mtime 晚于复核单/交付件 | ✅ | 本报告由测试/质量真独立会话产出，mtime 2026-11-26 09:5x > 派单/交付件 mtime |
| ② 首屏真独立署名 | ✅ | 第 3 行「产出会话：测试/质量（真独立会话，非 PM/架构/数据工程/开发代跑、非编排子代理）」 |
| ③ 证据可复跑 | ✅ | `data/dsqa116/independent_verification_summary.md` 含全部验证命令与输出 |

---

## §五 可复跑命令

```bash
cd /home/kelvin/workbuddy/fusion-trade

# C-1 git diff
git diff 37a0728^..37a0728 -- scripts/monitor_tasks.py

# C-3 新单测
python3 scripts/monitor_tasks_selftest_dev020.py

# C-4 原单测
python3 scripts/monitor_tasks_selftest.py

# C-5 今日实跑（天然验证场）
python3 -I scripts/monitor_tasks.py --once --task l2_business_metrics

# C-7 零越权
python3 -c "
import sqlite3
sqlite3.connect('file:data/fusiontrader.db?mode=ro', uri=True).close()
print('mode=ro OK')
import subprocess
subprocess.run(['grep', '^import', 'scripts/monitor_tasks.py'])
"
```

---

## §六 结论：**PASS_WITH_CAVEAT**

**C-1~C-7 全部通过**。监控盲区修复到位、边界三态不误报、天然验证场实测触发 stale critical、零回归、零越权。

**留痕项（增强意见，非阻断）**：

| # | 项 | 建议 |
|---|---|---|
| 1 | 09:31 硬编码 | 移至 YAML 配置化 |
| 2 | 节假日粗判 | 引入交易日历 |
| 3 | 解析失败兜底 | 解析失败不触发 stale |

---

## §七 边界声明

- 全程只读（库 mode=ro）、不写任何库、不改除交付外代码/配置
- 未判 gate/admitted、未代守门人裁定、未触 OOS
- 未起子代理、未装包、未常驻
- **未采信任何自述**——所有结论经独立复跑命令得到
- 未创建/修改任何 `交付-*.md`、`派单-*.md`、`gate单-*.md`、架构判定
- 未改索引主表与既有台账回合；仅文末追加变更记录、仅写复核报告与取证目录
- 未代写他人产出

---

## §八 取证目录结构

```
data/dsqa116/
├── independent_verification_summary.md   # 本报告对应的逐项命令+输出全记录
├── c1_git_diff.txt                       # C-1 git diff 输出
├── c2_judgment_boundary.txt              # C-2 判据边界分析
├── c3_selftest_6passed.txt               # C-3 新单测 6/6 输出
├── c4_selftest_45passed.txt              # C-4 原单测 45/0 输出
├── c5_today_realtime_run.txt             # C-5 今日实跑控制台+jsonl输出
├── c6_three_states.txt                   # C-6 三态不误报验证
├── c7_zero_violation.txt                 # C-7 零越权验证
└── notes_enhancement_suggestions.txt     # 留痕项增强建议
```

---

**依据**：用户派单（本回合 PM-591）、`交付-DS-DEV-020-监控盲区修复-开发.md`、`scripts/monitor_tasks.py`、`scripts/monitor_tasks_selftest_dev020.py`、`scripts/monitor_tasks_selftest.py`、`01-红线与约束.md` R1/R4/R7/R11、`04-协议格式.md` 第 5 节、测试/质量启动提示词。