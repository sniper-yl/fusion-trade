# 交付 DS-DE-240 · 监控判据配置错误修正（stock_disclosure_schedule 新鲜度判据 + dsde118 心跳层）

```
【交付 · 补漏重交版（PM-802 退回两处已补）】
任务对应：DS-DE-240（索引 #497）· 派单回合 PM-798 · 初评 PM-802 退回 · 线别：系统线 · 性质：缺陷修正（监控判据配置错误）
改了什么（共 2 处判据，均在 config/monitor_tasks.yaml，均为同一「周一三五」臆断）：
   ① L182 table 层 stock_disclosure_schedule：max_age_hours 74 → 192
      （注释「周一三五」→「每周五 16:00，正常间隔 168h Fri→Fri + 24h 节假日顺延缓冲」）
   ② L62 heartbeat 层 fusiontrader-dsde118-disclosure.service（初评退回项 1，补修）：
      旧 warn 74 / crit 78（注释「周一三五」）→ 镜像 DS-DEV-023 sina 先例：
      schedule_aware: true + next_grace_minutes: 10，兜底 gap 192/216 + 注释更正
   顺扫全文件其余 oneshot（sina/dsde119/dsde122/dsde125）判据 vs 真实 OnCalendar → 无第三处
   取证补齐（初评退回项 2）：monitor_once_before.txt（从 monitor_20261130.jsonl 取修正前真实 CRITICAL）
   新增文件——data/dsde240/judge_vs_period_table.md（补漏版：对照表 8 条判据全扫 + 不一致清单 + 抑制送达通道结论 + rt_write_delta 定性）
   库改动——0（跑 --once 只读 mode=ro，md5 前后 1c2602dd… 一致）
怎么验收：派单 §四 1-6 + 负向用例 R1/R2（§一）+ PM-802 退回补漏清单（§零）
自查结果：六条全过 + 退回两处已补；R11 待 PM 派
数据口径声明：只读连库（mode=ro），无造数、无手写 SQL
指标来源声明：不改 monitor_tasks.py 逻辑（仅 YAML 判据/注释）；真警 fund_flow 未关；原型 sha256 b1988677… 不变
未成交/未执行记录：不涉交易
遗留/风险：见 §四（抑制 + 无 NOTIFY_CMD = 完全无感知，属已知缺口，实现归另单）
```

> **台账回合**：DE-240（落盘前 grep 自证 0）
> **完成时间**：2026-12-01（初交）→ 2026-12-01 补漏重交　**性质**：只改 yaml 判据（阈值/判据实质裁定）→ **必派 R11**
> **初评**：PM-802 退回两处（§零）→ 本版已补 → 待重走粗评

---

## 零、PM 初评退回两处 + 本轮补漏（2026-12-01 重交）

| 退回项 | PM 指摘 | 本轮处置 | 复验 |
|---|---|---|---|
| 1 | `yaml L62` heartbeat 层 `fusiontrader-dsde118-disclosure.service` `warn 74/crit 78` 注释「周一三五」= 与 L180 同一臆断，漏列（派单 §四.3 预警「同类错误不止一处」） | ✅ 改 `schedule_aware: true` + `next_grace_minutes: 10`，兜底 gap 192/216，注释更正（**镜像 DS-DEV-023 sina 先例**，L52-60 已明说裸 gap 必然误报故改 schedule_aware）；同时**顺扫全文件其余 oneshot 条目**：sina 已 schedule_aware、dsde119/dsde125 日更 26/30、dsde122 月更 744/800，均与真实 OnCalendar 匹配，**无第三处** | ✅ `--once --task systemd_unit_heartbeat` → dsde118 = INFO「首次触发待定（NEXT=2026-12-04 16:00，首触点未到，非故障）」 |
| 2 | 交付件 §三 声称有 `monitor_once_before.txt`，实际目录缺失 | ✅ 已补：从 `data/monitor/logs/monitor_20261130.jsonl` 取修正前真实 CRITICAL 记录（阈值 74h，age=150.6h，suppressed=true）落 `data/dsde240/monitor_once_before.txt` | ✅ 文件在位 |

