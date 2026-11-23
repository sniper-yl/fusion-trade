# 交付 · DS-DE-051 · 长任务「产出非零断言 + 失败告警」机制（数据工程）

- **编号**：`DS-DE-051`（索引 #172）
- **交付方**：数据工程
- **交付时间**：2026-11-14 18:5x
- **依据**：`派单-DS-DE-051-长任务产出断言与失败告警机制-数据工程.md`（PM，11-14 13:1x 派、14:5x 正式重发，台账 PM-203）
- **一句话**：本单为**复用核验交付**——`DS-DE-044`（索引 #169，13:31 交付）已落地「产出非零断言 + 失败告警」三件套并接入 de037/de024，经逐项核验**已满足本单验收 1~8 全部八项**，故**复用不重复造轮**（依派单 §七前置核查指令），并追加**真实运行告警证据**（`data/_alerts/` 19 条 DE037 告警，证明机制已在生产调度上真实触发）。零写生产库、零改 `src/` 正式逻辑、零新增脚本。

---

## 一、与 DS-DE-044 的关系（复用而非重做）

派单 §七明令：执行本单前先核查 `交付-DS-DE-044-…md` 与 `scripts/` 现状；**若 044 交付已满足本单验收 1~8，则复用并逐项核验、不重复造轮；仅 044 未覆盖的增量才需新做**。

核查结论：**044 交付已 100% 覆盖本单任务 1~3 与验收 1~8**，无 044 未覆盖的增量需新做。本单因此不做任何新脚本/新改造，仅做：
1. **逐项核验**（§二）——对 044 三件套 + 两脚本接入点重跑 grep / 自测，确认现行可复跑；
2. **追加真实运行证据**（§三）——044 交付时 `data/_alerts/` 为空（自测告警落 tmpdir）；截至本单核验时点，`data/_alerts/` 已累积 **19 条真实 DE037 告警**（14:14→18:43，每 15 分钟调度一轮），证明机制已从「自测可用」升级为「生产调度上真实触发」。

---

## 二、验收 1~8 逐项核验（复用 044 交付物）

| # | 验收项 | 达成判据 | 核验方式与结果 |
|---|---|---|---|
| 1 | 机制可复用 | 通用模式，非写死单脚本 | `scripts/task_guard.py`（9201B）提供 `guard_start` / `guard_snapshot` / `guard_finish` / `check_consecutive_zero` 通用函数，task/progress_json/metric/expected_min 全参数化；`task_run_wrapper.py`（2968B）经 `--task/--progress/--metric/--real` 参数驱动，任意长任务可复用。**✅** |
| 2 | 产出下限 | 每个接入任务有期望下限配置 | de037 `guard_start(..., expected_min=_base_rows + max(1, len(pending)//2))`（L278，动态=启动基线+待抓量一半）；de024 同构（L104）。下限经 `_write_expected_min` 落进度文件 `expected_min_*` 字段。**✅** |
| 3 | 不达标即告警 | 实际<下限 → 非零退出 + 写告警 | 自测 T1 重跑 FAIL → 落告警 + `os._exit(3)` 真非零码（`sys.exit` 在 atexit 内无效，044 已实测修正）；**真实佐证**：19 条 DE037 告警均 `atexit_assert` 触发。**✅** |
| 4 | 失败不静默 | 异常不被吞成 no_data/rows=0 | de037 L138-144 现行含 `TypeError→no_data` 禁令：异常一律走重试/`RuntimeError` 上抛，仅 `df is None or len(df)==0` 才置 `no_data`（DS-DE-037 退回补充已修，grep 可定位）；守卫在错误循环致 rows 零增长时亦断言 FAIL。**报错与真无数据可区分**。**✅** |
| 5 | 落地真实脚本 | ≥接入 de037 + de024 | `de037_fetch_seats.py`：import L27 + guard_start L278 + guard_snapshot L297/L307；`de024_family_b.py`：import L37 + guard_start L104 + guard_snapshot L191。grep `guard_start\|guard_snapshot` 两脚本均命中。**✅** |
| 6 | 自测证明 | ≥1 触发告警自测 + 运行输出 | `scripts/test_task_assertion.py`（5500B）本单重跑 **3/3 PASS、all_pass=True**（T1 触发/T2 不误报/T3 连续零产出自动停，见 §四输出）。**✅** |
| 7 | 零越权 | 零写生产库、零改 src/gate/因子 | 本单零新增零修改（纯核验+本文档）；044 亦只改 `scripts/` 下两脚本 + 新增三脚本 + `data/_alerts/`/`data/de044/`，未写生产库、未改 `src/` 因子/选股/gate、未判 gate、未触样本外。**✅** |
| 8 | 不破坏现有功能 | 产出达标时不误报 | 自测 T2（actual 500 ≥ 下限 100）PASS 零告警，证明达标路径不误报；旁路增强不改抓取主流程，`done.jsonl`/progress 零改动。**真实告警均为真阳性**（见 §三），非误报。**✅** |

**核验结论**：8/8 达成，全部由 044 交付物复用满足，无增量需新做。

---

## 三、追加真实运行证据 · 19 条 DE037 告警（真阳性，非误报）

044 交付时 `data/_alerts/` 为空；本单核验时点累积 **19 条** `DE037_20261114_*.alert.json`（14:14→18:43，每 15 分钟一轮）。逐条解析：

