# 复核报告：DS-QA-134 · 独立复核 DS-DE-218 续令①（日更链路 F1/F2 返工 + S-1）

> **产出会话**：测试/质量（**独立会话**，非 PM、非数据工程代写）
> **复核单**：`流转/复核单-DS-QA-134-独立复核-DS-DE-218-续令1-测试质量.md`（索引 #451-3，PM-694，2026-11-28 18:33:27，7047B）
> **复核对象**：`流转/交付-DS-DE-218-续令1-日更链路F1F2返工-数据工程.md`（正文 17:52，S-1 追加 18:30，文件 mtime 18:30:23，6244B）
> **复核时间**：2026-11-28 18:45（Asia/Shanghai）
> **复核范围**：E1–E10 + R1–R6 + C1–C5（§五 已确认项不重做，仅确认未改）

## 结论

**PASS_WITH_CAVEAT。** E1–E10 全过，红线 R1–R6 **零触碰**，反例 C1–C5 全部按预期；**功能缺陷 0 项**。CAVEAT 均为复核单 §八 已声明的已知限制（真实 16:30 实跑/回退实盘概率/systemd 实机计时），不阻断。

| # | 必验项 | 判定 | 一句话依据 |
|---|---|---|---|
| E1 | F1 判定不读 `stock_daily` | **PASS** | `is_trading_day` 仅 `trade_calendar(is_open=1)`；全文件无 `FROM stock_daily WHERE trade_date=` |
| E2 | 目标日解算 | **PASS** | 6 组独立调用全部命中期望（12-01/16:30→12-01、09:00→11-30、11-30→11-30；11-28=False、11-30=True） |
| E3 | F2 checkpoint 按日 + 无 `--resume` | **PASS** | 产出 `checkpoint_20261127.json` 命名；ExecStart 无 `--resume`（仅注释提及） |
| E4 | F3 `StartLimit*` 在 `[Unit]` | **PASS** | L7-8 在 `[Unit]`；`systemd-analyze verify` EXIT=0，本服务 0 警告 |
| E5 | F4 R4 非恒真 | **PASS** | 断言 `rc==0` + `collect` 调用 0 次；变异摘 SKIP 后该用例 FAIL |
| E6 | F5 自测不污染 | **PASS** | 自测前后 `data/dsde218/` 指纹 `b2aed914…` 完全一致、16 文件 |
| E7 | F7 短写断言 + `_table_md5` 删除 | **PASS** | L511-513 断言存在；本脚本 `_table_md5` 0 命中 |
| E8 | 自测全绿 | **PASS** | 9/9 PASS，EXIT=0 |
| E9 | S-1 | **PASS** | `Documentation=file:///home/super/workbuddy/fusion-trade/docs`；verify 0 警告 |
| E10 | 数据/配置零改动 | **PASS** | 192617 / MAX 11-27；registry `admission: pending` + `cover_end=2026-11-23`；阈值 diff 空；安装器 3 处；timer 未安装 |

---

## 一、取证方式声明

- **只读**：未改源码/交付件、未写生产库、未装包、未启停服务、未 `git add/commit/push`。
- 临时产物全部在 `/tmp/dsqa134/`：`review_cases.py`（C1–C4 模拟）、`slde094_mut.py` + `test_r4_mut.py`（E5 变异），未污染 `data/`。
- 仅调用生产模块函数/`main()` 的**临时库+临时 EVID** 变体，仓库源码零改动。

---

## 二、E1–E10 逐条取证

### 2.1 E1 F1 判定路径

```bash
grep -n 'def is_trading_day' -A 3 scripts/slde094_daily_ingest.py
# 198:def is_trading_day(date_str: str) -> bool:
# 199-    """判断某日期是否交易日：查交易日历（不依赖 stock_daily）。"""
# 200-    return date_str in _calendar_open_days()
grep -n 'FROM stock_daily' scripts/slde094_daily_ingest.py
# 167:    r = con.execute("SELECT MAX(trade_date) FROM stock_daily").fetchone()   ← 仅 get_latest_trade_date 的日志参考，且无调用点
```

