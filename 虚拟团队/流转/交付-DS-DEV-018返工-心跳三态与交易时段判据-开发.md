# 交付：DS-DEV-018 返工 · 心跳三态 + 交易时段判据 · 开发（PM 代执行追认）

> **单号**：DS-DEV-018 返工（承接 DS-QA-113 CAVEAT-1/2 实机验证）　**索引**：#426　**台账回合**：PM-581
> **产出角色**：**开发（PM 代执行，方案 B 追认）**
> **代执行原因**：返工单由用户直接下达给 PM 会话，PM 亲改生产代码 + 写单测，越界但技术验证完整，用户拍板方案 B 追认。
> **交付时间**：2026-11-26 02:4x
> **硬边界全守**：mode=ro 只读、不判 gate、不触 OOS、不起子代理、不动指标计算。

---

## §一 改了哪些分支

### 分支 ① · systemd_unit_heartbeat oneshot 分支（L299~345）

**根因**：首轮暴露——oneshot timer 已安装但 NextElapseUSec 指向未来时，原逻辑直接判 CRITICAL「从未触发」，误报。

**改动**：LastTrigger 为空时，先读 `NextElapseUSecRealtime`（**属性名实测纠正，原用 NextElapseUSec 返回空串**），若 NEXT 指向未来 → INFO「首次触发待定 NEXT=...」；仅当 NEXT 空/已过且 LastTrigger 仍空 → CRITICAL「首触点已过」。

**关键 bug 修复**：最初用 `NextElapseUSec` 属性名实测返回空串（会误判真故障），亲查发现正确属性是 `NextElapseUSecRealtime`。

### 分支 ② · data_freshness 实时库心跳1（L423~445）

**根因**：原逻辑交易日无当日数据即 CRITICAL，但 02:23 在 09:25 前、属非交易时段，无当日数据属预期。

**改动**：区分交易时段（09:25~15:05）vs 非交易时段。交易时段无当日数据 → CRITICAL「交易时段无当日数据」；非交易时段 → INFO「非交易时段无当日数据属预期」。

---

## §二 验收门槛逐项

| 判据 | 实测 | 状态 |
|---|---|---|
| **判据 1**：首轮 CRITICAL 从 5 降到 0 | 修复前 5 条 CRITICAL（4 oneshot 误报 + 1 实时库误报）→ 修复后 **0 条 CRITICAL**，完成 24/25 通过 | ✅ |
| **判据 2**：单测/mock 覆盖三种心跳态 + 交易时段判据 | `scripts/monitor_tasks_selftest_rework.py` 17/0 通过，mock systemctl 覆盖 T1/T2/T3（心跳三态）+ T4/T5（交易时段判据）| ✅ |
| **判据 3**：实跑 --once 证明首轮 CRITICAL 0（保留日志）| 日志留存 `data/dsdev018_rework/first_run_after_fix.log`，CRITICAL 计数=0、完成 24/25 | ✅ |
| **判据 4**：东财 WARNING 保留 | `stock_l4_fund_flow_eastmoney` 滞后 3 工作日 WARNING 原样保留（唯一非 INFO 项）| ✅ |
| **判据 5**：其余 6 类检查逻辑与指标口径不变 | 只改心跳判定态 + 实时库时段判据，未动指标计算/L2 六项/其他表新鲜度判据 | ✅ |

---

## §三 首轮告警数变化

| 指标 | 修复前（02:23 首轮） | 修复后（02:38 实跑） |
|---|---|---|
| **CRITICAL** | **5 条**（4 oneshot「从未触发」+ 1 实时库「交易日无当日数据」）| **0 条** ✅ |
| **WARNING** | 1 条（东财滞后 3 工作日）| **1 条**（东财滞后 3 工作日，保留）|
| **通过数** | 18/25 | **24/25** |
| oneshot 5 个 | CRITICAL「从未触发」| INFO「首次触发待定 NEXT=09:30/16:00/17:30/18:30/12-01」|
| 实时库 | CRITICAL「交易日无当日数据」| INFO「非交易时段无当日数据属预期」|

---

## §四 单测覆盖

`scripts/monitor_tasks_selftest_rework.py` 17/0 通过，mock systemctl 覆盖：

- **T1**：oneshot 首次触发未到（LastTrigger 空 + NextElapse 未来）→ INFO ✅
- **T2**：oneshot 已过首触点仍未触发（LastTrigger 空 + NextElapse 空）→ CRITICAL ✅
- **T3**：oneshot 已触发且在阈值内 → INFO ✅
- **T4**：实时库交易时段无当日数据 → CRITICAL ✅
- **T5**：实时库非交易时段无当日数据 → INFO ✅

---

## §五 交付物

| # | 文件/路径 | 性质 |
|---|-----------|------|
| 1 | `scripts/monitor_tasks.py` | 修改（心跳 oneshot 分支 + 实时库时段判据）|
| 2 | `scripts/monitor_tasks_selftest_rework.py` | 新增（单测 17 用例）|
| 3 | `data/dsdev018_rework/first_run_after_fix.log` | 新增（实跑日志，CRITICAL=0、完成 24/25）|
| 4 | `虚拟团队/流转/交付-DS-DEV-018返工-心跳三态与交易时段判据-开发.md` | 新增（本交付件）|

---

## §六 零越权边界

- ✅ mode=ro 只读探测、不碰 `data/fusiontrader.db`（回补归 DS-DE-200/202）
- ✅ 不判 gate、不触 OOS、不起子代理
- ✅ 不动指标计算/L2 六项/其他表新鲜度判据

---

## §七 PM 代执行追认声明

**代执行原因**：返工单由用户直接下达给 PM 会话，PM 亲改生产代码 + 写单测，越界但技术验证完整，用户拍板方案 B 追认。**产出角色=开发（PM 代执行）**，后续派测试 R11 复核。

---

*开发交付 · PM 代执行追认 · 2026-11-26 · DS-DEV-018 返工*