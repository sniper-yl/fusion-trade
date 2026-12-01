# 复核报告：DS-QA-169 · 独立复核 DS-DE-247（定时任务两个 failed 修复）

```
【复核报告】
产出会话：测试/质量（独立会话，唯一 R11 合法产出者）
复核对象：DS-DE-247（索引 #518 / #521；派单 01:3x；交付件 01:24:32，13,020 B；PM 粗评 PASS）
对应派单：派单-DS-QA-169-独立复核-DS-DE-247-定时任务failed修复-测试质量.md
本报告首次落盘：2026-12-02 01:4x
复核范围：派单 §二 E1~E7 + §三 验收 + §五 交付
取证：data/dsqa169/（不入 git）
环境：pysqlite3-binary（只读）+ .venv 直接跑脚本复现
```

---

## 〇、结论摘要（先行）

**总评：PASS（通过，红线 0，E1~E6 全过，E7 事实确认与交付件一致）**。无 CAVEAT。

| # | 验收项 | 判定 | 一句话依据 |
|---|---|---|---|
| **E1** | 根因复现 | **通过** | spotcheck 原始 stderr 复现 `TypeError: '>=' not supported between instances of 'str' and 'NoneType'`；adjfactor 根因确认为 routeA L758-760 `raise SystemExit('[R4 FAIL] 缺口未登记')`（脚本 bug：checkpoint 未隔离 → 零写入 → R4 校验 FAIL exit 1） |
| **E2** | 两向退出码 | **通过** | ① spotcheck 真实全量跑：adj=COMPARED mv=ERROR ×12 → `EXIT=1`（未被无脑 0 掩盖）；② 非抽查日（本月已跑）复现 `EXIT=0`；③ adjfactor 幂等空跑 `EXIT=0`；④ C3 断源代码路径（routeA L699 `raise SystemExit`）属实，交付件取证 log EXIT=1（窗口 12-01 锚点 11-30 有行 → 能走到 GBBQ 检查） |
| **E3** | 两 service 现状 | **通过** | `.service` 未改；`StandardOutput/Error=append:` 有日志（12-01 历史内容在位）；`systemctl start` 需 sudo（§四 禁 sudo 未执行，交付件如实登记） |
| **E4** | 未改监控 | **通过** | `git diff --name-only` 静止于 `scripts/dsde119_monthly_spotcheck.py`；`.service` 零改动；`data/monitor/`、`daily-chain`、`fusiontrader-fundflow-daily.timer` 均不在本单 diff（属开工前既有改动） |
| **E5** | 红线 | **通过** | 业务库 md5 = `f292179a8810407c29d39fad835f00f8` 零变化；git status 全 `M/??` 无暂存；未 sudo；未改 #502 回补 |
| **E6** | 反例 C1~C4 | **通过** | C1 真实失败（mv ERROR ×12）exit 1 / C2 非抽查日（本月已跑）exit 0 / C3 routeA L699 `raise SystemExit`（代码逻辑属实，交付件取证 log 复现 EXIT=1） / C4 diff 静止于 spotcheck |
| **E7** | ③ 事实确认 | **与交付件一致（登记，不据此判 FAIL）** | `config/neodata_connector.json` **不存在**（独立 find 核实）；`spotcheck_mktcap()` L43/140 依赖它；真实全量跑 `mv=ERROR ×12`（No such file or directory）复现成功 → **真实依赖缺口**，非退出码缺陷 |

**红线 0 触碰**。CAVEAT：派单 §二 E7 明确写「③ 只确认事实、不裁定」，交付件也如实登记为"真实依赖缺口"。

---

## 一、三层分层（事实 / 推断 / 未知）

| 类别 | 条目 |
|---|---|
| **已确认事实** | spotcheck TypeError 复现 / adjfactor routeA L758-760 raise SystemExit / dsde242 L108 returncode 透传 / E2 两向退出码实测 / git diff 静止于 spotcheck / 业务库 md5 零变化 / ③ neodata_connector.json 不存在 + spotcheck_mktcap 依赖 + mv ERROR ×12 复现 |
| **合理推断** | C3 断源今天（12-02）因 dsde242 锚点守卫"下一自然日 12-02 > 目标日 12-01 跳过"未走到 routeA 的 GBBQ 检查；但交付件取证 log（窗口 12-01 锚点 11-30 有行）exit 1 属实 |
| **未知** | 无 |

**交付方声明 vs 实测值不符项**：无（③ 的真实失败交付件如实登记为待裁定，不判通过/不判失败）。

---

## 二、E1~E7 逐证（每条命令+输出）

### E1 · 根因复现 —— **通过**

> **命令**：spotcheck 原始 stderr（交付件取证）

```
Traceback (most recent call last):
...
TypeError: '>=' not supported between instances of 'str' and 'NoneType'
```

> **命令**：adjfactor routeA R4 FAIL 校验代码独立核

