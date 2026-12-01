# 交付：DS-DE-247 · 定时任务两个 failed 修复（adjfactor 真实报错排查 + spotcheck 退出码）

> **单号**：DS-DE-247（索引 #518 / 派发回合 PM-854）　**角色**：数据工程　**线别**：系统线
> **任务性质**：执行（排查 + 最小修复）
> **执行时间**：2026-12-02 01:15~01:30
> **状态**：✅ 已交付 —— adjfactor 根因已查清（脚本 bug，非源端封禁）；spotcheck 退出码已修并两向验证；**新发现 1 项真实依赖缺口待 PM 裁定**（§二 R-2-③）

---

## §一 覆盖范围

| # | 覆盖 | 结论 |
|---|---|---|
| R-1 | adjfactor 真实报错排查（退出点 + 完整 stderr + 根因四选一） | ✅ 根因＝**脚本 bug**（幂等入口复用 dsde200 checkpoint → 零写入 → R4 校验 exit 1），**非源端封禁、非数据缺失** |
| R-2 | spotcheck「当日不执行」exit 0，真实失败仍 exit 1 | ✅ 已修并两向验证（A~H 组） |
| R-3 | adjfactor 日志落盘 | ✅ 两个 unit **都已** `StandardOutput/StandardError=append:`，实测有日志 → **无需改 unit** |
| R-4 | 修复后手动触发两 service | ⚠️ `systemctl start` 需交互认证（§四 禁 sudo）→ 已用等价 ExecStart 手动执行并附 exit code；systemd 触发命令清单交 PM（§五） |
| 反例 | C1~C4 | ✅ 全过（§二 末） |

---

## §二 执行结果

### R-1 · adjfactor：12-01 20:19 exit 1 的真实报错

**退出点**：`scripts/dsde200_backfill_adjfactor_routeA.py` L758–760

```
[R4 FAIL] 缺口未登记：['2026-12-01'] 详见 data/slde129/gap_report.json
[R4 FAIL] 存在既未填值又未登记的票：['2026-12-01']
→ raise SystemExit(...) → exit 1
```

`scripts/dsde242_adjfactor_daily.py` L108 直接把 routeA 的 returncode 透传为服务退出码。

**完整 stderr/stdout**（unit 已把两者 append 到同一文件）：`data/dsde247/adjfactor_failed_1201.log`（原文件 `data/dsde242/daily_20261201_201511.log`），关键行：

```
20:15:12 [SL-DE-130] ... IGNORE_CKPT=False CKPT_PATH=data/dsde200/checkpoint.json
20:15:12 窗口 2026-12-01~2026-12-01
20:16:38 [main] 主市场目标 5216 只
20:19:44 [R4] 2026-12-01: 总 5216 = 非空 0 + NULL 5216（已登记 2，未登记 5214）
20:19:44 [R4 FAIL] 缺口未登记：['2026-12-01']
```

**根因（四选一：脚本 bug）**：
- 20:15 的服务命令**没有** `--ignore-checkpoint` / `--ckpt-path`（见 `data/dsde242/service.log` 的 cmd 行）；
- routeA 因此读取了 `data/dsde200/checkpoint.json` 的 `done_main`（**5,221 只已完成**，文件 mtime 12-01 20:19），目标 5,216 只全部被判「已完成」→ `continue` → **零写入**；
- R4 缺口校验发现「既未填值又未登记」→ 主动 FAIL exit 1（**这是校验在正确工作，不是数据错误**）。

**修复已在工作区（DS-DE-242 · 12-01 23:25 落地）**：入口追加 `--ignore-checkpoint` + `--ckpt-path data/dsde242/checkpoint.json`（checkpoint 隔离到本单目录）。**23:26 修复版实跑证明**（`data/dsde247/adjfactor_fixed_run_1201_2326.log`）：

