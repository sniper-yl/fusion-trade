# 复核报告 · DS-QA-123 · 独立复核 DS-DE-213（交易日历续期 · 分支 B）

```
【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：DS-QA-123 / DS-DE-213 ｜ 对应复核单：复核单-DS-QA-123-独立复核-DS-DE-213-交易日历续期-测试质量.md（mtime 2026-11-27 21:14:37）｜ 本报告 mtime：2026-11-27 21:17 (+0800)
```

> **结论：FAIL**
> 分支 B 判定成立（独立重拉确认 2027=0）、本轮确未写库、写库六步防护齐备；但**闸门放行"有头无尾/中间挖空"的半截日历**——跨年 32 天空档、年内 13 天空档均被判 `complete=True`，与复核单 §二 C3「跨年连续」要求不符。该闸门将用于**无人值守自动写库**，故记阻断。

---

## §零 三必答

**1. 分支 B 判定成立吗？源现在真的没有 2027 吗？——成立。**
本会话独立重拉 akshare（非引用交付方日志）：`akshare 1.20.45`、`count=8797`、`min=1990-12-19`、`max=2026-12-31`、`2027 条数=0`、耗时 3.11s（`data/dsqa123/B2_refetch.txt`）。

**2. 闸门能挡住「半截日历 / 缺节假日 / 含周末」吗？自动写库安全吗？——部分能，存在放行口。**
- 能挡：MAX≠2027-12-31、2027 条数 ∉[240,250]、含周末、重复、乱序（4 组指定反例 + 3 组追加反例全部按预期拒绝）。
- **挡不住**：`MAX=2027-12-31` 且条数在区间内，但**年内挖空 12 个工作日（13 天空档）**（实测 `complete=True`）；或 **2027 仅从 02-01 起（跨年 32 天空档，240 条）**（实测 `complete=True`）。
- 无法检出：把法定休市日误当交易日（闸门无节假日参照源，属固有局限，见 CAVEAT-1）。
→ 无人值守 `--commit` 下，上述两类半截日历会被直接写入生产库并替换 JSON。

**3. 本轮有没有偷偷写过库或改过 JSON？——没有。**
`SELECT COUNT(*),MIN,MAX,SUM(is_open)` = `(4128, 2010-01-04, 2026-12-31, 4128)`；`data/de030/trade_calendar_hist.json` sha256 = `00525d39…928c8`，与 `trade_calendar_hist_before_20261127_211103.json` **完全一致**、mtime 仍为 `2026-11-12 01:04:21`（`data/dsqa123/E_no_write.txt`）。

---

## §一 A 三机械

| 项 | 证据 | 结果 |
|---|---|---|
| A1 报告 mtime 晚于复核单 | 21:17 > 21:14:37 | ✅ |
| A2 首屏署名 | 「产出会话：测试/质量（独立会话，首次）」 | ✅ |
| A3 可复跑 | 全部结论附 `data/dsqa123/*.txt` | ✅ |

## §二 B 分支 B 判定

| 项 | 命令/证据 | 实测 | 判定 |
|---|---|---|---|
| B1 fetch_log 自洽 | `cat data/dsde213/fetch_log_20261127_210919.json` | `func=calendar_trade_date_hist_sina`、`count=8797`、`min/max=1990-12-19/2026-12-31`、`has_2027=false`、`count_2027=0`、`akshare_version=1.20.45` | ✅ |
| B2 独立重拉 | `.venv/bin/python` 直调 akshare（`B2_refetch.txt`） | `max=2026-12-31`、`2027条数=0`、3.11s | ✅ |
| B3 源已有 2027？ | 同上 | 否 → 分支 B 判定**正确** | ✅ |

## §三 C 闸门正确性（重点）

**C1 交付方自测**：独立执行 `data/dsde213/gate_selftest.py` → `GATE_SELFTEST PASS（4/4）`、`EXIT=0`（`C1_gate_selftest.txt`）。

**C2 本会话自造反例（未使用交付方用例，`C2_my_counterexamples.txt`）**：

