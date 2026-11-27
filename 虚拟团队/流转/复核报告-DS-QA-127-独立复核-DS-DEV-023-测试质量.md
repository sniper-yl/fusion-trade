# 复核报告 · DS-QA-127 · 独立复核 DS-DEV-023（监控指向新服务 + 误报消除）

```
【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：DS-QA-127 / DS-DEV-023（#423）｜ 对应复核单：复核单-DS-QA-127-独立复核-DS-DEV-023-测试质量.md（mtime 2026-11-27 21:40:46）｜ 本报告 mtime：2026-11-27 21:43 (+0800)
```

> **结论：PASS_WITH_CAVEAT**
> 周一/节后误报已消除（`basis=next_elapse`，info）；**真故障未被误伤**（C1 关键场景：心跳 info 时，样本检查仍报 `critical l2:dsde116_stale`）；日历不可读/超覆盖一律 `unknown` 并退回粗判，不静默。离线用例经 3 处变异验证有效。5 条 CAVEAT 不阻断。

---

## §零 三必答

**1. 周一/节后还会不会误报 CRITICAL？——不会。**
自造两例：周一 `11-30 09:00`（LAST=周五 13:00，gap 68.0h）→ `info/next_elapse`；国庆后首日 `10-08 09:00`（gap 188.0h）→ `info/next_elapse`。旧口径对照（去掉 `schedule_aware`）同输入 → `critical`，证明是判据修复而非关告警。

**2. 会不会把「真的一天没采到」也放过（09:30 失败、NEXT=13:00）？——不会，由样本检查兜住。**
C1 实测：同一时刻 `09:35`，心跳按 NEXT=13:00 判 `info`；`_dsde116` 判 **`critical / l2:dsde116_stale`**（最新样本 11-27 ≠ 今天）；综合结论 **CRITICAL**。这正是错题本 E-01 要求的「状态位必须有人读」——心跳放行不等于故障放行。

**3. 日历读不到时会静默还是告警？——告警（宁可误报，不静默漏报）。**
`_trading_calendar_state(不可读) = unknown`；`_dsde116` 退回 `_is_trading_day` 工作日粗判 → 工作日 `10-01 10:00` 报 `critical stale`。日历可读时同场景 → `['info','info']` 不告警。

---

## §一 A 三机械

| 项 | 证据 | 结果 |
|---|---|---|
| A1 报告 mtime 晚于复核单 | 21:43 > 21:40:46 | ✅ |
| A2 首屏署名 | 「产出会话：测试/质量（独立会话，首次）」 | ✅ |
| A3 可复跑 | `data/dsqa127/` 5 份证据 | ✅ |

## §二 B 误报消除

| 项 | 做法 | 实测 | 判定 |
|---|---|---|---|
| B1 交付方 7 条 | 独立执行 `data/dsdev023/offline_cases.py` | `ALL PASS`、`EXIT=0`（11 个断言全 PASS） | ✅ |
| B2-a 自造 | 周一 09:00 / LAST 周五 13:00 / NEXT 周一 09:30 | `info`，`basis=next_elapse`，gap=68.0h | ✅ |
| B2-b 自造 | 节后首日 10-08 09:00 / LAST 09-30 13:00 | `info`，`basis=next_elapse`，gap=188.0h | ✅ |

## §三 C 真告警未被误伤（关键）

| 项 | 做法 | 实测 | 判定 |
|---|---|---|---|
| **C1** 09:35 无当日样本、NEXT=13:00 | 同一进程内先跑心跳、再跑 `_dsde116` | 心跳 `info`；样本 `critical l2:dsde116_stale`；综合 CRITICAL | ✅ |
| C2 交易日 10:30 仅 2/3 票 | 造 2 只今日样本 | `warning l2:dsde116_coverage` | ✅ |
| C3a NEXT 解析失败 | `next_raw=""` | `critical`，`basis=gap_threshold` | ✅ |
| C3b unit 未安装 | `is_installed=(False,"not-found")` | `warning`、`passed=False`（非静默） | ✅ |
| C4 10:30、NEXT(09:30)+10min 已过 | 同上 | `critical`，`basis=gap_threshold` | ✅ |

**C1 构造代码（本会话自写，节选）**：

```python
class Clock(RealDateTime):
    _now = RealDateTime(2026, 11, 30, 9, 35)
    @classmethod
    def now(cls, tz=None): return cls._now
M.datetime = Clock

chk = M.SystemdUnitHeartbeatChecker("h", {"params": {"units": [entry]}}, None)
chk._is_installed = lambda u: (True, "enabled")
chk._show = lambda u, props: ["Mon 2026-11-30 13:00:00 CST" if p == "NextElapseUSecRealtime"
                              else "Fri 2026-11-27 13:00:07 CST" for p in props]
print(chk.check()[0].level)                 # info  ← 心跳按计划空档放行
L = M.L2BusinessMetricsChecker("l2", {"params": {"dsde116_dir": sdir, "prod_db": cal_db,
                                                 "dsde116_expected_stocks": 3},
                                      "thresholds": {"coverage_min_ratio": 1.0}}, None)
print([(r.level, r.details["metric"]) for r in L._dsde116()])   # [('critical','l2:dsde116_stale')]
```

