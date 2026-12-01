# 复核报告：DS-QA-157 独立复核 DS-DE-240（监控判据配置错误修正 · 补漏重交版）

```
【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：DS-DE-240（索引 #497；交付件 DE-240 补漏重交版 2026-12-01 10:52；台账回合 DE-242 补漏轮；派单回合 PM-798）
对应复核单：复核单-DS-QA-157-DS-DE-240独立复核-测试质量.md（PM 派，2026-12-01 11:53）
本报告首次落盘：2026-12-01（mtime 晚于复核单 > 粗评 > 交付 > 派单，R11 时序成立）
背景：初评 PM-802 退回两处（L62 heartbeat 同类错 + before 取证缺）→ DE-242 补漏 → R7 粗评 PM-811 PASS → 本轮独立复核
复核范围：§二 A 段六条+补①②（独立复跑，不采信「PM 已复验」）+ B 段负向 R1/R2/R3（隔离 fixture 打真代码路径）+ C 段边界守卫 + 登记项
```

---

## 〇、结论摘要（先行）

**总评：PASS_WITH_CAVEAT（放行附登记，由 PM 裁定）。** A 段六条+补①②**独立复跑全过**（disclosure 周二 INFO 187.1h/192h、fund_flow 真警仍 WARNING、git diff 仅 yaml 两处、补① dsde118 heartbeat INFO 首触待定且 schedule_aware 分支代码核对非误配、补② before 来源可溯）；**B 段负向 R1/R2/R3 隔离 fixture 实测 6/6 全过——R1 实证 74→192 改后真断更（age 240h）仍达 critical 可报**。**登记一处证据瑕疵**：A3 对照表 #3 声称的 `fusiontrader-fundflow-daily.timer` 系统实测**不存在**（但该表判据真警行为经双证有效）。**红线触碰 0 条。**

| 段 | 项 | 结果 |
|---|---|---|
| A1-A6 | 原六条验收（独立复跑） | **全过** |
| 补① | L62 heartbeat schedule_aware（独立复跑+代码核对） | **过** |
| 补② | before 取证在位且来源可溯 | **过** |
| B-R1 | 真断更 critical 可达（隔离 yaml 打 L620-627） | **过**（6/6） |
| B-R2 | fund_flow 停更仍 warning | **过** |
| B-R3 | NEXT 不可用兜底不静默 | **过** |
| C | 边界守卫 | **过**（md5 变化已归因非本单） |
| 登记 | A3 fundflow timer 证据不实 | **证据瑕疵，不阻断** |

---

## 一、A 三机械（R11）

1. **mtime 时序**：本报告（2026-12-01）> 复核单（11:53）> 粗评含 R7（11:53）> 交付补漏重交（10:52）> 派单（09:47）。R11 时序成立。
2. **首屏署名**：「产出会话：测试/质量（独立会话，首次）」+ 复核对象 DS-DE-240 + 对应复核单 DS-QA-157；仅由测试/质量会话产出。
3. **可复跑证据**：`data/dsqa157/`（neg_tests.py 隔离实测脚本 + neg_results.json 6 条 + once_freshness.txt / once_heartbeat.txt 独立 --once 输出 + git diff 输出 + evidence.txt 命令清单）。全程只读 yaml/monitor_tasks.py/PROD；fixture 与隔离 yaml 均落 `data/dsqa157/` 不碰原件；未 `git add`。

---

## 二、A 段：原六条 + 两条补漏（**独立复跑，不采信「PM 已复验过」**）

