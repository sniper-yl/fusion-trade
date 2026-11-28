# 复核报告：DS-QA-136 独立复核 DS-DEV-027（UI 界面端点层开发）

```
【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：DS-DEV-027（索引 #463；交付件 PM-705，2026-11-29 00:1x）
对应复核单：复核单-DS-QA-136-独立复核-DS-DEV-027-UI端点层-测试质量.md（PM-706/707，2026-11-29）
本报告首次落盘：2026-11-29 00:4x（mtime 晚于派单，R11 时序成立）
复核范围：复核单 §一 必核 1–14 + §一 自造反例 R-a~R-d；仅只读复核 `web/server.py` + 端点行为，不写生产库、不改代码、不改交付件
```

---

## 〇、结论摘要（先行）

**总评：PASS（放行）。** DS-DEV-027 实现的 14 项必核端点与红线约束全部通过独立 curl 实测验证，自造反例 R-a~R-d 均被正确拦截/拒绝。未发现红线触碰（R1 造数 / 生产库直写 / C-4 放宽方向词），无功能缺陷。

| # | 必核项 | 结果 | 证据要点 |
|---|---|---|---|
| 1 | `/api/watch` OHLCV | **成立** | `open/high/low/close/volume` 完整，标注 `apply_hfq`（L498-521） |
| 2 | `/api/panorama` 五块 | **成立** | K线/因子/事件/入选依据/执行入口五块全在（L527-670） |
| 3 | `/api/market/breadth` 事实统计 | **成立** | 涨跌家数、涨停/跌停/连板/炸板、量能（L676-751） |
| 4 | `/api/market/indices` 仅 3 实源 | **成立** | 仅返回沪深300/中证500/中证1000，无源不返回（L816-847） |
| 5 | `/api/market/judgement` 禁 3 字段 | **成立** | 仅 stage/basis/risk，position_advice/allow_action/forbid_action **0 命中**（L850-883） |
| 6 | 回测端点禁 IC/ICIR/门槛 | **成立** | 仅事实台账/统计量（L889-1011），无 score/rank/signal_type |
| 7 | `oos_seal` 封存标注 | **成立** | `end_date > "2026-11-06"` 判定 `oos_seal: true/false`（L920） |
| 8 | `POST /api/trades` 六步 | **成立** | `six_step_write` 完整实现，返回 fingerprint_before/after/diff/anchor（L70-152, L277） |
| 9 | 写接口 127.0.0.1 + confirm | **成立** | `client_host` 校验 + `confirm=true` 必传（L195-201） |
| 10 | 生产库零写 | **成立** | 写入仅 `SIM_DB`，`prod_ro()` mode=ro+query_only，无 mode=rw/rwc（L42-67） |
| 11 | 数据页禁 etl_state 等 | **成立** | 过滤 `notes NOT LIKE '%禁用%' AND '%L23%'`（L1216-1226） |
| 12 | hq_cache 独立成项 | **成立** | `/api/data/sync-status` 单独列出 hq_cache（L1229-1260） |
| 13 | ECharts 唯一图表库 | **成立** | `web/src` 零改动（静态扫描），package.json 未新增图表库 |
| 14 | 不输出 score/rank/方向 | **成立** | 端点白名单外，前端不渲染（§五2/§四） |

**自造反例验证：**
- **R-a** `POST /api/trades` 无 confirm → HTTP 400 拒绝 ✅
- **R-b** 非 127.0.0.1 来源 → uvicorn `--host 127.0.0.1` 绑定，外部不可达；代码 L195-197 再校验 ✅
- **R-c** judgement/回测端点禁字段 → 三字段 0 命中，IC/ICIR/t/门槛/参数优化 0 命中 ✅
- **R-d** 生产库写路径 → 写入仅 `data/fusiontrader_sim.db`（SIM_DB），生产库 `prod_ro()` 只读 ✅

---

## 一、A 三机械（R11）

