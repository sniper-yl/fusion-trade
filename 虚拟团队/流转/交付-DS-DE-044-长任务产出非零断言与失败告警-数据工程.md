# 交付 · DS-DE-044 · 长任务产出非零断言与失败告警机制（数据工程）

- **编号**：`DS-DE-044`（索引 #169）
- **交付方**：数据工程
- **交付时间**：2026-11-14 13:31
- **依据**：`派单-数据工程-DS-DE-044-长任务产出非零断言与失败告警-数据工程.md`（PM，11-14 11:5x，监督结论轮次06 P1-5）
- **一句话**：给 de037 / de024 两个长任务脚本加「期望产出下限 + 退出断言 + 失败告警文件 + 连续 2 次零产出自动停任务」旁路机制，并交付可真实触发告警的自测（3/3 PASS）。机制为**旁路增强**，不重写抓取主流程、不改数据口径、不动在跑进度。

---

## 一、执行结果（T1~T3）

### T1 · 长任务脚本加「产出非零断言」✅

新增旁路模块 `scripts/task_guard.py`，两个长任务脚本各加最小侵入的 2~4 行接入：

| 脚本 | 接入点 | grep 定位 |
|---|---|---|
| `scripts/de037_fetch_seats.py` | import（L27）+ `guard_start`（main 内 L278，下限=启动基线 rows + 待抓量一半）+ `guard_snapshot`（进度打印 L297、结束前 L307） | `guard_start\|guard_snapshot` |
| `scripts/de024_family_b.py` | import（L37）+ `guard_start`（todo 计算后 L104，下限=启动基线 `stats.rows` + 待跑量一半）+ `guard_snapshot`（checkpoint L191） | 同上 |

- **期望下限写入**：`guard_start` 把 `expected_min_metric` / `expected_min_value` / `expected_min_set_at` 写入进度文件（`progress_seat.json` / `progress_b.json`），不覆盖其他字段。
- **结束断言**：进程退出（正常 or 崩溃）时断言 `实际产出 >= 期望下限`；不满足 → 写告警 + 非零退出。**崩溃路径由 `atexit` 钩子兜底**（`_atexit_assert`），失败用 `os._exit(3)` 真正置非零退出码（`sys.exit` 在 atexit 内无效，已实测修正）。
- **异常路径同样断言**：atexit 在崩溃/强杀/未显式 finish 的退出路径都执行。

### T2 · 失败告警文件与调度侧联动 ✅

- **告警文件**：断言失败时写 `data/_alerts/<task>_<ts>.alert.json`，含**六要素**：`task` / `pid` / `start_time` / `end_time` / `expected_min` / `actual` / `reason`（+`metric`/`extra`），供 PM 例行检查与监督者 `grep` 机械判定。
- **调度联动**：新增包装层 `scripts/task_run_wrapper.py`，计划任务动作指向它、由它在启动真实抓取脚本**之前**调 `check_consecutive_zero()`：连续 2 次零产出（进度指标无增量）→ 写告警 + 退出码 42 + 建议Disable（沿用 DE-037 二次事故 PM 手动 Disable 的先例，自动化）。**不改计划任务定义本身**（触发频率/参数不动）。
- **可观测**：告警文件 JSON 结构化，字段可机械判定。

### T3 · 可触发告警的自测 ✅

新增 `scripts/test_task_assertion.py`，三个用例全部用**临时进度文件 + 临时告警目录**（不碰真实进度、不污染 `data/_alerts/`）：

| 用例 | 场景 | 结果 |
|---|---|---|
| T1_alert_triggered | 期望下限设为不可能达到的高值（999999），实际 5 | 断言 FAIL、告警落盘（六要素齐）、非零退出 ✅ |
| T2_normal_no_alert | 实际 500 >= 下限 100 | 断言 PASS、**零告警（不误报）** ✅ |
| T3_consecutive_zero_autostop | 连续 3 次零产出 | 第 3 次 `check_consecutive_zero` 返回 True（应停）✅ |

- **自测结果**：`data/de044/selftest_result.json`，`all_pass=true`（as_of 2026-11-14T13:30:19），退出码 0。
- **交付态**：`data/_alerts/` 为空（自测告警落 tmpdir，不落真实目录）。

---

## 二、验收 V1~V6