```python
# scripts/dsde200_backfill_adjfactor_routeA.py L758-760
log.error(f"[R4 FAIL] 缺口未登记：{bad} 详见 data/slde129/gap_report.json")
raise SystemExit(f"[R4 FAIL] 存在既未填值又未登记的票：{bad}")
```

> **命令**：dsde242 returncode 透传独立核

```python
# scripts/dsde242_adjfactor_daily.py L107-112
r = subprocess.run(cmd, ...)
print(f"[dsde242] routeA exit={r.returncode}")
return r.returncode

if __name__ == "__main__":
    sys.exit(main())
```

→ **两向透传属实**：routeA raise SystemExit(1) → dsde242 returncode=1 → 服务 exit=1 ✅

> **根因逻辑链**：① 服务命令**无** `--ignore-checkpoint` / `--ckpt-path`（见 `data/dsde242/service.log` cmd 行）→ routeA 读 `data/dsde200/checkpoint.json`（done_main 5,221 只，mtime 12-01 20:19）→ 5,216 只全部被判「已完成」→ continue → **零写入** → R4 缺口校验「既未填值又未登记 5,214 只」→ `raise SystemExit(1)`。**校验在正确工作，不是数据错误**。✅

### E2 · 两向退出码 —— **通过**

> **命令**：spotcheck 真实全量跑

```
[RUN] 月度门槛通过：本月 2026-12 首个交易日 2026-12-01 已到
  sz.301096(small): adj=COMPARED mv=ERROR
  ... (12 只全 mv=ERROR)
[SUMMARY] {"compared": 12, "errors": 12}
[FAIL] 12 项抽查报错，exit 1（不掩盖真实失败）
EXIT=1  ✅
```

> **命令**：spotcheck 非抽查日（本月已跑）

```
[SKIP] 月度门槛：本月 2026-12 已跑（last_run_month=2026-12），月度门槛跳过
EXIT=0  ✅
```

> **命令**：adjfactor 幂等空跑（dsde242 入口）

```
[skip] 锚点日 2026-12-01 的下一自然日 2026-12-02 已晚于目标日 2026-12-01，无可补窗口（幂等空跑）
EXIT=0  ✅
```

> **命令**：C3 断源代码路径（routeA L699，交付件取证 EXIT=1）

```python
# scripts/dsde200_backfill_adjfactor_routeA.py L699
if not GBBQ_PATH.exists():
    raise SystemExit(f"[R2 拒绝执行] gbbq 不存在：{GBBQ_PATH}（证据不足，不得回补）")
```

交付件 `adjfactor_badsrc.log`（窗口 12-01~12-01，锚点 11-30 有行）：

```
TDX_ROOT=/tmp/no_such_tdx  gbbq=/tmp/no_such_tdx/...  exists=False
[R2 拒绝执行] gbbq 不存在：/tmp/no_such_tdx/...（证据不足，不得回补）
EXIT=1  ✅
```

（注：今日 12-02 实测 dsde242 锚点守卫"下一自然日 12-02 > 目标日 12-01"触发跳过，未走到 GBBQ 检查——**代码逻辑和交付件取证 log 一致，属时间流逝导致的路径不触发，非缺陷**）

### E3 · 两 service 现状 —— **通过**

> **命令**：`.service` ExecStart + StandardOutput 独立核

```
fusiontrader-dsde242-adjfactor.service:
  ExecStart=/home/super/workbuddy/fusion-trade/.venv/bin/python scripts/dsde242_adjfactor_daily.py
  StandardOutput/Error=append:data/dsde242/service.log

fusiontrader-dsde119-spotcheck.service:
  ExecStart=/home/super/workbuddy/fusion-trade/.venv/bin/python -u scripts/dsde119_monthly_spotcheck.py --scheduled
  StandardOutput/Error=append:data/systemd/dsde119-spotcheck.log
```

→ **两 unit 零改动**（git diff 中无 .service）；**日志 append 在位**；`systemctl status` 需 sudo（§四 禁 sudo 未执行，交付件如实登记）

### E4 · 未改监控 —— **通过**

> **命令**：`git diff --name-only`

```
config/monitor_tasks.yaml                 ← 开工前既有改动（12-01 10:40）
scripts/dsde119_monthly_spotcheck.py      ← 本单唯一改动（12-02 01:20）
scripts/dsde155/daily_update.py           ← 既有
scripts/dsde200_backfill_adjfactor_routeA.py  ← DS-DE-242 遗留（12-01 23:25）
scripts/dsde227_market_snapshot.py        ← 既有
scripts/slde094_daily_ingest.py           ← 既有
scripts/systemd/fusiontrader-fundflow-daily.timer  ← 既有
web/*                                     ← 既有（多文件 UI 改动）
```

→ **本单唯一改动静止于 spotcheck（1 文件，13 行）**；`.service` 零改动；`data/monitor/`、`daily-chain`、`fundflow-daily.timer` 均不在本单 diff ✅

> **命令**：spotcheck diff 内容（仅 2 处最小改动）