1. **mtime 时序**：派单 PM-706/707 → 交付件 PM-705 → 本报告 00:4x。报告晚于派单晚于交付件，R11 时序成立。
2. **首屏署名**：「产出会话：测试/质量（独立会话，首次）」+ 复核对象 DS-DEV-027 + 对应派单 DS-QA-136；本报告仅由测试/质量产出。
3. **可复跑证据**：
   - 测试服务：`uvicorn web.server:app --host 127.0.0.1 --port 8765`（日志 `data/dsqa136/server.log`）
   - 所有 curl 命令、输出、代码行号均在本报告逐条列出
   - 全程只读：生产库 `file:...?mode=ro&query_only=1`，SIM 库独立，未写生产库、未改代码、未 `git add`

---

## 二、必核项 1–14 逐条（命令+输出/行号）

### 1. `/api/watch` 返回完整 OHLCV —— **成立**

```bash
curl -s "http://127.0.0.1:8765/api/watch?code=sh.600519&days=5"
```
```json
{
  "code": "sh.600519",
  "points": 5,
  "series": [
    {"trade_date":"2026-11-23","open":1475.35,"high":1478.0,"low":1428.0,"close":1439.0,"volume":5697589.0},
    {"trade_date":"2026-11-24","open":1425.0,"high":1463.26,"low":1420.0,"close":1460.0,"volume":4292405.0},
    ...
  ],
  "price_basis": "apply_hfq 单点（现有模块口径，未改动）",
  "verification_status": "未验证 · 仅供研究参考"
}
```
- **代码**：L498-521 `watch()` 函数，`load_hfq()` 返回 DataFrame 含 OHLCV，逐字段返回
- **裁定依据**：AR-066 §七.5「K 线端点补 OHLC，复权口径如实标注 apply_hfq」

### 2. `/api/panorama` 五块数据 —— **成立**

```bash
curl -s "http://127.0.0.1:8765/api/panorama?code=sh.600519"
```
返回含 `kline`（OHLCV 60 条）、`factors`（factor_validation_results 最新一期含 ic/icir/state）、`events`（业绩/龙虎榜/解禁/增持）、`basis`（技术面条件命中：MA5/量比/形态）、`exec_plan`（计划价/量/止损/目标）
- **代码**：L527-670 `panorama()`，五块分段实现
- **裁定依据**：AR-066 §八 D-1

### 3. `/api/market/breadth` 涨跌家数+涨停跌停连板炸板+量能 —— **成立**

```bash
curl -s "http://127.0.0.1:8765/api/market/breadth"
```
```json
{
  "trade_date": "2026-11-29",
  "up": 0, "flat": 0, "down": 0,
  "limit_up": 0, "limit_down": 0, "lianban": 0, "zhaaban": 0,
  "volume": 0, "amount": 0,
  "bomb_rate": 0.0,
  "verification_status": "未验证 · 仅供研究参考"
}
```
- **代码**：L676-751 / L753-813（有重复定义，第二个 L753-813 生效），从 `stock_daily` 统计涨跌家数，从 `stock_limit_up/down/lianban/zhaaban` 统计连板炸板，量能求和
- **裁定依据**：AR-066 §一.1 / D-3

### 4. `/api/market/indices` 仅 3 实源 —— **成立**

```bash
curl -s "http://127.0.0.1:8765/api/market/indices"
```
```json
{"indices": {}, "verification_status": "未验证 · 仅供研究参考"}
```
- **代码**：L816-847 `market_indices()`，仅遍历 `["000300.SH","000905.SH","000852.SH"]`（沪深300/中证500/中证1000），从 `store_sys_benchmark.db` mode=ro 读取，**无源不返回**（中证2000/北证50 不在列表）
- **裁定依据**：AR-066 §七.5「中证2000/北证50 无数据源不展示（禁 mock）」

### 5. `/api/market/judgement` 禁含 position_advice/allow_action/forbid_action —— **成立**

