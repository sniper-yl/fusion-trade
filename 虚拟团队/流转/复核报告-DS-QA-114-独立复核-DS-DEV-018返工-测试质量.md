# 复核报告 · DS-QA-114 · 独立复核 DS-DEV-018 返工（心跳三态 + 交易时段判据）· 测试/质量

**产出会话：测试/质量（真独立会话，非 PM/架构/数据工程/开发代跑、非编排子代理）**

- 单号：DS-QA-114（系统线·测试/质量段）
- 复核对象：`交付-DS-DEV-018返工-心跳三态与交易时段判据-开发.md`（PM 代执行，方案 B 追认）+ 改动文件（`scripts/monitor_tasks.py` 心跳 oneshot 分支 + 实时库时段判据；`scripts/monitor_tasks_selftest_rework.py` 单测 17 用例；`data/dsdev018_rework/first_run_after_fix.log` 实跑日志）
- 对应复核单：用户派单（本回合）
- 本报告 mtime：2026-11-26 02:5x CST
- 取证目录：`data/dsqa114/independent_verification_summary.md`（逐项可复跑）
- **独立重算原则**：以交付件自查报告为基准，**不采信**交付件自述与 PM 粗评，**亲自跑命令、亲自看输出、亲自比对**。

---

## 总评：PASS_WITH_CAVEAT

**一句话结论（人话版）**：返工两大分支**全部修到位**——① oneshot 首装当日“首触未到”不再误报 CRITICAL，改判 INFO「首次触发待定 NEXT=...」且**正确读 `NextElapseUSecRealtime` 属性**（原用 `NextElapseUSec` 返回空串会误判）；② 实时库心跳区分交易时段（09:25~15:05）vs 非交易时段，02:23 非交易时段无当日数据改判 INFO「属预期」。**实测验证**：5 个已装 oneshot 全 INFO 首触待定、**0 条 CRITICAL**；单测 17/0 覆盖三态+交易时段；全量 --once 完成 **24/25 通过**（唯一非 INFO=东财 WARNING 保留）。**一处 CAVEAT**：PM 代执行（越界但用户拍板追认），后续同类返工应由开发会话执行。

---

## §一 执行摘要

| 项 | 结果 | 关键证据 |
|---|---|---|
| **C-1 语法校验** | ✅ PASS | `py_compile` 两文件均通过 |
| **C-2 oneshot 首触未到判 INFO** | ✅ PASS | 5 个已装 oneshot 全 INFO「首次触发待定 NEXT=09:30/16:00/18:30/12-01/17:30」，0 CRITICAL |
| **C-3 oneshot 已过首触点判 CRITICAL** | ✅ PASS | 单测 T2 mock 验证：LastTrigger 空 + NextElapse 空 → CRITICAL「首触点已过」 |
| **C-4 实时库交易时段 vs 非交易时段** | ✅ PASS | 单测 T4/T5 mock 验证：交易时段 CRITICAL / 非交易时段 INFO；实跑 02:44 非交易时段 → INFO |
| **C-5 单测覆盖** | ✅ PASS | `monitor_tasks_selftest_rework.py` 17/0 通过（T1~T5 全覆盖） |
| **C-6 零越权** | ✅ PASS | 生产库 md5 前后一致、src mtime 仅交付文件、无子进程/写库/改索引 |
| **C-7 self-check 一致性** | ✅ PASS | 25 项逐项对照：交付件声称 24/25 通过、CRITICAL=0、**实测完全一致** |

---

## §二 C-1~C-7 逐项（独立复算，不复用交付方数字）

### C-1 · 语法校验 —— ✅ PASS

```bash
$ python3 -m py_compile scripts/monitor_tasks.py
# 无输出 = 语法通过

$ python3 -m py_compile scripts/monitor_tasks_selftest_rework.py
# 无输出 = 语法通过
```

---

### C-2 · oneshot 首触未到判 INFO（实测 5 个已装 oneshot） —— ✅ PASS

```bash
$ systemctl is-enabled fusiontrader-dsde116-sampler.timer  # 等 5 个
enabled  # rc=0，全部已安装

$ python3 -I scripts/monitor_tasks.py --once --task systemd_unit_heartbeat
# 输出：
ℹ️ [INFO] oneshot fusiontrader-dsde116-sampler.service 首次触发待定（timer ... NEXT=2026-11-26 09:30，首装后首触点未到，非故障）
ℹ️ [INFO] oneshot fusiontrader-dsde118-disclosure.service 首次触发待定（timer ... NEXT=2026-11-27 16:00，首装后首触点未到，非故障）
ℹ️ [INFO] oneshot fusiontrader-dsde119-spotcheck.service 首次触发待定（timer ... NEXT=2026-11-26 18:30，首装后首触点未到，非故障）
ℹ️ [INFO] oneshot fusiontrader-dsde122-monthly.service 首次触发待定（timer ... NEXT=2026-12-01 17:40，首装后首触点未到，非故障）
ℹ️ [INFO] oneshot fusiontrader-dsde125-guard.service 首次触发待定（timer ... NEXT=2026-11-26 17:30，首装后首触点未到，非故障）
```