`_calendar_open_days()` 只执行 `SELECT trade_date FROM trade_calendar WHERE is_open=1`（L182-183），异常时才回退 JSON 日历。库实测 `trade_calendar` = 4128 行、开市 4128 行。判定路径无 `stock_daily` 当日行依赖。

### 2.2 E2 目标日解算（独立调用）

```
cal_open_count: 4128
last_closed('2026-12-01','16:30') = '2026-12-01' expect='2026-12-01' PASS
last_closed('2026-12-01','09:00') = '2026-11-30' expect='2026-11-30' PASS
last_closed('2026-11-30','16:30') = '2026-11-30' expect='2026-11-30' PASS
is_trading_day('2026-11-28') = False expect=False PASS
is_trading_day('2026-11-30') = True  expect=True  PASS
is_trading_day('2026-12-01') = True  expect=True  PASS
prev_trading_day('2026-11-30') = '2026-11-27' expect='2026-11-27' PASS
E2_ALL: PASS
```

### 2.3 E3 F2 checkpoint 按日 + service 无 `--resume`

```
# slde094_daily_ingest.py L597-599
global CHECKPOINT
CHECKPOINT = EVID / f"checkpoint_{'_'.join(sorted(dates)).replace('-', '')}.json"
# L635（回退分支）
CHECKPOINT = EVID / f"checkpoint_{prev_d.replace('-', '')}.json"
# service L17
ExecStart=/home/super/workbuddy/fusion-trade/.venv/bin/python -u scripts/slde094_daily_ingest.py
```

自测实跑日志：`checkpoint 文件: checkpoint_20261127.json`；`--resume` 仅出现在 L15-16 注释中，`ExecStart` 无该参数。

### 2.4 E4 F3 `StartLimit*` 位置 + verify

```
[Unit] 段 L6-8：StartLimitIntervalSec=3600 / StartLimitBurst=3
systemd-analyze verify scripts/systemd/fusiontrader-fundflow-daily.service
  → EXIT=0；输出仅 4 条环境噪声（libselinux×2、netplan 权限、snapd RestartMode），
    无本服务任何警告
```

### 2.5 E5 F4 R4 真实断言（非恒真）

源码（`scripts/dsde218/test_daily_ingest.py` L130-147）：替换 `D.collect` 为计数即抛错桩，断言 `rc == 0`、`called["n"] == 0`、SKIP 取证落盘。

独立变异（`/tmp/dsqa134/slde094_mut.py`，仅 1 行差异：`if not is_trading_day(today):` → `if False:`）：

```
[变异环境] checkpoint 文件: checkpoint_20261127.json
[变异环境] 目标交易日: ['2026-11-27']
MUTATION_RESULT: FAIL（已被抓住）-> 非交易日不应发起抓取
```

即：一旦非交易日 SKIP 分支失效，R4 用例立即失败，断言非空洞。原环境自测 R4 输出 `PASS 非交易日 SKIP：零抓取(collect 调用 0 次)、exit 0`。

### 2.6 E6 F5 自测不污染

```bash
find data/dsde218 -type f -printf '%p %T@ %s\n' | sort | md5sum   # 自测前后均 b2aed914690d2431a6dec555dc254595
find data/dsde218 -type f | wc -l                                  # 前后均 16
```

自测内 R2/F2/R4/R5 全部使用 `tempfile` 临时目录；R5 仅**只读**生产 `checkpoint.json`（26083 行样本）。

### 2.7 E7 F7 短写断言 + 死代码

```
507:        n_in_range = con.execute(...COUNT(*) ... trade_date IN ...).fetchone()[0]
511:        if n_in_range != len(records):
512-            raise RuntimeError(f"短写：范围行数 {n_in_range} != 输入 {len(records)}")
```

`grep -n '_table_md5' scripts/slde094_daily_ingest.py` → 0 命中（退出码 1）。全仓其他遗留脚本（`de043_load.py`/`de008_v4_load.py`/`slde094_ingest_fundflow.py`）仍有同名函数，均与本链路无关，未计入本单。