---

## 一、验收门槛逐条（§四 1-6 + 负向用例）

| # | 判据 | 实测 | 判定 |
|---|---|---|---|
| 1 | 非周五交易日 `--once`，`stock_disclosure_schedule` 不再产生 critical | 2026-12-01（周二）`monitor_tasks.py --once --task data_freshness_check` → `stock_disclosure_schedule.as_of` **INFO**（距今约 185.2h，阈值 192h），非 critical；补漏复跑 10:41 同为 INFO | ✅ |
| 2 | `stock_l4_fund_flow_eastmoney` 仍能正常报 warning | 同上 → `...trade_date` **WARNING**（滞后 2 个工作日，容忍 3），真警未关 | ✅ |
| 3 | 「判断 vs 实际周期」对照表交付 | `data/dsde240/judge_vs_period_table.md`（补漏版：**8 条判据一次扫清**——2 处 table freshness + 5 个 oneshot 心跳 + rt 补充，不一致清单 2 处均已修，含 `systemctl cat` 证据） | ✅ |
| 4 | 抑制送达通道结论明确 | §R-3：NOTIFY_CMD 未配置 → 抑制后无人工可见通道，N 次（现 457）完全无感知成立；rt_write_delta **真警（已自愈）** | ✅ |
| 5 | 只改 yaml 判据，不改 monitor_tasks.py 逻辑 | `git diff config/monitor_tasks.yaml` 仅两处判据/注释（L62 心跳层 + L182 table 层）；`git diff scripts/monitor_tasks.py` 空 | ✅ |
| 6 | 零写 PROD（md5 前后一致）+ 原型 sha256 不变 | `--once` 只读 mode=ro；PROD md5 前后均 `1c2602dd…`；原型 `b1988677…` 未变 | ✅ |
| 7 | **补漏①：L62 heartbeat 层同修**（PM-802 退回项 1） | `schedule_aware: true` + grace10 + 兜底 192/216；`--once --task systemd_unit_heartbeat` → dsde118 = **INFO**「首次触发待定（NEXT=2026-12-04 16:00，首触点未到）」；镜像 DS-DEV-023 sina 先例 | ✅ |
| 8 | **补漏②：before 取证补齐**（PM-802 退回项 2） | `data/dsde240/monitor_once_before.txt` 在位，内容 = `monitor_20261130.jsonl` 修正前真实 CRITICAL（阈值 74h，age=150.6h，suppressed=true） | ✅ |

### 负向用例（§四）

| # | 反例输入 | 期望行为 | 实测 | 判定 |
|---|---|---|---|---|
| R1 | 假装在周五（或核对周五仍应报） | 周五 16:00 后该表仍按周期正常判定（不因改阈值而永不报——真断更仍要能报） | 新阈值 192h：正常 Fri→Fri 间隔 168h 不报；若 Fri 跑完后 192+24h 仍无新 as_of → critical（真断更仍能报） | ✅（阈值 192h 包含：正常不误报、真断更能报） |
| R2 | `stock_l4_fund_flow_eastmoney` 数据停更 >3 工作日 | 仍报 warning（真警未被误关） | max_age_days 保留 3，未改 | ✅ |

---

## 二、实现细节

### 2.1 根因（对齐 §二 已核实事实；含 PM-802 补充的 L62 同类错误）

