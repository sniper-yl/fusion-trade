# 复核报告 · DS-QA-125 · 独立复核 DS-DE-211 续令③（F-1 失败隔离 + 节拍 + fsync + host）

```
【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：DS-QA-125 / DS-DE-211 续令③ ｜ 对应复核单：复核单-DS-QA-125-独立复核-DS-DE-211-续令3-测试质量.md（mtime 2026-11-27 21:20:04）｜ 本报告 mtime：2026-11-27 21:24 (+0800)
```

> **结论：PASS_WITH_CAVEAT**
> QA-122 的阻断项 F-1（失败轮污染 L2 契约、故障对监控隐形）已**真实消除**：全失败零契约、缺票不进契约、`_dsde116` 对全失败报 `zero_sample critical`、对缺票报 `coverage 2/3 warning`；节拍实测恒 120s；`os.fsync` 两路径均覆盖；`host` 已进 URL。4 条 CAVEAT 均为测试健壮性/文档层面，不阻断。

---

## §零 三必答

**1. F-1 是否真消除？——是（用真路径复现，不用交付方用例）。**
本会话 monkeypatch `_fetch_once` 后走**真实 `fetch_round`→`build_samples`→`split_samples`** 全链路：
- B1 两档全失败：`files={}`、`written=[]`、`failures` **3 条**（字段 `code/trade_date/sample_ts/reason/attempts`，`attempts=2`）；
- B2 3 只只回 2 只：契约 **2 文件各 1 行**、缺失 `603235` **无任何 samples 文件**、failures 1 条且 `reason=no_price_in_response`；
- B3 混合列表直调：`ValueError: append_samples 拒绝非成功行 1 条`，目录内 **0 文件**（无半截文件）；
- B4 全成功：3 文件、**无 failures**。

**2. 故障还对监控隐形吗？——不再隐形。**
用 B1/B2 产物直调 `monitor_tasks._dsde116`：
- B1 → `critical / l2:dsde116_zero_sample`；
- B2 → `warning / l2:dsde116_coverage`，`{"have": 2, "expected": 3}`。
监控文件本身未改（`git diff --stat -- scripts/monitor_tasks.py` 空，最后改动为 PM-591）。

**3. 8 个用例是真能防复发吗？——能。**
在 `/tmp/qa125m` 副本上做 4 组变异，**4/4 被捕获**：缺票写契约 → `4/8`；取消防御 → T6 FAIL；节拍 60s → T5 FAIL（`[120.0, 60.0, 60.0]`）；去掉 fsync → T7 FAIL。恢复后基线 `8/8`。

---

## §一 A 三机械

| 项 | 证据 | 结果 |
|---|---|---|
| A1 报告 mtime 晚于复核单 | 21:24 > 21:20:04 | ✅ |
| A2 首屏署名 | 「产出会话：测试/质量（独立会话，首次）」 | ✅ |
| A3 可复跑 | `data/dsqa125/` 4 份证据 | ✅ |

## §二 B F-1 消除（核心）

| 项 | 本会话做法（独立） | 实测 | 判定 |
|---|---|---|---|
| B1 全失败 | `_fetch_once` 抛 `TimeoutError`（两档均抛），走真 `fetch_round` | 契约 0 文件；failures 3 条；`attempts` 每条 2 档、`error` 留痕 | ✅ |
| B2 部分缺票 | `_fetch_once` 返回只有 2 只票的**真实新浪报文**，走真 `parse_sina` | 2 文件各 1 行；`603235` 无文件；failures `reason=no_price_in_response` | ✅ |
| B3 绕过路径 | 直调 `append_samples([ok, non-ok])` | `ValueError`；目录 0 文件（校验在 `mkdir/open` 之前，L332-334） | ✅ |
| B4 全成功 | 真报文 3 只 | 3 文件、EVID 无 `failures_*` | ✅ |

## §三 C 监控联动

| 项 | 实测 | 判定 |
|---|---|---|
| C1 B1 → zero_sample | `[('critical','l2:dsde116_zero_sample')]` | ✅ |
| C1 B2 → coverage | `[('info','l2:dsde116_zero_sample'), ('warning','l2:dsde116_coverage')]`，details `have=2/expected=3` | ✅（额外 info 为行数信息，非告警） |
| C2 `monitor_tasks.py` 未改 | `git diff --stat` 空；`git log -1` = PM-591 | ✅ |

## §四 D 节拍