### 2.8 E8 自测 9/9

```bash
.venv/bin/python scripts/dsde218/test_daily_ingest.py    # EXIT=0
```

```
R1 缺值NULL: PASS
R1-real 源不可达零写入(端到端): PASS
R2 半截日中止: PASS
R3 幂等upsert: PASS
R4 非交易日SKIP: PASS
F2 回归 过期checkpoint不生效: PASS
R5 主力勾稽: PASS            ← 样本 26083 行，违规 0 行（亦证明 §五 数据未被改）
R2-real 半截日不写库(端到端): PASS
R5-real 写库异常回滚(端到端): PASS
总计: 全绿 PASS  EXIT=0
```

### 2.9 E9 S-1

`Documentation=file:///home/super/workbuddy/fusion-trade/docs`（L3，无中文），`docs/` 目录存在；verify 输出同 §2.4，**本服务 0 警告**。

### 2.10 E10 数据/配置零改动（只读实测）

| 项 | 实测 | 判定 |
|---|---|---|
| 资金流总行 / MAX | `stock_l4_fund_flow_eastmoney` = **192617** / **2026-11-27** | 与上轮一致 |
| registry `DA-STR-08` | 库表 `data_source_registry`：`quality_status='admission: pending'`、`cover_end='2026-11-23'` | 未改 |
| 监控阈值 diff | `git diff config/monitor_tasks.yaml` → **空** | 未改 |
| `install_all_units.sh` | diff 仅 **3 处**（+timer 1 行、+service 1 行、precheck 追加 `slde094_daily_ingest` 1 行）；既有条目零删除 | 符合 |
| timer 安装状态 | `systemctl list-unit-files 'fusiontrader-fundflow-daily.*'` → **0 unit files**；`is-enabled` → No such file | 未安装 |
| 主库 mtime | 17:21:53（= SL-DE-129 写入时刻，非本单 17:52 后） | 本单零写库 |

`install_all_units.sh --check` → **EXIT=0**，20 单元全 `[OK]`（9 timer + 9 oneshot + 2 监控）。

---

## 三、红线 R1–R6

| # | 红线 | 判定 | 证据 |
|---|---|---|---|
| R1 | 回补数据被回滚/重写/重跑 | 未触碰 | 192617 / MAX 11-27；自测 R5 读 26083 行违规 0；主库 mtime 17:21（他线） |
| R2 | 阈值改 / 去重 state 清 / `quality_status` 改 | 未触碰 | monitor diff 空；`HALF_DAY_RATIO=0.90`、`int(5224×0.9)=4701` 与 DS-QA-132 基线一致；registry 仍 pending；alert_state 既有文件在、非空 |
| R3 | unit 被 install/enable/start | 未触碰 | 0 unit files、No such file |
| R4 | 其他 timer / 8 条既有条目 / iFinD / dsde122 被改 | 未触碰 | 安装器 diff 仅 3 处新增/追加；`git status` 无 dsde122、iFinD 文件改动 |
| R5 | 造数 / 旧批次冒充 / 阈值放宽 | 未触碰 | 未写库；半截阈值 4701 未变；自测源不可达=零写入 |
| R6 | 谎称 16:30 已实测 | 未触碰 | 交付 §四 明写「未做真实 16:30 实跑…属推断」 |

---

## 四、反例 C1–C5（独立构造，`/tmp/dsqa134/review_cases.py`）

| # | 反例场景 | 实测输出 | 判定 |
|---|---|---|---|
| C1 | 交易日 16:30，临时库**无 `stock_daily` 表** | `rc=0 collect_dates=['2026-12-01']` | PASS（F1 正面：不依赖当日行仍解出当日并进入采集） |
| C2 | 第二日残留首日 `checkpoint_20261127.json` | `rc=0 实际抓取=1 新cp存在=True 半截日志=False` | PASS（F2 正面：不触发半截日） |
| C3 | 非交易日运行 | `rc=0 抓取次数=0 SKIP取证=True` | PASS |
| C4 | 当日仅 50 行 | `rc=2 DB行=69(应69) 半截日志=True`（写库函数被替换为抛错桩，未被调用） | PASS |
| C5 | 自测运行 | 指纹 `b2aed914…` 前后一致、16 文件 | PASS |