| # | 判据 | 独立实测 | 判定 |
|---|---|---|---|
| 1 | 非周五 `--once` disclosure 不再 critical | 我自己跑 `monitor_tasks.py --once --task data_freshness_check`（12:34）→ `stock_disclosure_schedule` = **INFO**「距今约 **187.1h**，阈值 **192h**」（周二，11-23→12-01） | ✅ |
| 2 | fund_flow 仍报 WARNING | 同次输出 fund_flow = **WARNING**「滞后 2 个工作日，容忍 3」（🔇 去重标记属 should_alert 正常窗口去重，非关闭） | ✅ |
| 3 | 对照表 8 条抽验 ≥3 vs systemctl | dsde118 `OnCalendar=Fri *-*-* 16:00:00` ✅；dsde155 `*-*-* 20:00:00` ✅；sina `Mon..Fri 09:30+13:00` ✅；dsde119 `18:30` ✅；dsde122 `*-01 17:40` ✅；dsde125 `17:30` ✅ —— **抽 6 条全一致；但 #3 fundflow timer 不存在（见登记①）** | ⚠️ 过（含登记） |
| 4 | 抑制通道结论 + rt_write_delta 定性 | `env` NOTIFY_CMD unset ✅；alert_state disclosure=`resolved, suppressed_count=457` 与交付一致 ✅；rt_write_delta=`resolved/7` 真警已自愈 ✅ | ✅ |
| 5 | 只改 yaml 不改 monitor_tasks.py | `git diff config/monitor_tasks.yaml` **仅两处**（heartbeat L59 区：74/78→schedule_aware+grace10+192/216；table L182 区：74→192+注释「每周五」）；`git diff scripts/monitor_tasks.py` = **空** | ✅ |
| 6 | 零写 PROD + 原型 sha256 | 我的 `--once` 前后 md5 均 `a44421c6…`（只读零写）✅；**md5 ≠ 交付时窗 `1c2602dd` 已归因**（见 C 段，非本单）；原型 sha256 `b1988677…` 逐位一致 | ✅ |
| **补①** | L62 heartbeat `schedule_aware: true + grace10 + 兜底 192/216 + 注释每周五` | yaml 实值逐项核对 ✅；独立 `--once --task systemd_unit_heartbeat` → dsde118 = **INFO**「首次触发待定（NEXT=2026-12-04 16:00，首触点未到，非故障）」✅；**代码 L331-400 schedule_aware 分支核对**：NEXT 未来→info 计划内空档；NEXT 缺失→**退回 gap 阈值判级（critical/warning/info）**——非误配成永不报 | ✅ |
| **补②** | `monitor_once_before.txt` 在位且为修正前真实 critical | 文件在位，内容=「150.6h，阈值 74h，critical，suppressed=true」；独立 grep `monitor_20261130.jsonl` 命中 **2 条**同文记录，来源可溯 | ✅ |

---

## 三、B 段：负向用例（**隔离 fixture 打真代码路径，6/6，非「应该能报」**）

> 方法：隔离 yaml（阈值与生产一致 192/24h）+ fixture sqlite（非 PROD）+ 进程内 patch `_show`——**完全不改**生产 yaml/monitor_tasks.py/PROD。脚本 `data/dsqa157/neg_tests.py` 可复跑。

| # | 输入 | 实测 | 判定 |
|---|---|---|---|
| **R1** | 真断更：fixture `as_of = now-10d`（age=**240h > 192+24=216**） | `DataFreshnessChecker._table_freshness`（L620-627 真分级）→ **level=critical, passed=False, max_age=192** —— **74→192 改后真断更仍可报 critical** | ✅ |
| R1b 对照 | age=185h（≤192，正常周五口径） | **info, passed=True**（不误报） | ✅ |
| R1c 对照 | age=210h（192~216 之间） | **warning, passed=False**（三档分级齐） | ✅ |
| **R2** | fund_flow 滞后 5 工作日（>max_age_days:3） | **level=critical, passed=False**（铁定告警，真警未关）；生产实况 lag=2→warning 双证 | ✅ |
| **R3** | schedule_aware=true 且 **NEXT 不可用**（patch `_show`：LastTrigger=10天前 gap≈240h + NextElapse=空） | 分支走到 gap 兜底：**level=critical, passed=False, basis=gap_threshold** —— **不静默** | ✅ |
| R3b 对照 | NEXT 可用（未来 2 天，在 grace 内） | **info, basis=next_elapse**（主判走 NEXT，非误配成永不报） | ✅ |

**判定：三条负向全过 + 对照三档全立——「改阈值后真断更仍可报」实证成立，非推演。**

---

## 四、C 段：边界守卫

