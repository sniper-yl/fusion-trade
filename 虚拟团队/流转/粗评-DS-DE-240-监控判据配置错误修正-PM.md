# 粗评 DS-DE-240 · 监控判据配置错误修正（PM 自查，非独立复核）——❌ 不通过，退回补漏

> **单号**：DS-DE-240（索引 #497）　**交付**：DE-240（2026-12-01）　**粗评时间**：2026-12-01　**粗评人**：PM

---

## 一、受理检查
- ✅ 流程合规：派单 PM-798 → 交付 DE-240 落盘、三必答齐全
- ⚠️ 取证不符：交付件 §三 声称有 `monitor_once_before.txt`，**实际目录缺失**（ls 确认只有 after）

## 二、PM 独立实测

| # | 核查项 | 实测 | 判定 |
|---|---|---|---|
| 1 | R-1 freshness 判据已改 | yaml L180：`max_age_hours: 192`，注释已改「每周五 16:00，168h+24h 顺延」；192→216 分级边界推理正确（真断更仍可报）| ✅ |
| 2 | 非周五不再 critical | `alert_state_...disclosure_schedule.json` 现 `last_level=resolved, last_resolved_time=2026-12-01T09:54:56` | ✅ |
| 3 | fund_flow 真警未关 | yaml L186-189 `max_age_days: 3` 原样保留；对照表 L12 明确「✅ 一致（已正确，禁止一起关掉）」| ✅ |
| 4 | 只改 yaml 不改逻辑 | git diff 含 config/monitor_tasks.yaml；monitor_tasks.py 不在本单 diff（其余 diff 文件属并行未结案单，非本单混入）| ✅ |
| 5 | 零写 PROD / 原型 | md5 `1c2602dd…` 与交付时窗一致；sha256 `b1988677…` 不变 | ✅ |
| 6 | R-3 抑制通道结论 | 对照表 §四 完整：**无送达通道、455 次完全无感知成立**；rt_write_delta=**真警已自愈**（resolved/suppressed 7，派单引用 6 为旧快照已说明）；三条建议+「本单不实现」边界清晰 | ✅ |
| 7 | **R-2 逐项核对完整性** | **❌ 漏一处同类错误**：yaml **L62** `fusiontrader-dsde118-disclosure.service` 的 `warn_gap_hours: 74 / crit_gap_hours: 78`，注释**同样写错「周一三五 16:00，周末最长 72h+2h 缓冲」**——heartbeat 层与 freshness 层犯的是同一个口径错 | **FAIL** |
| 8 | L62 漏项危害 | 当前该 unit 处「首次触发待定」全 info 静默；但 dsde118 一旦真实跑过进入 Fri→Fri 正常周期（168h），**裸 gap 74/78 必然每周六起 warning、78h 起 critical 假警**——与刚修掉的 L180 同类病。且同文件 L52-60 的 sina 条目注释（**DS-DEV-023 先例**）已明说「裸 gap 阈值必然误报，故改 schedule_aware：以 timer NEXT 判空档」——**同类问题团队已识别并修过 sina，唯独漏了 dsde118** | 实锤 |

## 三、粗评结论：**❌ 不通过（退回补漏）**

- **R-1 核心修复有效、R-3 结论扎实**——应予肯定；
- 但**验收 §四.3「逐项核对其余表判据与真实周期是否一致，列出不一致清单——同类错误大概率不止一处」未达成**：L62 heartbeat 层同类错误漏修且漏列，正是指令预警的"不止一处"；
- 取证 `monitor_once_before.txt` 声称有实际缺（或应更正交付件清单如实说明 before 数据以文字记录在案）。

## 四、退回补漏清单（原单不结案）

1. **修 L62**：`fusiontrader-dsde118-disclosure.service` heartbeat 判据对齐每周五周期——**推荐照同文件 sina 条目 DS-DEV-023 先例改 `schedule_aware: true` + `next_grace_minutes`**（以 timer NEXT 判空档，裸 gap 仅兜底）；或裸 gap 阈值改 192/216 并更正注释。二选一给依据。
2. **顺扫同文件其余 oneshot 条目**：凡注释含周期假设（周一/周三/每日/每月）的，逐一对照真实 `OnCalendar`，补入对照表——一次扫清，别留第三处。
3. **补取证**：`monitor_once_before.txt` 落盘（或更正交付件 §三 清单与实际一致）。
4. 补后重新粗评 → R11。

*PM · 2026-12-01 · DS-DE-240 粗评不通过 · R-1 有效但 R-2 漏 L62 heartbeat 同类错（DS-DEV-023 sina 先例可照抄）+ 取证缺 before.txt → 退回补漏，#497 不结案*
---

## ⚠️ R7 追加注记（2026-12-01 PM-811，补漏重交复验通过，原文不删）

**补漏 4 项复核**：① L62 heartbeat 已修（`schedule_aware: true` + grace 10 + 兜底 192/216，注释改「每周五」，镜像 DS-DEV-023 sina 先例）② 8 条判据一次全扫、无第三处不一致 ③ `monitor_once_before.txt` 补齐（修正前真实 critical 150.6h/74h 摘录）④ PM 独立复跑：disclosure **INFO**（186.4h/192h）、dsde118 heartbeat **INFO**「首次触发待定 NEXT=2026-12-04」、fund_flow **WARNING** 真警未关、只改 yaml、零写 PROD。
**重新粗评 = PASS**（PM 自查，非独立复核）→ **派 R11 = DS-QA-157**。
**编号混淆备案**：台账该补漏回合号取 **DE-242**（执行方自证避撞），**≠ 任务单 DS-DE-242**（复权因子回补，尚未交付）——后续 DS-DE-242 执行回合应取 **DE-243**，回合号与单号仅形似、命名空间独立（PM-761 裁定），登记防误读。