```
23:26:37 IGNORE_CKPT=True CKPT_PATH=data/dsde242/checkpoint.json
23:36:45 [六步-3 主库写入] 5210 条
23:40:25 [R4] 2026-12-01: 总 5216 = 非空 5210 + NULL 6（已登记 6，未登记 0）
23:40:25 完成
```

**库内现状（只读复核）**：`2026-12-01` 共 5,216 行，`adj_factor IS NULL` = **6**（均为全历史无因子票，R1 保持 NULL）；`MAX(trade_date) = MAX(adj_factor 非空日) = 2026-12-01`。

**本次手动重跑**（`data/dsde247/adjfactor_rerun.log`）：

```
[skip] 锚点日 2026-12-01 的下一自然日 2026-12-02 已晚于目标日 2026-12-01，无可补窗口（幂等空跑）
EXIT=0
```

→ 当前代码无缺口、幂等空跑 exit 0、**零写库**（PROD md5/mtime 未变，见 §三）。

> **结论**：12-01 20:19 的 failed 是**修复前版本**的历史失败，根因是脚本 bug（checkpoint 未隔离），**与源端封禁无关**，无需再改回补逻辑。注意该修复目前仍在工作区未提交（`?? scripts/dsde242_adjfactor_daily.py`、`M scripts/dsde200_backfill_adjfactor_routeA.py`，mtime 12-01 23:25），须由 PM 在结案时一并提交。

### R-2 · spotcheck：退出码修复

**线上根因（与派单假设不同，如实更正）**：12-01 18:30 并非「skip 路径 exit 1」，而是**月度门槛函数类型异常**——每月首个交易日 18:30 时 `stock_daily` 尚无本月行（dsde155 20:00 才写库），`first_td = None`，`today >= first_td` 抛 `TypeError` → 进程 exit 1。原始栈见 `data/systemd/dsde119-spotcheck.log` 与 `data/dsde247/spotcheck_failed_1201.txt`。

**修复（`scripts/dsde119_monthly_spotcheck.py`，2 处最小改动）**：

| # | 位置 | 改动 |
|---|---|---|
| 1 | `should_run_monthly()` | `first_td is None` → 返回 `(False, "本月尚无入库交易日…")` → 调用方 exit 0（属「当日不执行」，非失败） |
| 2 | `main()` 末尾 | `summary.errors > 0` → `return 1`（真实失败不得被「跑完即成功」掩盖；NOT_RUN 不算失败） |

**两向验证（全部实测，证据 `data/dsde247/spotcheck_exit_tests.txt` + `exit_tests/`）**：

| 组 | 场景 | 期望 | 实测 |
|---|---|---|---|
| A | 修复前 + 本月无入库数据（复现 12-01 现场） | — | **EXIT=1**（TypeError，复现根因） |
| B | 修复后 + 同一场景 | 0 | **EXIT=0**（`[SKIP] 本月尚无入库交易日…`） |
| C | 修复后 + 本月已跑（非抽查日） | 0 | **EXIT=0**（`[SKIP] 本月已跑`） |
| D | 修复后 + 生产库依赖文件缺失 | 1 | **EXIT=1**（`unable to open database file`，未被掩盖） |
| E | 修复后 + 外部源凭证缺失（逐项 ERROR） | 1 | **EXIT=1**（`errors=3` → `[FAIL] … exit 1`） |
| F | 修复后 + 真实库真实源全量抽查 | — | **EXIT=1**（见下「新发现」） |
| G | adjfactor 幂等重跑 | 0 | **EXIT=0** |
| H | adjfactor 错误源路径（C3） | 1 | **EXIT=1**（`[R2 拒绝执行] gbbq 不存在`，不静默成功） |

**③ 新发现（真实依赖缺口，需 PM 裁定）**：`config/neodata_connector.json` **不存在**（随 DS-DE-209 下线处置被删除），而 `spotcheck_mktcap()` 仍依赖它。修复后真实全量跑结果：

```
adj=COMPARED ×12（sina hfq-factor 正常）
mv=ERROR ×12（No such file or directory: config/neodata_connector.json）
[SUMMARY] {"compared": 12, "audit": 0, "not_run": 0, "errors": 12}
[FAIL] 12 项抽查报错，exit 1
```