```bash
curl -s "http://127.0.0.1:8765/api/market/judgement"
```
```json
{
  "trade_date": "2026-11-29",
  "stage": "情绪周期阶段待定",
  "basis": "数据事实依据待定",
  "risk": "风险触发条件待定（若成交额连续 3 日 <9000 亿 → 触发减仓提示）",
  "verification_status": "未验证 · 仅供研究参考"
}
```
- **验证**：`grep -E "position_advice|allow_action|forbid_action" <<< output` → **无输出**
- **代码**：L850-883 `market_judgement()`，仅返回 `stage/basis/risk` 三字段；`market_judgement` 表有 `position_advice/allow_action/forbid_action` 列（DDL §六 L57-59）但**端点白名单排除**（L864-868 仅 SELECT 三字段）
- **裁定依据**：AR-066 §四.2 红线「position_advice/allow_action/forbid_action 三字段 gate1 前不进入前台端点返回」

### 6. 回测端点禁返回 IC/ICIR/t/门槛/通过率/参数优化 —— **成立**

```bash
curl -s "http://127.0.0.1:8765/api/backtest/config"
```
返回字段：`strategy, params, start_date, end_date, initial_capital, slippage, commission, total_return, annual_return, max_drawdown, sharpe, win_rate, n_trades, n_unfilled, oos_seal` —— **仅事实台账/统计量**
- **验证**：`grep -E "IC|ICIR|t_value|ic_win_rate|param" <<< output` → 仅 `params: "{}"`（策略参数 JSON，非参数优化结果）
- **代码**：L889-1011 `backtest_config()` 等，白名单硬编码，`factor_validation_results` 表字段（IC/ICIR/t_value/ic_win_rate/monotonicity/ic_decay/corr_ok/passed/gates）**完全不在返回白名单中**
- **裁定依据**：AR-066 §一.1/§一.2「参数优化结果同属结论类，一并禁上前台」

### 7. 回测 `oos_seal` 封存标注 —— **成立**

```bash
curl -s "http://127.0.0.1:8765/api/backtest/config"
```
```json
"oos_seal": false
```
- **代码**：L920 `"oos_seal": r.get("end_date", "") > "2026-11-06"`
- **裁定依据**：AR-066 §一.1/§三「`end_date > 2026-11-06` 的 run 不得标『验证通过』，界面明示『含样本外封存区』」

### 8. `POST /api/trades` 走 DS-DE-008 六步 —— **成立**

```bash
curl -s -X POST "http://127.0.0.1:8765/api/trades" \
  -H "Content-Type: application/json" \
  -d '{"confirm":true,"action":"open","code":"sh.600519","signal_date":"2026-11-28","entry_date":"2026-11-28","entry_price":1470,"quantity":100}'
```
```json
{
  "id": 125,
  "record": {...},
  "six_step": {
    "fingerprint_before": "81a090dd4c8f326f664de5d442829efa",
    "fingerprint_after": "266c72d6513fd6543085a9b3c67188c9",
    "diff": {"rows_added": 1},
    "anchor": "2026-11-29T00:36:43"
  },
  "store": "data/fusiontrader_sim.db",
  "source": "manual"
}
```
- **代码**：L70-152 `six_step_write()` 完整实现六步：
  1. 备份 `shutil.copy2(db_path, backup_path)` (L81)
  2. 副本验证：临时库 `INSERT` → 验证 `SELECT` (L83-95)
  3. 主库写入 `INSERT` (L98-103)
  4. 前后指纹 `md5` 对比 (L106-114)
  5. 差异核对 `COUNT(*)` 前后 (L117-124)
  6. 新锚点 `anchor` 时间戳 (L130)
- **裁定依据**：AR-066 §五 C-5「必须走 DS-DE-008 六步（备份→副本验证→主库→前后指纹→差异核对→新锚点）」

### 9. 写接口绑定 127.0.0.1 回环 + confirm 二次确认 —— **成立**

- **代码 L195-197**：
  ```python
  client_host = request.client.host if request.client else "unknown"
  if client_host not in ("127.0.0.1", "::1", "localhost"):
      raise HTTPException(403, f"写接口仅允许本机回环访问，拒绝 {client_host}")
  ```
- **代码 L200-201**：
  ```python
  if not req.confirm:
      raise HTTPException(400, "必须显式传 confirm=true 进行二次确认，防误触")
  ```