**C3 构造**：`chk._show` 对 `NextElapseUSecRealtime` 返回 `""`；C4 同 C1 但时钟 `10:30`、NEXT `09:30`。

## §四 D 日历失败安全

| 项 | 实测 | 判定 |
|---|---|---|
| D1 不可读（路径不存在） | `state=unknown`；工作日假期 10-01 → `critical stale` | ✅ |
| D1' 表缺失 | `state=unknown`（`sqlite3` 缺表异常被捕获） | ✅ |
| D2 超覆盖 2028-01-05 | `state=unknown`（≠closed）；无样本 → `critical zero_sample` | ✅ |
| D3 `is_open=0` 行 | `state=closed` → 样本检查不告警 | ✅ |
| D3' 节假日无行（范围内） | `state=closed` → `['info','info']` | ✅ |

## §五 E 语义与边界

| 项 | 实测 | 判定 |
|---|---|---|
| E1 `next_grace_minutes=10` | 09:39 → `info/next_elapse`；09:41 → `critical/gap_threshold` | ✅ |
| E2 其他 oneshot 条目未动 | `git show 3d79f9e -- config/monitor_tasks.yaml`：仅采样器条目 + 进程/内存 pattern 变更；118/119/122/125 无 `±` 行 | ✅ |
| E3 旧名零残留（监控范围） | `grep -c` in `config/monitor_tasks.yaml` / `scripts/monitor_tasks.py` = **0 / 0** | ✅ |

> E3 说明：仓库其他历史脚本（`dsde116_live_sampler.py`、`dsde206_*`、`monitor_tasks_selftest_rework.py`）仍含旧名，属历史资产/旧用例，不属本单「监控指向」范围；`install_all_units.sh` 的旧 timer 已标注「PM-658 退役」。

## §六 F 用例有效性

| 项 | 变异（`/tmp/qa127m` 副本，不改仓库） | 结果 |
|---|---|---|
| M1 关闭 `schedule_aware` 分支 | `schedule_aware = False` | `exit=1`，A1/A2 变 `critical` → 捕获 |
| M2 把 `unknown` 当 `closed` | `return 'unknown'` → `'closed'` | `exit=1`，B1-对照（日历不可读）变 `['info','info']` → 捕获 |
| M3 样本检查忽略日历 | `cal_state='unknown'` | `exit=1`，B1（节假日）变 `critical` → 捕获 |

**F2 未覆盖场景清单**：交付件 §五 表实为 **8 条**（编号 1–8），而 §一/§四/§六 表述写「7 条」——**数量笔误**。内容层面关键盲区已列：#1 窗口级缺口（09:30 成功、13:00 失败当日不告警）、#3 日历未续期、#2 NEXT 不可用回退、#4 时钟跳变、#7 新旧 timer 双跑，均属如实登记。

## §七 实跑（允许范围内）

`NOTIFY_CMD=/bin/true .venv/bin/python scripts/monitor_tasks.py --once` → `完成: 21/24 通过`；新单元为 `INFO 首次触发待定 NEXT=2026-11-30 09:30`（不误报）；`DSDE116 无任何样本文件` 仍 `CRITICAL`（今日旧采样器确无产出，真实故障未误伤）。未真实推送。

## §八 CAVEAT（均不阻断）

1. **C-1 中途失败盲区**：09:30 已采到 1 轮后崩溃/13:00 未跑，当日样本日==今天 → `_dsde116` 判 info，心跳 NEXT=13:00 也 info，**当日最长约 3.5h 静默**，直到次日 09:31 才报。交付件 §五-#1 已如实披露；建议后续单增加「当日最新样本 mtime 超 N 分钟未更新」判据。
2. **C-2 日历不可读时按工作日粗判**：工作日假期会误报 CRITICAL（设计为「宁可告警」）；运维需知悉。§五-#2/#3 已披露。
3. **C-3 宽限边界语义**：`NEXT+10min` 整点即跳 `critical`，且 message 仍以 `gap_hours`（如 69.5h）表述，排障易误解为「很久没触发」。建议 message 改为「未按计划 09:30 触发」。
4. **C-4 文档数量笔误**：§五 实 8 条、正文称 7 条（F2）。
5. **C-5 覆盖率口径**：`_dsde116` 用「最近样本日」而非「今日」，节假日展示上一交易日覆盖率，属既有语义（§六-2 已披露）。

## §九 本会话改动与边界

- 新增：本报告、`data/dsqa127/`（`B1_offline_cases.txt`、`O_own_scenarios.txt`、`F1_mutations.txt`、`E2E3G.txt`、`G_rerun_once.txt`）、台账 QA-117。
- 未改仓库文件（变异全在 `/tmp/qa127m`）；未写库（`_sqlite_readonly`）；未启停 systemd；未 `git add`；未真实推送（`NOTIFY_CMD=/bin/true`）。
- 编号：台账 QA 回合水位 115；**QA-116 已被 DS-QA-116 单（PM-591）占用，按只增不复用取 QA-117**。

---

*测试/质量 · 2026-11-27 21:43 · DS-QA-127 · PASS_WITH_CAVEAT*