| 组 | 构造 | `complete` | 预期 | 结果 |
|---|---|---|---|---|
| 1 | MAX=2027-12-31、2027=**240**（下边界） | True | True | ✅ |
| 2 | MAX=2027-12-31、2027=**250**（上边界） | True | True | ✅ |
| 3a | MAX=2027-12-31、2027=**239** | False（条数不在区间） | False | ✅ |
| 3b | MAX=2027-12-31、2027=**251** | False（条数不在区间） | False | ✅ |
| 4 | 243 条 + **周六 2027-07-03** | False（weekend=1） | False | ✅ |

> 构造方式：取 2027 全年 261 个工作日，按需均匀剔除至目标条数，保证 `MAX=2027-12-31` 且无 >12 天空档；所有数据仅在内存中，不落盘、不入库。

**C2 追加反例（本会话自造）**：

| 组 | 构造 | `complete` | 预期 | 结果 |
|---|---|---|---|---|
| D5b | 2027=**241**（区间内）+ 挖掉 8 个连续工作日 → **13 天空档**（2027-05-07→05-20） | **True** | False | ❌ **放行** |
| D6 | 2027=**240** 但仅从 **02-01** 起 → **跨年 32 天空档**（2026-12-31→2027-02-01） | **True** | False | ❌ **放行** |
| D7 | 插入重复日期 | False（非升序/结构） | False | ✅ |
| D8 | 交换两条造成乱序 | False | False | ✅ |
| D9 | MAX=2027-12-30 | False（部分覆盖） | False | ✅ |

**C3 闸门校验项核对**（`refresh_calendar.py` L82-135）：

| 校验项 | 是否参与 `complete` | 行号 |
|---|---|---|
| MAX == 2027-12-31 | ✅ | L118 |
| 2027 条数 ∈ [240,250] | ✅ | L119 |
| 无周末 | ✅ | L117/L113 |
| 无重复 | ✅ | L117/L109 |
| 升序 | ✅ | L117/L111 |
| 大空档（≥13 天自然日） | ❌ **仅写入 reasons，不参与 complete** | L115-116、L133 |
| 跨年连续 | ❌ 仅计算 `cross`，未参与判定 | L105-106 |

**C4 部分覆盖**：`MAX=2027-06-30` → `complete=False`，主流程走分支 B（`main` L215/L227），**不触发写库**。✅

## §四 D 写库路径

| 项 | 判定 | 依据 |
|---|---|---|
| 备份旧 JSON（带时间戳、不覆盖） | ✅ | `write_new_json` L143-144：`backup/trade_calendar_hist_{ts}.json` + `copy2` |
| 六步写库 | ✅ | `dimension_update.refresh_trade_calendar` L173-196：备份库 → fp_before → INSERT OR IGNORE → fp_after → fp_diff → 仅 trade_calendar |
| `unexpected != []` 停手 | ✅（附注） | L189-193 `raise RuntimeError`；注意 fp 校验在 `conn.commit()` **之后**，属事后检测，不能回滚（备份可恢复） |
| 幂等 | ✅ | `INSERT OR IGNORE`（L181）；`new_dates` 为空返回 `skipped`（L166-168） |
| 风险：JSON 先于 DB 落盘 | ⚠️ | `main` L216-218 先 `write_new_json` 再 `commit_to_db`；DB 步骤异常时 JSON 已替换、库仍旧（有备份，可恢复） |

## §五 E 未写库自证

| 项 | 实测 | 判定 |
|---|---|---|
| E1 DB 状态 | `rows=4128, min=2010-01-04, max=2026-12-31, sum_is_open=4128` | ✅ 未变 |
| E2 JSON sha256 | 当前与 `before_20261127_211103` 快照**均为** `00525d39858a24c948f0c6a15bf7b1c5dd28ed2178987486f2350f8f93c928c8`，mtime 11-12 01:04:21 | ✅ 未改 |
| E3 交付方回归件 | `regression_no_write.txt` 逻辑自洽（前后 DB/JSON 双向比对 + `DB_UNCHANGED/JSON_UNCHANGED=True`），可复跑 | ✅ |