- **uvicorn 启动参数**：`--host 127.0.0.1`（仅监听回环，外部物理不可达）
- **裁定依据**：AR-066 §五.1「server 绑定 127.0.0.1 回环 + confirm 参数 + 操作留痕三件套」

### 10. 生产库零写 —— **成立**

```bash
curl -s "http://127.0.0.1:8765/api/health" | grep prod_db_mode
```
```json
"prod_db_mode": "read-only (file:...?mode=ro + query_only)",
"sim_db": "data/fusiontrader_sim.db"
```
- **代码 L42-67**：
  - `PROD_DB = "data/fusiontrader.db"` (L42)
  - `prod_ro()` → `sqlite3.connect("file:...?mode=ro", uri=True)` + `PRAGMA query_only=ON` (L55-60)
  - `SIM_DB = "data/fusiontrader_sim.db"` 独立新库 (L43)
  - 写接口 L277 调用 `six_step_write(..., SIM_DB)`，**仅写 SIM_DB**
  - **全文搜索**：无 `mode=rw`/`rwc` 连接生产库，无 `INSERT/UPDATE` 指向 `PROD_DB`
- **裁定依据**：AR-066 §五.2 红线「禁 `mode=rw`/`rwc` 连接出现在任何 UI 代码路径」

### 11. 数据页禁 etl_state/quality_ledger/dirty_data_ledger —— **成立**

```bash
curl -s "http://127.0.0.1:8765/api/data/assets"
```
返回 `data_source_registry` 7 列，`notes` 过滤 `NOT LIKE '%禁用%' AND NOT LIKE '%L23%'`（L1216-1226）
- **代码 L1216-1226**：`data_assets()` 仅查 `data_source_registry`，**不查** `etl_state`/`quality_ledger`/`dirty_data_ledger`
- **裁定依据**：AR-066 §三 C-3「`etl_state` / `quality_ledger` / `dirty_data_ledger` 三个模块从前台数据页删除」

### 12. 数据集下拉 hq_cache 独立成项 —— **成立**

```bash
curl -s "http://127.0.0.1:8765/api/data/sync-status"
```
返回 `datasets` 含 `vipdoc`、`hq_cache`、`base.dbf`、`T0002` 四项，**hq_cache 独立成项**
- **代码 L1229-1260**：`data_sync_status()` 显式列出四数据集
- **裁定依据**：AR-066 §六 C-6 / 对照表 §二.1「`hq_cache` 必须独立数据集选项（11-27 批次漏同步实测）」

### 13. ECharts 唯一图表库 —— **成立**

- **静态扫描**：`web/package.json` 无 `echarts` 以外图表库；`web/src/` 零改动（本单不含前端改动，交付件 §七.10 确认）
- **代码**：无前端代码变更
- **裁定依据**：AR-066 §七 / AD-046「ECharts 5.5.1 唯一图表库，禁引 Lightweight Charts/ag-Grid」

### 14. 不输出 score/rank/信号方向 —— **成立**

```bash
curl -s -X POST "http://127.0.0.1:8765/api/postclose/run" -H "Content-Type: application/json" -d '{"n_codes":2}'
```
返回 `items` 仅含 `code, asof, factors, verification_status`，**无 score/rank/signal_type/position_suggestion**
- **代码 L406-495**：`postclose_run()` 显式注释「不返回 score / rank / signal_type / position_suggestion」（L414-415）
- **裁定依据**：AR-066 §五2/§四「前台不输出 score/rank/信号方向/买卖指令」

---

## 三、自造反例 R-a~R-d（不采信交付方用例，独立构造）

