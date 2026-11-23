# 交付 · DS-DEV-009 · `src/indicators/` 接入实时流（S9 全链路）+ N-1 措辞校正（开发）

> **执行**：开发会话 · 完成 2026-11-17 17:3x
> **派单**：`虚拟团队/流转/派单-DS-DEV-009-indicators接入实时流-开发.md`（台账 PM-274，索引 #210）
> **依据**：`复核报告-DS-DEV-007-测试质量.md` §三 N-1 · `src/indicators/__init__.py` · `src/factors/pipeline.py` L32
> **性质**：R4 接线（本层零指标公式，只做"拼 bar + 调统一入口"）+ N-1 措辞校正

---

## ⚠️ 首屏 · 三条红线声明

1. **R4 单点**：`indicators_bridge.py` **零指标公式**——只拼当日 bar + 调 `src.indicators.compute_all`；取证 V1 机械验证 bridge 内 0 命中 `def ma_system/macd/rsi/bollinger/compute_all/rolling/.ewm`。
2. **零写库**：realtime 全包 SQL 写语句 **0 命中**（取证 V4 AST 扫描）；bridge 无 `sqlite3`/`get_conn`/`requests`/`yaml`（无副作用）。
3. **N-1 措辞已校正**：`__init__.py` docstring 明写"接入前不做任何指标计算、不存在指标旁路，但这不等于已接入统一入口"；"已接入"式虚假主张全局 **0 残留**（剩余命中均在否定/校正语境）。

**人话版结论**：原来实时侧拿到的价格，**没有**经过统一指标模块算因子（当时交付件写"已接入"其实是超前表述）。现在加了一个"桥接层"：把实时价拼成当天的K线，和历史K线合起来，丢给统一的指标模块算——**指标公式一个没改、一份没重写**，所以实时算出的 MA/RSI/MACD 和盘后重算的**逐因子完全一致**（有测试证明）。

---

## 一、桥接层（派单 §2.1）

### 1.1 为什么叫 `indicators_bridge.py`（而非 `compute.py`）
派单允许开发自定命名。选 `indicators_bridge` 是因为本层**唯一职责是"桥接"两个世界**——把实时流世界（`RealtimeService`/`StockQuote`）接到指标世界（`src.indicators`）——**本身不计算**。用 `compute.py` 会暗示"这里有计算逻辑"，与 R4 单点铁律相悖。

### 1.2 三个函数（各司其职）
| 函数 | 职责 | 边界 |
|---|---|---|
| `build_bar_from_quote()` | 单条 `StockQuote` → 当日未收盘 bar（严格校验 R1） | 缺失项 NaN 时跳过校验、不臆测补值 |
| `merge_bar_into_history()` | bar 合并进历史（历史末行同日 → **替换**，否则**追加**；返回副本，原 df 不改） | 时序异常（历史末行晚于 bar）→ 拒绝 |
| `compute_realtime_indicators()` | 主入口：FetchResult + hist → `indicators_compute_all` | **零公式**，只做"拼 + 调" |

### 1.3 R1 残缺 bar 拒绝（宁可不算，不得错算）
`BarRejected` 触发条件（任一即拒，绝不静默补值）：
- `price ≤ 0` 或 NaN
- `volume = 0` 而**历史该票有量**（疑似停牌/断流）
- `amount < 0` 或 NaN；`high < low`；OHLC 不自洽（low > min(open,price) 等）
- 历史为空 / 缺必需列（`trade_date`/`close`/`volume`）/ 时序异常

### 1.4 降级三态透传（N-5）
`BridgeResult.source` ∈ {`realtime`, `realtime_degraded`, `post_close`}——取自 `FetchResult.source`；单条报价自带更强降级标记（如 L1 近似档 `realtime_degraded`）时以报价为准。`degradation_event` 原样带出，调用方可判断"实时算/降级算/盘后算"。

---

## 二、N-1 措辞校正（派单 §2.2，本单必办）

**问题原状**（`复核报告-DS-DEV-007` §三 N-1）：DS-DEV-007 交付件标「指标走统一入口 ✅」，实测 `src/data/realtime/` **零引用** `src.indicators`——属**表述超前**，真实情形是"该层不做指标计算故无旁路"，而非"已接入"。

**校正落点**（`src/data/realtime/__init__.py` docstring，取证 V4 `n1_wording_corrected=True`）：
> **接入前（DS-DEV-007/008 阶段）**：本包**不做任何指标计算**，因此**不存在指标旁路**——但这不等于"已接入统一入口"。当时交付件曾写「指标走统一入口 ✅」，属**表述超前**（实测本包零引用 `src.indicators`），已由复核 N-1 指出，本单校正。
> **接入后（DS-DEV-009 起）**：实时侧指标计算由 `indicators_bridge` 调用 `src.indicators.compute_all` **统一入口**；`src/indicators/` 仍是指标定义的**唯一权威**（R4 单点）；`indicators_bridge` 内**零指标公式**。

**grep 证据（验收①，非空）**：
```
$ grep -rn "from src.indicators\|import src.indicators" src/data/realtime/
src/data/realtime/indicators_bridge.py:28:from src.indicators import compute_all as indicators_compute_all
src/data/realtime/indicators_bridge.py:29:from src.indicators.fundamental import SG002_STATUS
```

