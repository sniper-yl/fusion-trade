# 复核单：DS-QA-129 独立复核 DS-DE-214 返工 R1（告警去重策略定版）

> **复核单号**：DS-QA-129　**委托**：PM　**承接**：测试/质量（独立会话）
> **被复核**：DS-DE-214 返工 R1（索引 #446）　**签发**：2026-11-28 12:16
> **交付件**：`流转/交付-DS-DE-214-返工1-告警去重策略定版-数据工程.md`（10:25，台账 DE-203）
> **前序**：DS-QA-128 FAIL（红线 0、功能缺陷 2 条同根因）
> **返工单**：`流转/返工单-DS-DE-214-续令①-…`（PM-679，**事后补签，mtime 晚于交付，时序倒挂已声明**）
> 📌 提示词见会话正文

---

## §零 对象与交付方结论

| # | 对象 | 说明 |
|---|---|---|
| 1 | `scripts/monitor_tasks.py` | 仅 2 处：L1052-1066 resolved 置 `last_alert_time=None` 并存 `last_resolved_time`；L1074-1084 抑制态写 `last_level='warning'`、`suppressed_count+1`、**不刷** `last_alert_time` |
| 2 | `scripts/dsde214/test_dedup_strategy.py` | +92 行：R4 快速摆动、R5 恢复后复发、R6 状态损坏 fail-open |
| 3 | 原交付件 | 末尾追加 R7 更正注记（更正 U1/U2，不删原文） |

**交付方结论**：7/7 PASS；生产 `--once` exit 0；DB size+mtime 前后一致。

**PM 初核事实（不作结论）**：
- PM 复跑 `.venv/bin/python scripts/dsde214/test_dedup_strategy.py` → **7/7 PASS**；
- `git diff --stat`：`monitor_tasks.py` +12、`test_dedup_strategy.py` +92；`git diff config/monitor_tasks.yaml` **为空**；
- 代码 L1052-1066 / L1074-1084 与返工单 R-1/R-2 逐字对应；
- **流程缺陷 G-1**：返工先在 10:25 交付、返工单 10:4x 才补签，时序倒挂。请复核方独立登记，不因此否定内容。

---

## §一 复核目的

确认 QA-128 两条缺陷**真正修复且无回归**：快速摆动升级必报、恢复后复发必报，同时不破坏原「持续 CRITICAL 心跳」「WARNING 30min 窗口」「info 不告警」三条既有语义。

---

## §二 必验点

### A. 三机械
报告 mtime 晚于本复核单；首屏「产出会话：测试/质量」；结论可复跑。

### B. 正向（不得只用交付用例）
- **B1** 独立执行 `test_dedup_strategy.py`，确认 7/7；
- **B2 自造 ≥3 例**（注入时钟 + `/tmp` 状态目录）：
  1. `warning@0 → critical@5 → warning@10 → warning@20 → critical@30`（两次抑制后升级）→ t=30 必须放行；
  2. `warning@0 → resolved@5 → warning@5(同分钟) → critical@6` → 复发 WARNING 应立即放行，随后 CRITICAL 也放行；
  3. `critical@0 → critical@30 → critical@70 → critical@130`（心跳 1h）→ 放行点应为 0/70/130，30 被抑制且 `suppressed_count` 递增。

### C. 语义不回归
- **C1** 持续 CRITICAL 3h 不永久静默（心跳 1h）；
- **C2** WARNING 30min 窗口内重复仍抑制（抑制 ≠ 丢弃，`suppressed_count` 累计）；
- **C3** info 行 `suppressed` 不得为 true、不推送；
- **C4** `resolve_notify=false` 时恢复不推送且状态被清、不残留 `resolved`；
- **C5** 状态文件损坏仍 fail-open 放行；
- **C6** `critical_heartbeat_hours=0` 每次 CRITICAL 都放行。

### D. 用例有效性（变异，`/tmp` 副本）
- **D1** 删掉抑制分支的 `state['last_level']='warning'` → R4/自造例1 必须失败；
- **D2** 把 resolved 的 `last_alert_time=None` 改回 `now` → R5/自造例2 必须失败；
- **D3** 断言用例确实调用生产 `AlertDedup`，不是复制实现。

### E. 边界与范围
- **E1** `git diff 2abecfe..HEAD -- config/monitor_tasks.yaml` 为空；
- **E2** 业务阈值 `warn_*`/`crit_*`、任务 enable 状态零改动；
- **E3** 仍只读 `mode=ro`、零写生产库（DB size+mtime 前后一致）；
- **E4** 除上述 2 文件 + 原交付 R7 注记外无其他夹带。

---

## §三 必答三问

1. 快速摆动第二次升 CRITICAL，还会不会被吞？
2. WARNING 恢复后 10min 内复发，还会不会被吞？
3. 修这两条有没有把「持续 CRITICAL 心跳」或「WARNING 窗口」改坏？

---

## §四 输出与边界

- 报告落 `流转/复核报告-DS-QA-129-…-测试质量.md`；
- 四档总评（PASS / PASS_WITH_CAVEAT / FAIL / 不可判），每条带「命令+输出」；B2/D1/D2 须贴构造代码；
- **只读**：不改仓库、不写库、不启停 systemd、不 `git add`；
- 允许 `/tmp` 构造与 `NOTIFY_CMD=/bin/true` 实跑，禁止真实推送；
- 过程缺陷 G-1（返工单事后补签）须在报告「过程合规」段独立登记，不计入功能缺陷。

---

*PM · 2026-11-28 · PM-680 · DS-QA-129*
