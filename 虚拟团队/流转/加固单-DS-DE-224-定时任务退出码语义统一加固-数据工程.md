# 加固单 DS-DE-224 · 定时任务退出码语义统一加固（de152/dsde125/dsde119）→ 数据工程

| 项 | 值 |
|---|---|
| **单号** | **DS-DE-224**（双查自证：`grep DE-224` 流转目录/台账/索引全 0；DE-223 已被 DS-DE-222 续令台账占用，故跳过取 224） |
| **索引条目** | 待 PM 派单后回写主表（PM-741 新增行） |
| **台账回合** | DE-225（双查：DE-224 已被本加固单单号占用） |
| **派发角色** | PM（系统线） |
| **承接角色** | 数据工程 |
| **性质** | 新单（定时任务退出码语义加固，含脚本改动 → 必派 R11） |
| **优先级** | P2（影响故障可见性，非当日阻断） |
| **时点** | 2026-12-08 前（给 R11 留窗口） |

---

## 一、背景

PM 对 8 个 systemd timer 做模拟测试（PM-740），发现 **de152-monitor 与 dsde125-guard 的退出码语义与 systemd 语义冲突**：

- 两脚本用 `exit(1)` 表达"有告警"（设计意图：告警是正常监控输出）
- systemd 把 exit1 视为 failed，**每 5 分钟/每天标一次 failed**
- **后果**：真正的故障信号（脚本崩溃 exit 非0）被大量"告警 failed"淹没

实测证据：
- `de152`：`sys.exit(0 if all(r.passed) else 1)`（L1245）→ 2 条 CRITICAL（stock_disclosure_schedule 142h / DSDE116 无样本）→ exit1 → systemd failed
- `dsde125`：`sys.exit(0 if OK else 1)`（L125）→ B侧对齐告警 → exit1 → systemd failed

**核心矛盾**：监控脚本"发现问题时 exit1"是合理的告警语义，但 systemd 把 exit1 当"服务故障"。需区分**预期告警**（脚本正常运行、发现问题）与**真故障**（脚本自身崩溃）。

---

## 二、加固范围

### R-1：de152-monitor 退出码语义修正

**现状**：`sys.exit(0 if all(r.passed) else 1)` —— 任一检查未通过即 exit1

**目标**：
- **预期告警**（检查项正常执行、发现问题）→ **exit 0**（告警信息仍写日志 `data/monitor/alert_state/` + stdout，不丢）
- **真故障**（脚本自身异常崩溃、无法完成检查）→ **exit 非 0**

**实现建议**：`main()` 的 `--once` 分支用 try/except 包裹 `runner.run_once()`；正常完成（无论有无告警）exit0；仅 `except Exception` 时 exit1 并打印 traceback。

### R-2：dsde125-guard 退出码语义修正

**现状**：`sys.exit(0 if res["status"] == "OK" else 1)` —— ALERT 即 exit1

**目标**：
- **ALERT**（正常执行、发现不对齐/非空率异常）→ **exit 0**（告警仍写 `data/dsde125/guard_log/latest.json`）
- **真故障**（脚本崩溃、无法完成比对）→ **exit 非 0**

**实现建议**：同 R-1，用 try/except 区分"正常完成有告警"与"脚本崩溃"。

### R-3：dsde119-spotcheck 改回 Monthly 触发（消除无效日触发）

**现状**：systemd 每日 18:30 触发，脚本内月度门槛拦截（非首交易日 SKIP）——**29 天/月无效触发**。

**目标**：改 systemd timer 为 **Monthly 触发**（`OnCalendar=*-*-01 18:30:00` 或每月首个交易日判定），与原 Windows 计划任务设计一致（交付-DS-DE-119 V2 "日触发+脚本月度门槛"是迁移降级）。

**实现**：修改 `/etc/systemd/system/fusiontrader-dsde119-spotcheck.timer` 的 `OnCalendar`。保留脚本内月度门槛作双保险。

**注**：此项目标是消除无效触发，非紧急。若 systemd Monthly 配置复杂（如需"每月首交易日"而非"每月1日"），可保留每日触发+脚本月度门槛，仅在交付中说明理由。

---

## 三、验收门槛

| # | 判据 | 方法 |
|---|---|---|
| 1 | de152 正常完成（含告警）→ exit0 | 手动 `--once`，有 CRITICAL 时 EXIT=0 |
| 2 | de152 脚本崩溃 → exit非0 | 构造异常（如临时改配置致崩溃），EXIT≠0 |
| 3 | dsde125 ALERT → exit0 | 手动运行，B侧不对齐时 EXIT=0 |
| 4 | dsde125 崩溃 → exit非0 | 构造异常，EXIT≠0 |
| 5 | systemd 不再标 failed（de152/dsde125） | `systemctl status` 显示 inactive（非 failed） |
| 6 | 告警信息仍完整落盘 | de152 `alert_state/`、dsde125 `guard_log/latest.json` 未丢 |
| 7 | dsde119 触发频率调整到位 | `systemctl list-timers` 显示 Monthly（或交付中说明保留每日的理由） |
| 8 | 零写生产库 | 各脚本 md5 前后一致 |
| 9 | R11 独立复核 | 含脚本改动必派 |

---

## 四、禁止事项

1. **不删告警逻辑**：告警检测/去重/写状态文件功能不变，只改**退出码语义**
2. **不改监控项判据**：阈值（74h/9000亿/2% 等）不变
3. **不改 dsde155/dsde118/dsde122**：这三单已在各自交付中正常，本轮不碰
4. **零写生产库**：本轮只改退出码，不碰任何库
5. **禁 `systemctl --force`**：改 timer 后用 `daemon-reload` + `restart`

---

## 五、三必答

- **数据口径**：零数据改动，仅改退出码逻辑
- **指标来源**：不涉指标计算
- **未成交/未执行**：不涉交易

---

## 六、R11 与后续

- 含脚本改动 → **必派 R11**（测试/质量独立复核退出码语义正确性）
- PM 结案提交

---

**边界**：不改告警检测逻辑、不改判据、零写生产库、仅 de152/dsde125/dsde119 三脚本。

*PM · 2026-11-29 · PM-741 · 派 DS-DE-224 定时任务退出码语义加固 · 含脚本改动必派 R11 · 12-08 前*