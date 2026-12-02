# 交付：DS-DE-249 · 任务链失败可见 + postclose 不就绪不跑

> **单号**：DS-DE-249（索引 #523 / 派发回合 PM-867）　**角色**：数据工程　**线别**：系统线
> **任务性质**：缺陷修复（最小改动）
> **执行时间**：2026-12-02 09:55~10:02
> **状态**：✅ 已交付 —— E1~E7 全过、C1~C5 全过；unit 只出命令清单未执行

---

## §一 覆盖范围（R-1~R-4）

| # | 要求 | 结果 |
|---|---|---|
| R-1 | oneshot 增读服务 `Result/ExecMainStatus/ExecMainExitTimestamp`；失败且退出时间不早于 timer `LastTriggerUSec` → critical；不误报未安装/首触点未到/成功 | ✅ 已改 `scripts/monitor_tasks.py`（L367–389） |
| R-2 | postclose 增 adj 就绪门：总数=0 或 adj 非空 <5000 → `not_ready` + exit 1，不跑流水线；原 R1 过滤保留 | ✅ 已改 `scripts/dsde231_postclose_refresh.py`（L34–35 / L92–103 / L121–138） |
| R-3 | unit 只出命令清单，不执行 | ✅ §五（未 sudo、未 daemon-reload） |
| R-4 | 不得以 0 只/1 只冒充成功 | ✅ C2/C3 实证；门槛常量注释「不得调低/绕过」 |

---

## §二 执行结果

### E1 · 真实 failed 单元（没有假 systemctl）

```
$ .venv/bin/python scripts/monitor_tasks.py --once --task systemd_unit_heartbeat
[CRITICAL] oneshot fusiontrader-dsde119-spotcheck.service 服务执行失败（Result=exit-code,
           ExecMainStatus=1，退出=2026-12-01 18:30:08，不早于 timer fusiontrader-dsde119-spotcheck.timer
           上次触发 2026-12-01 18:30:00） · unit=fusiontrader-dsde119-spotcheck.service
[systemd_unit_heartbeat] 6/7 通过
```

证据：`data/dsde249/E1_monitor_real.log`。该 unit 是 12-01 留存的真实 failed（与派单描述一致）。

> 实现注意（实测踩到并已修）：`systemctl show` 多属性 `--value` 的输出顺序**不等于** `-p` 请求顺序（实际返回 Result→ExitTimestamp→ExecMainStatus），首版按位置解包会把退出时间当成状态码。已改为三个属性**分别单查**，避免顺序依赖。

### E2 · 不误报三类

用注入式假 `systemctl show`（`PATH=/tmp/dsde249/fakebin`）跑同一 checker，4 个单元覆盖：

```
[CRITICAL] ft-fail.service（Result=exit-code, ExecMainStatus=1, 退出 09:00:05 >= 触发 09:00:00）
[WARNING]  ft-missing.service 未安装（is-enabled=not-found）
[INFO]     ft-first.service 首触点：timer 尚未首次触发（LastTriggerUSec 为空）
[INFO]     ft-ok.service（Result=success）
[systemd_unit_heartbeat] 2/4 通过
```

只有「真失败」出 critical；未安装、首触点未到、success 均不出 critical。证据 `data/dsde249/C1_C4_monitor_fake.log`（含场景 JSON 与临时 config）。

### E3 · postclose 不就绪不跑

| 场景 | 总数 | adj 非空 | 结果 |
|---|---|---:|---:|---|
| C2 真实库（12-02 尚未入库） | 0 | 0 | `[NOT_READY]` **exit 1**，落 `data/dsde231/not_ready_20261202_095802.json`，无 pipeline |
| C3 注入 | 4999 | 4999 | `[NOT_READY]` **exit 1**，`not_ready_20261202_095811.json` |
| E4 注入 | 5210 | 5210 | `[READY]`，`--check-only` **exit 0**，仍不写库 |

证据：`data/dsde249/C2_not_ready_real.log`、`C3_E4_adj_gate.txt`、`not_ready_20261202_095802.json`。
**流水线未执行**：`data/dsde231/` 最新 `pipeline_*.json` 仍为 12-01 23:44，09:5x 无新增。

### E4 · 生产路径不受影响

`main()` 默认 `check_only=False` → ≥5000 时继续走原 `get_universe_codes()`/流水线；原 R1 过滤（`if not codes`）保留在原位，仅在其**之前**插入就绪门。接线：`sys.exit(main(check_only="--check-only" in sys.argv))`。

### E5 · 边界

```
$ git diff --name-only
config/monitor_tasks.yaml                 # 本单前既有（mtime 2026-12-01 10:40，未由本单修改）
scripts/dsde231_postclose_refresh.py      # 本单
scripts/monitor_tasks.py                  # 本单
```

不含 dsde119 / dsde122 / adjfactor / 选股 / 因子 / 信号（C5 grep 无命中）。

### E6 · 三必答

见 §三。

### E7 · 隔离

`md5 data/fusiontrader.db = f292179a8810407c29d39fad835f00f8`、size 4,057,227,264、mtime `2026-12-01 23:36:45`——与本单前一致，**零写库**；`?? data/` = 0；未 sudo、未改 unit/timer、未 git add。

### 反例 C1~C5