## §六 F 重试与兜底

| 项 | 判定 | 依据 |
|---|---|---|
| F1 `retry_start=2026-12-01` 门禁 | ✅ | `main` L192-197；本会话用临时 EVID 实测：今天 11-27 → `NOT_IN_WINDOW`、**不请求外网**、写 `status=not_in_window`、exit 0（`F1_window_gate.txt`） |
| F2 timer 20:30 + `Persistent=true` | ✅（附注） | 每日含非交易日检查合理；宕机后开机**立即补跑一次**，若恰逢分支 A 会在非 20:30 自动写库（仍过闸门），须知晓 |
| F3 2026-12-20 兜底 | ✅ | 交付件 §三：交易所公告 + baostock/tushare 双源逐日比对，覆盖不足视为单源、不一致即停 |
| F4 timer 未擅自安装 | ✅ | `/etc/systemd/system/` 无 `calendar-retry`；service/timer 仅存在于仓库 |

---

## §七 阻断项与返工清单

**F-1【阻断】闸门不拦大空档 / 跨年不连续**

- 证据：`D5b` 241 条 + 13 天空档 → `complete=True`；`D6` 跨年 32 天空档 → `complete=True`（`reasons` 有提示但不影响 `complete`）。
- 影响：`--commit` 无人值守，此类日历会替换 JSON 并写入 2027 行；缺失交易日会被采样器判 `CALENDAR_MISSING` exit 3（fail-closed，不造假），但样本漏采且监控噪声，且「写入即视为完整」掩盖源侧缺失。
- 返工：
  1. 把 `relevant_gaps` 中 `gap_days > 12` 纳入 `complete` 的**否决条件**（或至少纳入 `--commit` 的写库否决；`--check` 仍可报告）；
  2. 增加显式断言：`2027 首日 - 2026 末日 ≤ 12 天`；
  3. `gate_selftest.py` 增补两条反例（年内大空档、跨年大空档），纳入交付方自测防回归。

**非阻断建议**

| # | 建议 |
|---|---|
| R-1 | `write_new_json` 与 DB 写非原子：建议 DB 失败时用备份回滚 JSON，或将新 JSON 写临时文件、DB 成功后再 `replace` |
| R-2 | fp_diff 在校验前已 `commit`，属事后检测；如需"停手"语义，应改为写前预检或事务内校验 |
| R-3 | 在交付件/注释中明确：闸门无节假日参照源，「休市日被误标为交易日」无法检出，只能靠 MAX + 条数区间兜底 |

## §八 CAVEAT（非阻断）

1. **CAVEAT-1** 无节假日源：闸门的"缺节假日"能力天然受限（不是本单缺陷，但不应在文档中宣称能检出）。
2. **CAVEAT-2** 条数区间 240–250 为 PM 指定，意味着最多约 10 个交易日缺失也在容差内；这是口径选择，非代码缺陷。
3. **CAVEAT-3** `Persistent=true` 的补跑写入时机不确定（见 F2）。
4. **CAVEAT-4** 分支 B 结论正确，但交付件"闸门 4/4"仅覆盖交付方 4 例，未覆盖空档/跨年场景。

## §九 本会话改动与边界

- 新增：本报告、`data/dsqa123/`（`C1_gate_selftest.txt`、`C2_my_counterexamples.txt`、`D5b_gap_isolated.txt`、`B2_refetch.txt`、`E_no_write.txt`、`F1_window_gate.txt`）、台账 QA-114。
- 构造数据全部在**内存**中（`/tmp/qa123_gate.py`），未写仓库文件；F1 用 `TemporaryDirectory` 隔离 EVID；**未写库、未改 JSON、未安装/启动 systemd、未 `git add`**。
- `data/` 证据不入 git。

---

*测试/质量 · 2026-11-27 21:17 · DS-QA-123 · FAIL（阻断项 F-1：闸门放行大空档/跨年不连续）*
