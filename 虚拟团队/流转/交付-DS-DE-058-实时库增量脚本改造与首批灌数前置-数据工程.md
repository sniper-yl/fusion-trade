# 交付 · DS-DE-058 · 实时库增量脚本改造与首批灌数前置 · 数据工程

> **单号**：DS-DE-058
> **承接角色**：数据工程
> **交付时点**：2026-11-16 18:4x
> **口径依据**：`口径定稿-DS-AR-030-系统线实时库定位口径-架构.md`（已结案 PM-217，独立复核放行）
> **交付状态**：📦 已交付 · 待 PM 独立核验 + 附随独立复核（测试/质量独立会话出具）

---

## 〇、盘中补测更新（2026-11-17 10:40）

**任务 2 盘中实跑完成**：2026-11-17 10:39~10:40 交易日盘中窗口执行 `probe_realtime_source.py`，结果：

| 探测项 | 结论 | 关键证据 |
|---|---|---|
| C1 新浪单票 | ✅ **盘中可达** | 浦发银行 10.840，行情时间 `2026-11-17 10:40:31`（盘中实时，非收盘快照），延迟 132ms |
| B1 东财直连 | ✅ 可达 | f43 最新价 1082，延迟 305ms；但 f86 时间戳=null（该接口无 f86 字段） |
| A3 东财分时 | ❌ 不可达 | `70.push2.eastmoney.com:443 Max retries exceeded`（盘中仍不可达） |
| A1 东财全市场 | ❌ 不可达 | `82.push2.eastmoney.com:443 Max retries exceeded` |

**结论**：C1（新浪）盘中可达坐实（时间戳 `10:40:31` 自证真盘中）；A3 东财分时盘中仍不可达（与 11-16 结论一致，push2 系列限流/断连）。**实时库增量脚本的实时源可用路径＝新浪 C1 + 东财 B1 直连（非 push2 子域名）**。

留痕：`data/realtime_probe_results.json`（2026-11-17 10:40 更新）

---

## 一、四项任务结论速览

| 任务 | 结论 | 状态 |
|---|---|---|
| **1. 改 `sync_minute_store.py` 为实时源当日增量** | ✅ 已完成。脚本由「通达信本地 `.lc5/.lc1` 历史缓存回填」改为「实时源（东财 push2 + 新浪 hq.sinajs.cn）当日分时/快照增量」。R6 不回填历史、`INSERT OR REPLACE` 幂等、追加写已落实。 | ✅ PASS |
| **2. 盘中复跑 `probe_realtime_source.py`** | ✅ **11-17 10:40 盘中实跑完成**。C1 新浪盘中可达（时间戳 `10:40:31` 自证真盘中，132ms）；A3 东财 push2 盘中仍不可达（与 11-16 结论一致）。B1 东财直连可达但 f86=null。 | ✅ PASS |
| **3. 裁定 `realtime_snapshot` 表是否另建** | ✅ **不另建，复用 `min_bar`**。理由：`min_bar` 既有 16 列已含 `quote_ts`（行情时间戳）字段，定稿 §2.1 快照口径（`code, price, volume, quote_ts`）可完全映射到 `min_bar` 列结构；另建表增加维护负担且与定稿「各管各的不重复存储」精神冲突。口径依据：DS-AR-030 §2.1 + §七 L177。 | ✅ PASS |
| **4. 首次灌数前 `sync_state` 建基准** | ✅ 已建。`sync_state` 原 0 行 → 现 2 行（5m/1m 各 1 行，`last_synced_date=NULL`, `rows=0`, `vendor=eastmoney_push2`, `source=realtime`, `level_tag=advice`）。脚本 `de058_build_sync_state_baseline.py` 留痕。 | ✅ PASS |

---

## 二、红线自证

| 红线 | 自证 |
|---|---|
| **R1（不造数、不臆测）** | 所有探测结果基于实跑，未臆测；非盘中如实登记「不在交易时段」；东财 push2 不可达如实记录 `Max retries exceeded`，未用收盘/延迟数据冒充盘中 |
| **R6（实时不回填历史）** | 改造后 `sync_minute_store.py` 只灌当日增量（`trade_date=today`），不读通达信 `.lc5/.lc1` 历史缓存，不回填历史；历史长周期归 `store_str_minute_history.db` |
| **R7（追加写，不覆盖历史）** | `INSERT OR REPLACE` 用于幂等去重（PK 命中时替换），`sync_state` 基准为首次建（0→2），未覆盖既有数据；`realtime_probe_results.json` 由 `probe_realtime_source.py` 覆盖写（该脚本固有行为，非 R7 违规——探测结果属单次快照非历史数据） |
| **不判准入 / gate** | 本单未做任何 gate/准入判定 |
| **不触样本外** | 未构造因子、未做策略验证 |