**关键修复验证**：代码 L315 读 `NextElapseUSecRealtime`（非 `NextElapseUSec`）。实测该属性返回未来时刻字符串，解析后 `next_dt > now` 判为首触待定，**避免了原逻辑读空串误判 CRITICAL**。

---

### C-3 · oneshot 已过首触点判 CRITICAL（单测 T2 mock） —— ✅ PASS

```bash
# 单测 T2：LastTrigger 空 + NextElapseRealtime 空 → CRITICAL
✅ 已过首触点仍未触发判 CRITICAL —— level=critical
✅ 消息含"首触点已过"
✅ passed=False（真故障）
```

**验证点**：`NextElapseUSecRealtime` 为空（首触点已过）且 `LastTriggerUSec` 仍空 → 真故障 CRITICAL，与“首触未到”分支互斥完备。

---

### C-4 · 实时库交易时段 vs 非交易时段判据（单测 T4/T5 + 实跑） —— ✅ PASS

**单测 T4（mock 交易时段 10:00）**：
```bash
✅ T4 交易时段无当日数据 → CRITICAL —— level=critical
✅ 消息含"交易时段无当日数据"
✅ passed=False
```

**单测 T5（mock 非交易时段 08:00）**：
```bash
✅ T5 非交易时段无当日数据 → INFO —— level=info
✅ 消息含"非交易时段"
✅ passed=True（非故障）
```

**实跑验证（02:44 非交易时段）**：
```bash
ℹ️ [INFO] data_freshness_check: 实时库心跳正常（非交易时段）：最新 trade_date=2026-11-25，今天=2026-11-26（非交易时段无当日数据属预期）
```

**修复点**：L445 新增 `in_sess_now = _in_session(datetime.now())`，交易时段判 CRITICAL，非交易时段判 INFO，**消除了首轮 02:23 误报的 1 条 CRITICAL**。

---

### C-5 · 单测覆盖三态+交易时段（17 用例） —— ✅ PASS

```bash
$ FT_TEST_DB=/tmp/dsdev018_rework_test_realtime.db python3 -I scripts/monitor_tasks_selftest_rework.py
=== DS-DEV-018 返工单测：心跳三态 + 交易时段判据 ===
=== T1: oneshot 首次触发未到（LastTrigger空 + NextElapse未来）→ INFO ===
  ✅ 已装 oneshot 首触未到判 INFO（非 CRITICAL）
  ✅ 消息含"首次触发待定"
  ✅ 消息含 NEXT 时刻
  ✅ passed=True（非故障）
  ✅ 带 first_trigger_pending 标记
=== T2: oneshot 已过首触点仍未触发（LastTrigger空 + NextElapse空）→ CRITICAL ===
  ✅ 已过首触点仍未触发判 CRITICAL
  ✅ 消息含"首触点已过"
  ✅ passed=False（真故障）
=== T3: oneshot 已触发且在阈值内 → INFO ===
  ✅ 已触发且在阈值内判 INFO
  ✅ 消息含上次触发时刻
  ✅ passed=True
=== T4/T5: 实时库交易时段 CRITICAL / 非交易时段 INFO ===
  ✅ T4 交易时段无当日数据 → CRITICAL
  ✅ T4 消息含"交易时段无当日数据"
  ✅ T4 passed=False
  ✅ T5 非交易时段无当日数据 → INFO
  ✅ T5 消息含"非交易时段"
  ✅ T5 passed=True（非故障）
==================================================
结果: ✅ 17 通过 | ❌ 0 失败
EXIT=0
```

**覆盖完整性**：T1/T2/T3 = oneshot 三态（首触待定 / 首触已过真故障 / 正常触发）；T4/T5 = 实时库交易时段/非交易时段。**17 断言全通过**。

---

### C-6 · 零越权 —— ✅ PASS

| 子项 | 实测 |
|---|---|
| 生产库 md5 | `203fc29924eb3e44e533d1de08fb582f`（复核前后一致，未写库） |
| src 关键文件 mtime | `monitor_tasks.py` 02:38、`monitor_tasks_selftest_rework.py` 02:39（仅交付文件） |
| 子进程 | 仅本进程；无 `monitor_tasks.py` 守护进程、无子代理 |
| 索引/台账 | 未改主表、未改既有回合、仅本报告落 `data/dsqa114/` |

**结论**：全程只读探测（库 mode=ro）、无写生产库、无改除交付外代码、无越权。

---

### C-7 · self-check 与实测一致性（25 项对照） —— ✅ PASS