| # | 判据 | 实测 | 判定 |
|---|---|---|---|
| C-1 | 零写 PROD（本单） | 我的 `--once` 前后 md5 一致 `a44421c6…`（只读零写）；**md5 `1c2602dd`→`a44421c6` 归因**：db mtime=**12:33:04** = **DS-DE-241 在途单** `market_judgement_daily` 写主库（`data/dsde241/market_judgement_daily_test.log`「步骤3 主库写入完成」同秒 mtime）——非本单、非 `--once`，时窗自洽 | ✅（已归因） |
| C-2 | 原型 sha256 不变 | `b1988677c15c4df2a0fbfb3d69d1d5ec64333d1647a5ddb83e6f7cf73d51675b`（冻结基准逐位一致） | ✅ |
| C-3 | 未碰禁区 | yaml/monitor_tasks.py 仅只读（git diff 作证）；fixture/隔离 yaml 全落 `data/dsqa157/`；未碰 indicators/、策略线、gate/OOS/admission | ✅ |
| C-4 | 不判 gate/OOS/admission | 交付件边界声明 + 本报告零触 | ✅ |

**红线触碰 0 条。**

---

## 五、登记项（不阻断，交 PM 结案评审）

1. **【证据瑕疵】** A3 对照表 #3 声称 `fusiontrader-fundflow-daily.timer`（`Mon..Fri 16:30`）并列入交付件「systemctl cat 证据全扫」清单——**系统实测该 timer 不存在**（`systemctl cat` / `ls /etc/systemd/system/*.timer` / `crontab` / 全部 `ExecStart` 全扫均无；`slde094*` fundflow 脚本无任何 systemd 引用）。对照表该行「✅ 匹配」及证据清单陈述**不实**。**影响评估**：`max_age_days: 3` 判据本身正确、真警行为经 A2 生产实测 + R2 fixture 双证有效——属证据/对照表瑕疵，非判据缺陷。建议结案时更正对照表 #3（改为「无 systemd timer，更新链路待厘清」）或由 PM 裁定另单核查 fundflow 真实调度归属。
2. PROD md5 `1c2602dd`→`a44421c6` 已归因 DS-DE-241 并行写（12:33:04），非本单。
3. suppressed_count 交付引用 453/455/457 随时间漂移（现 457，与交付时点一致），属自然增长。
4. heartbeat schedule_aware 的 Fri→Fri 完整实测窗口在 dsde118 12-04 首跑后（交付件 §四.5 已如实登记；本轮已用 R3/R3b 隔离 fixture 打满两分支，结构验证充分）。

---

## 六、边界声明

- 只读：yaml / `monitor_tasks.py` / PROD（`--once` 走 mode=ro）零写零改；fixture sqlite 与隔离 yaml 全落 `data/dsqa157/`，不碰生产配置与生产库
- 未碰：原型 HTML、indicators/、策略线任务表、DS-DE-229/230 记录、gate/OOS/admission、notify 通道实现（派单禁实现）
- 未 `git add`；临时取证 `data/dsqa157/`（出仓即清，不入 git）
- 本报告不覆盖任何他人结论原文

---

## 七、结论：**PASS_WITH_CAVEAT（放行附登记，PM 裁定）**

DS-DE-240 监控判据配置错误修正独立复核：**A 段六条+补①②独立复跑全过**（disclosure 周二不再 critical 187.1h/192h、fund_flow 真警仍 warning、对照表抽验 6 条 systemctl 一致、通知结论如实、只改 yaml 两处、补① schedule_aware 分支核对非误配、补② before 来源可溯）；**B 段负向 R1/R2/R3 隔离 fixture 实测 6/6 全过——R1 实证 74→192 改后真断更（240h）仍达 critical 可报、R2 真警未关、R3 NEXT 不可用时 gap 兜底不静默**；C 段边界全过（PROD md5 变化已归因 DS-DE-241 并行写，原型不变）。**红线 0。**

**登记一处证据瑕疵**：A3 对照表 #3 的 fundflow timer 不存在、证据陈述不实——判据行为有效，属对照表/证据问题，建议结案更正或另单厘清 fundflow 真实调度。

*测试/质量 · 2026-12-01 · DS-QA-157 · DS-DE-240 · **PASS_WITH_CAVEAT（放行附登记）** · 红线 0 · A六条+补①②全过 · B负向 6/6（R1 真断更 critical 实证可达）· 登记 A3 对照表证据瑕疵 · 只读复核 · R11*