- **签名完全一致且确定性**：19 条均 `expected_min=2534467` / `actual=2534076` / `delta=-391` / `reason=atexit_assert`。
- **触发机理**：de037 每 15 分钟调度一轮，`expected_min = 启动基线 rows + max(1, pending//2)`；但当前 de037 处于**错误循环**——progress_seat.json 显示 `done=219766/220549 (99.645%)`、`err=16195`、`rows` 每轮钉死在 2534076（零净增长，同一批 pending 反复重试失败）。故 `actual < expected_min` → 守卫每轮正确断言 FAIL + 写告警 + `os._exit(3)`。
- **定性 = 真阳性**：这正是 DS-DE-044 要抓的事故共性（de037 崩溃/错误循环、零产出无自报、靠 PM 巡检才发现）。守卫**真实检测到 de037 的产出停滞**，机制有效性的生产级证明。
- **对验收 8 的意义**：验收 8 要求「产出**达标时**不误报」——19 条告警均发生在**产出不达标**（rows 零增长）时，属守卫**应报而报**；达标路径由自测 T2 证明不误报。故不构成误报、不破坏验收 8。

> **⚠️ 移交 PM 巡检（非本单范围）**：19 条告警的**根因是 de037 自身错误循环**（`err=16195`、rows 零增长），守卫只负责「系统自己报」，不负责修 de037。告警高频（每 15 分钟一条）是 de037 故障未排除的症状。建议 PM 据告警派单排查 de037 错误循环（16195 err 为何反复重试失败、rows 何以零增长），**属独立后续单，不在 DS-DE-051 边界内**（本单只交付告警机制）。

---

## 四、自测重跑输出（本单复跑，非引用 044）

项目解释器 `C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe scripts\test_task_assertion.py`，输出：

```
[guard:SELFTEST_T1] start expected_min(rows)>=999999 progress=...\tmpbpg3m5p9\p.json
[guard:SELFTEST_T1] FAIL actual(rows)=5 < expected_min=999999 reason=selftest alert=...\alerts\SELFTEST_T1_*.alert.json
[guard:SELFTEST_T2] start expected_min(rows)>=100 progress=...\tmpjad3hzow\p.json
[guard:SELFTEST_T2] PASS actual(rows)=500 >= expected_min=100
[guard:SELFTEST_T3] AUTO-STOP consecutive_zero_runs=2 (actual 1000 -> 1000, metric=rows)
[selftest] all_pass=True
  T1_alert_triggered               PASS
  T2_normal_no_alert               PASS
  T3_consecutive_zero_autostop     PASS
```

- T1 证明**能真触发告警 + 非零退出**（验收 3/6）；T2 证明**达标不误报**（验收 8）；T3 证明**连续零产出自动停**（验收 1 通用性）。
- 三用例均用临时进度文件 + 临时告警目录，不污染真实 `data/_alerts/`。

---

## 五、零越权声明

- 本单**零新增零修改脚本**（纯核验 + 本交付文档）；复用的 044 三件套与两脚本接入点均未改动；
- **零写生产库**、零改 `src/` 因子/选股/gate 正式逻辑、不判 gate、不进阶段 3、不触样本外、未跑 IC；
- 未重跑抓取、未改已抓数据、未灌库、未删历史（DE-037 done.jsonl / progress_seat.json 零改动）；
- 自测用临时目录，未污染真实 `data/_alerts/`；未创建/修改任何 `复核报告-*.md`（R11 硬条）；
- 项目解释器全路径执行，禁裸 `python`。

---

## 六、证据清单

| 文件 | 内容 | 本单核验动作 |
|---|---|---|
| `scripts/task_guard.py` | 旁路守卫模块（044 交付） | 读全文确认通用函数签名 |
| `scripts/task_run_wrapper.py` | 调度包装层（044 交付） | 读全文确认参数化复用 |
| `scripts/test_task_assertion.py` | 自测（044 交付） | **重跑 3/3 PASS** |
| `scripts/de037_fetch_seats.py` | 接入守卫（L27/278/297/307） | grep 接入点 + L138-144 no_data 禁令 |
| `scripts/de024_family_b.py` | 接入守卫（L37/104/191） | grep 接入点 |
| `data/de044/selftest_result.json` | 044 自测存档 | 存在性确认（1118B） |
| `data/_alerts/DE037_*.alert.json` ×19 | **真实运行告警** | 逐条解析（真阳性，§三） |
| `data/de037/progress_seat.json` | de037 进度 | 解析 err=16195 / rows 零增长根因 |

---

## 七、交接与提醒

1. **本单为复用核验交付，无新码**：机制由 DS-DE-044 落地，本单核验其满足 051 验收 1~8 并追加生产运行证据。两单为接续关系（044 派单早于 051、交付晚于 051 派单）。
2. **de037 错误循环待 PM 派单排查**（§三移交）：19 条告警根因是 de037 自身故障（err=16195、rows 零增长），守卫已尽责报警，修复属独立后续单。
3. **调度联动接线仍待 PM 决策**（沿用 044 交接 2）：`task_run_wrapper.py` 就绪，但既有计划任务动作仍直接指向真实脚本；若要启用「连续 2 次零产出自动停」，需 PM 决定是否把计划任务动作改指向 wrapper（属改任务定义，两单边界外）。
4. **独立复核**：按 R11 由测试/质量独立会话出报告，本交付不自兼、不自产复核报告。建议复核重点：验收 1~8 逐项、19 条告警真阳性判定、自测可复跑、de037 no_data 禁令现行有效。
5. 索引 #172 留 PM 回写「已交付·待独立复核」。

---

*本单交付后：PM 核验 + 附随独立复核（测试/质量）→ 长任务告警机制复用核验闭环。*

*交付 · DS-DE-051 · 2026-11-14 18:5x · 索引 #172 · 复用 044 核验 · 台账 DE-056*
