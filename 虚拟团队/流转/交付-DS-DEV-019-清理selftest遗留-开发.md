# 交付-DS-DEV-019-清理selftest遗留-开发.md

> DS-DEV-018 结案尾巴：monitor_tasks.py 心跳改 systemd 后，selftest 旧 PowerShell 用例 import 崩溃，重写为对齐 SystemdUnitHeartbeatChecker 的 mock systemctl 自测。

---

【交付】
任务对应：DS-DEV-019（清理 scripts/monitor_tasks_selftest.py 遗留）
线别：系统线
改了什么：
- `scripts/monitor_tasks_selftest.py`（**唯一改动文件**）：
  - 重写失效用例 `test_heartbeat_uses_taskinfo`（import 旧类 `ScheduledTaskHeartbeatChecker` → ImportError）→ 新 `test_heartbeat_systemd`（import `SystemdUnitHeartbeatChecker`，mock `_is_installed`/`_show`，不依赖真实单元）
  - 覆盖四类 ≥4 用例：① service_resident（active→info / inactive→critical）② enable_only（de065 enabled+inactive→passed 不算故障 / 未 enable→warning）③ oneshot（按 timer LastTriggerUSec 判延迟：日任务 40h→critical、月任务→info；已装从未触发→critical 真故障）④ not-found→warning（过渡期未安装，transitional 标记，非 critical）
  - 同步更新文件头 docstring（A 用例说明改为 systemd 版）+ main() 调用名
- 未改 `scripts/monitor_tasks.py`（已复核，保持 DS-DEV-018 交付原样）、未改 `config/`、未碰库
怎么验收：
1. `.venv/bin/python -I scripts/monitor_tasks_selftest.py` → EXIT=0，全测试通过（见下）
2. `grep -rn "ScheduledTaskHeartbeatChecker\|scheduled_task_heartbeat" scripts/ config/` → 零命中
自查结果：见文末「self-check」
数据口径声明：本轮**未动**任何数据清洗/填充逻辑。仅改自测脚本，不改业务代码。未触碰任何库。
指标来源声明：本轮**未动** `indicators/`，未改指标计算口径。仅重写心跳检查器的**自测**用例（被测的 `SystemdUnitHeartbeatChecker` 是 DS-DEV-018 已复核代码，本轮一字未改）。
未成交/未执行记录：不涉及回测或交易信号，不适用（纯自测脚本维护）。
遗留/风险：无。selftest 与 monitor_tasks.py 现已对齐（同引 `SystemdUnitHeartbeatChecker`），DS-DEV-018 结案尾巴清除。

---

## self-check 报告

### 一、验收逐项

| # | 验收项 | 结果 |
|---|---|---|
| ① | selftest EXIT=0 全通过 | ✅ `45 通过 | 0 失败`，EXIT=0 |
| ② | grep 旧类名/类型名零命中 | ✅ `ScheduledTaskHeartbeatChecker\|scheduled_task_heartbeat` 在 scripts/+config/ **0 命中** |
| ③ | 零越权 | ✅ git status 仅 `monitor_tasks_selftest.py`（M）；未碰 monitor_tasks.py/config/库；未判 gate、不起子代理 |

### 二、selftest 跑通输出（T7 新用例节选）

```
=== T7: systemd 心跳三类分流 + 过渡期（问题 A 回归·systemd 版）===
  ✅ ① 常驻 service active → info 通过
  ✅ ① 常驻 service inactive → critical 故障
  ✅ ② enable_only 已 enable + inactive → 不算故障（passed）
  ✅ ② enable_only 未设自启 → warning
  ✅ ③ oneshot 日任务 40h 前触发 → critical
  ✅ ③ oneshot 月任务 40h 前触发（在 744h 阈值内）→ info
  ✅ ③-b oneshot 已装但 timer 从未触发 → critical（真故障）
  ✅ ④ future-realtime-poll.service not-found → warning（过渡期，非 critical）
  ✅ ④ future-dsde116.service not-found → warning（过渡期，非 critical）
...
结果: ✅ 45 通过 | ❌ 0 失败
EXIT=0
```

全量 45 用例（T1~T11）通过，含原有 T8~T11（进程/新鲜度/L2/去重）回归不受影响。T7 新用例 9 项覆盖四类分流 + 过渡期。

### 三、过渡期不误报验证（关键）

用例 ④ 用 `is-enabled=not-found` mock 验证：unit 未安装 → **warning**（transitional 标记）而非 critical。这正是本机过渡期（7 业务 unit 未装）的正确行为——与 DS-DEV-018 心跳逻辑一致，不会把「未安装」误报成「从未运行（真故障）」。

### 四、零越权核验

- ✅ 只改 `scripts/monitor_tasks_selftest.py` 一个文件（diff stat：108 insertions / 78 deletions）
- ✅ 未改已复核的 `scripts/monitor_tasks.py`（被测代码保持 DS-DEV-018 交付原样）
- ✅ 未碰任何库、未判 gate、不触 OOS、不起子代理
- ✅ selftest 用 mock，不依赖真实 systemd 单元、不污染 data/monitor/ 生产目录

---

**产出**：developer 会话　**时间**：2026-11-26
**下一步**：交 PM 粗评 → PM 转测试/质量独立复核（R11）。