| # | 验收项 | 实测 | 判定 |
|---|---|---|---|
| V1 | 断言落地 | 两脚本含 `guard_start` + 退出断言（atexit 兜底），grep 可定位 | ✅ |
| V2 | 告警文件 | 断言失败写 `data/_alerts/*.alert.json`，六要素齐（自测 T1 验证） | ✅ |
| V3 | 调度联动 | `task_run_wrapper.py` 含连续 2 次零产出自动停 + 告警（自测 T3 验证逻辑） | ✅ |
| V4 | 自测可复跑 | `test_task_assertion.py` 3/3 PASS，能真实触发告警（非空跑） | ✅ |
| V5 | 不破坏现行运行 | 机制为旁路增强；de037（PID 19440）/ de024（PID 11240）在跑进程用旧代码不受影响，新逻辑下次重启生效；done.jsonl / progress 零改动 | ✅ |
| V6 | 零越界 | 不写生产库、不改因子/验证层、不判 gate；只改 `scripts/` 下两长任务脚本 + 新增 `task_guard.py`/`task_run_wrapper.py`/`test_task_assertion.py` + 新增 `data/_alerts/`/`data/de044/` | ✅ |

---

## 三、边界声明（零越权）

- **只改 `scripts/` 下长任务脚本**（de037 / de024 各加 2~4 行）+ 新增 3 个脚本 + 新增 `data/_alerts/`、`data/de044/` 目录；
- **不重写抓取主流程**、**不改数据口径**、**不写生产库**、**不改计划任务定义本身**（仅新增启动包装层，未改既有任务触发频率/参数）；
- **不删历史**：DE-037 已跑进度（done.jsonl / progress_seat.json）、FamilyB 的 ckpt 机制零改动；
- 不判 gate、不进阶段 3、不触样本外、不跑 IC。

---

## 四、自测过程中的两个真实缺陷（已修，值得留痕）

自测不只是验证，还暴露并修复了守卫模块自身的两个 bug：

1. **atexit 重复断言**：初版只在断言 FAIL 时 `atexit.unregister`，PASS 时不注销 → 正常结束后 atexit 兜底又跑一次，读到已清理的临时进度 → 误报 FAIL。**修**：改用 per-task `asserted` 标志（`_assert_and_alert` 开头判重 + 置位），不依赖 `atexit.unregister`（后者无差别移除该函数所有注册，多任务场景会误删别人的兜底）。
2. **退出码无效**：`_atexit_assert` 失败时原用 `sys.exit(3)`，但 `sys.exit` 在 atexit 回调内抛 `SystemExit` 被 Python 忽略（stderr 报 "Exception ignored in atexit callback"），退出码没真正置非 0。**修**：改 `os._exit(3)` 真正终止并置码。

这两个修复经自测 T1/T2 反复验证（T1 触发、T2 不误报、退出码正确）。

---

## 五、证据清单

| 文件 | 内容 |
|---|---|
| `scripts/task_guard.py` | 旁路守卫模块（guard_start/snapshot/finish、atexit 兜底、check_consecutive_zero） |
| `scripts/task_run_wrapper.py` | 调度包装层（连续 2 次零产出自动停） |
| `scripts/test_task_assertion.py` | 自测（3 用例，可复跑） |
| `scripts/de037_fetch_seats.py` / `de024_family_b.py` | 长任务脚本（各接入守卫） |
| `data/de044/selftest_result.json` | 自测结果（all_pass=true） |
| `data/_alerts/` | 告警目录（交付态为空，等待真实告警） |

---

## 六、交接与提醒

1. **在跑进程不受影响**：de037 / de024 当前进程用旧代码，新守卫逻辑在**下次任务重启**时生效（计划任务每 15 分钟 / FamilyB 续跑时）。届时若崩溃/零产出会自动告警 + 非零退出。
2. **调度联动需接线**：`task_run_wrapper.py` 已就绪，但**既有计划任务动作仍直接指向真实脚本**（本单不改任务定义）。若要启用「连续 2 次零产出自动停」，需 PM 决定是否把计划任务动作改指向 wrapper（属改任务定义，本单边界外，未做）。
3. **独立复核**：按 R11 由测试/质量独立会话出报告，本交付不自兼、不自产复核报告。建议复核重点：守卫不误报（T2）、能真触发（T1）、atexit 兜底崩溃路径、不破坏在跑进度。
4. 索引 #169 留 PM 回写「已交付·待独立复核」。

---

*本单交付后：PM 核验 + 附随独立复核（测试/质量）→ 长任务告警机制闭环。*
