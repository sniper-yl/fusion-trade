# 派单：DS-DEV-009 · `src/indicators/` 接入实时流（S9 全链路）+ N-1 措辞校正（开发）

> **单号**：DS-DEV-009（系统线开发段，前最大 DS-DEV-008，落盘前 `grep -c "DS-DEV-009"`=0 未占用）
> **索引**：#210
> **台账回合**：PM-274
> **承接角色**：开发
> **派发时间**：2026-11-17 17:1x
> **触发**：用户 2026-11-17 17:15 指令「L2 实装开发单和 indicators 实时接入（含 N-1 措辞校正）可以派单了」。
> **📌 提示词见会话正文，本文件只留占位注记；承接角色按会话正文提示词执行**
> **状态**：🆕 **已派发生效·在途**（与 DS-DEV-008 L2 实装并行、互不依赖——本单只用 L1+L3，不依赖 L2）

---

## 一、依据

| 依据 | 内容 |
|---|---|
| `复核报告-DS-DEV-007-测试质量.md` §三 **N-1** | 交付件标「指标走统一入口 ✅」**表述超前**——实测 `src/data/realtime/` 零引用 `src.indicators`；真实情形＝该层不做指标计算故无旁路，而非已接入 |
| `src/indicators/__init__.py` | `compute_all(df, *, freq="daily")` 统一入口；`freq` 仅元信息标记、不参与计算、不触发重采样（**纯计算层**：无副作用、不读写库、不读配置、不发网络请求） |
| `src/factors/pipeline.py` L32 | `compute_factors(df)` ＝薄调用 `indicators.compute_all(df)`（R4 单点已建立） |
| `src/data/realtime/service.py` | `RealtimeService.fetch_l1_l3()` → `FetchResult(quotes, freshness, degradation_event, errors, latency_ms)`；`StockQuote` 含 price/open/high/low/prev_close/volume/amount/bid1/ask1/timestamp/source |
| DS-AR-005 §2.2 | 降级铁律 N-5：三态标记 `realtime`/`realtime_degraded`/`post_close` 不得混填 |

---

## 二、任务范围

### 2.1 新增桥接层（不改 `src/indicators/` 指标定义本身）
新建 `src/data/realtime/indicators_bridge.py`（或同级命名，开发可定，须说明理由）：
1. **输入**：`FetchResult`（实时行情）+ 该票日线历史 DataFrame（由调用方传入，本层**不读库**，保持无副作用）、`code`
2. **构当日 bar**：用 `StockQuote` 的 open/high/low/price/volume/amount 拼出「当日未收盘 bar」，追加到历史 df 末行（若历史 df 已含当日行则**替换**该行，不得重复追加——须有测试覆盖）
3. **调用统一入口**：`src.indicators.compute_all(df, freq="daily")` —— **严禁在本层重写任何指标公式**（R4 单点）；返回结构与 `pipeline.compute_factors` 一致（因子字典, SG-002 状态）
4. **降级透传**：输出结果须带 `source` 与 `degradation_event`，使调用方可判断「这组指标是实时算的、降级算的、还是盘后算的」（N-5，不得静默）
5. **宁可不算，不得错算**：`StockQuote` 关键字段缺失/为 0（如 price=0、volume=0 而历史有量）→ **抛明确异常或返回带原因的 `None`**，不得用残缺 bar 硬算（R1 不造数）

### 2.2 N-1 措辞校正（本次必须一并完成）
- 在校正处（`src/data/realtime/__init__.py` docstring 与/或交付件对应段）**明确写出**：接入前 `src/data/realtime/` 不做指标计算、故无旁路；接入后由 `indicators_bridge` 调用 `src.indicators` 统一入口；`src/indicators/` 仍为指标定义唯一权威（R4/R5）
- **禁止**措辞「已接入统一入口」在未真实引用前出现（本次须有 `grep -rn "from src.indicators\|import src.indicators" src/data/realtime/` 非空证据）

### 2.3 测试（新增，不得回退既有 285 项）
至少覆盖：
1. 正常路径：历史 df + 实时 quote → 因子字典非空、键集与 `compute_all(df_daily_only)` 一致；
2. **当日行替换而非重复追加**（历史已含当日）；
3. 降级透传：`source=realtime_degraded`/`post_close` 时输出可区分；
4. 残缺 bar 拒绝计算（price=0 / volume=0 且历史有量）；
5. 与 `pipeline.compute_factors(同一 df)` 数值**逐因子等价**（防桥接引入口径漂移 R5）。

### 2.4 不做（明确边界）
- 不实现 L2 分时（归 DS-DEV-008）；
- 不写库、不落 `store_sys_realtime.db`（该库现为空壳 24KB/min_bar 0 行，且 `DS-AR-030` 已定「该存当日实时分时」，归档另单）；
- 不改 `src/indicators/` 内指标公式与阈值（0.1%/0.5%/0.7/Bonferroni 等一字不动）。

---

## 三、边界（红线，违一条即打回）

- 不写生产库/不写任何库、不改 registry/数据字典、不改产品规范/契约条文；
- 不判准入/gate、不触样本外（gate1 未放行状态不变）；
- 不创建/修改任何 `复核报告-*.md`（R11）；
- `src/indicators/` 指标定义**只读不改**（R4 单点，任何改动须另立架构裁定单）；
- 不得声称「实时指标已上线可用」超出实测范围（现状：仅 L1+L3 可得，L2 由并行单处理）。

---

## 四、交付与验收

交付件 `交付-DS-DEV-009-indicators接入实时流-开发.md` + 代码 + 测试。验收五项：
1. `src/data/realtime/` 确引用 `src.indicators.compute_all`（grep 证据非空）；
2. 当日 bar 拼接/替换逻辑正确（有测试）、数值与 `pipeline.compute_factors` 逐因子等价；
3. 降级三态透传可区分、残缺 bar 拒绝计算；
4. N-1 措辞已校正（文内不再出现"已接入"的虚假表述）；
5. 测试全绿（既有 285 项不回退 + 新增用例）、零越界自证。

交付后 PM 粗评 + 派测试/质量真独立会话附随复核，报告未到账不结案。

**依据链**：`复核报告-DS-DEV-007-测试质量.md` §三 N-1；`src/indicators/__init__.py`；`src/factors/pipeline.py` L32；`src/data/realtime/{quote,service}.py`；DS-AR-005 §2.2（N-5）；DS-AR-030（实时库存当日实时分时口径）；`01-红线与约束.md` R1/R4/R5/R11；`流转/台账回合编号规则.md`（唯一权威）。