这是**真实失败**（不是退出码缺陷），按 R-2「不得无脑 0 掩盖」必须 exit 1。三个处置选项请 PM 裁定：
1. 恢复 `config/neodata_connector.json`（凭证类，不入 git）；
2. 另立单把「流通市值抽查」从月度作业移除或改用可用源（**改抽查范围＝改口径，本单不擅自做**）；
3. 接受每月一次真实 failed（比每天 18:30 假 failed 噪音小，但作业半边失效）。

> 说明：修复后「非抽查日」不再报 failed（B/C 组 exit 0）；「抽查日」是否绿取决于上述裁定。

### R-3 · adjfactor 日志落盘

两个 unit **现状已满足**，无需改：
- `fusiontrader-dsde242-adjfactor.service`：`StandardOutput/StandardError=append:data/dsde242/service.log`（实测 12-01 20:15 有内容，含失败 cmd 与 exit）；
- `fusiontrader-dsde119-spotcheck.service`：append `data/systemd/dsde119-spotcheck.log`（实测有 12-01 traceback）。

→ **unit 改动清单为空**（§五 只给 R-4 的触发命令，不含 unit 修改）。

### R-4 · 回归触发

`systemctl start` 在本环境返回 `Interactive authentication required`（需 sudo，§四 明确禁 sudo）→ **未通过 systemd 触发**。改用**等价 ExecStart 手动执行**（同一 venv、同一 cwd、同一脚本）：

| service | 等价命令 | 实测 |
|---|---|---|
| dsde242-adjfactor | `.venv/bin/python scripts/dsde242_adjfactor_daily.py` | **EXIT=0**（幂等空跑） |
| dsde119-spotcheck | `.venv/bin/python -u scripts/dsde119_monthly_spotcheck.py --scheduled`（月度标记隔离到 /tmp 的等价跑） | **EXIT=1**（mktcap 源缺失，真实失败） |

`systemctl status` 现仍显示 failed（12-01 历史状态，需 `reset-failed` 或下一次 timer 覆盖），证据 `data/dsde247/systemctl_before.txt`。**最终 active(exited)=0 的证明须 PM 执行 §五 命令后补**。

### 反例 C1~C4

| # | 结论 | 证据 |
|---|---|---|
| C1 真实失败仍 1 | ✅ | D（库缺失）/ E（凭证缺失）均 exit 1，未被无脑 0 掩盖 |
| C2 非抽查日 exit 0 | ✅ | B（本月无入库数据）/ C（本月已跑）均 exit 0 |
| C3 断源不静默成功 | ✅ | H：`TDX_DIR=/tmp/no_such_tdx` → `[R2 拒绝执行]` exit 1 |
| C4 diff 不含 monitor/chain | ✅ 本单改动静止于 1 文件 | 本单唯一改动 `scripts/dsde119_monthly_spotcheck.py`（mtime 12-02 01:20）。`git diff` 中 `config/monitor_tasks.yaml`(mtime 12-01 10:40)、`scripts/systemd/fusiontrader-fundflow-daily.timer`(12-01 18:28)、`scripts/dsde200…`(12-01 23:25) **均为本单开工前既有改动**；`data/monitor/` 与 `daily-chain` **不在 diff**。证据 `data/dsde247/git_scope.txt` |

---

## §三 三必答