**"已接入"式虚假主张残留扫描**：全局 0 残留——剩余命中均在 `__init__.py`/`indicators_bridge.py` docstring 的**否定/校正语境**（"不等于已接入统一入口"、"曾写…属表述超前"），非虚假主张。

---

## 三、测试（派单 §2.3，验收②③）

`tests/test_ds_dev009_bridge.py` **6 用例全通过**：

| # | 用例 | 验收项 |
|---|---|---|
| 1 | `test_normal_path_factors_nonempty_and_consistent` — 历史 df + quote → 因子非空、含 MA/MACD/RSI/BOLL/flow/dollar_volume_proxy 全键集 | 验收② |
| 2 | `test_current_day_replaces_not_duplicates` — 历史已含当日 → `action=="replaced"`、长度不增、close 被改写 | **当日行替换不重复追加**（派单 §2.1.2） |
| 3 | `test_append_when_new_day` — 新日期 → `action=="appended"` | 替换/追加双路径 |
| 4 | `test_degradation_source_transmitted` — `realtime_degraded`/`post_close` 输出可区分 | 验收③降级透传 |
| 5 | `test_invalid_bar_rejected` — price=0 / volume=0 且历史有量 → `BarRejected`（错误消息含"price 非正"/"volume=0 而历史有量"） | 验收③残缺拒绝 |
| 6 | **`test_equivalence_with_pipeline_compute_factors`** — 同一 df 下 `pipeline.compute_factors` 与 bridge 逐因子键集相等 + 数值 `assert_allclose(rtol=1e-9, atol=1e-12)` | **验收②数值逐因子等价（防 R5 漂移）** |

---

## 四、全量测试（验收⑤）

```
FT_TEST_DB=data/fusiontrader_slim.db bash scripts/run_tests.sh -q
339 passed, 117 warnings in 31.83s
```
**339 passed** = 285 基线（零回退）+ 48（DS-DEV-008 L2）+ **6（DS-DEV-009 bridge）**。

---

## 五、零越权自证（`data/ds-dev009/verify_zero_write.json`，V1~V5 全 PASS）

| 项 | 判定 | 要点 |
|---|---|---|
| V1 R4 接线 | ✅ | grep 证据非空（2 处 `from src.indicators`）+ bridge 零指标公式 + bridge 确调 compute_all |
| V2 bar/等价 | ✅ | 替换测试 + 逐因子等价测试（rtol=1e-9） |
| V3 降级/残缺 | ✅ | 降级三态透传测试 + 残缺 bar 拒绝测试 |
| V4 零越权 | ✅ | SQL 写 0 命中；bridge 无 db/net/config；N-1 措辞校正；indicators md5 快照 |
| V5 测试 | ✅ | 339 passed（285 不回退 + 6 新增） |

**indicators 未改佐证**（md5 快照，供复核比对）：
`__init__.py 18907718d365` / `contract.py e57097b735c5` / `custom_eval.py e997212e6529` / `flow.py 911c3eed3f03` / `fundamental.py 4d853f228ca9` / `sentiment.py dee3464eadea` / `technical.py 854b3b713106`

---

## 六、口径偏差与边界（如实登记）

1. **仅 L1+L3 可得**：现状实时侧只有 L1 报价 + L3 一档盘口；L2 分时由并行单 DS-DEV-008 处理（本单不依赖 L2）。不宣称"实时指标已上线可用"超出此范围。
2. **不写库**：实时 bar **不落库**（派单 §2.4 明确边界；`store_sys_realtime.db` 归档另单 DS-AR-030）。历史 df 由调用方传入，本层无副作用。
3. **指标定义零改动**：`src/indicators/` 7 文件 md5 未变（含 0.1%/0.5%/0.7/Bonferroni 等阈值一字不动）。
4. **未判 gate/未触样本外**：gate1 未放行状态不变。
5. **桥接层 `prev_close` 未参与计算**：`StockQuote.prev_close` 仅作参考，bar 的 `close` 用实时 `price`（当日"当前收盘"）；`prev_close` 与历史末行 close 的衔接由 `compute_all` 内部 `pct_change` 等处理（与盘后同口径）。

---

## 七、产物清单

| 路径 | 说明 |
|---|---|
| `src/data/realtime/indicators_bridge.py` | **新增** 桥接层（拼 bar + 调统一入口，零公式） |
| `src/data/realtime/__init__.py` | **更新** N-1 措辞校正 docstring + 导出 bridge |
| `tests/test_ds_dev009_bridge.py` | **新增** 6 用例（含逐因子等价） |
| `data/ds-dev009/verify_zero_write.py` / `.json` | 零越权取证 |

---

## 八、交回

按 R11，**独立复核由真独立测试/质量会话执行**，本会话未代写任何复核报告。请守门人粗评 → 派测试/质量真独立会话附随复核，报告未到账不结案（派单 §四）。

**建议复核重点**：①逐因子等价测试的 df 构造是否覆盖足够历史（当前 10 天 + 当日，MA60/rolling60 会有大量 NaN，已用 `dropna` 后长度比对 + skip 处理）；②N-1 措辞校正是否需回改 DS-DEV-007 交付件历史表述（本单按 R7 追加不删原文原则，只在新 docstring 校正，未回改旧交付件）。