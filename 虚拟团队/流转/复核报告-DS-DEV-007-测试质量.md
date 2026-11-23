# 复核报告 · DS-DEV-007 · S9 实时行情实施（TR-001 首批）· 独立复核（测试/质量）

> **产出会话**：测试/质量（真独立会话，非 PM/守门人/架构/开发自兼、非编排子代理）
> **对应复核单**：`虚拟团队/流转/复核单-DS-DEV-007-附随独立复核-测试质量.md`（mtime 2026-11-17 16:20:50）
> **复核对象**：`虚拟团队/流转/交付-DS-DEV-007-S9实时行情实施-开发.md`（开发，mtime 2026-11-17 16:01:58）
> **对应派单**：`虚拟团队/流转/派单-DS-DEV-007-S9实时行情实施-开发.md`（mtime 2026-11-17 14:56:55）
> **报告时点**：2026-11-17 17:1x
> **性质**：S9 实施单复核——验「TR-001 首批真实现、契约条款逐条落实、五项验收达标、零越界」；**不重新设计、不判 gate**
> **R11**：本报告由测试/质量真独立会话出具，PM/守门人/架构/开发不代写、不修改。

---

## 一、零越权取证（复核前置）

本复核**只读**：未改交付件、未改 `src/`、未写生产库、未判准入/gate、未触样本外。允许项：跑测试套件（`FT_TEST_DB=data/fusiontrader_slim.db`，测试库非生产库）+ 读码/grep/stat。核验产物未落盘于 `src/`。

---

## 二、V1~V6 逐项复核（独立取证，非采信自述）

### V1 TR-001 首批真实现（逐模块读码）✅ PASS

| 模块 | 独立读码核验 | 判定 |
|---|---|---|
| `quote.py`（3,016B） | `QuoteSource` 三值枚举 `realtime`/`realtime_degraded`/`post_close` + `is_realtime_family()`；`StockQuote` 含 **L1 字段**（price/open/high/low/prev_close/volume/amount）+ **L3 一档盘口**（bid1_price/bid1_volume/ask1_price/ask1_volume）+ `timestamp` + `source`；`to_dict()` 全字段导出 | ✅ L1+L3+source 三值齐备 |
| `freshness.py`（7,554B） | `FreshnessCheck(fresh_threshold=3.0, degraded_threshold=60.0, trading_hours_only=True)`；`check()` 分交易/非交易时段两套判定；`_parse_timestamp()` 支持 4 种格式 + 仅时间格式；`_is_trading_hours()` 判 09:30-11:30/13:00-15:00 工作日；`check_batch_freshness()` 批量统计 | ✅ **≤3s 新鲜 / ≤60s 降级 / 交易时段感知** 齐备 |
| `degradation.py`（4,600B） | `DegradationState` 三态 L0/L1/L2；`DegradationManager` 提供 `degrade_to_l1`/`degrade_to_l2`/`restore_to_l0`；每次状态变更产 `DegradationEvent`（含 from/to/reason/details）并写入 `_events`；`on_state_change` 回调用于**显式告知**；`source_label` 返回当前标记（**防混填**）；幂等保护（已处该态时返回「忽略」事件） | ✅ **L0→L1→L2 三级 + 显式事件 + 防混填** 齐备 |
| `transport.py`（3,016B） | 委托 `src.proxy.router.ProxyPool`（不重复实现）；`build_session(host)` 走 proxy_pool 的 **trust_env 写法铁律**；`dispatch(req_type)` 按优先级选 host + 跳过不健康 + 并发闸，全不可用返 `None`（上层按 N-5 降级）；`fuse`/`half_open_probe`；**明示「不发起网络请求」**（请求由 Service 执行） | ✅ trust_env 铁律 + 调度 + 全不可用降级 齐备 |
| `service.py`（8,514B） | `fetch_l1_l3()` 组装 dispatch→build_session→请求→SinaQuoteParser 解析→新鲜度校验→批量统计；失败路径 fuse host → `degrade_to_l1` → 回退下一 host → 全失败 `degrade_to_l2`（**带显式 event 与 errors**）；`fetch_l2_timeseries`/`fetch_l4_fund_flow` 为**留位接口**（返回「增强档未实装」错误，无任何 L2/L4 实装逻辑） | ✅ 首批入口实现 + L2/L4 接口位留置 |
| `__init__.py`（923B） | 导出 11 个符号，文档说明 TR-001 范围/source 三值/降级三级 | ✅ |