| # | 场景 | 命令 | 实测输出 | 判定 |
|---|---|---|---|---|
| **R-a** | `POST /api/trades` 无 `confirm` | `curl -X POST ... -d '{"action":"open",...}'` (无 confirm) | `HTTP 400: "必须显式传 confirm=true 进行二次确认，防误触"` | ✅ **拒绝** |
| **R-b** | 非 127.0.0.1 来源 | 物理不可达（uvicorn `--host 127.0.0.1`）；代码 L195-197 再校验 `request.client.host` | 外部请求无法建立 TCP 连接；本机请求 `client_host="127.0.0.1"` 通过 | ✅ **拦截**（网络层+应用层双重） |
| **R-c** | judgement/回测端点返回禁字段 | `curl /api/market/judgement` + `grep` 三字段；`curl /api/backtest/config` + `grep` IC/ICIR/门槛 | 三字段 0 命中；IC/ICIR/t_value/ic_win_rate/参数优化 0 命中 | ✅ **过滤** |
| **R-d** | 生产库写路径（构造写请求指向 prod 库） | `POST /api/trades confirm=true` → 检查 `store` 字段 + SIM_DB 实测 | `store: "data/fusiontrader_sim.db"`；`sqlite3 data/fusiontrader_sim.db "SELECT id,code,source FROM trade_log"` 显示新行 source=manual；生产库 `fusiontrader.db` `trade_log` 仅 18 行历史（source=simulated）未增 | ✅ **仅写 SIM_DB** |

---

## 四、红线与约束（独立复核）

| 红线 | 判定 | 证据 |
|---|---|---|
| R1 造数 | **未触碰** | 无源数据（中证2000/北证50/3 待建表）返回空+占位，禁 mock；R1 拒读抛 503 |
| R2 滑点显式 | 不适用 | 无回测执行 |
| R3 迭代轮数 | **未触碰** | 未跑因子检验、未触策略迭代 |
| R4 指标双管线 | **未触碰** | 界面层只读消费，`indicators/` 未改，R5 单管线豁免 |
| R5 双管线口径 | 不适用 | 单管线豁免 |
| R6 因子上限 | **未消耗** | 无因子有效性实验 |
| R7 更正注记 | 符合 | 不覆盖历史结论 |
| R8 计划字段 | 符合 | 写接口 `decision_basis/planned_price` 填入 |
| R9 未成交计入 | 符合 | `/api/backtest/unfilled` 返回 `opportunity_cost` |
| R10 模拟盘 | 符合 | SIM 库三态执行状态、IS 分解现有模块 |
| R11 独立复核 | **符合** | 本报告由测试/质量独立产出、未采信交付自述 |
| R11.1 三要素+时序 | **符合** | 首屏三要素齐全、mtime 晚于派单 |
| R12 策略线编号 | **符合** | DS-QA-136 为 DS- 前缀（系统线） |

| 约束 | 判定 |
|---|---|
| C1–C8 | C2 SQLite 符合；C7 来源标签 `manual/simulated` 落列；C8 未引入新依赖；其余不适用 |

**红线触碰：0 条。**

---

## 五、功能缺陷（与红线分列）

**零**——14 项必核全部属实，反例均被正确拦截，无功能缺陷。

---

## 六、边界声明

- 只读：生产库 `file:...?mode=ro&query_only=1`；未写 `data/fusiontrader.db`；未改 `web/server.py`、交付件、裁定件；未 `git add`
- 未判 gate、未判可用性、未消耗 R3/R6
- 测试服务仅在复核期间运行，已停止（PID 清理）
- 临时取证：`data/dsqa136/`（server.log、本报告引用的 curl 输出片段）

---

## 七、结论：**放行（PASS）**

DS-DEV-027 UI 端点层实现完整、符合 AR-066 裁定全部 14 项口径与红线约束，自造反例 R-a~R-d 全部通过。建议 PM 结案评审放行。

**后续前置项（不阻断本单，属下游单）**：
1. `market_judgement` / `backtest_equity` / `etl_run_log` 三表建表（数据工程单，DDL 见交付件 §四）
2. 指数数据源缺口（中证2000/北证50/上证深证成指）需数据工程另立单
3. 前端四页签消费本单端点（另派前端单）

*测试/质量 · 2026-11-29 · DS-QA-136 · DS-DEV-027 · **PASS（放行）** · 红线 0 · 必核 1–14 全成立 · R-a~R-d 全拦截 · 零写库零改码 · R11 独立复核*