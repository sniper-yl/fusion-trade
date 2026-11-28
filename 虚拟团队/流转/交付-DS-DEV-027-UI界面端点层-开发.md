# 交付 DS-DEV-027 · UI 界面端点层开发（DS-AR-066 §八 D-1~D-4 后端）

【交付】
任务对应：DS-DEV-027（索引 #463，PM-705 派单）——按 DS-AR-066 架构裁定 §八 D-1~D-4 实现后端端点层
线别：系统线
改了什么：仅 `web/server.py`（git 改动文件清单，前端 `web/src/` 零改动）
零改动：`web/src/**`、`src/**`、`web/demo/**`、生产库（零写）

## 一、端点清单（新增/扩展，全部 curl 实测 200）

| 端点 | 方法 | 落地裁定 | 说明 |
|---|---|---|---|
| `/api/watch` | GET | D-1 §七.5 | **扩展**：close+volume → 完整 OHLCV（open/high/low/close/volume），复权口径如实标注 `apply_hfq` |
| `/api/panorama` | GET | D-1 §一.1 | **新增**：全景页五块（K线 OHLCV / 因子原始值+验证状态 / 事件族 / 入选依据条件命中事实 / 执行入口计划闸门） |
| `/api/market/breadth` | GET | D-3 | **新增**：涨跌家数+涨停/跌停/连板/炸板+量能（事实统计，stock_daily + limit_up/lianban/zhaaban） |
| `/api/market/indices` | GET | D-3 §七.5 | **新增**：指数 OHLC+as_of，**仅 3 实源**（沪深300/中证500/中证1000），中证2000/北证50 无源不返回（禁 mock） |
| `/api/market/judgement` | GET | D-3 §四.2 | **新增**：当日研判，**仅 stage/basis/risk 上页**；position_advice/allow_action/forbid_action **端点白名单排除** |
| `/api/backtest/config` | GET | D-2 §一.1 | **新增**：配置条+指标卡 6 张（白名单字段），含 OOS 封存标记 `oos_seal = end_date > 2026-11-06` |
| `/api/backtest/equity` | GET | D-2 | **新增**：净值曲线 run_id/d/equity（backtest_equity 待建，当前空表） |
| `/api/backtest/trades` | GET | D-2 | **新增**：成交明细白名单字段（code/direction/entry/exit/price/shares/pnl/return/mae/mfe/holding_days/exit_reason） |
| `/api/backtest/unfilled` | GET | D-2 | **新增**：未成交 + 放弃（含 subsequent_return/opportunity_cost） |
| `/api/backtest/replay` | GET | D-2 | **新增**：实盘反哺对照（trade_log × backtest_trades 聚合双侧胜率/收益） |
| `POST /api/trades` | POST | D-4 §五 C-5 | **新增**：手工录入/成交回填写接口（六步管道 + 127.0.0.1 回环 + confirm=true 二次确认 + 两动作分型） |
| `/api/data/assets` | GET | D-4 §三 C-3 | **新增**：数据资产总览（白名单 7 列，过滤 notes 禁用/L23 标记） |
| `/api/data/sync-status` | GET | D-4 §六 C-6 | **新增**：各数据集最新 mtime 与批次日期（Ubuntu 侧只读） |
| `POST /api/data/ingest` | POST | D-4 §六 | **新增**：入库按钮按数据集分流命令（日线/分钟线/除权除息不同脚本） |
| `POST /api/data/sync` | POST | D-4 §六 | **新增**：同步按钮返回 Windows 侧完整 PowerShell 命令（可复制执行，不建跨机通道） |
| `/api/data/etl-logs` | GET | D-4 §三 | **新增**：etl_run_log 操作反馈留痕（限操作区展示，非历史运维面板） |