| # | 反例 | 实测 |
|---|---|---|
| C1 | 服务 `Result=exit-code` 且退出晚于 LastTrigger | **critical**，detail 含 unit/status/时间（假 systemctl 场景 + E1 真实单元双证）✅ |
| C2 | 未安装 unit / 首触点未到 / Result=success | 分别 warning / info / info，**均无 critical** ✅ |
| C3 | adj 非空 4999 | `not_ready` + exit 1，不跑流水线 ✅ |
| C4 | 同 C2（未安装）| is-enabled=not-found → warning，不误报 critical ✅ |
| C5 | git diff 边界 | 仅本单 2 文件；不含 dsde119/dsde122/adjfactor/选股/因子/信号 ✅ |

---

## §三 三必答

- **数据口径声明**：本轮**未动**任何数据清洗/填充/插值，**未写生产库**（dsde231 用 `mode=ro` + `PRAGMA query_only=1`；monitor 只读 systemd 属性）。新增就绪门只做**拦截**（不产出、不修补），门槛 `ADJ_READY_MIN=5000` 按 DS-DE-242 事实定值，注释标明不得调低/绕过；原 R1 过滤逻辑原样保留。
- **指标来源声明**：本轮**未动**指标计算、选股、因子、信号、`adj_factor` 回补逻辑和其他 timer。失败判定来源＝systemd 原生 `Result/ExecMainStatus/ExecMainExitTimestamp` 与 timer `LastTriggerUSec`，不引入新数据源、不推断。
- **未成交/未执行的处理**：不涉及回测/信号，无未成交记录。**未执行项**：未安装/修改任何 unit（R-3 只出命令清单）；未 sudo；未触发 postclose 流水线（就绪门拦截）；未写库。

---

## §四 边界声明

- ✅ 改动仅 `scripts/monitor_tasks.py`、`scripts/dsde231_postclose_refresh.py` 两个文件（+ `--check-only` 只读开关）。
- ❌ 未改选股/因子/信号/其他 timer/dsde119/dsde122；未改 unit/timer；未 sudo；未写库；未 git add/commit/push。
- ❌ 未判 gate / admission / OOS / R3 / R6；未写复核报告。
- ✅ 取证 `data/dsde249/`（不入 git）。

---

## §五 改动清单 + unit 命令清单（未执行）

### 5.1 代码改动

| 文件 | 行号 | 内容 |
|---|---|---|
| `scripts/monitor_tasks.py` | L367–389 | oneshot 分支新增服务失败判定：单属性读 `Result` / `ExecMainStatus` / `ExecMainExitTimestamp`；`Result!=success` 且 `退出时间 >= LastTriggerUSec` → critical（detail 含 unit/status/退出/触发时间/`service_failed:true`）；命中即 `continue`，同一 unit 本轮只报一条 |
| `scripts/dsde231_postclose_refresh.py` | L33–35 | 新增 `ADJ_READY_MIN = 5000`（注明不得调低/绕过） |
| 同上 | L92–103 | 新增 `adj_ready(td)`：只读查总数与 adj 非空数 |
| 同上 | L107 / L121–138 | `main(check_only)`：交易日 gate 后、`get_universe_codes()` 前插入就绪门；未就绪 → `[NOT_READY]` + `not_ready_<ts>.json` + `return 1`；就绪 → `[READY]`，`--check-only` 时 exit 0 |
| 同上 | L179 | 入口接线 `--check-only` |

### 5.2 unit 命令清单（PM 执行；本单未执行）

> 现状：`/etc/systemd/system/fusiontrader-postclose.service`（root:root，12-30 14:56），`[Unit]` 段现无 `After=`。仓库 `scripts/systemd/` 无该 unit 源文件，故只能改安装位置。

```bash
# 1) 备份
sudo cp /etc/systemd/system/fusiontrader-postclose.service \
        /etc/systemd/system/fusiontrader-postclose.service.bak.$(date +%Y%m%d_%H%M%S)

# 2) 只在 [Unit] 段加一行 After=（不动 Wants、不动 TimeoutStartSec/TimeoutStopSec）
sudo sed -i '/^\[Unit\]/a After=fusiontrader-dsde242-adjfactor.service' \
        /etc/systemd/system/fusiontrader-postclose.service

# 3) 生效并核验
sudo systemctl daemon-reload
systemctl show fusiontrader-postclose.service -p After --value
```

**工程提示（不改口径）**：`After=` 只在**同一事务**内保证顺序；postclose（20:30）与 adjfactor（20:10）由各自 timer 独立触发，属不同事务。跨 timer 的「不就绪不跑」由本单的**就绪门**兜底（数据未到 → exit 1），不依赖 `After=`。

**台账**：本回合 **DE-253**（落盘前 `grep -c '^## 回合 DE-253'` = 0 自证）。

---

**依据**：派单 §一/§二/§三/§五；`AGENTS.md` §二；`纲领/05` §二/§三；`纲领/01` §二；`data/dsde249/` 全部取证（`E1_monitor_real.log` / `C1_C4_monitor_fake.log` / `C2_not_ready_real.log` / `C3_E4_adj_gate.txt` / `diff_two_files.diff` / `acceptance_checks.txt` / `not_ready_20261202_095802.json`）。

*数据工程 · 2026-12-02 · DE-253 · DS-DE-249 · oneshot 失败可见（真实 failed 单元实证 critical）· postclose 就绪门 exit 1（0/4999 拒跑，5210 通过）· 两文件 · 未 sudo 未改 unit · 待 PM 粗评 + R11*
