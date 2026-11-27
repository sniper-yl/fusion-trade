# 复核单：DS-QA-127 独立复核 DS-DEV-023（监控指向新服务 + 误报消除）

> **复核单号**：DS-QA-127　**委托**：PM　**承接**：测试/质量（独立会话）
> **被复核**：DS-DEV-023（#423）　**签发**：2026-11-27 21:4x
> 📌 提示词见会话正文

---

## §零 对象与交付方结论

| # | 对象 | 说明 |
|---|---|---|
| 1 | `config/monitor_tasks.yaml` | 旧单元/脚本名全部替换；新增 `schedule_aware: true`、`next_grace_minutes: 10` |
| 2 | `scripts/monitor_tasks.py`（+63/−5） | 新增 `_trading_calendar_state()`；oneshot 改为与 timer `NextElapse` 比较；样本检查交易日判定改用 `trade_calendar` |
| 3 | 交付件 | §四-B 已列 R1/R2a/R2b/R3/R3'/R4 + 补充真故障，共 7 条 |
| 4 | 证据 | `data/dsdev023/`（offline_cases.py / run_213714.log / real_single_213736.txt） |

**交付方结论**：方案 B（与 timer NEXT 比较 + 日历判定），四条反例全 PASS。

**PM 已做的初核**（不作结论）：
- 旧名零残留（`grep dsde116-sampler\|dsde116_live_sampler` 空）；
- 实跑 `monitor_tasks.py --once`（`NOTIFY_CMD=/bin/true`）：新单元显示「首次触发待定」info，**不再 CRIT**；`DSDE116 无任何样本文件` 仍 CRITICAL（今日旧采样器确无产出，属真实故障）；21/24 通过。

---

## §一 复核目的

确认误报真消除、真告警没被误伤，并专查**方案 B 的结构性盲区**。

---

## §二 必验点

### A. 三机械
报告 mtime 晚于本单；署名独立会话；结论可复跑。

### B. 误报消除（正向）
- B1 独立执行 `data/dsdev023/offline_cases.py`，确认 7 条全 PASS；
- B2 **自造**两例（不得只用交付方用例）：
  - 周一 09:00（LAST=周五 13:00，NEXT=周一 09:30）→ 必须 `info`；
  - 国庆后首日 09:00（LAST=节前最后交易日 13:00）→ 必须 `info`。

### C. 真告警未被误伤（**关键，针对错题本 E-01**）
- C1 交易日 09:35、当日无样本、timer NEXT 在未来（13:00）→ **必须 CRITICAL**（由样本检查兜住，不得因 `schedule_aware` 而静默）；
- C2 交易日只有 2/3 票有样本 → 必须 WARNING/CRITICAL；
- C3 timer 单元不存在 / NEXT 解析失败 → 必须**退回 gap 阈值判**，不得静默通过；
- C4 交易日 10:30、NEXT(09:30)+10min 已过仍未触发 → 必须 CRITICAL，`basis=gap_threshold`。

### D. 日历判定的失败安全
- D1 `trade_calendar` 不可读（构造不可读路径）→ 返回 `unknown` → 退回工作日粗判（**宁可告警**）；
- D2 日期超出日历覆盖（如 2028-01-05）→ `unknown`，不得当作 closed；
- D3 节假日（日历 `is_open=0` 或无行）→ 样本检查不告警。

### E. 语义与边界
- E1 `next_grace_minutes` 生效（NEXT+10min 内算空档，超出即按 gap 判）；
- E2 除采样器外的 oneshot 条目**未被改动**（`git diff` 逐条核）；
- E3 旧单元名/旧脚本名零残留。

### F. 用例有效性（错题本 E-03）
- F1 在 `/tmp` 副本做≥2 处变异（如：关掉 `schedule_aware` 分支、把 `unknown` 当 `closed`），确认离线用例**会失败**；
- F2 交付件 §六「7 条未覆盖场景」是否如实、有无遗漏关键项。

---

## §三 必答三问

1. 周一/节后还会不会误报 CRITICAL？
2. 有没有把「真的一天没采到」也一起放过？（尤其 09:30 失败但 NEXT=13:00 的场景）
3. 日历读不到时会静默还是告警？

---

## §四 输出与边界

- 报告落 `虚拟团队/流转/复核报告-DS-QA-127-独立复核-DS-DEV-023-测试质量.md`；
- 结论四选一，每条带命令+输出；C1/C3/D1 须贴构造代码；
- 只读：不改仓库文件、不写库、不启停 systemd、不 `git add`；允许 `/tmp` 构造与 `NOTIFY_CMD=/bin/true` 实跑（禁止真实推送）

---

*PM · 2026-11-27 PM-660 · DS-QA-127*