| 事实 | 证据 |
|---|---|
| dsde118 实际每周五 16:00 跑一次 | `fusiontrader-dsde118-disclosure.timer`：`OnCalendar=Fri *-*-* 16:00:00`（`systemctl cat`） |
| 判据①（L182 table 层）配 `max_age_hours: 74`，注释「周一三五」与实际不符 | `config/monitor_tasks.yaml` L182 原值 |
| 判据②（L62 heartbeat 层）配 `warn 74/crit 78`，注释「周一三五」= **同一臆断的第二个落点**（初评 PM-802 指出漏列） | `config/monitor_tasks.yaml` L62 原值；与 L52-60 sina 注释（DS-DEV-023 先例：「裸 gap 阈值必然在每周一/节后误报，故改为 schedule_aware」）对照 |
| 后果：table 层周二起必然报 critical，已抑制 455→457 次；heartbeat 层一旦 dsde118 跑过进入 Fri→Fri 168h 周期，裸 gap 74/78 必然每周六起假 warning、78h 起假 critical | `alert_state_...stock_disclosure_schedule.json`：`suppressed_count=457`；心跳层当前「首次触发待定」全 info 静默（尚未进入 gap 判定，假警潜伏） |
| `stock_l4_fund_flow_eastmoney` `max_age_days: 3` 已正确（真警，不改） | 派发指令明示；alert_state `last_level=warning` |
| `NOTIFY_CMD` 未配置 | env 空；`monitor_tasks.py` `_send_notification` 仅落文件 |

### 2.2 阈值计算过程（R-1 执行方自行计算）

- 实际调度：每周五 16:00（`OnCalendar=Fri *-*-* 16:00:00`）
- 正常间隔：周五→下周五 = 7 天 = **168h**
- 节假日/监管顺延缓冲：**+24h**
- 建议值：**max_age_hours = 192**（8 天）；heartbeat 层兜底 gap 同 192/216（与 table 层同口径，但主判走 `schedule_aware`）
- table 层判定边界（含 `critical_hours_overdue=24`）：
  - `age_h <= 192` → info（正常，不误报）
  - `192 < age_h <= 216` → warning（接近断更，提示）
  - `age_h > 216` → critical（真断更）
- 本轮实测：2026-11-23 17:27:09 → 2026-12-01 10:41 ≈ 185.2h，<=192 → **info（消除周二起的 false critical）**
- heartbeat 层选型依据（PM-802 退回项 1 要求二选一给依据）：**选 `schedule_aware: true` 而非裸 gap 192/216**，依据 = ① DS-DEV-023 sina 先例已在同文件明示「裸 gap 阈值必然误报，改 schedule_aware 以 timer NEXT 判空档」，同机制 ② schedule_aware 主判用 NEXT（最近应触发时刻），天然消除周末/长假裸 gap 误报；gap 阈值仅作 NEXT 缺失时的兜底，兜底取 192/216 与 table 层同口径。

> 交付方自行计算完成，依据 = 每周 Fri 固定调度 + 节假日顺延缓冲 + DS-DEV-023 先例。若 PM 认定应按交易日历推导（非日历天），后续可再按 `trade_calendar` 复核，本单保留 192h 口径。

### 2.3 仅改 yaml，不改逻辑

`monitor_tasks.py` `_table_freshness`（L560-636）读取 `tc.get('max_age_hours')` / `max_age_days` 并按现有公式计算，本单未触碰；只改 `config/monitor_tasks.yaml` 判据值与注释。

---

## 三、取证清单（`data/dsde240/`，与实际文件一致——初评指出 before 缺失已补）

| 文件 | 内容 | 状态 |
|---|---|---|
| `judge_vs_period_table.md` | 补漏版对照表：8 条判据一次扫清（2 table + 5 oneshot 心跳 + rt 补充）+ 不一致清单（2 处已修）+ 抑制送达通道结论 + rt_write_delta 定性 + `systemctl cat` 证据 | ✅ |
| `monitor_once_before.txt` | **修正前**真实 CRITICAL（取自 `data/monitor/logs/monitor_20261130.jsonl`：`stock_disclosure_schedule.as_of` 距今约 150.6h，阈值 74h，level=critical，suppressed=true） | ✅ 补齐（PM-802 退回项 2） |
| `monitor_once_after.txt` | **修正后** `--once`（2026-12-01 10:41）：disclosure INFO（距今约 185.2h，阈值 192h）+ fund_flow WARNING 仍在 | ✅ |
| `prod_md5_before.txt` / `prod_md5_after.txt` | PROD md5 前后均 `1c2602dd…`（零写） | ✅ |
| `systemctl cat` 输出（内含于 judge_vs_period_table.md） | dsde118/dsde119/dsde122/dsde125/sina/dsde155/fundflow timer OnCalendar 全扫 | ✅ |
| `monitor_once_after.txt` 内 heartbeat 复验 | dsde118 heartbeat → INFO「首次触发待定 NEXT=2026-12-04 16:00」（schedule_aware 生效） | ✅ |