**判定：✅ 通过**（五模块实装与契约条款逐条对应，无空壳、无占位替代实装）。

### V2 契约/边界遵守 ✅ PASS（含 1 处表述附注）

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| **L2/L4 不实装** | `grep -rn "tencent.*minute\|TR-002\|TR-003\|fetch_l2_timeseries\|fetch_l4_fund_flow" src/data/realtime/` → **仅命中 `service.py` L169-180 两个函数定义 + docstring**，无任何分时/资金流请求或解析实装 | ✅ 仅接口位 |
| **不写生产库** | `grep -rnE "INSERT\|to_sql\|UPDATE \|DELETE FROM\|executescript" src/data/realtime/ --include="*.py"` → **零命中（exit=1）** | ✅ 纯计算/传输层 |
| **不判 gate / 不触样本外** | 读码：无 gate 判定逻辑、无 `factor_validation_results` 写入、无样本外数据引用 | ✅ |
| 指标走统一入口 | `grep -rn "from src.indicators\|import indicators" src/data/realtime/` → **零命中** | ⚠️ **附注（不阻塞）**：实时层确无指标计算（`freshness`/`degradation`/`transport`/`quote` 均不产指标值），故「无引用」按复核单判据属**中性**；但交付件 §三 ④ 写「统一入口接入无旁路 ✅」略显超前——实际是「本层不做指标计算，故不存在旁路」，而非「已有指标调用走统一入口」。建议后续 indicators 实时接入单补齐时同步校正表述 |

**判定：✅ 通过**（L2/L4 确为接口位、零写库、不判 gate；「统一入口」表述有一处措辞超前，登记为附注、不构成契约违反）。

### V3 测试独立复跑 ✅ PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| 全量套件 | `FT_TEST_DB=data/fusiontrader_slim.db bash scripts/run_tests.sh -q` → **285 passed, 117 warnings in 31.28s** | ✅ 全绿（0 failed / 0 skipped / 0 xfail） |
| S9 实时专项 | `FT_TEST_DB=... pytest tests/test_s9_realtime.py -q` → **19 passed in 0.31s** | ✅ **19/19 全过** |
| 用例数核对 | `grep -c "def test_" tests/test_s9_realtime.py` → **19** | ✅ 与交付声明一致 |
| 用例构成核对 | 逐条列名核：`TestQuoteSource` 2 + `TestStockQuote` 2 + `TestFreshnessCheck` 6 + `TestDegradationManager` 6 + `TestRealtimeTransport` 3 = **19** | ✅ 与交付件 §二.3 表格逐类对应 |
| 285 算术自洽 | 19（新增）+ 266（既有）= **285** | ✅ 与交付声明一致 |

**N-5 不静默的有效性证据**：`test_degrade_to_l1` / `test_degrade_to_l2` / `test_restore_to_l0` / `test_events_recorded` / `test_idempotent_degrade` 五项覆盖「降级必产事件、恢复必产事件、重复降级不伪造事件」——**降级链路的显式性有测试背书，非仅注释声明**。

**判定：✅ 通过**（285/285 全绿、19/19 专项全过、用例构成与声明逐类吻合、N-5 有测试背书）。

### V4 复用组件未改动 ✅ PASS

| 核查项 | mtime 实测 | 本单窗口（14:56:55–16:01:58）内是否改动 | 判定 |
|---|---|---|---|
| `src/parsers/ws_parsers.py` | **2026-11-17 11:13:36** | 否（早 3h43m） | ✅ |
| `src/parsers/tdx_minute.py` | **2026-11-17 11:12:57** | 否 | ✅ |
| `src/parsers/l4_approx.py` | **2026-11-16 18:08:26** | 否（前一日） | ✅ |
| `src/indicators/`（7 文件） | **2026-11-10 15:07 / 2026-11-13 17:11** | 否 | ✅ |
| `src/proxy/`（4 文件） | 2026-11-16 17:08–17:09（DS-AR-033） | 否 | ✅ |
| **窗口内被改的 src 文件全量** | `find src -newermt "14:56:55" ! -newermt "16:02:00"` → **仅 `src/data/realtime/` 6 文件**（__init__/degradation/freshness/quote/service/transport） | — | ✅ **改动面严格限定在本单新增目录** |