- **数据口径声明**：本轮**未动**任何数据清洗/填充/插值逻辑；adjfactor 重跑为**幂等空跑**（无可补窗口），**零写库**；spotcheck 全流程 `mode=ro` 只读。生产库 md5 `f292179a8810407c29d39fad835f00f8`、size 4,057,227,264、mtime `2026-12-01 23:36:45`——本单前后逐项一致。未改 `data/monitor/` 阈值/抑制/`alert_state`，未推进 #502 回补。
- **指标来源声明**：本轮**未动**指标计算、双管线口径与 `adj_factor` 逻辑。唯一代码变更是 spotcheck 的**退出码语义**（None 守卫 + errors→1），不改变抽查口径（REL_THRESHOLD 0.1%、事件跳变 0.05%、365 天窗口均原样）。
- **未成交/未执行的处理**：本单不涉及回测/信号，无未成交记录。**未执行项如实登记**：①`systemctl start`（需 sudo，§四 禁止）；②未安装/修改任何 systemd 单元；③spotcheck 的 mktcap 半边因源缺失**未产出可比对结果**，如实记 `ERROR` 而非 `NOT_RUN`/伪造 `COMPARED`。

---

## §四 边界声明

- ✅ 改动仅 `scripts/dsde119_monthly_spotcheck.py`（2 处，diff 见 `data/dsde247/dsde119_fix.diff`）。
- ❌ 未改监控判定逻辑、未推进 #502 回补、未改其他 4 个 timer、未提前装 fundflow timer。
- ❌ 未 sudo、未安装/修改 systemd 单元、未 `git add/commit/push`。
- ❌ 不判 gate / admission / OOS / R3 / R6；未写 `复核报告-*.md`。
- ✅ 取证全部落 `data/dsde247/`（`data/` 永不进 git，`git status` 中 `?? data/` = 0）。

---

## §五 改动文件清单 + unit 命令清单（未执行）

**本单改动（1 个文件）**

| 文件 | 状态 | 内容 |
|---|---|---|
| `scripts/dsde119_monthly_spotcheck.py` | M（已跟踪） | `should_run_monthly()` 加 `first_td is None` 守卫；`main()` 末尾 `errors>0 → return 1` |

**非本单但需 PM 一并处理（DS-DE-242 遗留，工作区未提交）**：`scripts/dsde242_adjfactor_daily.py`（`??` 新增）、`scripts/dsde200_backfill_adjfactor_routeA.py`（`M`）——这是 12-01 失败的实际修复，须随结案提交。

**systemd 命令清单（PM 执行，本单未执行）**

```bash
# 1) 重载（若 PM 决定改 unit；本单无 unit 改动，可跳过）
sudo systemctl daemon-reload

# 2) 手动触发两个服务并看结果
sudo systemctl start fusiontrader-dsde242-adjfactor.service
sudo systemctl status fusiontrader-dsde242-adjfactor.service --no-pager
sudo systemctl start fusiontrader-dsde119-spotcheck.service
sudo systemctl status fusiontrader-dsde119-spotcheck.service --no-pager

# 3) 清除 12-01 的历史 failed 标记（避免 status 长期显示 failed）
sudo systemctl reset-failed fusiontrader-dsde242-adjfactor.service fusiontrader-dsde119-spotcheck.service
```

> 预期：242 → `active (exited)` / status=0；119 → **取决于 §二 R-2-③ 裁定**（凭证未恢复时会真实 exit 1）。

**台账**：本回合 **DE-251**（落盘前 `grep -c '^## 回合 DE-251'` = 0 自证）。

---

## §六 依据

派单 `派单-DS-DE-247-…-数据工程.md` §二/§三/§四/§五；`AGENTS.md` §二（data/ 不进 git、禁 sudo 改系统单元）；`纲领/05-公共条款.md` §二/§三/§八；`纲领/01-状态与流程定义.md` §二；`data/dsde247/` 全部取证；`data/dsde242/daily_20261201_201511.log`、`daily_20261201_232636.log`；`data/systemd/dsde119-spotcheck.log`；`data/dsde200/checkpoint.json`（done_main 5,221，mtime 12-01 20:19）。

*数据工程 · 2026-12-02 · DE-251 · DS-DE-247 · adjfactor 根因=checkpoint 脚本 bug（已修，重跑 exit 0，PROD 零写）· spotcheck 两向验证 A~H 全过 · 新发现 NeoData 凭证缺失致 mktcap ERROR（真实失败，待 PM 裁定）· 未 sudo 未改 unit*