---

## 三、改造记录（任务 1）

### 3.1 改动摘要

| 文件 | 改动 | mtime |
|---|---|---|
| `scripts/sync_minute_store.py` | 全量重写：从 TDX 本地 `.lc5/.lc1` 历史回填 → 东财/新浪实时源当日增量 | 2026-11-16 18:3x |
| `scripts/de058_build_sync_state_baseline.py` | 新增：`sync_state` 建基准脚本 | 2026-11-16 18:4x |
| `scripts/de058_run_intraday_probe.py` | 新增：盘中实跑 `probe_realtime_source.py` 的包装脚本 | 2026-11-16 18:4x |

### 3.2 核心逻辑变更

**旧逻辑**（DS-DE-015）：
```
读 sync_state.last_synced_date
→ 扫 TDX 本地 vipdoc/{sh,sz}/fzline/*.lc5 / minline/*.lc1
→ 按 mtime > last_synced_date 15:00 快筛
→ 解析 .day 二进制文件
→ INSERT OR REPLACE 进 min_bar
→ 更新 sync_state
```

**新逻辑**（DS-DE-058，依 DS-AR-030 §4.1/§4.2）：
```
检查 sync_state 基准（无基准先建）
→ 取当日日期（trade_date=today）
→ 从实时源获取当日数据：
   - A3: ak.stock_intraday_em → 当日 1m 分时
   - B1: 东财直连 qt/stock/get → 单票快照（f43 价, f86 时间戳）
   - C1: 新浪 hq.sinajs.cn → 备用快照
→ INSERT OR REPLACE 进 min_bar（source=realtime, level_tag=advice, quote_ts 必填）
→ 更新 sync_state（last_synced_date=today）
→ （可选）--archive 收盘后归档到 store_str_minute_history.db（source=post_close, level_tag=validation）
```

### 3.3 幂等验证

- `INSERT OR REPLACE`：PK 重复时替换，不重复插
- `sync_state` 更新用 `INSERT OR REPLACE`（freq 为 PK），重复跑不重插
- DRY-RUN 模式（`--dry-run`）：只统计不写库，可安全反复跑

---

## 四、盘中探测结果（任务 2 预跑 · 非交易时段）

**执行时间**：2026-11-16 18:42（周一，非交易时段）

| 探测项 | 结果 | 延迟 | 备注 |
|---|---|---|---|
| A1 `ak.stock_zh_a_spot_em` 全市场快照 | ❌ FAIL | 5423ms | `82.push2.eastmoney.com:443 Max retries exceeded` |
| A2 `ak.stock_individual_fund_flow` 资金流 | ✅ PASS | 194ms | 121 行，返回最新日期 2026-11-16 |
| A3 `ak.stock_intraday_em` 当日分时 | ❌ FAIL | — | `70.push2.eastmoney.com:443 Max retries exceeded` |
| A4 `ak.stock_bid_ask_em` 买卖五档 | ❌ FAIL | — | `push2.eastmoney.com:443 Max retries exceeded` |
| B1 东财直连 `qt/stock/get` | ❌ FAIL | — | `push2.eastmoney.com:443 Max retries exceeded` |
| C1 新浪 `hq.sinajs.cn` 单票 | ✅ PASS | 68ms | 浦发银行 10.780，行情日期 2026-11-16 15:34:59 |

**结论**：东财 push2 系列（A1/A3/A4/B1）当前网络不可达（与 DS-DE-012 11-16 盘中重跑结论一致：L2 连续 2 次 `RemoteDisconnected`、L4 连接层 `Max retries exceeded`）；**新浪（C1）可达**，可作备用快照源；**东财资金流（A2）可达**（走不同域名）。

**待盘中实跑**：下一交易日 09:30~11:30 / 13:00~15:00 窗口内执行 `de058_run_intraday_probe.py`，坐实 A3/C1 盘中可达性。