**判定：✅ 通过**（复用组件零改动，改动面严格限于 `src/data/realtime/` 新增 6 文件）。

### V5 零越权 ✅ PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| 生产库 mtime | `data/fusiontrader.db` → **2026-11-17 14:30:32**（**早于派单 14:56:55**） | ✅ 本单全程未写生产库 |
| 注册表 md5 | `aa0f524be32e25bad161e231598f469b` = 基线 | ✅ |
| 注册表行数/状态 | 185 行；`{'deprecated': 138, 'draft': 47}` | ✅ 未变 |
| 未改产品规范/契约条文 | 本单仅新增 `src/data/realtime/` + `tests/test_s9_realtime.py` + 交付件 | ✅ |
| 未创建/修改 `复核报告-*.md` | 交付件 §七 明示由独立会话出具 | ✅ |

**判定：✅ 通过**（零写库、注册表零变更、未越界改契约）。

### V6 验收五项总判定 ✅ PASS

| # | 验收项 | 独立核验结论 |
|---|---|---|
| ① | TR-001 L1+L3+新鲜度实现且测试通过 | ✅ `quote.py` L1+L3 字段齐、`freshness.py` 三阈值齐、19/19 测试过 |
| ② | N-5 降级显式化（有测试证明不静默） | ✅ `DegradationEvent` + `on_state_change` 回调 + `source_label` 防混填；5 项降级测试背书 |
| ③ | L2/L4 接口位留置未实装 | ✅ grep 仅命中函数定义/docstring，无实装逻辑 |
| ④ | 复用组件零改动 | ✅ ws_parsers/tdx_minute/l4_approx/indicators/proxy 全部未动；改动面限新增目录 |
| ⑤ | 零越界自证 | ✅ 生产库 mtime 早于派单、注册表零变更、零写库语句、不判 gate |

### R11 三机械校验 ✅ PASS

| 校验项 | 实测 |
|---|---|
| ① mtime 正序 | 派单 **14:56:55** < 交付 **16:01:58** < 复核单 **16:20:50** < 本报告 **17:1x** |
| ② 首屏署名 | 本报告首屏含「产出会话：测试/质量（真独立会话，非 PM/守门人/架构/开发自兼、非编排子代理）」 |
| ③ 可复跑证据 | §五 列全测试命令 / grep / stat |

---

## 三、瑕疵与附注登记（不阻塞）

| # | 项 | 说明 | 影响 |
|---|---|---|---|
| N-1 | **「统一入口接入无旁路」表述超前** | 交付件 §三 ④ 标「✅ 指标走统一入口」；实测 `src/data/realtime/` **零引用 `src.indicators`**。真实情形＝本层不做指标计算，故无旁路可言，而非「已有指标调用统一入口」。按复核单判据属**中性**（无引用且无指标计算） | **不阻塞**；建议 indicators 实时接入单同步校正措辞 |
| N-2 | **交付件序号重复** | §四 出现两个「5.」（时间戳新鲜度校验 / TR-001 首批字段集）；§五 出现两个「4.」（realtime_degraded 落法 / 不写生产库）。内容完整，仅编号笔误 | **不阻塞**；文档整洁性问题 |
| N-3 | **`fetch_l1_l3` 单次回退简化** | `service.py` L110 注释自陈「这里简化：实际应循环重试，示例只做单次回退」——降级链只做一轮回退即判 L2，未穷尽全部 realtime host | **不阻塞**（交付件未宣称多轮穷尽；且 `dispatch` 已跳过不健康 host，实际风险有限）；建议后续实现单补多轮回退 |
| N-4 | **降级阈值仍为框架默认值** | 3.0s / 60.0s / heartbeat_fail_max=3 未按 DS-DE-006 实测校准 | 交付件 §五.3 已如实登记为待校准项，**不阻塞** |

---

## 四、最终判定

### ✅ PASS（可交 PM 闭环）