| 项 | 做法 | 实测 | 判定 |
|---|---|---|---|
| D1 语义 | 注入 `fake clock` + `fake sleep`，每轮耗时 2.7s | `sleeps=[117.3,117.3,117.3]`，累计恒 120s | ✅ |
| D2 3 tick | 同上 | `intervals=[120.0,120.0,120.0]` | ✅ |
| D2b 超时重置 | 单轮耗时 130s（超 10s） | 触发 `PACING_OVERRUN`，返回 `tick_start+130+120`，符合"重置"设计 | ✅ |

## §五 E 耐久与死参

| 项 | 实测 | 判定 |
|---|---|---|
| E1 fsync 两路径 | mock `os.fsync`：全失败路径（只写 failures）**1 次**；契约路径（含 failures 与契约）**2 次** | ✅ |
| E2 host 进 URL | 注入 fake `requests`：`http://hq.sinajs.cn/list=sh600519`；换 host → `http://hq.alt.example/list=sh600519` | ✅ |

## §六 F 口径未回退（对照 QA-122）

| 项 | 实测 | 判定 |
|---|---|---|
| F1 `sample_ts`=接收时刻 | 慢请求 0.3s → 3/3 `lag=0.300s`，`sample_ts>request_ts` | ✅ |
| F2 `query_time/caliber/market_status` | 3/3 `query_time=None`、`caliber=sina_local_rtt`、盘后 15:34:59 → `closed` | ✅ |
| F3 `trade_date` | 3/3 `== sample_ts[:10]` | ✅ |
| F4 未写既有样本/未改他处 | `data/dsde116/samples_*.jsonl` 前后均 **0**；`git diff` 仅见在办的 `dsde213`，无 rt-poll/dsde116/src 改动 | ✅ |

## §七 G R-4

| 项 | 实测 | 判定 |
|---|---|---|
| G1 未插 `is_open=0` | `SELECT COUNT(*) ... WHERE is_open=0` = **0** | ✅ |
| G2 交付件已写明 | 交付件 L192：表内只存开市日、`is_open=0` 分支实际不可达、不在日历 → `CALENDAR_* exit 3`、**未为让分支可达插行** | ✅ |

## §八 交付方 8 用例与变异结果

- 独立执行：`8/8 passed`、`EXIT=0`（`data/dsqa125/T_delivered_tests.txt`）。
- 变异（副本 `/tmp/qa125m`，不改仓库；`M_mutation.txt`）：

| 变异 | 结果 |
|---|---|
| M1b 缺票分支标 `ok=True` | `4/8`，T1/T2/T4 失败 → 捕获 |
| M2 删 `append_samples` 非成功行防御 | `7/8`，T6 失败 → 捕获 |
| M3 节拍改 60s | `7/8`，T5 失败（`[120,60,60]`）→ 捕获 |
| M4 删两处 `os.fsync` | `7/8`，T7 失败 → 捕获 |

## §九 CAVEAT（均不阻断）

1. **C-1 `test_fsync_called_on_write` 只断言 `>=1`**：若只给契约路径加 fsync、漏掉 failures，用例仍会 PASS。本会话已独立分别验证两路径；建议用例拆两条断言。
2. **C-2 failures 记录精简为 5 字段**（`code/trade_date/sample_ts/reason/attempts`），不含 `host/rtt_ms`；排障须从 `attempts` 反推。非缺陷，但建议补 `host`。
3. **C-3 用例自带 runner 只捕获 `AssertionError`**：被测代码抛其他异常时会中断后续用例（pytest 下不受影响）。
4. **C-4 `PACING_OVERRUN` 语义**：超时轮会把下一 tick 顺延（该轮起始间隔 >120s），属"重置"设计；建议在交付件给出一行说明，避免运维误读为节拍失效。

## §十 本会话改动与边界

- 新增：本报告、`data/dsqa125/`（`T_delivered_tests.txt`、`O_own_scenarios.txt`、`M_mutation.txt`、`C2_monitor_unchanged.txt` 另加 `C1`/`E_no_write` 内联输出）、台账 QA-115。
- 未改仓库任何文件（变异全部在 `/tmp/qa125m`）；未写 `data/dsde116/`（前后 0）；未写生产库；未启停 systemd；未 `git add`；未 sudo。
- 全程临时目录隔离；`data/` 证据不入 git。

---

*测试/质量 · 2026-11-27 21:24 · DS-QA-125 · PASS_WITH_CAVEAT*
