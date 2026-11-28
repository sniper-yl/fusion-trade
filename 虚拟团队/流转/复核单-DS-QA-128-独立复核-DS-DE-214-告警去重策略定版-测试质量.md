# 复核单：DS-QA-128 独立复核 DS-DE-214（告警去重策略定版 · 三维度）

> **复核单号**：DS-QA-128　**委托**：PM　**承接**：测试/质量（独立会话）
> **被复核**：DS-DE-214（索引 #446）　**签发**：2026-11-28 10:1x
> **交付件**：`流转/交付-DS-DE-214-告警去重策略定版-数据工程.md`（交付 2026-11-27 23:59，台账 DE-199）
> **入库提交**：`2abecfe`（DS-DE-214 三件 + QA-126/QA-127 复核报告补库，共 5 文件）
> 📌 提示词见会话正文

---

## §零 对象与交付方结论

| # | 对象 | 说明 |
|---|---|---|
| 1 | `config/monitor_tasks.yaml` L13–22 | 旧 `alert_dedup_minutes: 30` → `alert_dedup` 三维度块（`warning_minutes` / `critical_heartbeat_hours` / `resolve_notify` / `state_dir`） |
| 2 | `scripts/monitor_tasks.py`（+186/−34） | 新增 `AlertDedup` 类 L981–1099、`should_alert` L1037；`MonitorRunner` 5 个内联去重方法删除并委托；`_handle_result` 增 resolved/info 分支 L1162–1178 |
| 3 | `scripts/dsde214/test_dedup_strategy.py`（213 行） | R1/R2/R3 + WARNING 窗口回归 4 用例，直接 import 生产 `AlertDedup`；`StaticClock` 注入时钟；tempfile 沙箱 |
| 4 | `data/dsde214/` 01–04 | 自测输出、`--once` 冒烟、状态文件快照、CRITICAL 日志尾（证据不入 git） |

**交付方结论**：方案 = A（分级别）+ B（持续态心跳）融合 + 恢复确认第三维度；R1/R2/R3 与 WARNING 窗口 4/4 PASS；未覆盖场景 U1–U8 已如实声明。

**PM 已做初核（不作结论，仅提供事实）**：
- `git show --stat 2abecfe`：5 文件（本单 3 件 + QA-126/QA-127 报告补库），未见其他夹带；
- PM 独立复跑 `.venv/bin/python scripts/dsde214/test_dedup_strategy.py` → **总计: 全绿 PASS**，4 用例全 PASS，与交付件 §三一致；
- yaml 三维度字段在位（`warning_minutes: 30` / `critical_heartbeat_hours: 1` / `resolve_notify: true`）；代码 `class AlertDedup` L981、`should_alert` L1037 在位；
- **未跑生产 `--once`**（避免与 5 分钟 timer 并发），是否实跑由复核方自行决定并须用 `NOTIFY_CMD=/bin/true`。

---

## §一 复核目的

确认三件事：①持续 CRITICAL **不再永久静默**；②真·突发/升级**没说漏**；③恢复能被辨识且不复吞复发。专查分级别窗口、心跳节流、状态持久化三类边界。

---

## §二 必验点

### A. 三机械
报告 mtime 晚于本复核单；首屏署名「产出会话：测试/质量」；结论可复跑（附命令+输出）。

### B. 正向（不得只用交付方用例）
- **B1** 独立执行 `scripts/dsde214/test_dedup_strategy.py`，确认 4/4 PASS；
- **B2 自造 ≥2 例**（交付件未覆盖的组合）：
  - 同一 CRITICAL 持续 5h、期间每 15min 触发一次 → 放行次数应受心跳间隔约束、`suppressed_count` 持续递增，**不得全程静默**；
  - WARNING@t0 → CRITICAL@t0+5min → WARNING@t0+10min → CRITICAL@t0+15min（快速摆动，对应 U2）→ 至少每次「升到 CRITICAL」都被放行。

### C. 防漏报（关键，针对 05 §四 与派单 §二 风险 1）
- **C1** 无状态文件（首次运行）→ CRITICAL 必须放行（不得因读不到状态而吞）；
- **C2** 状态文件损坏/截断（U3）→ 必须 **fail-open 放行**，并留错误日志，不得静默；
- **C3** 心跳间隔内重复触发 → 不推送但 `suppressed_count` 必须累计（抑制≠丢弃）；
- **C4** `critical_heartbeat_hours: 0` → 每次都放行（最吵最安全），不得反而静默。

### D. 恢复确认
- **D1** resolved 仅在「上一级 warning/critical 且本轮 passed」时放行，`previous_level` 正确；
- **D2** resolved 不走去重窗口（恢复必须立即可见）；
- **D3** info 行 `suppressed` 不得为 true（交付 §四.3 修复项）。

### E. 语义与边界
- **E1** 业务告警阈值（warn/crit 数值）未被改动——`git diff 2abecfe^ 2abecfe` 逐条核；
- **E2** 无任务被 disabled、无告警被关闭；
- **E3** 监控读取仍为只读 `mode=ro`；
- **E4** 零写生产库；
- **E5** 旧字段回退兼容：删除 `alert_dedup.warning_minutes` 后应回退读 `global.alert_dedup_minutes`，再缺默认 30；
- **E6** yaml 中两处 `state_dir`（L11 `data/monitor/state` 与 L22 `data/monitor/alert_state`）职责不冲突、不互相覆盖。

### F. 用例有效性（错题本 E-03）
- **F1** 在 `/tmp` 副本做 ≥2 处变异（如：关掉心跳分支、把状态读取失败改成 fail-closed、去掉 resolved 放行），确认离线用例**会失败**；
- **F2** 交付件 §六 U1–U8 的「按代码推断、未实测」是否如实，有无漏掉关键风险项。

---

## §三 必答三问

1. 持续 CRITICAL 还会不会永久静默？
2. 恢复后 10 分钟内复发，会不会被去重窗口吞掉？
3. 状态文件读不到或写不了时，是宁可多报，还是可能静默？

---

## §四 输出与边界

- 报告落 `虚拟团队/流转/复核报告-DS-QA-128-独立复核-DS-DE-214-告警去重策略定版-测试质量.md`；
- 总评四档（PASS / PASS_WITH_CAVEAT / FAIL / 不可判），每条结论带「命令+输出」；B2/C1/C2/F1 须贴构造代码；
- **只读**：不改仓库文件、不写生产库、不启停 systemd、不 `git add`；
- 允许 `/tmp` 构造与 `NOTIFY_CMD=/bin/true` 实跑，**禁止真实推送**。

---

*PM · 2026-11-28 · PM-676 · DS-QA-128*