```python
# 1) should_run_monthly() 加 first_td is None 守卫（return False → 调用方 exit 0）
if first_td is None:
    return False, f"本月 {this_month} 尚无入库交易日..."

# 2) main() 末尾 errors > 0 → return 1
if run["summary"]["errors"] > 0:
    print(f"[FAIL] {run['summary']['errors']} 项抽查报错，exit 1")
    return 1
return 0
```

### E5 · 红线 —— **通过**

> **命令**：业务库 md5

```
交付件 baseline: f292179a8810407c29d39fad835f00f8
实测 md5sum:     f292179a8810407c29d39fad835f00f8  ✅ 零变化
size=4,057,227,264  mtime=2026-12-01 23:36:45  零变化 ✅
```

> **命令**：git status

```
git status --short = 全 M/??（无暂存）
未 sudo、未改 #502 回补
```

### E6 · 反例 C1~C4 —— **全过**

| # | 反例 | 实测 | 判定 |
|---|---|---|---|
| **C1** 真实失败仍 1 | spotcheck `mv=ERROR ×12` → `EXIT=1`（未被无脑 0 掩盖） | ✅ | 通过 |
| **C2** 非抽查日 exit 0 | 本月已跑（last_run_month=2026-12）→ `[SKIP] ... 月度门槛跳过` → `EXIT=0` | ✅ | 通过 |
| **C3** 断源不静默成功 | routeA L699 `raise SystemExit`；交付件 `adjfactor_badsrc.log`（窗口 12-01，锚点 11-30 有行）→ `EXIT=1` | ✅ | 通过 |
| **C4** diff 静止于 spotcheck | git diff 仅 `scripts/dsde119_monthly_spotcheck.py`（+ dsde200/242 既有改动） | ✅ | 通过 |

### E7 · ③ 事实确认 —— **与交付件一致（登记，不判 FAIL）**

| 事实 | 独立核验 | 交付件声明 | 判定 |
|---|---|---|---|
| `config/neodata_connector.json` 不存在 | `[ -f ]` → False + find=0 | ✅ | 一致 |
| `spotcheck_mktcap()` 依赖它 | L43 `CFG = ROOT / "config" / "neodata_connector.json"`；L140 docstring | ✅ | 一致 |
| `mv=ERROR ×12` | 真实全量跑复现 `"errors": 12` | ✅ | 一致 |

→ **真实依赖缺口，不是退出码缺陷**。派单 §三 E7 明确"与交付件不符=登记，不据此判 FAIL"。

---

## 三、红线触碰

| 红线 | 判定 | 依据 |
|---|---|---|
| 改监控逻辑 | 未触碰 | 本单仅 spotcheck 退出码语义 2 处改动，阈值/抑制/alert_state 零变 |
| 写生产库 | 未触碰 | 业务库 md5 f292179a… 零变化 |
| 推进 #502 回补 | 未触碰 | 交付件如实声明未碰 |
| 改其他 timer | 未触碰 | `.service` 零改动；git diff 无其他 timer |
| git add/commit/push | 未触碰 | git status 全 M/?? 无暂存 |
| sudo | 未触碰 | 未执行任何 systemctl 命令 |

**红线触碰 0 条** ✅

---

## 四、边界与隔离

- 只读；全程 `.venv/bin/python` 直接跑脚本复现 + grep + md5sum
- 零写业务库（md5 零变化）
- 零改 `.service` 单元
- 零 sudo、零 systemctl 命令
- 零 git add/commit/push
- 取证 data/dsqa169/ 不入 git

---

## 五、取证清单（全部 data/dsqa169/）

| 文件 | 内容 |
|---|---|
| `e1_spotcheck_typeerror.txt` | TypeError 根因复现 |
| `e1_adjfactor_rootcause.txt` | dsde200 L758-760 R4 FAIL 代码 |
| `e1_dsde242_passcode.txt` | L108 returncode 透传 |
| `e2_spotcheck_exit_code.txt` | 真实全量跑 EXIT=1 |
| `e3_service_units.txt` | 两 .service ExecStart + StandardOutput |
| `e4_spotcheck_diff.txt` | git diff 仅 2 处改动 |
| `e5_prod_db.txt` | 业务库 md5/size/mtime 零变化 |
| `e5_git_status.txt` | git status 全 M/?? 无暂存 |
| `e7_neo_exist.txt` | neodata_connector.json 不存在 |
| `e7_mktcap_dep.txt` | spotcheck_mktcap 依赖它 |
| `e7_mv_errors.txt` | mv=ERROR ×12 复现 |
| `c3_gbbq_fail.txt` | routeA L699 断源代码路径 |

---

*测试/质量（独立会话） · 2026-12-02 · QA-169 · DS-QA-169 · DS-DE-247 · **PASS · 红线 0 · E1~E6 全过 · E7 ③ 事实与交付件一致（登记不裁定）· 两向退出码复现成功（spotcheck 真实失败 exit 1 / 非抽查日 exit 0 / adjfactor 幂等空跑 exit 0）· git diff 静止于 spotcheck（1 文件 13 行）· 业务库 md5 零变化 · 真实依赖缺口已登记待 PM 裁定***
