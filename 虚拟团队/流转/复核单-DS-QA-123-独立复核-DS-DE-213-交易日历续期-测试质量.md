# 复核单：DS-QA-123 独立复核 DS-DE-213（交易日历续期 · 分支 B）

> **复核单号**：DS-QA-123　**委托角色**：PM　**承接角色**：测试/质量（独立会话）
> **被复核单**：DS-DE-213（索引 #443）　**签发时间**：2026-11-27 21:5x
> **性质**：R11 独立复核（本轮不写库，但**交付物含自动写库路径**）
> 📌 提示词见会话正文

---

## §零 复核对象

| # | 对象 | 路径 | 说明 |
|---|---|---|---|
| 1 | 续期重试器 | `scripts/dsde213/refresh_calendar.py`（11,424 B） | 拉源 → A-0/A-1 闸门 → 完整覆盖才写 JSON + 写库 |
| 2 | 服务单元 | `scripts/dsde213/fusiontrader-calendar-retry.service` | `ExecStart=… refresh_calendar.py --commit` |
| 3 | 定时单元 | `scripts/dsde213/fusiontrader-calendar-retry.timer` | `OnCalendar=*-*-* 20:30:00`，`Persistent=true` |
| 4 | 交付件 | `虚拟团队/流转/交付-DS-DE-213-交易日历续期至2027-数据工程.md` | 结论：分支 B，不写库 |
| 5 | 证据 | `data/dsde213/`（fetch_log / retry / gate_selftest / db_fp / regression） | 不入 git |

**交付方结论**：分支 B —— akshare 源截至 2026-11-27 仅覆盖到 2026-12-31，2027 为 0 条，本轮不写库、不改 JSON。

**PM 已做的初核**（供你复核，不作结论）：库内 `MAX=2026-12-31 / 4128 行`；`data/de030/trade_calendar_hist.json` mtime 仍为 11-12、123,325 B；timer **未安装**到 `/etc/systemd/system`。

---

## §一 复核目的

确认：① 分支 B 判定是否成立（不是"偷懒不干活"）；② **闸门是否真的能挡住不完整/脏数据**（因为它将无人值守自动写库）；③ 本轮确实未写库；④ 重试与兜底机制是否可用。

---

## §二 必须独立验证的点

### A. 三机械

- A1 报告 mtime 晚于本复核单；
- A2 首屏署名「测试/质量（独立会话）」；
- A3 结论指向可复跑命令或证据文件。

### B. 分支 B 判定正确性

- B1 读 `data/dsde213/fetch_log_*.json`：`func`、`count`、`min`、`max`、`has_2027`、`akshare_version` 是否自洽；
- B2 **可选独立重拉**（有网即可，约 3s）：`calendar_trade_date_hist_sina` 当前 `max` 是否仍为 2026-12-31。若网络不可用，注明「未独立重拉」，不得仅凭交付方日志下结论；
- B3 若 B2 显示源已有 2027（哪怕部分），则分支 B 判定错误 → 本单直接 FAIL。

### C. 闸门正确性（**本单最重要**）

`refresh_calendar.py` 的 A-0/A-1 闸门是自动写库前的最后一道关。必须**独立构造反例**验证：

- C1 独立执行 `python data/dsde213/gate_selftest.py`，确认 4/4；
- C2 自己另造 4 组数据（**不得只用交付方给的用例**）：
  1. `MAX=2027-12-31` 且 2027 条数 = **240**（下边界）→ 应通过；
  2. `MAX=2027-12-31` 且 2027 条数 = **250**（上边界）→ 应通过；
  3. `MAX=2027-12-31` 且 2027 条数 = **239 / 251** → 应拒绝；
  4. `MAX=2027-12-31`、条数 243，但**混入 1 个周六** → 应拒绝；
- C3 核对闸门是否**同时**校验：`MAX`、条目数区间、无周末、无重复、无乱序、跨年连续；
- C4 核对「部分覆盖」（如 `MAX=2027-06-30`）是否**绝不触发写库**。

### D. 写库路径安全性

- D1 `--commit` 无条件出现在 service ExecStart 中：命中完整覆盖即自动写生产库。请评估该自动路径的防护是否充分：
  - 是否先备份旧 JSON（且命名带时间戳、不覆盖）；
  - 是否走 `refresh_trade_calendar` 六步（`wal_checkpoint` → 备份库 → fp_before → 写 → fp_after → fp_diff 仅 trade_calendar）；
  - `fp_diff.unexpected != []` 时是否**停手**而非继续；
  - 是否幂等（重复执行不新增）。
- D2 若 D1 任一防护缺失 → 记 **阻断**，因为无人值守。

### E. 未写库自证

- E1 `MAX(trade_date)` 与 `COUNT(*)` 是否仍为 `2026-12-31` / `4128`；
- E2 `trade_calendar_hist.json` 的 mtime 与 SHA256 是否与 `trade_calendar_hist_before_20261127_211103.json` 快照一致；
- E3 `data/dsde213/regression_no_write.txt` 是否可复跑且逻辑自洽。

### F. 重试与兜底机制

- F1 `retry_start=2026-12-01` 的门禁是否生效（早于该日应 `not_in_window` 且不发写库动作）；
- F2 timer `OnCalendar=*-*-* 20:30:00` + `Persistent=true`：每天 20:30 跑是否合理？`Persistent=true` 在宕机补跑时会不会造成「补跑即写库」的意外；
- F3 交付件是否写明 **2026-12-20 兜底**（交易所公告 + baostock/tushare 双源逐日比对、不一致即停）；
- F4 timer 未安装：确认交付方未擅自 `sudo systemctl enable`。

---

## §三 必答三问

1. 分支 B 判定成立吗？源现在真的没有 2027 吗？
2. 闸门能挡住「半截日历 / 缺节假日 / 含周末」吗？自动写库安全吗？
3. 本轮有没有偷偷写过库或改过 JSON？

---

## §四 输出要求

- 报告落 `虚拟团队/流转/复核报告-DS-QA-123-独立复核-DS-DE-213-交易日历续期-测试质量.md`
- 结论四选一：`PASS` / `PASS_WITH_CAVEAT` / `FAIL` / `无法复核`
- 每条结论带 **命令 + 输出** 或行号；构造反例须贴代码与结果
- 只读：不得写库、不得改 JSON、不得安装/启动 systemd 单元、不得改仓库文件、不得 `git add`
- 允许：网络重拉（B2）、在 `/tmp` 构造测试数据

---

*PM · 2026-11-27 PM-648 · DS-QA-123*