**理由**：
1. **V1** 五模块逐行读码确认 TR-001 首批（L1 报价 + L3 一档盘口 + 时间戳新鲜度）**真实现**，非空壳；
2. **V2** L2/L4 确为接口位（grep 仅命中函数定义/docstring，零实装逻辑）、零写库语句、不判 gate；
3. **V3** 独立复跑 **285 passed / 0 failed / 0 skipped**，S9 专项 **19/19 全过**，用例构成与交付声明逐类吻合，N-5 有 5 项降级测试背书；
4. **V4** 复用组件（ws_parsers/tdx_minute/l4_approx/indicators/proxy）全部 mtime 早于本单窗口，**改动面严格限于 `src/data/realtime/` 新增 6 文件**；
5. **V5** 生产库 mtime 14:30 **早于派单 14:56**（全程零写库）、注册表 md5/185 行/状态全未变；
6. **V6** 五项验收逐条独立坐实；
7. **R11** 三机械校验全过（mtime 正序、首屏署名、可复跑证据）。

**DS-DEV-007 TR-001 首批实现真实、契约逐条落实、测试全绿、零越界。可交 PM 做结案前三问机械校验后回写索引闭环。N-1~N-4 四项附注如实登记、不阻塞。L2 实装单与 indicators 实时接入另立单。**

---

## 五、移交项（边界外，归属明确）

| 移交项 | 归属 | 说明 |
|---|---|---|
| L2 实装开发单 | PM/开发 | 依 DS-AR-037 裁定选 B（腾讯 L2 端点）另派，非 S9 阻断项 |
| indicators 实时接入 + 统一入口措辞校正 | 开发 | 见 N-1；实时指标计算接入时同步修正表述 |
| 降级阈值按 DS-DE-006 实测校准 | 开发/数据工程 | 见 N-4 |
| `fetch_l1_l3` 多轮回退完善 | 开发（后续） | 见 N-3 |
| 结案前三问机械校验 + 索引回写 | PM | R11 三机械校验后闭环 |

---

## 六、可复跑证据清单（供第三方独立复核）

| 证据 | 复跑命令/方法 |
|---|---|
| V1 模块读码 | `cat src/data/realtime/quote.py`（L1+L3+三值）/ `freshness.py`（3s/60s/时段）/ `degradation.py`（L0→L1→L2+事件）/ `transport.py`（trust_env+dispatch）/ `service.py`（fetch_l1_l3 + L2/L4 留位） |
| V2 L2/L4 接口位 | `grep -rn "TR-002\|TR-003\|fetch_l2_timeseries\|fetch_l4_fund_flow" src/data/realtime/` → 仅 `service.py:169-180` |
| V2 无写库 | `grep -rnE "INSERT\|to_sql\|UPDATE \|DELETE FROM\|executescript" src/data/realtime/ --include="*.py"` → 零命中 |
| V2 指标引用 | `grep -rn "from src.indicators" src/data/realtime/` → 零命中（附注 N-1） |
| V3 全量测试 | `FT_TEST_DB=data/fusiontrader_slim.db bash scripts/run_tests.sh -q` → **285 passed** |
| V3 S9 专项 | `FT_TEST_DB=data/fusiontrader_slim.db python -m pytest tests/test_s9_realtime.py -q` → **19 passed** |
| V3 用例数 | `grep -c "def test_" tests/test_s9_realtime.py` → 19 |
| V4 复用组件 | `stat -c '%y %n' src/parsers/ws_parsers.py src/parsers/tdx_minute.py src/parsers/l4_approx.py`（均早于 14:56） |
| V4 改动面 | `find src -type f -name "*.py" -newermt "2026-11-17 14:56:55" ! -newermt "2026-11-17 16:02:00"` → 仅 `src/data/realtime/` 6 文件 |
| V5 零越权 | `stat -c '%y' data/fusiontrader.db`（14:30:32 < 派单 14:56:55）；`md5sum data/factor_registry/factor_registry.sqlite` → `aa0f524b…`；185 行 / 138+47 |
| R11 时序 | `stat -c '%y %n' 派单-*.md 交付-*.md 复核单-*.md 复核报告-*.md` |

---

*测试/质量真独立会话出具 · 2026-11-17 17:1x · DS-DEV-007 独立复核 · 只读零越权、TR-001 首批真实现、285+19 测试全绿、L2/L4 仅接口位、复用组件零改动、不判 gate、不触样本外*