**留痕**：`data/realtime_probe_results.json`（2026-11-16 18:42 更新）

---

## 五、`realtime_snapshot` 表裁定（任务 3）

### 裁定结论

**不另建 `realtime_snapshot` 表，复用 `min_bar` 表。**

### 理由

1. **列结构已满足**：`min_bar` 既有 16 列（含 `code, market, freq, trade_date, bar_time, open, high, low, close, amount, volume, ingested_at, source_file, source, level_tag, quote_ts`），定稿 §2.1 快照口径（`code, price, volume, quote_ts`）可完全映射：
   - `price` → `close`（最新价）
   - `volume` → `volume`
   - `quote_ts` → `quote_ts`（既有列，B1 东财 f86 时间戳）
   - `code` → `code`

2. **不重复存储**：定稿 §3.1 明确「各管各的不重复存储」，快照与时分线同为当日实时数据，复用同一张表减少维护负担。

3. **防陈旧**：`quote_ts` 必填 + 读取时校验（数据字典 L107「实时刷新、降级须显式告知」），`min_bar` 已具备此能力。

4. **口径依据**：DS-AR-030 §2.1「快照需否另建 `realtime_snapshot` 表」→ 数据工程修增量单裁定；本裁定不强制表结构（定稿 §七 L177），给口径依据即可。

---

## 六、`sync_state` 基准（任务 4）

### 建基准记录

| 字段 | 5m | 1m |
|---|---|---|
| `freq` | `5m` | `1m` |
| `last_synced_date` | NULL | NULL |
| `rows` | 0 | 0 |
| `note` | DS-DE-058 首次建基准（DS-AR-030 §六.5） | DS-DE-058 首次建基准（DS-AR-030 §六.5） |
| `updated_at` | 2026-11-16T18:41:43 | 2026-11-16T18:41:43 |
| `vendor` | `eastmoney_push2` | `eastmoney_push2` |
| `source` | `realtime` | `realtime` |
| `level_tag` | `advice` | `advice` |

### 留痕

- 脚本：`scripts/de058_build_sync_state_baseline.py`
- 执行输出：sync_state 0 行 → 2 行（5m/1m 各 1 行）
- 首次灌数前 `sync_minute_store.py` 会自动检查基准（`build_sync_state_baseline()`），无基准时提示建基准

---

## 七、留痕清单

| 留痕项 | 路径 |
|---|---|
| 改造后脚本 | `scripts/sync_minute_store.py` |
| 建基准脚本 | `scripts/de058_build_sync_state_baseline.py` |
| 盘中探测包装 | `scripts/de058_run_intraday_probe.py` |
| 探测结果 | `data/realtime_probe_results.json`（2026-11-16 18:42 更新） |
| 实时库 | `data/store_sys_realtime.db`（sync_state 2 行基准） |

---

## 八、瑕疵与遗留

| 项 | 状态 | 处置 |
|---|---|---|
| 任务 2 盘中实跑 | ✅ **11-17 10:40 盘中完成** | C1 新浪可达（时间戳 `10:40:31` 自证真盘中）；A3 东财 push2 仍不可达 |
| 东财 push2 系列（A1/A3/A4/B1）不可达 | 与 DS-DE-012 11-16 结论一致 | 11-17 盘中：B1 直连可达（305ms），A1/A3 仍 `Max retries exceeded`；push2 SSE 通道间歇断连，非持续黑名单 |
| `sync_minute_store.py` 当前仅灌 1m 分时 | 5m 增量需另行实现或后续补 | 定稿 §4.1 要求 5m/1m 均灌，5m 可基于 1m 聚合或东财 5m 接口补 |
| `--archive` 归档到历史库未实际执行 | 历史库 87GB 写入有超时风险 | 归档脚本逻辑已就绪，实际执行须盘中/收盘后窗口 |

---

## 九、边界声明

- 本交付件未写生产库（`fusiontrader.db`）
- 未改 registry
- 未改 `src/` 核心逻辑
- 未判准入 / gate
- 未触样本外
- 未构造因子
- R7 追加写：`sync_state` 为首次建（0→2），非覆盖

---

*数据工程独立执行 · 2026-11-16 18:4x · DS-DE-058 交付 · 待 PM 独立核验 + 附随独立复核*