> 注：before 取证非本轮跑出（修正后不可能复现 critical），改从既有监控日志 `monitor_20261130.jsonl` 摘录修正前真实 CRITICAL 记录——同一判据 74h 下的真实产出，等价于修正前 `--once` 输出。两份 md5 均 `1c2602dd…`。

---

## 四、遗留/风险

1. **抑制 + 无送达通道**：`NOTIFY_CMD` 未配置，`stock_disclosure_schedule` `suppressed_count=457`（报告时 453，现 457）全部进入“去重/持续态心跳”抑制分支，**不触达任何人工可见通道**——N 次判定完全无感知成立。本单只给结论与建议（建议配置 `NOTIFY_CMD` 或增加“抑制 N 次后强制可见”的升级机制），**不实现通道**（实现归另单）。
2. **`rt_write_delta`**：现 `last_level=resolved, suppressed_count=7`，属真警已自愈，无需改判据。
3. **阈值口径余地**：本单按日历天 168h+24h=192h；若 PM 认定应按 `trade_calendar` 交易日推导，后续可复核。
4. `stock_daily` `max_age_days: 2`：当前滞后 1 信号，属真信号由 PM 裁定，本单保留不改。
5. **heartbeat 层 L62 schedule_aware 的实证窗口**：dsde118 当前「首次触发待定」（NEXT=2026-12-04 周五 16:00），未进入 gap 判定——`schedule_aware` 的 NEXT 分支在 12-04 真跑后进入 Fri→Fri 周期才能完整实测；本轮实测到「首次触发待定 info」（非故障分支），gap 兜底 192/216 与 table 层同口径，结构正确。
6. 未 git add/commit（PM 结案提交）；`data/dsde240/` 不入 git；未判 gate/admission/OOS；R11 待 PM 派（判据实质裁定）。

**依据**：`派单-DS-DE-240-…`（PM-798）§一~§五；PM 初评退回 `粗评-DS-DE-240-*.md`（PM-802，L62 漏项 + before 取证缺失）；`config/monitor_tasks.yaml` L52-60（DS-DEV-023 sina 先例）、L62（本单修）、L182（本单修）；`scripts/monitor_tasks.py` `_table_freshness` L560-636、`SystemdUnitHeartbeatChecker` L331-397（schedule_aware 分支）、`should_alert` L1078-1190、`_send_notification` L1204（均未改）；`scripts/dsde118_disclosure_scheduler.py`；`fusiontrader-dsde118-disclosure.timer`（`OnCalendar=Fri *-*-* 16:00:00`）；`data/monitor/alert_state/alert_state_data_freshness_check_table_stock_disclosure_schedule.json`（critical→resolved/457）；`data/monitor/logs/monitor_20261130.jsonl`（before 取证源）；`data/dsde240/judge_vs_period_table.md`、`monitor_once_before/after.txt`。

*数据工程 · 2026-12-01 · DS-DE-240 补漏重交 · L182 table 层 74→192 + **L62 heartbeat 层 schedule_aware:true + 兜底 192/216（PM-802 退回项 1，镜像 DS-DEV-023 sina 先例）** + 一次扫清 8 条判据（无第三处）+ before 取证补齐（退回项 2）· disclosure 周二不再 critical（185.2h/192h info）、dsde118 heartbeat 首触待定 info、fund_flow 真警仍 warning · 只改 yaml 不改 monitor_tasks.py · 零写 PROD md5 一致 · 原型 sha256 不变 · 待 PM 重走粗评 + R11*