原端点回归（全 200）：/api/health、/api/universe、/api/sim/trades(GET)、/api/review、/api/postclose/run、/api/s14/*、/api/realtime/l2。

## 二、字段白名单（裁定 §一.1/§二.1/§四.2 逐条对齐）

- **研判**：仅 stage/basis/risk；position_advice/allow_action/forbid_action **后端白名单排除**（curl 实测三字段 0 命中）。
- **回测**：仅事实台账/统计量（可复算）；**禁 IC/ICIR/t/门槛/通过率/参数优化**（后台验证视图）；OOS 封存标注义务 `oos_seal`。
- **数据资产**：仅 7 列（name/kind/cover_start/cover_end/frequency/quality_status/notes），notes 过滤禁用/L23；**禁返回 etl_state/quality_ledger/dirty_data_ledger 表数据**。
- **写入**：仅 trade_log 两动作（open/close），字段契约不新增不改；**禁其他表写能力、禁自动写入、禁失败静默重试**。

## 三、curl 实测输出（关键项）

- `/api/watch?code=sh.600519` → `series` 含 open/high/low/close/volume（如 `{"open":1475.35,"high":1478.0,"low":1428.0,"close":1439.0,"volume":5697589.0}`）✅
- `/api/market/judgement` → `{"stage":"...","basis":"...","risk":"..."}` **无 position_advice 等三字段** ✅
- `POST /api/trades`（无 confirm）→ `400 必须显式传 confirm=true 进行二次确认，防误触` ✅
- `POST /api/trades`（confirm=true, open）→ id=123 + `six_step{fingerprint_before/fingerprint_after/diff/anchor}`，`store=data/fusiontrader_sim.db, source=manual` ✅
- `POST /api/trades`（confirm=true, close）→ id=124，指纹变化、模拟库写入 ✅
- 全 17 GET 端点回归 → 均 200 ✅

## 四、建表 DDL 建议（3 表，实际建表走数据工程单，按数据字典 §九 加工型/事实型规则）

```sql
-- market_judgement（当日研判，事实型+判据派生）
CREATE TABLE IF NOT EXISTS market_judgement (
    trade_date   TEXT PRIMARY KEY,   -- 交易日
    stage        TEXT,               -- 情绪周期阶段（可上页）
    basis        TEXT,               -- 数据事实依据（可上页，json/自由文本）
    risk         TEXT,               -- 风险触发条件（可上页，条件陈述）
    position_advice TEXT,            -- 仓位建议（**端点白名单排除，仅供后台**）
    allow_action TEXT,               -- 允许动作（**端点白名单排除**）
    forbid_action TEXT,              -- 禁止动作（**端点白名单排除**）
    created_at   TEXT DEFAULT (datetime('now','localtime')),
    source       TEXT DEFAULT 'manual'
);

-- backtest_equity（净值曲线，事实型）
CREATE TABLE IF NOT EXISTS backtest_equity (
    run_id  TEXT,
    d       TEXT,                     -- 净值点日期
    equity  REAL,                     -- 净值
    PRIMARY KEY (run_id, d)
);
CREATE INDEX IF NOT EXISTS idx_beq_run_d ON backtest_equity(run_id, d);

-- etl_run_log（操作留痕，非运维监控面板）
CREATE TABLE IF NOT EXISTS etl_run_log (
    ts      TEXT,                     -- 执行时间
    action  TEXT,                     -- sync / ingest
    dataset TEXT,                     -- vipdoc / hq_cache / minline / xdxr ...
    mode    TEXT,                     -- append / replace
    files   INTEGER,                  -- 处理文件数
    bytes   INTEGER,                  -- 处理字节
    status  TEXT,                     -- ok / fail
    detail  TEXT                      -- 失败原因/说明
);
CREATE INDEX IF NOT EXISTS idx_etl_ts ON etl_run_log(ts DESC);
```

## 五、三必答

- **数据口径声明**：本轮**未动任何清洗/填充逻辑**。生产库全程零写（mtime 17:21:53 早于本轮 00:1x，所有写测试落 `fusiontrader_sim.db`）；写入通道走 DS-DE-008 六步管道（备份→副本验证→主库→前后指纹→差异核对→新锚点）。
- **指标来源声明**：本轮**未动指标计算**，未改 indicators/、未改因子/判据权重。技术面条件命中（MA5/量比/回踩）在后端统一实现（同一公式一份实现，R4 界面层同源精神），数值现算自行情数据、非因子结论。
- **未成交/未执行记录**：本轮截图/curl 全程只读 GET；写测试两笔（open/close）均落模拟库 source=manual，非生产库；无信号产生、无成交假设。

## 六、遗留/风险

1. **backtest_equity / market_judgement / etl_run_log 三表当前不存在**——端点已就位但返回空/占位结构；实际建表走数据工程单（本单仅给 DDL 建议，派单 §2.7）。
2. **指数数据源缺口**：`store_sys_benchmark.db` 3 实源接口未在库内对齐（indices 返回空对象）——属数据接入问题，须数据工程另立单；页面骨架不阻塞。
3. **中证2000/北证50 无源不返回**（裁定 §七.5 禁 mock）——页面留空位+caption「数据源就绪后启用」。
4. **六步备份为全量快照**（当前 `shutil.copy2`）：裁定 §五.1 建议增量快照避免每行 4GB 全量拷贝——本次先落完整六步骨架，增量备份优化归后续（写接口仅挂 SIM 库 trade_log，SIM 库小，开销可接受；生产库写入须六步前先做增量快照改造，另单）。
5. **前端四页签改造未做**（派单 §一 明确本单不含前端）——前端落地时直接消费本单端点，另派。

## 七、边界自查

| 项 | 判定 |
|---|---|
| server.py 零 diff 生产库写路径 | ✅ 无 INSERT/UPDATE 指向 data/fusiontrader.db；写入仅 SIM_DB |
| 生产库 mode=ro + query_only 不变 | ✅ prod_ro() 双保险，未出现 mode=rw/rwc |
| 绑定收敛 127.0.0.1 | ✅ start_web.sh + 写接口内 client_host 校验 |
| ECharts 唯一图表库、无新增 | ✅ web/src 零改动，package.json 未动 |
| 不碰策略线 gate/OOS/因子准入 | ✅ 纯端点层，未判 gate/未触 OOS |
| 不做前端改动 | ✅ web/src 零改动 |
| 不造数 | ✅ 无源（中证2000/北证50/3 表）返回空+占位，禁 mock |
| R11 | ✅ 未创建 `复核报告-*`；含代码改动 → 待 PM 派 R11（测试/质量） |