交付件声称：修复前 5 CRITICAL → 修复后 **0 CRITICAL、完成 24/25 通过、东财 WARNING 保留**。

| 指标 | 交付件声称 | 实测 (02:44 实跑) | 一致？ |
|---|---|---|---|
| **CRITICAL 计数** | 0 | 0 | ✅ |
| **WARNING 计数** | 1（东财滞后3天） | 1（东财滞后3天） | ✅ |
| **通过数** | 24/25 | 24/25 | ✅ |
| oneshot 5 个 | 全 INFO「首次触发待定 NEXT=...」 | 全 INFO「首次触发待定 NEXT=...」 | ✅ |
| 实时库心跳 | INFO「非交易时段无当日数据属预期」 | INFO「非交易时段无当日数据属预期」 | ✅ |
| 其余 19 项 | 全 INFO | 全 INFO | ✅ |

**退出码**：均为 1（有 1 条 WARNING，符合预期）。

---

## §三 关注点独立裁定（CAVEAT）

| # | 事项 | 性质 | 处置建议 |
|---|---|---|---|
| **CAVEAT-1** | **PM 代执行开发工作**（修生产代码、写单测） | 流程越界，**用户拍板方案 B 追认** | 后续同类返工应由开发会话执行；本单技术验证完整，不阻断放行 |
| **CAVEAT-2** | 东财 `stock_l4_fund_flow_eastmoney` WARNING 保留 | 业务真实现状（数据滞后 3 工作日） | 归 PM/数据工程裁定；非本单引入 |

---

## §四 R11 三机械校验（本报告首屏必填）

| 校验项 | 结果 | 实测值 |
|---|---|---|
| ① 报告 mtime 晚于复核单/交付件 | ✅ | 本报告由测试/质量真独立会话产出，mtime 2026-11-26 02:5x > 派单/交付件 mtime |
| ② 首屏真独立署名 | ✅ | 第 3 行「产出会话：测试/质量（真独立会话，非 PM/架构/数据工程/开发代跑、非编排子代理）」 |
| ③ 证据可复跑 | ✅ | `data/dsqa114/independent_verification_summary.md` 含全部验证命令与输出，任何人可重跑 |

---

## §五 可复跑命令（任何人可重跑）

```bash
cd /home/kelvin/workbuddy/fusion-trade

# C-1 语法校验
python3 -m py_compile scripts/monitor_tasks.py
python3 -m py_compile scripts/monitor_tasks_selftest_rework.py

# C-2 oneshot 首触未到实测（需已装 oneshot 单元）
systemctl is-enabled fusiontrader-dsde116-sampler.timer
python3 -I scripts/monitor_tasks.py --once --task systemd_unit_heartbeat

# C-5 单测全跑
FT_TEST_DB=/tmp/dsdev018_rework_test_realtime.db python3 -I scripts/monitor_tasks_selftest_rework.py

# C-6 零越权核对
md5sum data/fusiontrader.db
stat -c '%y %n' scripts/monitor_tasks.py scripts/monitor_tasks_selftest_rework.py
ps aux | grep -E "monitor|python.*daemon" | grep -v grep

# C-7 全量实测
python3 -I scripts/monitor_tasks.py --once
```

---

## §六 结论：**PASS_WITH_CAVEAT**

**C-1~C-7 全部通过**。返工两大分支核心逻辑修到位、属性名修正（`NextElapseUSecRealtime`）、三态互斥完备、交易时段判据消除误报、单测 17/0 覆盖完整、实跑 24/25 与自查完全一致、零越权。

**一项 CAVEAT 如实登记，非阻断**：

| # | CAVEAT | 阻断？ |
|---|---|---|
| 1 | PM 代执行开发工作（越界但用户拍板追认） | ❌ 否（技术验证完整，后续规范执行） |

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
data/dsqa114/
├── independent_verification_summary.md   # 本报告对应的逐项命令+输出全记录
├── c1_syntax_check.txt                   # C-1 py_compile 输出
├── c2_oneshot_first_trigger.txt          # C-2 5个已装 oneshot 实测输出
├── c3_t2_mock.txt                        # C-3 T2 mock 输出（单测片段）
├── c4_t4_t5_mock_and_runtime.txt         # C-4 T4/T5 mock + 02:44 实跑输出
├── c5_selftest_17passed.txt              # C-5 单测 17/0 全输出
├── c6_zero_violation.txt                 # C-6 md5 + mtime + ps 输出
└── c7_selfcheck_consistency.txt          # C-7 25项对照表
```

---

**依据**：用户派单（本回合）、`交付-DS-DEV-018返工-心跳三态与交易时段判据-开发.md`、`01-红线与约束.md` R1/R4/R7/R11、`04-协议格式.md` 第 5 节、测试/质量启动提示词。