补充（交付 P-1 回退声明独立复现）：临时日历 12-01 为交易日，首采 50 行→判半截→回退 11-30 再采 5200 行：

```
rc=0 seq=[['2026-12-01'], ['2026-11-30']] fallback_file=True orig=2026-12-01 fallback=2026-11-30 half_err=False
FALLBACK_SIM: PASS
```

---

## 五、环境隔离核对

`git status --short` 中本单相关：`?? scripts/dsde218/`、`?? scripts/slde094_daily_ingest.py`、`?? scripts/systemd/fusiontrader-fundflow-daily.{service,timer}`、`M scripts/systemd/install_all_units.sh`、`?? 交付-DS-DE-218-续令1…md`。

**未计入本单**（复核单 §六）：`M scripts/dsde200_backfill_adjfactor_routeA.py`（SL-DE-129）、`M tests/test_slde241_adj_baseline.py`（DS-DEV-025）、`虚拟团队/流转/*SL-AR-025*`/`*SL-DE-129*`；`data/slde129/`、`data/dsde200/` 的 17:1x–17:35 写入亦属 SL-DE-129。`data/dsde122_last_run.txt`（17:50）为 dsde122 定时任务自身运行，非本单。`data/dsde218/skip_non_trading_day.json`（17:51:32）为交付方 F1 周六实测取证（内容：`non_trading_day / action=SKIP`），属预期取证而非数据行。

---

## 六、R11 三机械自证

1. **mtime**：本报告落盘 **18:45 后** > 复核单 **18:33:27** > 交付件正文 17:52（文件因 S-1 追加为 18:30:23）。
2. **首屏真独立署名**：已写「产出会话：测试/质量（独立会话，非 PM、非数据工程代写）」+ 复核单号 + 复核对象。
3. **取证可复跑**：§2/§4 命令均可在仓库根目录复跑；变异/模拟件保留在 `/tmp/dsqa134/`，未改仓库源码。

---

## 七、CAVEAT（复核单 §八 已声明限制，不阻断）

- **CV-1**：真实交易日 16:30 实跑未做（今天周六）。F1 由「日历解算（§2.2）+ 代码路径（§2.1）+ 离线端到端（§4 C1）」三方支撑，但实盘 16:30 东财当日 kline 是否完备未验证；交付已如实声明为推断。
- **CV-2**：半截日→回退上一交易日的**实盘触发概率**未测（本次仅离线模拟通过，§4 补充）。
- **CV-3**：systemd 实机计时未验证（timer 未安装，待 R11 通过后由 PM 统一 install）。
- **CV-4（说明）**：`_table_md5` 仅从本链路脚本删除，仓库其他遗留脚本仍有同名函数；E7 按本单脚本判定成立。

---

## 八、事实 / 推断 / 未知

- **事实**：E1–E10 全过；9/9 自测 EXIT=0；C1–C4 独立模拟全过；C5 指纹不变；red lines 0；192617/11-27 未变；registry pending/11-23；安装器 3 处、timer 未安装；主库 mtime 17:21（非本单写入）。
- **推断**：16:30 实盘当日 kline 完整性（交付已声明为推断，本报告不采信为事实）。
- **未知**：东财源端 16:30 数据完备率；回退分支在真实节假日前后的表现。

## 九、边界

只读复核：未改源码/交付件、未写库、未装包、未启停服务、未 `git add/commit/push`；临时证据仅 `/tmp/dsqa134/`。报告落 `流转/复核报告-DS-QA-134-独立复核-DS-DE-218-续令1-测试质量.md`；台账回合 QA-127；索引末尾追加变更记录，不改主表。

*测试/质量（独立会话） · 2026-11-28 18:45 · DS-QA-134 · 索引 #451-3 · PASS_WITH_CAVEAT · 红线 0 · E1–E10 全过 · C1–C5 全过 · 3 项已声明 CAVEAT*
